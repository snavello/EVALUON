"""Esquema de la clase del requisito y de la pasada de clasificación (T-386; REQ-206; plan 028,
«Modelo de datos»; ADR-0088). Textos inventados (P4)."""

import pytest
from django.db import DatabaseError, IntegrityError, connection, transaction

from evaluon.tenders import models as m
from evaluon.tenders.services import validation
from tests.tenders.test_models import (  # noqa: F401  (fixtures y ayudas)
    add_discarded,
    add_quote,
    add_requirement,
    draft,
    make_tender_document,
    new_run,
    new_step,
    procedure,
    segments,
    validate,
)

pytestmark = pytest.mark.django_db

CLASSES = ["todos", "condicional", "posterior", "administracion"]


def test_the_four_classes_exist_and_todos_is_the_default(draft):
    """REQ-206: la clase tiene cuatro valores y un requisito sin clase es «obligatorio para
    todos», con la condición vacía."""
    assert [value for value, _ in m.Requirement._meta.get_field("applicability").choices] == CLASSES
    requirement = add_requirement(draft, 1, "tecnico")
    saved = m.Requirement.objects.get(pk=requirement.pk)
    assert (saved.applicability, saved.depends_on) == ("todos", "")


@pytest.mark.parametrize("value", CLASSES)
def test_each_class_is_saved(draft, value):
    """REQ-206: la base guarda cada una de las cuatro clases y el texto de la condición."""
    requirement = m.Requirement.objects.create(
        version=draft, number=1, category="tecnico", items=[], origin="propuesto",
        applicability=value, depends_on="si el oferente es extranjero")
    saved = m.Requirement.objects.get(pk=requirement.pk)
    assert (saved.applicability, saved.depends_on) == (value, "si el oferente es extranjero")


def test_an_invented_class_is_refused_by_the_database(draft):
    """REQ-206: una clase que no es una de las cuatro se rechaza, venga del modelo o de SQL."""
    with pytest.raises(IntegrityError), transaction.atomic():
        m.Requirement.objects.create(
            version=draft, number=1, category="tecnico", items=[], origin="propuesto",
            applicability="inventada")
    requirement = add_requirement(draft, 2, "tecnico")
    with pytest.raises(DatabaseError), transaction.atomic():
        m.Requirement.objects.filter(pk=requirement.pk).update(applicability="otra")


def test_the_step_accepts_the_new_pass(new_run):
    """REQ-206: un pedido de la propuesta con la pasada `clasificacion` se guarda."""
    step = m.RunStep.objects.create(
        run=new_run, pass_name="clasificacion", batch=1, request={}, raw_output="")
    assert m.RunStep.objects.get(pk=step.pk).pass_name == "clasificacion"
    with pytest.raises(IntegrityError), transaction.atomic():
        m.RunStep.objects.create(run=new_run, pass_name="inventada", batch=2, request={})


def test_the_discarded_row_source_pass_shares_the_pass_names(new_run, new_step, draft, segments):
    """REQ-206 ([A CONFIRMAR] 2 del plan): el CHECK de `source_pass` de las filas descartadas
    usa las mismas opciones de `PassName`: acepta `clasificacion` y rechaza una pasada
    inventada."""
    row = add_discarded(new_run, draft, segments[0], new_step, source_pass="clasificacion")
    assert m.DiscardedRow.objects.get(pk=row.pk).source_pass == "clasificacion"
    with pytest.raises(IntegrityError), transaction.atomic():
        add_discarded(new_run, draft, segments[1], new_step, order=2, source_pass="inventada")


@pytest.mark.django_db(transaction=True)
def test_the_migration_keeps_a_validated_version(draft, segments, read_write_user):
    """REQ-206: se revierte la migración de las dos columnas y se vuelve a aplicar sobre una
    base con una versión validada y sus requisitos: no salta ningún trigger, la versión sigue
    validada y legible con «todos» y vacío, y los triggers siguen rechazando cambios."""
    from django.db.migrations.executor import MigrationExecutor

    with transaction.atomic():
        requirement = add_requirement(draft, 1, "formal")
        add_quote(requirement, segments[0])
    validate(draft, read_write_user)
    version_id, requirement_id = requirement.version_id, requirement.pk

    def migrate(target):
        MigrationExecutor(connection).migrate([("tenders", target)])

    def migrate_to_the_latest():
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())

    latest = "0012_clase_del_requisito_y_pasadas"
    try:
        migrate("0011_motivos_de_descarte_nuevos")
        with connection.cursor() as cursor:
            cursor.execute("SELECT column_name FROM information_schema.columns "
                           "WHERE table_name = 'tenders_requirement' "
                           "AND column_name IN ('applicability', 'depends_on')")
            assert cursor.fetchall() == []
            cursor.execute("SELECT status FROM tenders_matrix_version WHERE id = %s",
                           [version_id])
            assert cursor.fetchone()[0] == "validated"
        migrate(latest)
        # Solo los campos que mira: la columna `norm_citations` (0014) aún no existe aquí.
        saved = m.Requirement.objects.only("applicability", "depends_on").get(pk=requirement_id)
        assert (saved.applicability, saved.depends_on) == ("todos", "")
        assert m.MatrixVersion.objects.get(pk=version_id).status == "validated"
        with pytest.raises(DatabaseError), transaction.atomic():
            m.Requirement.objects.filter(pk=requirement_id).update(applicability="posterior")
    finally:
        migrate_to_the_latest()
    executor = MigrationExecutor(connection)
    assert not executor.migration_plan(executor.loader.graph.leaf_nodes())


def test_a_new_version_copies_the_class_and_the_condition(
        procedure, segments, draft, read_write_user, operator_user):
    """REQ-206: una versión nueva abierta sobre la validada copia la clase y la condición de
    cada requisito."""
    a, b = segments
    first = m.Requirement.objects.create(
        version=draft, number=1, category="formal", items=[], origin="propuesto",
        applicability="condicional", depends_on="si se cotiza en dólares")
    add_quote(first, a)
    second = m.Requirement.objects.create(
        version=draft, number=2, category="formal", items=[], origin="propuesto",
        applicability="posterior")
    add_quote(second, b)
    third = add_requirement(draft, 3, "tecnico")
    validate(draft, read_write_user)

    new = validation.open_new_version(operator_user, procedure.pk)

    copied = {r.number: (r.applicability, r.depends_on) for r in new.requirements.all()}
    assert copied == {1: ("condicional", "si se cotiza en dólares"),
                      2: ("posterior", ""), 3: ("todos", "")}
    assert third.pk and new.status == "draft"
