"""Verificación de T-426 (REQ-217; ADR-0101, ADR-0095): intentos de romper la garantía «un documento
tributario, previsional, de sanciones o de identidad nunca queda `otro`; ante la duda, no sale».
Datos inventados; doble del motor local; sin GPU ni red."""

import itertools
import json

import pytest

from evaluon.assessment import sizing
from evaluon.offers import models as om
from evaluon.second_pass import classify
from evaluon.second_pass import models as sp
from tests.second_pass.test_classify import (  # noqa: F401  (fixtures y ayudas del archivo de T-426)
    IDENTIDAD, OTRO, PAGE, TRIBUTARIO, Model, add_document, long_document, classify_all, model, offer_of, one, small_windows, user)

pytestmark = pytest.mark.django_db

NO4 = {"tributario": "no", "previsional": "no", "sanciones": "no", "identidad": "no"}


def fields(first, control):
    """Una ventana ya pedida, con campos cerrados (None = sin respuesta válida)."""
    return {"paginas": [1, 1], "tokens": 1,
            "primera": {"campos": first}, "control": None if control is None else {"campos": control}}


# --- decide(): tabla de verdad ------------------------------------------------------------------


def test_truth_table_of_decide_gives_otro_only_for_all_otro_and_all_no():
    """REQ-217: con hasta 3 ventanas, cada una con primera lectura (5 clases o sin respuesta) y control
    (cada campo si/no/no_se, o sin respuesta), `otro` sale únicamente cuando TODAS dieron `otro` y `no`
    a las cuatro. Recorre un espacio chico de combinaciones y compara con la definición literal."""
    firsts = [None, *({"clase": c} for c in classify.CLASSES)]
    controls = [None, NO4, {**NO4, "identidad": "si"}, {**NO4, "previsional": "no_se"}]
    checked = 0
    for count in (1, 2, 3):
        for combo in itertools.product(itertools.product(firsts, controls), repeat=count):
            windows = [fields(first, control) for first, control in combo]
            kind, _ = classify.decide(windows)
            truly_otro = all(f and f["clase"] == "otro" and c == NO4 for f, c in combo)
            assert (kind == "otro") == truly_otro, combo
            checked += 1
    assert checked > 3000


def test_decide_without_windows_or_with_only_empty_windows_is_never_otro():
    """REQ-217: sin ventanas, o con ventanas sin texto, `dudoso` por `sin_lectura`."""
    assert classify.decide([]) == ("dudoso", "sin_lectura")
    empty = [{"paginas": [1, 1], "tokens": 1, "sin_texto": True}] * 2
    assert classify.decide(empty) == ("dudoso", "sin_lectura")


@pytest.mark.parametrize("content,finish", [
    ('{"clase": "otro"}', "stop"),
])
def test_closed_fields_accepts_exactly_the_closed_object(content, finish):
    assert classify.closed_fields(content, finish, ("clase",), classify.CLASSES)[0] == {"clase": "otro"}


@pytest.mark.parametrize("content,finish", [
    ('{"clase": "otro"}', "length"),
    ('{"clase": "otro"}', None),
    ('{"clase": "otro"}', "content_filter"),
    ('{"clase": "Otro"}', "stop"),
    ('{"clase": "OTRO"}', "stop"),
    ('{"clase": " otro"}', "stop"),
    ('{"clase": "otro "}', "stop"),
    ('{"clase": null}', "stop"),
    ('{"clase": true}', "stop"),
    ('{"clase": "otro", "x": 1}', "stop"),
    ('{"clases": "otro"}', "stop"),
    ('["otro"]', "stop"),
    ('"otro"', "stop"),
    ('null', "stop"),
    ('', "stop"),
    ('   ', "stop"),
    ('```json\n{"clase": "otro"}\n```', "stop"),
    ('Respuesta: {"clase": "otro"}', "stop"),
    ('{"clase": {"clase": "otro"}}', "stop"),
])
def test_closed_fields_rejects_everything_that_is_not_the_exact_closed_object(content, finish):
    """REQ-217: mayúsculas, espacios, JSON dentro de texto, lista, vacío, otro `finish_reason`,
    campo de más o de menos: ninguna se acepta como respuesta."""
    value, problem = classify.closed_fields(content, finish, ("clase",), classify.CLASSES)
    assert value is None and problem


