"""Clase de cada requisito de la propuesta de la matriz (T-388; REQ-206; plan 028, «REQ-206 · Clase del
requisito» y «Registro de auditoría»; ADR-0088).

El modelo es el doble de `tests/conftest.py`: `FilterScript` (de `test_filter.py`) responde las dos
preguntas del filtro, `ClassScript` responde la clasificación y todo lo demás pasa al guion de
`tests/tenders/scripted.py`. Los pliegos y los textos son inventados (P4); nunca se llama al modelo
real.
"""

import json
import re
import textwrap
from types import SimpleNamespace

import pytest

from evaluon.ai import generation as generation_client
from evaluon.tenders import models as m
from evaluon.tenders.proposal import classification, extraction
from evaluon.tenders.proposal import run as proposal_run
from tests.tenders.pdfs import para, tender_pdf
from tests.tenders.scripted import load_and_read, make_procedure, propose
from tests.tenders.test_circulars import CircularScript
from tests.tenders.test_filter import FilterScript, discard

pytestmark = pytest.mark.django_db

# Cada cláusula es una fila formal de la matriz (inventadas).
TODOS_TEXT = "Los oferentes deberán presentar la constancia de inscripción vigente."
TODOS_FRAG = "presentar la constancia de inscripción vigente"
COND_TEXT = ("Si el oferente es una sociedad extranjera, deberá presentar el poder consular "
             "legalizado.")
COND_FRAG = "deberá presentar el poder consular legalizado"
COND_ON = "Si el oferente es una sociedad extranjera"
POST_TEXT = ("El adjudicatario deberá entregar los bienes dentro de los quince días de recibida "
             "la orden de compra.")
POST_FRAG = "entregar los bienes dentro de los quince días de recibida la orden de compra"
ADMIN_TEXT = "La Administración pagará las facturas dentro de los treinta días de su presentación."
ADMIN_FRAG = "pagará las facturas dentro de los treinta días de su presentación"
OPTION_TEXT = ("Quien cotice con descuento por cantidad deberá detallar la escala de descuentos "
               "ofrecida.")
OPTION_FRAG = "deberá detallar la escala de descuentos ofrecida"
OPTION_ON = "Quien cotice con descuento por cantidad"

ALL_CLAUSES = [TODOS_TEXT, COND_TEXT, POST_TEXT, ADMIN_TEXT]

_BLOCK = re.compile(r"\[(F\d+)\]\n(.*?)\n\[/\1\]", re.DOTALL)


def answer(clase="todos", depende_de="", motivo="Motivo de prueba."):
    """La respuesta del modelo para una fila, en el orden de la instrucción."""
    return {"motivo": motivo, "depende_de": depende_de, "clase": clase}


class ClassScript:
    """Responde los pedidos de la clasificación. `when(texto, respuesta)`: a toda fila cuya cita
    contiene `texto` le responde `respuesta` (`answer(...)`, `"invalida"` o `"ausente"`); sin regla,
    `todos`. `requests` guarda `({alias: cita}, mensajes, esquema)` de cada pedido; `raw(salidas)`
    responde esas salidas sin tocar (una tupla `("corte", texto)` es una salida cortada); `failing`
    hace fallar el servicio. Los demás pedidos pasan al guion anterior."""

    def __init__(self, fake, monkeypatch):
        self.previous = generation_client.generate
        self.fake = fake
        self.rules = []
        self.requests = []
        self.queued = []
        self.failing = False
        monkeypatch.setattr(generation_client, "generate", self._generate)

    def when(self, needle, response):
        self.rules.insert(0, (needle, response))

    def raw(self, outputs):
        self.queued = list(outputs)

    def quotes(self):
        return [quote for blocks, _, _ in self.requests for quote in blocks.values()]

    def _generate(self, messages, schema, **options):
        first = next(iter(schema.get("properties", {}).values()), {}).get("properties", {})
        if "clase" not in first:
            return self.previous(messages, schema, **options)
        blocks = {alias: re.split(r"\n(?:Encabezado|Opción): ", body.split("Cita:\n", 1)[1])[0]
                  for alias, body in _BLOCK.findall(messages[-1]["content"])}
        self.requests.append((blocks, messages, schema))
        if self.failing:
            getattr(self.fake, "input_too_long" if self.failing == "input_too_long" else "timeout")()
        elif self.queued:
            output = self.queued.pop(0)
            if isinstance(output, tuple):
                self.fake.invalid_output(output[1])
            else:
                self.fake.respond(output)
        else:
            self.fake.respond(json.dumps(
                {alias: self._answer(quote) for alias, quote in blocks.items()
                 if self._answer(quote) != "ausente"}, ensure_ascii=False))
        return self.fake.generate(messages, schema, **options)

    def _answer(self, quote):
        for needle, response in self.rules:
            if needle in quote:
                return {"motivo": "x", "depende_de": "", "clase": "quizá"} \
                    if response == "invalida" else response
        return answer()


