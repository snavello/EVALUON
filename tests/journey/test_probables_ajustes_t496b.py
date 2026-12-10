"""Ajustes de la ficha de un probable y de su decisión (feature 034, T-496/T-497/T-498; REQ-249, REQ-250, REQ-251).

Datos INVENTADOS (P4). Un probable dice SIEMPRE la frase del anexo (evidencia y duda), sea cual sea la regla o el
motivo que lo dejó sin determinar; la vista solo confirma un probable con `action=confirmar`; el dato del Portal no
repite el prefijo «Portal:»; un doble envío de «Confirmar» deja una sola decisión; los controles de números no se
comparan consigo mismos."""

import dataclasses
import re
import threading

import pytest
from django.db import connection
from django.urls import reverse

from evaluon.assessment import combine, condition
from evaluon.assessment import models as am
from evaluon.assessment.models import Doubt, Outcome
from evaluon.assessment.presentation import FORM_DESK, RULE_PORTAL_DESK
from evaluon.assessment.services import review
from evaluon.journey import control, cuenta, memo, ofertas_simple, opinion, opinion_frases, por_hacer
from evaluon.journey.proceso import frases
from tests.assessment.test_result_fundamento import make_portal_item
from tests.journey._evidencia import paso_de_lectura
from tests.journey.test_opinion_028 import (  # noqa: F401  (fixture y ayudas del mismo caso)
    CONSTANCIA,
    _vistas,
    caso,
    facts_cuenta_no_hecha,
    pagina,
    punto,
)
from tests.journey.test_opinion_frases_032 import DUDA_SC, lista_portal
from tests.journey.test_opinion_fundada import visible
from tests.journey.test_t492_siete_estados import caso as caso_siete  # noqa: F401

pytestmark = pytest.mark.django_db

NOMBRE_PC = por_hacer.RESULTADOS[por_hacer.PC]
CLASH = {"ausencia": {"resultado": opinion.ABSENCE_CONTRADICTED, "revision": {
    "citas_ubicadas": [{"tipo": "oferta", "texto": "Una frase inventada", "documento": "constancia.pdf",
                        "pagina": 1}]}}}


def _unsure(why):
    return {"regla": condition.RULE_UNSURE, "condicion_verificada": {"por_que_no_se_sabe": why}}


SITUACIONES = {
    12: CLASH,
    13: {"regla": condition.RULE_UNSURE},
    15: facts_cuenta_no_hecha(),
    22: {"regla": RULE_PORTAL_DESK, "requisitos_portal": lista_portal(FORM_DESK)},
    25: _unsure(opinion_frases.WHY_NO_CONSTA_MIRADO),
    26: _unsure(opinion_frases.WHY_NO_CONSTA_SIN_UBICAR),
}


# --- T-496 (REQ-251): un probable siempre dice la frase del probable --------------------------------------


@pytest.mark.parametrize("otra", sorted(SITUACIONES))
def test_req251_un_probable_dice_su_frase_aunque_su_regla_sea_la_de_la_situacion(caso, otra):
    """REQ-251: un punto que la cuenta llama «Probablemente cumple» y cuya regla sería la de la situación `otra`
    (12, 13, 15, 22, 25 o 26) dice «Hay evidencia de que cumple: … La duda: …», no la oración de esa situación."""
    result = punto(caso, "constancia de inscripción", Outcome.NO_DETERMINADO, Doubt.SIN_CORROBORAR,
                   facts=SITUACIONES[otra])
    paso_de_lectura(caso, result, "constancia.pdf", CONSTANCIA)
    vista = opinion.build([result])[result.pk]
    n = pagina(caso, "constancia.pdf", CONSTANCIA)
    assert vista.name == NOMBRE_PC and vista.probable == "cumple"
    assert vista.summary.situation == 20, otra
    duda = "falta saber si este punto aplica" if "regla" in SITUACIONES[otra] and (
        SITUACIONES[otra]["regla"] == condition.RULE_UNSURE) else DUDA_SC
    assert vista.summary.sentence == f"Hay evidencia de que cumple: «constancia.pdf», página {n}. La duda: {duda}."


