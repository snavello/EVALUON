"""La opinión del sistema, fundada y primero (feature 026, T-380; REQ-193, REQ-194, REQ-195, REQ-196,
REQ-197).

Cada punto abre con «Opinión del sistema» (el resultado con una frase llana, por qué, con qué evidencia
y qué le pregunta a la Comisión); después, el texto completo del pliego y de la oferta; después, la
decisión de la Comisión; al pie, el estado y el registro. Lo leído se dice con archivos, el aviso de
que decide la Comisión va una vez por pantalla, ningún motivo se muestra con su nombre interno y el
resultado se llama igual en la celda del Cuadro y en el detalle.

Resultados, citas y pedidos de lectura guardados directo, sin el modelo; todo el material es
inventado (P4)."""

import re
from html import unescape
from types import SimpleNamespace

import pytest
from django.urls import reverse

from evaluon.assessment import combine, not_applicable
from evaluon.assessment.models import Doubt, Outcome
from evaluon.assessment import models as am
from evaluon.journey import opinion, por_hacer
from evaluon.assessment.inclination import Evidence
from tests.accounts.test_session import TEST_PASSWORD
from tests.assessment.test_matrix import decide, requirement, three  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db

DECLARATION = "declaración jurada"
REGISTRY = "constancia de inscripción"
GUARANTEE = "garantía de mantenimiento"
NOTICE = re.compile(r"decide la Comisi[oó]n", re.I)
# Los nombres internos de los motivos (`Doubt`) que la spec saca de la vista (REQ-196).
INTERNAL = ("Lectura incompleta", "Sin corroborar", "Falta un dato", "Sin cita ubicada",
            "Contradicción entre documentos", "(duda)", "· Duda", "contraste")
ALIAS = re.compile(r"\bD\d{1,3}\b")


# --- Ayudas ---------------------------------------------------------------------------------------


def visible(html):
    """El texto que se ve (o se despliega) de una página: sin scripts, estilos ni comentarios."""
    html = re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S | re.I)
    html = re.sub(r"<!--.*?-->", " ", html, flags=re.S)
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", html)).split())


def log_in(client, user):
    assert client.login(username=user.username, password=TEST_PASSWORD)


def point(procedure, user, offer, needle, outcome, doubt="", *, explanation="Inventado.",
          quotes=0, documents=None, steps=None, facts=None):
    """Un resultado nuevo del par (oferta × requisito) en una evaluación propia, con `quotes` citas
    de la oferta (una por página), la cita del pliego, los documentos que analizó la evaluación
    (`Run.documents`) y los pedidos de lectura del requisito (`Step.documents`)."""
    row = requirement(procedure, needle)
    version = procedure.matrix_versions.get(number=1)
    request = am.Request.objects.create(
        procedure=procedure, matrix_version=version, offers=[offer.pk], requirements=None,
        cause=am.Cause.MATRIZ, requested_by=user)
    run = am.Run.objects.create(
        request=request, offer=offer, matrix_version=version,
        number=am.Run.objects.filter(offer=offer).count() + 1, channel=am.Channel.SCREEN,
        documents=documents or [], norms={}, models_used={}, parameters={}, prompt_versions={})
    result = am.Result.objects.create(
        run=run, offer=offer, requirement=row, outcome=outcome, doubt=doubt,
        exigence=am.Exigence.CONDICION, explanation=explanation, facts=facts or {})
    document = offer.documents.first()
    reading = document.readings.get()
    order = 0
    for page in range(1, quotes + 1):
        order += 1
        am.Citation.objects.create(
            result=result, order=order, kind=am.CitationKind.OFERTA, document=document,
            reading=reading, page=page, char_start=0, char_end=10,
            text=reading.canonical_text[:10])
    quote = row.quotes.first()
    if quote is not None:
        am.Citation.objects.create(result=result, order=order + 1, kind=am.CitationKind.PLIEGO,
                                   requirement_quote=quote, text=quote.text)
    for index, docs in enumerate(steps or [], start=1):
        am.Step.objects.create(run=run, offer=offer, requirement=row, purpose=am.Purpose.GRUPO,
                               group_index=index, documents=docs)
    return result


def record(offer, *, unread=()):
    """`Run.documents` con el documento de la oferta y un anexo inventado: `unread` son las páginas
    del anexo que no se pudieron leer."""
    document = offer.documents.first()
    return [{"document": document.pk, "title": document.title, "pages": 2, "unread_pages": []},
            {"document": 999000 + offer.pk, "title": "anexo-inventado.pdf", "pages": 5,
             "unread_pages": list(unread)}]


def both_read(offer):
    """Un pedido de lectura que leyó los dos archivos de `record`."""
    return [[{"document": offer.documents.first().pk, "tokens": 9, "pages": [1, 2]},
             {"document": 999000 + offer.pk, "tokens": 9},
             {"relevance": {}, "query": "x"}]]


def par_page(client, procedure, result):
    url = reverse("expedientes:s4_par", args=[procedure.pk, result.offer_id,
                                               result.requirement_id])
    response = client.get(url)
    assert response.status_code == 200
    return response.content.decode()


def cuadro(client, procedure, result=None):
    query = f"?celda={result.offer_id}-{result.requirement_id}" if result is not None else ""
    response = client.get(reverse("expedientes:cuadro", args=[procedure.pk]) + query)
    assert response.status_code == 200
    return response.content.decode()


def panel(html):
    return html[html.index('id="cu-panel"'):]


def evaluation(client, procedure):
    response = client.get(reverse("expedientes:evaluacion", args=[procedure.pk]))
    assert response.status_code == 200
    return response.content.decode()


def opinion_block(html, start=0):
    at = html.index('<section class="op ', start)
    return html[at:html.index("</section>", at) + len("</section>")]


def cell_text(html, result):
    found = re.search(rf'id="c-{result.offer_id}-{result.requirement_id}"[^>]*>(.*?)</(?:a|span)>'
                      r"\s*</td>", html, re.S)
    assert found, result
    inner = re.sub(r'<span class="cu-sr">.*?</span>', "", found.group(1), flags=re.S)
    return " ".join(re.sub(r"<[^>]+>", " ", inner).split())


# --- REQ-196: cada motivo, en lenguaje llano -------------------------------------------------------

