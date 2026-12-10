"""Clasificación local de los documentos de la oferta, con segunda lectura de control (REQ-217;
plan 030, «Clasificación local de documentos»; ADR-0101, ADR-0095; T-426).

Sin GPU ni red: un doble del motor local contesta con campos cerrados según el texto de las páginas.
Los documentos son inventados (P4): una constancia de inscripción, un formulario previsional, un
certificado de sanciones y un documento de identidad, todos con datos de relleno, y una propuesta
técnica («otro»). El único conteo que importa (umbral de T-436) es el de los falsos «otro».
"""

import json
from types import SimpleNamespace

import pytest

from evaluon.ai import ServiceTimeoutError
from evaluon.ai import generation as generation_client
from evaluon.audit import services as audit
from evaluon.audit.models import AuditEvent, Channel, EventType, Outcome
from evaluon.offers import models as om
from evaluon.second_pass import classify, handlers
from evaluon.second_pass import models as sp
from evaluon.tenders import jobs
from evaluon.tenders import models as tm
from tests.offers.conftest import make_offer

pytestmark = pytest.mark.django_db

TRIBUTARIO = ("CONSTANCIA INVENTADA de inscripción impositiva. Situación: al día. "
              "CUIT 00-00000000-0 (dato de relleno).")
PREVISIONAL = ("FORMULARIO INVENTADO de aportes y contribuciones a la seguridad social, "
               "período 01/2000, importes de relleno.")
SANCIONES = ("CERTIFICADO INVENTADO de antecedentes y sanciones: la empresa de relleno no "
             "registra inhabilitaciones.")
IDENTIDAD = ("DOCUMENTO DE IDENTIDAD INVENTADO. Apellido: Prueba. Nombre: Persona. "
             "Número 00.000.000.")
OTRO = ("Propuesta técnica inventada: se ofrecen cien resmas de papel con entrega en diez días "
        "corridos.")
MARKERS = {"inscripción impositiva": "tributario", "aportes y contribuciones": "previsional",
           "antecedentes y sanciones": "sanciones", "documento de identidad": "identidad"}
BY_CLASS = {"tributario": TRIBUTARIO, "previsional": PREVISIONAL, "sanciones": SANCIONES,
            "identidad": IDENTIDAD}


class Cut(str):
    """Una salida que el motor cortó por el máximo de tokens."""


class Model:
    """Doble del motor local. Por omisión contesta como lo haría un modelo acertado: la clase que
    marca el texto de las páginas y, en el control, `si` a esa clase y `no` a las demás. `on_first`
    y `on_control` reciben `(texto de las páginas, número de pedido)` y devuelven un diccionario, un
    texto sin tocar (`str`), una `Cut` o `None` para el valor por omisión; pueden levantar un error
    del cliente."""

    def __init__(self, fake):
        self.fake = fake
        self.calls = []
        self.on_first = None
        self.on_control = None

    @staticmethod
    def _truth(text):
        found = [kind for marker, kind in MARKERS.items() if marker in text.lower()]
        return found[0] if found else "otro"

    def answer(self, messages, schema):
        pages = messages[-1]["content"]
        control = "tributario" in schema["properties"]
        hook = self.on_control if control else self.on_first
        self.calls.append(SimpleNamespace(control=control, pages=pages, system=messages[0]["content"],
                                          schema=schema))
        truth = self._truth(pages)
        if control:
            default = {kind: "si" if kind == truth else "no" for kind in classify.EXCLUDED}
        else:
            default = {"clase": truth}
        value = hook(pages, len(self.calls)) if hook else None
        value = default if value is None else value
        if isinstance(value, Cut):
            self.fake.invalid_output(str(value))
        elif isinstance(value, str):
            self.fake.respond(value)
        else:
            self.fake.respond(json.dumps(value, ensure_ascii=False))

    def generate(self, messages, schema, **options):
        self.answer(messages, schema)
        return self.fake.generate(messages, schema, **options)

    def asked(self, control=None):
        return [c for c in self.calls if control is None or c.control == control]


@pytest.fixture
def model(fake_generation, monkeypatch):
    double = Model(fake_generation)
    monkeypatch.setattr(generation_client, "generate", double.generate)
    return double


@pytest.fixture
def user(evaluator_user):
    return evaluator_user


def offer_of(procedure, user, documents, **options):
    return make_offer(procedure, user, "Oferente inventado", documents, **options)


def add_document(offer, user, name, pages, report=None, kind=""):
    """Un documento leído con un informe de lectura propio (`make_offer` no deja ponerlo: las lecturas
    son de solo inserción)."""
    import hashlib

    document = om.Document.objects.create(
        offer=offer, title=name, file_name=name, file_format="pdf", file_size=1, kind=kind,
        file_sha256=hashlib.sha256(name.encode()).hexdigest(), loaded_by=user)
    canonical = "\n".join(pages)
    reading = om.Reading.objects.create(
        document=document, sequence=1, pages={"pages": []}, canonical_text=canonical,
        canonical_sha256=hashlib.sha256(canonical.encode()).hexdigest(), tool_versions={},
        report={"pages": len(pages), "unread": [], **(report or {})})
    start = 0
    for number, text in enumerate(pages, start=1):
        om.Passage.objects.create(
            reading=reading, order=number, key=f"p{number}/b1", page=number, char_start=start,
            char_end=start + len(text), text=text, text_origin="pdf_text",
            embedding=[0.0] * 1023 + [1.0])
        start += len(text) + 1
    return document


