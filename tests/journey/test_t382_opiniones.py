"""La opinión que no afirma dice qué falta, qué encontró y dónde se buscó, y la consulta externa se
llama por su nombre (feature 027, T-382; REQ-199, REQ-200, REQ-201, REQ-202, REQ-203).

Un punto «Sin dato suficiente para decidir» o «Evidencia insuficiente en la oferta» abre con «El pliego
pide», «Qué falta», «Qué encontró en la oferta», «Dónde se buscó» y «Qué le pregunta a la Comisión»;
uno que se resuelve con una consulta externa dice qué registro se consulta. Los puntos que afirman no
cambian. Resultados, citas y pedidos de lectura guardados directo, sin el modelo; todo el material es
inventado (P4)."""

import re
from types import SimpleNamespace

import pytest
from django.db import connection
from django.template.loader import render_to_string
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from evaluon.assessment import combine, not_applicable
from evaluon.assessment.models import Doubt, Outcome
from evaluon.journey import opinion, points, por_hacer
from tests.assessment.test_matrix import three  # noqa: F401  (fixture)
from tests.journey.test_opinion_fundada import (  # noqa: F401  (fixture)
    DECLARATION,
    GUARANTEE,
    REGISTRY,
    both_read,
    cuadro,
    evaluation,
    evaluator,
    panel,
    par_page,
    point,
    record,
    visible,
)
from tests.journey.test_t381_causas import causas  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db

LABEL = "7.5.3"
PART = "Declaración Jurada de Intereses"
CONDITION = "Completar y adjuntar la Declaración Jurada de Intereses"
DATUM = "La oferta trae otra declaración, pero no la de intereses."
ROWS = ("El pliego pide", "Qué falta", "Qué encontró en la oferta", "Dónde se buscó")


def sentence(label=LABEL, part=PART):
    return points.Sentence(label=label, parts=(
        ("Conflicto de intereses: el oferente deberá adjuntar la ", False),
        (part, True), (" firmada.", False)))


def shown(result, *, label=LABEL, part=PART, sentences=None):
    """`(Opinion, texto visible)` de `result`, armada y dibujada con el parcial de la opinión."""
    sents = sentences if sentences is not None else [sentence(label, part)]
    found = opinion.build([result], sentences={result.requirement_id: sents})[result.pk]
    text = visible(render_to_string("journey/_opinion.html", {"o": found}))
    # `visible` pone un espacio donde hay una etiqueta: se quita el que queda antes de la puntuación.
    return found, re.sub(r"\s+([.,;])", r"\1", text)


def condition(result_value="no_consta", text=CONDITION, datum=DATUM):
    return {"condicion": text, "dato": datum, "resultado": result_value, "cita": {}}


# --- (a) una consulta externa ---------------------------------------------------------------------


def make_missing(procedure, evaluator, offer, **extra):
    return point(procedure, evaluator, offer, DECLARATION, Outcome.SIN_DOCUMENTO,
                 explanation=opinion.ALL_READ, documents=record(offer), steps=both_read(offer),
                 facts={"condiciones": [condition()]}, **extra)


def test_un_documento_que_falta_dice_que_falta_donde_se_busco_y_que_ninguno_es(
        procedure, three, evaluator):
    """REQ-199, REQ-200, REQ-201, REQ-202: «Falta el documento» por un documento que no
    está: la frase dice qué falta y el punto; «El pliego pide», «Qué falta» con el dato de la
    condición, «Ningún texto que responda…» y «Dónde se buscó» con los archivos."""
    a = three[0]
    found, text = shown(make_missing(procedure, evaluator, a))
    print("\n[a]", text)
    assert f"Falta el documento — falta «{PART}» · punto {LABEL} del pliego" in text
    for row in ROWS:
        assert row in text, row
    assert [text.index(row) for row in ROWS] == sorted(text.index(row) for row in ROWS)
    assert f"Punto {LABEL}." in text
    assert f"«{CONDITION}» · no consta en la oferta. {DATUM}" in text
    assert "Ningún texto que responda a este punto del pliego." in text
    assert "En los 2 archivos de la oferta, completos. Ninguno es ese documento." in text
    assert a.documents.first().title in text and "anexo-inventado.pdf" in text
    for old in ("Por qué", "Con qué evidencia", "Del pliego", "falta el documento que pide"):
        assert old not in text, old
    # La explicación guardada es una frase fija: no hay «explicación completa».
    assert "Ver la explicación completa de la lectura" not in text
    assert found.result.explanation == opinion.ALL_READ  # lo guardado no cambia