# La tabla «Los textos» de la spec 026, literal, con las frases de la enmienda del 2026-12-05 (REQ-198,
# que las reemplaza para un punto sin determinar): (resultado, motivo, con texto de la oferta, frase).
# Todas sus filas están en `tests/journey/test_t381_causas.py`.
SPEC_TABLE = [
    # T-382 (REQ-200): sin punto ni parte marcada guardados, la frase no nombra el documento.
    (Outcome.SIN_DOCUMENTO, "", False,
     "Falta el documento — la oferta no trae lo que pide este punto del pliego"),
    (Outcome.NO_DETERMINADO, Doubt.DUDA, True,
     "Evidencia insuficiente en la oferta — con lo que encontró no pudo decidir"),
    (Outcome.NO_DETERMINADO, Doubt.SIN_CORROBORAR, True,
     "Evidencia insuficiente en la oferta — hay un texto, pero al revisarlo no alcanza para "
     "afirmar lo que pide este punto del pliego"),
    (Outcome.NO_DETERMINADO, Doubt.CONTRADICCION, True,
     "Evidencia insuficiente en la oferta — dos archivos de la oferta dicen cosas opuestas"),
    (Outcome.NO_DETERMINADO, Doubt.LECTURA_INCOMPLETA, True,
     "Evidencia insuficiente en la oferta — con lo que encontró no pudo decidir, y una parte de la "
     "oferta quedó sin leer"),
    (Outcome.NO_DETERMINADO, Doubt.LECTURA_INCOMPLETA, False,
     "Sin dato suficiente para decidir — no está en lo que se leyó, y una parte de la oferta quedó sin "
     "leer"),
    (Outcome.NO_DETERMINADO, Doubt.SIN_DATO, False,
     "Sin dato suficiente para decidir — la oferta no trae lo que pide este punto del pliego"),
    (Outcome.NO_DETERMINADO, Doubt.SIN_CITA, False,
     "Evidencia insuficiente en la oferta — la frase en que se apoyaba no se encontró tal cual en "
     "los archivos"),
    (Outcome.NO_DETERMINADO, Doubt.EXTERNO, False,
     "Se resuelve con una consulta externa — se verifica fuera de la oferta"),
    (Outcome.NO_DETERMINADO, Doubt.NO_SE_PUDO_LEER, False,
     "Sin dato suficiente para decidir — no se pudo leer el archivo de la oferta"),
]


def fake(outcome, doubt="", facts=None):
    return SimpleNamespace(outcome=outcome, doubt=doubt, facts=facts or {})


@pytest.mark.parametrize("outcome, doubt, quoted, shown", SPEC_TABLE)
def test_cada_motivo_se_dice_como_en_la_tabla_de_la_spec(outcome, doubt, quoted, shown):
    """REQ-196, REQ-197: el resultado y la frase llana son, letra por letra, los de la tabla «Los
    textos» de la spec y de su enmienda (REQ-198); «no se encontró el documento» es «Falta el
    documento» (T-421, REQ-222)."""
    result = fake(outcome, doubt)
    assert (f"{opinion.name_of(result, quoted, evidence=Evidence())} — "
            f"{opinion.phrase_of(result, quoted=quoted)}" == shown)


def test_todo_motivo_tiene_su_frase_y_la_duda_depende_de_la_cita():
    """REQ-196: ningún motivo queda sin frase (con y sin texto de la oferta) y ninguna frase es el
    nombre interno; la duda dice si leyó y no pudo decidir o si no encontró un texto."""
    for doubt in Doubt:
        with_quote, without = opinion.DOUBT_PHRASES[doubt]
        assert with_quote and without, doubt
        for phrase in (with_quote, without):
            assert phrase.lower() != doubt.label.lower()
            assert doubt.value not in phrase
    duda = fake(Outcome.NO_DETERMINADO, Doubt.DUDA)
    assert opinion.phrase_of(duda, quoted=True) == "con lo que encontró no pudo decidir"
    assert opinion.phrase_of(duda, quoted=False) == (
        "la oferta no trae lo que pide este punto del pliego")  # T-382 (REQ-200)


def test_cumple_y_no_cumple_con_cita_no_llevan_frase_y_no_aplica_tiene_la_suya():
    """REQ-196: «Cumple» y un «No cumple» con cita no llevan frase; «No aplica» dice por qué."""
    assert opinion.phrase_of(fake(Outcome.CUMPLE), quoted=True) == ""
    assert opinion.phrase_of(fake(Outcome.NO_CUMPLE), quoted=True) == ""
    na = fake(Outcome.CUMPLE, facts={"aplica": False, "regla": not_applicable.OPTION_RULE})
    assert opinion.name_of(na, evidence=Evidence()) == "No aplica"
    assert opinion.phrase_of(na) == "es la condición de una opción que la oferta no usa"


# --- REQ-193: el porqué, con archivos y sin «el modelo» --------------------------------------------


def test_cada_frase_fija_de_combine_tiene_su_version_llana():
    """REQ-193: todo valor de `combine.NO_REASON` tiene su versión con archivos y sin «el modelo»;
    un motivo nuevo sin versión hace fallar este test."""
    assert set(combine.NO_REASON) <= set(opinion.PLAIN_NO_REASON)
    for doubt, text in combine.NO_REASON.items():
        plain = opinion.plain_fixed(text)
        assert plain == opinion.PLAIN_NO_REASON[doubt]
        assert "el modelo" not in plain.lower() and "documentos de la oferta" not in plain


def test_las_frases_literales_de_combine_se_dicen_con_archivos():
    """REQ-193: las frases que `combine()` escribe como literales se dicen con archivos (con la
    cantidad de archivos leídos si se conoce)."""
    assert opinion.why_of(opinion.ALL_READ, files=9) == [
        "Se leyeron los 9 archivos de la oferta y ninguno es el documento que pide este punto del "
        "pliego."]
    assert opinion.why_of(opinion.ALL_READ) == [
        "Se leyeron los archivos de la oferta y ninguno es el documento que pide este punto del "
        "pliego."]
    assert opinion.why_of(opinion.SOME_UNREAD) == [
        "No encontró el documento en lo que leyó, pero no puede afirmar que falta: una parte de "
        "la oferta quedó sin leer."]
    assert opinion.why_of(opinion.NOTHING_READ) == ["La oferta no tiene archivos leídos."]
    # Son las mismas que escribe `combine()` (si cambian allá, este test lo dice).
    groups = [combine.GroupResult(index=1, result="no_consta", exigence="documento")]
    assert combine.combine(groups, unread=[]).explanation == opinion.ALL_READ
    unread = [{"title": "anexo.pdf", "page": 2}]
    assert combine.combine(groups, unread=unread).explanation == opinion.SOME_UNREAD
    assert combine.combine([], unread=[]).explanation == opinion.NOTHING_READ