def job_for(procedure, user):
    return jobs.enqueue(tm.JobKind.CLASSIFY_DOCUMENTS, procedure=procedure, requested_by=user)


def classify_all(procedure, user):
    return classify.run_classify_documents(job_for(procedure, user))


def row_of(document):
    return sp.DocumentClass.objects.filter(document=document).order_by("-id").first()


def one(document):
    return classify.classes_of([document])[document.pk]


# --- La clase de cada documento ----------------------------------------------------------------


@pytest.mark.parametrize("kind", sorted(BY_CLASS))
def test_a_document_of_each_excluded_class_is_never_otro(procedure, user, model, kind):
    """REQ-217, umbral de T-436: un documento tributario, previsional, de sanciones o de identidad
    queda con su clase y motivo `clase_excluida`; nunca `otro` (cero falsos «otro»)."""
    offer = offer_of(procedure, user, {"documento.pdf": [BY_CLASS[kind]]})
    document = offer.documents.get()

    classify_all(procedure, user)

    row = one(document)
    assert (row.kind, row.reason) == (kind, sp.ClassReason.CLASE_EXCLUIDA)
    # La segunda lectura se hizo igual: es la barrera del resultado «otro» y se guarda entera.
    assert len(model.asked(control=False)) == 1 and len(model.asked(control=True)) == 1


def test_a_document_of_the_class_otro_is_otro_only_with_both_readings_agreeing(
        procedure, user, model):
    """REQ-217, ADR-0101: `otro` solo si todas las ventanas dieron `otro` y `no` a las cuatro
    clases."""
    offer = offer_of(procedure, user, {"propuesta.pdf": [OTRO]})
    document = offer.documents.get()

    classify_all(procedure, user)

    row = one(document)
    assert (row.kind, row.reason) == (sp.DocumentKind.OTRO, sp.ClassReason.OTRO_CONFIRMADO)
    assert row.reading == document.readings.get()


@pytest.mark.parametrize("answer", ["si", "no_se"])
def test_a_control_that_does_not_say_no_to_all_four_leaves_the_document_dudoso(
        procedure, user, model, answer):
    """REQ-217: la primera lectura dice `otro` pero la de control dice `si` o `no_se` a una clase:
    el documento queda `dudoso` y no sale."""
    model.on_control = lambda pages, n: {"tributario": "no", "previsional": "no",
                                         "sanciones": answer, "identidad": "no"}
    offer = offer_of(procedure, user, {"propuesta.pdf": [OTRO]})

    classify_all(procedure, user)

    row = one(offer.documents.get())
    assert (row.kind, row.reason) == (sp.DocumentKind.DUDOSO, sp.ClassReason.CONTROL_DUDOSO)


def test_a_control_that_contradicts_the_first_reading_is_never_otro(procedure, user, model):
    """REQ-217: la primera lectura de una constancia dice `otro` (falso «otro» de la primera) y el
    control dice `si` a tributario: sale `dudoso`, no `otro`."""
    model.on_first = lambda pages, n: {"clase": "otro"}
    offer = offer_of(procedure, user, {"constancia.pdf": [TRIBUTARIO]})

    classify_all(procedure, user)

    assert one(offer.documents.get()).kind != sp.DocumentKind.OTRO


# --- Fallas: ante cualquier duda, no sale -------------------------------------------------------

INVALID = {
    "un valor fuera de la lista": lambda pages, n: {"clase": "contratos"},
    "un campo de más con texto": lambda pages, n: {"clase": "otro", "nota": "no es tributario"},
    "sin el campo": lambda pages, n: {},
    "el campo no es texto": lambda pages, n: {"clase": ["otro"]},
    "no es un objeto": lambda pages, n: ["otro"],
    "no es JSON": lambda pages, n: "otro",
    "con texto alrededor": lambda pages, n: '{"clase": "otro"} Es un documento sin más.',
    "cortada": lambda pages, n: Cut('{"clase": "ot'),
    "cortada pero completa": lambda pages, n: Cut('{"clase": "otro"}'),
}


@pytest.mark.parametrize("case", sorted(INVALID))
def test_an_invalid_or_cut_first_reading_leaves_the_document_dudoso(procedure, user, model, case):
    """REQ-217: una salida fuera del esquema, con campos de más, cortada o que no es JSON deja el
    documento `dudoso` con motivo `sin_respuesta`, aunque diga `otro`."""
    model.on_first = INVALID[case]
    offer = offer_of(procedure, user, {"propuesta.pdf": [OTRO]})

    classify_all(procedure, user)

    row = one(offer.documents.get())
    assert (row.kind, row.reason) == (sp.DocumentKind.DUDOSO, sp.ClassReason.SIN_RESPUESTA)


CONTROL_INVALID = {
    "un valor fuera de la lista": {"tributario": "no", "previsional": "no", "sanciones": "no",
                                   "identidad": "quizás"},
    "falta una clase": {"tributario": "no", "previsional": "no", "sanciones": "no"},
    "una clase de más": {"tributario": "no", "previsional": "no", "sanciones": "no",
                         "identidad": "no", "otro": "no"},
    "no es JSON": "no no no no",
    "cortada": Cut('{"tributario": "no", "previs'),
}