def test_req251_la_duda_de_la_condicion_sin_determinar_es_falta_saber_si_aplica(caso):
    """REQ-251: con la regla `condicion_sin_determinar` la duda es «falta saber si este punto aplica»."""
    result = punto(caso, "constancia de inscripción", Outcome.NO_DETERMINADO, Doubt.SIN_CORROBORAR,
                   facts={"regla": condition.RULE_UNSURE})
    paso_de_lectura(caso, result, "constancia.pdf", CONSTANCIA)
    for bloque in _vistas(caso.client, caso.procedure, result).values():
        assert "La duda: falta saber si este punto aplica." in visible(bloque)


# --- T-496 (REQ-251): el dato del Portal sin el prefijo repetido ---------------------------------------------


def test_req251_el_dato_del_portal_no_repite_el_prefijo_portal(caso):
    """REQ-251: con una cita real del Portal cuyo rótulo guardado es «Portal: cuadro comparativo» la frase dice
    «el Portal de Compras informa cuadro comparativo (página consultada el …)»."""
    result = punto(caso, "constancia de inscripción", Outcome.NO_DETERMINADO, Doubt.SIN_CORROBORAR,
                   facts={"regla": "portal_cumple"})
    am.Citation.objects.create(
        result=result, order=9, kind=am.CitationKind.PORTAL, label="Portal: cuadro comparativo",
        portal_item=make_portal_item(caso.procedure, caso.user), portal_kind=am.PortalKind.GARANTIA,
        text="Garantía: tipo inventado, monto 1000.00")
    vista = opinion.build([result])[result.pk]
    assert vista.probable == "cumple"
    oracion = vista.summary.sentence
    assert oracion.startswith("Hay evidencia de que cumple: el Portal de Compras informa cuadro comparativo (página "
                              "consultada el ")
    assert "Portal: " not in oracion and "informa Portal" not in oracion
    assert oracion.endswith(f". La duda: {DUDA_SC}.")


# --- T-496 (REQ-250): la vista solo confirma un probable con `action=confirmar` ----------------------------------


def _probable(caso):
    result = punto(caso, "constancia de inscripción", Outcome.NO_DETERMINADO, Doubt.SIN_CORROBORAR)
    paso_de_lectura(caso, result, "constancia.pdf", CONSTANCIA)
    return result


@pytest.mark.parametrize("accion", ["rechazar", "corregir", "", "otra"])
def test_req250_el_parametro_probable_se_ignora_si_la_accion_no_es_confirmar(caso, accion):
    """REQ-250: `probable=cumple` con otra acción nunca registra una confirmación del probable: la vista usa el
    camino de siempre de esa acción (que sin motivo rechaza) y no queda ninguna decisión «cumple»."""
    result = _probable(caso)
    url = reverse("expedientes:s4_decidir", args=[caso.procedure.pk, result.pk])
    caso.client.post(url, {"desde": "par", "action": accion, "probable": "cumple"})
    assert not am.Decision.objects.filter(outcome_after="cumple").exists()
    assert not am.Decision.objects.exists()


def test_req250_con_motivo_rechazar_con_probable_solo_rechaza(caso):
    """REQ-250: `action=rechazar&probable=cumple&note=…` rechaza (no confirma): ninguna decisión de resultado «cumple»."""
    result = _probable(caso)
    url = reverse("expedientes:s4_decidir", args=[caso.procedure.pk, result.pk])
    caso.client.post(url, {"desde": "par", "action": "rechazar", "probable": "cumple", "note": "No corresponde."})
    decision = am.Decision.objects.get(result=result)
    assert decision.action == "rechazar" and decision.outcome_after == ""
    assert "probable" not in dict(decision.event.detail)


# --- T-496 (REQ-250): un doble envío simultáneo deja una sola decisión -------------------------------------------


