"""Los puntos sin dato dicen su causa y su motivo en todas las pantallas (feature 028, T-421; REQ-222).

Tres puntos INVENTADOS, uno de cada causa, que antes se llamaban «No encontrado en la oferta» y
llevaban la misma frase fija («cárguela o intime»):

| Causa | Cómo se distingue (datos estructurados) | Nombre |
|---|---|---|
| a | `facts.regla = condicion_sin_determinar` | Falta saber si este punto aplica |
| b | resultado no determinado con duda `sin_dato` | Sin dato suficiente para decidir |
| c | resultado `sin_documento` | Falta el documento |
"""

import re

import pytest

from evaluon.assessment import combine, condition
from evaluon.assessment.models import Doubt, Outcome
from evaluon.journey import opinion, por_hacer
from tests.journey._evidencia import evidencia
from tests.journey.test_opinion_028 import (  # noqa: F401  (fixture y ayudas del mismo caso)
    ARCHIVOS,
    caso,
    punto,
    requisito,
    ver,
    verdicto,
)

pytestmark = pytest.mark.django_db

VIEJO = "No encontrado en la oferta"
CS, NE, FD = (por_hacer.RESULTADOS[k] for k in (por_hacer.CS, por_hacer.NE, por_hacer.FD))


def test_req222_los_tres_nombres_son_los_aprobados_y_ninguno_es_el_viejo():
    """REQ-222: los nombres de las tres causas y que el rótulo viejo ya no es de ninguna."""
    assert CS == "Falta saber si este punto aplica"
    assert NE == "Sin dato suficiente para decidir"
    assert FD == "Falta el documento"
    assert VIEJO not in por_hacer.RESULTADOS.values()
    assert {CS, NE, FD} <= {por_hacer.RESULTADOS[k] for k in por_hacer.SIN_DETERMINAR}


def test_req222_a_la_condicion_sin_saber_dice_cuando_rige_y_que_hacer(caso):
    """REQ-222 (a): «Falta saber si este punto aplica. Rige solo si «…», y con lo leído no se pudo
    saber. Qué hacer: indique si se da; si no se da, el punto no aplica.»; sin «cárguela»."""
    texto = "Si la oferta superase el monto indicado en la sub-cláusula anterior"
    dado = verdicto(texto, condition.ANSWER_UNKNOWN, "", por_que="sin_lectura", leidos=list(ARCHIVOS))
    pair = type("P", (), {"combined": combine.Combined(outcome=combine.OUT_NO_DETERMINADO,
                                                        doubt=combine.NO_DATA)})()
    sin_saber = condition._unsure(pair, dado, "sin_lectura")
    requisito(caso, "declaración jurada", "Presentar la nómina de subcontratistas.", texto)
    result = punto(caso, "nómina de subcontratistas", sin_saber.outcome, sin_saber.doubt,
                   explanation=sin_saber.explanation, facts=sin_saber.facts)
    bloque = ver(caso, 13, result,
                 f"{CS}. Rige solo si «la oferta superase el monto indicado en la sub-cláusula "
                 "anterior», y con lo leído no se pudo saber.",
                 "Qué hacer: indique si se da; si no se da, el punto no aplica.")
    assert "cárguela" not in bloque and "si Si" not in bloque and VIEJO not in bloque


def test_req222_b_sin_dato_suficiente_dice_su_motivo_y_los_archivos_leidos(caso):
    """REQ-222 (b): «Sin dato suficiente para decidir. Motivo: …. Se leyeron completos los N archivos.
    Qué hacer: decida si alcanza…» (el punto no tiene pregunta); sin «cárguela»."""
    motivo = "No hay constancia de que la documentación se haya cargado en el Portal."
    result = punto(caso, "constancia de inscripción", Outcome.NO_DETERMINADO, Doubt.SIN_DATO,
                   explanation=motivo)
    bloque = ver(caso, 19, result, f"{NE}. Motivo: {motivo}",
                 "Se leyeron completos los 4 archivos.",
                 "Qué hacer: decida si alcanza o si se pide una aclaración.")
    assert "cárguela" not in bloque and VIEJO not in bloque


def test_req222_b_con_pregunta_la_frase_manda_a_responderla(caso):
    """REQ-222 (b): si el punto tiene pregunta, «Qué hacer: responda: {la pregunta}.»"""
    from evaluon.journey.opinion import QuestionView
    result = punto(caso, "constancia de inscripción", Outcome.NO_DETERMINADO, Doubt.SIN_DATO,
                   explanation="Falta el dato.")
    view = opinion.build([result])[result.pk]
    view.questions = [QuestionView(anchor="p", title="¿Qué dato falta?", note="", link="", link_text="")]
    assert view.summary.todo == "responda: ¿Qué dato falta?"
    assert view.summary.name == NE


def test_req222_b_el_motivo_largo_se_corta_con_puntos_suspensivos(caso):
    """REQ-222 (b): un motivo de más de 220 caracteres se corta en una palabra con «…»; el texto entero
    queda en el detalle."""
    largo = ("La oferta menciona la documentación pero no dice dónde se cargó " * 8).strip() + "."
    result = punto(caso, "constancia de inscripción", Outcome.NO_DETERMINADO, Doubt.SIN_DATO,
                   explanation=largo)
    resumen = opinion.build([result])[result.pk].summary
    assert resumen.sentence.endswith("…") and len(resumen.sentence) < 240