@pytest.mark.parametrize("answer, second", [
    ("no", "Al revisar esa conclusión contra el texto citado, no se sostuvo: El texto solo muestra "
           "los títulos."),
    ("parcial", "Al revisar esa conclusión contra el texto citado, se sostuvo solo en parte: El "
                "texto solo muestra los títulos."),
])
def test_la_conclusion_que_no_se_sostuvo_se_parte_en_dos_parrafos(answer, second):
    """REQ-193: el texto que arma `combine.apply_contrast` se muestra en dos párrafos (la primera
    lectura y lo que pasó al revisarla), sin la palabra «contraste»."""
    first = combine.Combined(outcome=combine.OUT_CUMPLE,
                             explanation="El oferente adjunta los anexos firmados.")
    stored = combine.apply_contrast(first, answer, "El texto solo muestra los títulos.").explanation
    shown = opinion.why_of(stored)
    assert shown == ["En una primera lectura concluyó: El oferente adjunta los anexos firmados.",
                     second]
    assert "contraste" not in " ".join(shown)


def test_los_alias_de_documento_se_dicen_con_el_nombre_del_archivo():
    """REQ-193: el alias entre corchetes, o sin corchetes después de «documento(s)», «archivo(s)» o
    «doc.», o solo entre paréntesis, se dice con el nombre del archivo; con su sustantivo se
    reemplaza la frase entera («El documento de la oferta [D1]» → «El archivo «título» de la
    oferta»); si no se resuelve, «un archivo de la oferta». Nunca D más un número."""
    titles = {1: "IF-inventado.pdf", 2: "anexos.pdf", 3: None, 5: "detalle.pdf", 11: "nota.pdf"}
    # Los tres casos reales del procedimiento 9 (con nombres inventados).
    assert opinion.why_of("El documento de la oferta [D1] contiene la planilla.", titles) == [
        "El archivo «IF-inventado.pdf» de la oferta contiene la planilla."]
    assert opinion.why_of("El documento [D5] es el detalle de la oferta.", titles) == [
        "El archivo «detalle.pdf» es el detalle de la oferta."]
    assert opinion.why_of("Según el documento D11 muestra explícitamente el precio.", titles) == [
        "Según el archivo «nota.pdf» muestra explícitamente el precio."]
    assert opinion.why_of("Lo dice en [D2], página 2.", titles) == [
        "Lo dice en el archivo «anexos.pdf», página 2."]
    assert opinion.why_of("Según los documentos D1 y D2 hay firma.", titles) == [
        "Según los archivos «IF-inventado.pdf» y «anexos.pdf» hay firma."]
    assert opinion.why_of("Figura en la nota (D5).", titles) == [
        "Figura en la nota (archivo «detalle.pdf»)."]
    assert opinion.why_of("[D3] trae la firma.", titles) == ["Un archivo de la oferta trae la firma."]
    assert opinion.why_of("Lo dice el documento [D7].", titles) == [
        "Lo dice un archivo de la oferta."]
    for text in ("El documento [D2] es", "El documento D1 muestra", "[D3] trae", "en [D1]"):
        assert not ALIAS.search(" ".join(opinion.why_of(text, titles)))


def test_la_vitamina_d3_no_es_un_alias():
    """REQ-193: sin corchetes ni sustantivo, «D3» queda como está, y nunca es alias si le sigue «:» y
    un número o una unidad (los renglones técnicos dicen «Vitaminas: A: 17.500 UI; D3: 1.100 UI»)."""
    titles = {3: "tercero.pdf"}
    for text in ("Vitaminas: A: 17.500 UI; D3: 1.100 UI.", "El documento D3: 1.100 UI por kilo.",
                 "La vitamina D3 1100 UI está en la oferta.", "Trae D3 en la fórmula."):
        assert opinion.why_of(text, titles) == [text]


def test_un_alias_se_resuelve_solo_si_es_el_mismo_archivo_en_todos_los_pedidos():
    """REQ-193: el alias `D<n>` es el documento n.º n de un pedido de lectura; si dos pedidos del
    requisito numeran distinto, ese alias no se resuelve."""
    run = SimpleNamespace(documents=[{"document": 1, "title": "a.pdf"},
                                     {"document": 2, "title": "b.pdf"},
                                     {"document": 3, "title": "c.pdf"}])
    one = [[{"document": 1}, {"document": 2}, {"relevance": {}}]]
    assert opinion.alias_titles(run, one) == {1: "a.pdf", 2: "b.pdf"}
    two = one + [[{"document": 1}, {"document": 3}]]
    assert opinion.alias_titles(run, two) == {1: "a.pdf", 2: None}


# --- REQ-193: lo leído, con archivos ---------------------------------------------------------------


@pytest.fixture
def evaluator(client, three, procedure, evaluator_user):  # noqa: F811
    log_in(client, evaluator_user)
    return evaluator_user


def test_con_cita_la_evidencia_dice_archivo_pagina_y_original(client, three, procedure,
                                                             evaluator):
    """REQ-193: con un texto de la oferta, «De la oferta, archivo «nombre», página N: «cita»» y el
    enlace al original."""
    a = three[0]
    result = point(procedure, evaluator, a, DECLARATION, Outcome.CUMPLE, quotes=2)
    block = opinion_block(par_page(client, procedure, result))
    title = a.documents.first().title
    text = visible(block)
    assert f"De la oferta , archivo «{title}», página 1:" in text
    assert f"De la oferta , archivo «{title}», página 2:" in text
    assert block.count("ver el original") == 2
    assert reverse("offers:document_original", args=[a.documents.first().pk]) in block


def test_sin_cita_dice_cuantos_archivos_se_leyeron_y_los_lista(client, three, procedure,
                                                             evaluator):
    """REQ-193: sin texto de la oferta, «se leyeron N archivos y en ninguno se encontró…», con la
    lista de los archivos por su nombre, plegada; nunca «Se leyó:»."""
    b = three[1]
    result = point(procedure, evaluator, b, DECLARATION, Outcome.NO_DETERMINADO, Doubt.DUDA,
                   documents=record(b), steps=both_read(b))
    html = par_page(client, procedure, result)
    block = visible(opinion_block(html))
    # T-382 (REQ-201): «Dónde se buscó» dice cuántos archivos se leyeron y los lista a la vista (hasta
    # cinco); con más, la cantidad y la lista plegada (`test_t382_opiniones.py`).
    assert "Dónde se buscó En los 2 archivos de la oferta, completos." in block
    assert "Ver los 2 archivos leídos" not in block
    assert b.documents.first().title in block and "anexo-inventado.pdf" in block
    assert "En los 2 archivos leídos no hay un texto que responda a este requisito." in visible(html)
    assert "Se leyó:" not in visible(html)


