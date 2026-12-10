"""Las pantallas muestran la cuenta, el «No aplica» fundado, la ausencia y el aviso por punto de las
páginas sin leer (feature 028, T-397; REQ-205, REQ-207, REQ-208, REQ-210; ADR-0083, ADR-0091).

T-413: lo que la ficha dice a la vista son tres líneas como máximo (al final del módulo, las 18 frases
aprobadas); lo que estos tests comprueban, los renglones de antes («Qué falta», «La cuenta», «Qué
encontró en la oferta»…), sigue en la ficha pero plegado en «Ver el detalle».

Nueve puntos INVENTADOS (3 ofertas × 3 requisitos), con resultados y `facts` guardados directo, sin el
modelo (P4). Los `facts` se arman con los constructores reales de `calculations`, `condition`,
`absence` y `reach`, para no adivinar su forma:

| Oferta | Requisito | Punto |
|---|---|---|
| A | garantía | cuenta hecha (el 5 % del total) |
| B | garantía | cuenta no hecha (falta el total) |
| A | declaración | «No aplica» por una condición que no se da, con la cita de la oferta |
| B | declaración | «No aplica» por la lectura completa de los archivos |
| C | declaración | la condición no se pudo saber |
| A | constancia | «Cumple» por ausencia |
| B | constancia | ausencia que la revisión contradijo |
| C | garantía | página sin leer que podía responder el requisito |
| C | constancia | página sin leer que no podía responderlo |
"""

import dataclasses
import os
import re
from html.parser import HTMLParser
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest
from django.db import connection
from django.template.loader import render_to_string
from django.urls import reverse

from evaluon.assessment import absence, calculations as calc, combine, condition, criteria, reach
from evaluon.assessment import models as am
from evaluon.assessment import not_applicable
from evaluon.assessment.inclination import Evidence
from evaluon.assessment.models import Doubt, Outcome
from evaluon.assessment.signature import RULE as SIGNATURE_RULE
from evaluon.assessment.services import export as export_service
from evaluon.assessment.services import matrix as matrix_service
from evaluon.tenders import models as tm
from evaluon.journey import memo, opinion, opinion_frases, points, por_hacer
from tests.assessment.test_export import read_xlsx
from tests.journey._evidencia import evidencia
from tests.offers.conftest import make_offer
from tests.journey.test_por_hacer import _detalle, _mosaicos, _texto  # noqa: F401
from tests.assessment.test_matrix import open_matrix, requirement, three  # noqa: F401  (fixture)
from tests.journey.test_opinion_fundada import (
    DECLARATION,
    GUARANTEE,
    REGISTRY,
    both_read,
    cell_text,
    cuadro,
    evaluation,
    log_in,
    opinion_block,
    panel,
    par_page,
    point,
    record,
    visible,
)

pytestmark = pytest.mark.django_db

ROOT = Path(__file__).resolve().parents[2] / "evaluon"
CONDICION = "la oferta cotiza en moneda extranjera"
JERGA = re.compile(r"\bmodelo\b|\bpedido\b|\bregla\b|\bfacts\b|descart|\bgrupos?\b", re.I)
VIEJO = "forma u opción"


# --- Los facts, con los constructores reales -------------------------------------------------------


def _cifras_garantia(*, con_total=True, con_monto=True, monto="21.000,00", valor="21000.00"):
    cifras = [calc._figure(
        "porcentaje de la garantía", Decimal("5"), "5 %", calc.SOURCE_PLIEGO,
        calc._requirement_cite("La garantía de cumplimiento será del 5 % del total.", r"%"))]
    if con_total:
        cifras.append(calc._figure(
            "total ofertado", Decimal("420000.00"), "420.000,00", calc.SOURCE_PORTAL,
            {"item": 1, "kind": "total", "label": "Total ofertado",
             "text": "Total ofertado: $ 420.000,00"}))
    if con_monto:
        cifras.append(calc._figure(
            "monto de la garantía", Decimal(valor), monto, calc.SOURCE_OFFER,
            {"documento": "poliza-caucion.pdf", "pagina": 3,
             "texto": f"Suma asegurada: $ {monto} (póliza de caución)."}))
    return cifras


def facts_cuenta_hecha():
    return calc._facts(combine.Combined(outcome=combine.OUT_CUMPLE), calc.RULE_PERCENT,
                       calc.TYPE_PERCENT, _cifras_garantia(), "5 % de 420000.00 = 21000.0000",
                       calc.COINCIDE)


def facts_cuenta_difiere():
    return calc._facts(combine.Combined(outcome=combine.OUT_NO_CUMPLE), calc.RULE_PERCENT,
                       calc.TYPE_PERCENT, _cifras_garantia(monto="18.000,00", valor="18000.00"),
                       "5 % de 420000.00 = 21000.0000", calc.DIFIERE)


FALTANTE = "falta el total ofertado, que el Portal no informa para esta oferta."


def combined_cuenta_no_hecha(faltante=FALTANTE):
    """Lo que deja `calculations._undetermined`: sin determinar por falta de dato, con la pregunta."""
    return calc._undetermined(
        combine.Combined(outcome=combine.OUT_NO_DETERMINADO, doubt=combine.NO_DATA), calc.RULE_PERCENT,
        calc.TYPE_PERCENT, _cifras_garantia(con_total=False), faltante,
        "El pliego fija la garantía en el 5 % del total cotizado: ¿cuál es el monto de la garantía "
        "que ofrece la oferta y cuál su total?")


def facts_cuenta_no_hecha(faltante=FALTANTE):
    return combined_cuenta_no_hecha(faltante).facts


def _verdict(answer, basis, *, quotes=(), documents=(), why=""):
    dado = condition.Condition(CONDICION, condition.fold(CONDICION))
    return condition.Verdict(dado, answer, basis, why, list(quotes), list(documents))


def facts_condicion_con_cita(titles):
    cita = {"tipo": "oferta", "documento": "oferta-economica.pdf", "pagina": 2,
            "texto": "Todos los precios se expresan en pesos argentinos."}
    verdicto = _verdict(condition.ANSWER_NOT_GIVEN, condition.BASIS_QUOTE, quotes=[cita],
                        documents=titles)
    return {"regla": not_applicable.CONDITION_RULE, "aplica": False,
            "condicion_verificada": verdicto.record(), "documentos_leidos": titles}


def facts_condicion_por_lectura(titles):
    verdicto = _verdict(condition.ANSWER_NOT_GIVEN, condition.BASIS_READING, documents=titles)
    return {"regla": not_applicable.CONDITION_RULE, "aplica": False,
            "condicion_verificada": verdicto.record(), "documentos_leidos": titles}


def combined_condicion_sin_saber(why="contradiccion"):
    """Lo que deja `condition._unsure`: sin determinar con su motivo y la pregunta que nombra la
    condición."""
    verdicto = _verdict(condition.ANSWER_UNKNOWN, "", why=why)
    pair = SimpleNamespace(combined=combine.Combined(outcome=combine.OUT_NO_DETERMINADO,
                                                     doubt=combine.NO_DATA))
    return condition._unsure(pair, verdicto, why)


def _propuesta():
    return absence.Proposal(1, "El pliego lo da por cumplido salvo que se diga lo contrario.",
                            "salvo que se diga lo contrario", "si")


def facts_ausencia_cumple():
    veredicto = absence.Verdict(_propuesta(), absence.Review(contradicts="no"))
    return {"regla": absence.RULE, "ausencia": veredicto.record()}


def combined_ausencia_contradicha(offer, documento, texto):
    """Lo que deja `absence.keep` cuando la revisión encontró un texto que contradice: el resultado
    anterior (sin determinar, sin motivo) con `facts.ausencia`."""
    cita = {"tipo": "oferta", "documento": documento, "pagina": 2, "inicio": 10,
            "fin": 10 + len(texto), "texto": texto}
    revision = absence.Review(contradicts="si", quotes=[cita], wrote=1)
    veredicto = absence.Verdict(_propuesta(), revision)
    assert veredicto.answer == absence.CONTRADICTED
    pair = SimpleNamespace(absence=veredicto, combined=combine.Combined(
        outcome=combine.OUT_NO_DETERMINADO, doubt=combine.NO_DATA,
        explanation="La oferta no trae el dato que pide el pliego."))
    return absence.keep(pair, SimpleNamespace(offer=offer))


def facts_lectura(offer, category, text, kind, name):
    """`facts.lectura` armado por `reach.record` con la página 3 sin leer de un archivo de la oferta."""
    document = offer.documents.first()
    archivo = SimpleNamespace(document=SimpleNamespace(pk=document.pk, kind=kind, file_name=name))
    return reach.record(category, text, [{"document": document.pk, "title": name, "page": 3}],
                        [archivo])


def run_documents(offer, name):
    """`Run.documents` y los pedidos de lectura con el mismo archivo que dice `facts.lectura`."""
    pk = offer.documents.first().pk
    return ([{"document": pk, "title": name, "pages": 5, "unread_pages": [3]}],
            [[{"document": pk, "tokens": 9, "pages": [1, 5]}, {"relevance": {}, "query": "x"}]])


# --- El caso: nueve puntos -------------------------------------------------------------------------


@pytest.fixture
def evaluator(client, three, procedure, evaluator_user):  # noqa: F811
    log_in(client, evaluator_user)
    return evaluator_user


def _pregunta(procedure, result, text):
    am.Question.objects.create(procedure=procedure, requirement=result.requirement,
                               offer=result.offer, result=result, text=text, reason="duda")


@pytest.fixture
def nueve(three, procedure, evaluator):  # noqa: F811
    """Los nueve puntos de la docstring del módulo."""
    a, b, c = three
    open_matrix()
    titulos = [d.title for d in a.documents.all()] + ["anexo-inventado.pdf"]
    puntos = SimpleNamespace(user=evaluator, procedure=procedure, offers=three)
    clash_text = a.documents.first().readings.get().canonical_text[:10]
    puntos.cuenta_hecha = point(
        procedure, evaluator, a, GUARANTEE, Outcome.CUMPLE, quotes=1,
        explanation="21.000,00 es el 5 % de 420.000,00 (cuenta hecha por el sistema).",
        facts=facts_cuenta_hecha())
    nh = combined_cuenta_no_hecha()
    puntos.cuenta_no_hecha = point(
        procedure, evaluator, b, GUARANTEE, nh.outcome, nh.doubt, explanation=nh.explanation,
        facts=nh.facts)
    _pregunta(procedure, puntos.cuenta_no_hecha, nh.question)
    puntos.na_cita = point(
        procedure, evaluator, a, DECLARATION, Outcome.CUMPLE, documents=record(a),
        explanation="No aplica: …", facts=facts_condicion_con_cita(titulos))
    puntos.na_lectura = point(
        procedure, evaluator, b, DECLARATION, Outcome.CUMPLE, documents=record(b),
        explanation="No aplica: …", facts=facts_condicion_por_lectura(titulos))
    ss = combined_condicion_sin_saber()
    puntos.sin_saber = point(
        procedure, evaluator, c, DECLARATION, ss.outcome, ss.doubt, documents=record(c),
        steps=both_read(c), explanation=ss.explanation, facts=ss.facts)
    _pregunta(procedure, puntos.sin_saber, ss.question)
    puntos.ausencia = point(
        procedure, evaluator, a, REGISTRY, Outcome.CUMPLE, documents=record(a), steps=both_read(a),
        explanation=criteria.absence_note(titulos), facts=facts_ausencia_cumple())
    lectura_b = b.documents.first().readings.get()
    clash = lectura_b.canonical_text[10:30]
    cc = combined_ausencia_contradicha(b, b.documents.first().file_name, clash)
    puntos.contradicha = point(
        procedure, evaluator, b, REGISTRY, cc.outcome, cc.doubt, documents=record(b),
        steps=both_read(b), quotes=1, explanation=cc.explanation, facts=cc.facts)
    am.Citation.objects.create(
        result=puntos.contradicha, order=5, kind=am.CitationKind.OFERTA,
        document=b.documents.first(), reading=lectura_b, page=2, char_start=10, char_end=30,
        text=clash)
    puntos.clash = clash
    puntos.pregunta_guardada = combine.compose_question(
        2, "Acompañar la constancia de inscripción.", dataclasses.replace(cc, ask=True))
    assert "La lectura de la oferta no trae" in puntos.pregunta_guardada  # lo guardado no cambia
    _pregunta(procedure, puntos.contradicha, puntos.pregunta_guardada)
    docs, pasos = run_documents(c, "poliza-caucion.pdf")
    puntos.sin_leer_responde = point(
        procedure, evaluator, c, GUARANTEE, Outcome.NO_DETERMINADO, Doubt.LECTURA_INCOMPLETA,
        documents=docs, steps=pasos,
        facts={"lectura": facts_lectura(c, "formal", GUARANTEE, "garantia", "poliza-caucion.pdf")})
    docs, pasos = run_documents(c, "ficha-tecnica.pdf")
    puntos.sin_leer_no_responde = point(
        procedure, evaluator, c, REGISTRY, Outcome.NO_DETERMINADO, Doubt.SIN_DATO,
        documents=docs, steps=pasos,
        facts={"lectura": facts_lectura(c, "formal", REGISTRY, "tecnica", "ficha-tecnica.pdf")})
    puntos.todos = [v for v in vars(puntos).values() if isinstance(v, am.Result)]
    puntos.clash_text = clash_text
    return puntos