def test_req222_c_falta_el_documento_dice_lo_que_exige_y_conserva_cargue_o_intime(caso):
    """REQ-222 (c): «Falta el documento. El pliego exige … y ninguno de los 4 archivos leídos lo es. Qué
    hacer: si la tiene por otra vía, cárguela; si no, decida si se intima a presentarla.»"""
    requisito(caso, "declaración jurada",
              "Presentar la Declaración Jurada de Intereses firmada por el oferente.")
    result = punto(caso, "Declaración Jurada de Intereses", Outcome.SIN_DOCUMENTO, explanation="Inventado.")
    resumen = opinion.build([result])[result.pk].summary
    assert resumen.name == FD and resumen.situation == 10
    assert resumen.sentence.startswith("El pliego exige")
    assert resumen.sentence.endswith("y ninguno de los 4 archivos leídos lo es.")
    assert resumen.todo == ("si la tiene por otra vía, cárguela; si no, decida si se intima a "
                            "presentarla.")


def test_req222_los_tres_se_cuentan_por_separado_y_cargue_o_intime_es_solo_de_c(caso):
    """REQ-222: los tres puntos están en tres grupos distintos del reparto, cada uno con su nombre; el
    nombre viejo no aparece en ningún lado de la oferta y «cárguela» solo en el punto del documento."""
    texto = "Si la oferta superase el monto indicado en la sub-cláusula anterior"
    dado = verdicto(texto, condition.ANSWER_UNKNOWN, "", por_que="sin_lectura", leidos=list(ARCHIVOS))
    pair = type("P", (), {"combined": combine.Combined(outcome=combine.OUT_NO_DETERMINADO,
                                                        doubt=combine.NO_DATA)})()
    sin_saber = condition._unsure(pair, dado, "sin_lectura")
    requisito(caso, "declaración jurada", "Presentar la nómina de subcontratistas.", texto)
    a = punto(caso, "nómina de subcontratistas", sin_saber.outcome, sin_saber.doubt,
              explanation=sin_saber.explanation, facts=sin_saber.facts)
    b = punto(caso, "constancia de inscripción", Outcome.NO_DETERMINADO, Doubt.SIN_DATO,
              explanation="No hay constancia de que se haya cargado.")
    c = punto(caso, "garantía de mantenimiento", Outcome.SIN_DOCUMENTO, explanation="Inventado.")
    nombres = [opinion.name_of(x, evidence=evidencia(x)) for x in (a, b, c)]
    assert nombres == [CS, NE, FD]
    claves = [por_hacer.cause_of(a, False, evidencia(a)), por_hacer.cause_of(b, False, evidencia(b)),
              por_hacer.FD]
    assert claves == [por_hacer.CS, por_hacer.NE, por_hacer.FD]
    vistas = opinion.build([a, b, c])
    todos = {x.pk: vistas[x.pk].summary for x in (a, b, c)}
    assert "cárguela" not in todos[a.pk].todo and "cárguela" not in todos[b.pk].todo
    assert "cárguela" in todos[c.pk].todo
    for x in (a, b, c):
        resumen = todos[x.pk]
        assert VIEJO not in " ".join([resumen.name, resumen.sentence, resumen.note, resumen.todo])
    # Las opciones de «Corregir» llevan el mismo valor interno con el rótulo nuevo.
    etiquetas = dict(opinion.options([("sin_documento", ""), ("no_determinado", "")], b,
                                     evidence=evidencia(b)))
    assert etiquetas == {"sin_documento": FD, "no_determinado": NE}


def test_req222_ninguna_pantalla_dice_el_rotulo_viejo(client, caso):
    """REQ-222: el Cuadro, el resumen «Resultado por oferta» y la lista de «Por hacer» muestran los tres
    nombres y ninguno dice «No encontrado en la oferta»."""
    from django.urls import reverse
    texto = "Si la oferta superase el monto indicado en la sub-cláusula anterior"
    dado = verdicto(texto, condition.ANSWER_UNKNOWN, "", por_que="sin_lectura", leidos=list(ARCHIVOS))
    pair = type("P", (), {"combined": combine.Combined(outcome=combine.OUT_NO_DETERMINADO,
                                                        doubt=combine.NO_DATA)})()
    sin_saber = condition._unsure(pair, dado, "sin_lectura")
    requisito(caso, "declaración jurada", "Presentar la nómina de subcontratistas.", texto)
    punto(caso, "nómina de subcontratistas", sin_saber.outcome, sin_saber.doubt,
          explanation=sin_saber.explanation, facts=sin_saber.facts)
    punto(caso, "constancia de inscripción", Outcome.NO_DETERMINADO, Doubt.SIN_DATO,
          explanation="No hay constancia de que se haya cargado.")
    punto(caso, "garantía de mantenimiento", Outcome.SIN_DOCUMENTO, explanation="Inventado.")
    cuadro = caso.client.get(reverse("expedientes:cuadro", args=[caso.procedure.pk])).content.decode()
    for nombre in (CS, NE, FD):
        assert nombre in cuadro
    assert VIEJO not in cuadro
    from tests.journey._lista_t442 import mosaicos_de_la_propuesta, texto_de
    # T-442: «Evaluación y dictamen» ya no dibuja los mosaicos; su texto lo dicen sus declaraciones.
    assert re.search(r"Puntos condicionales en .*no se pudo saber si la condición del pliego se da",
                     " ".join(texto_de(t) for t in mosaicos_de_la_propuesta(
                         caso.user, caso.procedure).values()))
