"""Los puntos consultables de un procedimiento (REQ-215; plan 030, «Los puntos que se pueden
consultar»; T-427). Datos inventados (P4)."""

from types import SimpleNamespace

import pytest

from evaluon.accounts.permissions import RoleRejected
from evaluon.audit.models import AuditEvent, EventType
from evaluon.journey import memo, por_hacer
from evaluon.second_pass import eligibility
from tests.second_pass.points_case import points_case  # noqa: F401

pytestmark = pytest.mark.django_db


def found(case, **options):
    return {(p.offer.pk, p.requirement.pk): p.estado
            for p in eligibility.consultable(case.user, case.procedure, **options)}


def test_only_the_points_with_a_reading_cause_enter(points_case):
    """REQ-215: entran `ne`, `cs`, `fd`, `ei` y `nse`; no entran el que espera el informe técnico, el
    de consulta externa (`df` y el del catálogo), el que ya tiene resultado, el ya decidido por la
    Comisión ni el que trae un criterio de la Comisión."""
    case = points_case
    expected_points = {(offer_id, requirement_id): state
                       for offer_id, points in case.expected.items()
                       for requirement_id, state in points.items()}
    assert found(case) == expected_points
    assert set(expected_points.values()) == {"ne", "cs", "fd", "ei", "nse"}


def test_the_count_is_the_one_of_por_hacer_and_the_screens(points_case):
    """REQ-215: la cuenta sale de `por_hacer`: cada punto consultable es un punto por decidir de
    `por_hacer` con una de las causas de lectura, y los cinco estados son los de sus claves."""
    case = points_case
    with memo.scope():
        page = memo.matrix_page(case.user, case.procedure.pk)
        counts = por_hacer.de(page)
        by_state = counts.sin_determinar(sin_decidir=True)
    pending = sum(by_state[key] for key in eligibility.READING_CAUSES)
    consultable = eligibility.consultable(case.user, case.procedure)
    # Los de la lista son de la cuenta de la pantalla; los dos que la puerta o la Comisión
    # sacan (la marca de consulta externa y el criterio) son los únicos que la cuenta de `por_hacer`
    # tiene de más.
    assert len(consultable) == 6 and pending == 8
    assert eligibility.READING_CAUSES == (*por_hacer.CAUSAS_DE_FALTA, por_hacer.NSE)
    assert set(eligibility.READING_CAUSES) == {por_hacer.NE, por_hacer.CS, por_hacer.FD,
                                               por_hacer.EI, por_hacer.NSE}
    assert eligibility.count(case.user, case.procedure) == 6
    for point in consultable:
        assert point.estado == counts.estado((point.offer.pk, point.requirement.pk))


def test_a_point_the_catalog_of_external_consultations_marks_is_left_out(points_case, monkeypatch):
    """REQ-215: con la misma comprobación de la puerta (el catálogo de `externals`), el requisito
    que depende de una consulta externa no entra aunque el resultado no traiga la marca guardada."""
    from evaluon.assessment import externals, grounds
    case = points_case
    target = case.f[5]
    context = grounds.requirement_text(target).context
    monkeypatch.setattr(externals, "match",
                        lambda text: [SimpleNamespace(key="consulta-inventada")] if text == context else [])
    points = found(case)
    assert (case.a.pk, target.pk) not in points
    assert len(points) == 5


def test_the_points_are_grouped_by_offer_number(points_case):
    """REQ-215: las ofertas con puntos, por número."""
    case = points_case
    assert eligibility.offers_with_points(case.user, case.procedure) == [case.a, case.b]
    grouped = eligibility.by_offer(eligibility.consultable(case.user, case.procedure))
    assert [len(points) for points in grouped.values()] == [4, 2]


def test_an_operator_can_see_the_count_but_cannot_authorize(points_case):
    """REQ-215, REQ-216: el operador ve la cuenta (la matriz lo deja); `can_authorize` solo es del
    evaluador; un usuario sin rol de la Comisión no ve nada y queda el hecho `rejected`."""
    case = points_case
    assert eligibility.count(case.operator, case.procedure) == 6
    assert not eligibility.can_authorize(case.operator)
    assert eligibility.can_authorize(case.user)
    assert not eligibility.can_authorize(None)


def test_a_user_without_a_commission_role_is_rejected(points_case, no_commission_user):
    """REQ-216: sin rol de la Comisión, `RoleRejected` y el hecho `rejected`."""
    before = AuditEvent.objects.filter(event_type=EventType.REJECTED).count()
    with pytest.raises(RoleRejected):
        eligibility.consultable(no_commission_user, points_case.procedure)
    assert AuditEvent.objects.filter(event_type=EventType.REJECTED).count() == before + 1


def test_the_module_reads_nothing_and_sends_nothing(points_case):
    """REQ-216: elegir los puntos no crea ningún hecho de pedido externo."""
    eligibility.consultable(points_case.user, points_case.procedure)
    assert not AuditEvent.objects.filter(event_type=EventType.EXTERNAL_REQUEST).exists()