def _vistas(client, procedure, result):
    """El panel del Cuadro y la página del punto: los dos con la opinión del punto."""
    return {"panel": opinion_block(panel(cuadro(client, procedure, result))),
            "punto": opinion_block(par_page(client, procedure, result))}


def _en_las_dos(client, procedure, result, *textos):
    for pantalla, bloque in _vistas(client, procedure, result).items():
        visto = visible(bloque)
        # T-413: los renglones de antes siguen en la ficha, pero plegados en «Ver el detalle»: a la vista
        # no hay más de tres líneas ni ninguno de los rótulos viejos.
        lineas, fuera, plegado, cerrado, filas = a_la_vista(bloque)
        assert 1 <= len(lineas) <= 3 and filas == 0 and cerrado is True, (pantalla, lineas)
        assert not any(rotulo in fuera for rotulo in ROTULOS_VIEJOS), (pantalla, fuera)
        for texto in textos:
            assert texto in visto, (pantalla, texto, visto)
        assert not JERGA.search(visto), (pantalla, JERGA.search(visto))
        assert not re.search(r"\bD\d{1,3}\b|\b[0-9a-f]{12,}\b", visto), pantalla


# --- REQ-210: la cuenta ----------------------------------------------------------------------------


def test_req210_la_cuenta_hecha_dice_las_dos_cifras_con_su_fuente_y_su_cita(client, nueve):
    """REQ-210: la cuenta hecha muestra la frase llana, la operación y cada cifra con su fuente (el
    pliego, el Portal, el archivo y la página de la oferta) y su cita; en el panel del Cuadro y en la
    página del punto."""
    _en_las_dos(
        client, nueve.procedure, nueve.cuenta_hecha,
        "La cuenta La hizo el sistema: 21.000,00 es el 5 % de 420.000,00.",
        "Porcentaje de la garantía: 5 % · Del pliego: «La garantía de cumplimiento será del 5 % del "
        "total.»",
        "Total ofertado: 420.000,00 · Del Portal de Compras (Total ofertado): «Total ofertado: $ "
        "420.000,00»",
        "Monto de la garantía: 21.000,00 · Archivo «poliza-caucion.pdf», página 3: «Suma asegurada: "
        "$ 21.000,00 (póliza de caución).»")


def test_req210_la_cuenta_que_difiere_dice_cual_era_el_porcentaje(client, three, procedure,
                                                                   evaluator):
    """REQ-210: cuando las cifras no coinciden, la frase dice cuánto era el porcentaje."""
    a = three[0]
    open_matrix()
    result = point(procedure, evaluator, a, GUARANTEE, Outcome.NO_CUMPLE, quotes=1,
                   facts=facts_cuenta_difiere())
    _en_las_dos(client, procedure, result,
                "La hizo el sistema: 18.000,00 no es el 5 % de 420.000,00: ese porcentaje es "
                "21.000,00 (diferencia de 3.000,00).")


def test_req210_el_tope_en_modulos_del_pagare_tambien_se_dice(client, three, procedure, evaluator):
    """REQ-210: el otro tipo de cuenta que existe, el tope en módulos del pagaré."""
    a = three[0]
    open_matrix()
    cifras = [
        calc._figure("cantidad de módulos del tope", Decimal("10"), "10", calc.SOURCE_PLIEGO,
                     calc._requirement_cite("El pagaré no superará 10 módulos.", r"módulo"),
                     unit="módulos"),
        calc._figure("valor del módulo", Decimal("1000"), "1.000", calc.SOURCE_PLIEGO,
                     calc._requirement_cite("Valor del módulo: $ 1.000.", r"módulo")),
        calc._figure("monto del pagaré", Decimal("12000"), "12.000", calc.SOURCE_OFFER,
                     {"documento": "pagare.pdf", "pagina": 1, "texto": "Pagaré por $ 12.000."})]
    facts = calc._facts(combine.Combined(outcome=combine.OUT_NO_CUMPLE), calc.RULE_MODULES,
                        calc.TYPE_MODULES, cifras, "10 módulos x 1000 = 10000; pagaré 12000",
                        calc.DIFIERE)
    result = point(procedure, evaluator, a, GUARANTEE, Outcome.NO_CUMPLE, quotes=1, facts=facts)
    _en_las_dos(client, procedure, result,
                "El pagaré es de 12.000 y supera el tope de 10 módulos de 1.000 (10.000,00) en "
                "2.000,00.",
                "Cantidad de módulos del tope: 10 módulos · Del pliego")


def test_req210_la_cuenta_que_no_se_hizo_dice_que_falta_y_no_se_contradice(client, nueve):
    """REQ-210: sin operación (`no_se_calculo`), «Qué falta» dice lo que falta para la cuenta (el texto
    de `faltante`), «La cuenta» dice que no la hizo el sistema, y la cifra que sí encontró en la oferta
    va una sola vez en «Qué encontró en la oferta», con su archivo y su página: nunca «Ningún texto»."""
    for pantalla, bloque in _vistas(client, nueve.procedure, nueve.cuenta_no_hecha).items():
        visto = visible(bloque)
        assert ("Sin dato suficiente para decidir — no se pudo hacer la cuenta: falta el total ofertado"
                ) in visto or ("Evidencia insuficiente en la oferta — no se pudo hacer la cuenta: "
                               "falta el total ofertado") in visto, pantalla
        assert "la oferta no trae lo que pide" not in visto, pantalla
        assert f"Qué falta Para hacer la cuenta · {FALTANTE}" in visto, pantalla
        assert "Lo que pide este punto del pliego" not in visto, pantalla
        assert "La cuenta No la hizo el sistema." in visto, pantalla
        assert "La hizo el sistema" not in visto
        assert "Ningún texto" not in visto, pantalla
        assert visto.count("Monto de la garantía:") == 1, pantalla
        assert ("Qué encontró en la oferta Monto de la garantía: 21.000,00 · Archivo "
                "«poliza-caucion.pdf», página 3: «Suma asegurada: $ 21.000,00 (póliza de caución).»"
                ) in visto, pantalla
        assert "Porcentaje de la garantía: 5 % · Del pliego" in visto


def test_req210_dos_importes_sin_saber_cual_es_se_dice_en_llano(client, three, procedure,
                                                                  evaluator):
    """REQ-210: el `faltante` de «hay más de un importe» llega a la pantalla tal cual."""
    open_matrix()
    faltante = ("hay más de un importe con rótulo de garantía en los textos citados de la oferta "
                "(18.000,00; 21.000,00) y el sistema no pudo saber cuál es.")
    result = point(procedure, evaluator, three[2], GUARANTEE, Outcome.NO_DETERMINADO,
                   Doubt.SIN_DATO, facts=facts_cuenta_no_hecha(faltante))
    _en_las_dos(client, procedure, result, f"Qué falta Para hacer la cuenta · {faltante}",
                "La cuenta No la hizo el sistema.")


def test_req210_un_tipo_de_cuenta_que_no_es_de_los_dos_activos_no_se_muestra(client, three,
                                                                              procedure, evaluator):
    """REQ-210: los plazos en días están apagados: un tipo que no es el porcentaje de la garantía ni el
    tope del pagaré no lleva la fila «La cuenta» ni frase derivada; queda la explicación guardada. Un
    `facts.cuenta` mal formado, tampoco."""
    open_matrix()
    a, b, c = three
    plazo = {"regla": "otra", "cuenta": {
        "tipo": "plazo_en_dias", "cifras": [{"nombre": "plazo", "literal": "25", "fuente": "oferta"}],
        "operacion": "oferta 25 contra pliego 30 (corridos)", "resultado": calc.COINCIDE}}
    uno = point(procedure, evaluator, a, GUARANTEE, Outcome.CUMPLE, quotes=1,
                explanation="El plazo ofrecido es menor que el máximo del pliego.", facts=plazo)
    for bloque in _vistas(client, procedure, uno).values():
        visto = visible(bloque)
        assert "La cuenta" not in visto and "coincide" not in visto and "oferta 25" not in visto
        assert "El plazo ofrecido es menor que el máximo del pliego." in visto
    plazo["cuenta"]["resultado"] = calc.NOT_CALCULATED
    plazo["cuenta"]["faltante"] = "falta el plazo"
    dos = point(procedure, evaluator, b, GUARANTEE, Outcome.NO_DETERMINADO, Doubt.SIN_DATO,
                facts=plazo)
    for bloque in _vistas(client, procedure, dos).values():
        visto = visible(bloque)
        assert "La cuenta" not in visto and "no se pudo hacer la cuenta" not in visto
        assert "la oferta no trae lo que pide" not in visto  # T-441: con motivo propio, sin el genérico
    assert por_hacer.cause_of(dos, False, Evidence()) == por_hacer.NE
    roto = point(procedure, evaluator, c, GUARANTEE, Outcome.CUMPLE, quotes=1,
                 facts={"cuenta": "basura", "lectura": ["x"], "ausencia": [], "regla": 5})
    for bloque in _vistas(client, procedure, roto).values():
        assert "La cuenta" not in visible(bloque)


# --- REQ-205: el «No aplica» fundado ----------------------------------------------------------------


def test_req205_no_aplica_por_condicion_con_cita_dice_la_condicion_y_la_cita(client, nueve):
    """REQ-205: el nombre «No aplica (condición que no se da)», la condición del pliego con su punto, y
    por qué no se da: la cita de la oferta con archivo y página."""
    _en_las_dos(
        client, nueve.procedure, nueve.na_cita,
        "No aplica (condición que no se da) — la condición que pone el pliego no se da en esta oferta",
        f"La condición del pliego «{CONDICION}»",
        "Por qué no se da Archivo «oferta-economica.pdf», página 2: «Todos los precios se expresan "
        "en pesos argentinos.»")
    for bloque in _vistas(client, nueve.procedure, nueve.na_cita).values():
        assert "Por qué No aplica" not in visible(bloque)  # el párrafo guardado no se repite
        assert "se leyeron" not in visible(bloque)  # sin la frase de «lo leído» de otro resultado


def test_req205_no_aplica_por_lectura_completa_nombra_los_archivos_leidos(client, nueve):
    """REQ-205: sin cita, la condición no se da porque se leyeron completos todos los archivos de la
    oferta, nombrados."""
    a = nueve.offers[0]
    titulo = a.documents.first().title
    _en_las_dos(
        client, nueve.procedure, nueve.na_lectura,
        f"La condición del pliego «{CONDICION}»",
        f"Por qué no se da Se leyeron completos todos los archivos de la oferta («{titulo}», "
        "«anexo-inventado.pdf») y ni ellos ni los datos del Portal de Compras muestran que la "
        "condición se dé.")


def test_req205_la_condicion_que_no_se_pudo_saber_se_dice_y_la_pregunta_la_nombra(client, nueve):
    """REQ-205, ADR-0083: el punto sigue sin determinar con su nombre de siempre (no hay un texto de la
    oferta que mostrar), y la frase bajo el
    nombre dice que no se pudo saber si se da la condición (y por qué, en una palabra), no que la
    oferta no trae lo que pide; «Qué falta» dice la condición; la pregunta la nombra."""
    _en_las_dos(
        client, nueve.procedure, nueve.sin_saber,
        "Falta saber si este punto aplica — no se pudo saber si se da la condición que pone el pliego: "
        "los archivos se contradicen",
        f"Rige solo si «{CONDICION}», y con lo leído no se pudo saber. Qué hacer: indique si se da; "
        "si no se da, el punto no aplica.",
        f"Qué falta No se pudo saber si se da la condición «{CONDICION}» · los archivos de la oferta "
        "se contradicen sobre la condición.",
        f"¿La oferta cumple la condición «{CONDICION}»? Si no la cumple, el requisito no aplica a esta "
        "oferta.")
    for bloque in _vistas(client, nueve.procedure, nueve.sin_saber).values():
        assert "la oferta no trae lo que pide" not in visible(bloque)


