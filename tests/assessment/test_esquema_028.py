"""Esquema de la feature 028 en `assessment` (T-386; REQ-211, REQ-206; plan 028, «Modelo de
datos»; ADR-0092): el motivo «no se pudo evaluar», los propósitos nuevos de un paso, la versión
de las reglas y los parámetros de configuración. Textos inventados (P4)."""

import pytest
from django.conf import settings
from django.db import IntegrityError, connection, transaction

from evaluon.assessment import models as am

pytestmark = pytest.mark.django_db


def _new_run(rows, number=2):
    return am.Run.objects.create(
        request=rows.request, offer=rows.run.offer, matrix_version=rows.run.matrix_version,
        number=number, channel=am.Channel.SCREEN, documents=[], norms={}, models_used={},
        parameters={}, prompt_versions={})


def test_the_new_doubt_is_valid_only_in_an_undetermined_result(rows):
    """REQ-211: «no se pudo evaluar» se guarda en un «no determinado»; en los otros tres
    resultados la base lo rechaza."""
    assert am.Doubt.NO_SE_PUDO_EVALUAR == "no_se_pudo_evaluar"
    run = _new_run(rows)
    result = am.Result.objects.create(
        run=run, offer=run.offer, requirement=rows.requirement,
        outcome=am.Outcome.NO_DETERMINADO, doubt=am.Doubt.NO_SE_PUDO_EVALUAR)
    assert am.Result.objects.get(pk=result.pk).doubt == "no_se_pudo_evaluar"
    run = _new_run(rows, number=3)
    for outcome in (am.Outcome.CUMPLE, am.Outcome.NO_CUMPLE, am.Outcome.SIN_DOCUMENTO):
        with pytest.raises(IntegrityError), transaction.atomic():
            am.Result.objects.create(run=run, offer=run.offer, requirement=rows.requirement,
                                     outcome=outcome, doubt=am.Doubt.NO_SE_PUDO_EVALUAR)


def test_an_invented_doubt_is_still_refused(rows):
    """REQ-211: un motivo inventado se rechaza."""
    run = _new_run(rows)
    with pytest.raises(IntegrityError), transaction.atomic():
        am.Result.objects.create(
            run=run, offer=run.offer, requirement=rows.requirement,
            outcome=am.Outcome.NO_DETERMINADO, doubt="inventado")


@pytest.mark.parametrize("purpose", ["condicion", "ausencia", "rev_ausencia"])
def test_the_new_purposes_of_a_step_are_saved(rows, purpose):
    """REQ-206: los propósitos `condicion`, `ausencia` y `rev_ausencia` se guardan en un paso."""
    assert purpose in am.Purpose.values
    step = am.Step.objects.create(
        run=rows.run, offer=rows.run.offer, requirement=rows.requirement, purpose=purpose,
        group_index=0)
    assert am.Step.objects.get(pk=step.pk).purpose == purpose


def test_an_invented_purpose_is_refused(rows):
    """REQ-206: un propósito inventado se rechaza."""
    with pytest.raises(IntegrityError), transaction.atomic():
        am.Step.objects.create(run=rows.run, offer=rows.run.offer, requirement=rows.requirement,
                               purpose="inventado", group_index=0)


def test_the_rules_version_is_v18():
    """REQ-206, REQ-211: la versión de las reglas es `reglas-v26` (T-506, spec 036: la lectura de la hoja; la v25 fue de T-462)."""
    assert settings.ASSESSMENT_RULES_VERSION == "reglas-v26"


def test_the_new_parameters_exist_with_their_first_values():
    """REQ-211, REQ-209: los parámetros nuevos tienen su valor inicial (ADR-0090, ADR-0092);
    las instrucciones nuevas las registra T-387."""
    assert settings.ASSESSMENT_RETRY_WAIT_SECONDS == 5
    assert settings.ASSESSMENT_RETRY_ATTEMPTS == 2
    assert settings.ASSESSMENT_CONSECUTIVE_FAILURES_CUT == 3
    assert settings.ASSESSMENT_CITATION_MIN_FUZZY_CHARS == 30
    assert not hasattr(settings, "ASSESSMENT_CITATION_FUZZY_RATIO")
    assert not hasattr(settings, "ASSESSMENT_CITATION_FUZZY_SEED_CHARS")
    for name in ("ASSESSMENT_CONDITION_MAX_OUTPUT_TOKENS", "ASSESSMENT_ABSENCE_MAX_OUTPUT_TOKENS",
                 "ASSESSMENT_ABSENCE_REVIEW_MAX_OUTPUT_TOKENS",
                 "MATRIX_CLASSIFICATION_MAX_OUTPUT_TOKENS"):
        assert getattr(settings, name) > 0
    assert settings.MATRIX_CLASSIFICATION_BATCH_ROWS > 0
    # T-387 registró las instrucciones nuevas (la T-386 todavía no las nombraba).
    assert {v for v in settings.ASSESSMENT_PROMPT_VERSIONS.values()
            if "condicion-v" in v or "ausencia" in v} == {
        "condicion-v1", "ausencia-v1", "ausencia-revision-v1"}


def _definition(cursor, name):
    cursor.execute("SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conname = %s",
                   [name])
    return cursor.fetchone()[0]


@pytest.mark.django_db(transaction=True)
def test_the_migration_keeps_the_saved_results_and_is_reversible(rows):
    """REQ-211: la migración se revierte y se vuelve a aplicar con resultados y pasos
    guardados, que siguen válidos; antes de ella, la base no admite el motivo ni los
    propósitos nuevos."""
    from django.db.migrations.executor import MigrationExecutor

    def migrate(target):
        MigrationExecutor(connection).migrate([("assessment", target)])

    latest = MigrationExecutor(connection).loader.graph.leaf_nodes("assessment")[0][1]
    result_id, step_id = rows.result.pk, rows.step.pk
    try:
        migrate("0005_decisiones_de_descarte")
        with connection.cursor() as cursor:
            cursor.execute("SELECT count(*) FROM assessment_result WHERE id = %s", [result_id])
            assert cursor.fetchone()[0] == 1
            assert "condicion" not in _definition(cursor, "assessment_step_purpose_valid")
            assert "no_se_pudo_evaluar" not in _definition(
                cursor, "assessment_result_doubt_valid")
        migrate(latest)
        assert am.Result.objects.get(pk=result_id).outcome == am.Outcome.CUMPLE
        assert am.Step.objects.get(pk=step_id).purpose == am.Purpose.GRUPO
        with connection.cursor() as cursor:
            assert "rev_ausencia" in _definition(cursor, "assessment_step_purpose_valid")
            assert "no_se_pudo_evaluar" in _definition(cursor, "assessment_result_doubt_valid")
    finally:
        # Volver a `assessment` hacia atras tambien desaplica lo que depende de ella (T-423:
        # `second_pass`): se vuelve al ultimo estado de todas las apps.
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
    executor = MigrationExecutor(connection)
    assert not executor.migration_plan(executor.loader.graph.leaf_nodes())