@pytest.fixture
def script(fake_generation, monkeypatch):
    return CircularScript(fake_generation, monkeypatch)


@pytest.fixture
def filt(script, monkeypatch):
    return FilterScript(script, monkeypatch)


@pytest.fixture
def cls(filt, fake_generation, monkeypatch):
    return ClassScript(fake_generation, monkeypatch)


# --- Ayudas -----------------------------------------------------------------------------------


def pliego(*clauses):
    """Un pliego con una sección de condiciones, una cláusula por texto, y una sección técnica con
    dos renglones."""
    return tender_pdf([
        [para("SECCIÓN I - CONDICIONES PARTICULARES"),
         *[para(f"{n}. CLÁUSULA {n}", *textwrap.wrap(f"{n}.1. {text}", 78))
           for n, text in enumerate(clauses, start=1)]],
        [para("SECCIÓN III - ESPECIFICACIONES TÉCNICAS PARTICULARES"),
         para("1. RENGLÓN N° 1 - PRODUCTO SINTÉTICO A", "1.1. Bolsa de veinte kilogramos."),
         para("2. RENGLÓN N° 2 - PRODUCTO SINTÉTICO B", "2.1. Bolsa de diez kilogramos.")],
    ])


def script_rows(script, option_for=None):
    """El guion de la extracción: una fila formal por cláusula; `option_for` es `{fragmento: opción}`."""
    option_for = option_for or {}
    for text, frag in [(TODOS_TEXT, TODOS_FRAG), (COND_TEXT, COND_FRAG), (POST_TEXT, POST_FRAG),
                       (ADMIN_TEXT, ADMIN_FRAG), (OPTION_TEXT, OPTION_FRAG)]:
        entry = {"cita": frag, "clase": "formal"}
        if frag in option_for:
            entry["opcion"] = option_for[frag]
        script.when(text, {"requisitos": [entry], "tecnico": [], "descarte": ""})


def run_with(user, pdf):
    procedure = make_procedure(user)
    load_and_read(user, procedure, pdf)
    requested, job = propose(user, procedure)
    assert job.status == "done", job.error
    return requested.run


def formal_rows(run):
    return list(m.Requirement.objects.filter(version=run.version)
                .exclude(category="tecnico").order_by("number"))


def by_text(run):
    """`{texto de la cita: Requirement}` de las filas formales."""
    return {r.quotes.get(order=1).text: r for r in formal_rows(run)}


def class_steps(run):
    return list(m.RunStep.objects.filter(run=run, pass_name="clasificacion").order_by("batch"))


# --- Cada clase, con su condición y su motivo ------------------------------------------------


def test_each_class_is_saved_with_its_condition_and_its_motive(operator_user, script, filt, cls):
    """REQ-206: el requisito queda con la clase que propuso el modelo; `depende_de` es el tramo
    literal de la cita solo en `condicional`; `proposed["clase"]` guarda la clase, la condición, el
    motivo, el origen y el pedido que la produjo."""
    script_rows(script)
    cls.when(COND_FRAG, answer("condicional", COND_ON, "Solo rige para una sociedad extranjera."))
    cls.when(POST_FRAG, answer("posterior", "", "Se cumple después de adjudicar."))
    cls.when(ADMIN_FRAG, answer("administracion", "", "Lo debe el organismo."))
    cls.when(TODOS_FRAG, answer("todos", "", "Se acredita al ofertar."))

    run = run_with(operator_user, pliego(*ALL_CLAUSES))

    rows = by_text(run)
    saved = {text: (r.applicability, r.depends_on) for text, r in rows.items()}
    assert saved == {
        TODOS_TEXT: ("todos", ""),
        COND_TEXT: ("condicional", COND_ON),
        POST_TEXT: ("posterior", ""),
        ADMIN_TEXT: ("administracion", ""),
    }
    step_pks = {s.pk for s in class_steps(run)}
    for text, motive in [(COND_TEXT, "Solo rige para una sociedad extranjera."),
                         (POST_TEXT, "Se cumple después de adjudicar."),
                         (ADMIN_TEXT, "Lo debe el organismo."),
                         (TODOS_TEXT, "Se acredita al ofertar.")]:
        record = rows[text].proposed["clase"]
        assert record["motivo"] == motive
        assert record["origen"] == "modelo" and record["paso"] in step_pks
        assert (record["applicability"], record["depends_on"]) == saved[text]
        assert "anomalias" not in record
    assert run.counts["classification"]["by_class"] == {
        "todos": 1, "condicional": 1, "posterior": 1, "administracion": 1}


