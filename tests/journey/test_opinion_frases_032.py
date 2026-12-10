"""La ficha del punto dice lo que decidieron las reglas de la feature 032 (T-470; REQ-233 a REQ-239;
ADR-0104, decisión 8: las frases 6 a 13 aprobadas por el responsable, literales).

Datos INVENTADOS (P4). Cada test arma el resultado guardado con los `facts` de la regla que lo produjo y
lee la ficha en sus dos pantallas (el panel del Cuadro y la página del punto). Lo que no tiene frase
aprobada (la causa `no_consta_con_texto_mirado` y la línea de las normas dadas) se prueba con su texto
provisorio, rotulado «pendiente de aprobación del responsable».
"""

import pytest

from evaluon.assessment import combine, condition, not_applicable
from evaluon.assessment import models as am
from evaluon.assessment.models import Doubt, Outcome
from evaluon.assessment.presentation import (
    FORM_DESK, FORM_ELECTRONIC, RULE_PORTAL_DESK, RULE_PORTAL_ELECTRONIC)
from evaluon.journey import opinion, opinion_frases, por_hacer
from tests.journey.test_opinion_028 import (  # noqa: F401  (fixture y ayudas del mismo caso)
    CONSTANCIA,
    PERSONAL,
    SUBCONTRATA,
    a_la_vista,
    caso,
    cita,
    de_oferta,
    punto,
    requisito,
    ver,
    verdicto,
    _vistas,
)
from tests.journey._evidencia import evidencia, paso_de_lectura
from tests.journey.test_opinion_fundada import visible

pytestmark = pytest.mark.django_db

NOMBRE_SD = por_hacer.RESULTADOS[por_hacer.NE]
NOMBRE_CS = por_hacer.RESULTADOS[por_hacer.CS]
NOMBRE_PC = por_hacer.RESULTADOS[por_hacer.PC]
NOMBRE_PN = por_hacer.RESULTADOS[por_hacer.PN]
ELECTRONICA = "Requiere adjuntar documentación electrónica"


def lista_portal(*formas):
    """`facts.requisitos_portal` de la regla de presentación: sección, número y forma de cada uno."""
    secciones = ("administrativos", "tecnicos", "economicos")
    return [{"seccion": secciones[i % 3], "numero": i + 1, "forma": forma}
            for i, forma in enumerate(formas)]


# --- Frase 6 y 7: la presentación por el Portal (REQ-233, REQ-236) ---------------------------------


def test_req236_frase_6_el_portal_no_pide_papel_dice_cuantos_requisitos_lista(caso):
    """REQ-233 (frase 6): «Cumple.» con la cantidad de requisitos que lista el Portal; nada sale vacío."""
    result = punto(caso, "garantía de mantenimiento", Outcome.CUMPLE, explanation="Inventado.",
                   facts={"regla": RULE_PORTAL_ELECTRONIC,
                          "requisitos_portal": lista_portal(*[FORM_ELECTRONIC] * 3)})
    ver(caso, 21, result,
        f'Cumple. El Portal no pide presentar nada en Mesa de Entrada: los 3 requisitos que lista dicen '
        f'"{ELECTRONICA}".')


def test_req236_frase_6_con_un_solo_requisito_va_en_singular(caso):
    """REQ-233 (frase 6): con un solo requisito listado no dice «los 1 requisitos»."""
    result = punto(caso, "garantía de mantenimiento", Outcome.CUMPLE, explanation="Inventado.",
                   facts={"regla": RULE_PORTAL_ELECTRONIC,
                          "requisitos_portal": lista_portal(FORM_ELECTRONIC)})
    ver(caso, 21, result,
        f'Cumple. El Portal no pide presentar nada en Mesa de Entrada: el requisito que lista dice '
        f'"{ELECTRONICA}".')