def test_la_parte_marcada_larga_o_sin_punto_cambia_la_frase():
    """REQ-200: con la parte marcada de más de 60 caracteres, o sin punto guardado, la frase no
    nombra la parte."""
    result = SimpleNamespace(outcome=Outcome.SIN_DOCUMENTO, doubt="", facts={})
    long_part = "x" * 61
    assert opinion.phrase_of(result, where=opinion.Where(LABEL, long_part)) == (
        f"la oferta no trae lo que pide el punto {LABEL} del pliego")
    assert opinion.phrase_of(result, where=opinion.Where("", PART)) == (
        "la oferta no trae lo que pide este punto del pliego")
    assert opinion.phrase_of(result, where=opinion.Where(LABEL, "x" * 60)) == (
        f"falta «{'x' * 60}» · punto {LABEL} del pliego")


def test_mas_de_cinco_archivos_se_cuentan_y_se_pliegan(procedure, three, evaluator):
    """REQ-201: hasta 5 archivos se listan a la vista; con más, la cantidad y la lista plegada."""
    a = three[0]
    document = a.documents.first()
    many = [{"document": document.pk, "title": document.title, "pages": 1, "unread_pages": []},
            *({"document": 990000 + n, "title": f"anexo-{n}.pdf", "pages": 1, "unread_pages": []}
              for n in range(1, 7)),
            ]
    step = [[{"document": e["document"], "tokens": 1, "pages": [1, 1]} for e in many]]
    result = point(procedure, evaluator, a, DECLARATION, Outcome.SIN_DOCUMENTO,
                   documents=many, steps=step, facts={"condiciones": [condition()]})
    found, text = shown(result)
    assert "En los 7 archivos de la oferta, completos." in text
    assert "Ver los 7 archivos leídos" in text
    html = render_to_string("journey/_opinion.html", {"o": found})
    assert '<ul class="op-arch">' not in html
    few = point(procedure, evaluator, three[1], DECLARATION, Outcome.SIN_DOCUMENTO,
                documents=record(three[1]), steps=both_read(three[1]))
    html = render_to_string("journey/_opinion.html", {"o": shown(few)[0]})
    assert '<ul class="op-arch">' in html and "Ver los" not in visible(html)


# --- (b) una mención que no alcanza, con citas ---------------------------------------------------------


def test_una_mencion_que_no_alcanza_muestra_las_citas_y_que_se_leyo(procedure, three, evaluator):
    """REQ-199, REQ-201, REQ-202: «Evidencia insuficiente en la oferta» con citas: «Qué falta» dice que
    lo que encontró no alcanza; «Qué encontró en la oferta» trae la cita con su archivo, su página y
    el original; «Dónde se buscó» sigue ahí aunque haya citas."""
    b = three[1]
    result = point(procedure, evaluator, b, DECLARATION, Outcome.NO_DETERMINADO, Doubt.DUDA,
                   explanation="Se menciona la declaración, pero no se adjunta el documento.",
                   quotes=1, documents=record(b), steps=both_read(b),
                   facts={"condiciones": [condition("no_determinado")]})
    found, text = shown(result)
    print("\n[b]", text)
    title = b.documents.first().title
    assert text.startswith("Opinión del sistema Evidencia insuficiente en la oferta. Se menciona la "
                           "declaración, pero no se adjunta el documento. ")
    assert ("Ver el detalle Evidencia insuficiente en la oferta — con lo que encontró no pudo decidir"
            ) in text  # lo que antes se veía a la vista, plegado (T-413)
    assert f"«{CONDITION}» · lo que encontró no alcanza para afirmarlo. {DATUM}" in text
    assert f"Archivo «{title}», página 1:" in text and "ver el original" in text
    assert "Ningún texto que responda" not in text
    assert "En los 2 archivos de la oferta, completos." in text
    assert "Ninguno es ese documento" not in text  # no es «no se encontró el documento»
    assert "Ver la explicación completa de la lectura" in text
    assert "Se menciona la declaración, pero no se adjunta el documento." in text


# --- (c) una página ilegible ---------------------------------------------------------------------------