def test_req205_toda_causa_de_no_saber_la_condicion_tiene_su_frase_llana():
    """REQ-205: cada causa de `condition.WHY` tiene su frase en la pantalla, sin la jerga."""
    assert set(condition.WHY) <= set(opinion.UNKNOWN_CONDITION)
    for causa, frase in opinion.UNKNOWN_CONDITION.items():
        assert frase and not opinion.JARGON.search(frase), causa


def test_req205_el_rotulo_de_la_cuenta_de_no_aplica_dice_lo_que_cuenta(client, nueve):
    """REQ-205: el rótulo de la cuenta de «No aplica» nombra las tres reglas que cuenta y ninguna
    pantalla dice «forma u opción» (ni donde corresponde la condición ni en otro lugar)."""
    assert not_applicable.COUNT_LABEL == (
        "No aplica (forma de garantía, opción o condición que no se da)")
    assert VIEJO not in not_applicable.COUNT_LABEL
    pk = nueve.procedure.pk
    paginas = {
        "cuadro": cuadro(client, nueve.procedure),
        "punto": par_page(client, nueve.procedure, nueve.na_cita),
        "panel": cuadro(client, nueve.procedure, nueve.na_lectura),
        "evaluacion": client.get(reverse("expedientes:evaluacion", args=[pk])).content.decode(),
        "portada": client.get(reverse("expedientes:portada", args=[pk])).content.decode(),
        "matriz": client.get(reverse("assessment:matrix", args=[pk]), follow=True).content.decode(),
    }
    for nombre, html in paginas.items():
        assert VIEJO not in visible(html), nombre
    page = matrix_service.matrix_page(nueve.user, pk)
    for status in page.statuses:
        assert VIEJO not in " ".join(label for label, _ in status.by_outcome_rows)
        assert (not_applicable.COUNT_LABEL, status.by_outcome.get(not_applicable.KEY, 0)) in (
            status.by_outcome_rows)


def test_req205_ningun_texto_del_producto_dice_forma_u_opcion_salvo_la_instruccion():
    """REQ-205: la cuenta de «No aplica» se dice en un solo lugar; el texto viejo no queda en ningún
    código ni plantilla (la instrucción al modelo, que no es una pantalla, sí lo usa)."""
    for ruta in ROOT.rglob("*"):
        if (ruta.suffix not in (".py", ".html", ".js", ".css") or "migrations" in ruta.parts
                or "prompts" in ruta.parts):
            continue
        assert VIEJO not in ruta.read_text(encoding="utf-8").lower(), ruta.name


# --- REQ-207: la ausencia ---------------------------------------------------------------------------


def test_req207_cumple_por_ausencia_nombra_los_archivos_leidos_y_no_cita_la_oferta(client, nueve):
    """REQ-207: «Cumple» por ausencia dice que ninguno de los archivos leídos lo contradice, los
    nombra y no lleva cita de la oferta."""
    a = nueve.offers[0]
    titulo = a.documents.first().title
    _en_las_dos(
        client, nueve.procedure, nueve.ausencia, "Cumple",
        f"Cumple por ausencia: se leyeron todos los archivos de la oferta («{titulo}», "
        "«anexo-inventado.pdf») y ninguno lo contradice.",
        "De la oferta : se leyeron 2 archivos y ninguno lo contradice.")
    for bloque in _vistas(client, nueve.procedure, nueve.ausencia).values():
        assert not re.search(r"página \d+: «", visible(bloque))


def test_req207_la_ausencia_contradicha_muestra_la_cita_con_archivo_y_pagina_y_la_pregunta(
        client, nueve):
    """REQ-207, ADR-0083: el punto no sale «Cumple»; la frase dice que se encontró en la oferta un texto
    que podría contradecir este punto; «Qué encontró en la oferta» pone PRIMERO esa cita (archivo,
    página, texto), antes de las otras; y la pregunta."""
    titulo = nueve.offers[1].documents.first().file_name
    for pantalla, bloque in _vistas(client, nueve.procedure, nueve.contradicha).items():
        visto = visible(bloque)
        assert ("Evidencia insuficiente en la oferta — se encontró en la oferta un texto que podría "
                "contradecir este punto") in visto, pantalla
        assert ("Qué falta Se propuso cumplido por ausencia · pero la revisión encontró en la oferta "
                f"un texto que podría contradecirlo: el archivo «{titulo}», página 2.") in visto
        assert (f"Qué encontró en la oferta Archivo «{titulo}», página 2: «{nueve.clash}»"
                ) in visto, pantalla
        assert visto.split("Ver la explicación completa")[0].count(nueve.clash) == 1, pantalla
        assert "Qué le pregunta a la Comisión ¿Cumple la oferta lo que pide el pliego?" in visto
        assert "no trae" not in visto.split("Qué le pregunta a la Comisión")[1].split(
            "Ver la explicación")[0], pantalla
        falta = visto.split("Qué falta")[1].split("Qué encontró")[0]
        assert "no consta en la oferta" not in falta, pantalla


def test_req207_sin_cita_guardada_la_ausencia_contradicha_muestra_el_texto_de_la_revision(
        client, three, procedure, evaluator):
    """REQ-207: si el punto no guardó la cita entre las de la oferta, el texto de la revisión va igual
    primero en «Qué encontró en la oferta», con su archivo y su página."""
    open_matrix()
    a = three[0]
    texto = "Las constancias no son exigibles en esta oferta."
    cc = combined_ausencia_contradicha(a, "anexo-inventado.pdf", texto)
    result = point(procedure, evaluator, a, REGISTRY, cc.outcome, cc.doubt, explanation=cc.explanation,
                   facts=cc.facts)
    _en_las_dos(client, procedure, result,
                f"Qué encontró en la oferta Archivo «anexo-inventado.pdf», página 2: «{texto}»")


# --- REQ-208: el aviso por punto ---------------------------------------------------------------------


def test_req208_la_pagina_sin_leer_que_podia_responder_lo_dice(client, nueve):
    """REQ-208, ADR-0083: una página sin leer que podía responder el requisito se nombra bajo el
    nombre del punto y en «Dónde se buscó», con el archivo, la página y el enlace al original; una
    sola vez en «Dónde se buscó»."""
    c = nueve.offers[2]
    original = reverse("offers:document_original", args=[c.documents.first().pk]) + "#page=3"
    for pantalla, bloque in _vistas(client, nueve.procedure, nueve.sin_leer_responde).items():
        visto = visible(bloque)
        assert ("Sin dato suficiente para decidir — no está en lo que se leyó, y quedó sin leer la página 3 "
                "del archivo «poliza-caucion.pdf»") in visto, pantalla
        assert ("Una página de «poliza-caucion.pdf» no se pudo leer y podía responder este "
                "requisito (la página 3).") in visto, pantalla
        assert visto.count("podía responder este requisito") == 1
        assert original in bloque, pantalla
        assert "no podía responderlo" not in visto


def test_req208_la_pagina_sin_leer_que_no_podia_responder_lo_dice(client, nueve):
    """REQ-208, ADR-0083: la que no podía responderlo no se culpa del «no encontrado»: la frase bajo
    el nombre es la común y el aviso queda en «Dónde se buscó»."""
    for pantalla, bloque in _vistas(client, nueve.procedure, nueve.sin_leer_no_responde).items():
        visto = visible(bloque)
        assert "Sin dato suficiente para decidir" in visto, pantalla
        assert "la oferta no trae lo que pide" not in visto, pantalla  # T-441
        assert "quedó sin leer" not in visto, pantalla
        assert ("Dónde se buscó Una página de «ficha-tecnica.pdf» no se pudo leer y no podía "
                "responderlo (la página 3).") in visto, pantalla
        assert "podía responder este requisito" not in visto


def test_req208_el_aviso_se_dice_una_vez_y_con_dos_archivos_dos_lineas(client, three, procedure,
                                                                        evaluator):
    """REQ-208: el aviso no se repite con la lista de lo no leído de siempre; con dos archivos, una
    línea por archivo, y con varias páginas, el plural."""
    open_matrix()
    c = three[2]
    document = c.documents.first()
    docs = [SimpleNamespace(document=SimpleNamespace(pk=document.pk, kind="economica",
                                                      file_name="oferta-economica.pdf")),
            SimpleNamespace(document=SimpleNamespace(pk=999000 + c.pk, kind="tecnica",
                                                      file_name="ficha-tecnica.pdf"))]
    sin_leer = [{"document": document.pk, "title": "oferta-economica.pdf", "page": 2},
                {"document": document.pk, "title": "oferta-economica.pdf", "page": 4},
                {"document": 999000 + c.pk, "title": "ficha-tecnica.pdf", "page": 1}]
    nota = reach.record("formal", DECLARATION, sin_leer, docs)
    result = point(procedure, evaluator, c, DECLARATION, Outcome.NO_DETERMINADO,
                   Doubt.LECTURA_INCOMPLETA, documents=record(c, unread=[1]), steps=both_read(c),
                   facts={"lectura": nota})
    for pantalla, bloque in _vistas(client, procedure, result).items():
        visto = visible(bloque)
        assert ("2 páginas de «oferta-economica.pdf» no se pudieron leer y podían responder este "
                "requisito (las páginas 2 y 4).") in visto, pantalla
        assert "Una página de «ficha-tecnica.pdf» no se pudo leer y no podía responderlo" in visto
        assert "Quedó sin leer" not in visto and "No se pudo leer:" not in visto, pantalla


def test_req208_sin_aviso_guardado_queda_como_hoy(client, three, procedure, evaluator):
    """REQ-208: un punto sin `facts.lectura` (una evaluación anterior) dice lo no leído como hasta
    ahora."""
    open_matrix()
    a = three[0]
    result = point(procedure, evaluator, a, DECLARATION, Outcome.CUMPLE, quotes=1,
                   documents=record(a, unread=[2, 3]), steps=both_read(a))
    visto = visible(opinion_block(par_page(client, procedure, result)))
    assert "Quedó sin leer: las páginas 2 y 3 del archivo «anexo-inventado.pdf»." in visto
    assert "podía responder" not in visto


# --- Las pantallas de siempre, sin cambios con facts vacíos ----------------------------------------


def test_con_facts_vacios_o_de_una_evaluacion_anterior_la_pantalla_queda_como_hoy(
        client, three, procedure, evaluator):
    """REQ-205, REQ-207, REQ-208, REQ-210: sin `cuenta`, `condicion_verificada`, `ausencia` ni
    `lectura`, o con la regla de una evaluación anterior, la opinión no suma filas ni rompe."""
    open_matrix()
    a, b, c = three
    viejos = [
        point(procedure, evaluator, a, DECLARATION, Outcome.CUMPLE, quotes=1, facts={}),
        point(procedure, evaluator, b, DECLARATION, Outcome.CUMPLE, facts={
            "aplica": False, "regla": not_applicable.OPTION_RULE}),
        # La regla de la condición sin su registro: sin condición no hay nada que fundar.
        point(procedure, evaluator, c, DECLARATION, Outcome.CUMPLE, facts={
            "aplica": False, "regla": not_applicable.CONDITION_RULE}),
        point(procedure, evaluator, a, REGISTRY, Outcome.NO_DETERMINADO, Doubt.SIN_DATO, facts={
            "regla": condition.RULE_UNSURE, "condicion_verificada": None}),
        point(procedure, evaluator, b, REGISTRY, Outcome.NO_DETERMINADO, Doubt.SIN_DATO,
              facts={"ausencia": {"resultado": absence.CONTRADICTED, "revision": None}}),
    ]
    for result in viejos:
        for bloque in _vistas(client, procedure, result).values():
            visto = visible(bloque)
            for fila in ("La cuenta", "La condición del pliego", "Por qué no se da",
                         "No se pudo saber si se da la condición", "pero la revisión encontró"):
                assert fila not in visto, (result.pk, fila)
    viejo = visible(opinion_block(par_page(client, procedure, viejos[1])))
    assert "No aplica — es la condición de una opción que la oferta no usa" in viejo


# --- Los nombres y las cuentas de siempre -----------------------------------------------------------


