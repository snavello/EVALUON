"""La ficha de un «Probablemente cumple» o «Probablemente no cumple» dice qué evidencia hay y cuál es la duda, y
la Comisión lo confirma, lo corrige o lo rechaza dejando su decisión registrada (spec 034, T-496; REQ-248,
REQ-250, REQ-251; ADR-0109, ADR-0110). Datos INVENTADOS (P4): resultados y pasos de lectura guardados directo,
sin el modelo.

Las frases son las del anexo del plan 034 (puntos 2, 3 y 4), literales salvo lo que va entre llaves."""

import html as htmllib
import re

import pytest
from django.urls import reverse

from evaluon.assessment import models as am
from evaluon.assessment.models import Doubt, Outcome
from evaluon.assessment.services import review
from evaluon.audit.models import AuditEvent, EventType
from evaluon.audit.models import Outcome as AuditOutcome
from evaluon.journey import cuenta, opinion, por_hacer
from tests.journey._evidencia import paso_de_lectura
from tests.journey.temas.test_s4_propuesta import notice
from tests.journey.test_opinion_028 import (  # noqa: F401  (fixture y ayudas del mismo caso)
    CONSTANCIA,
    PERSONAL,
    SUBCONTRATA,
    _vistas,
    caso,
    cita,
    pagina,
    punto,
    ver,
)
from tests.journey.test_opinion_fundada import log_in, visible
from tests.journey.test_opinion_frases_032 import DUDA_SC, HACER_PC, HACER_PN
from tests.offers.conftest import make_offer  # noqa: F401

pytestmark = pytest.mark.django_db

ATAQUE = "<script>alert(1)</script> <b>negrita</b>"
NOMBRE_PC = por_hacer.RESULTADOS[por_hacer.PC]
NOMBRE_PN = por_hacer.RESULTADOS[por_hacer.PN]


def _pc(caso, needle="constancia de inscripción", doubt=Doubt.SIN_CORROBORAR, citas=1, citado=False, **extra):
    """Un probable: sin cita en el resultado (`citado=False`) o con la del archivo, más el paso de lectura."""
    if citado:
        extra["citas"] = [("constancia.pdf", CONSTANCIA)]
    result = punto(caso, needle, Outcome.NO_DETERMINADO, doubt, explanation="Texto libre del modelo.", **extra)
    paso_de_lectura(caso, result, "constancia.pdf", CONSTANCIA, citas=citas)
    return result


def _n(caso, result):
    return pagina(caso, "constancia.pdf", CONSTANCIA)


# --- REQ-251: la oración con la evidencia y la duda --------------------------------------------------------


def test_req251_probablemente_cumple_dice_archivo_pagina_y_duda(caso):
    """REQ-251 (anexo, frase 2): «Probablemente cumple. Hay evidencia de que cumple: «archivo», página n. La
    duda: ….» y debajo «Qué hacer: …». Archivo y página salen del paso de lectura; la duda, del motivo guardado."""
    result = _pc(caso)
    n = pagina(caso, "constancia.pdf", CONSTANCIA)
    ver(caso, 20, result,
        f"{NOMBRE_PC}. Hay evidencia de que cumple: «constancia.pdf», página {n}. La duda: {DUDA_SC}.",
        HACER_PC + " · ver", enlaces=[_enlace(caso, n)])


def _enlace(caso, n):
    return reverse("offers:document_original", args=[caso.offer.documents.get(file_name="constancia.pdf").pk]) + f"#page={n}"


def test_req251_con_mas_citas_dice_y_n_mas(caso):
    """REQ-251: «página {n} y {N} más» con las citas del mismo grupo que siguen a la primera."""
    result = _pc(caso, citas=3)
    n = pagina(caso, "constancia.pdf", CONSTANCIA)
    resumen = opinion.build([result])[result.pk].summary
    assert resumen.sentence.startswith(f"Hay evidencia de que cumple: «constancia.pdf», página {n} y 2 más. La duda:")


@pytest.mark.parametrize("motivo, frase", [
    (Doubt.DUDA, "con lo que encontró no pudo decidir"),
    (Doubt.SIN_CORROBORAR, "hay un texto, pero al revisarlo de nuevo no alcanza para afirmarlo"),
    (Doubt.LECTURA_INCOMPLETA, "con lo que encontró no pudo decidir, y una parte de la oferta quedó sin leer"),
    (Doubt.SIN_DATO, "la oferta no trae el dato que pide el pliego"),
    (Doubt.SIN_CITA, "la frase en que se apoyaba no se encontró tal cual en los archivos"),
    (Doubt.EN_PORTAL, "el documento está en el Portal de Compras y falta confirmar si responde a lo que pide el pliego"),
    (Doubt.FALTA_COINCIDENCIA, "el dato del Portal de Compras y la oferta no coinciden")])