def test_a_condition_that_is_not_literal_is_dropped_and_the_row_stays_todos(
        operator_user, script, filt, cls):
    """REQ-206: un `depende_de` que no es un tramo literal de la cita queda vacío con su anomalía; una
    clase condicional sin condición literal y sin opción queda `todos` (sigue evaluándose)."""
    script_rows(script)
    cls.when(COND_FRAG, answer("condicional", "Si el oferente no es argentino", "Dice otra cosa."))

    run = run_with(operator_user, pliego(*ALL_CLAUSES))

    row = by_text(run)[COND_TEXT]
    assert (row.applicability, row.depends_on) == ("todos", "")
    record = row.proposed["clase"]
    assert record["origen"] == "por_defecto"
    assert record["modelo"] == {"clase": "condicional", "depende_de": "Si el oferente no es argentino"}
    assert record["anomalias"] == ["clasificacion_depende_de_no_literal"]
    types = [a["type"] for a in run.anomalies]
    assert "clasificacion_depende_de_no_literal" in types
    # La propuesta no falla ni cambia el resto de las filas.
    assert by_text(run)[TODOS_TEXT].applicability == "todos"


def test_a_conditional_without_any_condition_is_todos(operator_user, script, filt, cls):
    """REQ-206: `condicional` con `depende_de` vacío y sin opción queda `todos` con la anomalía de que
    no trajo su condición."""
    script_rows(script)
    cls.when(COND_FRAG, answer("condicional", "", "Condicional sin condición."))

    run = run_with(operator_user, pliego(*ALL_CLAUSES))

    row = by_text(run)[COND_TEXT]
    assert (row.applicability, row.depends_on) == ("todos", "")
    assert row.proposed["clase"]["anomalias"] == ["clasificacion_condicional_sin_condicion"]


def test_a_condition_with_other_spaces_is_saved_as_the_cut_of_the_quote(
        operator_user, script, filt, cls):
    """REQ-206: la condición se compara con la cita sin importar los espacios y lo que se guarda es el
    recorte de la cita, no lo que escribió el modelo."""
    script_rows(script)
    cls.when(COND_FRAG, answer("condicional", "  Si el oferente   es una sociedad extranjera ", "m"))

    run = run_with(operator_user, pliego(*ALL_CLAUSES))

    row = by_text(run)[COND_TEXT]
    assert (row.applicability, row.depends_on) == ("condicional", COND_ON)
    assert row.depends_on in row.quotes.get(order=1).text


def test_a_row_with_an_option_is_conditional_by_rule(operator_user, script, filt, cls):
    """REQ-206: una fila con `opcion` de la extracción es `condicional` aunque el modelo diga otra
    clase; `depende_de` es la condición del modelo solo si es literal, y sin ella queda vacío; la
    opción sigue en `proposed["opcion"]`."""
    script_rows(script, option_for={OPTION_FRAG: "descuento", COND_FRAG: "otra"})
    cls.when(OPTION_FRAG, answer("todos", OPTION_ON, "El modelo no vio la opción."))
    cls.when(COND_FRAG, answer("posterior", "Nada de esto está en la cita", "Otra cosa."))

    run = run_with(operator_user, pliego(*ALL_CLAUSES, OPTION_TEXT))

    rows = by_text(run)
    option = rows[OPTION_TEXT]
    assert (option.applicability, option.depends_on) == ("condicional", OPTION_ON)
    assert option.proposed["opcion"] == "descuento"
    assert option.proposed["clase"]["origen"] == "opcion"
    assert option.proposed["clase"]["modelo"]["clase"] == "todos"
    assert "clasificacion_opcion_condicional_por_regla" in option.proposed["clase"]["anomalias"]
    other = rows[COND_TEXT]
    assert (other.applicability, other.depends_on) == ("condicional", "")
    assert "clasificacion_depende_de_no_literal" in other.proposed["clase"]["anomalias"]


