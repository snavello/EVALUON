"""Clase de cada requisito de la matriz: a quién y cuándo le exige algo (REQ-206; plan 028,
«REQ-206 · Clase del requisito» y «Registro de auditoría»; ADR-0088; principios P3 y P6).

El modelo propone; una persona de la Comisión valida la clase una vez por pliego (T-389). Las cuatro
clases (`Requirement.applicability`):

- `todos`: rige para todos los oferentes y todas las ofertas (por omisión).
- `condicional`: rige solo para la oferta que está en una situación o usa una opción; su condición
  es `depends_on`, un tramo literal de la cita.
- `posterior`: lo que el adjudicatario cumple después de la adjudicación.
- `administracion`: lo que hace o debe el organismo contratante.

**Qué filas.** Las formales y económicas que quedan en la matriz después del filtro y de la
cadena externa (firmes y sugeridas), con su cita, el encabezado de su punto y la `opcion` que dio la
extracción. Las filas técnicas, las que entran por circular, por agregado manual o devueltas no pasan
por acá: quedan `todos`. Las filas que el filtro descartó no son requisitos y no se tocan.

**Un pedido por lote** de `MATRIX_CLASSIFICATION_BATCH_ROWS` filas, temperatura 0, salida
estructurada con una propiedad por alias (`F1`, `F2`…) y, en cada una, `motivo`, `depende_de` y `clase`
en ese orden (el modelo escribe en el orden del esquema: ADR-0055, el veredicto va al final). Cada
pedido queda en `tenders_run_step` apenas vuelve (pasada `clasificacion`, con la versión y la huella de
la instrucción, P6).

**Lo que decide el código, no el modelo** (`interpret`):

- Una fila con `opcion` de la extracción es `condicional` por regla, diga lo que diga la salida.
- `depende_de` se acepta solo si es un tramo literal de la cita de la fila; si no, queda vacío y se
  anota la anomalía. En una clase que no es `condicional`, `depende_de` queda vacío.
- Una clase `condicional` sin `opcion` y sin `depende_de` literal queda `todos`: un requisito
  condicional sin su condición no sirve para decidir «no aplica» y `todos` lo sigue evaluando
  (una clase equivocada «posterior» o «administracion» lo dejaría sin evaluar con ninguna oferta).
- Salida inválida, fila que el modelo no devolvió o pedido que no responde: `todos`, con su anomalía.
  La propuesta de la matriz no falla por eso.

Esta pasada no cambia nada más de la propuesta: no agrega, quita ni reordena requisitos ni toca sus
citas. Quien guarda la versión (`run._save`) copia la clase en `Requirement.applicability` y
`depends_on` y deja en `Requirement.proposed["clase"]` lo que la explica, con el motivo.
"""

import json
import time
from dataclasses import dataclass, field

from django.conf import settings

from evaluon.ai import AIServiceError, generation
from evaluon.tenders.models import Applicability, PassName, RunStep
from evaluon.tenders.proposal import extraction, quotes

INSTRUCTION = "clasificacion"

TODOS = Applicability.TODOS.value
CONDICIONAL = Applicability.CONDICIONAL.value
CLASSES = tuple(Applicability.values)

# Tope del motivo: el de la instrucción y el del esquema (`tests/test_instrucciones_largo.py`).
MOTIVE_MAX_CHARS = 200

# De dónde salió la clase guardada.
FROM_MODEL = "modelo"
FROM_OPTION = "opcion"        # fila con `opcion` de la extracción: condicional por regla
FROM_DEFAULT = "por_defecto"  # el modelo no dio una clase que sirva: `todos`

ANOMALY_CUT = "clasificacion_salida_cortada"
ANOMALY_INVALID = "clasificacion_salida_invalida"
ANOMALY_MISSING_ALIAS = "clasificacion_fila_sin_propiedad"
ANOMALY_REPEATED_ALIAS = "clasificacion_fila_repetida"
ANOMALY_SERVICE = "clasificacion_servicio"
ANOMALY_NOT_LITERAL = "clasificacion_depende_de_no_literal"
ANOMALY_NO_CONDITION = "clasificacion_condicional_sin_condicion"
ANOMALY_OPTION_RULE = "clasificacion_opcion_condicional_por_regla"

# Clave con la que `_no_repeats` marca los alias que el modelo repitió en el objeto.
_REPEATED = "__repetidos__"