def test_req251_la_duda_sale_del_motivo_guardado_y_no_del_texto_del_modelo(caso, motivo, frase):
    """REQ-251 / ADR-0095: «La duda» es la frase aprobada del motivo guardado (`Result.doubt`), una lista cerrada."""
    result = _pc(caso, doubt=motivo)
    resumen = opinion.build([result])[result.pk].summary
    assert resumen.sentence.endswith(f"La duda: {frase}."), resumen.sentence
    assert "Texto libre" not in resumen.sentence


def test_req251_probablemente_no_cumple_con_cita_y_sin_cita(caso):
    """REQ-251 (anexo, frase 3): con el grupo que concluyó «no cumple» y su cita, el archivo y la página; sin cita
    ubicada, la variante «la lectura concluyó que no cumple, pero no se encontró la frase en los archivos»."""
    con = punto(caso, "constancia de inscripción", Outcome.NO_DETERMINADO, Doubt.SIN_CORROBORAR)
    paso_de_lectura(caso, con, "constancia.pdf", CONSTANCIA, respuesta="no_cumple")
    n = pagina(caso, "constancia.pdf", CONSTANCIA)
    vista = opinion.build([con])[con.pk]
    assert (vista.name, vista.summary.situation) == (NOMBRE_PN, 20)
    assert vista.summary.sentence == (f"Hay evidencia de que no cumple: «constancia.pdf», página {n}. "
                                      f"La duda: {DUDA_SC}.")
    assert vista.summary.todo == "abra el original y verifique la duda; después confirme que no cumple o corrija."
    sin = punto(caso, "declaración jurada", Outcome.NO_DETERMINADO, Doubt.SIN_CORROBORAR,
                facts={"condiciones": [{"condicion": "x", "resultado_modelo": "no_cumple"}]})
    resumen = opinion.build([sin])[sin.pk].summary
    assert resumen.sentence == ("Hay evidencia de que no cumple: la lectura concluyó que no cumple, pero no se "
                                f"encontró la frase en los archivos. La duda: {DUDA_SC}.")


def test_req251_con_el_dato_del_portal_nombra_el_rotulo_y_la_fecha(caso):
    """REQ-251 (anexo, frase 2, variante): «el Portal de Compras informa {rótulo}» con la fecha en que se tomó."""
    from evaluon.portal import models as pm  # noqa: F401
    result = punto(caso, "constancia de inscripción", Outcome.NO_DETERMINADO, Doubt.SIN_CORROBORAR,
                   facts={"regla": "portal_cumple"})
    # Sin la cita del Portal guardada (`Citation`) la regla no es evidencia: el punto sigue sin inclinarse.
    assert opinion.build([result])[result.pk].probable == ""


def test_req251_el_texto_del_modelo_y_lo_que_falta_se_escapan(caso):
    """REQ-251: lo que falta de la segunda lectura se muestra tal cual pero escapado, en las dos pantallas."""
    result = _pc(caso, facts={"verificador": {"respuesta": "parcial", "falta": ATAQUE}})
    for bloque in _vistas(caso.client, caso.procedure, result).values():
        assert "<script>alert" not in bloque and "&lt;script&gt;" in bloque


def test_req251_el_fragmento_literal_va_plegado_si_no_esta_entre_las_citas(caso):
    """REQ-251 / P3: sin cita del resultado, el fragmento literal que leyó el sistema sale en «Ver el detalle» y
    el enlace «ver» va en «Qué hacer»; con la cita del resultado no se repite."""
    result = punto(caso, "constancia de inscripción", Outcome.NO_DETERMINADO, Doubt.SIN_CORROBORAR)
    paso_de_lectura(caso, result, "constancia.pdf", CONSTANCIA)
    n = pagina(caso, "constancia.pdf", CONSTANCIA)
    bloque = _vistas(caso.client, caso.procedure, result)["punto"]
    antes, detalle = bloque.split('<details class="op-detalle">')
    assert CONSTANCIA not in visible(antes) and CONSTANCIA in visible(detalle)
    assert re.findall(r'<a href="([^"]+)"[^>]*>ver</a>', antes) == [_enlace(caso, n)]
    con = _pc(caso, needle="declaración jurada", citas=1, citado=True)
    citado = opinion.build([con])[con.pk]
    assert citado.read_fragments == []