def test_a_row_with_an_option_is_conditional_even_if_the_model_says_nothing(
        operator_user, script, filt, cls):
    """REQ-206: la regla de la opción vale también con la salida inválida: queda `condicional`, sin
    condición, con la anomalía de la salida."""
    script_rows(script, option_for={OPTION_FRAG: "descuento"})
    cls.when(OPTION_FRAG, "invalida")

    run = run_with(operator_user, pliego(*ALL_CLAUSES, OPTION_TEXT))

    option = by_text(run)[OPTION_TEXT]
    assert (option.applicability, option.depends_on) == ("condicional", "")
    assert "clasificacion_salida_invalida" in option.proposed["clase"]["anomalias"]


# --- Salida inválida, fila ausente, pedido que no responde, lote cortado --------------------------


def test_an_invalid_answer_leaves_that_row_todos_with_an_anomaly(operator_user, script, filt, cls):
    """REQ-206: una fila con una clase fuera de las cuatro queda `todos` con su anomalía; las demás
    filas del lote valen; la propuesta termina."""
    script_rows(script)
    cls.when(POST_FRAG, "invalida")
    cls.when(ADMIN_FRAG, answer("administracion"))

    run = run_with(operator_user, pliego(*ALL_CLAUSES))

    rows = by_text(run)
    assert rows[POST_TEXT].applicability == "todos"
    assert rows[POST_TEXT].proposed["clase"]["anomalias"] == ["clasificacion_salida_invalida"]
    assert rows[ADMIN_TEXT].applicability == "administracion"
    assert "clasificacion_salida_invalida" in [a["type"] for a in run.anomalies]


def test_an_answer_that_is_not_json_leaves_every_row_todos(operator_user, script, filt, cls):
    """REQ-206: una salida que no es JSON deja todas las filas del lote en `todos` con la anomalía;
    la propuesta no falla."""
    script_rows(script)
    cls.raw(["esto no es JSON"])

    run = run_with(operator_user, pliego(*ALL_CLAUSES))

    rows = formal_rows(run)
    assert len(rows) == 4 and {r.applicability for r in rows} == {"todos"}
    assert all(r.proposed["clase"]["anomalias"] == ["clasificacion_salida_invalida"] for r in rows)


def test_a_row_the_model_did_not_return_is_todos(operator_user, script, filt, cls):
    """REQ-206: una fila sin su propiedad en la salida queda `todos` con la anomalía de la fila que
    falta; las que sí vinieron valen."""
    script_rows(script)
    cls.when(POST_FRAG, "ausente")
    cls.when(ADMIN_FRAG, answer("administracion"))

    run = run_with(operator_user, pliego(*ALL_CLAUSES))

    rows = by_text(run)
    assert rows[POST_TEXT].applicability == "todos"
    assert rows[POST_TEXT].proposed["clase"]["anomalias"] == ["clasificacion_fila_sin_propiedad"]
    assert rows[ADMIN_TEXT].applicability == "administracion"


def test_a_repeated_alias_is_not_trusted(operator_user, script, filt, cls):
    """REQ-206: un alias repetido en la salida no vale: esa fila queda `todos` con la anomalía."""
    script_rows(script)
    posterior = json.dumps(answer("posterior"))
    cls.raw([f'{{"F1": {posterior}, "F1": {posterior}, "F2": {posterior}, "F3": {posterior}, '
             f'"F4": {posterior}}}'])

    run = run_with(operator_user, pliego(*ALL_CLAUSES))

    rows = formal_rows(run)
    assert [r.applicability for r in rows] == ["todos", "posterior", "posterior", "posterior"]
    assert rows[0].proposed["clase"]["anomalias"] == ["clasificacion_fila_repetida"]


def test_a_request_that_gets_no_answer_leaves_the_rows_todos(operator_user, script, filt, cls):
    """REQ-206: si el servicio no responde, el pedido queda registrado con la anomalía, las filas
    quedan `todos` y la propuesta se guarda igual."""
    script_rows(script)
    cls.failing = True

    run = run_with(operator_user, pliego(*ALL_CLAUSES))

    rows = formal_rows(run)
    assert len(rows) == 4 and {r.applicability for r in rows} == {"todos"}
    [step] = class_steps(run)
    assert step.raw_output == "" and step.parsed["instruccion"]["nombre"] == "clasificacion"
    assert [a["type"] for a in step.anomalies] == ["clasificacion_servicio"]
    assert run.counts["classification"]["failed_requests"] == 1
    assert rows[0].proposed["clase"]["paso"] == step.pk