def test_sin_registro_de_lectura_lo_dice(client, three, procedure, evaluator):
    """REQ-193: si la evaluación no registró qué se leyó para el requisito, lo dice; y si solo se
    sabe qué archivos analizó la evaluación de la oferta, dice cuántos y que no quedó registrado
    cuáles se leyeron para este requisito."""
    a, b, _ = three
    nothing = point(procedure, evaluator, a, DECLARATION, Outcome.NO_DETERMINADO, Doubt.DUDA)
    assert "No quedó registrado qué archivos se leyeron." in visible(
        opinion_block(par_page(client, procedure, nothing)))
    analyzed = point(procedure, evaluator, b, DECLARATION, Outcome.NO_DETERMINADO, Doubt.DUDA,
                     documents=record(b))
    text = visible(opinion_block(par_page(client, procedure, analyzed)))
    assert ("La evaluación de la oferta analizó 2 archivos; no quedó registrado cuáles se leyeron "
            "para este requisito.") in text
    assert "Ver los 2 archivos analizados" in text


def test_lo_que_quedo_sin_leer_se_nombra_con_archivo_y_pagina(client, three, procedure,
                                                            evaluator):
    """REQ-193, REQ-196: la parte sin leer se nombra aparte, con su archivo y su página, sea cual sea
    el resultado; en un «Cumple» no se dice que lo que falta podría estar ahí."""
    a, b, _ = three
    doubtful = point(procedure, evaluator, a, DECLARATION, Outcome.NO_DETERMINADO,
                     Doubt.LECTURA_INCOMPLETA, documents=record(a, unread=[4]),
                     steps=both_read(a))
    text = visible(opinion_block(par_page(client, procedure, doubtful)))
    # T-382 (REQ-200, REQ-201): la frase del resultado y «Dónde se buscó» nombran lo que no se leyó.
    assert "No se pudo leer: la página 4 del archivo «anexo-inventado.pdf»" in text
    assert ("Sin dato suficiente para decidir — no está en lo que se leyó, y quedó sin leer la página 4 "
            "del archivo «anexo-inventado.pdf»") in text
    met = point(procedure, evaluator, b, DECLARATION, Outcome.CUMPLE, quotes=1,
                documents=record(b, unread=[2, 3]), steps=both_read(b))
    text = visible(opinion_block(par_page(client, procedure, met)))
    assert "Quedó sin leer: las páginas 2 y 3 del archivo «anexo-inventado.pdf»." in text
    assert "Lo que falta podría estar ahí" not in text


def test_externo_no_lista_lo_leido(client, three, procedure, evaluator):
    """REQ-193: un requisito que se verifica con la hoja de compliance no lista lo leído."""
    a = three[0]
    result = point(procedure, evaluator, a, REGISTRY, Outcome.NO_DETERMINADO, Doubt.EXTERNO,
                   explanation=combine.NO_REASON[combine.EXTERNAL], documents=record(a),
                   steps=both_read(a))
    text = visible(opinion_block(par_page(client, procedure, result)))
    # T-382 (REQ-203): «Dónde se busca» en lugar de lo leído.
    assert "Dónde se busca No sale de los archivos de la oferta" in text
    assert "archivos leídos" not in text and "Dónde se buscó" not in text
    # La explicación guardada es una frase fija: no hay «Por qué» ni explicación completa; «Qué falta»
    # lo dice (T-382, REQ-199, REQ-203).
    assert "falta cargar la hoja de compliance" not in text and "Qué falta" in text


# --- REQ-196: ninguna pantalla con nombres internos, «contraste» ni alias ---------------------------


@pytest.fixture
def mixed(three, procedure, evaluator):  # noqa: F811
    """Puntos de varias clases en las tres ofertas, con explicaciones que traen el contraste y alias
    de documento."""
    a, b, c = three
    contrast = combine.apply_contrast(
        combine.Combined(outcome=combine.OUT_CUMPLE,
                         explanation="El documento [D1] trae los anexos firmados."),
        "parcial", "El texto solo muestra los títulos.").explanation
    return SimpleNamespace(
        uncorroborated=point(procedure, evaluator, a, DECLARATION, Outcome.NO_DETERMINADO,
                             Doubt.SIN_CORROBORAR, explanation=contrast, quotes=1,
                             documents=record(a), steps=both_read(a)),
        incomplete=point(procedure, evaluator, b, DECLARATION, Outcome.NO_DETERMINADO,
                         Doubt.LECTURA_INCOMPLETA, explanation=combine.NO_REASON[combine.DOUBT],
                         documents=record(b, unread=[1]), steps=both_read(b)),
        missing=point(procedure, evaluator, c, DECLARATION, Outcome.SIN_DOCUMENTO,
                      explanation=opinion.ALL_READ, documents=record(c), steps=both_read(c)),
        data=point(procedure, evaluator, a, GUARANTEE, Outcome.NO_DETERMINADO, Doubt.SIN_DATO,
                   explanation="El documento D2 no trae la fecha.", documents=record(a),
                   steps=both_read(a)),
        doubt=point(procedure, evaluator, b, GUARANTEE, Outcome.NO_DETERMINADO, Doubt.DUDA,
                    quotes=1),
        cited=point(procedure, evaluator, c, GUARANTEE, Outcome.NO_DETERMINADO, Doubt.SIN_CITA,
                    explanation=combine.NO_REASON[combine.NO_CITATION]),
    )


def screens(client, procedure, mixed):
    """El texto visible de las pantallas que muestran puntos: «Evaluación y dictamen», el Cuadro con
    cada celda abierta y la página de cada punto."""
    found = {"evaluacion": visible(evaluation(client, procedure))}
    for name, result in vars(mixed).items():
        found[f"cuadro-{name}"] = visible(panel(cuadro(client, procedure, result)))
        found[f"par-{name}"] = visible(par_page(client, procedure, result))
    return found


def test_ninguna_pantalla_muestra_un_motivo_interno_ni_contraste_ni_alias(client, procedure,
                                                                        mixed):
    """REQ-196, REQ-193: ni el nombre interno de un motivo, ni «contraste», ni «D» y un número, ni
    «Se leyó:» en ninguna pantalla de los puntos."""
    for name, text in screens(client, procedure, mixed).items():
        for word in INTERNAL:
            assert word not in text, (name, word)
        assert not ALIAS.search(text), (name, ALIAS.search(text))
        assert "Se leyó:" not in text, name
        assert "El modelo" not in text and "el modelo" not in text, name