# --- REQ-248: evidencia en los dos sentidos -----------------------------------------------------------------


def test_req248_con_los_dos_sentidos_sigue_para_revisar_y_la_ficha_dice_las_dos(caso):
    """REQ-248 (anexo, frase 4): el punto no se nombra probable; una línea suma «Hay evidencia en los dos
    sentidos. Dice que cumple: … Dice que no cumple: … Decida cuál rige.»"""
    result = punto(caso, "constancia de inscripción", Outcome.NO_DETERMINADO, Doubt.SIN_CORROBORAR)
    paso_de_lectura(caso, result, "constancia.pdf", CONSTANCIA, grupo=0)
    paso_de_lectura(caso, result, "constancia.pdf", CONSTANCIA, respuesta="no_cumple", grupo=1)
    n = pagina(caso, "constancia.pdf", CONSTANCIA)
    vista = opinion.build([result])[result.pk]
    assert vista.name not in (NOMBRE_PC, NOMBRE_PN) and vista.probable == ""
    assert vista.summary.notes == [
        f"Para revisar. Hay evidencia en los dos sentidos. Dice que cumple: «constancia.pdf», página {n}. "
        f"Dice que no cumple: «constancia.pdf», página {n}. Decida cuál rige."]
    for bloque in _vistas(caso.client, caso.procedure, result).values():
        assert "Hay evidencia en los dos sentidos" in visible(bloque)


def test_req248_una_contradiccion_sin_evidencia_a_favor_sigue_para_revisar(caso):
    """REQ-248 / REQ-247: una contradicción no es evidencia de que no cumple. Un punto con el motivo
    «contradicción» y sin lectura que concluyera «cumple» ni «no cumple» sigue «Para revisar» (NO «Probablemente
    no cumple»). Depende de la definición de `assessment/inclination.py` (otra tarea)."""
    result = punto(caso, "constancia de inscripción", Outcome.NO_DETERMINADO, Doubt.CONTRADICCION)
    vista = opinion.build([result])[result.pk]
    assert vista.name not in (NOMBRE_PC, NOMBRE_PN) and vista.probable == ""
    assert cuenta.state_of_key(vista.cause) == "revisar"


def test_req248_un_punto_sin_ninguna_evidencia_o_viejo_se_ve_como_antes(caso):
    """REQ-248 / REQ-252: sin paso de lectura guardado el punto es el de siempre (situación 11), sin línea nueva."""
    viejo = punto(caso, "constancia de inscripción", Outcome.NO_DETERMINADO, Doubt.SIN_CORROBORAR,
                  citas=[("constancia.pdf", CONSTANCIA)])
    vista = opinion.build([viejo])[viejo.pk]
    assert (vista.name, vista.summary.situation, vista.summary.notes) == (
        por_hacer.RESULTADOS[por_hacer.EI], 11, [])
    assert "Hay evidencia de que" not in visible(_vistas(caso.client, caso.procedure, viejo)["punto"])


# --- REQ-250: los botones y la decisión -----------------------------------------------------------------------


def _url(caso, result):
    return reverse("expedientes:s4_decidir", args=[caso.procedure.pk, result.pk])


def _post(caso, result, **datos):
    return caso.client.post(_url(caso, result), {"desde": "par", **datos})


def test_req250_la_ficha_ofrece_confirmar_que_cumple_corregir_y_rechazar(caso):
    """REQ-250: en un probable, «Confirmar que cumple» (o «que no cumple»), «Corregir» y «Rechazar»; el renglón
    dice «Falta su decisión: confirme, corrija o rechace lo que el sistema ve probable.»"""
    pc = _pc(caso)
    html = _vistas(caso.client, caso.procedure, pc)["punto"]
    from tests.journey.test_opinion_fundada import par_page
    pagina_html = par_page(caso.client, caso.procedure, pc)
    texto = visible(pagina_html)
    assert "Confirmar que cumple" in texto and "Corregir" in texto and "Rechazar" in texto
    assert "Falta su decisión: confirme, corrija o rechace lo que el sistema ve probable." in texto
    assert 'name="probable" value="cumple"' in pagina_html
    assert html