@pytest.mark.parametrize("control", [
    {"tributario": "no", "previsional": "no", "sanciones": "no"},                       # de menos
    {**NO4, "otros": "no"},                                                             # de más
    {**NO4, "identidad": "No"},
    {**NO4, "identidad": ""},
    {**NO4, "identidad": None},
    {**NO4, "identidad": False},
    {**NO4, "identidad": ["no"]},
])
def test_an_invalid_control_object_leaves_the_document_dudoso(procedure, user, model, control):
    """REQ-217: un control que no es exactamente los cuatro campos cerrados deja `dudoso`."""
    model.on_control = lambda pages, n: control
    offer = offer_of(procedure, user, {"a.pdf": [OTRO]})
    classify_all(procedure, user)
    row = one(offer.documents.get())
    assert (row.kind, row.reason) == ("dudoso", "sin_respuesta")


# --- Cobertura de páginas de las ventanas -------------------------------------------------------


@pytest.mark.parametrize("seed", range(40))
def test_windows_cover_every_page(seed):
    """REQ-217: cualquier partición de `sizing.windows` cubre todas las páginas (sin perder ninguna)."""
    import random
    rng = random.Random(seed)
    tokens = [rng.randint(1, 500) for _ in range(rng.randint(1, 60))]
    parts = sizing.windows(tokens, rng.randint(1, 1500))
    assert set(itertools.chain(*parts)) == set(range(len(tokens)))


def test_every_page_of_a_long_document_is_sent_to_the_model(procedure, user, model, small_windows):
    """REQ-217: en un documento largo, cada página aparece en el texto de al menos un pedido."""
    pages = 11
    document = offer_of(procedure, user, {"l.pdf": [PAGE.format(n=n) for n in range(1, pages + 1)]}
                        ).documents.get()
    classify_all(procedure, user)
    sent = "\n".join(call.pages for call in model.calls)
    for n in range(1, pages + 1):
        assert f"--- página {n} ---" in sent
    assert one(document).kind == "otro"


def test_a_document_with_a_reading_but_zero_pages_is_not_otro(procedure, user, model):
    """REQ-217: lectura sin páginas: `dudoso` / `sin_lectura`, y no se pide nada al modelo."""
    offer = offer_of(procedure, user, {"vacio.pdf": []})
    classify_all(procedure, user)
    row = one(offer.documents.get())
    assert (row.kind, row.reason) == ("dudoso", "sin_lectura")
    assert not model.calls


# --- Hallazgos ----------------------------------------------------------------------------------


def test_text_of_handwritten_pages_that_the_external_request_would_send_is_classified(
        procedure, user, model, small_windows):
    """REQ-217, ADR-0101 (6): las páginas 3 y 4 traen un documento de identidad impreso y un pasaje
    manuscrito ilegible. Su texto está en la lectura y `render_page` lo entrega tal cual (cuenta como
    legible). El documento no debe quedar `otro` solo porque la ventana no se le mostró al modelo."""
    offer = offer_of(procedure, user, {"base.pdf": [OTRO]})
    document = add_document(offer, user, "m.pdf", [PAGE.format(n=1), PAGE.format(n=2), IDENTIDAD, IDENTIDAD],
                            {"handwritten": [{"page": 3}, {"page": 4}]})
    classify_all(procedure, user)
    sent = "\n".join(call.pages for call in model.calls)
    assert one(document).kind != "otro" or "DOCUMENTO DE IDENTIDAD" in sent


def test_the_old_guard_definition_of_current_class_ignores_the_instruction_version(
        procedure, user, model):
    """REQ-217 / integración con T-425: `guard._current_class` (rama de T-425) toma la última fila de
    la lectura vigente sin mirar la versión de la instrucción; `classes_of` sí. Se reproduce su
    consulta: con una fila `otro` de una instrucción anterior, la puerta diría `otro` y `classes_of`
    dice `None`. Lo estricto (`classes_of`) debe ganar: la puerta debe usarlo."""
    offer = offer_of(procedure, user, {"a.pdf": [OTRO]})
    document = offer.documents.get()
    reading = document.readings.get()
    sp.DocumentClass.objects.create(
        document=document, reading=reading, kind="otro", reason="otro_confirmado", windows=[],
        instruction_version="clase-documento-v0+clase-documento-control-v0",
        instruction_sha256="0" * 64, model="m")
    guard_view = (sp.DocumentClass.objects.filter(document_id=document.pk, reading_id=reading.pk)
                  .order_by("-pk").values_list("kind", flat=True).first())
    assert guard_view == "otro"
    assert classify.classes_of([document])[document.pk] is None