def test_las_cuentas_por_resultado_siguen_sumando_el_total_de_puntos(client, nueve):
    """REQ-205, REQ-211: con los nueve puntos nuevos, la suma de los resultados es el total de puntos
    (por oferta y en el total) y el «No aplica» por condición cuenta una vez."""
    with memo.scope():
        cuentas = por_hacer.de(memo.matrix_page(nueve.user, nueve.procedure.pk))
    assert sum(cuentas.por_resultado.values()) == cuentas.total_puntos
    for contados in cuentas.por_oferta.values():
        assert sum(contados.values()) == cuentas.requisitos
    assert cuentas.por_resultado[por_hacer.NA] == 2
    assert cuentas.por_resultado[por_hacer.OK] == 2
    assert cuentas.por_decidir + cuentas.decididos == cuentas.de_los_que_no_esperan


def test_el_cuadro_dice_no_aplica_en_la_celda_y_el_nombre_completo_en_el_detalle(client, nueve):
    """REQ-205: la celda del Cuadro sigue diciendo «No aplica» (el nombre del resultado que cuentan
    todas las pantallas) y el detalle dice «No aplica (condición que no se da)»."""
    html = cuadro(client, nueve.procedure, nueve.na_cita)
    celda = re.search(rf'id="c-{nueve.na_cita.offer_id}-{nueve.na_cita.requirement_id}"[^>]*>(.*?)'
                      r"</(?:a|span)>\s*</td>", html, re.S)
    assert cell_text(html, nueve.na_cita).startswith("No aplica")
    assert celda is not None
    assert "No aplica (condición que no se da)" in visible(opinion_block(panel(html)))
    assert opinion.name_of(nueve.na_cita, evidence=evidencia(nueve.na_cita)) == "No aplica (condición que no se da)"
    garantia = SimpleNamespace(outcome=Outcome.CUMPLE, doubt="", facts={
        "aplica": False, "regla": not_applicable.GUARANTEE_RULE})
    assert opinion.name_of(garantia, evidence=Evidence()) == "No aplica"


# --- La exportación nombra la causa ------------------------------------------------------------------


def _filas(data):
    return {(s.offer.number, row.number): row for s in data.sheets for row in s.rows}


def test_la_exportacion_nombra_cada_causa_como_las_pantallas(client, three, procedure, evaluator):
    """REQ-205: la planilla y el cuadro dicen el mismo nombre que las pantallas para cada punto sin
    determinar («Sin dato suficiente para decidir», «Evidencia insuficiente en la oferta», «Se resuelve con
    una consulta externa», «No se pudo evaluar») y «No aplica (condición que no se da)»; la lista de
    nombres no se duplica."""
    open_matrix()
    a, b, c = three
    casos = {
        por_hacer.NE: point(procedure, evaluator, a, DECLARATION, Outcome.NO_DETERMINADO,
                            Doubt.SIN_DATO),
        por_hacer.EI: point(procedure, evaluator, b, DECLARATION, Outcome.NO_DETERMINADO,
                            Doubt.SIN_CORROBORAR, quotes=1),
        por_hacer.DF: point(procedure, evaluator, c, DECLARATION, Outcome.NO_DETERMINADO,
                            Doubt.EXTERNO),
        por_hacer.NSE: point(procedure, evaluator, a, GUARANTEE, Outcome.NO_DETERMINADO,
                             Doubt.NO_SE_PUDO_EVALUAR),
    }
    sin_documento = point(procedure, evaluator, b, GUARANTEE, Outcome.SIN_DOCUMENTO)
    na = point(procedure, evaluator, c, GUARANTEE, Outcome.CUMPLE,
               facts=facts_condicion_por_lectura(["a.pdf"]))
    cumple = point(procedure, evaluator, a, REGISTRY, Outcome.CUMPLE, quotes=1)
    data = export_service.collect(evaluator, procedure.pk, names=por_hacer.export_names)
    filas = _filas(data)

    def fila(result):
        return filas[(result.offer.number, result.requirement.number)]

    for clave, result in casos.items():
        nombre = por_hacer.RESULTADOS[clave]
        assert fila(result).proposed == nombre, clave
        assert fila(result).effective == nombre, clave
        assert "No determinado" not in (fila(result).proposed, fila(result).effective)
    assert fila(sin_documento).proposed == por_hacer.RESULTADOS[por_hacer.FD]
    assert fila(na).proposed == "No aplica (condición que no se da)"
    assert fila(na).effective == "No aplica (condición que no se da)"
    assert fila(cumple).proposed == "Cumple"
    textos = [t for _, _, cells in data.grid for t in cells]
    assert not any("No determinado" in t for t in textos)
    assert por_hacer.RESULTADOS[por_hacer.NSE] in textos or any(
        por_hacer.RESULTADOS[por_hacer.NSE] in t for t in textos)


def test_la_exportacion_sin_nombres_dice_lo_de_siempre(three, procedure, evaluator):
    """REQ-205: `assessment` no depende de `journey`: sin la función de nombres, el archivo dice lo de
    siempre (el único cambio de texto es el que pasa la vista)."""
    open_matrix()
    result = point(procedure, evaluator, three[0], DECLARATION, Outcome.NO_DETERMINADO,
                   Doubt.SIN_DATO)
    data = export_service.collect(evaluator, procedure.pk)
    assert _filas(data)[(result.offer.number, result.requirement.number)].proposed == (
        "No determinado")
    fuente = (ROOT / "assessment" / "services" / "export.py").read_text(encoding="utf-8")
    assert not re.search(r"^\s*(?:from|import) evaluon\.journey", fuente, re.M)


def test_la_descarga_del_excel_trae_las_causas_y_no_dice_no_determinado(client, three, procedure,
                                                                        evaluator):
    """REQ-205: el archivo que baja la Comisión (planilla y cuadro) nombra la causa."""
    open_matrix()
    a, b, c = three
    point(procedure, evaluator, a, DECLARATION, Outcome.NO_DETERMINADO, Doubt.SIN_DATO)
    point(procedure, evaluator, b, DECLARATION, Outcome.NO_DETERMINADO, Doubt.NO_SE_PUDO_EVALUAR)
    point(procedure, evaluator, c, DECLARATION, Outcome.CUMPLE,
          facts=facts_condicion_con_cita(["a.pdf"]))
    for documento in ("planilla", "cuadro"):
        respuesta = client.get(reverse("expedientes:s4_exportar_archivo",
                                       args=[procedure.pk, documento, "xlsx"]))
        assert respuesta.status_code == 200
        celdas = [t for rows in read_xlsx(b"".join(respuesta.streaming_content)).values() for row in rows for t in row]
        assert "Sin dato suficiente para decidir" in celdas or any(
            t.startswith("Sin dato suficiente para decidir") for t in celdas), documento
        assert any(t.startswith("No se pudo evaluar") for t in celdas), documento
        assert any(t.startswith("No aplica (condición que no se da)") for t in celdas), documento
        assert not any(t.startswith("No determinado") for t in celdas), documento


# --- El Cuadro: los botones de «Confirmar en conjunto» juntos -------------------------------------------


def test_los_botones_de_confirmar_en_bloque_van_juntos_en_un_contenedor(client, nueve):
    """REQ-205: como la franja de «volver a evaluar»: el texto y, debajo, un contenedor con todos los
    botones, que pasan de renglón juntos."""
    html = cuadro(client, nueve.procedure)
    inicio = html.index('<div class="cu-bloque"')
    franja = html[inicio:html.index("</div>\n      </div>", inicio) + 6]
    contenedor = re.search(r'<div class="cu-botones">(.*?)</div>', franja, re.S)
    assert contenedor, franja
    assert contenedor.group(1).count('class="btn secundario"') >= 2
    assert franja.index("Confirmar en conjunto") < franja.index('class="cu-botones"')
    css = (ROOT / "static" / "journey" / "cuadro.css").read_text(encoding="utf-8")
    assert ".cu-bloque .cu-botones { display: flex; flex-wrap: wrap;" in css


# --- El nombre por la causa: «Evidencia insuficiente» cuando hay algo de la oferta a la vista -----------

EI = por_hacer.RESULTADOS[por_hacer.EI]
NE = por_hacer.RESULTADOS[por_hacer.NE]


def _resultado(doubt, facts):
    return SimpleNamespace(outcome=Outcome.NO_DETERMINADO, doubt=doubt, facts=facts)


def test_adr0083_los_tres_casos_nuevos_son_evidencia_insuficiente_y_lo_demas_no_cambia():
    """ADR-0083 (T-397): un «falta un dato» con una contradicción ubicada de la ausencia, con texto de la
    oferta sobre la condición que no se pudo saber, o con una cifra de la oferta de la cuenta no hecha,
    es «Evidencia insuficiente»; un punto anterior (sin esas claves) o sin nada de la oferta, no."""
    cita = {"tipo": "oferta", "documento": "a.pdf", "pagina": 2, "texto": "Un texto."}
    contradice = absence.Verdict(_propuesta(), absence.Review(
        contradicts="si", quotes=[cita], wrote=1)).record()
    sin_cita = absence.Verdict(_propuesta(), absence.Review(
        contradicts="si", quotes=[], wrote=1)).record()
    con_cifra = facts_cuenta_no_hecha()
    sin_cifra = calc._facts(
        combine.Combined(outcome=combine.OUT_NO_DETERMINADO), calc.RULE_PERCENT, calc.TYPE_PERCENT,
        _cifras_garantia(con_total=False, con_monto=False), "", calc.NOT_CALCULATED, faltante="x")

    def condicion(why, citas=()):
        return {"regla": condition.RULE_UNSURE, "condicion_verificada": {
            "por_que_no_se_sabe": why, "citas": list(citas)}}

    ei = [{"ausencia": contradice}, con_cifra]
    ne = [{}, {"ausencia": sin_cita}, {"ausencia": {"resultado": absence.UNVERIFIED}}, sin_cifra,
          {"lectura": {"archivos": []}},
          {"cuenta": "basura", "ausencia": 3, "condicion_verificada": None}]
    # T-421 (REQ-222): la condición que no se pudo saber es «Falta saber si este punto aplica», con o
    # sin texto de la oferta a la vista: lo dice `facts.regla`, no las palabras del texto.
    cs = [condicion("sin_respuesta", [cita]), condicion("contradiccion", [cita]),
          condicion("lectura_incompleta"), condicion("sin_lectura"), condicion("contradiccion"),
          condicion("si_sin_cita"), condicion("citas_sin_ubicar"),
          condicion("contradiccion", [{"tipo": "oferta", "texto": ""}])]
    for facts in cs:
        assert por_hacer.cause_of(_resultado(Doubt.SIN_DATO, facts), False, Evidence()) == por_hacer.CS, facts
        assert por_hacer.cause_of(_resultado(Doubt.DUDA, facts), True, Evidence()) == por_hacer.CS, facts
    for facts in ei:
        assert por_hacer.cause_of(_resultado(Doubt.SIN_DATO, facts), False, Evidence()) == por_hacer.EI, facts
    for facts in ne:
        assert por_hacer.cause_of(_resultado(Doubt.SIN_DATO, facts), False, Evidence()) == por_hacer.NE, facts
    # Solo cambia el «falta un dato»: los demás motivos se nombran como siempre.
    assert por_hacer.cause_of(_resultado(Doubt.EXTERNO, ei[0]), True, Evidence()) == por_hacer.DF
    assert por_hacer.cause_of(_resultado(Doubt.NO_SE_PUDO_EVALUAR, ei[0]), True, Evidence()) == por_hacer.NSE
    assert por_hacer.cause_of(_resultado(Doubt.NO_SE_PUDO_LEER, ei[0]), False, Evidence()) == por_hacer.NE
    assert por_hacer.cause_of(_resultado(Doubt.LECTURA_INCOMPLETA, ei[0]), False, Evidence()) == por_hacer.NE