class InvalidItem(ValueError):
    """La salida de una fila no tiene la forma del esquema."""


def _no_repeats(pairs):
    """Lee un objeto JSON sin perder los alias repetidos (`json` se queda con el último): los deja
    marcados en `_REPEATED`."""
    result, repeated = {}, []
    for key, value in pairs:
        if key in result:
            repeated.append(key)
        result[key] = value
    if repeated:
        result[_REPEATED] = repeated
    return result


# --- Esquema, forma de la salida y pedido ---------------------------------------------------------


def build_schema(aliases):
    """Esquema de la salida: una propiedad obligatoria por alias; en cada una, `motivo`,
    `depende_de` y `clase`, en ese orden (la instrucción `matriz-clasificacion-v1` y su esqueleto)."""
    item = {
        "type": "object",
        "properties": {
            "motivo": {"type": "string", "maxLength": MOTIVE_MAX_CHARS},
            "depende_de": {"type": "string",
                           "description": "Tramo de la cita que pone la condición"},
            "clase": {"type": "string", "enum": list(CLASSES)},
        },
        "required": ["motivo", "depende_de", "clase"],
        "additionalProperties": False,
    }
    return {
        "type": "object",
        "properties": {alias: item for alias in aliases},
        "required": list(aliases),
        "additionalProperties": False,
    }


def example_schema():
    """El esquema de un pedido de dos filas (`tests/test_instrucciones_largo.py` lo toma de acá)."""
    return build_schema(["F1", "F2"])


def shape(raw):
    """La respuesta de una fila con la forma comprobada. Lanza `InvalidItem`."""
    if not isinstance(raw, dict) or set(raw) != {"motivo", "depende_de", "clase"}:
        raise InvalidItem("no es un objeto con motivo, depende_de y clase")
    if not all(isinstance(raw[key], str) for key in ("motivo", "depende_de", "clase")):
        raise InvalidItem("motivo, depende_de y clase tienen que ser texto")
    if raw["clase"] not in CLASSES:
        raise InvalidItem(f"clase desconocida: {raw['clase']!r}")
    return {"motivo": raw["motivo"], "depende_de": raw["depende_de"], "clase": raw["clase"]}


@dataclass
class Row:
    """Una fila de la matriz que se clasifica: su unidad, el `Found` de la extracción y el texto de su
    cita (el que se guarda como cita del requisito)."""

    unit: object
    found: object
    text: str

    @property
    def option(self):
        return getattr(self.found, "option", "") or ""

    @property
    def heading(self):
        return getattr(self.unit, "heading", "") or ""

    @property
    def segment(self):
        return self.unit.segment


def render_block(alias, row):
    """La fila tal como la ve el modelo: alias, cita, encabezado de su punto (si lo tiene) y la opción
    de la que es condición (si la extracción la marcó), como dice la instrucción. La cita va sin los
    caracteres de área privada (`quotes.visible`), como en la extracción."""
    return "\n".join([
        f"[{alias}]",
        "Cita:",
        quotes.visible(row.text),
        *([f"Encabezado: {row.heading}"] if row.heading else []),
        *([f"Opción: {row.option}"] if row.option else []),
        f"[/{alias}]",
    ])


def build_messages(prompt, aliased):
    blocks = "\n\n".join(render_block(alias, row) for alias, row in aliased)
    names = ", ".join(alias for alias, _ in aliased)
    user = (
        "Requisitos de la matriz:\n\n"
        f"{blocks}\n\n"
        f"Devolvé un objeto JSON con una propiedad por cada alias: {names}."
    )
    return [{"role": "system", "content": prompt}, {"role": "user", "content": user}]


# --- Lo que decide el código ----------------------------------------------------------------------


@dataclass
class Classified:
    """La clase de una fila y todo lo que la explica (P6). `model` es lo que respondió el modelo
    (`None` si no respondió algo válido); `step`, el pedido que la produjo."""

    applicability: str = TODOS
    depends_on: str = ""
    motive: str = ""
    origin: str = FROM_DEFAULT
    model: dict | None = None
    step: object = None
    anomalies: list = field(default_factory=list)

    @property
    def record(self):
        """Lo que queda en `Requirement.proposed["clase"]`: la clase, su condición, el motivo del
        modelo, de dónde salió, lo que el modelo había respondido y el pedido."""
        data = {"applicability": self.applicability, "depends_on": self.depends_on,
                "motivo": self.motive, "origen": self.origin,
                "paso": self.step.pk if self.step is not None else None}
        if self.model is not None:
            data["modelo"] = {"clase": self.model["clase"], "depende_de": self.model["depende_de"]}
        if self.anomalies:
            data["anomalias"] = [a["type"] for a in self.anomalies]
        return data


