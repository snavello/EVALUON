"""Las migraciones de la segunda pasada se pueden deshacer y volver a aplicar (REQ-216, REQ-221;
plan 030, «Modelo de datos»; T-423, verificación). Sin filas de la segunda pasada: una base con
hechos `second_pass_*` o pedidos `second_pass` no vuelve atrás por diseño (los valores nuevos
dejarían de ser válidos)."""

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

TABLES = ("second_pass_document_class", "second_pass_authorization",
          "second_pass_proposal", "second_pass_decision")


def _migrate(*targets):
    executor = MigrationExecutor(connection)
    executor.migrate(list(targets))


def _definition(name):
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conname = %s",
                       [name])
        row = cursor.fetchone()
    return row[0] if row else None


def _tables_present():
    with connection.cursor() as cursor:
        cursor.execute("SELECT tablename FROM pg_tables WHERE tablename LIKE 'second_pass_%'")
        return {row[0] for row in cursor.fetchall()}


def _triggers_present():
    with connection.cursor() as cursor:
        cursor.execute("SELECT tgname FROM pg_trigger WHERE tgname LIKE 'second_pass_%'")
        return {row[0] for row in cursor.fetchall()}


@pytest.mark.django_db(transaction=True)
def test_the_migrations_go_back_and_forward_and_leave_nothing_behind():
    """REQ-216: `second_pass` 0001, `audit` 0010 y `tenders` 0013 se deshacen (tablas, disparadores
    y valores nuevos desaparecen) y se vuelven a aplicar (todo vuelve, con el disparador)."""
    try:
        _migrate(("second_pass", None), ("audit", "0009_externo"),
                 ("tenders", "0012_clase_del_requisito_y_pasadas"))
        assert _tables_present() == set()
        assert _triggers_present() == set()
        assert "second_pass_auth" not in _definition("audit_event_event_type_valid")
        assert "classify_documents" not in _definition("tenders_job_kind_valid")
        assert "second_pass" not in _definition("tenders_job_kind_valid")
        _migrate(("second_pass", "0001_initial"))
        assert _tables_present() == set(TABLES)
        assert _triggers_present() == {f"{t}_append_only" for t in TABLES}
        assert "second_pass_decide" in _definition("audit_event_event_type_valid")
        assert "second_pass'" in _definition("tenders_job_kind_valid")
        assert "classify_documents" in _definition("tenders_job_kind_valid")
    finally:
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
    assert not MigrationExecutor(connection).migration_plan(
        MigrationExecutor(connection).loader.graph.leaf_nodes())


@pytest.mark.django_db(transaction=True)
def test_the_stage_column_applies_over_stored_authorizations_and_goes_back():
    """REQ-241 (T-479, [A CONFIRMAR] de la 033): agregar `stage` con valor por omisión sobre una
    tabla de solo inserción con filas ya guardadas no dispara el disparador `*_append_only`: la
    fila queda como «relectura»; el deshacer y volver a aplicar también pasan."""
    from django.contrib.auth import get_user_model
    from evaluon.audit.models import Channel, EventType, Outcome
    from evaluon.audit.services import record

    def stage_column():
        with connection.cursor() as cursor:
            cursor.execute("SELECT column_name FROM information_schema.columns WHERE "
                           "table_name = 'second_pass_authorization' AND column_name = 'stage'")
            return cursor.fetchone()

    try:
        _migrate(("second_pass", "0001_initial"))
        assert stage_column() is None
        user = get_user_model().objects.create_user(
            username="evaluadora-t479", password="x", role="read_write")
        event = record(EventType.SECOND_PASS_AUTH, outcome=Outcome.OK, channel=Channel.SCREEN,
                       user=user)
        _insert_old_authorization(user, event)
        _migrate(("second_pass", "0002_etapa_de_la_autorizacion"))
        assert stage_column() is not None
        with connection.cursor() as cursor:
            cursor.execute("SELECT stage FROM second_pass_authorization")
            assert cursor.fetchall() == [("relectura",)]
        assert "verificador" in _definition("second_pass_authorization_stage_valid")
        assert "second_pass_authorization_append_only" in _triggers_present()
        _migrate(("second_pass", "0001_initial"))
        assert stage_column() is None
        with connection.cursor() as cursor:
            cursor.execute("SELECT count(*) FROM second_pass_authorization")
            assert cursor.fetchone() == (1,)
    finally:
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())


def _insert_old_authorization(user, event):
    """Una autorización guardada con el esquema de la 0001 (sin `stage`), por SQL."""
    from evaluon.tenders.models import Procedure

    procedure = Procedure.objects.create(
        number="T479-INVENTADO", procedure_type="Inventado", subject="Objeto inventado",
        authorization_date="2026-01-05", created_by=user)
    with connection.cursor() as cursor:
        cursor.execute(
            "INSERT INTO second_pass_authorization (procedure_id, user_id, at, provider, host, "
            "model, mode, parameters, estimate_usd, case_cap_usd, spent_before_usd, list_sha256, "
            "plan, event_id) VALUES (%s, %s, now(), 'anthropic', 'api.anthropic.com', 'm', "
            "'directo', '{}', 0, 2, 0, %s, '{}', %s)",
            [procedure.pk, user.pk, "5" * 64, event.pk])