def test_adr0083_el_nombre_cambia_igual_en_toda_pantalla_y_las_cuentas_suman(client, nueve):
    """ADR-0083 (T-397): los puntos 2 y 7 se llaman y se cuentan «Evidencia insuficiente en la
    oferta» una sola vez en el Cuadro (celdas, filtros y pie), los mosaicos y la lista «Por hacer», la
    portada y el mapa, la exportación y la opinión; los puntos 8 y 9 siguen «No encontrado»; la suma
    de las cuentas es el total."""
    with memo.scope():
        cuentas = por_hacer.de(memo.matrix_page(nueve.user, nueve.procedure.pk))
    assert cuentas.por_resultado[por_hacer.EI] == 2
    assert cuentas.por_resultado[por_hacer.NE] == 2
    assert cuentas.por_resultado[por_hacer.CS] == 1
    assert sum(cuentas.por_resultado.values()) == cuentas.total_puntos
    for contados in cuentas.por_oferta.values():
        assert sum(contados.values()) == cuentas.requisitos
    tres = [nueve.cuenta_no_hecha, nueve.contradicha]
    dos = [nueve.sin_leer_responde, nueve.sin_leer_no_responde]
    html = cuadro(client, nueve.procedure)
    revisar = client.get(reverse("expedientes:cuadro", args=[nueve.procedure.pk]) + "?estado=revisar")
    filtros = {a.group(1): int(a.group(2)) for a in re.finditer(
        r'<a class="rv-chip" href="[^"]*"[^>]*>([^<]*?) \((\d+)\)</a>', revisar.content.decode())}
    assert filtros[EI] == 2 and filtros["Sin dato suficiente para decidir"] == 2
    assert filtros["Falta saber si este punto aplica"] == 1
    assert cell_text(html, nueve.sin_saber).startswith("Para revisar Falta saber si este punto aplica")
    for result in tres:
        assert cell_text(html, result).startswith(f"Para revisar {EI}"), result.pk
    for result in dos:
        assert cell_text(html, result).startswith(f"Para revisar {NE}"), result.pk
    pk = nueve.procedure.pk
    evaluacion = client.get(reverse("expedientes:evaluacion", args=[pk])).content.decode()
    from tests.journey._lista_t442 import mosaicos_de_la_propuesta, texto_de
    # T-442: los mosaicos ya no se dibujan en la pantalla; se leen los que declara el tema.
    mosaicos = {k: texto_de(t) for k, t in mosaicos_de_la_propuesta(nueve.user,
                                                                    nueve.procedure).items()}
    assert mosaicos["evidenciainsuficiente"].startswith(f"{EI} 2 puntos")
    assert mosaicos["noencontradoenlaoferta"].startswith(f"{NE} 2 puntos") if (
        "noencontradoenlaoferta" in mosaicos) else True
    assert "2 con evidencia insuficiente" in _texto(_detalle(evaluacion, "d-pendientes"))
    portada = visible(client.get(reverse("expedientes:portada", args=[pk])).content.decode())
    assert "2 con evidencia insuficiente" in portada
    for result in tres:
        for bloque in _vistas(client, nueve.procedure, result).values():
            assert visible(bloque).startswith(f"Opinión del sistema {EI}. ")
    for result in dos:
        for bloque in _vistas(client, nueve.procedure, result).values():
            assert visible(bloque).startswith(f"Opinión del sistema {NE}. ")
    for bloque in _vistas(client, nueve.procedure, nueve.sin_saber).values():
        assert visible(bloque).startswith("Opinión del sistema Falta saber si este punto aplica. ")
    filas = _filas(export_service.collect(nueve.user, pk, names=por_hacer.export_names))
    for result in tres:
        assert filas[(result.offer.number, result.requirement.number)].proposed == EI
    for result in dos:
        assert filas[(result.offer.number, result.requirement.number)].proposed == NE


def test_req210_la_frase_de_la_cuenta_no_hecha_dice_que_no_se_pudo_hacer_y_que_falta():
    """REQ-210: con `no_se_calculo`, la frase bajo el nombre es que no se pudo hacer la cuenta y lo que
    falta en pocas palabras, sea cual sea el nombre; un punto cuya lectura concluyó no la lleva."""
    ei = SimpleNamespace(outcome=Outcome.NO_DETERMINADO, doubt=Doubt.SIN_DATO, facts=facts_cuenta_no_hecha())
    assert opinion.phrase_of(ei) == "no se pudo hacer la cuenta: falta el total ofertado"
    varios = ("hay más de un importe con rótulo de garantía en los textos citados de la oferta "
              "(18.000,00; 21.000,00) y el sistema no pudo saber cuál es.")
    dos = SimpleNamespace(outcome=Outcome.SIN_DOCUMENTO, doubt="", facts=facts_cuenta_no_hecha(varios))
    assert opinion.phrase_of(dos) == ("no se pudo hacer la cuenta: hay más de un importe con rótulo "
                                      "de garantía en los textos citados de la oferta")
    concluido = SimpleNamespace(outcome=Outcome.CUMPLE, doubt="", facts=facts_cuenta_no_hecha())
    assert opinion.phrase_of(concluido, quoted=True) == ""


# --- Retoques de la verificación (hallazgos 1 a 6) ------------------------------------------------------


def test_adr0083_la_condicion_con_texto_ubicado_lo_muestra_y_se_llama_falta_saber_si_aplica(
        client, three, procedure, evaluator):
    """ADR-0083, REQ-205: cuando `condicion_verificada` trae una cita ubicada, el punto se llama
    «Falta saber si este punto aplica» (T-421) y «Qué encontró en la oferta» muestra esa cita (archivo,
    página, texto), no «Ningún texto»."""
    open_matrix()
    c = three[2]
    cita = {"tipo": "oferta", "documento": "oferta-economica.pdf", "pagina": 4,
            "texto": "Los precios pueden expresarse en dólares."}
    pair = SimpleNamespace(combined=combine.Combined(outcome=combine.OUT_NO_DETERMINADO,
                                                     doubt=combine.NO_DATA))
    unsure = condition._unsure(pair, _verdict(condition.ANSWER_UNKNOWN, "", quotes=[cita],
                                              why="si_sin_cita"), "si_sin_cita")
    result = point(procedure, evaluator, c, DECLARATION, unsure.outcome, unsure.doubt,
                   explanation=unsure.explanation, facts=unsure.facts)
    assert unsure.facts["condicion_verificada"]["citas"] == [cita]
    _en_las_dos(client, procedure, result,
                "Falta saber si este punto aplica — no se pudo saber si se da la condición",
                "Qué encontró en la oferta Archivo «oferta-economica.pdf», página 4: «Los precios "
                "pueden expresarse en dólares.»")
    for bloque in _vistas(client, procedure, result).values():
        assert "Ningún texto" not in visible(bloque)


def test_req208_lectura_incompleta_sin_cita_nombra_la_pagina_solo_si_podia_responder(
        client, three, procedure, evaluator):
    """REQ-208: con el motivo `lectura_incompleta` y sin cita, la frase bajo el nombre nombra la página
    sin leer solo si podía responder el requisito; si no podía, no la nombra y el aviso queda en
    «Dónde se buscó»."""
    open_matrix()
    a, b, _ = three
    resultados = {}
    for oferta, clase, nombre, kind, puede in ((a, REGISTRY, "ficha-tecnica.pdf", "tecnica", False),
                                               (b, REGISTRY, "constancia.pdf", "otro", True)):
        docs, pasos = run_documents(oferta, nombre)
        resultados[puede] = point(
            procedure, evaluator, oferta, clase, Outcome.NO_DETERMINADO, Doubt.LECTURA_INCOMPLETA,
            documents=docs, steps=pasos,
            facts={"lectura": facts_lectura(oferta, "formal", clase, kind, nombre)})
    assert opinion.reach_of(resultados[False].facts["lectura"]).relevant == []
    assert opinion.reach_of(resultados[True].facts["lectura"]).relevant == [("constancia.pdf", [3])]
    for bloque in _vistas(client, procedure, resultados[False]).values():
        visto = visible(bloque)
        frase = visto.split(" — ")[1].split(" El pliego pide")[0]
        assert "ficha-tecnica.pdf" not in frase and "la página 3" not in frase, frase
        assert ("Dónde se buscó Una página de «ficha-tecnica.pdf» no se pudo leer y no podía "
                "responderlo (la página 3).") in visto
    for bloque in _vistas(client, procedure, resultados[True]).values():
        frase = visible(bloque).split(" — ")[1].split(" El pliego pide")[0]
        assert "quedó sin leer la página 3 del archivo «constancia.pdf»" in frase


MALOS = {
    "documentos_leidos_entero": {"aplica": False, "regla": not_applicable.CONDITION_RULE,
                                 "condicion_verificada": {"condicion": CONDICION, "citas": [],
                                                          "documentos_leidos": 5},
                                 "documentos_leidos": 7},
    "documentos_leidos_con_nulos": {"aplica": False, "regla": not_applicable.CONDITION_RULE,
                                    "condicion_verificada": {"condicion": CONDICION,
                                                             "documentos_leidos": [None, 3]}},
    "citas_mal": {"aplica": False, "regla": not_applicable.CONDITION_RULE,
                  "condicion_verificada": {"condicion": CONDICION, "citas": [5, {"texto": 3}, "x"]}},
    "porque_lista": {"regla": condition.RULE_UNSURE, "condicion_verificada": {
        "condicion": CONDICION, "por_que_no_se_sabe": ["lista"], "citas": "x"}},
    "condicion_no_texto": {"regla": condition.RULE_UNSURE,
                           "condicion_verificada": {"condicion": 4, "por_que_no_se_sabe": 3}},
    "documento_id_texto": {"lectura": {"paginas_sin_leer": 1, "archivos": [
        {"documento_id": "zz", "archivo": "a.pdf", "paginas": [3], "podia_responder": True}]}},
    "pagina_x": {"lectura": {"archivos": [
        {"documento_id": 1, "archivo": "a.pdf", "paginas": ["x", None, True], "podia_responder": 1}]}},
    "lectura_no_lista": {"lectura": {"archivos": 5}},
    "faltante_entero": {"cuenta": {"tipo": calc.TYPE_PERCENT, "cifras": [], "operacion": "",
                                   "resultado": calc.NOT_CALCULATED, "faltante": 7}},
    "cifra_sin_nombre": {"cuenta": {"tipo": calc.TYPE_PERCENT, "operacion": "",
                                    "resultado": calc.NOT_CALCULATED, "faltante": "falta algo",
                                    "cifras": [{"valor": "3", "fuente": "oferta"},
                                               {"nombre": 9, "literal": "x"}, "z"]}},
    "cuenta_sin_resultado": {"cuenta": {"cifras": []}},
    "cuenta_hecha_rota": {"cuenta": {"tipo": calc.TYPE_PERCENT, "resultado": calc.COINCIDE,
                                     "operacion": ["x"], "cifras": 3}},
    "ausencia_rota": {"ausencia": {"resultado": absence.CONTRADICTED, "revision": {
        "citas_ubicadas": [{"texto": 5, "documento": 3, "pagina": "x"}, "y"]}}},
    "ausencia_pagina_texto": {"ausencia": {"resultado": absence.CONTRADICTED, "revision": {
        "citas_ubicadas": [{"texto": "Un texto.", "documento": ["a"], "pagina": "x"}]}}},
}


@pytest.mark.parametrize("clave", sorted(MALOS))
def test_un_facts_con_el_tipo_equivocado_no_tumba_ninguna_pantalla(client, nueve, clave):
    """REQ-205, REQ-207, REQ-208, REQ-210: un valor de `facts` con otra forma que la que escribe el
    sistema no se muestra y no rompe: el Cuadro, «Evaluación y dictamen», la portada, la página del punto
    y la exportación de todo el procedimiento responden 200, sin «None», «x» ni «Cifra: —»."""
    facts = MALOS[clave]
    aplica = facts.get("aplica") is False
    c = nueve.offers[2]
    result = point(nueve.procedure, nueve.user, c, REGISTRY,
                   Outcome.CUMPLE if aplica else Outcome.NO_DETERMINADO,
                   "" if aplica else Doubt.SIN_DATO, facts=facts)
    pk = nueve.procedure.pk
    for url in (reverse("expedientes:cuadro", args=[pk]) + f"?celda={c.pk}-{result.requirement_id}",
                reverse("expedientes:evaluacion", args=[pk]), reverse("expedientes:portada", args=[pk]),
                reverse("expedientes:s4_par", args=[pk, c.pk, result.requirement_id])):
        respuesta = client.get(url)
        assert respuesta.status_code == 200, (clave, url)
    bloque = visible(opinion_block(par_page(client, nueve.procedure, result)))
    for malo in ("None", "Cifra", "«3»", "cuenta: 7", "página x", "página True", "página None",
                 "Condición", "[", "{"):
        assert malo not in bloque, (clave, malo)
    export_service.collect(nueve.user, pk, names=por_hacer.export_names)
    for fmt in ("xlsx",):
        assert client.get(reverse("expedientes:s4_exportar_archivo",
                                  args=[pk, "planilla", fmt])).status_code == 200