def make_illegible(procedure, evaluator, offer, pages=(1,)):
    ghost = 999000 + offer.pk
    return point(
        procedure, evaluator, offer, GUARANTEE, Outcome.NO_DETERMINADO, Doubt.NO_SE_PUDO_LEER,
        explanation="No se pudo leer la página 1 de «anexo-inventado.pdf», que podría responder "
                    "este requisito.",
        quotes=1, documents=record(offer, unread=list(pages)), steps=both_read(offer),
        facts={"regla": "ilegible_informe",
               "ilegible": {"documento": "anexo-inventado.pdf", "documento_id": ghost,
                            "archivo": "anexo-inventado.pdf", "pagina": pages[0],
                            "paginas": list(pages)}})


def test_una_pagina_ilegible_dice_cual_y_ofrece_el_original(procedure, three, evaluator):
    """REQ-199, REQ-200, REQ-201: la frase nombra la página y el archivo; «Qué falta» dice que hay que
    comprobar y que la respuesta puede estar en esa página; «Dónde se buscó» empieza por lo que no se
    pudo leer, con el enlace al original, y dice cuántos otros archivos se leyeron completos."""
    a = three[0]
    result = make_illegible(procedure, evaluator, a, pages=(1,))
    found, text = shown(result)
    print("\n[c]", text)
    assert "Sin dato suficiente para decidir — no se pudo leer la página 1 del archivo «anexo-inventado.pdf»" in text
    assert (f"Comprobar lo que pide el pliego: «{PART}». La respuesta puede estar en la página que no "
            "se pudo leer.") in text
    assert ("No se pudo leer: la página 1 del archivo «anexo-inventado.pdf» · ver el original "
            "Se leyó completo el otro archivo de la oferta.") in text
    html = render_to_string("journey/_opinion.html", {"o": found})
    assert reverse("offers:document_original", args=[999000 + a.pk]) + "#page=1" in html
    assert "Ver la explicación completa" not in text  # la nota guardada es la fija de la regla
    many = make_illegible(procedure, evaluator, three[1], pages=(2, 3))
    assert opinion.phrase_of(many) == (
        "no se pudo leer la página 2 del archivo «anexo-inventado.pdf» y 1 página más")


def test_lectura_incompleta_sin_cita_nombra_lo_que_quedo_sin_leer(procedure, three, evaluator):
    """REQ-200: «Lectura incompleta» sin cita: no está en lo que se leyó, y quedó sin leer la página
    N del archivo «X»."""
    a = three[0]
    result = point(procedure, evaluator, a, GUARANTEE, Outcome.NO_DETERMINADO,
                   Doubt.LECTURA_INCOMPLETA, documents=record(a, unread=[4]), steps=both_read(a))
    found, text = shown(result)
    assert ("Sin dato suficiente para decidir — no está en lo que se leyó, y quedó sin leer la página 4 "
            "del archivo «anexo-inventado.pdf»") in text
    assert "No se pudo leer: la página 4 del archivo «anexo-inventado.pdf»" in text


# --- (d) una cita que la revisión no sostuvo ------------------------------------------------------------


@pytest.mark.parametrize("answer, held", [("parcial", "no lo sostuvo entero"),
                                          ("no", "no la sostuvo")])
@pytest.mark.parametrize("said, concluded", [
    ("cumple", "concluyó «cumple»"), ("no_cumple", "concluyó «no cumple»"),
    (None, "llegó a una conclusión")])