def test_a_batch_cut_by_the_limit_is_split_in_two(operator_user, script, filt, cls):
    """REQ-206: una salida cortada por el máximo se registra, se parte el lote en dos y se vuelve a
    pedir: todas las filas quedan con su clase y los dos pedidos nuevos apuntan al cortado."""
    script_rows(script)
    cls.raw([("corte", '{"F1": {"motivo": "La')])
    cls.when(POST_FRAG, answer("posterior"))

    run = run_with(operator_user, pliego(*ALL_CLAUSES))

    steps = class_steps(run)
    assert [len(s.segment_keys) for s in steps] == [4, 2, 2]
    assert [a["type"] for a in steps[0].anomalies] == ["clasificacion_salida_cortada"]
    assert [s.retry_of_id for s in steps] == [None, steps[0].pk, steps[0].pk]
    assert by_text(run)[POST_TEXT].applicability == "posterior"
    assert run.counts["classification"]["split_batches"] == 1


def test_the_rows_go_in_batches_of_the_setting_and_the_aliases_restart(
        operator_user, script, filt, cls, settings):
    """REQ-206: de a `MATRIX_CLASSIFICATION_BATCH_ROWS` filas por pedido, en el orden del pliego, y los
    alias de cada pedido empiezan en F1."""
    settings.MATRIX_CLASSIFICATION_BATCH_ROWS = 3
    script_rows(script)

    run_with(operator_user, pliego(*ALL_CLAUSES, OPTION_TEXT))

    assert [list(blocks) for blocks, _, _ in cls.requests] == [["F1", "F2", "F3"], ["F1", "F2"]]
    wanted = [TODOS_FRAG, COND_FRAG, POST_FRAG, ADMIN_FRAG, OPTION_FRAG]
    assert len(cls.quotes()) == 5 and all(frag in quote for frag, quote in zip(wanted, cls.quotes()))


# --- Qué filas entran y qué no -----------------------------------------------------------------


def test_discarded_and_technical_rows_are_not_classified(operator_user, script, filt, cls):
    """REQ-206: la fila que el filtro descarta no es un requisito y no se pide; las filas técnicas
    quedan `todos` sin `clase` en `proposed`."""
    script_rows(script)
    filt.when(ADMIN_FRAG, discard("ejecucion_contrato", ADMIN_TEXT), "no")

    run = run_with(operator_user, pliego(*ALL_CLAUSES))

    assert not any(ADMIN_FRAG in quote for quote in cls.quotes())
    assert ADMIN_TEXT not in by_text(run)
    assert m.DiscardedRow.objects.filter(run=run).count() == 1
    technical = m.Requirement.objects.filter(version=run.version, category="tecnico")
    assert technical.count() >= 1
    for row in technical:
        assert (row.applicability, row.depends_on) == ("todos", "")
        assert "clase" not in row.proposed


def test_a_suggested_row_is_classified_too(operator_user, script, filt, cls):
    """REQ-206: la fila sugerida (no firme) también pasa por la clasificación y sigue siendo
    sugerencia."""
    script_rows(script)
    filt.when(POST_FRAG, "duda", "duda")
    cls.when(POST_FRAG, answer("posterior"))

    run = run_with(operator_user, pliego(*ALL_CLAUSES))

    row = by_text(run)[POST_TEXT]
    assert (row.state, row.applicability) == ("sugerido", "posterior")


def test_a_proposal_without_formal_rows_makes_no_classification_request(
        operator_user, script, filt, cls):
    """REQ-206: sin filas formales o económicas no hay pedido de clasificación ni la cuenta en la
    propuesta."""
    run = run_with(operator_user, pliego())

    assert cls.requests == []
    assert "classification" not in run.counts
    assert "clasificacion" not in run.counts["model_requests_by_pass"]


# --- La pasada no cambia nada más -----------------------------------------------------------


class _NoClassifier:
    """La propuesta sin la pasada: no pide nada y no clasifica ninguna fila."""

    def __init__(self, run):
        self.steps = []
        self.stats = {"requests": 0}

    def classify(self, rows):
        return classification.Result({}, [], [], {"rows": 0, "by_class": {}, "requests": 0,
                                                  "failed_requests": 0, "split_batches": 0,
                                                  "steps": 0})


