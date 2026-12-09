"""T-462 (spec 032, REQ-238): `tenders_requirement.norm_citations`, JSON, por omisión `[]`;
`open_new_version` la copia; la migración no choca con los triggers de las versiones
validadas. Datos inventados (P4)."""

import pytest
from django.core.management import call_command
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from evaluon.tenders import models as m
from evaluon.tenders.services import validation as service
from tests.tenders.test_validation import case, ready, requirement_with  # noqa: F401
from tests.tenders.scripted import PAGO, script  # noqa: F401

pytestmark = pytest.mark.django_db

CITATION = {
    "texto_citado": "artículo 7, inciso m, del Decreto 1/2000", "norma": "Decreto 1/2000",
    "articulo": "7", "inciso": "m", "estado": "resuelta", "unit_id": 1,
    "corpus_version": "c-1", "quitada": False}


def test_norm_citations_default_is_an_empty_list(ready):  # noqa: F811
    """REQ-238: los requisitos creados sin el dato quedan con `[]`, una lista propia cada uno."""
    rows = list(m.Requirement.objects.filter(version=ready.pk))
    assert rows and all(r.norm_citations == [] for r in rows)
    field = m.Requirement._meta.get_field("norm_citations")
    assert field.default is list


def test_open_new_version_copies_norm_citations(operator_user, evaluator_user, ready):  # noqa: F811
    """REQ-238: la versión nueva trae los artículos citados del requisito."""
    pago = requirement_with(ready, PAGO)
    m.Requirement.objects.filter(pk=pago.pk).update(norm_citations=[CITATION])
    validated = service.validate(evaluator_user, ready.pk)
    assert validated.requirements.get(pk=pago.pk).norm_citations == [CITATION]
    new = service.open_new_version(operator_user, validated.procedure_id)
    assert new.requirements.get(number=pago.number).norm_citations == [CITATION]
    assert new.requirements.exclude(number=pago.number).first().norm_citations == []


@pytest.mark.django_db(transaction=True)
def test_the_migration_runs_both_ways_over_a_validated_matrix(evaluator_user, ready):  # noqa: F811
    """REQ-238 [A CONFIRMAR]: agregar y quitar la columna con una versión validada presente
    no dispara los triggers que rechazan cambios; las filas quedan con `[]`."""
    pago = requirement_with(ready, PAGO)
    validated = service.validate(evaluator_user, ready.pk)
    total = validated.requirements.count()
    executor = MigrationExecutor(connection)
    latest = executor.loader.graph.leaf_nodes("tenders")
    previous = [("tenders", "0013_segunda_pasada")]
    try:
        executor.migrate(previous)
        with connection.cursor() as cursor:
            cursor.execute("SELECT count(*) FROM tenders_requirement WHERE version_id = %s",
                           [validated.pk])
            assert cursor.fetchone()[0] == total
    finally:
        MigrationExecutor(connection).migrate(latest)
    row = m.Requirement.objects.get(pk=pago.pk)
    assert row.norm_citations == [] and row.version.status == "validated"
    assert m.Requirement.objects.filter(version=validated).count() == total