def test_hallazgo_6_los_valores_sueltos_no_se_muestran():
    """REQ-210: `faltante = 7`, una cifra sin nombre, `documentos_leidos = [None, 3]` y una cuenta sin
    resultado no se muestran."""
    assert opinion.account_of({"tipo": calc.TYPE_PERCENT, "resultado": calc.NOT_CALCULATED,
                               "faltante": 7}).sentence == "No la hizo el sistema."
    assert opinion.account_of({"tipo": calc.TYPE_PERCENT, "resultado": calc.NOT_CALCULATED,
                               "cifras": [{"valor": "3"}, {"nombre": "x"}]}).figures == []
    assert opinion.account_of({"cifras": []}) is None
    assert opinion.account_of({"tipo": calc.TYPE_PERCENT, "resultado": calc.COINCIDE}) is None
    nova = SimpleNamespace(outcome=Outcome.CUMPLE, doubt="", facts=MALOS["documentos_leidos_con_nulos"])
    leida = opinion.ground_of(nova).reading
    assert "None" not in leida and "«" not in leida


# --- T-413: las 18 frases aprobadas (REQ-205, REQ-207, REQ-208, REQ-210, REQ-213) ----------------------
#
# Lo que la ficha dice a la vista, en tres líneas como máximo, comparado literal con las frases que
# aprobó el responsable (`entregables/2026-12-06/frases-de-la-opinion-para-revisar.html`). Todo lo demás
# (los renglones de antes: «Qué falta», «Qué encontró en la oferta», «Dónde se buscó»…) va plegado en
# «Ver el detalle», cerrado. Un oferente y un pliego inventados (un mantenimiento de equipos de aire
# acondicionado); los resultados y los `facts` se guardan directo, con los constructores reales de cada
# regla. Un test por situación, numeradas como en la página.

ROTULOS_VIEJOS = ("Qué falta", "Qué encontró en la oferta", "Dónde se buscó", "Dónde se busca",
                  "Con qué evidencia", "Por qué", "Qué le pregunta a la Comisión",
                  "La condición del pliego", "La cuenta", "Ver la explicación completa")
ARCHIVOS = {
    "constancia.pdf": ["Constancia de inscripción. La firma comercial se encuentra inscripta en el "
                       "padrón de proveedores con el número 004512."],
    "declaracion.pdf": ["El oferente no subcontratará ninguna parte del servicio."],
    "oferta.pdf": ["Declaro bajo juramento que me encuentro habilitado para contratar con el "
                   "organismo. El servicio se prestará con personal propio, sin subcontratar "
                   "ninguna parte. Se subcontratará la revisión de los equipos.",
                   "Plazo de entrega: 20 (veinte) días corridos. Los importes quedan sujetos a "
                   "revisión trimestral según el costo de los insumos. Los equipos cuentan con "
                   "garantía de fábrica."],
    "poliza.pdf": ["Póliza de seguro de caución. Suma asegurada: $ 21.000,00. Vigencia: 90 días.",
                   "Cláusulas generales de la póliza."],
}
CONSTANCIA = "se encuentra inscripta en el padrón de proveedores con el número 004512"
SUMA = "Suma asegurada: $ 21.000,00"
JURO = "Declaro bajo juramento que me encuentro habilitado para contratar con el organismo"
PERSONAL = "El servicio se prestará con personal propio, sin subcontratar ninguna parte"
SUBCONTRATA = "Se subcontratará la revisión de los equipos"
NO_SUBCONTRATA = "El oferente no subcontratará ninguna parte del servicio"
PLAZO = "Plazo de entrega: 20 (veinte) días corridos"
REVISION = "Los importes quedan sujetos a revisión trimestral según el costo de los insumos"
FABRICA = "Los equipos cuentan con garantía de fábrica"
SITUACIONES = {
    1: "El documento está y dice lo que pide el pliego", 2: "Hay que hacer una cuenta y da bien",
    3: "El documento está, pero el pliego lo pide firmado",
    4: "El pliego prohíbe algo y la oferta no trae ninguna condición que lo contradiga",
    5: "La oferta dice algo contrario a lo que pide el pliego",
    6: "Hay que hacer una cuenta y no da",
    7: "El requisito rige solo si pasa algo, y la oferta dice que no pasa",
    8: "El requisito rige solo si pasa algo, y la oferta no lo menciona",
    9: "El pliego da a elegir entre formas y la oferta eligió otra",
    10: "El pliego exige un documento y no está", 11: "Hay algo, pero no alcanza para decidir",
    12: "El pliego prohíbe algo y la oferta parece hacerlo",
    13: "El requisito rige solo si pasa algo, y la oferta dice las dos cosas",
    14: "No se pudo leer una página que podía tener la respuesta",
    15: "Falta un dato para hacer la cuenta",
    16: "La respuesta no está en la oferta sino en un registro",
    17: "El sistema falló al evaluar este punto", 18: "Requisito técnico",
    19: "Hay lectura pero no alcanza el dato"}