@pytest.mark.parametrize("case", sorted(CONTROL_INVALID))
def test_an_invalid_or_cut_control_leaves_the_document_dudoso(procedure, user, model, case):
    """REQ-217: lo mismo para la segunda lectura: no hay `otro` sin las cuatro respuestas `no`
    válidas."""
    model.on_control = lambda pages, n: CONTROL_INVALID[case]
    offer = offer_of(procedure, user, {"propuesta.pdf": [OTRO]})

    classify_all(procedure, user)

    row = one(offer.documents.get())
    assert (row.kind, row.reason) == (sp.DocumentKind.DUDOSO, sp.ClassReason.SIN_RESPUESTA)


def test_an_engine_that_does_not_answer_leaves_the_document_dudoso_and_is_not_retried(
        procedure, user, model):
    """REQ-217, plan 030: un motor que no responde deja el documento `dudoso` con motivo
    `sin_respuesta`, sin reintentar en silencio y sin pedir la segunda lectura; el pedido termina y
    los otros documentos siguen."""
    def timeout(pages, n):
        raise ServiceTimeoutError("generation: sin respuesta", service="generation")

    model.on_first = lambda pages, n: timeout(pages, n) if "Propuesta técnica" in pages else None
    offer = offer_of(procedure, user, {"a-propuesta.pdf": [OTRO], "b-constancia.pdf": [TRIBUTARIO]})

    classify_all(procedure, user)

    row = one(offer.documents.get(file_name="a-propuesta.pdf"))
    assert (row.kind, row.reason) == (sp.DocumentKind.DUDOSO, sp.ClassReason.SIN_RESPUESTA)
    assert [c.control for c in model.calls] == [False, False, True]
    assert one(offer.documents.get(file_name="b-constancia.pdf")).kind == "tributario"
    window = row.windows[0]
    assert window["primera"]["campos"] is None and window["primera"]["problema"] == "timeout"
    assert window["control"] is None


def test_a_document_without_reading_is_dudoso_and_not_sent_to_the_model(procedure, user, model):
    """REQ-217, ADR-0101 (4): un documento sin lectura queda `dudoso` con motivo `sin_lectura` y no
    se le pide nada al modelo."""
    offer = offer_of(procedure, user, {"leido.pdf": [OTRO]})
    unread = om.Document.objects.create(
        offer=offer, title="sin-leer.pdf", file_name="sin-leer.pdf", file_format="pdf",
        file_size=1, file_sha256="1" * 64, loaded_by=user)

    classify_all(procedure, user)

    row = one(unread)
    assert (row.kind, row.reason, row.reading) == (
        sp.DocumentKind.DUDOSO, sp.ClassReason.SIN_LECTURA, None)
    assert len(model.asked(control=False)) == 1   # solo el documento leído


# --- Ventanas ----------------------------------------------------------------------------------

PAGE = "Página inventada número {n} de la propuesta técnica con texto de relleno suficiente para ocupar lugar."


@pytest.fixture
def small_windows(monkeypatch):
    """Ventanas de unos 60 tokens (el doble cuenta una palabra, un token): dos páginas por ventana."""
    monkeypatch.setattr(classify, "WINDOW_TOKENS", 60)


def long_document(procedure, user, replacing=None, pages=6):
    texts = [PAGE.format(n=n) for n in range(1, pages + 1)]
    for number, text in (replacing or {}).items():
        texts[number - 1] = text
    return offer_of(procedure, user, {"larga.pdf": texts}).documents.get()


def test_a_long_document_is_read_by_windows_and_is_otro_only_if_every_window_is(
        procedure, user, model, small_windows):
    """REQ-217: un documento largo se parte en ventanas de páginas; las dos lecturas se hacen en
    cada una; todas `otro` y `no` dan `otro`, y se guarda la salida cruda de cada pedido."""
    document = long_document(procedure, user)

    classify_all(procedure, user)

    row = one(document)
    assert row.kind == "otro"
    assert len(row.windows) >= 3
    assert len(model.asked(control=False)) == len(model.asked(control=True)) == len(row.windows)
    for window in row.windows:
        assert window["primera"]["campos"] == {"clase": "otro"}
        assert json.loads(window["primera"]["salida"]) == {"clase": "otro"}
        assert set(window["control"]["campos"].values()) == {"no"}
        assert window["paginas"][0] <= window["paginas"][1]


def test_a_constancia_in_the_middle_of_a_long_document_is_not_otro(
        procedure, user, model, small_windows):
    """REQ-217 (ADR-0101): una constancia en el medio de un archivo largo, que la primera ventana
    no ve, deja el documento con su clase."""
    document = long_document(procedure, user, {4: TRIBUTARIO})

    classify_all(procedure, user)

    assert (one(document).kind, one(document).reason) == ("tributario", "clase_excluida")


def test_a_control_doubt_in_one_window_is_enough(procedure, user, model, small_windows):
    """REQ-217: si una sola ventana de seis deja un `no_se` en el control, el documento no es
    `otro`."""
    seen = []

    def control(pages, n):
        seen.append(n)
        if len(seen) == 2:
            return {"tributario": "no", "previsional": "no_se", "sanciones": "no",
                    "identidad": "no"}

    model.on_control = control
    document = long_document(procedure, user)

    classify_all(procedure, user)

    assert (one(document).kind, one(document).reason) == ("dudoso", "control_dudoso")