def test_req236_frase_7_el_portal_pide_papel_nombra_el_requisito(caso):
    """REQ-233 (frase 7): el requisito del Portal que pide Mesa de Entrada, con su sección y su número, y
    la pregunta; el nombre del punto es el de siempre (no se inventa otro)."""
    result = punto(caso, "garantía de mantenimiento", Outcome.NO_DETERMINADO, Doubt.SIN_DATO,
                   explanation="Inventado.",
                   facts={"regla": RULE_PORTAL_DESK,
                          "requisitos_portal": lista_portal(FORM_ELECTRONIC, FORM_DESK)})
    ver(caso, 22, result,
        f"{NOMBRE_SD}. El Portal pide presentar en Mesa de Entrada el requisito técnico 2. "
        "¿Consta esa presentación?", "Qué hacer: responda la pregunta del punto.")


def test_req236_frase_7_con_varios_requisitos_los_une_con_y(caso):
    """REQ-233 (frase 7): si son varios, unidos con « y »."""
    result = punto(caso, "garantía de mantenimiento", Outcome.NO_DETERMINADO, Doubt.SIN_DATO,
                   explanation="Inventado.",
                   facts={"regla": RULE_PORTAL_DESK,
                          "requisitos_portal": lista_portal(FORM_DESK, FORM_ELECTRONIC, FORM_DESK)})
    ver(caso, 22, result,
        f"{NOMBRE_SD}. El Portal pide presentar en Mesa de Entrada el requisito administrativo 1 y "
        "el requisito económico 3. ¿Consta esa presentación?", "Qué hacer: responda la pregunta del punto.")


def test_req236_frase_7_una_seccion_desconocida_se_dice_con_su_nombre(caso):
    """REQ-233 (frase 7): una sección que no es una de las tres se dice «el requisito N de la sección «…»»."""
    lista = [{"seccion": "otra parte", "numero": 4, "forma": FORM_DESK}]
    result = punto(caso, "garantía de mantenimiento", Outcome.NO_DETERMINADO, Doubt.SIN_DATO,
                   explanation="Inventado.", facts={"regla": RULE_PORTAL_DESK, "requisitos_portal": lista})
    assert opinion.build([result])[result.pk].summary.sentence == (
        "El Portal pide presentar en Mesa de Entrada el requisito 4 de la sección «otra parte». "
        "¿Consta esa presentación?")


# --- Frase 8: «No aplica» aunque la lectura había concluido «cumple» (REQ-235) ----------------------


def _no_aplica(caso, condicion, citas, propia, needle="nómina de subcontratistas"):
    dado = verdicto(condicion, condition.ANSWER_NOT_GIVEN, condition.BASIS_QUOTE, citas=citas)
    registro = dado.record()
    if propia is not None:
        registro["lectura_propia"] = propia
    requisito(caso, "declaración jurada", "Presentar la nómina de subcontratistas.", condicion)
    return punto(caso, needle, Outcome.CUMPLE, explanation="No aplica: …",
                 facts={"regla": not_applicable.CONDITION_RULE, "aplica": False,
                        "condicion_verificada": registro})


def test_req235_frase_8_no_aplica_con_la_oferta_que_dice_que_no(caso):
    """REQ-235 (frase 8): «la oferta dice que no» y que la lectura había concluido que cumple."""
    result = _no_aplica(caso, "el oferente subcontrata", [de_oferta("oferta.pdf", 1, PERSONAL)],
                        {"resultado": "cumple", "citas": 0})
    linea, enlace = cita(caso, "oferta.pdf", PERSONAL)
    ver(caso, 23, result,
        "No aplica. Este punto rige solo si se da la condición «el oferente subcontrata», y la oferta dice que no. La lectura "
        "del requisito había concluido que cumple.", linea, enlaces=[enlace])


def test_req235_frase_8_no_aplica_con_el_dato_del_portal(caso):
    """REQ-235 (frase 8): «el Portal muestra que no» cuando la condición se fundó en un dato del Portal."""
    portal = {"tipo": "portal", "texto": "El Portal informa la cotización de todos los renglones."}
    result = _no_aplica(caso, "el oferente cotiza una parte", [portal], {"resultado": "cumple", "citas": 1})
    ver(caso, 23, result,
        "No aplica. Este punto rige solo si se da la condición «el oferente cotiza una parte», y el Portal muestra que no. La "
        "lectura del requisito había concluido que cumple.",
        "«El Portal informa la cotización de todos los renglones.» · Portal de Compras")


