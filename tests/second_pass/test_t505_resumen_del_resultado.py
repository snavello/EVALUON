"""T-505 (REQ-216): al terminar la segunda lectura, la pantalla muestra el resumen del resultado: la cuenta por
resultado propuesto, lo que resolvió la Comisión y una fila por punto consultado con su enlace a la ficha de
ese punto. Datos inventados (P4)."""

import html as htmllib
import re
from urllib.parse import parse_qs, urlparse

import pytest
from django.conf import settings
from django.utils import timezone

from evaluon.second_pass import models as sp
from evaluon.tenders import models as tm
from tests.offers.conftest import (  # noqa: F401
    evaluator_user,
    expected,
    matrix,
    no_commission_user,
    operator_user,
    procedure,
)
from tests.second_pass.points_case import classified_case, points_case  # noqa: F401
from tests.second_pass.test_reading_plan import case  # noqa: F401
from tests.second_pass.test_views_authorize import (  # noqa: F401
    authorization_form,
    classified,
    detail,
    finished,
    log_in,
    page,
    plain,
    url,
)

pytestmark = pytest.mark.django_db

P = sp.ProposalStatus
O = sp.ProposalOutcome


@pytest.fixture(autouse=True)
def on(monkeypatch):
    monkeypatch.setattr(settings, "EXTERNAL_ENABLED", True)
    monkeypatch.setitem(settings.EXTERNAL_STAGES, "relectura", "externo")


def propose(authorization, offer, requirement, status=P.PROPUESTA, outcome="", model="", rationale=""):
    return sp.Proposal.objects.create(
        authorization=authorization, offer=offer, requirement=requirement, status=status,
        outcome=outcome, outcome_model=model, rationale=rationale, citations=[], discarded=[])


def seed(case, authorization):
    """Seis propuestas: dos de A y dos de B más dos de A en otro orden de creación."""
    a, b, f = case.a, case.b, case.f
    return {
        "b1": propose(authorization, b, f[1], outcome=O.CUMPLE, model=O.CUMPLE),
        "a5": propose(authorization, a, f[5], outcome=O.NO_DETERMINADO, model=O.CUMPLE),
        "a0": propose(authorization, a, f[0], outcome=O.CUMPLE, model=O.CUMPLE),
        "a1": propose(authorization, a, f[1], status=P.SIN_RESPUESTA),
        "a4": propose(authorization, a, f[4], outcome=O.NO_CUMPLE, model=O.NO_CUMPLE),
        "b2": propose(authorization, b, f[2], outcome=O.NO_DETERMINADO, model=O.NO_DETERMINADO),
    }


def decide(proposal, user, action):
    sp.Decision.objects.create(proposal=proposal, action=action, user=user, at=timezone.now(),
        event=proposal.authorization.event)


def summary(client, case):
    return detail(page(client, case))


def test_counts_by_proposed_result(classified_case, client):
    """REQ-216: la línea de cuentas trae cada resultado propuesto, en orden, sin los que están en cero."""
    case = classified_case
    authorization = finished(client, case, tm.JobStatus.DONE)
    seed(case, authorization)
    text = plain(summary(client, case))
    line = ("Por resultado propuesto: 2 Cumple, 1 Probablemente cumple, 1 No cumple, 1 No pudo determinarlo "
            "y 1 Sin respuesta.")
    assert line in text
    assert "Probablemente no cumple" not in text and "No aplica" not in text.split("Por resultado")[1][:200]
    assert "No cambia ningún resultado: decide la Comisión." in text


def test_commission_line(classified_case, client):
    """REQ-216: «La Comisión aceptó A, rechazó R y quedan S sin decidir» con la última decisión de cada una."""
    case = classified_case
    authorization = finished(client, case, tm.JobStatus.DONE)
    made = seed(case, authorization)
    assert "La Comisión todavía no decidió ninguna propuesta." in plain(summary(client, case))
    decide(made["a0"], case.user, sp.DecisionAction.RECHAZAR)
    decide(made["a0"], case.user, sp.DecisionAction.ACEPTAR)   # la última vale
    decide(made["a4"], case.user, sp.DecisionAction.RECHAZAR)
    text = plain(summary(client, case))
    assert "La Comisión aceptó 1, rechazó 1 y quedan 3 sin decidir." in text


def test_commission_line_all_decided(classified_case, client):
    """REQ-216: sin propuestas pendientes la línea no dice «quedan»."""
    case = classified_case
    authorization = finished(client, case, tm.JobStatus.DONE)
    one = propose(authorization, case.a, case.f[0], outcome=O.CUMPLE, model=O.CUMPLE)
    decide(one, case.user, sp.DecisionAction.ACEPTAR)
    text = plain(summary(client, case))
    assert "La Comisión aceptó 1." in text and "sin decidir" not in text


def rows_of(html):
    block = html[html.index('data-sl="filas"'):]
    block = block[:block.index("</ul>")]
    return re.findall(r"<li>(.*?)</li>", block, re.S)


