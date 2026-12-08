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