class _Vista(HTMLParser):
    """Separa lo que la opinión muestra a la vista de lo plegado en `<details class="op-detalle">`."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.depth, self.lineas, self.fuera, self.plegado = 0, [], [], []
        self.cerrado, self.rotulos, self._linea = None, 0, None

    def handle_starttag(self, tag, attrs):
        clases = (dict(attrs).get("class") or "").split()
        if tag == "details" and (self.depth or "op-detalle" in clases):
            self.depth += 1
            if self.depth == 1:
                self.cerrado = "open" not in dict(attrs)
        if self.depth:
            return
        if "op-et" in clases or "op-fila" in clases:
            self.rotulos += 1
        if tag == "p" and "op-linea" in clases:
            self._linea = []

    def handle_endtag(self, tag):
        if tag == "details" and self.depth:
            self.depth -= 1
        elif tag == "p" and self._linea is not None:
            self.lineas.append(" ".join("".join(self._linea).split()))
            self._linea = None

    def handle_data(self, data):
        (self.plegado if self.depth else self.fuera).append(data)
        if self._linea is not None and not self.depth:
            self._linea.append(data)


def a_la_vista(bloque):
    """`(líneas, texto de fuera del detalle, texto plegado, detalle cerrado, filas viejas a la vista)`."""
    vista = _Vista()
    vista.feed(bloque)
    return (vista.lineas, " ".join(" ".join(vista.fuera).split()),
            " ".join(" ".join(vista.plegado).split()), vista.cerrado, vista.rotulos)


@pytest.fixture
def caso(client, procedure, evaluator_user, operator_user):
    """Un oferente inventado con cuatro archivos que parecen reales (la póliza con su página 2 sin leer)
    y quien evalúa."""
    open_matrix()
    log_in(client, evaluator_user)
    offer = make_offer(procedure, operator_user, "Climatización del Sur S. A.", ARCHIVOS,
                       unread=[("poliza.pdf", 2)], kinds={"poliza.pdf": "garantia"})
    return SimpleNamespace(offer=offer, procedure=procedure, user=evaluator_user, client=client)


def requisito(caso, original, texto, depends_on=""):
    """Cambia un requisito del pliego del caso chico por uno que tenga sentido con la situación: su texto
    (y el del tramo del que sale) y, si rige solo si pasa algo, la condición que pone el pliego."""
    row = requirement(caso.procedure, original)
    with connection.cursor() as cursor:  # la matriz validada no se modifica: solo en esta prueba
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
        for table in ("tenders_requirement_quote", "tenders_requirement", "tenders_segment"):
            cursor.execute(f"ALTER TABLE {table} DISABLE TRIGGER USER")
    for quote in row.quotes.all():
        segment = quote.segment
        tm.Segment.objects.filter(pk=segment.pk).update(text=texto,
                                                        char_end=segment.char_start + len(texto))
        tm.RequirementQuote.objects.filter(pk=quote.pk).update(
            text=texto, char_start=segment.char_start, char_end=segment.char_start + len(texto))
    if depends_on:
        tm.Requirement.objects.filter(pk=row.pk).update(applicability="condicional",
                                                        depends_on=depends_on)
    return texto


def doc(caso, name):
    return caso.offer.documents.get(file_name=name)


def pagina(caso, name, text):
    return next(p.page for p in doc(caso, name).readings.get().passages.all() if text in p.text)


def citar(caso, result, name, text, order=1):
    """Una cita de la oferta del resultado: el archivo, su página y la frase tal cual está en ella."""
    reading = doc(caso, name).readings.get()
    start = reading.canonical_text.index(text)
    am.Citation.objects.create(
        result=result, order=order, kind=am.CitationKind.OFERTA, document=doc(caso, name),
        reading=reading, page=pagina(caso, name, text), char_start=start,
        char_end=start + len(text), text=text)
    return result


def lectura(caso, *, sin_leer=()):
    """`Run.documents` y los pedidos de lectura de los archivos, leídos completos; `sin_leer` son pares
    `(archivo, página)` que el informe de lectura dice que no se pudieron leer."""
    documentos = list(caso.offer.documents.order_by("file_name"))
    entradas = [{"document": d.pk, "title": d.file_name, "pages": len(ARCHIVOS[d.file_name]),
                 "unread_pages": [p for f, p in sin_leer if f == d.file_name]} for d in documentos]
    pasos = [[{"document": d.pk, "tokens": 9, "pages": [1, len(ARCHIVOS[d.file_name])]}
              for d in documentos] + [{"relevance": {}, "query": "x"}]]
    return entradas, pasos


def punto(caso, needle, outcome, doubt="", *, citas=(), sin_leer=(), **kwargs):
    """`point` de este oferente (los archivos leídos) con sus citas `(archivo, frase)`."""
    docs, pasos = lectura(caso, sin_leer=sin_leer)
    result = point(caso.procedure, caso.user, caso.offer, needle, outcome, doubt, documents=docs,
                   steps=pasos, **kwargs)
    for order, (name, text) in enumerate(citas, start=10):
        citar(caso, result, name, text, order)
    return result


def cita(caso, name, text):
    """`(la línea 2 de una cita, su enlace)`: «frase» · archivo, pág. N · ver."""
    n = pagina(caso, name, text)
    return (f"«{text}» · {name}, pág. {n} · ver",
            reverse("offers:document_original", args=[doc(caso, name).pk]) + f"#page={n}")


def ver(caso, numero, result, *lineas, enlaces=()):
    """Las dos pantallas de la ficha (el panel del Cuadro y la página del punto): lo que se ve es
    exactamente `lineas`, literal, y no son más de tres; ningún renglón viejo ni la jerga a la vista;
    el resto de lo que había está plegado en «Ver el detalle», cerrado; los enlaces «ver» son los que se
    piden; la situación es la `numero` de la página. Devuelve el bloque de la página del punto."""
    assert 1 <= len(lineas) <= 3
    bloques = _vistas(caso.client, caso.procedure, result)
    for pantalla, bloque in bloques.items():
        encontradas, fuera, plegado, cerrado, filas = a_la_vista(bloque)
        assert encontradas == list(lineas), (pantalla, encontradas)
        assert fuera == " ".join(["Opinión del sistema", *lineas]), (pantalla, fuera)
        assert filas == 0 and not any(r in fuera for r in ROTULOS_VIEJOS), pantalla
        assert cerrado is True and plegado.startswith("Ver el detalle"), pantalla  # cerrado, con todo adentro
        assert not JERGA.search(fuera) and not re.search(r"\bD\d{1,3}\b|\b[0-9a-f]{12,}\b", fuera)
        assert f'data-situacion="{numero}"' in bloque, pantalla
        vistos = re.findall(r'<a href="([^"]+)"[^>]*>ver</a>',
                            bloque.split('<details class="op-detalle">')[0])
        assert vistos == list(enlaces), (pantalla, vistos)
    guardar(numero, bloques["punto"], caso, result)
    return bloques["punto"]


def guardar(numero, bloque, caso, result):
    """Si se pide (`FICHAS_T413`), deja la ficha rendida para que se lea: una carpeta con un archivo por
    situación."""
    carpeta = os.environ.get("FICHAS_T413")
    if carpeta and "test_t413_s" in os.environ.get("PYTEST_CURRENT_TEST", ""):
        Path(carpeta).mkdir(parents=True, exist_ok=True)
        pagina = par_page(caso.client, caso.procedure, result)
        linea = re.search(r'<p class="op-pliego-pide">.*?</p>', pagina, re.S)
        bloque = (linea.group(0) if linea else "") + bloque  # la línea real, arriba de la opinión
        (Path(carpeta) / f"{numero:02d}.html").write_text(
            f'<h2>{numero} · {SITUACIONES[numero]}</h2>\n{bloque}', encoding="utf-8")


def cuenta(*, monto, valor, total, total_valor, con_total=True):
    """Las cifras de una cuenta de la garantía (5 % del total ofertado), con sus fuentes y sus citas."""
    cifras = [calc._figure("porcentaje de la garantía", Decimal("5"), "5 %", calc.SOURCE_PLIEGO,
                           calc._requirement_cite("La garantía será del 5 % del total ofertado.", r"%"))]
    if con_total:
        cifras.append(calc._figure(
            "total ofertado", Decimal(total_valor), total, calc.SOURCE_PORTAL,
            {"item": 1, "kind": "total", "label": "Total ofertado", "text": f"Total ofertado: {total}"}))
    cifras.append(calc._figure("monto de la garantía", Decimal(valor), monto, calc.SOURCE_OFFER,
                               {"documento": "poliza.pdf", "pagina": 1, "texto": f"Suma asegurada: {monto}"}))
    return cifras


def verdicto(texto, respuesta, fundamento, *, citas=(), leidos=(), por_que=""):
    dado = condition.Condition(texto, condition.fold(texto))
    return condition.Verdict(dado, respuesta, fundamento, por_que, list(citas), list(leidos))


def de_oferta(archivo, pagina_, texto):
    return {"tipo": "oferta", "documento": archivo, "pagina": pagina_, "texto": texto}


def test_t413_s01_el_documento_esta_y_dice_lo_que_pide_el_pliego(caso):
    """REQ-205 (frase 1): «Cumple.» y la primera oración de la lectura; la cita con su archivo, su
    página y el enlace para verla."""
    result = punto(caso, "constancia de inscripción", Outcome.CUMPLE, citas=[("constancia.pdf", CONSTANCIA)],
                   explanation="La oferta trae la constancia de inscripción en el registro de "
                               "proveedores. Está en el primer archivo, con su número.")
    texto, enlace = cita(caso, "constancia.pdf", CONSTANCIA)
    ver(caso, 1, result, "Cumple. La oferta trae la constancia de inscripción en el registro de "
        "proveedores.", texto, enlaces=[enlace])


def test_t413_s02_hay_que_hacer_una_cuenta_y_da_bien(caso):
    """REQ-210 (frase 2): la garantía y el porcentaje del total ofertado, con la cita de la póliza."""
    facts = calc._facts(
        combine.Combined(outcome=combine.OUT_CUMPLE), calc.RULE_PERCENT, calc.TYPE_PERCENT,
        cuenta(monto="$ 21.000,00", valor="21000.00", total="$ 420.000,00", total_valor="420000.00"),
        "5 % de 420000.00 = 21000.0000", calc.COINCIDE)
    result = punto(caso, "garantía de mantenimiento", Outcome.CUMPLE, citas=[("poliza.pdf", SUMA)],
                   explanation="$ 21.000,00 es el 5 % de $ 420.000,00.", facts=facts)
    texto, enlace = cita(caso, "poliza.pdf", SUMA)
    ver(caso, 2, result, "Cumple. La garantía es de $ 21.000,00, que es el 5 % del total ofertado "
        "($ 420.000,00).", texto, enlaces=[enlace])


def test_t413_s03_el_documento_esta_pero_el_pliego_lo_pide_firmado(caso):
    """REQ-213 (frase 3): «Cumple, falta mirar la firma.», la cita con su enlace y qué hacer."""
    firma = {"condiciones": ["firmada por el oferente"], "documentos": [{"archivo": "oferta.pdf", "pagina": 1}],
             "lectura": "La firma no se puede comprobar leyendo el texto."}
    result = punto(caso, "declaración jurada", Outcome.CUMPLE, citas=[("oferta.pdf", JURO)],
                   explanation="El documento está en la oferta, pero la firma no se puede comprobar "
                               "leyendo el texto: hay que mirarla en el original.",
                   facts={"regla": SIGNATURE_RULE, "firma": firma})
    texto, enlace = cita(caso, "oferta.pdf", JURO)
    ver(caso, 3, result,
        "Cumple, falta mirar la firma. Lo que pide este punto está en la oferta. La firma no se puede "
        "comprobar leyendo el texto.", texto,
        "Qué hacer: abra el original y mire si está firmada. Este punto no entra en la confirmación en "
        "conjunto.", enlaces=[enlace])


def test_t413_s04_el_pliego_prohibe_algo_y_la_oferta_no_trae_ninguna_condicion(caso):
    """REQ-207 (frase 4): «Cumple.», que nada de la oferta contradice el punto, y «Se leyeron completos los
    N archivos de la oferta.» porque de verdad se leyeron completos."""
    requisito(caso, "Cotizar en pesos", "No se admiten cláusulas de ajuste de precios.")
    result = punto(caso, "ajuste de precios", Outcome.CUMPLE,
                   explanation=criteria.absence_note(list(ARCHIVOS)), facts=facts_ausencia_cumple())
    ver(caso, 4, result, "Cumple. La oferta no trae nada que contradiga este punto del pliego.",
        "Se leyeron completos los 4 archivos de la oferta.")


def test_t413_s05_la_oferta_dice_algo_contrario_a_lo_que_pide_el_pliego(caso):
    """REQ-205 (frase 5): «No cumple.» y la primera oración de la lectura; la frase de la oferta."""
    requisito(caso, "validez de la oferta", "El plazo de entrega no podrá superar los 15 días corridos.")
    result = punto(caso, "plazo de entrega", Outcome.NO_CUMPLE, citas=[("oferta.pdf", PLAZO)],
                   explanation="El pliego fija un plazo máximo de entrega de 15 días y la oferta "
                               "ofrece 20. Por eso no cumple.")
    texto, enlace = cita(caso, "oferta.pdf", PLAZO)
    ver(caso, 5, result, "No cumple. El pliego fija un plazo máximo de entrega de 15 días y la oferta "
        "ofrece 20.", texto, enlaces=[enlace])


def test_t413_s06_hay_que_hacer_una_cuenta_y_no_da(caso):
    """REQ-210 (frase 6): lo que es la garantía, lo que debería ser y cuánto falta."""
    facts = calc._facts(
        combine.Combined(outcome=combine.OUT_NO_CUMPLE), calc.RULE_PERCENT, calc.TYPE_PERCENT,
        cuenta(monto="$ 12.000,00", valor="12000.00", total="$ 400.000,00", total_valor="400000.00"),
        "5 % de 400000.00 = 20000.0000", calc.DIFIERE)
    result = punto(caso, "garantía de mantenimiento", Outcome.NO_CUMPLE,
                   citas=[("poliza.pdf", "Suma asegurada: $ 21.000,00")], explanation="No coincide.",
                   facts=facts)
    texto, enlace = cita(caso, "poliza.pdf", SUMA)
    ver(caso, 6, result, "No cumple. La garantía es de $ 12.000,00; el 5 % del total ofertado "
        "($ 400.000,00) son $ 20.000,00. Faltan $ 8.000,00.",
        "«Suma asegurada: $ 12.000,00» · poliza.pdf, pág. 1 · ver", enlaces=[enlace])


def test_t413_s07_rige_solo_si_pasa_algo_y_la_oferta_dice_que_no_pasa(caso):
    """REQ-205 (frase 7): «No aplica.», la condición que pone el pliego y la frase de la oferta."""
    texto = "el oferente subcontrata"
    dado = verdicto(texto, condition.ANSWER_NOT_GIVEN, condition.BASIS_QUOTE,
                    citas=[de_oferta("oferta.pdf", 1, PERSONAL)], leidos=list(ARCHIVOS))
    requisito(caso, "declaración jurada", "Presentar la nómina de subcontratistas.", texto)
    result = punto(caso, "nómina de subcontratistas", Outcome.CUMPLE, explanation="No aplica: …",
                   facts={"regla": not_applicable.CONDITION_RULE, "aplica": False,
                          "condicion_verificada": dado.record(), "documentos_leidos": list(ARCHIVOS)})
    linea, enlace = cita(caso, "oferta.pdf", PERSONAL)
    ver(caso, 7, result, "No aplica. Este punto rige solo si se da la condición «el oferente subcontrata», y esta oferta dice "
        "que no.", linea, enlaces=[enlace])


def test_t413_s08_rige_solo_si_pasa_algo_y_la_oferta_no_lo_menciona(caso):
    """REQ-208 (frase 8): «No aplica.», que nada de la oferta muestra que se dé, y «Se leyeron completos…»."""
    dado = verdicto("el oferente es MiPyME", condition.ANSWER_NOT_GIVEN, condition.BASIS_READING,
                    leidos=list(ARCHIVOS))
    requisito(caso, "validez de la oferta", "Presentar el certificado MiPyME.", "el oferente es MiPyME")
    result = punto(caso, "certificado MiPyME", Outcome.CUMPLE, explanation="No aplica: …",
                   facts={"regla": not_applicable.CONDITION_RULE, "aplica": False,
                          "condicion_verificada": dado.record(), "documentos_leidos": list(ARCHIVOS)})
    ver(caso, 8, result, "No aplica. Este punto rige solo si se da la condición «el oferente es MiPyME», y nada en la oferta "
        "dice que sea así.", "Se leyeron completos los 4 archivos de la oferta.")


def test_t413_s09_el_pliego_da_a_elegir_entre_formas_y_la_oferta_eligio_otra(caso):
    """REQ-205 (frase 9): «No aplica.», la forma que pide el requisito y la que eligió la oferta, y el dato
    del Portal."""
    requisito(caso, "garantía de mantenimiento", "Presentar el pagaré a la vista suscripto por el oferente.")
    result = punto(caso, "pagaré a la vista", Outcome.CUMPLE,
                   explanation="No aplica: el requisito es de la garantía en pagaré y la oferta eligió "
                               "otra forma (el Portal informa «Seguro de caución»). Fuente: Portal.",
                   facts={"regla": not_applicable.GUARANTEE_RULE, "aplica": False,
                          "forma_requisito": ["pagare"], "forma_oferta": ["poliza"]})
    ver(caso, 9, result, "No aplica. Este requisito es para quien garantiza con pagaré; la oferta "
        "garantizó con póliza de seguro de caución.",
        "Dato del Portal de Compras: forma de garantía «Seguro de caución».")


def test_t413_s10_el_documento_no_esta(caso):
    """REQ-205, REQ-222 (frase 10): «Falta el documento.», lo que exige el pliego y que ninguno de los
    archivos leídos lo es, y qué hacer (cargar o intimar)."""
    result = punto(caso, "constancia de inscripción", Outcome.SIN_DOCUMENTO,
                   explanation=combine.ALL_READ if hasattr(combine, "ALL_READ") else "Inventado.")
    ver(caso, 10, result, "Falta el documento. El pliego exige: «Acompañar la constancia de inscripción "
        "del oferente en el registro de proveedores.» y ninguno de los 4 archivos leídos lo es.",
        "Qué hacer: si la tiene por otra vía, cárguela; si no, decida si se intima a presentarla.")


def test_t413_s11_hay_algo_pero_no_alcanza_para_decidir(caso):
    """REQ-205 (frase 11): «Evidencia insuficiente en la oferta.», la primera oración de la lectura, la
    frase de la oferta y qué hacer."""
    requisito(caso, "validez de la oferta",
              "Los equipos deben tener una garantía de fábrica de 12 meses como mínimo.")
    result = punto(caso, "garantía de fábrica", Outcome.NO_DETERMINADO, Doubt.DUDA,
                   citas=[("oferta.pdf", FABRICA)],
                   explanation="La oferta menciona la garantía de los equipos pero no dice por cuánto "
                               "tiempo; el pliego pide 12 meses. No se pudo decidir.")
    texto, enlace = cita(caso, "oferta.pdf", FABRICA)
    ver(caso, 11, result, "Evidencia insuficiente en la oferta. La oferta menciona la garantía de los "
        "equipos pero no dice por cuánto tiempo; el pliego pide 12 meses.", texto,
        "Qué hacer: decida si alcanza o si se pide una aclaración.", enlaces=[enlace])


def test_t413_s12_el_pliego_prohibe_algo_y_la_oferta_parece_hacerlo(caso):
    """REQ-207 (frase 12): «Evidencia insuficiente en la oferta.», que la oferta trae un texto que podría
    contradecir el punto, esa frase y qué hacer."""
    cc = combined_ausencia_contradicha(caso.offer, "oferta.pdf", REVISION)
    requisito(caso, "Cotizar en pesos", "No se admiten cláusulas de ajuste de precios.")
    result = punto(caso, "ajuste de precios", cc.outcome, cc.doubt, citas=[("oferta.pdf", REVISION)],
                   explanation=cc.explanation, facts=cc.facts)
    texto, enlace = cita(caso, "oferta.pdf", REVISION)
    ver(caso, 12, result, "Evidencia insuficiente en la oferta. La oferta trae una frase que podría "
        "contradecir este punto del pliego.", texto, "Qué hacer: decida si esa frase lo contradice.",
        enlaces=[enlace])


def test_t413_s13_rige_solo_si_pasa_algo_y_la_oferta_dice_las_dos_cosas(caso):
    """REQ-205, REQ-222 (frase 13): «Falta saber si este punto aplica.», cuándo rige, las dos frases de la
    oferta y qué hacer."""
    texto = "el oferente subcontrata"
    dado = verdicto(texto, condition.ANSWER_UNKNOWN, "", por_que="contradiccion",
                    citas=[de_oferta("oferta.pdf", 1, SUBCONTRATA),
                           de_oferta("declaracion.pdf", 1, NO_SUBCONTRATA)], leidos=list(ARCHIVOS))
    pair = SimpleNamespace(combined=combine.Combined(outcome=combine.OUT_NO_DETERMINADO,
                                                     doubt=combine.NO_DATA))
    ss = condition._unsure(pair, dado, "contradiccion")
    requisito(caso, "declaración jurada", "Presentar la nómina de subcontratistas.", texto)
    result = punto(caso, "nómina de subcontratistas", ss.outcome, ss.doubt, explanation=ss.explanation,
                   facts=ss.facts)
    uno, enlace_uno = cita(caso, "oferta.pdf", SUBCONTRATA)
    otro, enlace_otro = cita(caso, "declaracion.pdf", NO_SUBCONTRATA)
    ver(caso, 13, result, "Falta saber si este punto aplica. Rige solo si «el oferente subcontrata», y "
        "con lo leído no se pudo saber.", f"{uno} {otro}",
        "Qué hacer: indique si se da; si no se da, el punto no aplica.",
        enlaces=[enlace_uno, enlace_otro])


def test_t413_s14_no_se_pudo_leer_una_pagina_que_podia_tener_la_respuesta(caso):
    """REQ-208 (frase 14): «Sin dato suficiente para decidir.», qué página no se pudo leer y puede tener la
    respuesta, y qué hacer con el enlace a esa página."""
    document = doc(caso, "poliza.pdf")
    archivo = SimpleNamespace(document=SimpleNamespace(pk=document.pk, kind="garantia", file_name="poliza.pdf"))
    aviso = reach.record("formal", GUARANTEE, [{"document": document.pk, "title": "poliza.pdf", "page": 2}],
                         [archivo])
    result = punto(caso, "garantía de mantenimiento", Outcome.NO_DETERMINADO, Doubt.LECTURA_INCOMPLETA,
                   sin_leer=[("poliza.pdf", 2)], facts={"lectura": aviso})
    ver(caso, 14, result, "Sin dato suficiente para decidir. Lo que pide este punto no está en lo que se pudo leer. La "
        "página 2 de «poliza.pdf» no se pudo leer y puede tenerlo.", "Qué hacer: abra esa página · ver",
        enlaces=[reverse("offers:document_original", args=[document.pk]) + "#page=2"])


def test_t413_s15_falta_un_dato_para_hacer_la_cuenta(caso):
    """REQ-210 (frase 15): «Evidencia insuficiente en la oferta.», lo que hay y lo que falta para la
    cuenta, la frase de la póliza y qué hacer."""
    nh = calc._undetermined(
        combine.Combined(outcome=combine.OUT_NO_DETERMINADO, doubt=combine.NO_DATA), calc.RULE_PERCENT,
        calc.TYPE_PERCENT, cuenta(monto="$ 21.000,00", valor="21000.00", total="", total_valor="0",
                                  con_total=False), FALTANTE,
        "El pliego fija la garantía en el 5 % del total cotizado: ¿cuál es el monto y cuál el total?")
    result = punto(caso, "garantía de mantenimiento", nh.outcome, nh.doubt, explanation=nh.explanation,
                   facts=nh.facts)
    texto, enlace = cita(caso, "poliza.pdf", SUMA)
    ver(caso, 15, result, "Evidencia insuficiente en la oferta. La garantía es de $ 21.000,00, pero falta "
        "el total ofertado para saber si es el 5 %.", texto, "Qué hacer: compare con el total ofertado.",
        enlaces=[enlace])


def test_t413_s16_la_respuesta_no_esta_en_la_oferta_sino_en_un_registro(caso):
    """REQ-205 (frase 16): «Se resuelve con una consulta externa.», en qué registro se comprueba y qué
    hacer."""
    result = punto(caso, "certificado fiscal de libre deuda", Outcome.NO_DETERMINADO, Doubt.EXTERNO,
                   explanation=combine.NO_REASON[combine.EXTERNAL],
                   facts={"regla": "catalogo_externo", "externo": {
                       "tipos": [], "consultas": ["Registro de Deudores Fiscales"]}})
    ver(caso, 16, result, "Se resuelve con una consulta externa. Lo que pide este punto se comprueba en el Registro de "
        "Deudores Fiscales, no en la oferta.", "Qué hacer: haga la consulta y cargue el resultado.")


def test_t413_s17_el_sistema_fallo_al_evaluar_este_punto(caso):
    """REQ-206 (frase 17): «No se pudo evaluar.», que el sistema no llegó a evaluar, y qué hacer."""
    result = punto(caso, "validez de la oferta", Outcome.NO_DETERMINADO, Doubt.NO_SE_PUDO_EVALUAR,
                   explanation=combine.NOT_EVALUATED_NOTE)
    ver(caso, 17, result, "No se pudo evaluar. El sistema no llegó a evaluar este punto.",
        "Qué hacer: volver a evaluar este punto.")


def test_t413_s18_requisito_tecnico_espera_el_informe(caso):
    """REQ-205 (frase 18): «Espera el informe técnico.» y que lo decide el área técnica."""
    result = punto(caso, "validez de la oferta", Outcome.NO_DETERMINADO, Doubt.PENDIENTE_INFORME_TECNICO,
                   explanation="Pendiente del informe técnico.")
    ver(caso, 18, result, "Espera el informe técnico. Lo decide el área técnica; cuando cargue su "
        "informe, el punto se completa.")


def test_t413_no_dice_que_se_leyeron_completos_si_quedo_una_pagina_sin_leer(caso):
    """REQ-207, REQ-208: «Se leyeron completos los N archivos de la oferta.» solo si de verdad se leyeron
    completos: con una página sin leer en la corrida, ni la ausencia ni el «No aplica» lo dicen."""
    requisito(caso, "Cotizar en pesos", "No se admiten cláusulas de ajuste de precios.")
    ausencia = punto(caso, "ajuste de precios", Outcome.CUMPLE, sin_leer=[("poliza.pdf", 2)],
                     explanation=criteria.absence_note(list(ARCHIVOS)), facts=facts_ausencia_cumple())
    ver(caso, 4, ausencia, "Cumple. La oferta no trae nada que contradiga este punto del pliego.")
    dado = verdicto("el oferente es una MiPyME", condition.ANSWER_NOT_GIVEN, condition.BASIS_READING,
                    leidos=list(ARCHIVOS))
    na = punto(caso, "validez de la oferta", Outcome.CUMPLE, sin_leer=[("poliza.pdf", 2)],
               explanation="No aplica: …",
               facts={"regla": not_applicable.CONDITION_RULE, "aplica": False,
                      "condicion_verificada": dado.record(), "documentos_leidos": list(ARCHIVOS)})
    for bloque in _vistas(caso.client, caso.procedure, na).values():
        assert "Se leyeron completos" not in a_la_vista(bloque)[1]


def test_t413_la_primera_oracion_de_la_lectura_es_una_sola_oracion_y_no_un_parrafo(caso):
    """REQ-205: la línea 1 usa la primera oración de la explicación del modelo, nunca el párrafo; una
    oración larguísima se corta en una palabra; sin una lectura del modelo (una frase fija del sistema)
    dice lo que pide el punto."""
    assert opinion_frases.first_sentence("Primera cosa. Segunda cosa. Tercera.") == "Primera cosa."
    assert opinion_frases.first_sentence("Sin punto final") == "Sin punto final."
    larga = opinion_frases.first_sentence("palabra " * 80)
    assert len(larga) <= opinion_frases.SENTENCE_MAX + 1 and larga.endswith("…") and "  " not in larga
    assert opinion_frases.first_sentence("Vale $ 21.000,00 en total. Y sigue.") == "Vale $ 21.000,00 en total."
    parrafo = punto(caso, "constancia de inscripción", Outcome.CUMPLE,
                    citas=[("constancia.pdf", CONSTANCIA)],
                    explanation="Está la constancia. Además, la firma comercial figura inscripta. Y "
                                "tiene número de padrón.")
    visto = a_la_vista(_vistas(caso.client, caso.procedure, parrafo)["punto"])
    assert visto[0][0] == "Cumple. Está la constancia."
    assert "Además, la firma comercial" not in visto[1] and "Además, la firma comercial" in visto[2]
    fija = punto(caso, "validez de la oferta", Outcome.NO_CUMPLE, citas=[("oferta.pdf", PLAZO)],
                 explanation=combine.NO_REASON[combine.DOUBT])
    visto = a_la_vista(_vistas(caso.client, caso.procedure, fija)["punto"])
    assert visto[0][0].startswith("No cumple. La oferta no cumple lo que pide este punto.")


def test_t413_sin_el_original_no_ofrece_el_enlace_ver(caso):
    """REQ-205: quien no puede abrir el archivo original (sin rol de la Comisión) ve la misma ficha sin
    el enlace «ver»: el archivo y la página quedan escritos."""
    result = punto(caso, "constancia de inscripción", Outcome.CUMPLE, citas=[("constancia.pdf", CONSTANCIA)],
                   explanation="La oferta trae la constancia de inscripción.")
    found = opinion.build([result])[result.pk]
    con = render_to_string("journey/_opinion.html", {"o": found})
    sin = render_to_string("journey/_opinion.html", {"o": found, "sin_original": True})
    assert re.search(r">ver</a>", con) and not re.search(r">ver</a>", sin)
    assert "constancia.pdf, pág. 1" in a_la_vista(sin)[1]


def test_t413_el_pliego_pide_va_a_la_vista_arriba_de_la_opinion(caso):
    """REQ-205: arriba de la opinión, a la vista y fuera de sus tres líneas, «El pliego pide: «…»» con la
    oración del punto: en la página del punto, en el panel del Cuadro y en la ficha de «Por hacer»; una
    sola vez; cortada en palabra entera si pasa de 300 caracteres; el texto completo sigue plegado."""
    requisito(caso, "constancia de inscripción", "Acompañar la constancia de inscripción del oferente.")
    result = punto(caso, "constancia de inscripción", Outcome.NO_DETERMINADO, Doubt.SIN_DATO)
    linea = '<p class="op-pliego-pide"><b>El pliego pide:</b> «Acompañar la constancia de inscripción del oferente.»</p>'
    pantallas = {"punto": par_page(caso.client, caso.procedure, result),
                 "panel": panel(cuadro(caso.client, caso.procedure, result)),
                 "por hacer": evaluation(caso.client, caso.procedure)}
    for nombre, html in pantallas.items():
        assert html.count(linea) == 1, nombre
        assert html.index(linea) < html.index('<section class="op '), nombre
        assert "Ver el texto completo del pliego" in visible(html), nombre
        assert "El pliego pide: «" not in a_la_vista(opinion_block(html))[1], nombre
    larga = ("Constituir una garantía de mantenimiento de la oferta " * 12).strip()
    assert len(larga) > 300
    requisito(caso, "garantía de mantenimiento", larga)
    otro = punto(caso, "Constituir una garantía", Outcome.NO_DETERMINADO, Doubt.SIN_DATO)
    html = par_page(caso.client, caso.procedure, otro)
    dicho = re.search(r'El pliego pide:</b> «(.*?)»</p>', html).group(1)
    assert dicho.endswith("…") and len(dicho) <= 301 and not dicho.rstrip("…").endswith("Constituir un")
    assert dicho.rstrip("…") == larga[:len(dicho) - 1]