def test_la_conclusion_no_corroborada_se_lee_en_dos_parrafos_con_el_archivo(client, procedure,
                                                                           mixed):
    """REQ-193: en la página del punto, la conclusión que no se sostuvo se lee en dos párrafos y el
    alias es el nombre del archivo."""
    block = opinion_block(par_page(client, procedure, mixed.uncorroborated))
    title = mixed.uncorroborated.offer.documents.first().title
    assert (f"<p>En una primera lectura concluyó: El archivo «{title}» trae los anexos firmados.</p>"
            in unescape(block))
    assert ("<p>Al revisar esa conclusión contra el texto citado, se sostuvo solo en parte: El "
            "texto solo muestra los títulos.</p>") in unescape(block)


# --- REQ-194: el aviso, una vez por pantalla -------------------------------------------------------


def test_el_aviso_de_que_decide_la_comision_va_una_vez_por_pantalla(client, procedure, mixed):
    """REQ-194: el Cuadro con una celda abierta, la página de un punto y «Evaluación y dictamen» con
    varias fichas dicen una sola vez que decide la Comisión, con la frase de la spec."""
    pages = {
        "cuadro": cuadro(client, procedure, mixed.missing),
        "par": par_page(client, procedure, mixed.doubt),
        "evaluacion": evaluation(client, procedure),
    }
    assert pages["evaluacion"].count('<article class="dec ph-ficha"') >= 5
    for name, html in pages.items():
        text = visible(html)
        assert len(NOTICE.findall(text)) == 1, (name, NOTICE.findall(text))
        assert opinion.NOTICE in text, name
    # El panel de la celda no lo repite: el aviso está arriba, fuera del panel.
    assert not NOTICE.search(visible(panel(pages["cuadro"])))


# --- REQ-195: el orden de los bloques --------------------------------------------------------------


def assert_order(html, start=0):
    """Opinión (resultado, por qué, evidencia, pregunta) → texto completo → decisión → estado."""
    # T-382: un punto que no afirma abre con «Qué falta» y cierra con «Dónde se buscó» (o «se busca»).
    why = 'class="op-et">Por qué' if 'class="op-et">Por qué' in html[start:] else 'class="op-et">Qué falta'
    evidence = ('class="op-et">Con qué evidencia' if 'class="op-et">Con qué evidencia' in html[start:]
                else 'class="op-et">Dónde se busc')
    marks = ['<section class="op ', why, evidence,
             '<details class="op-puro">', "Decisión de la Comisión",
             "Estado, historial y registro"]
    places = [html.index(mark, start) for mark in marks]
    assert places == sorted(places), list(zip(marks, places))
    return places


def test_el_panel_y_la_pagina_del_punto_abren_con_la_opinion(client, procedure, mixed):
    """REQ-195: en el panel del Cuadro y en la página del punto, la opinión va antes que el texto
    completo, la decisión después y el estado al pie; con pregunta, «Qué le pregunta a la Comisión»
    cierra la opinión."""
    am.Question.objects.create(procedure=procedure, requirement=mixed.doubt.requirement,
                               offer=mixed.doubt.offer, result=mixed.doubt,
                               text="Encabezado.\nConclusión.\nOferta.\n¿Está firmada? Nota.")
    for html in (panel(cuadro(client, procedure, mixed.doubt)),
                 par_page(client, procedure, mixed.doubt)):
        places = assert_order(html)
        ask = html.index('class="op-et">Qué le pregunta a la Comisión')
        assert places[2] < ask < places[3]
        assert 'id="par-pregunta"' in html and "¿Está firmada?" in html


def test_cada_ficha_de_por_hacer_abre_con_la_opinion(client, procedure, mixed):
    """REQ-195: toda ficha de «Por hacer» tiene el mismo orden."""
    html = evaluation(client, procedure)
    starts = [m.start() for m in re.finditer(r'<article class="dec ph-ficha"', html)]
    assert len(starts) >= 5
    for start in starts:
        end = html.index("</article>", start)
        places = assert_order(html[start:end])
        assert places[-1] < end - start


def test_las_acciones_estan_todas_en_la_decision(client, procedure, mixed, evaluator):
    """REQ-195: el pie «Decisión de la Comisión» tiene todas las acciones de siempre: confirmar,
    corregir y rechazar en el panel y la página; responder la pregunta y pedir o no pedir la
    subsanación en la ficha."""
    question = am.Question.objects.create(
        procedure=procedure, requirement=mixed.doubt.requirement, offer=mixed.doubt.offer,
        result=mixed.doubt, text="¿Está firmada?")
    for html in (panel(cuadro(client, procedure, mixed.doubt)),
                 par_page(client, procedure, mixed.doubt)):
        foot = html[html.index("Decisión de la Comisión"):]
        for action in ("confirmar", "corregir", "rechazar"):
            assert f'name="action" value="{action}"' in foot, action
        assert 'name="outcome_after"' in foot and "Falta su decisión" in foot
    html = evaluation(client, procedure)
    doubt = html[html.index(f'id="punto-{mixed.doubt.offer_id}-{mixed.doubt.requirement_id}"'):]
    doubt = doubt[:doubt.index("</article>")]
    foot = doubt[doubt.index("Decisión de la Comisión"):]
    assert reverse("expedientes:s4_responder", args=[procedure.pk, question.pk]) in foot
    for action in ("confirmar", "corregir", "rechazar"):
        assert f'name="action" value="{action}"' in foot, action
    missing = html[html.index(f'id="punto-{mixed.missing.offer_id}-{mixed.missing.requirement_id}"'):]
    missing = missing[:missing.index("</article>")]
    foot = missing[missing.index("Decisión de la Comisión"):]
    assert reverse("expedientes:s4_pedir_subsanacion", args=[procedure.pk, mixed.missing.pk]) in foot
    assert reverse("expedientes:s4_no_pedir_subsanacion",
                   args=[procedure.pk, mixed.missing.pk]) in foot
    assert f'id="sub-{mixed.missing.pk}"' in missing  # el ancla que usan otras pantallas


# --- REQ-197: el mismo nombre en la celda y en el detalle ------------------------------------------