def test_la_revision_que_no_sostuvo_la_conclusion_se_dice_en_la_linea(
        procedure, three, evaluator, answer, held, said, concluded):
    """REQ-199, REQ-200: «Qué falta» dice qué concluyó la primera lectura (lo guardado en
    `resultado_modelo` de las condiciones; sin ese dato, no nombra la conclusión) y que la revisión no
    la sostuvo, con la primera lectura y lo que dijo la revisión; la frase del resultado dice que hay
    un texto pero no alcanza."""
    a = three[0]
    stored = combine.apply_contrast(
        combine.Combined(outcome=combine.OUT_CUMPLE,
                         explanation="La oferta detalla los renglones con su precio."),
        answer, "Solo se ve un renglón cotizado.").explanation
    result = point(procedure, evaluator, a, GUARANTEE, Outcome.NO_DETERMINADO,
                   Doubt.SIN_CORROBORAR, explanation=stored, quotes=1,
                   documents=record(a), steps=both_read(a),
                   facts={"condiciones": [{**condition("cumple", "Cotizar cada renglón", ""),
                                           **({"resultado_modelo": said} if said else {})}]})
    if said == "cumple":  # T-496: «probablemente cumple» sale del paso de lectura guardado (cita ubicada)
        from evaluon.assessment import models as am
        am.Step.objects.create(
            run=result.run, offer=a, requirement=result.requirement, purpose=am.Purpose.GRUPO,
            group_index=0, documents=[],
            parsed={"resultado": "cumple", "resultado_derivado": "cumple", "citas_portal": [],
                    "citas_ubicadas": [{"documento": a.documents.first().pk, "pagina": 1, "inicio": 0,
                                        "fin": 10}]})
    found, text = shown(result)
    print(f"\n[d-{answer}]", text)
    # T-440 (REQ-224) y T-496: con la conclusión de la primera lectura y su evidencia guardadas, el nombre es
    # «Probablemente cumple» / «Probablemente no cumple»; sin ella, «Evidencia insuficiente en la oferta».
    name = {"cumple": "Probablemente cumple",
            "no_cumple": "Probablemente no cumple",
            None: "Evidencia insuficiente en la oferta"}[said]
    assert (f"{name} — hay un texto, pero al revisarlo no alcanza "
            f"para afirmar lo que pide el punto {LABEL} del pliego") in text
    assert (f"«Cotizar cada renglón» · la primera lectura {concluded} y la revisión {held}. "
            "Primera lectura: La oferta detalla los renglones con su precio. "
            "Al revisarla contra el texto citado: Solo se ve un renglón cotizado.") in text
    assert "contraste" not in text.lower()
    assert "Ver la explicación completa de la lectura" in text


# --- (e) una consulta externa, con registro y sin registro ----------------------------------------------


@pytest.mark.parametrize("consultas, phrase, falta", [
    (["Registro de Proveedores"], "al Registro de Proveedores",
     "La hoja de compliance de la oferta {n}, con el resultado de la consulta al Registro de "
     "Proveedores."),
    ([], "se verifica fuera de la oferta",
     "La hoja de compliance de la oferta {n}, con el resultado de esa consulta."),
    (["Registro de Proveedores", "situación de deuda del oferente"],
     "al Registro de Proveedores y a: situación de deuda del oferente",
     "La hoja de compliance de la oferta {n}, con el resultado de la consulta a: Registro de "
     "Proveedores y situación de deuda del oferente."),
    (["situación de deuda del oferente"], "a: situación de deuda del oferente",
     "La hoja de compliance de la oferta {n}, con el resultado de la consulta a: situación de "
     "deuda del oferente."),
])
def test_la_consulta_externa_dice_que_registro_y_que_no_sale_de_los_archivos(
        procedure, three, evaluator, consultas, phrase, falta):
    """REQ-203: «Se resuelve con una consulta externa» con la frase del registro guardado (o «se verifica
    fuera de la oferta»); «Qué falta» nombra la hoja de la oferta; «Dónde se busca» dice que no sale de
    los archivos; no dice «documento que falta»."""
    a = three[0]
    facts = {"regla": "catalogo_externo", "externo": {"tipos": [], "consultas": consultas}}
    result = point(procedure, evaluator, a, REGISTRY, Outcome.NO_DETERMINADO, Doubt.EXTERNO,
                   explanation=combine.NO_REASON[combine.EXTERNAL], documents=record(a),
                   steps=both_read(a), facts=facts)
    found, text = shown(result)
    print(f"\n[e-{len(consultas)}]", text)
    assert text.startswith("Opinión del sistema Se resuelve con una consulta externa. ")
    assert text.count("Qué hacer: haga la consulta y cargue el resultado.") == 1
    assert f"Ver el detalle Se resuelve con una consulta externa — {phrase}" in text  # plegado (T-413)
    assert falta.format(n=a.number) in text
    assert "Dónde se busca No sale de los archivos de la oferta: es una consulta que la Comisión hace " \
           "fuera del sistema. Cuando la hoja se sube en «Ofertas», este punto se evalúa con ella, " \
           "aunque informe que no cumple." in text
    for row in ("El pliego pide", "Qué falta"):
        assert row in text
    assert "Dónde se buscó" not in text and "Qué encontró" not in text
    assert "documento que falta" not in text