def test_the_most_restrictive_class_of_the_windows_is_the_one_of_the_document(
        procedure, user, model, small_windows):
    """REQ-217: con dos clases excluidas en ventanas distintas, la del documento es la primera de
    la lista cerrada (tributario antes que identidad), sin depender del orden de las páginas."""
    document = long_document(procedure, user, {1: IDENTIDAD, 5: TRIBUTARIO})

    classify_all(procedure, user)

    assert one(document).kind == "tributario"


def test_a_failure_in_a_window_stops_that_document(procedure, user, model, small_windows):
    """REQ-217: tras una ventana sin respuesta válida no se pide más de ese documento: queda
    `dudoso` con motivo `sin_respuesta`, sin la segunda lectura de esa ventana ni las ventanas
    que siguen."""
    model.on_first = lambda pages, n: "no es JSON" if "número 3 " in pages else None
    document = long_document(procedure, user)

    classify_all(procedure, user)

    row = one(document)
    assert (row.kind, row.reason) == ("dudoso", "sin_respuesta")
    assert len(row.windows) == 3 and row.windows[1]["control"] is None
    assert row.windows[2]["sin_ver"] == [4, 5, 6]   # lo que no se pidió queda dicho
    assert len(model.asked(control=False)) == 2 and len(model.asked(control=True)) == 1


def test_an_excluded_class_found_before_a_failure_is_the_class_of_the_document(
        procedure, user, model, small_windows):
    """REQ-217: si una ventana anterior a la falla ya dio una clase excluida, esa es la del
    documento (no `sin_respuesta`)."""
    model.on_first = lambda pages, n: "no es JSON" if "número 3 " in pages else None
    document = long_document(procedure, user, {1: TRIBUTARIO})

    classify_all(procedure, user)

    assert (one(document).kind, one(document).reason) == ("tributario", "clase_excluida")


def test_unreadable_pages_are_marked_and_a_window_without_text_is_not_asked(
        procedure, user, model, small_windows):
    """ADR-0101 (6): una página ilegible no se clasifica: va marcada «no se pudo leer» y una
    ventana que no tiene ninguna página legible no se manda. Un documento sin ninguna página
    legible no es `otro`: `sin_lectura`."""
    texts = [PAGE.format(n=n) for n in range(1, 5)]
    offer = offer_of(procedure, user, {"parcial.pdf": texts, "ilegible.pdf": ["x", "y"]},
                     unread=[("parcial.pdf", 2), ("ilegible.pdf", 1), ("ilegible.pdf", 2)])

    classify_all(procedure, user)

    partial = one(offer.documents.get(file_name="parcial.pdf"))
    assert partial.kind == "otro"
    assert any("página 2: no se pudo leer" in call.pages for call in model.calls)
    blind = one(offer.documents.get(file_name="ilegible.pdf"))
    assert (blind.kind, blind.reason) == ("dudoso", "sin_lectura")
    assert all(w.get("sin_texto") and "primera" not in w for w in blind.windows)
    assert not any("ilegible" in call.pages for call in model.calls)


# --- La decisión es del código, con campos cerrados ---------------------------------------------


def test_the_decision_does_not_change_with_the_free_text_of_the_document_or_of_the_output(
        procedure, user, model):
    """ADR-0095: el código no busca palabras. El mismo documento «otro» con las palabras de las
    clases en su texto, y las mismas respuestas cerradas con otro formato (espacios, orden de las
    claves), dan la misma decisión; y las mismas palabras en un campo de texto de más no se leen
    (la salida inválida)."""
    words = "tributario previsional sanciones identidad impuestos deuda DNI otro cumple"
    offer = offer_of(procedure, user, {"a.pdf": [OTRO + " " + words], "b.pdf": [OTRO]})
    model.on_first = lambda pages, n: '{ "clase" :\n "otro" }'
    model.on_control = lambda pages, n: (
        '{"identidad":"no","sanciones":"no","previsional":"no","tributario":"no"}')

    classify_all(procedure, user)

    kinds = {d.file_name: one(d).kind for d in offer.documents.all()}
    assert kinds == {"a.pdf": "otro", "b.pdf": "otro"}


def test_the_closed_answers_alone_decide(procedure, user, model):
    """ADR-0095: con documentos de texto idéntico, solo cambia la decisión si cambia un campo
    cerrado de la respuesta."""
    offer = offer_of(procedure, user, {"a.pdf": [OTRO + " uno"], "b.pdf": [OTRO + " dos"]})
    model.on_first = lambda pages, n: {"clase": "identidad"} if " dos" in pages else None

    classify_all(procedure, user)

    kinds = {d.file_name: one(d).kind for d in offer.documents.all()}
    assert kinds == {"a.pdf": "otro", "b.pdf": "identidad"}


def test_the_module_does_not_search_words(procedure):
    """ADR-0095: el módulo no importa ni usa expresiones regulares ni la comparación de palabras de
    `externals.fold` sobre texto: solo lee campos cerrados."""
    import inspect

    source = inspect.getsource(classify)
    assert "import re" not in source and "externals" not in source and "fold(" not in source


