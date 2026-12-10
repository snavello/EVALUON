"""Los números del resumen no se mueven con lo que la ficha muestra de la feature 032 (T-470; REQ-224, REQ-239).

Reusa el procedimiento INVENTADO de `test_por_hacer` y le suma ofertas inventadas con resultados que traen los
`facts` nuevos (un resultado guardado no se modifica: se comparan ofertas con los mismos resultados, con y sin
ellos). Material inventado (P4).
"""

import pytest

from evaluon.assessment import models as am
from evaluon.journey import cuenta, memo, opinion, por_hacer
from tests.journey.proceso.conftest import _oferta_con_documentos
from tests.journey.test_por_hacer import caso  # noqa: F401 - fixture del procedimiento inventado

pytestmark = pytest.mark.django_db

NUEVOS = {
    "externo_nota": {"marcado_por_el_modelo": True},
    "normas_citadas": {"unidades": [{"unit_id": 1, "norma": "Norma inventada, art. 1", "origen": "citada",
                                     "recortada": False}], "citadas_afuera": 1, "recortadas": 0},
    "verificador": {"respuesta": "parcial", "falta": "Falta algo inventado"},
    "condicion_verificada": {"texto_mirado": [{"tipo": "oferta", "documento": "x.pdf", "pagina": 1,
                                               "texto": "Párrafo inventado."}]},
}
SIN_CORROBORAR = (am.Outcome.NO_DETERMINADO, am.Doubt.SIN_CORROBORAR)
ELECTRONICA = {"regla": "presentacion_portal_electronica"}


def _guardar(caso, nombre, filas):  # noqa: F811
    """Una oferta nueva con un resultado por requisito formal: `[(resultado, duda, facts)]`."""
    offer = _oferta_con_documentos(caso.procedure, caso.user, nombre)
    version = caso.procedure.matrix_versions.get(number=1)
    request = am.Request.objects.create(
        procedure=caso.procedure, matrix_version=version, offers=[offer.pk], requirements=None,
        cause=am.Cause.MATRIZ, requested_by=caso.user)
    run = am.Run.objects.create(
        request=request, offer=offer, matrix_version=version, number=1, channel=am.Channel.SCREEN,
        documents=[], norms={}, models_used={}, parameters={}, prompt_versions={})
    for requisito, (resultado, duda, facts) in zip(caso.formal, filas):
        am.Result.objects.create(
            run=run, offer=offer, requirement=requisito, outcome=resultado, doubt=duda,
            exigence=am.Exigence.CONDICION, explanation="Lo dice el texto.", facts=facts)
    return offer


def _de(caso, offer):  # noqa: F811
    """`(los cinco estados, el desglose por motivo)` de una oferta, y las diferencias de la cuenta única."""
    with memo.scope():
        c = cuenta.of_procedure(caso.user, caso.procedure)
        page = memo.matrix_page(caso.user, caso.procedure.pk)
        mosaico = por_hacer.de(page).por_oferta
    por = next(o for o in c.ofertas if o.oferta.pk == offer.pk)
    return [por.n(e) for e in cuenta.ESTADOS], dict(mosaico[offer.number]), cuenta.diferencias(c)


def test_req224_los_numeros_son_los_mismos_con_los_facts_nuevos(caso):  # noqa: F811
    """REQ-224: dos ofertas con los mismos resultados, una con `externo_nota`, `normas_citadas`,
    `verificador` y `texto_mirado` en sus `facts`, dan los mismos números; la ficha de cada uno se arma."""
    filas = [(am.Outcome.CUMPLE, "", {}), (am.Outcome.NO_CUMPLE, "", {}),
             (am.Outcome.NO_DETERMINADO, am.Doubt.DUDA, {}), (am.Outcome.SIN_DOCUMENTO, "", {})]
    limpia = _guardar(caso, "Oferente C Sintético", filas)
    nueva = _guardar(caso, "Oferente D Sintético", [(r, d, {**f, **NUEVOS}) for r, d, f in filas])
    a, b = _de(caso, limpia), _de(caso, nueva)
    assert a == b and b[2] == []
    for result in am.Result.objects.filter(offer=nueva):
        assert opinion.build([result])[result.pk].summary.sentence is not None


def test_req239_nombrar_la_causa_no_mueve_los_cinco_estados(caso):  # noqa: F811
    """REQ-239: un punto sin corroborar de la presentación por el Portal pasa de «Evidencia insuficiente» a
    «Probablemente cumple» cuando guarda `verificador.antes`: los cinco estados no se mueven y solo cambia el
    desglose por motivo (una menos en EI, una más en PC)."""
    sin = {**ELECTRONICA, "verificador": {"respuesta": "parcial"}}
    con = {**ELECTRONICA, "verificador": {"respuesta": "parcial", "antes": {"resultado": "cumple"}}}
    a = _guardar(caso, "Oferente C Sintético", [(*SIN_CORROBORAR, sin)])
    b = _guardar(caso, "Oferente D Sintético", [(*SIN_CORROBORAR, con)])
    estados_a, motivos_a, dif_a = _de(caso, a)
    estados_b, motivos_b, dif_b = _de(caso, b)
    assert estados_a == estados_b and dif_a == dif_b == []
    # T-492 (REQ-246): `verificador.antes` ya no decide si un punto es «Probablemente cumple»: lo decide la
    # evidencia guardada (`inclination`). Con o sin ese dato, el desglose es el mismo.
    assert motivos_a[por_hacer.EI] == 1 and motivos_a.get(por_hacer.PC, 0) == 0
    assert motivos_b[por_hacer.EI] == 1 and motivos_b.get(por_hacer.PC, 0) == 0