@pytest.fixture
def every_result(three, procedure, evaluator):  # noqa: F811
    """Un punto por cada resultado posible: los cuatro guardados, «no aplica», el que espera el
    informe técnico y el que la Comisión rechazó (sin resultado)."""
    a, b, c = three
    rejected = point(procedure, evaluator, c, GUARANTEE, Outcome.NO_CUMPLE, quotes=1)
    decide(evaluator, rejected, am.Action.RECHAZAR, note="Inventado.")
    return {
        "Cumple": point(procedure, evaluator, a, DECLARATION, Outcome.CUMPLE, quotes=1),
        "No cumple": point(procedure, evaluator, b, DECLARATION, Outcome.NO_CUMPLE, quotes=1),
        "Falta el documento": point(procedure, evaluator, c, DECLARATION, Outcome.SIN_DOCUMENTO),
        "Sin dato suficiente para decidir": point(procedure, evaluator, a, GUARANTEE,
                                            Outcome.NO_DETERMINADO, Doubt.DUDA),
        "No aplica": point(procedure, evaluator, b, GUARANTEE, Outcome.CUMPLE, facts={
            "aplica": False, "regla": not_applicable.GUARANTEE_RULE}),
        "Espera el informe técnico": point(procedure, evaluator, a, REGISTRY,
                                           Outcome.NO_DETERMINADO,
                                           Doubt.PENDIENTE_INFORME_TECNICO),
        "Sin resultado": rejected,
    }


def test_la_celda_y_el_detalle_dicen_el_mismo_resultado(client, procedure, every_result):
    """REQ-197: para cada resultado, la celda del Cuadro y el detalle del punto (panel y página)
    dicen el mismo nombre, el de `por_hacer.RESULTADOS`; «no se encontró el documento» es «No
    encontrado en la oferta» con «falta el documento» debajo (ADR-0083, punto 4)."""
    names = set(por_hacer.RESULTADOS.values())
    for expected, result in every_result.items():
        expected = expected.strip()
        assert expected in names
        html = cuadro(client, procedure, result)
        celda = cell_text(html, result)  # T-446: el estado y, debajo, la causa
        assert celda.startswith(expected) or (
            celda.startswith(("Para revisar ", "Espera un documento ")) and expected in celda), (
            expected, celda)
        for detail in (panel(html), par_page(client, procedure, result)):
            text = visible(detail)
            if expected == "Sin resultado":
                assert f"Resultado vigente: {expected}." in text
            else:
                block = opinion_block(detail)
                assert visible(block).startswith(f"Opinión del sistema {expected}"), expected
                assert f"<b>{expected}</b>" in block, expected
            assert "No se encontró el documento" not in text
    missing = every_result["Falta el documento"]
    html = cuadro(client, procedure, missing)
    assert cell_text(html, missing) == "Para revisar Falta el documento"
    assert '<small class="cu-nota">Falta el documento</small>' in html
    # T-382 (REQ-200): la frase dice qué falta y de qué punto del pliego.
    assert re.search(r"Falta el documento — (?:falta «[^»]+» · punto [\d.]+ del pliego"
                     r"|la oferta no trae lo que pide el punto [\d.]+ del pliego)",
                     visible(opinion_block(panel(html))))


def test_corregir_y_la_propuesta_usan_los_mismos_nombres(client, procedure, every_result,
                                                        evaluator):
    """REQ-197, REQ-198: la lista de «Corregir» dice «Sin dato suficiente para decidir — falta el
    documento» y no «No se encontró el documento» ni «No cumple — falta el documento»; la tabla de
    «Propuesta del sistema» y la línea de una decisión, también."""
    met = every_result["Cumple"]
    html = par_page(client, procedure, met)
    assert ('<option value="sin_documento">Falta el documento</option>'
            in html)
    assert '<option value="no_cumple">No cumple</option>' in html
    missing = every_result["Falta el documento"]
    decide(evaluator, missing, am.Action.CORREGIR, outcome_after=Outcome.SIN_DOCUMENTO,
           note="Inventado.")
    text = visible(par_page(client, procedure, missing))
    assert "resultado: Falta el documento" in text
    tab = visible(evaluation(client, procedure))
    assert "No se encontró el documento" not in tab
    assert "Falta el documento" in tab
    assert "No cumple — falta el documento" not in tab


# --- Una sola definición: nada dibuja el nombre interno por su cuenta ------------------------------

ROOT = __import__("pathlib").Path(__file__).resolve().parents[2] / "evaluon"


def test_ninguna_pantalla_toma_el_nombre_del_resultado_ni_del_motivo_del_modelo():
    """REQ-196, REQ-197: ninguna plantilla de las secciones usa `get_outcome_display` ni
    `get_doubt_display`, y ningún módulo de `journey` arma texto con `Outcome(…).label`,
    `Doubt(…).label` ni `reason_label` del motivo: todo pasa por `journey/opinion.py`. (El motivo
    de una propuesta del informe técnico, `proposal.reason_label`, es otra cosa: una frase del
    informe, no un motivo de la evaluación.)"""
    for path in (ROOT / "templates" / "journey").rglob("*.html"):
        text = path.read_text(encoding="utf-8")
        assert "get_outcome_display" not in text and "get_doubt_display" not in text, path.name
    pattern = re.compile(r"\b(?:Outcome|Doubt)\([^)]*\)\.label|(?<!proposal)\.reason_label\b")
    for path in (ROOT / "journey").rglob("*.py"):
        found = pattern.findall(path.read_text(encoding="utf-8"))
        assert not found, (path.name, found)


def test_se_leyo_no_se_usa_en_pantalla():
    """REQ-193: ningún módulo de `journey` arma en pantalla la frase «Se leyó: …»
    (`reading_note.notes_for`); lo leído se dice con archivos (`opinion.py`)."""
    for path in (ROOT / "journey").rglob("*.py"):
        if path.name == "reading_note.py":
            continue
        assert "notes_for" not in path.read_text(encoding="utf-8"), path.name
    for path in (ROOT / "templates" / "journey").rglob("*.html"):
        assert "Se leyó:" not in path.read_text(encoding="utf-8"), path.name


# --- Correcciones de la revisión con el procedimiento 9 -------------------------------------------


def record_with_unread(offer):
    """`Run.documents` con un archivo leído entero, uno leído en parte (sin la página 4) y uno del
    que no se pudo leer ninguna página."""
    document = offer.documents.first()
    return [{"document": document.pk, "title": document.title, "pages": 2, "unread_pages": []},
            {"document": 999000 + offer.pk, "title": "anexo-inventado.pdf", "pages": 5,
             "unread_pages": [4]},
            {"document": 998000 + offer.pk, "title": "pagare-inventado.pdf", "pages": 1,
             "unread_pages": [{"page": 1}]}]


def three_read(offer):
    return [[{"document": offer.documents.first().pk, "tokens": 9, "pages": [1, 2]},
             {"document": 999000 + offer.pk, "tokens": 9},
             {"document": 998000 + offer.pk, "tokens": 9}]]