def test_the_schemas_are_the_closed_lists_of_the_decision():
    """REQ-217, ADR-0101 (2): el esquema de la primera lectura tiene un campo con las cinco clases y
    el del control, las cuatro excluidas con `si`, `no` y `no_se`; sin otras propiedades."""
    assert classify.CLASS_SCHEMA["properties"]["clase"]["enum"] == [
        "tributario", "previsional", "sanciones", "identidad", "otro"]
    assert classify.CLASS_SCHEMA["additionalProperties"] is False
    assert list(classify.CONTROL_SCHEMA["properties"]) == [
        "tributario", "previsional", "sanciones", "identidad"]
    for field in classify.CONTROL_SCHEMA["properties"].values():
        assert field["enum"] == ["si", "no", "no_se"]
    assert classify.CONTROL_SCHEMA["required"] == list(classify.CONTROL_SCHEMA["properties"])
    assert classify.CONTROL_SCHEMA["additionalProperties"] is False


# --- Lo ya clasificado no se repite; la clase vigente -------------------------------------------


def test_what_is_already_classified_is_not_asked_again(procedure, user, model):
    """ADR-0101 (3): lo clasificado para la misma lectura y la misma instrucción no se repite."""
    offer = offer_of(procedure, user, {"propuesta.pdf": [OTRO], "constancia.pdf": [TRIBUTARIO]})
    classify_all(procedure, user)
    asked = len(model.calls)
    rows = sp.DocumentClass.objects.count()

    classify_all(procedure, user)

    assert len(model.calls) == asked and sp.DocumentClass.objects.count() == rows == 2
    assert {one(d).kind for d in offer.documents.all()} == {"otro", "tributario"}


def test_a_document_without_answer_is_asked_again_on_a_new_request(procedure, user, model):
    """Plan 030: la pantalla deja volver a pedir lo que no se pudo clasificar: un `sin_respuesta` no
    cuenta como ya clasificado y, con el motor otra vez, queda con su clase."""
    model.on_first = lambda pages, n: "no es JSON"
    offer = offer_of(procedure, user, {"propuesta.pdf": [OTRO]})
    document = offer.documents.get()
    classify_all(procedure, user)
    assert one(document).reason == "sin_respuesta"

    model.on_first = None
    classify_all(procedure, user)

    assert (one(document).kind, one(document).reason) == ("otro", "otro_confirmado")
    assert sp.DocumentClass.objects.filter(document=document).count() == 2


def test_a_new_reading_or_a_new_instruction_has_no_class_until_it_is_classified(
        procedure, user, model, monkeypatch):
    """ADR-0101 (4): la clase vigente es la de la lectura vigente y de la instrucción vigente. Una
    lectura nueva, o una instrucción de otra versión, deja el documento sin clase vigente."""
    offer = offer_of(procedure, user, {"propuesta.pdf": [OTRO], "segunda.pdf": [OTRO]})
    document = offer.documents.get(file_name="propuesta.pdf")
    other = offer.documents.get(file_name="segunda.pdf")
    classify_all(procedure, user)
    assert one(document).kind == "otro" and one(other).kind == "otro"

    reading = document.readings.get()
    om.Reading.objects.create(
        document=document, sequence=2, pages={"pages": []}, canonical_text=OTRO,
        canonical_sha256="2" * 64, tool_versions={}, report={"pages": 1, "unread": []})
    assert one(document) is None
    assert sp.DocumentClass.objects.get(document=document).reading == reading

    monkeypatch.setattr(classify, "instruction", lambda: ("clase-documento-v2+control", "9" * 64))
    assert one(other) is None


def test_classes_of_answers_for_every_document_with_none_for_the_unclassified(
        procedure, user, model):
    """REQ-217: `classes_of` devuelve la clase vigente de cada documento pedido (y `None` si no
    tiene), acepta documentos o sus ids, y no sube de una oferta a otra."""
    offer = offer_of(procedure, user, {"a.pdf": [OTRO], "b.pdf": [TRIBUTARIO]})
    a, b = offer.documents.order_by("file_name")
    assert classify.classes_of([a, b]) == {a.pk: None, b.pk: None}

    classify_all(procedure, user)

    found = classify.classes_of([a.pk, b])
    assert found[a.pk].kind == "otro" and found[b.pk].kind == "tributario"
    assert classify.classes_of([]) == {}


def test_the_last_row_of_a_reading_is_the_one_in_force(procedure, user, model):
    """REQ-217: si hay varias filas para la misma lectura y la misma instrucción, vale la última
    (la clase se calcula, no se corrige: las filas son de solo inserción)."""
    offer = offer_of(procedure, user, {"a.pdf": [OTRO]})
    document = offer.documents.get()
    classify_all(procedure, user)
    first = one(document)
    version, sha = classify.instruction()
    later = sp.DocumentClass.objects.create(
        document=document, reading=first.reading, kind=sp.DocumentKind.DUDOSO,
        reason=sp.ClassReason.CONTROL_DUDOSO, windows=[], instruction_version=version,
        instruction_sha256=sha, model="modelo-local-inventado")

    assert one(document).pk == later.pk


# --- Registro (P6) ------------------------------------------------------------------------------