# --- Segunda ronda: páginas sin ver, páginas clasificadas, lo que nunca sale ---------------------


def test_truth_table_with_unseen_pages_gives_otro_only_if_nothing_is_unseen():
    """REQ-217 (H-426-1): se repite el recorrido exhaustivo sumando una ventana `sin_ver` opcional:
    `otro` si y solo si todas las ventanas pedidas dieron `otro` y `no` Y no hay páginas sin ver."""
    firsts = [None, *({"clase": c} for c in classify.CLASSES)]
    controls = [None, NO4, {**NO4, "identidad": "si"}, {**NO4, "previsional": "no_se"}]
    unseen = {"paginas": [3, 3], "tokens": 0, "sin_ver": [3]}
    checked = 0
    for count in (0, 1, 2, 3):
        for combo in itertools.product(itertools.product(firsts, controls), repeat=count):
            for has_unseen in (False, True):
                windows = [fields(f, c) for f, c in combo] + ([unseen] if has_unseen else [])
                kind, _ = classify.decide(windows)
                truly = (count > 0 and not has_unseen
                         and all(f and f["clase"] == "otro" and c == NO4 for f, c in combo))
                assert (kind == "otro") == truly, (combo, has_unseen)
                checked += 1
    assert checked > 28000


def test_classified_pages_with_an_unreadable_page_in_the_middle(procedure, user, model, small_windows):
    """REQ-217: `classified_pages` devuelve las páginas de las ventanas pedidas; una página ilegible
    en el medio queda dentro de su ventana (va marcada «no se pudo leer») y el documento es `otro`."""
    offer = offer_of(procedure, user, {"p.pdf": [PAGE.format(n=n) for n in range(1, 7)]},
                     unread=[("p.pdf", 3)])
    document = offer.documents.get()
    classify_all(procedure, user)
    assert one(document).kind == "otro"
    assert classify.classified_pages(document) == [1, 2, 3, 4, 5, 6]


def test_classified_pages_after_a_failure_in_the_middle_never_make_the_document_otro(
        procedure, user, model, small_windows):
    """REQ-217: con una falla en la ventana 2, `classified_pages` solo trae las ventanas pedidas y el
    documento queda `dudoso`: las páginas que no se vieron no pueden salir como `otro`."""
    model.on_first = lambda pages, n: "no es JSON" if "número 3 " in pages else None
    document = long_document(procedure, user)
    classify_all(procedure, user)
    assert one(document).kind == "dudoso"
    assert classify.classified_pages(document) == [1, 2, 3]
    assert 4 not in classify.classified_pages(document)


def test_classified_pages_follow_the_current_class(procedure, user, model, small_windows):
    """REQ-217: sin clase vigente (lectura nueva) no hay páginas clasificadas."""
    document = long_document(procedure, user)
    classify_all(procedure, user)
    om.Reading.objects.create(document=document, sequence=2, pages={"pages": []}, canonical_text="x",
                              canonical_sha256="3" * 64, tool_versions={}, report={"pages": 1, "unread": []})
    assert classify.classified_pages(document) is None


def test_documents_that_never_leave_have_no_class_so_nothing_makes_them_sendable(
        procedure, user, model):
    """REQ-217 (H-426-4): sin fila, `classes_of` da `None` (la puerta de T-425 exige `otro`), también
    si ya había una fila de una versión anterior de la instrucción o si el tipo se fija después."""
    offer = offer_of(procedure, user, {"a.pdf": [OTRO]})
    document = offer.documents.get()
    classify_all(procedure, user)
    assert one(document).kind == "otro"
    document.kind = om.DocumentKind.COMPLIANCE
    document.save(update_fields=["kind"])
    assert classify.never_leaves(document)
    calls = len(model.calls)
    classify_all(procedure, user)
    assert len(model.calls) == calls          # no se vuelve a pedir
    new = classify.classes_of([document])[document.pk]
    assert new is not None and new.kind == "otro"   # la fila vieja sigue; la puerta bloquea por tipo