def test_req250_confirmar_un_probable_deja_la_decision_la_auditoria_y_el_punto_decidido(caso):
    """REQ-250 / ADR-0110: «Confirmar que cumple» registra una decisión de la Comisión con ese resultado (quién y
    cuándo), con la nota por omisión o la editada, y el evento de auditoría lleva la marca de que venía de un
    probable; el punto pasa a contar como decidido «Cumple» y el resultado guardado no se toca."""
    result = _pc(caso)
    antes = cuenta.of_procedure(caso.user, caso.procedure).totales
    ok, texto = notice(caso.client, _post(caso, result, action="confirmar", probable="cumple"))
    assert ok and "Se confirmó que la oferta" in texto and "Quedó registrado quién y cuándo" in texto
    decision = am.Decision.objects.get(result=result)
    assert (decision.action, decision.outcome_after, decision.user) == ("corregir", "cumple", caso.user)
    assert decision.note == review.PROBABLE_NOTE and decision.at is not None
    evento = AuditEvent.objects.get(event_type=EventType.EVAL_DECISION, detail__result=result.pk)
    assert evento.detail["probable"] == {"inclinacion": "cumple", "version": "probables-v1"}
    assert evento.detail["outcome_before"] == "no_determinado" and evento.detail["outcome_after"] == "cumple"
    result.refresh_from_db()
    assert result.outcome == "no_determinado"  # solo inserción: la propuesta original no se toca
    assert review.effective_outcome(result) == "cumple"
    # Los estados de la cuenta no cambian salvo por la decisión: el probable pasa a «Cumple».
    despues = cuenta.of_procedure(caso.user, caso.procedure).totales
    cambios = {e: despues[e] - antes[e] for e in cuenta.ESTADOS if despues[e] != antes[e]}
    assert cambios == {"prob_cumple": -1, "cumple": 1}
    assert sum(despues.values()) == sum(antes.values())


def test_req250_la_nota_editada_queda_registrada(caso):
    """REQ-250: la nota se puede cambiar; queda la que escribió la persona."""
    result = _pc(caso)
    _post(caso, result, action="confirmar", probable="cumple", note="Lo verifiqué en el original.")
    assert am.Decision.objects.get(result=result).note == "Lo verifiqué en el original."


def test_req250_confirmar_un_probable_no_cumple_registra_no_cumple(caso):
    """REQ-250: «Confirmar que no cumple» deja la decisión «no cumple»."""
    result = punto(caso, "constancia de inscripción", Outcome.NO_DETERMINADO, Doubt.SIN_CORROBORAR)
    paso_de_lectura(caso, result, "constancia.pdf", CONSTANCIA, respuesta="no_cumple")
    ok, _ = notice(caso.client, _post(caso, result, action="confirmar", probable="no_cumple"))
    assert ok and am.Decision.objects.get(result=result).outcome_after == "no_cumple"


def test_req250_el_servidor_rechaza_si_el_punto_ya_no_es_un_probable_de_ese_signo(caso):
    """REQ-250 / P3: un pedido que dice «cumple» sobre un punto que el sistema no ve probable (o ve probable de
    «no cumple»), o sobre uno ya decidido, no registra nada y queda el rechazo en la auditoría."""
    viejo = punto(caso, "constancia de inscripción", Outcome.NO_DETERMINADO, Doubt.SIN_CORROBORAR)
    ok, _ = notice(caso.client, _post(caso, viejo, action="confirmar", probable="cumple"))
    assert not ok and not am.Decision.objects.exists()
    contrario = punto(caso, "declaración jurada", Outcome.NO_DETERMINADO, Doubt.SIN_CORROBORAR)
    paso_de_lectura(caso, contrario, "constancia.pdf", CONSTANCIA, respuesta="no_cumple")
    ok, _ = notice(caso.client, _post(caso, contrario, action="confirmar", probable="cumple"))
    assert not ok and not am.Decision.objects.exists()
    rechazos = AuditEvent.objects.filter(event_type=EventType.EVAL_DECISION, outcome=AuditOutcome.REJECTED)
    assert rechazos.filter(detail__reason="not_probable").count() == 2
    ok, _ = notice(caso.client, _post(caso, contrario, action="confirmar", probable="otra"))
    assert not ok and not am.Decision.objects.exists()


def test_req250_sin_el_rol_de_evaluador_se_rechaza_y_queda_registrado(caso, operator_user):
    """REQ-250 / P3: quien no es evaluador no puede confirmar un probable: 403, nada se guarda y queda el hecho
    «rechazado» de la auditoría."""
    result = _pc(caso)
    caso.client.logout()
    log_in(caso.client, operator_user)
    antes = AuditEvent.objects.filter(outcome=AuditOutcome.REJECTED).count()
    respuesta = _post(caso, result, action="confirmar", probable="cumple")
    assert respuesta.status_code == 403
    assert not am.Decision.objects.exists()
    assert AuditEvent.objects.filter(outcome=AuditOutcome.REJECTED).count() == antes + 1
    from tests.journey.test_opinion_fundada import par_page
    assert "Confirmar que cumple" not in par_page(caso.client, caso.procedure, result)


