"""La ficha usa los campos cerrados de la segunda lectura local y la causa nueva de la condición (T-476;
REQ-234, REQ-236; ADR-0104, puntos 9 y decisión 4). Datos INVENTADOS (P4). La frase de la causa nueva es
PROVISORIA, «pendiente de aprobación del responsable»; las frases 11 y 12 son las aprobadas."""

import pytest

from evaluon.assessment import combine, condition
from evaluon.assessment.models import Doubt, Outcome
from evaluon.journey import opinion, opinion_frases, por_hacer
from tests.journey.test_opinion_028 import (  # noqa: F401  (fixture y ayudas del mismo caso)
    CONSTANCIA,
    PERSONAL,
    _vistas,
    caso,
    cita,
    de_oferta,
    punto,
    requisito,
    ver,
    verdicto,
)
from tests.journey.test_opinion_frases_032 import NOMBRE_CS, NOMBRE_PC, NOMBRE_PN

pytestmark = pytest.mark.django_db

ATAQUE = "<script>alert(1)</script> <b>negrita</b> & \"comillas\""


def _contraste(caso, dijo, respuesta, falta, *, verificador=None, needle="constancia de inscripción"):
    facts = {"condiciones": [{"condicion": "Presentar la constancia", "resultado_modelo": dijo}],
             "contraste": {"respuesta": respuesta, "falta": falta, "antes": {"resultado": dijo}}}
    if verificador:
        facts["verificador"] = verificador
    return punto(caso, needle, Outcome.NO_DETERMINADO, Doubt.SIN_CORROBORAR,
                 citas=[("constancia.pdf", CONSTANCIA)],
                 explanation=f"La oferta trae la constancia. El contraste no corroboró la conclusión "
                             f"({respuesta}): {falta}", facts=facts)


def test_req236_el_contraste_local_parcial_dice_la_frase_11(caso):
    """REQ-236 (frase 11): con `facts.contraste.respuesta = parcial` la ficha dice lo mismo que con el
    verificador externo."""
    result = _contraste(caso, "cumple", "parcial", "Falta comprobar la firma del apoderado")
    texto, enlace = cita(caso, "constancia.pdf", CONSTANCIA)
    pagina = texto.split("pág. ")[1].split(" ")[0]
    ver(caso, 20, result,
        f"{NOMBRE_PC}. La lectura concluyó que cumple según constancia.pdf, página {pagina}. La segunda "
        "lectura lo confirmó en parte; no confirmó: Falta comprobar la firma del apoderado.", texto,
        "Qué hacer: abra el original y verifique lo que falta; después confirme o corrija.",
        enlaces=[enlace])


def test_req236_el_contraste_local_no_dice_la_frase_12(caso):
    """REQ-236 (frase 12): con `facts.contraste.respuesta = no` y la primera lectura «no cumple»."""
    result = _contraste(caso, "no_cumple", "no", "La nómina podría estar en un anexo sin leer.")
    texto, enlace = cita(caso, "constancia.pdf", CONSTANCIA)
    pagina = texto.split("pág. ")[1].split(" ")[0]
    ver(caso, 20, result,
        f"{NOMBRE_PN}. La lectura concluyó que no cumple según constancia.pdf, página {pagina}. La "
        "segunda lectura no lo confirmó: La nómina podría estar en un anexo sin leer.", texto,
        "Qué hacer: abra el original y verifique lo que falta; después confirme o corrija.",
        enlaces=[enlace])


def test_req236_si_estan_los_dos_manda_el_verificador_externo(caso):
    """REQ-236: con `facts.verificador` y `facts.contraste` parciales o negativos, dice lo del verificador."""
    result = _contraste(caso, "cumple", "no", "Dijo el contraste local",
                        verificador={"respuesta": "parcial", "falta": "Dijo el verificador externo"})
    frase = opinion.build([result])[result.pk].summary.sentence
    assert "Dijo el verificador externo" in frase and "Dijo el contraste local" not in frase
    assert "lo confirmó en parte" in frase


def test_req236_un_contraste_si_o_un_resultado_viejo_se_ve_como_hoy(caso):
    """REQ-236: sin `facts.contraste` (o con `si`) la ficha es la de hoy: «Primera lectura… Al revisarla…»."""
    viejo = punto(caso, "constancia de inscripción", Outcome.NO_DETERMINADO, Doubt.SIN_CORROBORAR,
                  explanation="La oferta trae los anexos. El contraste no corroboró la conclusión "
                              "(parcial): Falta la firma.",
                  facts={"condiciones": [{"condicion": "x", "resultado_modelo": "cumple"}]})
    con_si = punto(caso, "declaración jurada", Outcome.NO_DETERMINADO, Doubt.SIN_CORROBORAR,
                   explanation="La oferta trae los anexos. El contraste no corroboró la conclusión "
                               "(parcial): Falta la firma.",
                   facts={"condiciones": [{"condicion": "x", "resultado_modelo": "cumple"}],
                          "contraste": {"respuesta": "si", "falta": "", "antes": {"resultado": "cumple"}}})
    for result in (viejo, con_si):
        resumen = opinion.build([result])[result.pk].summary
        assert resumen.sentence == ("Primera lectura: La oferta trae los anexos. Al revisarla contra el "
                                    "texto citado: Falta la firma.")