def test_el_registro_de_la_consulta_va_antes_del_estado_en_la_celda_del_cuadro(
        client, procedure, three, evaluator):
    """REQ-203: en la celda del Cuadro, debajo del nombre, el registro y el estado; sin registro, solo
    el estado."""
    a, b, _ = three
    with_registry = point(procedure, evaluator, a, REGISTRY, Outcome.NO_DETERMINADO, Doubt.EXTERNO,
                          facts={"externo": {"consultas": ["Registro de Proveedores"]}})
    without = point(procedure, evaluator, b, REGISTRY, Outcome.NO_DETERMINADO, Doubt.EXTERNO)
    html = cuadro(client, procedure)
    for result, note in ((with_registry, "Registro de Proveedores · Se resuelve con una consulta externa"),
                         (without, "Se resuelve con una consulta externa")):
        cell = re.search(rf'id="c-{result.offer_id}-{result.requirement_id}"[^>]*>(.*?)</a>', html,
                         re.S).group(1)
        text = " ".join(re.sub(r"<[^>]+>", " ", cell).split())
        assert "Espera un documento " in text and text.endswith(note), text
    espera = client.get(reverse("expedientes:cuadro", args=[procedure.pk]) + "?estado=espera")
    assert "Se resuelve con una consulta externa" in visible(espera.content.decode())


# --- Todo punto que no afirma tiene su «Qué falta» y su «Dónde se buscó» -----------------------------------


def test_toda_opinion_que_no_afirma_dice_que_falta_y_donde_se_busco(
        client, procedure, causas, evaluator):  # noqa: F811
    """REQ-199, REQ-201, REQ-203: un test que falla si una opinión de un punto que no afirma no tiene
    «Qué falta» y «Dónde se buscó» («Dónde se busca» en una consulta externa); los que afirman o
    esperan el informe no los tienen."""
    results = {name: getattr(causas, name) for name in vars(causas)}
    built = opinion.build(list(results.values()))
    for name, result in results.items():
        text = visible(render_to_string("journey/_opinion.html", {"o": built[result.pk]}))
        affirms = name in ("cumple", "no_cumple", "no_aplica", "espera", "rechazado")
        if name == "documento":
            assert "Qué falta" in text and "Dónde se busca " in text, name
        elif affirms:
            assert "Qué falta" not in text and "Dónde se buscó" not in text, name
            assert "Por qué" in text or "Con qué evidencia" in text, name
        else:
            assert "Qué falta" in text and "Dónde se buscó" in text, name
            assert "Por qué" not in text and "Con qué evidencia" not in text, name


def test_los_puntos_que_afirman_o_esperan_no_cambiaron(client, procedure, causas, evaluator):  # noqa: F811
    """REQ-199: «Cumple», «No cumple», «No aplica» y «Espera el informe técnico» siguen con «Por qué»
    y «Con qué evidencia» (o sin «Por qué» si no hay explicación), sin ninguna fila nueva."""
    built = opinion.build([causas.cumple, causas.no_cumple, causas.no_aplica, causas.espera])
    for name in ("cumple", "no_cumple", "no_aplica", "espera"):
        found = built[getattr(causas, name).pk]
        assert found.layout == "", name
        text = visible(render_to_string("journey/_opinion.html", {"o": found}))
        assert "Con qué evidencia" in text, name
        for row in ("El pliego pide", "Qué falta", "Qué encontró", "Dónde se busc"):
            assert row not in text, (name, row)
    assert "De la oferta" in visible(render_to_string(
        "journey/_opinion.html", {"o": built[causas.cumple.pk]}))


def test_la_pantalla_del_punto_y_el_panel_traen_las_filas_nuevas(client, procedure, causas,
                                                                 evaluator):  # noqa: F811
    """REQ-199, REQ-201: la página de un punto y el panel del Cuadro muestran las filas nuevas
    de un punto sin determinar, antes del texto completo y de la decisión."""
    for html in (panel(cuadro(client, procedure, causas.falta)),
                 par_page(client, procedure, causas.insuficiente)):
        text = visible(html)
        for row in ROWS:
            assert row in text, row
        assert html.index("Dónde se buscó") < html.index("Decisión de la Comisión")