def literal_span(text, quote):
    """El tramo de `text` (la cita de la fila) que es `quote` letra por letra, o `None`. El tramo que
    se guarda es el recorte de la cita, no el que escribió el modelo."""
    if not quote or not quote.strip():
        return None
    span = quotes.locate(text, quote, ignore_private=True)
    return None if span is None else text[span[0]:span[1]]


def interpret(row, answer):
    """El `Classified` de una fila según su respuesta validada (`None` si no hubo una que sirva). Es la
    regla del módulo: la opción manda, `depende_de` solo si es literal, un condicional sin condición es
    `todos`."""
    result = Classified(model=answer)
    wrote = answer["depende_de"] if answer is not None else ""
    literal = literal_span(row.text, wrote)
    if answer is not None:
        result.motive = answer["motivo"]
        if wrote.strip() and literal is None:
            result.anomalies.append({"type": ANOMALY_NOT_LITERAL, "depende_de": wrote})
    if row.option:
        # Decisión del responsable (T-285, «Requisito de la forma elegida»): la fila que la extracción
        # marcó como condición de una opción es condicional, la diga o no la salida.
        result.applicability, result.origin = CONDICIONAL, FROM_OPTION
        result.depends_on = literal or ""
        if answer is not None and answer["clase"] != CONDICIONAL:
            result.anomalies.append({"type": ANOMALY_OPTION_RULE, "opcion": row.option,
                                     "clase_del_modelo": answer["clase"]})
        return result
    if answer is None:
        return result
    result.origin = FROM_MODEL
    if answer["clase"] == CONDICIONAL:
        if literal is None:
            # Sin su condición literal no sirve para decidir «no aplica»: `todos` lo sigue evaluando.
            result.applicability, result.origin = TODOS, FROM_DEFAULT
            if not wrote.strip():
                result.anomalies.append({"type": ANOMALY_NO_CONDITION})
        else:
            result.applicability, result.depends_on = CONDICIONAL, literal
        return result
    result.applicability = answer["clase"]
    return result


# --- La pasada -----------------------------------------------------------------------------------


@dataclass
class Result:
    classified: dict  # `{id(found): Classified}`
    steps: list
    anomalies: list
    stats: dict