def test_one_row_per_point_in_order_with_status(classified_case, client):
    """REQ-216: una fila por punto, por oferta y por requisito, con lo que propone y su estado."""
    case = classified_case
    authorization = finished(client, case, tm.JobStatus.DONE)
    made = seed(case, authorization)
    decide(made["a0"], case.user, sp.DecisionAction.ACEPTAR)
    decide(made["a4"], case.user, sp.DecisionAction.RECHAZAR)
    rows = rows_of(summary(client, case))
    assert len(rows) == 6
    order = [(int(re.search(r"Oferta (\d+)", r).group(1)), int(re.search(r"requisito (\d+)", plain(r)).group(1)))
             for r in rows]
    assert order == sorted(order)
    texts = [plain(r) for r in rows]
    by = {(o, n): t for (o, n), t in zip(order, texts)}
    a, b, f = case.a, case.b, case.f
    assert "Propone: Cumple" in by[(a.number, f[0].number)] and "Aceptada" in by[(a.number, f[0].number)]
    assert "Propone: No cumple" in by[(a.number, f[4].number)] and "Rechazada" in by[(a.number, f[4].number)]
    assert "Propone: Probablemente cumple" in by[(a.number, f[5].number)]
    assert "Sin decidir" in by[(a.number, f[5].number)]
    assert "Propone: Sin respuesta" in by[(a.number, f[1].number)]
    assert "Propone: No pudo determinarlo" in by[(b.number, f[2].number)]
    assert all("Ver el punto" in t for t in texts)


def test_each_row_links_to_the_card_of_its_point(classified_case, client):
    """REQ-216: el enlace de cada fila lleva a la lista filtrada por la oferta y el estado actual del punto, y
    el ancla existe en la página que se dibuja con ese filtro, en la tarjeta de ese punto."""
    case = classified_case
    authorization = finished(client, case, tm.JobStatus.DONE)
    made = seed(case, authorization)
    rows = rows_of(summary(client, case))
    links = [htmllib.unescape(re.search(r'href="([^"]+)"', r).group(1)) for r in rows]
    assert len(set(links)) >= 2
    from evaluon.journey import cuenta
    state_of = {p.key: p.estado for p in cuenta.of_procedure(case.user, case.procedure).puntos}
    for proposal in made.values():
        key = (proposal.offer_id, proposal.requirement_id)
        anchor = f"punto-{proposal.offer_id}-{proposal.requirement_id}"
        mine = [link for link in links if link.endswith("#" + anchor)]
        assert len(mine) == 1
        query = parse_qs(urlparse(mine[0]).query)
        assert query["oferta"] == [str(proposal.offer.number)] and query["estado"] == [state_of[key]]
        html = client.get(mine[0].split("#")[0]).content.decode()
        assert f'id="{anchor}"' in html


def test_no_go_to_points_button_and_no_files_or_names(classified_case, client):
    """REQ-216: ya no hay «Ir a los puntos» y la tabla no muestra fundamento, archivos ni oferentes."""
    case = classified_case
    authorization = finished(client, case, tm.JobStatus.DONE)
    seed(case, authorization)
    propose(authorization, case.a, case.f[3], outcome=O.CUMPLE, model=O.CUMPLE,
            rationale="Fundamento inventado que no va en la tabla.")
    html = summary(client, case)
    assert "Ir a los puntos" not in html
    block = "".join(rows_of(html))
    assert "Fundamento inventado" not in block and "Oferente A inventado" not in block
    assert ".pdf" not in block and "style=" not in html and "descarte" not in html.lower()


def test_the_table_uses_a_fixed_number_of_queries(classified_case, client, django_assert_max_num_queries):
    """REQ-216: sin una consulta por fila: sumar propuestas no suma consultas."""
    from django.db import connection
    from django.test.utils import CaptureQueriesContext
    case = classified_case
    authorization = finished(client, case, tm.JobStatus.DONE)
    one = propose(authorization, case.a, case.f[3], outcome=O.CUMPLE, model=O.CUMPLE)
    decide(one, case.user, sp.DecisionAction.ACEPTAR)
    from evaluon.second_pass import views_authorize
    with CaptureQueriesContext(connection) as few:
        views_authorize.build_screen(case.user, case.procedure)
    seed(case, authorization)
    for proposal in sp.Proposal.objects.filter(authorization=authorization):
        decide(proposal, case.user, sp.DecisionAction.RECHAZAR)
    with CaptureQueriesContext(connection) as many:
        views_authorize.build_screen(case.user, case.procedure)
    assert len(many) <= len(few) + 1


def test_the_operator_does_not_see_the_table(classified_case, client):
    """REQ-216: un operador no ve el resumen ni la tabla; solo que la autoriza un evaluador."""
    case = classified_case
    authorization = finished(client, case, tm.JobStatus.DONE)
    seed(case, authorization)
    client.logout()
    log_in(client, case.operator)
    html = page(client, case)
    assert 'data-sl="filas"' not in html and "Por resultado propuesto" not in html
    assert "La segunda lectura la autoriza un evaluador de la Comisión." in plain(detail(html))