def snapshot(run):
    """Todo lo que la propuesta guarda de sus requisitos, menos la clase."""
    rows = []
    for req in m.Requirement.objects.filter(version=run.version).order_by("number"):
        proposed = {k: v for k, v in req.proposed.items() if k != "clase"}
        for quote in proposed.get("quotes", ()):
            quote.pop("segment", None)  # el id del tramo cambia de un procedimiento a otro
        rows.append((
            req.number, req.category, tuple(req.items), req.origin, req.state, req.doubt_reason,
            tuple(req.passes), json.dumps(proposed, sort_keys=True),
            [(q.order, q.segment_id and q.segment.key, q.char_start, q.char_end, q.text, q.scope)
             for q in req.quotes.order_by("order")],
            [(c.consequence_type, c.origin) for c in req.consequences.order_by("pk")],
        ))
    discarded = sorted((d.text, d.reason, d.order) for d in m.DiscardedRow.objects.filter(run=run))
    pending = sorted((p.segment.key, p.reason) for p in m.PendingItem.objects.filter(
        version=run.version))
    return rows, discarded, pending


def test_the_list_and_numbering_are_the_same_with_and_without_the_pass(
        operator_user, script, filt, cls, monkeypatch):
    """REQ-206: sobre el mismo pliego inventado, la propuesta con la pasada tiene los mismos
    requisitos, en el mismo orden y numeración, con las mismas citas, estados, dudas, pasadas,
    consecuencias, descartes y pendientes que sin la pasada (la medición de la matriz no puede
    bajar); solo cambia la clase."""
    script_rows(script, option_for={OPTION_FRAG: "descuento"})
    filt.when(ADMIN_FRAG, discard("ejecucion_contrato", ADMIN_TEXT), "no")
    filt.when(POST_FRAG, "duda", "duda")
    cls.when(COND_FRAG, answer("condicional", COND_ON))
    cls.when(POST_FRAG, answer("posterior"))
    pdf = pliego(*ALL_CLAUSES, OPTION_TEXT)

    with_pass = run_with(operator_user, pdf)
    monkeypatch.setattr(proposal_run.classification, "Classifier", _NoClassifier)
    without_pass = run_with(operator_user, pdf)

    rows_with, rows_without = snapshot(with_pass), snapshot(without_pass)
    assert len(rows_with[0]) == len(rows_without[0]) >= 5
    assert rows_with == rows_without
    classes = {r.applicability for r in m.Requirement.objects.filter(version=with_pass.version)}
    assert classes == {"todos", "condicional", "posterior"}
    assert {r.applicability for r in m.Requirement.objects.filter(version=without_pass.version)} \
        == {"todos"}
    assert with_pass.counts["requirements"] == without_pass.counts["requirements"]
    assert not m.RunStep.objects.filter(run=without_pass, pass_name="clasificacion").exists()
    assert m.RunStep.objects.filter(run=with_pass, pass_name="clasificacion").exists()


# --- Registro de auditoría (P6) --------------------------------------------------------------


def test_each_request_is_recorded_with_everything_that_explains_it(operator_user, script, filt, cls):
    """REQ-206 (P6): el pedido queda como `RunStep` de la pasada `clasificacion`, con la instrucción, su
    versión y su huella, el pedido completo (modelo, temperatura, esquema, lo que leyó), la salida cruda
    y lo interpretado por fila; y la propuesta registra la versión, la huella y los parámetros."""
    script_rows(script)
    cls.when(POST_FRAG, answer("posterior", "", "Después de adjudicar."))

    run = run_with(operator_user, pliego(*ALL_CLAUSES))

    [step] = class_steps(run)
    instruction = extraction.load_instruction("clasificacion")
    assert step.parsed["instruccion"] == {
        "nombre": "clasificacion", "version": "matriz-clasificacion-v1",
        "sha256": instruction.sha256}
    request = step.request
    assert request["messages"][0]["content"] == instruction.text
    assert TODOS_FRAG in request["messages"][1]["content"]
    assert request["max_tokens"] == 2048
    assert list(request["response_format"]["json_schema"]["schema"]["properties"]) == [
        "F1", "F2", "F3", "F4"]
    assert json.loads(step.raw_output)["F3"] == answer("posterior", "", "Después de adjudicar.")
    assert step.parsed["finish_reason"] == "stop"
    assert step.parsed["filas"]["F3"] == {
        "segmento": step.parsed["filas"]["F3"]["segmento"], "valida": True,
        **answer("posterior", "", "Después de adjudicar."),
        "resultado": {"clase": "posterior", "depende_de": "", "origen": "modelo"}}
    assert step.timings["seconds"] >= 0 and step.batch == 1 and step.retry_of is None
    assert len(step.segment_keys) == 4
    assert run.prompt_versions["clasificacion"] == "matriz-clasificacion-v1"
    assert run.prompt_versions["huellas"]["clasificacion"] == instruction.sha256
    assert run.parameters["classification_batch_rows"] == 10
    assert run.parameters["classification_max_output_tokens"] == 2048
    assert "clasificacion" in run.parameters["passes"]
    assert run.counts["model_requests_by_pass"]["clasificacion"] == 1