@pytest.mark.django_db(transaction=True)
def test_req250_dos_confirmaciones_a_la_vez_dejan_una_sola_decision(caso, monkeypatch):
    """REQ-250: dos hilos confirman el mismo probable a la vez (cada uno espera al otro justo después de mirar si ya
    hay decisión): se guarda una sola `Decision`; la otra se rechaza. Sin el bloqueo de la fila
    (`select_for_update`) las dos pasarían la revisión y quedarían dos."""
    result = _probable(caso)
    barrera = threading.Barrier(2)
    original = review.current_decision

    def sincronizada(res):
        visto = original(res)
        try:
            barrera.wait(timeout=3)
        except threading.BrokenBarrierError:
            pass
        return visto

    monkeypatch.setattr(review, "current_decision", sincronizada)
    resultados = []

    def confirmar():
        try:
            review.confirm_probable(caso.user, result.pk, "cumple")
            resultados.append("ok")
        except review.ReviewRefused as error:
            resultados.append(error.reason)
        finally:
            connection.close()

    hilos = [threading.Thread(target=confirmar) for _ in range(2)]
    for hilo in hilos:
        hilo.start()
    for hilo in hilos:
        hilo.join(30)
    assert sorted(resultados) == ["decided", "ok"], resultados
    assert am.Decision.objects.filter(result=result).count() == 1


# --- T-497 (REQ-249): el ícono de los probables en la tabla de «Propuesta del sistema» --------------------------


def test_req249_el_icono_de_cada_probable_en_la_tabla_sale_de_state_icons(caso, monkeypatch):
    """REQ-249: `STATE_ICONS` da a los probables su marca propia y la tabla la dibuja; si el diccionario los
    pusiera con el «?» de «Para revisar», la tabla dejaría de mostrarla."""
    from evaluon.journey.temas import s4_propuesta
    assert s4_propuesta.STATE_ICONS[por_hacer.PC] == "prob-cumple"
    assert s4_propuesta.STATE_ICONS[por_hacer.PN] == "prob-nocumple"
    result = _probable(caso)

    def iconos():
        """Las marcas con que la tabla dibuja a «Probablemente cumple» (la celda y la caja de su opinión)."""
        html = caso.client.get(reverse("expedientes:evaluacion", args=[caso.procedure.pk])).content.decode()
        return set(re.findall(r'class="est ([\w-]+)"[^>]*aria-label="Probablemente cumple"',
                              html[html.index('id="t-eval"'):]))

    assert iconos() == {"prob-cumple"} and result.pk
    monkeypatch.setitem(s4_propuesta.STATE_ICONS, por_hacer.PC, "nodet")
    assert iconos() != {"prob-cumple"}


# --- T-498 (REQ-249): los controles no se comparan consigo mismos ------------------------------------------------


def test_req249_el_control_del_paso_6_detecta_un_numero_alterado_en_la_pantalla(caso_siete, monkeypatch):
    """REQ-249: si el renglón del paso 6 mostrara un probable de más, el control lo marca (lee la portada que se
    dibuja y la compara con la cuenta, no con lo que él mismo calculó)."""
    original = frases.renglon_paso6

    def alterado(cuenta_):
        return original(cuenta_).replace("probable a verificar", "probables a verificar").replace(
            f"{cuenta_.probables} probable", f"{cuenta_.probables + 3} probable")

    monkeypatch.setattr(frases, "renglon_paso6", alterado)
    diferencias = [r for r in control.controlar(caso_siete.user, caso_siete.procedure) if not r.coincide]
    assert any(r.nombre == "Paso 6: Probables a verificar" for r in diferencias)


def test_req249_la_suma_de_siete_de_la_tarjeta_se_compara_con_los_puntos_de_la_matriz(caso_siete, monkeypatch):
    """REQ-249: si la tarjeta de una oferta mostrara un estado de más Y su total subiera igual (se comparara
    consigo misma o con `o.total`), la suma de los siete tiene que fallar: se compara con los puntos de la
    matriz (los requisitos que se evalúan)."""
    original = ofertas_simple.build

    def alterada(*args, **kwargs):
        vista = original(*args, **kwargs)
        tarjetas = []
        for t in vista.tarjetas:
            if t.evaluada and t.numero == 1:
                estados = tuple((e, n, dataclasses.replace(c, n=c.n + 1) if e == cuenta.PROB_CUMPLE else c)
                                for e, n, c in t.estados)
                t = dataclasses.replace(t, estados=estados, total_puntos=t.total_puntos + 1)
            tarjetas.append(t)
        return dataclasses.replace(vista, tarjetas=tuple(tarjetas))

    monkeypatch.setattr(ofertas_simple, "build", alterada)
    diferencias = [r for r in control.controlar(caso_siete.user, caso_siete.procedure) if not r.coincide]
    assert any(r.nombre == "Oferta 1: suma de los siete estados" for r in diferencias)