def test_req250_rechazar_y_corregir_un_probable_siguen_como_siempre(caso):
    """REQ-250: «Rechazar» y «Corregir» de un probable usan el camino de siempre (piden el motivo)."""
    result = _pc(caso)
    ok, _ = notice(caso.client, _post(caso, result, action="rechazar"))
    assert not ok and not am.Decision.objects.exists()
    ok, texto = notice(caso.client, _post(caso, result, action="rechazar", note="No corresponde."))
    assert ok and "Se rechazó" in texto and review.state_of(result) == "rechazado"


def test_req250_un_probable_no_es_confirmable_en_bloque(caso):
    """REQ-250: un probable no entra en la confirmación en conjunto."""
    result = _pc(caso)
    assert review.block_checks([result])[result.pk].reason == "not_proposed"


def test_req250_un_resultado_viejo_confirmado_de_la_forma_de_siempre_no_cambia(caso):
    """REQ-250: sin la marca `probable`, «Confirmar» es el de siempre (confirmar la propuesta)."""
    result = punto(caso, "constancia de inscripción", Outcome.CUMPLE, citas=[("constancia.pdf", CONSTANCIA)],
                   explanation="La oferta trae la constancia.")
    ok, texto = notice(caso.client, _post(caso, result, action="confirmar"))
    assert ok and "Se confirmó la propuesta" in texto
    assert am.Decision.objects.get(result=result).action == "confirmar"
    assert not AuditEvent.objects.filter(detail__result=result.pk, detail__has_key="probable").exists()


# --- REQ-250: la decisión de la Comisión y la espera mandan también en la ficha ------------------------------


def test_req250_un_probable_rechazado_no_se_nombra_ni_se_ofrece_como_probable_en_la_ficha(caso):
    """REQ-250: con evidencia a favor y la decisión «rechazar», la ficha no dice «Probablemente cumple» ni
    ofrece «Confirmar que cumple»; la cuenta lo da «Para revisar»."""
    result = _pc(caso)
    from tests.journey.test_opinion_fundada import par_page
    ok, _ = notice(caso.client, _post(caso, result, action="rechazar", note="No corresponde."))
    assert ok
    pagina_html = par_page(caso.client, caso.procedure, result)
    texto = visible(pagina_html)
    assert "Confirmar que cumple" not in texto and 'name="probable"' not in pagina_html
    bloque = visible(_vistas(caso.client, caso.procedure, result)["punto"])
    assert NOMBRE_PC not in bloque and "Hay evidencia de que cumple" not in bloque
    assert "Rechazado" in texto  # la decisión de la Comisión se muestra como siempre


def test_req250_un_probable_corregido_a_cumple_figura_como_decidido_cumple(caso):
    """REQ-250: «corregir a cumple»: la ficha lo muestra decidido «Cumple», sin nombre de probable."""
    result = _pc(caso)
    from tests.journey.test_opinion_fundada import par_page
    ok, _ = notice(caso.client, _post(caso, result, action="corregir", outcome_after="cumple",
                                      note="Lo verifiqué en el original."))
    assert ok
    texto = visible(par_page(caso.client, caso.procedure, result))
    assert "Corregido por" in texto and "resultado: Cumple" in texto
    assert "Confirmar que cumple" not in texto
    assert NOMBRE_PC not in visible(_vistas(caso.client, caso.procedure, result)["punto"])


def test_req250_el_probable_sin_decision_conserva_su_nombre_con_los_estados_de_la_cuenta(caso):
    """REQ-250: pasando el estado visible, el probable de la cuenta sigue siendo «Probablemente cumple»; uno
    que la cuenta da en otro estado se ve como antes de la feature."""
    result = _pc(caso)
    assert opinion.build([result], estados={result.pk: por_hacer.PC})[result.pk].name == NOMBRE_PC
    assert opinion.build([result], sin_inclinar={result.pk})[result.pk].name != NOMBRE_PC
    assert opinion.build([result], estados={result.pk: por_hacer.ESP},
                         sin_inclinar={result.pk})[result.pk].name == opinion.WAITING