def test_req236_los_cinco_estados_no_se_mueven_con_el_campo_del_contraste():
    """REQ-236 / REQ-224: `first_conclusion` y el estado de un punto salen igual con o sin `facts.contraste`."""
    con = {"condiciones": [{"resultado_modelo": "cumple"}],
           "contraste": {"respuesta": "no", "falta": "x", "antes": {"resultado": "no_cumple"}}}
    sin = {"condiciones": [{"resultado_modelo": "cumple"}]}
    assert por_hacer.first_conclusion(con) == por_hacer.first_conclusion(sin) == "cumple"
    solo = {"contraste": {"respuesta": "no", "falta": "x", "antes": {"resultado": "cumple"}}}
    assert por_hacer.first_conclusion(solo) == ""


# --- La causa nueva de la condición (REQ-234, ADR-0104 punto 9) -------------------------------------


def _sin_ubicar(caso, condicion="el oferente es MiPyME"):
    dado = verdicto(condicion, condition.ANSWER_NOT_GIVEN, condition.BASIS_READING)
    pair = type("P", (), {"combined": combine.Combined(outcome=combine.OUT_NO_DETERMINADO,
                                                       doubt="sin_dato")})()
    unsure = condition._unsure(pair, dado, condition.WHY_UNLOCATED)
    requisito(caso, "validez de la oferta", "Presentar el certificado MiPyME.", condicion)
    return punto(caso, "certificado MiPyME", unsure.outcome, unsure.doubt, explanation=unsure.explanation,
                 facts=unsure.facts)


def test_req234_causa_de_t476_dice_su_texto_provisorio_y_no_dice_que_no_se_comprobo(caso):
    """REQ-234 (T-476): «Falta saber si este punto aplica.» con el texto PROVISORIO (pendiente de aprobación
    del responsable); sin párrafo mirado no hay línea «Lo que el sistema miró»."""
    result = _sin_ubicar(caso)
    assert opinion_frases.PENDING_NO_CONSTA_SIN_UBICAR == (
        "La lectura no encontró que se dé la condición, pero escribió un párrafo que el sistema no pudo "
        "ubicar en los archivos de la oferta. Indique si el punto rige para esta oferta.")
    bloque = ver(caso, 26, result, f"{NOMBRE_CS}. {opinion_frases.PENDING_NO_CONSTA_SIN_UBICAR}")
    assert "no se comprobó" not in bloque
    view = opinion.build([result])[result.pk]
    assert view.summary.looked is None
    assert opinion.UNKNOWN_CONDITION[condition.WHY_UNLOCATED] in " ".join(
        " ".join(p for p, _ in line.segments) for line in view.missing)
    assert opinion.UNKNOWN_SHORT[condition.WHY_UNLOCATED] in view.phrase


def test_req234_toda_causa_propia_de_la_condicion_tiene_frase_llana_y_corta():
    """REQ-234: cada causa de `condition.WHY_OWN` tiene su frase en `UNKNOWN_CONDITION` y `UNKNOWN_SHORT`."""
    assert set(condition.WHY_OWN) <= set(opinion.UNKNOWN_CONDITION) & set(opinion.UNKNOWN_SHORT)
    for causa in condition.WHY_OWN:
        for frase in (opinion.UNKNOWN_CONDITION[causa], opinion.UNKNOWN_SHORT[causa]):
            assert frase and not opinion.JARGON.search(frase), causa


# --- Escape de HTML (REQ-236, REQ-234) ---------------------------------------------------------------


def _sin_html(bloque):
    assert "<script" not in bloque and "<b>negrita" not in bloque and "</script>" not in bloque
    assert "&lt;script&gt;" in bloque


def test_req236_lo_que_falta_del_contraste_se_escapa(caso):
    """REQ-236: `facts.contraste.falta` con HTML sale escapado en las dos pantallas."""
    result = _contraste(caso, "cumple", "parcial", ATAQUE)
    for bloque in _vistas(caso.client, caso.procedure, result).values():
        _sin_html(bloque)


@pytest.mark.parametrize("tipo", ["oferta", "portal"])
def test_req234_el_parrafo_mirado_y_la_condicion_se_escapan(caso, tipo):
    """REQ-234: el párrafo mirado (con cita de la oferta o del Portal) y el texto de la condición salen
    escapados en las dos pantallas, en la causa con párrafo y en la causa sin ubicar."""
    cita_ = (de_oferta("oferta.pdf", 1, ATAQUE) if tipo == "oferta"
             else {"tipo": "portal", "texto": ATAQUE})
    condicion = "el oferente es <i>MiPyME</i> <script>x()</script>"
    dado = verdicto(condicion, condition.ANSWER_NOT_GIVEN, condition.BASIS_READING)
    dado.looked = [cita_]
    pair = type("P", (), {"combined": combine.Combined(outcome=combine.OUT_NO_DETERMINADO,
                                                       doubt="sin_dato")})()
    unsure = condition._unsure(pair, dado, condition.WHY_LOOKED)
    requisito(caso, "validez de la oferta", "Presentar el certificado MiPyME.", condicion)
    result = punto(caso, "certificado MiPyME", unsure.outcome, unsure.doubt, explanation=unsure.explanation,
                   facts=unsure.facts)
    bloques = _vistas(caso.client, caso.procedure, result)
    for bloque in bloques.values():
        _sin_html(bloque)
        assert "<i>MiPyME" not in bloque and "x()</script>" not in bloque
        assert "&lt;i&gt;MiPyME" in bloque