# --- REQ-203: el nombre, en todas las pantallas -----------------------------------------------------------

OLD_NAMES = ("documento que falta", "documentos que faltan", "falta el documento que pide el pliego")


def test_ninguna_pantalla_dice_documento_que_falta(client, procedure, causas, evaluator):  # noqa: F811
    """REQ-200, REQ-203: ninguna pantalla de las secciones muestra «documento que falta» ni «falta el
    documento que pide el pliego»: las secciones, el Cuadro (con el filtro y cada celda abierta), la
    página de cada punto, «Por hacer» y el historial."""
    pages = {}
    for name in ("procedimiento", "pliego", "ofertas", "evaluacion", "portada", "barra", "cuadro"):
        response = client.get(reverse(f"expedientes:{name}", args=[procedure.pk]))
        assert response.status_code == 200, name
        pages[name] = visible(response.content.decode())
    pages["cuadro-filtro"] = visible(client.get(
        reverse("expedientes:cuadro", args=[procedure.pk]) + "?filtro=falta-documento"
    ).content.decode())
    for name in ("documento", "falta", "no_encontrado", "insuficiente"):
        result = getattr(causas, name)
        pages[f"cuadro-{name}"] = visible(cuadro(client, procedure, result))
        pages[f"par-{name}"] = visible(par_page(client, procedure, result))
    for name, text in pages.items():
        for old in OLD_NAMES:
            assert old not in text, (name, old)
    assert "Se resuelve con una consulta externa" in pages["cuadro-filtro"]
    assert "consulta externa" in pages["evaluacion"]


def test_el_nombre_y_las_cuentas_de_la_consulta_externa():
    """REQ-203: el tercer nombre y sus cuentas en singular y en plural, de la definición única."""
    assert por_hacer.RESULTADOS[por_hacer.DF] == "Se resuelve con una consulta externa"
    assert por_hacer.cuenta(por_hacer.DF, 1) == "1 se resuelve con una consulta externa"
    assert por_hacer.cuenta(por_hacer.DF, 2) == "2 se resuelven con una consulta externa"


def test_las_frases_viejas_ya_no_estan_en_el_codigo_de_las_pantallas():
    """REQ-200, REQ-203: el texto visible del código de `evaluon/journey` y sus plantillas no trae «documento
    que falta» (los identificadores internos, como `falta-documento`, no cuentan)."""
    root = __import__("pathlib").Path(__file__).resolve().parents[2] / "evaluon"
    found = []
    for folder in ("journey", "templates/journey", "static/journey"):
        for path in (root / folder).rglob("*"):
            if path.suffix in (".py", ".html", ".css", ".js") and path.is_file():
                text = path.read_text(encoding="utf-8")
                if "documento que falta" in text or "falta el documento que pide el pliego" in text:
                    found.append(path.name)
    assert not found, found


# --- Consultas: un número fijo -----------------------------------------------------------------------------


def test_armar_las_opiniones_no_suma_consultas_por_punto(procedure, three, evaluator):
    """REQ-201: `opinion.build` hace un número fijo de consultas: las mismas con cinco puntos que no
    afirman que con diez (los archivos leídos se piden también para los puntos con cita, sin una
    consulta más por punto)."""
    a, b, c = three

    def five():
        return [
            make_missing(procedure, evaluator, a),
            point(procedure, evaluator, b, DECLARATION, Outcome.NO_DETERMINADO, Doubt.DUDA,
                  quotes=1, documents=record(b), steps=both_read(b)),
            make_illegible(procedure, evaluator, c),
            point(procedure, evaluator, a, REGISTRY, Outcome.NO_DETERMINADO, Doubt.EXTERNO,
                  facts={"externo": {"consultas": ["Registro de Proveedores"]}}),
            point(procedure, evaluator, b, GUARANTEE, Outcome.NO_DETERMINADO,
                  Doubt.SIN_CORROBORAR, quotes=2, documents=record(b), steps=both_read(b))]

    first = five()
    second = first + five()
    counts = []
    for batch in (first, second):
        fresh = [type(r).objects.get(pk=r.pk) for r in batch]
        with CaptureQueriesContext(connection) as queries:
            built = opinion.build(fresh, sentences={})
        assert len(built) == len(batch)
        counts.append(len(queries))
    assert counts[0] == counts[1], counts