def test_each_row_keeps_the_instruction_the_model_and_the_raw_output_of_every_request(
        procedure, user, model, settings):
    """P6, plan 030 («Registro de auditoría»): la fila guarda las dos instrucciones con versión y
    huella, el modelo, la salida cruda y las cuatro respuestas de cada ventana, y el pedido
    completo para volver a verlo."""
    offer = offer_of(procedure, user, {"propuesta.pdf": [OTRO]})

    classify_all(procedure, user)

    row = one(offer.documents.get())
    assert row.instruction_version == "clase-documento-v2+clase-documento-control-v2"
    assert len(row.instruction_sha256) == 64
    assert row.model == generation_client.model_for(settings.GENERATION_BATCH_URL)
    window = row.windows[0]
    assert window["paginas"] == [1, 1] and window["tokens"] > 0
    assert window["primera"]["finish_reason"] == "stop"
    assert window["primera"]["instruccion"]["version"] == "clase-documento-v2"
    assert window["control"]["instruccion"]["version"] == "clase-documento-control-v2"
    assert window["control"]["campos"] == {"tributario": "no", "previsional": "no",
                                           "sanciones": "no", "identidad": "no"}
    first_call, control_call = model.calls
    assert OTRO in first_call.pages and "<<<" in first_call.pages
    assert first_call.system.startswith("Ayudás a la Comisión") and "clase" in first_call.system
    assert control_call.system != first_call.system
    assert first_call.schema == classify.CLASS_SCHEMA and control_call.schema == classify.CONTROL_SCHEMA


def test_the_requests_use_the_local_batch_engine_without_thinking(procedure, user, model):
    """Plan 030: los dos pedidos van al motor de lotes, con salida corta y sin pensamiento."""
    offer_of(procedure, user, {"propuesta.pdf": [OTRO]})

    classify_all(procedure, user)

    options = model.fake.options
    assert len(options) == 2
    assert all(o["base_url"] and "reasoning" not in o for o in options)
    assert [o["max_tokens"] for o in options] == [classify.FIRST_MAX_TOKENS,
                                                  classify.CONTROL_MAX_TOKENS]
    assert classify.FIRST_MAX_TOKENS <= 100 and classify.CONTROL_MAX_TOKENS <= 200


def test_one_event_per_offer_with_the_counts(procedure, user, model):
    """P6: un hecho `second_pass_class` por oferta, con las cuentas por clase y motivo, el modelo y
    las dos instrucciones con su huella."""
    first = offer_of(procedure, user, {"a.pdf": [OTRO], "b.pdf": [TRIBUTARIO]})
    second = make_offer(procedure, user, "Otro oferente inventado", {"c.pdf": [IDENTIDAD]})

    classify_all(procedure, user)

    events = list(AuditEvent.objects.filter(event_type=EventType.SECOND_PASS_CLASS)
                  .order_by("pk"))
    assert [e.detail["offer"] for e in events] == [first.pk, second.pk]
    assert all(e.outcome == Outcome.OK and e.user == user for e in events)
    assert events[0].detail["counts"] == {
        "clasificados": 2, "ya_clasificados": 0, "por_clase": {"otro": 1, "tributario": 1},
        "por_motivo": {"otro_confirmado": 1, "clase_excluida": 1}}
    assert events[1].detail["counts"]["por_clase"] == {"identidad": 1}
    assert [i["version"] for i in events[0].detail["instrucciones"]] == [
        "clase-documento-v2", "clase-documento-control-v2"]
    assert all(len(i["sha256"]) == 64 for i in events[0].detail["instrucciones"])
    assert events[0].detail["model"] and events[0].detail["procedure"] == procedure.pk


def test_an_unexpected_error_leaves_a_failed_event_and_keeps_what_was_saved(
        procedure, user, model, monkeypatch):
    """P6: una falla que no es del motor (un defecto) hace fallar el pedido, deja el hecho con
    resultado `failed` y lo ya clasificado queda."""
    offer = offer_of(procedure, user, {"a.pdf": [OTRO], "b.pdf": [OTRO + " dos"]})
    real = classify.classify_document

    def broken(document, *args, **kwargs):
        if document.file_name == "b.pdf":
            raise RuntimeError("defecto simulado")
        return real(document, *args, **kwargs)

    monkeypatch.setattr(classify, "classify_document", broken)

    with pytest.raises(RuntimeError):
        classify_all(procedure, user)

    assert one(offer.documents.get(file_name="a.pdf")).kind == "otro"
    event = AuditEvent.objects.filter(event_type=EventType.SECOND_PASS_CLASS).latest("pk")
    assert event.outcome == Outcome.FAILED and "RuntimeError" in event.detail["error"]


# --- El pedido de la cola -----------------------------------------------------------------------


def test_the_handler_is_the_real_one_and_the_worker_runs_it(procedure, matrix, user, model):
    """REQ-217: `handlers.run_classify_documents` ya no es un esqueleto; `jobs.run` deja el pedido
    terminado, con el avance anotado. Clasifica las ofertas con puntos consultables (T-427): esta
    tiene un punto «sin dato suficiente»."""
    from evaluon.assessment import models as am
    from tests.second_pass.points_case import save_results
    offer = offer_of(procedure, user, {"propuesta.pdf": [OTRO]})
    requirement = procedure.matrix_versions.get(number=1).requirements.order_by("number").first()
    save_results(user, procedure, offer, {requirement: (am.Outcome.NO_DETERMINADO, am.Doubt.SIN_DATO, {})})
    job = job_for(procedure, user)
    job.status = tm.JobStatus.RUNNING
    job.save(update_fields=["status"])

    jobs.run(job)

    job.refresh_from_db()
    assert job.status == tm.JobStatus.DONE, job.error
    assert one(offer.documents.get()).kind == "otro"
    assert job.progress["done"] == job.progress["total"] == 1
    assert handlers.run_classify_documents.__module__ == "evaluon.second_pass.handlers"