def test_req235_frase_8_condicion_con_mayuscula_va_entre_comillas(caso):
    """REQ-235 (frase 8): la condición que empieza con mayúscula se dice «se da la condición «…»»."""
    result = _no_aplica(caso, "En caso de subcontratar parte del servicio",
                        [de_oferta("oferta.pdf", 1, PERSONAL)], {"resultado": "cumple", "citas": 0})
    linea, enlace = cita(caso, "oferta.pdf", PERSONAL)
    ver(caso, 23, result,
        "No aplica. Este punto rige solo si se da la condición «En caso de subcontratar parte del "
        "servicio», y la oferta dice que no. La lectura del requisito había concluido que cumple.",
        linea, enlaces=[enlace])


def test_req235_no_aplica_sin_lectura_que_concluyera_cumple_sigue_como_hoy(caso):
    """REQ-235: sin `lectura_propia` de conclusión «cumple» (un resultado viejo o una lectura sin
    conclusión) la ficha es la de siempre (situación 7)."""
    result = _no_aplica(caso, "el oferente subcontrata", [de_oferta("oferta.pdf", 1, PERSONAL)],
                        {"resultado": "no_determinado", "citas": 1})
    linea, enlace = cita(caso, "oferta.pdf", PERSONAL)
    ver(caso, 7, result, "No aplica. Este punto rige solo si se da la condición «el oferente subcontrata», y esta oferta "
        "dice que no.", linea, enlaces=[enlace])
    registro = verdicto("el oferente subcontrata", condition.ANSWER_NOT_GIVEN, condition.BASIS_QUOTE,
                        citas=[de_oferta("oferta.pdf", 1, PERSONAL)]).record()  # sin `lectura_propia`
    sin = punto(caso, "nómina de subcontratistas", Outcome.CUMPLE, explanation="No aplica: …",
                facts={"regla": not_applicable.CONDITION_RULE, "aplica": False,
                       "condicion_verificada": registro})
    assert opinion.build([sin])[sin.pk].summary.situation == 7


# --- Frase 9: la condición no se da pero la lectura dijo «no cumple» (REQ-235, H-465-1) --------------


def _contradice(caso, citas, condicion="el oferente subcontrata"):
    dado = verdicto(condicion, condition.ANSWER_NOT_GIVEN, condition.BASIS_QUOTE, citas=citas)
    pair = type("P", (), {"combined": combine.Combined(outcome=combine.OUT_NO_CUMPLE)})()
    unsure = condition._unsure(pair, dado, condition.WHY_CONTRADICTS)
    requisito(caso, "declaración jurada", "Presentar la nómina de subcontratistas.", condicion)
    return punto(caso, "nómina de subcontratistas", unsure.outcome, unsure.doubt,
                 explanation=unsure.explanation, facts=unsure.facts)


def test_req235_frase_9_la_lectura_dice_no_cumple_y_la_condicion_no_se_da(caso):
    """REQ-235 (frase 9): «Falta saber si este punto aplica.», quién muestra que la condición no se da y
    que la lectura concluyó que no cumple; la frase pide que indique si el punto rige."""
    result = _contradice(caso, [de_oferta("oferta.pdf", 1, PERSONAL)])
    linea, enlace = cita(caso, "oferta.pdf", PERSONAL)
    bloque = ver(
        caso, 24, result,
        f"{NOMBRE_CS}. La oferta dice que la condición no se da, pero la lectura concluyó que no cumple. "
        "Indique si el punto rige para esta oferta.", linea, enlaces=[enlace])
    assert "no se comprobó" not in visible(bloque)  # H-465-1: la condición sí se comprobó


def test_req235_frase_9_con_el_dato_del_portal(caso):
    """REQ-235 (frase 9): «El Portal muestra que la condición no se da…»."""
    portal = {"tipo": "portal", "texto": "El Portal informa la cotización de todos los renglones."}
    result = _contradice(caso, [portal], "el oferente cotiza una parte")
    ver(caso, 24, result,
        f"{NOMBRE_CS}. El Portal muestra que la condición no se da, pero la lectura concluyó que no "
        "cumple. Indique si el punto rige para esta oferta.",
        "«El Portal informa la cotización de todos los renglones.» · Portal de Compras")