def test_un_archivo_sin_ninguna_pagina_leida_no_cuenta_como_leido(client, three, procedure,
                                                                 evaluator):
    """REQ-193: el archivo del que no se pudo leer ninguna página no está entre los leídos ni en su
    cuenta (va solo en «Quedó sin leer»); el leído en parte cuenta y dice qué páginas se leyeron; la
    frase fija «Se leyeron los N archivos…» usa el mismo número."""
    a, b, _ = three
    doubt = point(procedure, evaluator, a, DECLARATION, Outcome.NO_DETERMINADO, Doubt.DUDA,
                  documents=record_with_unread(a), steps=three_read(a))
    html = par_page(client, procedure, doubt)
    block = opinion_block(html)
    text = visible(block)
    # T-382 (REQ-201): lo que no se pudo leer va primero, y los archivos leídos se listan a la vista
    # (el leído en parte, con sus páginas; el que no se pudo leer ni una página, no).
    assert ("No se pudo leer: la página 4 del archivo «anexo-inventado.pdf» · ver el original "
            "No se pudo leer: la página 1 del archivo «pagare-inventado.pdf» · ver el original "
            "Se leyó completo el otro archivo de la oferta.") in text
    assert "anexo-inventado.pdf · páginas 1 a 3 y 5" in text
    listed = block[block.index('<ul class="op-arch">'):]
    listed = listed[:listed.index("</ul>")]
    assert "pagare-inventado.pdf" not in listed and "anexo-inventado.pdf" in listed
    missing = point(procedure, evaluator, b, DECLARATION, Outcome.SIN_DOCUMENTO,
                    explanation=opinion.ALL_READ, documents=record_with_unread(b),
                    steps=three_read(b))
    text = visible(opinion_block(par_page(client, procedure, missing)))
    assert "Dónde se buscó No se pudo leer: la página 4" in text  # T-382: la frase fija ya no va


def test_el_texto_completo_va_plegado_y_no_repite_la_lista(client, three, procedure, evaluator):
    """REQ-195: «Ver el texto completo del pliego y de la oferta» va cerrado; adentro, «La oferta
    dice» sin citas es solo la frase, sin repetir la lista de archivos (que está en la evidencia)."""
    b = three[1]
    result = point(procedure, evaluator, b, DECLARATION, Outcome.NO_DETERMINADO, Doubt.DUDA,
                   documents=record(b), steps=both_read(b))
    for html in (par_page(client, procedure, result), panel(cuadro(client, procedure, result))):
        assert ('<details class="op-puro"><summary>Ver el texto completo del pliego y de la oferta'
                "</summary>") in html
        box = html[html.index('<section class="fte fte-oferta"'):]
        box = box[:box.index("</section>")]
        assert "En los 2 archivos leídos no hay un texto que responda a este requisito." in box
        assert "Ver los" not in box and "anexo-inventado.pdf" not in box
        # T-382 (REQ-201): «Dónde se buscó» lista los archivos a la vista (son dos); la lista no se
        # repite en el texto completo.
        assert html.count('<ul class="op-arch">') == 1
        assert html.count("anexo-inventado.pdf") == 1


def test_la_propuesta_no_repite_el_pliego_en_la_evidencia(client, three, procedure, evaluator):
    """REQ-195: en el detalle por oferta de «Propuesta del sistema» la evidencia no dice «Del
    pliego» (la caja del pliego está al comienzo de la fila) y el texto de la oferta va plegado."""
    point(procedure, evaluator, three[0], DECLARATION, Outcome.CUMPLE, quotes=1)
    html = evaluation(client, procedure)
    detail = html[html.index('<div class="par-oferta"'):]
    assert "<b>Del pliego</b>" not in detail[:detail.index("</tr>")]
    assert '<details class="op-puro"><summary>Ver el texto completo de la oferta</summary>' in html


# Inventario de textos fijos que `assessment/` guarda en la explicación o en la pregunta de un
# resultado (T-380, revisión del Coordinador): cada uno tiene su versión llana sin jerga.
def fixed_texts():
    from evaluon.assessment import externals, presentation, verifier
    from evaluon.assessment.services import evaluate
    found = list(combine.NO_REASON.values()) + [
        combine.OPTION_NOTE, combine.SEEN_NOTE, combine.CONCLUDED_NOTE, combine.NO_CLAUSE_NOTE,
        combine.OPTION_QUESTION, combine.SEEN_QUESTION, combine.CONCLUDED_QUESTION,
        evaluate.TOO_LONG_NOTE, evaluate.NO_QUOTE_NOTE, evaluate.NO_QUOTE_QUESTION,
        evaluate.NO_CLAUSE_QUESTION, externals.EXPLANATION, externals.SHEET_GAP,
        presentation.CIRCULAR, presentation.CIRCULAR_QUESTION, presentation.MISSING,
        presentation.MARK, presentation.MARK_QUESTION, verifier.MISSING_LABEL,
        verifier.REASONED_LABEL, opinion.ALL_READ, opinion.SOME_UNREAD, opinion.NOTHING_READ]
    return found + [original for original, _ in opinion.FIXED]


def test_ningun_texto_fijo_conserva_la_jerga():
    """REQ-193, REQ-196: los textos fijos que el sistema guarda como explicación o pregunta se dicen
    sin «modelo», «contraste», «salida válida», «corrida», «pedido», «grupo», «ancla» ni
    «documento(s) de la oferta»; un texto fijo nuevo con jerga y sin versión hace fallar este
    test."""
    for text in fixed_texts():
        plain = opinion.plain_fixed(text)
        assert not opinion.JARGON.search(plain), (text, plain)


def test_los_literales_copiados_siguen_en_el_codigo_que_los_guarda():
    """Los textos fijos que `opinion.py` copia (no se pueden importar) siguen escritos igual en
    `assessment/`: si allá cambian, este test lo dice."""
    from evaluon.assessment.services import evaluate
    source = "\n".join(p.read_text(encoding="utf-8")
                       for p in (ROOT / "assessment").rglob("*.py"))
    flat = " ".join(re.sub(r'"\s*\n\s*(?:f?r?)"', "", source).split())
    assert opinion.TOO_LONG_NOTE == evaluate.TOO_LONG_NOTE
    for original, _ in opinion.FIXED:
        if (original in opinion.RETIRED_ORIGINALS
                or original[:1].lower() + original[1:] in opinion.RETIRED_ORIGINALS):
            # La regla que los guardaba se retiró (T-394): quedan en resultados anteriores. Si el
            # texto vuelve al código, deja de ser un texto retirado y este test lo dice.
            assert original not in flat, original
            continue
        assert original in flat, original