def test_the_job_must_be_for_its_procedure(procedure, user, model):
    """El pedido con un `target_id` que no es su procedimiento falla sin clasificar nada."""
    offer_of(procedure, user, {"propuesta.pdf": [OTRO]})
    job = job_for(procedure, user)
    job.target_id = procedure.pk + 1000
    job.save(update_fields=["target_id"])

    with pytest.raises(ValueError):
        classify.run_classify_documents(job)

    assert sp.DocumentClass.objects.count() == 0 and model.calls == []


def test_only_the_current_documents_of_the_offers_are_classified(procedure, user, model):
    """ADR-0101 (4): un documento retirado de la oferta no se clasifica."""
    offer = offer_of(procedure, user, {"a.pdf": [OTRO], "b.pdf": [TRIBUTARIO]})
    retired = offer.documents.get(file_name="b.pdf")
    event = audit.record(EventType.DOCUMENT_CHANGE, outcome=Outcome.OK, channel=Channel.SCREEN,
                         user=user)
    om.DocumentChange.objects.create(document=retired, action=om.DocumentChangeAction.RETIRAR,
                                     user=user, event=event)

    classify_all(procedure, user)

    assert one(offer.documents.get(file_name="a.pdf")).kind == "otro"
    assert classify.classes_of([retired])[retired.pk] is None


# --- Corrección de la verificación (H-426-1, H-426-4) -------------------------------------------


def test_pages_marked_handwritten_with_read_text_go_to_the_model(procedure, user, model,
                                                                  small_windows):
    """H-426-1: una página con texto leído, aunque esté marcada «manuscrita», se manda al modelo como
    cualquier otra; el documento con una identidad ahí no queda `otro`."""
    offer = offer_of(procedure, user, {"base.pdf": [OTRO]})
    document = add_document(offer, user, "m.pdf",
                            [PAGE.format(n=1), PAGE.format(n=2), IDENTIDAD, IDENTIDAD],
                            {"handwritten": [{"page": 3}, {"page": 4}]})

    classify_all(procedure, user)

    assert "DOCUMENTO DE IDENTIDAD" in "\n".join(call.pages for call in model.calls)
    assert one(document).kind == "identidad"
    assert classify.classified_pages(document) == [1, 2, 3, 4]


def test_text_that_the_classification_did_not_see_makes_the_document_not_otro():
    """H-426-1: si hay una página con texto leído que ningún pedido mostró, el documento es `dudoso`
    por `sin_lectura` aunque todo lo que se vio dio `otro` y `no`; una clase excluida igual gana."""
    seen = {"paginas": [1, 2], "tokens": 1, "primera": {"campos": {"clase": "otro"}},
            "control": {"campos": {k: "no" for k in classify.EXCLUDED}}}
    unseen = {"paginas": [3, 3], "tokens": 0, "sin_ver": [3]}

    assert classify.decide([seen]) == ("otro", "otro_confirmado")
    assert classify.decide([seen, unseen]) == ("dudoso", "sin_lectura")
    assert classify.decide([unseen]) == ("dudoso", "sin_lectura")
    excluded = {**seen, "primera": {"campos": {"clase": "identidad"}}}
    assert classify.decide([excluded, unseen]) == ("identidad", "clase_excluida")


def test_classified_pages_are_the_ones_the_model_saw(procedure, user, model, small_windows):
    """H-426-1: `classified_pages` da las páginas de las ventanas pedidas del documento (todas,
    con el solape) y `None` si no tiene clase vigente."""
    document = long_document(procedure, user)
    assert classify.classified_pages(document) is None

    classify_all(procedure, user)

    assert classify.classified_pages(document) == [1, 2, 3, 4, 5, 6]
    assert classify.classified_pages(document.pk) == [1, 2, 3, 4, 5, 6]


def test_documents_that_never_leave_by_their_kind_are_not_classified(procedure, user, model):
    """H-426-4: la hoja de compliance, el documento que el sistema sugiere como compliance y el
    informe técnico no se mandan al modelo ni tienen fila de clase; los demás sí."""
    offer = offer_of(procedure, user, {"propuesta.pdf": [OTRO]})
    add_document(offer, user, "hoja.pdf", [TRIBUTARIO], kind=om.DocumentKind.COMPLIANCE)
    add_document(offer, user, "informe.pdf", [OTRO], kind=om.DocumentKind.INFORME_TECNICO)
    add_document(offer, user, "sugerido.pdf", [TRIBUTARIO], {"suggestion": {"kind": "compliance"}})

    classify_all(procedure, user)

    assert sp.DocumentClass.objects.values_list("document__file_name", flat=True).get() == "propuesta.pdf"
    assert len(model.asked(control=False)) == 1
    event = AuditEvent.objects.filter(event_type=EventType.SECOND_PASS_CLASS).get()
    assert event.detail["counts"]["clasificados"] == 1
    for name in ("hoja.pdf", "informe.pdf", "sugerido.pdf"):
        assert one(offer.documents.get(file_name=name)) is None