def test_req235_toda_causa_de_no_saber_la_condicion_tiene_frase_llana_y_corta():
    """REQ-235 (H-465-2): la causa de `condition.WHY_OWN` (que vive fuera de `WHY`) y la de T-475 tienen su
    frase en `UNKNOWN_CONDITION` y su frase corta en `UNKNOWN_SHORT`, sin jerga."""
    propias = set(condition.WHY_OWN) | {opinion_frases.WHY_NO_CONSTA_MIRADO}
    assert propias <= set(opinion.UNKNOWN_CONDITION)
    assert propias <= set(opinion.UNKNOWN_SHORT)
    assert set(condition.WHY) | propias <= set(opinion.UNKNOWN_CONDITION)
    for causa in propias:
        for frase in (opinion.UNKNOWN_CONDITION[causa], opinion.UNKNOWN_SHORT[causa]):
            assert frase and not opinion.JARGON.search(frase), causa
    assert "no se comprobó" not in opinion.UNKNOWN_CONDITION[condition.WHY_CONTRADICTS]


def test_req235_frase_9_el_detalle_dice_por_que_no_se_pudo_saber_sin_decir_que_no_se_comprobo(caso):
    """REQ-235 (H-465-1): «Qué falta» y la frase bajo el nombre nombran la causa verdadera."""
    result = _contradice(caso, [de_oferta("oferta.pdf", 1, PERSONAL)])
    view = opinion.build([result])[result.pk]
    dicho = " ".join(" ".join(p for p, _ in line.segments) for line in view.missing)
    assert opinion.UNKNOWN_CONDITION[condition.WHY_CONTRADICTS] in dicho
    assert opinion.UNKNOWN_SHORT[condition.WHY_CONTRADICTS] in view.phrase
    assert "no se comprobó" not in dicho and "no se comprobó" not in view.phrase


# --- Frase 10: lo que el sistema miró (REQ-234) y la causa de T-475 --------------------------------


def _mirado(caso, citas=(), **extra):
    dado = verdicto("el oferente es MiPyME", condition.ANSWER_NOT_GIVEN, condition.BASIS_READING)
    registro = dado.record()
    registro["texto_mirado"] = list(citas)
    registro.update(extra)
    requisito(caso, "validez de la oferta", "Presentar el certificado MiPyME.", "el oferente es MiPyME")
    return registro


def test_req234_frase_10_bajo_la_opinion_dice_que_miro_con_su_archivo_y_pagina(caso):
    """REQ-234 (frase 10): «Lo que el sistema miró: «párrafo», archivo y página n.» con el enlace «ver»;
    la opinión de arriba no cambia."""
    registro = _mirado(caso, [de_oferta("oferta.pdf", 1, PERSONAL)])
    result = punto(caso, "certificado MiPyME", Outcome.CUMPLE, explanation="No aplica: …",
                   facts={"regla": not_applicable.CONDITION_RULE, "aplica": False,
                          "condicion_verificada": registro})
    linea, enlace = cita(caso, "oferta.pdf", PERSONAL)
    pagina = linea.split("pág. ")[1].split(" ")[0]
    ver(caso, 8, result,
        "No aplica. Este punto rige solo si se da la condición «el oferente es MiPyME», y nada en la oferta dice que sea así.",
        f"Lo que el sistema miró: «{PERSONAL}», oferta.pdf y página {pagina} · ver", enlaces=[enlace])


def test_req234_frase_10_sin_enlace_cierra_con_punto(caso):
    """REQ-234 (frase 10): sin el enlace «ver» (quien no puede abrir el original) la frase cierra con punto."""
    from django.template.loader import render_to_string
    registro = _mirado(caso, [de_oferta("oferta.pdf", 1, PERSONAL)])
    result = punto(caso, "certificado MiPyME", Outcome.CUMPLE, explanation="No aplica: …",
                   facts={"regla": not_applicable.CONDITION_RULE, "aplica": False,
                          "condicion_verificada": registro})
    view = opinion.build([result])[result.pk]
    html = render_to_string("journey/_opinion.html", {"o": view, "sin_original": True})
    assert f"oferta.pdf y página 1.</p>" in html and "· ver" not in html


