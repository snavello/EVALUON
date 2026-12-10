"""T-483 (REQ-243, REQ-246, REQ-249): un «Cumple» que la segunda lectura externa no sostuvo se ve «Probablemente
cumple» en las pantallas, con la evidencia de la evaluación de origen. Material INVENTADO (P4)."""

import pytest

from evaluon.assessment import models as am
from evaluon.journey import control, cuenta, memo, opinion, por_hacer
from tests.journey._evidencia import evidencia, paso_de_lectura
from tests.journey.test_opinion_028 import CONSTANCIA, caso, pagina, punto  # noqa: F401
from tests.journey.test_t492_siete_estados import _paso
from tests.journey.test_t492_siete_estados import caso as caso7  # noqa: F401

pytestmark = pytest.mark.django_db

VERIFICADOR = {"verificador": {"respuesta": "parcial", "falta": "falta comprobar la firma del anexo",
                               "antes": {"resultado": "cumple"},
                               "despues": {"resultado": "no_determinado"}}}


def _derivada(origen, resultado_origen, hechos=None):
    """La evaluación derivada parcial de `origen` con su punto sin corroborar (como `save_second_reading`)."""
    run = am.Run.objects.create(
        request=origen.request, offer=origen.offer, matrix_version=origen.matrix_version,
        number=origen.number + 1, channel=origen.channel, documents=origen.documents, norms={},
        models_used={}, prompt_versions={},
        parameters={"derivada_de": {"evaluacion": origen.pk, "numero": origen.number}, "parcial": True})
    return am.Result.objects.create(
        run=run, offer=resultado_origen.offer, requirement=resultado_origen.requirement,
        outcome=am.Outcome.NO_DETERMINADO, doubt=am.Doubt.SIN_CORROBORAR, exigence=resultado_origen.exigence,
        explanation="Inventada.", facts=hechos or dict(VERIFICADOR), previous=resultado_origen)


def test_req243_req246_la_ficha_del_derivado_dice_probablemente_cumple_con_el_archivo_del_origen(caso):  # noqa: F811
    """REQ-243: el resultado de la segunda lectura que no confirmó es «Probablemente cumple», en la lista de
    «por hacer» y en la ficha, con el archivo y la página de la cita de la corrida de origen."""
    origen = punto(caso, "constancia de inscripción", am.Outcome.CUMPLE)
    paso_de_lectura(caso, origen, "constancia.pdf", CONSTANCIA)
    derivado = _derivada(origen.run, origen)
    assert por_hacer.cause_of(derivado, False, evidencia(derivado)) == por_hacer.PC
    resumen = opinion.build([derivado])[derivado.pk].summary
    assert resumen.name == por_hacer.RESULTADOS[por_hacer.PC]
    assert f"«constancia.pdf», página {pagina(caso, 'constancia.pdf', CONSTANCIA)}" in resumen.sentence
    assert "La segunda lectura lo confirmó en parte; no confirmó: falta comprobar la firma del anexo" in (
        resumen.sentence)


def test_req243_sin_pasos_en_el_origen_el_derivado_sigue_como_evidencia_insuficiente(caso):  # noqa: F811
    """REQ-243: sin pasos de lectura en el origen no hay evidencia, y la ficha se arma sin error."""
    origen = punto(caso, "constancia de inscripción", am.Outcome.CUMPLE)
    derivado = _derivada(origen.run, origen)
    assert por_hacer.cause_of(derivado, False, evidencia(derivado)) == por_hacer.EI
    assert opinion.build([derivado])[derivado.pk].summary.name == por_hacer.RESULTADOS[por_hacer.EI]


def test_req249_la_segunda_lectura_que_no_confirma_suma_los_siete_y_da_cero_diferencias(caso7):  # noqa: F811
    """REQ-249: el punto «cumple» sin confirmar de la oferta A pasa por una segunda lectura que no lo
    confirma: es «Probablemente cumple» (con la evidencia del origen), los siete siguen sumando 18 y los
    controles de números no encuentran diferencias."""
    punto_a = caso7.ra[caso7.formal[4].pk]
    _paso(punto_a)  # la lectura de grupo del origen que concluyó «cumple» con su cita
    _derivada(punto_a.run, punto_a)
    with memo.scope():
        c = cuenta.of_procedure(caso7.user, caso7.procedure)
    assert c.totales["prob_cumple"] == 2 and c.totales["cumple"] == 2
    assert sum(c.totales.values()) == 18
    assert cuenta.diferencias(c) == []
    assert [r for r in control.controlar(caso7.user, caso7.procedure) if not r.coincide] == []
