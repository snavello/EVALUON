"""La cuenta única de la vista simple (feature 031, T-442; REQ-225, REQ-226).

Reusa el procedimiento INVENTADO de `test_por_hacer` (2 ofertas, 9 requisitos, 18 puntos).
Material inventado (P4).
"""

import pytest

from evaluon.assessment import models as am
from evaluon.journey import cuenta, memo, por_hacer
from tests.journey.test_por_hacer import caso  # noqa: F401 - fixture del procedimiento inventado

pytestmark = pytest.mark.django_db


@pytest.fixture
def c(caso):  # noqa: F811
    with memo.scope():
        return cuenta.of_procedure(caso.user, caso.procedure)


def test_req225_los_siete_estados_tienen_clave_y_nombre_fijos():
    """REQ-225, REQ-249: siete estados con sus nombres (T-492: los dos probables)."""
    assert cuenta.ESTADOS == ("cumple", "prob_cumple", "no_cumple", "prob_no_cumple", "no_aplica",
                              "revisar", "espera")
    assert [cuenta.NOMBRES[e] for e in cuenta.ESTADOS] == [
        "Cumple", "Probablemente cumple", "No cumple", "Probablemente no cumple", "No aplica",
        "Para revisar", "Espera un documento"]


@pytest.mark.parametrize("clave, estado", [
    (por_hacer.OK, "cumple"), (por_hacer.NO, "no_cumple"), (por_hacer.NA, "no_aplica"),
    (por_hacer.NE, "revisar"), (por_hacer.CS, "revisar"), (por_hacer.FD, "revisar"),
    (por_hacer.PC, "prob_cumple"), (por_hacer.PN, "prob_no_cumple"), (por_hacer.EI, "revisar"),
    (por_hacer.NSE, "revisar"), (por_hacer.PE, "revisar"),
    (por_hacer.ESP, "espera"), (por_hacer.DF, "espera")])
def test_req225_un_estado_por_cada_causa(clave, estado):
    """REQ-225: cada resultado visible de `por_hacer` cae en exactamente uno de los siete estados."""
    assert cuenta.state_of_key(clave) == estado


def test_req225_todo_resultado_visible_tiene_estado():
    for clave in por_hacer.RESULTADOS:
        assert cuenta.state_of_key(clave) in cuenta.ESTADOS


def test_req225_la_suma_por_oferta_es_la_cantidad_de_requisitos_que_se_evaluan(c):
    """REQ-225: por oferta, la suma de los siete estados es la cantidad de requisitos que se evalúan."""
    assert c.requisitos.se_evaluan == 9
    for o in c.ofertas:
        assert o.total == 9
    assert cuenta.diferencias(c) == []


def test_req225_los_numeros_de_cada_oferta(c):
    """REQ-225: cumple, no cumple, no aplica, para revisar y espera, de las dos ofertas."""
    a, b = c.ofertas
    assert [a.n(e) for e in cuenta.ESTADOS] == [2, 0, 1, 0, 1, 1, 4]
    assert [b.n(e) for e in cuenta.ESTADOS] == [1, 0, 0, 0, 0, 3, 5]
    assert c.totales == {"cumple": 3, "prob_cumple": 0, "no_cumple": 1, "prob_no_cumple": 0,
                         "no_aplica": 1, "revisar": 4, "espera": 9}


def test_req225_la_decision_de_la_comision_manda(caso, evaluator_user):  # noqa: F811
    """REQ-225: si la Comisión corrige un punto, vale su decisión."""
    from tests.assessment.test_matrix import decide

    with memo.scope():
        antes = cuenta.of_procedure(caso.user, caso.procedure)
    punto = next(p for p in antes.puntos
                 if p.numero_oferta == 1 and p.estado == "cumple" and p.propuesto)
    decide(evaluator_user, punto.celda.result, am.Action.CORREGIR,
           outcome_after=am.Outcome.NO_CUMPLE, note="La oferta no lo cumple.")
    with memo.scope():
        despues = cuenta.of_procedure(caso.user, caso.procedure)
    corregido = next(p for p in despues.puntos if p.key == punto.key)
    assert (corregido.estado, corregido.confirmado, corregido.propuesto) == ("no_cumple", True, False)
    assert despues.totales["cumple"] == antes.totales["cumple"] - 1
    assert despues.totales["no_cumple"] == antes.totales["no_cumple"] + 1
    assert cuenta.diferencias(despues) == []


def test_req226_los_propuestos_van_aparte_de_para_revisar(c):
    """REQ-226: «Para revisar» no cuenta lo que el sistema propone como cumple, no cumple o no aplica."""
    assert c.propuestos_por_estado == {"cumple": 1, "no_cumple": 1, "no_aplica": 1}
    assert c.propuestos == 3
    assert c.para_revisar == 4
    assert all(p.estado == "revisar" and not p.propuesto for p in cuenta.filas(c, estado="revisar"))
    assert len(cuenta.filas(c, estado=cuenta.PROPUESTOS)) == 3


def test_req226_lo_confirmado_no_es_propuesto(c):
    """REQ-226: el «Cumple» que la Comisión confirmó cuenta como cumple y ya no como propuesto."""
    cumples = cuenta.filas(c, estado="cumple")
    assert len(cumples) == 3
    assert sorted((p.numero_oferta, p.confirmado, p.propuesto) for p in cumples) == [
        (1, False, True), (1, True, False), (2, True, False)]


def test_req226_la_causa_lleva_su_nombre(c):
    """REQ-225: cada punto dice su causa con el nombre de siempre."""
    nombres = {p.causa_nombre for p in cuenta.filas(c, estado="revisar")}
    assert nombres == {por_hacer.RESULTADOS[por_hacer.NE], por_hacer.RESULTADOS[por_hacer.FD]}


def test_req225_lo_que_falta_para_dictaminar(c):
    """REQ-227: informe técnico (6 puntos), hoja de compliance (3), para revisar (4) y propuestos (3)."""
    cantidades = {f.clave: f.cantidad for f in c.faltan}
    assert cantidades == {"informe": 6, "hoja": 3, "revisar": 4, "propuestos": 3}
    assert len(cuenta.filas(c, estado=cuenta.INFORME)) == 6
    assert len(cuenta.filas(c, estado=cuenta.HOJA)) == 3


def test_req225_documentos_y_requisitos(c):
    """REQ-227: los requisitos (total y que se evalúan) y los documentos de las ofertas."""
    assert (c.requisitos.total, c.requisitos.se_evaluan, c.requisitos.no_se_evaluan) == (9, 9, 0)
    assert sum(c.requisitos.por_tipo.values()) == 9
    assert c.docs_ofertas_cargados >= 2
    assert all(o.docs_cargados >= 1 for o in c.ofertas)
    assert c.docs_ofertas_leidos <= c.docs_ofertas_cargados


def test_req225_sin_rol_no_se_cuenta(caso, no_commission_user):  # noqa: F811
    """El usuario sin acceso recibe el mismo rechazo que las pantallas."""
    from evaluon.accounts.permissions import RoleRejected

    with memo.scope(), pytest.raises(RoleRejected):
        cuenta.of_procedure(type("Anon", (), {"pk": None, "is_authenticated": False,
                                              "is_active": False, "commission_role": ""})(),
                            caso.procedure)