def test_req234_frase_10_sin_texto_mirado_no_hay_linea(caso):
    """REQ-234: sin `texto_mirado` la ficha es la de siempre."""
    registro = _mirado(caso)
    registro.pop("texto_mirado")
    result = punto(caso, "certificado MiPyME", Outcome.CUMPLE, explanation="No aplica: …",
                   facts={"regla": not_applicable.CONDITION_RULE, "aplica": False,
                          "condicion_verificada": registro, "documentos_leidos": ["oferta.pdf"]})
    for bloque in _vistas(caso.client, caso.procedure, result).values():
        assert "Lo que el sistema miró" not in visible(bloque)
    assert opinion.build([result])[result.pk].summary.looked is None


def test_req234_causa_de_t475_no_consta_con_texto_mirado_dice_su_texto_provisorio_y_lo_que_miro(caso):
    """REQ-234 (T-475): el texto de esta causa es PROVISORIO, pendiente de aprobación del responsable; sale
    con la frase 10 debajo."""
    registro = _mirado(caso, [de_oferta("oferta.pdf", 1, PERSONAL)])
    registro.update({"respuesta": condition.ANSWER_UNKNOWN,
                     "por_que_no_se_sabe": opinion_frases.WHY_NO_CONSTA_MIRADO})
    result = punto(caso, "certificado MiPyME", Outcome.NO_DETERMINADO, Doubt.SIN_DATO,
                   explanation="Inventado.",
                   facts={"regla": condition.RULE_UNSURE, "condicion_verificada": registro})
    linea, enlace = cita(caso, "oferta.pdf", PERSONAL)
    pagina = linea.split("pág. ")[1].split(" ")[0]
    assert opinion_frases.PENDING_NO_CONSTA_MIRADO == (
        "La lectura no encontró que se dé la condición, pero copió un párrafo de la oferta que conviene "
        "mirar. Indique si el punto rige para esta oferta.")
    ver(caso, 25, result, f"{NOMBRE_CS}. {opinion_frases.PENDING_NO_CONSTA_MIRADO}",
        f"Lo que el sistema miró: «{PERSONAL}», oferta.pdf y página {pagina} · ver", enlaces=[enlace])


# --- Frases 11 y 12: «probablemente cumple» con la respuesta de la segunda lectura (REQ-236) --------


DUDA_SC = "hay un texto, pero al revisarlo de nuevo no alcanza para afirmarlo"
HACER_PC = "Qué hacer: abra el original y verifique la duda; después confirme que cumple o corrija."
HACER_PN = "Qué hacer: abra el original y verifique la duda; después confirme que no cumple o corrija."


def _probable(caso, dijo, respuesta, falta, needle="constancia de inscripción", con_lectura=True):
    """T-496: un probable es el que tiene su paso de lectura guardado (la evidencia sale de ahí, no de
    `facts`); `con_lectura=False` arma el resultado viejo, sin ese paso."""
    verificador = {"respuesta": respuesta, "razonamiento": "Inventado."}
    if falta is not None:
        verificador["falta"] = falta
    result = _punto_probable(caso, dijo, respuesta, verificador, needle)
    if con_lectura:
        paso_de_lectura(caso, result, "constancia.pdf", CONSTANCIA, respuesta=dijo)
    return result


def _punto_probable(caso, dijo, respuesta, verificador, needle):
    return punto(
        caso, needle, Outcome.NO_DETERMINADO, Doubt.SIN_CORROBORAR, citas=[("constancia.pdf", CONSTANCIA)],
        explanation="La oferta trae la constancia. El verificador externo no corroboró la conclusión "
                    f"({respuesta}): Inventado.",
        facts={"condiciones": [{"condicion": "Presentar la constancia", "resultado_modelo": dijo}],
               "verificador": verificador})