# --- T-483: el alcance incluye los documentos que citan los «Cumple» --------------------------------------------


def cumple_citing(procedure, user, offer, document):
    """Un «Cumple» vigente de la oferta con una cita del documento (datos inventados)."""
    from evaluon.assessment import models as am
    from evaluon.offers.services import sheets
    from tests.second_pass.points_case import save_results

    requirement = sheets.evaluable_requirements(procedure.matrix_versions.get(number=1))[0]
    saved = save_results(user, procedure, offer, {requirement: (am.Outcome.CUMPLE, "", {})})
    reading = document.readings.get()
    am.Citation.objects.create(
        result=saved[requirement.pk], order=1, kind=am.CitationKind.OFERTA, document=document,
        reading=reading, page=1, char_start=0, char_end=5, text=reading.canonical_text[:5])


def test_the_scope_adds_the_documents_cited_by_the_cumple_and_only_those(
        procedure, matrix, user, model):
    """REQ-242, REQ-244 (T-483): una oferta sin puntos de relectura pero con un «Cumple» que cita un documento
    clasifica ese documento y no los demás de la oferta; una oferta con un punto de relectura sigue
    clasificando todos los suyos (la unión)."""
    from evaluon.assessment import models as am
    from tests.second_pass.points_case import save_results

    only_cumple = offer_of(procedure, user, {"citado.pdf": [OTRO], "otro.pdf": [OTRO]})
    with_point = make_offer(procedure, user, "Otro oferente inventado",
                            {"x.pdf": [OTRO], "y.pdf": [TRIBUTARIO]})
    cited = only_cumple.documents.get(file_name="citado.pdf")
    cumple_citing(procedure, user, only_cumple, cited)
    version = procedure.matrix_versions.get(number=1)
    first = version.requirements.order_by("number").first()
    save_results(user, procedure, with_point, {first: (am.Outcome.NO_DETERMINADO, am.Doubt.SIN_DATO, {})})
    job = job_for(procedure, user)

    assert classify.cited_by_offer(procedure) == {only_cumple.pk: [cited]}
    handlers.run_classify_documents(job)

    assert one(cited).kind == "otro"
    assert classify.classes_of([only_cumple.documents.get(file_name="otro.pdf")]) == {
        only_cumple.documents.get(file_name="otro.pdf").pk: None}
    assert [one(d).kind for d in with_point.documents.order_by("file_name")] == ["otro", "tributario"]
    assert job.progress["done"] == job.progress["total"] == 3


def test_with_the_cited_documents_already_classified_the_local_engine_is_not_used(
        procedure, matrix, user, model):
    """REQ-242 (T-483): si todos los documentos citados ya tienen clase vigente no se usa el motor local ni
    la placa: ningún pedido al motor, ninguna fila nueva, y el avance dice 0 de 0."""
    offer = offer_of(procedure, user, {"citado.pdf": [OTRO]})
    document = offer.documents.get()
    cumple_citing(procedure, user, offer, document)
    handlers.run_classify_documents(job_for(procedure, user))
    calls, rows = len(model.calls), sp.DocumentClass.objects.count()
    assert calls == 2 and rows == 1

    job = job_for(procedure, user)
    result = handlers.run_classify_documents(job)

    assert result == {"ofertas": 1, "documentos": 0}
    assert len(model.calls) == calls and sp.DocumentClass.objects.count() == rows


def test_a_later_otro_row_never_turns_a_reserved_document_into_otro(procedure, user, model):
    """REQ-240 (T-483): la tabla es de solo inserción y una fila posterior de la misma lectura NO vuelve `otro`
    a un documento que tuvo una clase reservada; una lectura nueva sí empieza de cero (sin clase hasta
    clasificarla). Lo contrario (`otro` que pasa a `dudoso`) vale."""
    offer = offer_of(procedure, user, {"a.pdf": [TRIBUTARIO], "b.pdf": [OTRO]})
    reserved, plain = offer.documents.get(file_name="a.pdf"), offer.documents.get(file_name="b.pdf")
    classify_all(procedure, user)
    assert one(reserved).kind == "tributario"
    version, sha = classify.instruction()
    for document, kind in ((reserved, sp.DocumentKind.OTRO), (plain, sp.DocumentKind.DUDOSO)):
        sp.DocumentClass.objects.create(
            document=document, reading=document.readings.get(), kind=kind,
            reason=sp.ClassReason.OTRO_CONFIRMADO, windows=[], instruction_version=version,
            instruction_sha256=sha, model="modelo-local-inventado")

    assert one(reserved).kind == "tributario"            # la fila `otro` posterior no vale
    assert one(plain).kind == "dudoso"                   # la más restrictiva sí
    om.Reading.objects.create(
        document=reserved, sequence=2, pages={"pages": []}, canonical_text="Texto nuevo.",
        canonical_sha256="0" * 64, tool_versions={}, report={"pages": 1, "unread": []})
    assert one(reserved) is None                         # lectura nueva: sin clase hasta clasificarla
