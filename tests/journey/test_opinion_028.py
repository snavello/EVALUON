"""Las pantallas muestran la cuenta, el «No aplica» fundado, la ausencia y el aviso por punto de las
páginas sin leer (feature 028, T-397; REQ-205, REQ-207, REQ-208, REQ-210; ADR-0083, ADR-0091).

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

import re
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest
from django.urls import reverse

from evaluon.assessment import absence, calculations as calc, combine, condition, criteria, reach
from evaluon.assessment import models as am
from evaluon.assessment import not_applicable
from evaluon.assessment.models import Doubt, Outcome
from evaluon.assessment.services import export as export_service
from evaluon.assessment.services import matrix as matrix_service
from evaluon.journey import memo, opinion, por_hacer
from tests.assessment.test_export import read_xlsx
from tests.assessment.test_matrix import open_matrix, requirement, three  # noqa: F401  (fixture)
from tests.journey.test_opinion_fundada import (
    DECLARATION,
    GUARANTEE,
    REGISTRY,
    both_read,
    cell_text,
    cuadro,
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


def facts_cuenta_no_hecha(faltante=FALTANTE):
    return calc._facts(combine.Combined(outcome=combine.OUT_NO_DETERMINADO), calc.RULE_PERCENT,
                       calc.TYPE_PERCENT, _cifras_garantia(con_total=False), "",
                       calc.NOT_CALCULATED, faltante=faltante)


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


def facts_condicion_sin_saber(why="contradiccion"):
    verdicto = _verdict(condition.ANSWER_UNKNOWN, "", why=why)
    registro = {**verdicto.record(), "respuesta": condition.ANSWER_UNKNOWN,
                "respuesta_del_paso": condition.ANSWER_UNKNOWN, "por_que_no_se_sabe": why}
    return {"regla": condition.RULE_UNSURE, "condicion_verificada": registro}


def _propuesta():
    return absence.Proposal(1, "El pliego lo da por cumplido salvo que se diga lo contrario.",
                            "salvo que se diga lo contrario", "si")


def facts_ausencia_cumple():
    veredicto = absence.Verdict(_propuesta(), absence.Review(contradicts="no"))
    return {"regla": absence.RULE, "ausencia": veredicto.record()}


def facts_ausencia_contradicha(texto):
    cita = {"tipo": "oferta", "documento": "anexo-inventado.pdf", "pagina": 2, "inicio": 0,
            "fin": len(texto), "texto": texto}
    revision = absence.Review(contradicts="si", quotes=[cita], wrote=1)
    veredicto = absence.Verdict(_propuesta(), revision)
    assert veredicto.answer == absence.CONTRADICTED
    return {"ausencia": veredicto.record()}


def facts_lectura(offer, text, kind, name):
    """`facts.lectura` armado por `reach.record` con una página sin leer de un archivo del tipo `kind`."""
    document = offer.documents.first()
    archivo = SimpleNamespace(document=SimpleNamespace(pk=document.pk, kind=kind, file_name=name))
    return reach.record("formal", text, [{"document": document.pk, "title": name, "page": 3}],
                        [archivo])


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
    puntos.cuenta_no_hecha = point(
        procedure, evaluator, b, GUARANTEE, Outcome.NO_DETERMINADO, Doubt.SIN_DATO,
        explanation=f"No se pudo hacer la cuenta: {FALTANTE}", facts=facts_cuenta_no_hecha())
    puntos.na_cita = point(
        procedure, evaluator, a, DECLARATION, Outcome.CUMPLE, documents=record(a),
        explanation="No aplica: …", facts=facts_condicion_con_cita(titulos))
    puntos.na_lectura = point(
        procedure, evaluator, b, DECLARATION, Outcome.CUMPLE, documents=record(b),
        explanation="No aplica: …", facts=facts_condicion_por_lectura(titulos))
    puntos.sin_saber = point(
        procedure, evaluator, c, DECLARATION, Outcome.NO_DETERMINADO, Doubt.SIN_DATO,
        documents=record(c), steps=both_read(c),
        explanation="No se puede afirmar si se da la condición.",
        facts=facts_condicion_sin_saber())
    _pregunta(procedure, puntos.sin_saber, combine.condition_question(CONDICION))
    puntos.ausencia = point(
        procedure, evaluator, a, REGISTRY, Outcome.CUMPLE, documents=record(a), steps=both_read(a),
        explanation=criteria.absence_note(titulos), facts=facts_ausencia_cumple())
    puntos.contradicha = point(
        procedure, evaluator, b, REGISTRY, Outcome.NO_DETERMINADO, Doubt.SIN_DATO,
        documents=record(b), steps=both_read(b), quotes=1,
        explanation="No se pudo leer lo que pide.",
        facts=facts_ausencia_contradicha(b.documents.first().readings.get().canonical_text[:10]))
    _pregunta(procedure, puntos.contradicha,
              "¿Cumple la oferta lo que pide el pliego? La revisión encontró un texto que podría "
              "contradecirlo.")
    puntos.sin_leer_responde = point(
        procedure, evaluator, c, GUARANTEE, Outcome.NO_DETERMINADO, Doubt.LECTURA_INCOMPLETA,
        documents=record(c, unread=[3]), steps=both_read(c),
        facts={"lectura": facts_lectura(c, GUARANTEE, "garantia", "poliza-caucion.pdf")})
    puntos.sin_leer_no_responde = point(
        procedure, evaluator, c, REGISTRY, Outcome.NO_DETERMINADO, Doubt.LECTURA_INCOMPLETA,
        documents=record(c, unread=[3]), steps=both_read(c),
        facts={"lectura": facts_lectura(c, REGISTRY, "tecnica", "ficha-tecnica.pdf")})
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


def test_req210_la_cuenta_que_no_se_hizo_dice_que_no_la_hizo_el_sistema_y_por_que(client, nueve):
    """REQ-210: sin operación (`no_se_calculo`), la pantalla dice que la cuenta no la hizo el sistema
    y por qué (el texto llano de `faltante`), con la cifra que sí encontró."""
    _en_las_dos(
        client, nueve.procedure, nueve.cuenta_no_hecha,
        f"La cuenta No la hizo el sistema: {FALTANTE}",
        "Monto de la garantía: 21.000,00 · Archivo «poliza-caucion.pdf», página 3")
    for bloque in _vistas(client, nueve.procedure, nueve.cuenta_no_hecha).values():
        assert "La hizo el sistema" not in visible(bloque)


def test_req210_dos_importes_sin_saber_cual_es_se_dice_en_llano(client, three, procedure,
                                                                  evaluator):
    """REQ-210: el `faltante` de «hay más de un importe» llega a la pantalla tal cual."""
    open_matrix()
    faltante = ("hay más de un importe con rótulo de garantía en los textos citados de la oferta "
                "(18.000,00; 21.000,00) y el sistema no pudo saber cuál es.")
    result = point(procedure, evaluator, three[2], GUARANTEE, Outcome.NO_DETERMINADO,
                   Doubt.SIN_DATO, facts=facts_cuenta_no_hecha(faltante))
    _en_las_dos(client, procedure, result, f"No la hizo el sistema: {faltante}")


def test_req210_un_tipo_de_cuenta_desconocido_no_rompe_la_pantalla(client, three, procedure,
                                                                    evaluator):
    """REQ-210: los plazos en días están apagados, pero un tipo que la pantalla no conoce se dice con
    su operación y no rompe nada; un `facts.cuenta` mal formado se ignora."""
    open_matrix()
    a, b, _ = three
    desconocido = {"regla": "otra", "cuenta": {
        "tipo": "plazo_en_dias", "cifras": [{"nombre": "plazo", "literal": "30", "fuente": "x"}],
        "operacion": "30 días contra 45 días", "resultado": calc.COINCIDE}}
    uno = point(procedure, evaluator, a, GUARANTEE, Outcome.CUMPLE, quotes=1, facts=desconocido)
    _en_las_dos(client, procedure, uno, "La hizo el sistema: 30 días contra 45 días; coincide.")
    roto = point(procedure, evaluator, b, GUARANTEE, Outcome.CUMPLE, quotes=1,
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
    """REQ-205: el punto sigue sin determinar con su nombre de siempre; la opinión dice la condición y
    por qué no se pudo saber; la pregunta a la Comisión nombra la condición."""
    _en_las_dos(
        client, nueve.procedure, nueve.sin_saber,
        "No encontrado en la oferta",
        f"Qué falta No se pudo saber si se da la condición «{CONDICION}» · los archivos de la oferta "
        "se contradicen sobre la condición.",
        f"¿La oferta cumple la condición «{CONDICION}»? Si no la cumple, el requisito no aplica a esta "
        "oferta.")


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
    """REQ-207: si la revisión encontró un texto que lo contradice, el punto no sale «Cumple»: dice
    dónde está (archivo y página), muestra la cita a la vista y la pregunta."""
    _en_las_dos(
        client, nueve.procedure, nueve.contradicha,
        "Qué falta Se propuso cumplido por ausencia · pero la revisión encontró en la oferta un texto "
        "que podría contradecirlo: el archivo «anexo-inventado.pdf», página 2.",
        "Qué encontró en la oferta Archivo «",
        "Qué le pregunta a la Comisión ¿Cumple la oferta lo que pide el pliego?")


def test_req207_sin_cita_guardada_la_ausencia_contradicha_muestra_el_texto_de_la_revision(
        client, three, procedure, evaluator):
    """REQ-207: si el punto no guardó la cita entre las de la oferta, el texto de la revisión se ve
    igual, con su archivo y su página."""
    open_matrix()
    texto = "Las constancias no son exigibles en esta oferta."
    result = point(procedure, evaluator, three[0], REGISTRY, Outcome.NO_DETERMINADO, Doubt.SIN_DATO,
                   facts=facts_ausencia_contradicha(texto))
    _en_las_dos(client, procedure, result,
                f"Archivo «anexo-inventado.pdf», página 2: «{texto}»")


# --- REQ-208: el aviso por punto ---------------------------------------------------------------------


def test_req208_la_pagina_sin_leer_que_podia_responder_lo_dice(client, nueve):
    """REQ-208: una página sin leer de un archivo que podía responder el requisito lo dice, con el
    archivo y la página, y el enlace al original."""
    c = nueve.offers[2]
    original = reverse("offers:document_original", args=[c.documents.first().pk]) + "#page=3"
    for pantalla, bloque in _vistas(client, nueve.procedure, nueve.sin_leer_responde).items():
        assert ("Una página de «poliza-caucion.pdf» no se pudo leer y podía responder este "
                "requisito (la página 3).") in visible(bloque), pantalla
        assert original in bloque, pantalla
        assert "no podía responderlo" not in visible(bloque)


def test_req208_la_pagina_sin_leer_que_no_podia_responder_lo_dice(client, nueve):
    """REQ-208: la que no podía responderlo lo dice así."""
    for pantalla, bloque in _vistas(client, nueve.procedure, nueve.sin_leer_no_responde).items():
        assert ("Una página de «ficha-tecnica.pdf» no se pudo leer y no podía responderlo "
                "(la página 3).") in visible(bloque), pantalla
        assert "podía responder este requisito" not in visible(bloque)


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
    assert opinion.name_of(nueve.na_cita) == "No aplica (condición que no se da)"
    garantia = SimpleNamespace(outcome=Outcome.CUMPLE, doubt="", facts={
        "aplica": False, "regla": not_applicable.GUARANTEE_RULE})
    assert opinion.name_of(garantia) == "No aplica"


# --- La exportación nombra la causa ------------------------------------------------------------------


def _filas(data):
    return {(s.offer.number, row.number): row for s in data.sheets for row in s.rows}


def test_la_exportacion_nombra_cada_causa_como_las_pantallas(client, three, procedure, evaluator):
    """REQ-205: la planilla y el cuadro dicen el mismo nombre que las pantallas para cada punto sin
    determinar («No encontrado en la oferta», «Evidencia insuficiente en la oferta», «Se resuelve con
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
    assert fila(sin_documento).proposed == por_hacer.RESULTADOS[por_hacer.NE]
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
        assert "No encontrado en la oferta" in celdas or any(
            t.startswith("No encontrado en la oferta") for t in celdas), documento
        assert any(t.startswith("No se pudo evaluar") for t in celdas), documento
        assert any(t.startswith("No aplica (condición que no se da)") for t in celdas), documento
        assert not any(t.startswith("No determinado") for t in celdas), documento