def test_req236_frase_11_la_segunda_lectura_lo_confirmo_en_parte(caso):
    """REQ-236 (frase 11): «La lectura concluyó que cumple según archivo, página n. La segunda lectura lo
    confirmó en parte; no confirmó: …». Lo que falta se muestra tal cual."""
    result = _probable(caso, "cumple", "parcial", "Falta comprobar la firma del apoderado")
    texto, enlace = cita(caso, "constancia.pdf", CONSTANCIA)
    pagina = texto.split("pág. ")[1].split(" ")[0]
    ver(caso, 20, result,
        f"{NOMBRE_PC}. Hay evidencia de que cumple: «constancia.pdf», página {pagina}. La duda: {DUDA_SC}. "
        "La segunda lectura lo confirmó en parte; no confirmó: Falta comprobar la firma del apoderado.",
        texto, HACER_PC, enlaces=[enlace])


def test_req236_frase_12_la_segunda_lectura_no_lo_confirmo(caso):
    """REQ-236 (frase 12): «… La segunda lectura no lo confirmó: …»; con la primera lectura «no cumple»
    dice «no cumple»."""
    result = _probable(caso, "no_cumple", "no", "La nómina podría estar en un anexo sin leer.")
    texto, enlace = cita(caso, "constancia.pdf", CONSTANCIA)
    pagina = texto.split("pág. ")[1].split(" ")[0]
    ver(caso, 20, result,
        f"{NOMBRE_PN}. Hay evidencia de que no cumple: «constancia.pdf», página {pagina}. La duda: "
        f"{DUDA_SC}. La segunda lectura no lo confirmó: La nómina podría estar en un anexo sin leer.",
        texto, HACER_PN, enlaces=[enlace])


@pytest.mark.parametrize("respuesta, cierre", [
    ("parcial", "La segunda lectura lo confirmó en parte y no dijo qué parte."),
    ("no", "La segunda lectura no lo confirmó y no dijo qué parte.")])
def test_req236_sin_falta_guardado_termina_diciendo_que_no_dijo_que_parte(caso, respuesta, cierre):
    """REQ-236: sin `falta` guardado (ausente o vacío), «… y no dijo qué parte.»."""
    for falta, needle in ((None, "constancia de inscripción"), ("  ", "declaración jurada")):
        result = _probable(caso, "cumple", respuesta, falta, needle=needle)
        resumen = opinion.build([result])[result.pk].summary
        assert resumen.sentence.endswith(cierre), resumen.sentence
        assert "no confirmó:" not in resumen.sentence


def test_req236_lo_que_falta_se_muestra_sin_decidir_nada(caso):
    """REQ-236 / ADR-0095: `falta` se muestra tal cual y no decide: el nombre y la situación son los mismos
    con cualquier texto, y los montos van con formato local."""
    uno = _probable(caso, "cumple", "parcial", "Falta el monto de 15000.50 pesos")
    dos = _probable(caso, "cumple", "parcial", "No se sabe", needle="declaración jurada")
    a, b = (opinion.build([r])[r.pk] for r in (uno, dos))
    assert (a.name, a.summary.situation) == (b.name, b.summary.situation) == (NOMBRE_PC, 20)
    assert "15.000,50" in a.summary.sentence


def test_req236_sin_la_respuesta_cerrada_del_verificador_no_hay_linea_de_segunda_lectura(caso):
    """REQ-236 / REQ-251: un probable que no trae `facts.verificador.respuesta` (lo corrigió el contraste local, que
    no guarda su respuesta en un campo cerrado) dice la evidencia y la duda y NO la línea de la segunda lectura;
    la explicación libre del modelo («Primera lectura… Al revisarla…») no va a la vista. Sin el paso de lectura
    guardado (un resultado viejo) no es probable y se ve como antes (situación 11)."""
    explicacion = ("La oferta trae los anexos. El contraste no corroboró la conclusión (parcial): "
                   "Falta comprobar la firma.")
    facts = {"condiciones": [{"condicion": "x", "resultado_modelo": "cumple"}]}
    local = punto(caso, "constancia de inscripción", Outcome.NO_DETERMINADO, Doubt.SIN_CORROBORAR,
                  citas=[("constancia.pdf", CONSTANCIA)], explanation=explicacion, facts=facts)
    paso_de_lectura(caso, local, "constancia.pdf", CONSTANCIA)
    resumen = opinion.build([local])[local.pk].summary
    assert resumen.situation == 20
    assert resumen.sentence == (f"Hay evidencia de que cumple: «constancia.pdf», página "
                                f"{cita(caso, 'constancia.pdf', CONSTANCIA)[0].split('pág. ')[1].split(' ')[0]}. "
                                f"La duda: {DUDA_SC}.")
    assert "segunda lectura" not in resumen.sentence.lower() and "Primera lectura" not in resumen.sentence
    viejo = punto(caso, "declaración jurada", Outcome.NO_DETERMINADO, Doubt.SIN_CORROBORAR,
                  explanation=explicacion, facts=facts)
    visto = opinion.build([viejo])[viejo.pk]
    assert visto.summary.situation == 11 and visto.name == por_hacer.RESULTADOS[por_hacer.EI]