def test_las_dos_frases_del_responsable():
    """REQ-193: las dos frases reales del procedimiento 9."""
    assert opinion.why_of("El modelo no devolvió una salida válida.") == [
        "El sistema no obtuvo una respuesta utilizable al leer la oferta para este requisito."]
    stored = combine.apply_contrast(
        combine.Combined(outcome=combine.OUT_CUMPLE, explanation="Cumple el renglón."), "parcial",
        "el contraste por cláusula no devolvió una salida válida").explanation
    assert opinion.why_of(stored)[-1] == ("Al revisar esa conclusión contra el texto citado, se "
                                          "sostuvo solo en parte: la revisión no dio un resultado "
                                          "utilizable")


def test_en_un_contenedor_angosto_las_filas_van_a_una_columna():
    """REQ-195: en el panel del Cuadro (o cualquier contenedor angosto) la etiqueta va arriba y el
    texto debajo, a todo el ancho: consulta de contenedor, no solo el ancho de la ventana."""
    css = (ROOT / "static" / "journey" / "opinion.css").read_text(encoding="utf-8")
    assert re.search(r"\.op \{[^}]*container: opinion / inline-size", css)
    assert re.search(r"@container opinion \(max-width: \d+px\) \{\s*\.op \.op-fila \{ "
                     r"grid-template-columns: minmax\(0, 1fr\)", css)


# --- Retoques finales: alias en las condiciones, nombres sin resolver y listas largas ---------------

LONG = [f"OFERENTE_INVENTADO_{n}.pdf" for n in range(1, 11)]


def test_un_alias_sin_resolver_no_borra_los_nombres_que_si_se_conocen():
    """REQ-193 (hallazgo M1 de la verificación): en una lista con un alias que no se resuelve se
    nombran los que sí y se dice «otro archivo de la oferta» por el resto."""
    titles = {1: "Oferta.pdf", 2: "Anexo.pdf", 3: None}
    assert opinion.name_files("Según los documentos D1, D2 y D3 hay firma.", titles) == (
        "Según los archivos «Oferta.pdf», «Anexo.pdf» y otro archivo de la oferta hay firma.")
    assert opinion.name_files("documentos D1, D2 y D3", titles).lower() == (
        "los archivos «oferta.pdf», «anexo.pdf» y otro archivo de la oferta")


def test_un_rango_de_alias_se_nombra_hasta_tres_y_si_no_se_cuenta():
    """REQ-193: «[D2] a [D10]» es un rango: con más de 3 archivos se dice la cantidad; con 3 o menos,
    sus nombres; y una cita entre paréntesis «([D3])» queda «(archivo «título»)»."""
    titles = {n: f"archivo{n}.pdf" for n in range(1, 11)}
    assert opinion.name_files("Los documentos [D2] a [D10] son archivos PDF.", titles) == (
        "Los 9 archivos de la oferta son archivos PDF.")
    assert opinion.name_files("Los documentos [D1] a [D3] traen firma.", titles) == (
        "Los archivos «archivo1.pdf», «archivo2.pdf» y «archivo3.pdf» traen firma.")
    assert opinion.name_files("Una Declaración Jurada ([D3]) y una Póliza ([D4]).", titles) == (
        "Una Declaración Jurada (archivo «archivo3.pdf») y una Póliza (archivo «archivo4.pdf»).")


def test_las_condiciones_dicen_el_archivo_y_no_el_alias(client, three, procedure, evaluator):
    """REQ-193, REQ-196: el texto y el dato de cada condición pasan por el mismo reemplazo que el
    porqué: ningún alias crudo en «Condiciones del requisito, una por una»."""
    a = three[0]
    title = a.documents.first().title
    facts = {"condiciones": [
        {"condicion": "La declaración está firmada", "resultado": "cumple",
         "dato": "El documento [D1] presenta una 'Declaración Jurada de Habilidad' firmada."},
        {"condicion": "Constan las firmas", "resultado": "no_consta",
         "dato": "Los documentos en [D2] muestran firmas; los documentos [D1] a [D2] son PDF."}]}
    result = point(procedure, evaluator, a, DECLARATION, Outcome.CUMPLE, quotes=1,
                   documents=record(a), steps=both_read(a), facts=facts)
    block = opinion_block(par_page(client, procedure, result))
    conditions = block[block.index('class="lista-condiciones"'):block.index("</ul>",
                                                                          block.index("lista-condiciones"))]
    assert f"dato: El archivo «{title}» presenta una" in unescape(conditions)
    assert "Los documentos en el archivo «anexo-inventado.pdf» muestran firmas" in unescape(conditions)
    assert f"los archivos «{title}» y «anexo-inventado.pdf» son PDF" in unescape(conditions)
    assert not ALIAS.search(visible(block)) and "[D" not in block


def test_las_listas_largas_de_nombres_se_dicen_con_la_cantidad():
    """REQ-193: en las frases fijas con la lista de archivos entre paréntesis, más de 3 nombres se
    dicen con la cantidad; con 3 o menos quedan los nombres."""
    from evaluon.assessment import criteria
    names = ", ".join(f"«{t}»" for t in LONG)
    option = (f"No aplica: la condición vale solo para quien usa la opción «subcontratación» y ni "
              f"los documentos de la oferta ({names}) ni el Portal muestran que la use.")
    assert opinion.why_of(option) == [
        "No aplica: la condición vale solo para quien usa la opción «subcontratación» y ni los 10 "
        "archivos de la oferta ni el Portal muestran que la use."]
    assert opinion.why_of(criteria.absence_note(LONG)) == [
        "Cumple por ausencia: se leyeron los 10 archivos de la oferta y ninguno lo contradice."]
    short = criteria.absence_note(LONG[:3])
    assert opinion.why_of(short) == [
        "Cumple por ausencia: se leyeron todos los archivos de la oferta («OFERENTE_INVENTADO_1.pdf», "
        "«OFERENTE_INVENTADO_2.pdf», «OFERENTE_INVENTADO_3.pdf») y ninguno lo contradice."]


def test_cumple_por_ausencia_nombra_los_archivos_leidos_aunque_tenga_cita(
        client, three, procedure, evaluator):
    """P3: un «cumple por ausencia» nombra en la evidencia los archivos leídos («Ver los N archivos
    leídos»), aunque el resultado tenga además una cita."""
    from evaluon.assessment import absence
    a = three[0]
    result = point(procedure, evaluator, a, DECLARATION, Outcome.CUMPLE, quotes=1,
                   documents=record(a), steps=both_read(a), facts={"regla": absence.RULE},
                   explanation="Cumple por ausencia: se leyeron todos los documentos de la oferta "
                               "y ninguno lo contradice.")
    text = visible(opinion_block(par_page(client, procedure, result)))
    assert "De la oferta : se leyeron 2 archivos y ninguno lo contradice." in text
    assert "Ver los 2 archivos leídos" in text and "anexo-inventado.pdf" in text