# --- El esquema y el mensaje --------------------------------------------------------------------


def _rows(*specs):
    rows = []
    for number, (text, heading, option) in enumerate(specs, start=1):
        unit = SimpleNamespace(heading=heading,
                               segment=SimpleNamespace(key=f"sec-{number}", pk=number))
        rows.append(classification.Row(unit, SimpleNamespace(option=option), text))
    return rows


def test_the_schema_has_one_property_per_alias_in_the_order_of_the_instruction():
    """REQ-206: un objeto con una propiedad por alias; cada una con `motivo`, `depende_de` y `clase`,
    en ese orden, sin propiedades de más, con las cuatro clases y el tope del motivo."""
    schema = classification.build_schema(["F1", "F2"])

    assert list(schema["properties"]) == ["F1", "F2"] and schema["required"] == ["F1", "F2"]
    assert schema["additionalProperties"] is False
    item_schema = schema["properties"]["F2"]
    assert list(item_schema["properties"]) == ["motivo", "depende_de", "clase"]
    assert item_schema["required"] == ["motivo", "depende_de", "clase"]
    assert item_schema["additionalProperties"] is False
    assert item_schema["properties"]["clase"]["enum"] == [
        "todos", "condicional", "posterior", "administracion"]
    assert item_schema["properties"]["motivo"]["maxLength"] == 200


def test_the_message_for_two_rows_is_the_one_the_instruction_describes():
    """REQ-206: por cada requisito, entre su alias y su cierre: la cita, el encabezado de su punto (si
    lo tiene) y la opción (si la extracción la marcó)."""
    rows = _rows(("El oferente deberá cotizar por renglón.", "", ""),
                 ("Quien use la opción deberá detallarla.", "Garantías", "descuento"))
    aliased = [("F1", rows[0]), ("F2", rows[1])]

    messages = classification.build_messages("INSTRUCCIÓN", aliased)

    assert messages == [
        {"role": "system", "content": "INSTRUCCIÓN"},
        {"role": "user", "content": (
            "Requisitos de la matriz:\n\n"
            "[F1]\nCita:\nEl oferente deberá cotizar por renglón.\n[/F1]\n\n"
            "[F2]\nCita:\nQuien use la opción deberá detallarla.\nEncabezado: Garantías\n"
            "Opción: descuento\n[/F2]\n\n"
            "Devolvé un objeto JSON con una propiedad por cada alias: F1, F2.")}]


def test_private_use_characters_are_not_shown_to_the_model():
    """REQ-206: la cita que ve el modelo no lleva los caracteres de área privada (viñetas del PDF)."""
    [row] = _rows((" El oferente deberá firmar.", "", ""))

    assert "" not in classification.render_block("F1", row)


# --- La regla del código, sin el pliego -------------------------------------------------------


def _interpret(text, response, option=""):
    [row] = _rows((text, "", option))
    return classification.interpret(row, response and classification.shape(response))


def test_the_interpretation_rules():
    """REQ-206: `depende_de` se descarta en las clases que no son condicionales; el condicional con
    condición literal la guarda; sin respuesta, `todos`; sin respuesta y con opción, `condicional`."""
    text = "Si el oferente es extranjero, debe presentar el poder."
    assert _interpret(text, answer("posterior", "Si el oferente es extranjero")).depends_on == ""
    done = _interpret(text, answer("condicional", "Si el oferente es extranjero"))
    assert (done.applicability, done.depends_on, done.origin) == (
        "condicional", "Si el oferente es extranjero", "modelo")
    none = _interpret(text, None)
    assert (none.applicability, none.origin) == ("todos", "por_defecto")
    forced = _interpret(text, None, option="otra")
    assert (forced.applicability, forced.origin) == ("condicional", "opcion")