# --- Frase 13: la nota del modelo sobre una consulta externa (REQ-237) -------------------------------

NOTA = ("Nota: al leer esta oferta, el sistema opinó que esto podría verificarse con una consulta externa. "
        "El pliego no lo pide así, y por eso el punto se evalúa con lo que trae la oferta.")


def test_req237_frase_13_la_nota_sale_bajo_la_opinion(caso):
    """REQ-237 (frase 13): con `facts.externo_nota.marcado_por_el_modelo`, la nota literal."""
    result = punto(caso, "constancia de inscripción", Outcome.CUMPLE, citas=[("constancia.pdf", CONSTANCIA)],
                   explanation="La oferta trae la constancia de inscripción.",
                   facts={"externo_nota": {"marcado_por_el_modelo": True}})
    texto, enlace = cita(caso, "constancia.pdf", CONSTANCIA)
    ver(caso, 1, result, "Cumple. La oferta trae la constancia de inscripción.", texto, NOTA,
        enlaces=[enlace])


def test_req237_la_nota_no_sale_si_el_punto_es_de_consulta_externa_ni_sin_la_marca(caso):
    """REQ-237 (A4 de T-466): ni con el motivo «consulta externa» ni con la marca en falso o ausente."""
    externo = punto(caso, "constancia de inscripción", Outcome.NO_DETERMINADO, Doubt.EXTERNO,
                    explanation="Inventado.", facts={"externo_nota": {"marcado_por_el_modelo": True}})
    falso = punto(caso, "declaración jurada", Outcome.CUMPLE, explanation="Inventado.",
                  facts={"externo_nota": {"marcado_por_el_modelo": False}})
    viejo = punto(caso, "validez de la oferta", Outcome.CUMPLE, explanation="Inventado.",
                  facts={"regla": "externo_modelo", "externo": {"tipos": [], "consultas": []}})
    for result in (externo, falso, viejo):
        assert opinion.build([result])[result.pk].summary.notes == [], result


# --- Las normas que el sistema tuvo a la vista (REQ-238) ---------------------------------------------


def _normas(**extra):
    return {"normas_citadas": {
        "unidades": [{"unit_id": 1, "norma": "Decreto 1030/16, art. 7", "origen": "citada",
                      "recortada": False},
                     {"unit_id": 2, "norma": "Disposición 247/22, art. 12", "origen": "matriz",
                      "recortada": False},
                     {"unit_id": 3, "norma": "Decreto 1030/16, art. 7", "origen": "consecuencia",
                      "recortada": False}],
        "citadas_afuera": 0, "recortadas": 0, **extra}}


def test_req238_el_detalle_dice_que_articulos_tuvo_a_la_vista_el_sistema(caso):
    """REQ-238: una línea en «Ver el detalle» con los artículos que se le dieron al modelo (sin repetir);
    texto PROVISORIO, pendiente de aprobación del responsable."""
    result = punto(caso, "constancia de inscripción", Outcome.CUMPLE, explanation="Inventado.",
                   facts=_normas())
    esperado = ("Al evaluar este punto, el sistema tuvo a la vista: Decreto 1030/16, art. 7 y "
                "Disposición 247/22, art. 12.")
    assert opinion.NORMS_SEEN.format(listed="X").startswith("Al evaluar este punto")
    for bloque in _vistas(caso.client, caso.procedure, result).values():
        vistas, fuera, plegado, _, _ = a_la_vista(bloque)
        assert esperado in plegado and esperado not in fuera and esperado not in " ".join(vistas)