class Classifier:
    """Hace los pedidos de la clasificación de una propuesta (`MatrixRun`) y guarda cada uno en
    `tenders_run_step`."""

    def __init__(self, run):
        self.run = run
        self.instruction = extraction.load_instruction(INSTRUCTION)
        self.steps = []
        self.stats = {"requests": 0, "failed_requests": 0, "split_batches": 0, "rows": 0}
        self._batch = 0

    def _record(self, result, *, parsed, anomalies, retry_of, seconds, keys):
        self._batch += 1
        step = RunStep.objects.create(
            run=self.run, pass_name=PassName.CLASIFICACION, batch=self._batch, segment_keys=keys,
            request=result["request"], raw_output=result["content"],
            parsed=extraction.with_instruction(parsed, self.instruction),
            anomalies=anomalies, retry_of=retry_of,
            timings={"seconds": round(seconds, 3),
                     "prompt_tokens": result["prompt_tokens"],
                     "completion_tokens": result["completion_tokens"]},
        )
        self.steps.append(step)
        return step

    def ask(self, rows, retry_of=None):
        """Un pedido con `rows` (o dos, si la salida se corta). Devuelve, por fila y en orden, su
        `Classified`."""
        aliased = [(f"F{n}", row) for n, row in enumerate(rows, start=1)]
        keys = [row.segment.key for row in rows]
        messages = build_messages(self.instruction.text, aliased)
        schema = build_schema([alias for alias, _ in aliased])
        max_tokens = settings.MATRIX_CLASSIFICATION_MAX_OUTPUT_TOKENS
        started = time.monotonic()
        try:
            output = generation.generate_batch(messages, schema, max_tokens=max_tokens)
        except AIServiceError as error:
            # Una falla técnica no pierde la fila ni detiene la propuesta: el pedido queda registrado
            # y las filas quedan `todos`.
            self.stats["failed_requests"] += 1
            anomaly = {"type": ANOMALY_SERVICE, "reason": error.reason, "service": error.service,
                       "message": str(error)}
            step = self._record(
                {"request": generation.build_batch_request(messages, schema, max_tokens),
                 "content": "", "prompt_tokens": None, "completion_tokens": None},
                parsed=None, retry_of=retry_of, seconds=time.monotonic() - started, keys=keys,
                anomalies=[anomaly])
            return [self._default(row, step, [dict(anomaly)]) for row in rows]
        seconds = time.monotonic() - started
        result = {"request": output.request, "content": output.content,
                  "prompt_tokens": output.prompt_tokens,
                  "completion_tokens": output.completion_tokens}
        self.stats["requests"] += 1

        if output.finish_reason == "length" and len(rows) > 1:
            step = self._record(result, parsed=None, retry_of=retry_of, seconds=seconds,
                                keys=keys, anomalies=[{"type": ANOMALY_CUT, "filas": len(rows)}])
            self.stats["split_batches"] += 1
            middle = len(rows) // 2
            return self.ask(rows[:middle], retry_of=step) + self.ask(rows[middle:], retry_of=step)

        anomalies, data, not_json = [], {}, False
        try:
            data = json.loads(output.content, object_pairs_hook=_no_repeats)
            if not isinstance(data, dict):
                raise ValueError("no es un objeto")
        except ValueError as error:
            anomalies.append({"type": ANOMALY_INVALID, "detail": f"no es JSON: {error}",
                              "finish_reason": output.finish_reason})
            data, not_json = {}, True
        repeated_ids = set(data.pop(_REPEATED, ()))
        classified, parsed = [], {}
        for alias, row in aliased:
            answer, problem = None, None
            if alias in repeated_ids:
                problem = {"type": ANOMALY_REPEATED_ALIAS, "alias": alias}
            elif alias not in data:
                # Si la salida entera no es JSON, la anomalía ya está en el pedido: la fila la lleva
                # aparte, sin repetirla.
                problem = {"type": ANOMALY_INVALID if not_json else ANOMALY_MISSING_ALIAS,
                           "alias": alias}
            else:
                try:
                    answer = shape(data[alias])
                except InvalidItem as error:
                    problem = {"type": ANOMALY_INVALID, "alias": alias, "detail": str(error)}
            if problem is not None:
                problem["segment"] = row.segment.pk
                if not not_json:
                    anomalies.append(problem)
            one = interpret(row, answer)
            if problem is not None:
                one.anomalies.insert(0, problem)
            for note in one.anomalies:
                anomalies.append({**note, "alias": alias, "segment": row.segment.pk})
            parsed[alias] = {"segmento": row.segment.pk, "valida": answer is not None,
                             **(answer or {}),
                             "resultado": {"clase": one.applicability,
                                           "depende_de": one.depends_on, "origen": one.origin}}
            classified.append(one)
        step = self._record(result, retry_of=retry_of, seconds=seconds, keys=keys,
                            anomalies=anomalies,
                            parsed={"filas": parsed, "finish_reason": output.finish_reason})
        for one in classified:
            one.step = step
        return classified

    def _default(self, row, step, anomalies):
        """Una fila sin respuesta del modelo: `todos` (o `condicional` si trae opción), con el pedido y
        la anomalía."""
        one = interpret(row, None)
        one.step = step
        one.anomalies.extend(anomalies)
        return one

    def classify(self, rows):
        """Clasifica `rows` (`[Row]`, en el orden del pliego) de a `MATRIX_CLASSIFICATION_BATCH_ROWS`.
        Devuelve el `Result`, con la clase de cada fila por `id(row.found)`."""
        size = max(settings.MATRIX_CLASSIFICATION_BATCH_ROWS, 1)
        found = {}
        for at in range(0, len(rows), size):
            batch = rows[at:at + size]
            for row, one in zip(batch, self.ask(batch)):
                found[id(row.found)] = one
        self.stats["rows"] = len(rows)
        self.stats["by_class"] = {value: sum(1 for c in found.values() if c.applicability == value)
                                  for value in CLASSES}
        self.stats["steps"] = len(self.steps)
        return Result(classified=found, steps=self.steps,
                      anomalies=[a for step in self.steps for a in step.anomalies],
                      stats=self.stats)