@pytest.mark.parametrize("raw", [
    "texto", [], {"motivo": "a", "depende_de": "", "clase": "todos", "extra": 1},
    {"motivo": "a", "clase": "todos"}, {"motivo": 1, "depende_de": "", "clase": "todos"},
    {"motivo": "a", "depende_de": "", "clase": "Todos"}])
def test_an_answer_with_another_shape_is_invalid(raw):
    """REQ-206: la respuesta de una fila tiene exactamente `motivo`, `depende_de` y `clase` como texto,
    con una de las cuatro clases."""
    with pytest.raises(classification.InvalidItem):
        classification.shape(raw)


def test_the_instruction_of_the_request_is_the_version_of_the_settings(settings):
    """REQ-206: la instrucción que se manda es la versión de `MATRIX_PROMPT_VERSIONS["clasificacion"]`,
    sin el bloque común de definiciones."""
    instruction = extraction.load_instruction("clasificacion")

    assert instruction.version == settings.MATRIX_PROMPT_VERSIONS["clasificacion"]
    assert instruction.version == "matriz-clasificacion-v1" and instruction.definitions == ()


def test_an_empty_object_leaves_every_row_todos_with_the_missing_row_anomaly(
        operator_user, script, filt, cls):
    """REQ-206: un objeto vacío (el modelo no devolvió ninguna fila) deja todas las filas `todos`, cada
    una con la anomalía de la fila que falta."""
    script_rows(script)
    cls.raw(["{}"])

    run = run_with(operator_user, pliego(*ALL_CLAUSES))

    rows = formal_rows(run)
    assert len(rows) == 4 and {r.applicability for r in rows} == {"todos"}
    assert all(r.proposed["clase"]["anomalias"] == ["clasificacion_fila_sin_propiedad"]
               for r in rows)


@pytest.mark.parametrize("clase,frag,text", [("posterior", POST_FRAG, POST_TEXT),
                                             ("administracion", ADMIN_FRAG, ADMIN_TEXT)])
def test_an_invalid_shape_never_applies_the_class_it_carries(
        operator_user, script, filt, cls, clase, frag, text):
    """REQ-206 (P3, H-2): una respuesta con clase `posterior` o `administracion` pero de forma inválida
    (una propiedad de más) no aplica esa clase: la fila queda `todos`, con su anomalía, y lo que dijo el
    modelo queda en la salida cruda del pedido."""
    script_rows(script)
    cls.when(frag, {"motivo": "x", "depende_de": "", "clase": clase, "extra": 1})

    run = run_with(operator_user, pliego(*ALL_CLAUSES))

    row = by_text(run)[text]
    assert (row.applicability, row.depends_on) == ("todos", "")
    record = row.proposed["clase"]
    assert record["origen"] == "por_defecto"
    assert record["anomalias"] == ["clasificacion_salida_invalida"]
    assert "modelo" not in record
    [step] = class_steps(run)
    assert any(v.get("clase") == clase and v.get("extra") == 1
               for v in json.loads(step.raw_output).values())
    assert step.parsed["filas"][next(a for a, q in cls.requests[0][0].items() if frag in q)][
        "valida"] is False


@pytest.mark.parametrize("failure", [True, "input_too_long"])
def test_a_failed_request_keeps_the_option_rule_and_the_rest_todos(
        operator_user, script, filt, cls, failure):
    """REQ-206 (H-2): con el servicio caído o la entrada demasiado larga, todas las filas del lote quedan
    `todos` con la anomalía del pedido, salvo la que trae `opcion`, que queda `condicional` por regla; la
    propuesta termina bien."""
    script_rows(script, option_for={OPTION_FRAG: "descuento"})
    cls.failing = failure

    run = run_with(operator_user, pliego(*ALL_CLAUSES, OPTION_TEXT))

    rows = by_text(run)
    assert len(rows) == 5
    for text, row in rows.items():
        expected = ("condicional", "") if text == OPTION_TEXT else ("todos", "")
        assert (row.applicability, row.depends_on) == expected
        assert "clasificacion_servicio" in row.proposed["clase"]["anomalias"]
    assert rows[OPTION_TEXT].proposed["clase"]["origen"] == "opcion"
    [step] = class_steps(run)
    assert [a["type"] for a in step.anomalies] == ["clasificacion_servicio"]
    assert step.anomalies[0]["reason"] == ("input_too_long" if failure == "input_too_long"
                                           else "timeout")