def test_req238_dice_cuantos_citados_quedaron_afuera(caso):
    """REQ-238: si el tope dejó afuera artículos que el requisito cita, la línea lo dice."""
    uno = opinion.norms_seen_line(type("R", (), {"facts": _normas(citadas_afuera=1)})())
    dos = opinion.norms_seen_line(type("R", (), {"facts": _normas(citadas_afuera=2)})())
    assert "Quedó afuera 1 artículo citado por el requisito" in uno
    assert "Quedaron afuera 2 artículos citados por el requisito" in dos


def test_req238_sin_normas_citadas_no_dice_nada(caso):
    """REQ-238 (aviso de T-469): la ausencia del campo no significa «no se dio»: no se dice nada, y
    tampoco con la lista vacía."""
    for facts in ({}, {"normas_citadas": {"unidades": []}}, {"normas_citadas": None}):
        result = type("R", (), {"facts": facts})()
        assert opinion.norms_seen_line(result) == ""
    result = punto(caso, "constancia de inscripción", Outcome.CUMPLE, explanation="Inventado.")
    for bloque in _vistas(caso.client, caso.procedure, result).values():
        assert "tuvo a la vista" not in visible(bloque)


# --- Lo que no cambia ---------------------------------------------------------------------------------


def test_req236_un_resultado_viejo_no_trae_nada_nuevo(caso):
    """REQ-236: un resultado sin los `facts` nuevos no tiene línea extra, ni nota, ni normas."""
    result = punto(caso, "constancia de inscripción", Outcome.CUMPLE, citas=[("constancia.pdf", CONSTANCIA)],
                   explanation="La oferta trae la constancia de inscripción.")
    view = opinion.build([result])[result.pk]
    assert (view.summary.looked, view.summary.notes, view.norms_seen) == (None, [], "")
    assert view.summary.situation == 1


# --- «Cumple» de la presentación por el Portal que la segunda lectura no corroboró (REQ-239) ----------


@pytest.mark.parametrize("antes, clave, nombre", [
    ("cumple", por_hacer.PC, NOMBRE_PC), ("no_cumple", por_hacer.PN, NOMBRE_PN),
    ("", por_hacer.EI, por_hacer.RESULTADOS[por_hacer.EI])])
def test_req239_la_presentacion_por_el_portal_sin_corroborar_se_nombra_por_su_primera_conclusion(
        caso, antes, clave, nombre):
    """REQ-239: la regla por código no guarda `facts.condiciones`; la primera conclusión sale de
    `facts.verificador.antes.resultado` (campo cerrado). Sin ese dato sigue «Evidencia insuficiente»."""
    verificador = {"respuesta": "parcial", "falta": "Falta algo"}
    if antes:
        verificador["antes"] = {"resultado": antes}
    result = punto(caso, "garantía de mantenimiento", Outcome.NO_DETERMINADO, Doubt.SIN_CORROBORAR,
                   explanation="Inventado.",
                   facts={"regla": RULE_PORTAL_ELECTRONIC, "verificador": verificador})
    if antes:  # T-492: la evidencia sale del paso de grupo guardado, no de `verificador.antes`
        am.Step.objects.create(
            run=result.run, offer=result.offer, requirement=result.requirement, purpose="grupo",
            group_index=0, parsed={"resultado": antes, "resultado_derivado": antes,
                                   "citas_ubicadas": [{"documento": 1, "pagina": 1}],
                                   "citas_portal": []})
    assert por_hacer.cause_of(result, False, evidencia(result)) == clave
    assert opinion.name_of(result, evidence=evidencia(result)) == nombre
    # T-496: los dos probables son estados propios de la cuenta; sin la primera conclusión sigue «para revisar».
    assert cuenta_estado(clave) == {por_hacer.PC: "prob_cumple", por_hacer.PN: "prob_no_cumple"}.get(
        clave, "revisar")


def cuenta_estado(clave):
    from evaluon.journey import cuenta
    return cuenta.state_of_key(clave)
