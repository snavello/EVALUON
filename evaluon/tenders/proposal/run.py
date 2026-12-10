"""Orden de las pasadas de una propuesta de matriz y creación de la versión borrador
(REQ-024, REQ-025, REQ-028, REQ-030; plan 003, "Propuesta de la matriz"; ADR-0019).

`propose(run, user=…, channel=…)` corre el proceso único (`PASSES`) sobre
los documentos base que la propuesta registró al pedirse (`run.documents`: cada uno con
su lectura) y deja una versión borrador de la matriz. Lo llama el manejador del pedido
`propose_matrix` (`services.matrix.run_propose_matrix`) y, después, la medición. Desde el
2026-10-04 (REQ-030 enmendado) hay un solo proceso, el más completo; no hay niveles ni
segunda extracción, y la propuesta registra el proceso y la versión de cada instrucción.

Pasadas, en orden:

1. **Disposición por regla.** Sin pasar por el modelo: un tramo `titulo` queda descartado
   ("título"); `pagina` y `no_ubicado` quedan pendientes; todo tramo de una sección técnica
   queda `tecnico` (el encabezado de un renglón también; los demás títulos, descartados).
2. **Extracción** (`extraction.py`) de los tramos restantes: requisitos formales o
   económicos, marca técnica, o motivo de descarte; con reintento único.
3. **Completitud** (`completeness.py`; solo formales y económicos): revisa cada tramo con
   requisitos y cada tramo que el modelo descartó teniendo marcadores de obligación
   ("deberá", "mín.", "no se aceptarán", …): suma los que faltan. Un descartado con marcadores queda pendiente solo si la completitud no dio
   resultado.
3 bis. **Unión de las filas del mismo asunto** (`joining.py`; T-258, REQ-101): le pregunta al
   modelo, por cada par de filas seguidas de un tramo y por cada nota de una tabla con la fila de
   su punto, si son el mismo requisito; une solo si responde que sí. La nota unida queda como una
   cita más de la fila (alcance `repetida`).
4. **Unificación** (`dedup.py`; solo formales y económicos): por regla, junta las filas
   que repiten la misma condición; queda la primera en el orden del pliego, con las citas
   de las otras como citas `repetida`.
4 bis. **Filtro de precisión** (`filter.py`; REQ-033, REQ-035; `FILTER_ENABLED`): dos
   preguntas al modelo por cada fila formal o económica que propuso; cada fila queda firme
   (requisito `propuesto`), sugerencia (requisito `sugerido` con su motivo de duda) o
   descartada (`tenders_discarded_row`), según la tabla de destinos del plan. Ante la duda
   o una falla, la fila se queda.
4 bis bis. **Clase del requisito** (`classification.py`; T-388, REQ-206; ADR-0088): después del filtro
   y de la cadena externa, el modelo propone a quién y cuándo le exige algo cada fila formal o
   económica que quedó en la matriz (`todos`, `condicional`, `posterior`, `administracion`); la
   clase y la condición se guardan en `Requirement.applicability` y `depends_on`, y en
   `proposed["clase"]` con su motivo. No cambia ninguna otra cosa de la propuesta.
4 ter. **Respaldo normativo** (`norm_support.py`; REQ-036; `NORM_SUPPORT_ENABLED`): para cada
   sugerencia, busca en la normativa de la fecha de autorización si el régimen exige esa
   condición; la cita queda como respaldo (`tenders_norm_support`). Solo inserta respaldos: no
   cambia el estado de ninguna fila, y sin respaldo la sugerencia queda igual.
5. **Filas técnicas** (`technical.py`): una por renglón, por regla, después de la
   completitud. Los tramos de secciones técnicas no pasan por el modelo y no llegan a la
   completitud.

**Etapa externa** (`external.py`; T-291, REQ-122 y REQ-123; plan 016, «Paso 3»): con el uso
externo encendido y la matriz en `externo`, el modelo externo lee el pliego completo y reemplaza
las pasadas 2 a 4 bis (extracción, completitud, unión, unificación y filtro) con el mismo
contrato; la disposición según el modelo, las tablas pendientes, las guardas del filtro, el
respaldo, las filas técnicas, las circulares, las consecuencias y el guardado son los de siempre.
Si no puede terminar, la propuesta sigue por la cadena local con la anomalía
`externo_no_disponible`. La propuesta guarda la clave `externo` en `models`, `parameters`,
`prompt_versions` y `counts`. Con el uso externo apagado, nada de esto corre.

Cada requisito formal o económico guarda en `passes` las pasadas que lo encontraron, y en
`proposed["opcion"]` la opción que el oferente puede no usar de la que es condición, si la extracción
la nombró (T-258; la usa la evaluación).

**Una fila por unidad de sentido** (T-234, REQ-101; ADR-0054): la cita de un requisito es la
oración completa y las oraciones cortas contiguas del mismo asunto, ampliada por código a
partir del fragmento que señaló el modelo (`quotes.locate_unit`); dos fragmentos de la misma
unidad son una fila. Si la unidad pasa del largo de una cita queda el fragmento del modelo con
la marca `cita_amplia` para revisión. Un tramo que no se entiende solo viaja al modelo con el
encabezado de su punto (`Unit.heading`).

**Consecuencias** (`consequences.py`; T-080), la última pasada: para cada
requisito, ya numerado como lo va a quedar en la versión, sugiere hasta tres consecuencias
con su fundamento del pliego o de la norma, o la deja "no determinada". Las crea `_save`
junto con los requisitos, en la misma transacción.

**Circulares y respuestas** (`circulars.py`; T-083), después de las filas técnicas y antes de
las consecuencias, si el procedimiento tiene alguna: por fecha, cada tramo cambia, aclara o
suprime una cita de un requisito, o agrega un requisito (origen `circular`). Los documentos
usados quedan en `run.counts["circulars"]` y en el hecho de auditoría; los efectos, en
`tenders_requirement_source`. Un requisito formal o económico suprimido queda `quitado`, visible
y con la cita de la circular. Los requisitos nuevos se numeran después de las filas técnicas y
también reciben consecuencias.

**Disposición de cada tramo.** Todo tramo queda con una disposición (`tenders_disposition`):
`requisitos`, `tecnico`, `descartado` o `pendiente`. Un tramo con requisitos y además citado
por una fila técnica queda `requisitos`. Un tramo que el modelo descartó y cuelga de un
renglón entra igual en la fila de su renglón (ante la duda, de más): queda `tecnico`, con
la anomalía registrada y el motivo del modelo en el pedido (`tenders_run_step.parsed`).

**Pendientes** (`tenders_pending_item`): los de la lectura (`pagina_ilegible`,
`pagina_dudosa`, `tabla`, `no_ubicado`) y los de la propuesta (`sin_disposicion`,
`marcadores`, `renglon_sin_especificaciones`). Uno por tramo: el de la lectura gana, y
después el de la propuesta.

**Qué se guarda y cuándo.** Cada pedido al modelo se guarda apenas vuelve, fuera de la
transacción final, así que queda aunque la propuesta falle. La versión borrador, sus
requisitos, citas, pendientes y disposiciones, el resultado de la propuesta y el hecho
`matrix_proposal` se crean en una sola transacción: nunca queda una matriz a medias
(ADR-0018). Si algo falla, queda el hecho `matrix_proposal` con resultado `failed` y el
motivo, y el error se vuelve a lanzar para que la cola deje el pedido `failed`.

Los requisitos formales y económicos van primero, en el orden del pliego; después los
técnicos, por renglón. Cada requisito formal o económico tiene una cita: el fragmento
literal, o el tramo entero con la marca `cita_amplia`. Cada requisito técnico tiene una
cita por tramo, con su alcance (`propia` o `general`). El texto de toda cita es igual al
recorte del texto canónico de la lectura.
"""

import re
import time
import unicodedata
from collections import Counter
from dataclasses import dataclass, field

from django.conf import settings
from django.db import transaction
from django.db.models import Max

from evaluon.audit import services as audit
from evaluon.audit.models import Channel, EventType, Outcome
from evaluon.tenders.models import (
    Applicability,
    Consequence,
    ConsequenceOrigin,
    DiscardedRow,
    Disposition,
    DispositionOutcome,
    DispositionSource,
    DocumentKind,
    DoubtReason,
    MatrixVersion,
    NormSupport,
    PassName,
    PendingItem,
    PendingReason,
    Reading,
    Requirement,
    RequirementClass,
    RequirementOrigin,
    RequirementQuote,
    RequirementSource,
    RequirementState,
    SegmentType,
    SourceEffect,
    VersionStatus,
)
from evaluon.tenders.proposal import (
    circulars,
    carryover,
    classification,
    completeness,
    consequences,
    dedup,
    external,
    extraction,
    joining,
    norm_citations,
    norm_support,
    quotes,
    sentences,
    technical,
)
from evaluon.tenders.proposal import filter as row_filter
from evaluon.tenders.proposal.extraction import Found
from evaluon.tenders.segmenting import RULES_VERSION
from evaluon.tenders.services.procedures import _snapshot, regime_for

# Pasadas del proceso único, en orden (plan 003, "Pasadas"; REQ-030 enmendado).
PASSES = ("reglas", "extraccion", "completitud", "union_oraciones", "unificacion", "filtro",
          "clasificacion", "filas_tecnicas", "consecuencias")

# Marcadores de obligación (plan 003, "Pasadas"); se comparan sin tildes ni mayúsculas.
OBLIGATION_MARKERS = (
    "deberá",
    "deberán",
    "será requisito",
    "mín.",
    "máx.",
    "no se aceptarán",
    "bajo apercibimiento",
    # Condiciones dichas como efecto (T-093); sin tildes también valen los plurales.
    "se considerará",
    "se entenderá",
    "quedará",
)

ANOMALY_DISCARDED_IN_ITEM = "descartado_en_renglon"
ANOMALY_TECHNICAL_WITHOUT_ITEMS = "secciones_tecnicas_sin_renglones"

# Orden de prioridad de los motivos de un pendiente: gana el de la lectura.
_READING_PENDING = (
    PendingReason.PAGINA_ILEGIBLE.value,
    PendingReason.PAGINA_DUDOSA.value,
    PendingReason.TABLA.value,
    PendingReason.NO_UBICADO.value,
)


def _fold(text):
    """Minúsculas y sin tildes."""
    decomposed = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


_FOLDED_MARKERS = tuple(_fold(marker) for marker in OBLIGATION_MARKERS)


# T-240 (H-7): un documento técnico anexo (manual, plano, croquis, especificaciones) no aporta
# requisitos formales: sus tramos van a las filas técnicas por renglón, como manda la regla técnica.
_TECHNICAL_ANNEX = re.compile(
    r"\b(?:manual(?:es)?|planos?|croquis|especificaciones tecnicas|memoria descriptiva)\b")


def is_technical_annex(document):
    """Si el documento base es un anexo técnico: de tipo `especificaciones`, o un `anexo` cuyo
    título o archivo nombra un manual, un plano, un croquis o unas especificaciones técnicas.
    El pliego no lo es nunca (sus secciones técnicas las marca `section_class`)."""
    if document.kind == DocumentKind.ESPECIFICACIONES:
        return True
    if document.kind != DocumentKind.ANEXO:
        return False
    named = _fold(f"{document.title} {document.file_name}").replace("_", " ")
    return bool(_TECHNICAL_ANNEX.search(named))


def has_obligation_markers(text):
    """Si el texto tiene algún marcador de obligación."""
    folded = _fold(text)
    return any(marker in folded for marker in _FOLDED_MARKERS)


@dataclass
class Decision:
    """Qué pasó con un tramo: su disposición y lo que hace falta para armar la matriz."""

    outcome: str
    discard_reason: str = ""
    source: str = DispositionSource.REGLA.value
    step: object = None
    pending_reason: str = ""
    found: list = field(default_factory=list)
    marks: list = field(default_factory=list)


def rule_decision(segment, is_item_header):
    """La disposición de un tramo que no pasa por el modelo, o `None` si debe pasar.
    `is_item_header` dice si el tramo es el encabezado de un renglón."""
    kind = segment.segment_type
    if kind in (SegmentType.PAGINA, SegmentType.NO_UBICADO):
        return Decision(DispositionOutcome.PENDIENTE.value)
    if segment.section_class == RequirementClass.TECNICO:
        if kind == SegmentType.TITULO and not is_item_header:
            return Decision(DispositionOutcome.DESCARTADO.value, "titulo")
        return Decision(DispositionOutcome.TECNICO.value)
    if kind == SegmentType.TITULO:
        return Decision(DispositionOutcome.DESCARTADO.value, "titulo")
    return None


def model_decision(unit, outcome, anomalies, technical_annex=False):
    """La disposición de un tramo según lo que el modelo devolvió (`extraction.Outcome`).
    Un descartado con marcadores de obligación queda descartado: la completitud lo revisa.
    Con `technical_annex` (el tramo es de un documento técnico anexo, T-240), un tramo con
    requisitos queda `tecnico`: va a las filas técnicas, no a la matriz formal."""
    segment = unit.segment
    base = {"source": DispositionSource.MODELO.value, "step": outcome.step}
    if not outcome.valid:
        return Decision(DispositionOutcome.PENDIENTE.value,
                        pending_reason=PendingReason.SIN_DISPOSICION.value, **base)
    if outcome.found and technical_annex:
        return Decision(DispositionOutcome.TECNICO.value, marks=list(outcome.technical), **base)
    if outcome.found:
        return Decision(DispositionOutcome.REQUISITOS.value, found=outcome.found,
                        marks=list(outcome.technical), **base)
    if outcome.technical:
        return Decision(DispositionOutcome.TECNICO.value, marks=list(outcome.technical),
                        **base)
    if segment.items:
        anomalies.append({"type": ANOMALY_DISCARDED_IN_ITEM, "segment": segment.pk,
                          "key": segment.key, "motivo": outcome.discard})
        return Decision(DispositionOutcome.TECNICO.value, **base)
    return Decision(DispositionOutcome.DESCARTADO.value,
                    discard_reason=outcome.discard, **base)


# --- Carga de lo que la propuesta usa ------------------------------------------------------


@dataclass
class Loaded:
    """Los documentos base de la propuesta con sus lecturas y tramos."""

    readings: dict
    units: list
    items: list
    reading_of: dict
    header_pks: set


def load(run):
    """Lee de la base las lecturas que la propuesta registró (`run.documents`) y arma las
    unidades en el orden del pliego."""
    readings, units, reading_of = {}, [], {}
    keyed = []
    position = 0
    for entry in run.documents:
        reading = Reading.objects.select_related("document").get(pk=entry["reading"])
        readings[reading.pk] = reading
        by_key = {}
        segments = list(reading.segments.order_by("order"))
        for segment in segments:
            segment.reading = reading
            by_key[segment.key] = segment
        for segment in segments:
            position += 1
            units.append(extraction.Unit(segment, reading.document.title, position,
                                         heading=sentences.heading_of(segment, by_key.get)))
            reading_of[segment.pk] = reading
        keyed.append((reading, by_key))
    items = technical.reading_items(keyed)
    header_pks = {segment.pk for _, segment in items if segment is not None}
    return Loaded(readings=readings, units=units, items=items, reading_of=reading_of,
                  header_pks=header_pks)


# --- Propuesta -----------------------------------------------------------------------------


def _models():
    return {
        "generation_batch": {
            "model": settings.GENERATION_BATCH_MODEL,
            "file": settings.GENERATION_BATCH_MODEL_FILE,
            "sha256": settings.GENERATION_BATCH_MODEL_SHA256,
            "mmproj_file": settings.GENERATION_BATCH_MMPROJ_FILE,
            "mmproj_sha256": settings.GENERATION_BATCH_MMPROJ_SHA256,
            "engine_build": settings.GENERATION_ENGINE_BUILD,
            "context_tokens": settings.GENERATION_BATCH_CONTEXT_TOKENS,
        },
        "embeddings": {
            "model": settings.EMBEDDINGS_MODEL,
            "file": settings.EMBEDDINGS_MODEL_FILE,
            "sha256": settings.EMBEDDINGS_MODEL_SHA256,
        },
        "reranker": {
            "model": settings.RERANKER_MODEL,
            "file": settings.RERANKER_MODEL_FILE,
            "sha256": settings.RERANKER_MODEL_SHA256,
        },
    }


def _parameters(run, with_circulars=False):
    passes = [name for name in PASSES if name != "filtro" or settings.FILTER_ENABLED]
    if with_circulars:
        passes.insert(passes.index("consecuencias"), "circulares")
    return {
        "process": settings.MATRIX_PROCESS,
        "passes": passes,
        "circular_candidates": settings.MATRIX_CIRCULAR_CANDIDATES,
        "temperature": settings.GENERATION_TEMPERATURE,
        "seed": settings.GENERATION_SEED,
        "thinking": settings.GENERATION_THINKING,
        # El razonamiento propio del modelo por paso, su tope y su espera extra (T-253, P6).
        "reasoning": dict(settings.GENERATION_BATCH_REASONING),
        "reasoning_budget_tokens": dict(settings.GENERATION_BATCH_REASONING_BUDGET_TOKENS),
        "reasoning_extra_timeout_seconds": settings.GENERATION_BATCH_REASONING_EXTRA_TIMEOUT_SECONDS,
        "batch_input_tokens": settings.MATRIX_BATCH_INPUT_TOKENS,
        "max_output_tokens": settings.MATRIX_MAX_OUTPUT_TOKENS,
        "segment_max_chars": settings.SEGMENT_MAX_CHARS,
        "generation_batch_url": settings.GENERATION_BATCH_URL,
        "generation_batch_timeout_seconds": settings.GENERATION_BATCH_TIMEOUT_SECONDS,
        "rules_version": RULES_VERSION,
        "obligation_markers": list(OBLIGATION_MARKERS),
        "dedup_min_similarity": dedup.MIN_SIMILARITY,
        "dedup_containment": dedup.USE_CONTAINMENT,
        "dedup_rule_version": dedup.RULE_VERSION,
        "filter_enabled": settings.FILTER_ENABLED,
        "filter_batch_rows": settings.FILTER_BATCH_ROWS,
        "filter_motives": list(settings.FILTER_MOTIVES),
        "filter_rule_version": row_filter.RULE_VERSION,
        "suggestions_enabled": settings.SUGGESTIONS_ENABLED,
        "doubt_motives": list(settings.DOUBT_MOTIVES),
        "norm_support_enabled": settings.NORM_SUPPORT_ENABLED,
        "norm_support_min_score": settings.NORM_SUPPORT_MIN_SCORE,
        "norm_support_max_units": settings.NORM_SUPPORT_MAX_UNITS,
        "norm_support_query_max_chars": settings.NORM_SUPPORT_QUERY_MAX_CHARS,
        "classification_batch_rows": settings.MATRIX_CLASSIFICATION_BATCH_ROWS,
        "classification_max_output_tokens": settings.MATRIX_CLASSIFICATION_MAX_OUTPUT_TOKENS,
    }


def _begin(run, with_circulars=False):
    """Fija fecha, régimen, versión de la normativa, modelos, parámetros e instrucciones
    de la propuesta, en una misma instantánea (P6, P8)."""
    run.authorization_date = run.procedure.authorization_date
    with _snapshot():
        run.corpus_version = audit.current_corpus_version()
        run.regime = regime_for(run.authorization_date)
    run.models = _models()
    run.parameters = _parameters(run, with_circulars)
    run.process = settings.MATRIX_PROCESS
    names = (["extraccion", "completitud", joining.INSTRUCTION]
             + (["filtro"] if settings.FILTER_ENABLED else [])
             + [classification.INSTRUCTION]
             + (["circulares"] if with_circulars else [])
             + (["circulares_cambios"]
                if with_circulars and settings.CIRCULAR_EXTRACTION_ENABLED else [])
             + ["consecuencias"])
    run.prompt_versions = extraction.instruction_registry(names)
    run.save(update_fields=["process", "authorization_date", "corpus_version", "regime",
                            "models",
                            "parameters", "prompt_versions"])


def _pending_reason(segment, decision):
    """El motivo del pendiente de un tramo, o `None` si no tiene: el de la lectura gana
    sobre el de la propuesta."""
    if segment.review_reason in _READING_PENDING:
        return segment.review_reason
    if decision.outcome == DispositionOutcome.PENDIENTE.value:
        return decision.pending_reason or segment.review_reason or None
    return None


def _wide_or_span(segment, found):
    """Posiciones absolutas (inicio, fin) de la cita de un requisito ubicado: el
    fragmento, o el tramo entero si es una cita amplia."""
    if found.flag == quotes.WIDE:
        start, end = quotes.whole(segment)
    else:
        start, end = quotes.absolute(segment, found.span)
    return start, end


def _quote_flag(found):
    """La marca de la cita de un requisito: `cita_amplia` si se citó el tramo entero o si la
    unidad de sentido pasó del largo de una cita y quedó el fragmento del modelo (revisar)."""
    return found.flag or (quotes.WIDE if found.too_long else "")


def _check_quote(reading, start, end, text):
    if reading.canonical_text[start:end] != text:
        raise RuntimeError(
            "La cita no es igual al recorte del texto canónico de la lectura "
            f"({start}:{end}): no se guardó la matriz."
        )


def _quote_record(segment, start, end, text, scope="", flag=""):
    return {"segment": segment.pk, "key": segment.key, "char_start": start,
            "char_end": end, "text": text, "scope": scope, "flag": flag}


def propose(run, *, user, channel=Channel.COMMAND, use_external=None, measurement=None):
    """Corre las pasadas del proceso único y deja la versión borrador. Devuelve la
    `MatrixVersion`. Ver el módulo.

    Etapa externa (T-291; plan 016, «Paso 3»): con el uso externo encendido y la matriz en
    `externo` (`external.enabled()`), el modelo externo reemplaza la extracción, la completitud,
    la unión, la unificación y el filtro; si no puede terminar, sigue la cadena local y queda la
    anomalía `externo_no_disponible`. `use_external` lo fuerza (`False`: siempre local, como la
    mitad local de la medición). `measurement` es la medición del libro de pedidos externos (reuso
    por huella y freno de la etapa)."""
    clock = time.monotonic()
    timings = {}
    anomalies = []
    workers = []
    try:
        # 1. Disposición por regla.
        started = time.monotonic()
        loaded = load(run)
        dated = circulars.load(run, len(loaded.units))
        _begin(run, with_circulars=bool(dated.documents))
        for document in dated.missing:
            anomalies.append({"type": circulars.ANOMALY_NO_READING,
                              "document": document.pk, "title": document.title})
        decisions, to_model = {}, []
        for unit in loaded.units:
            decision = rule_decision(unit.segment, unit.segment.pk in loaded.header_pks)
            if decision is None:
                to_model.append(unit)
            else:
                decisions[unit.segment.pk] = decision
        timings["reglas"] = round(time.monotonic() - started, 3)

        # 2 a 3 quater. Extracción, completitud, unión, unificación y filtro: la etapa externa
        # (T-291) o, si está apagada o no pudo terminar, la cadena local.
        numbers = [number for number, _ in loaded.items]
        chain, external_counts = None, None
        if external.enabled() if use_external is None else use_external:
            chain, external_counts = _external_chain(
                run, loaded, to_model, decisions, numbers, anomalies, timings, workers,
                measurement=measurement, user=user, channel=channel)
        if chain is None:
            chain = _local_chain(run, loaded, to_model, decisions, numbers, anomalies, timings,
                                 workers)
        decisions, requests, stats, completion_stats, unification, filtered = chain

        # 3 quater bis. Clase de cada requisito formal o económico que quedó en la matriz (T-388).
        started = time.monotonic()
        classified = None
        class_rows = [classification.Row(unit, found, _found_text(unit.segment, found))
                      for unit, found in _body(loaded, decisions)]
        if class_rows:
            classifier = classification.Classifier(run)
            workers.append(classifier)
            classified = classifier.classify(class_rows)
            anomalies.extend(classified.anomalies)
            requests[PassName.CLASIFICACION.value] = classifier.stats["requests"]
            timings["clasificacion"] = round(time.monotonic() - started, 3)

        # 3 quinquies. Respaldo normativo de cada sugerencia (solo inserta respaldos).
        supported = None
        if filtered is not None and settings.NORM_SUPPORT_ENABLED:
            suggestions_found = filtered.of(row_filter.SUGERENCIA)
            if suggestions_found:
                started = time.monotonic()
                supporter = norm_support.Supporter(run)
                workers.append(supporter)
                supported = supporter.support(suggestions_found)
                anomalies.extend(supported.anomalies)
                requests[PassName.RESPALDO_NORMATIVO.value] = supporter.stats["requests"]
                timings["respaldo_normativo"] = round(time.monotonic() - started, 3)
                _record_support_pass(run)

        # 4. Filas técnicas.
        started = time.monotonic()
        contributions = []
        for unit in loaded.units:
            decision = decisions[unit.segment.pk]
            segment = unit.segment
            hangs_pending = (
                decision.outcome == DispositionOutcome.PENDIENTE.value
                and bool(segment.items)
                and (
                    decision.pending_reason == PendingReason.SIN_DISPOSICION.value
                    or (segment.segment_type == SegmentType.NO_UBICADO
                        and segment.pk in loaded.header_pks)
                )
            )
            if (
                decision.outcome == DispositionOutcome.TECNICO.value
                or (decision.outcome == DispositionOutcome.REQUISITOS.value
                    and decision.marks)
                or hangs_pending
            ):
                contributions.append(technical.Contribution(unit, tuple(decision.marks)))
        rows = technical.build_rows(loaded.items, contributions, anomalies)
        if not loaded.items and any(
            unit.segment.section_class == RequirementClass.TECNICO for unit in loaded.units
        ):
            anomalies.append({"type": ANOMALY_TECHNICAL_WITHOUT_ITEMS,
                              "detail": "hay secciones técnicas y ningún renglón "
                                        "reconocido: una sola fila técnica sin renglón"})
        timings["filas_tecnicas"] = round(time.monotonic() - started, 3)

        # 4 bis. Circulares y respuestas a consultas, por fecha.
        body = [(unit, found, _found_text(unit.segment, found))
                for unit, found in _body(loaded, decisions)]
        circular_result = None
        if dated.documents:
            started = time.monotonic()
            processor = circulars.Processor(run)
            workers.append(processor)
            candidates = circulars.build_candidates(loaded, body, rows)
            circular_result = processor.process(dated, candidates)
            anomalies.extend(circular_result.anomalies)
            requests[PassName.CIRCULARES.value] = circular_result.stats["requests"]
            timings["circulares"] = round(time.monotonic() - started, 3)

        # 5. Consecuencias de cada requisito, numerados como van a quedar en la versión.
        started = time.monotonic()
        subjects = consequences.build_subjects(loaded, body, rows)
        if circular_result is not None:
            circulars.apply_to_subjects(subjects, candidates)
            subjects += circular_result.subjects(
                len(subjects) + 1, {u.segment.pk: u for d in dated.documents
                                    for u in d.units})
        suggester = consequences.Suggester(run, loaded)
        workers.append(suggester)
        suggestions = suggester.suggest(subjects)
        anomalies.extend(suggestions.anomalies)
        requests[PassName.CONSECUENCIAS.value] = suggestions.stats["requests"]
        timings["consecuencias"] = round(time.monotonic() - started, 3)

        # Guardado: todo o nada.
        started = time.monotonic()
        with transaction.atomic():
            version = _save(run, loaded, decisions, rows, stats, requests, completion_stats,
                            anomalies, timings, clock, user, channel, started, suggestions,
                            dated, circular_result, unification, filtered, supported,
                            external_counts, classified)
    except Exception as error:
        _record_failure(run, user, channel, error, workers, timings, clock)
        raise
    return version


def _local_chain(run, loaded, to_model, decisions, numbers, anomalies, timings, workers):
    """La cadena local: extracción, disposición según el modelo, completitud, tablas pendientes,
    unión, unificación y filtro. Devuelve `(decisions, requests, stats, completion_stats,
    unification, filtered)`."""
    # 2. Extracción.
    started = time.monotonic()
    extractor = extraction.Extractor(run, numbers)
    workers.append(extractor)
    result = extractor.extract(to_model)
    timings["extraccion"] = round(time.monotonic() - started, 3)
    anomalies.extend(result.anomalies)
    outcomes = result.outcomes
    requests = {PassName.EXTRACCION.value: result.stats["requests"]}
    stats = [result.stats]

    # 3. Disposición según el modelo.
    by_pk = {unit.segment.pk: unit for unit in loaded.units}
    for pk, outcome in outcomes.items():
        decisions[pk] = model_decision(
            by_pk[pk], outcome, anomalies,
            technical_annex=is_technical_annex(loaded.reading_of[pk].document))

    # 3 bis. Completitud.
    started = time.monotonic()
    completer = completeness.Completer(run)
    workers.append(completer)
    candidates = completeness_candidates(loaded, decisions)
    if candidates:
        completion = completer.complete(candidates)
        apply_completeness(decisions, completion)
        anomalies.extend(completion.anomalies)
    completion_stats = {key: completer.stats[key] for key in
                        ("segments", "added", "invalid")}
    requests[PassName.COMPLETITUD.value] = completer.stats["requests"]
    timings["completitud"] = round(time.monotonic() - started, 3)

    keep_tables_pending(loaded, decisions)

    # 3 bis bis. Unión de las filas del mismo asunto (T-258): pares de filas seguidas de un
    # tramo y notas de tabla; se une solo si el modelo dice que son un requisito.
    started = time.monotonic()
    joiner = joining.Joiner(run)
    workers.append(joiner)
    joined = joiner.join(loaded.units, decisions)
    anomalies.extend(joined.anomalies)
    if joined.stats["requests"] or joined.stats["failed_requests"]:
        requests[PassName.UNIFICACION.value] = joined.stats["requests"]
    timings["union_oraciones"] = round(time.monotonic() - started, 3)

    # 3 ter. Unificación de las filas que repiten la misma condición.
    started = time.monotonic()
    unification = unify_decisions(run, loaded, decisions)
    unification.attached = joined.attached
    workers.append(unification)
    timings["unificacion"] = round(time.monotonic() - started, 3)

    # 3 quater. Filtro de precisión: firme, sugerencia o descartada.
    filtered = None
    if settings.FILTER_ENABLED:
        started = time.monotonic()
        row_pass = row_filter.Filter(run)
        workers.append(row_pass)
        filtered = filter_decisions(row_pass, loaded, decisions, unification)
        anomalies.extend(filtered.anomalies)
        requests[PassName.FILTRO.value] = row_pass.stats["requests_a"]
        requests[PassName.FILTRO_2.value] = row_pass.stats["requests_b"]
        timings["filtro"] = round(time.monotonic() - started, 3)
    return decisions, requests, stats, completion_stats, unification, filtered


def external_candidates(loaded, decisions):
    """Los tramos donde la completitud externa puede sumar filas, en el orden del pliego: los que
    el modelo decidió con requisitos o descartó (no los técnicos, los pendientes ni los que
    decide una regla), con todas sus filas."""
    candidates = []
    for unit in loaded.units:
        decision = decisions[unit.segment.pk]
        if (decision.source == DispositionSource.MODELO.value
                and decision.outcome in (DispositionOutcome.REQUISITOS.value,
                                         DispositionOutcome.DESCARTADO.value)):
            candidates.append(completeness.Candidate(unit, list(decision.found)))
    return candidates


def _external_chain(run, loaded, to_model, decisions, numbers, anomalies, timings, workers, *,
                    measurement, user, channel):
    """La etapa externa (T-291): extracción y completitud y filtro con el modelo externo, con las
    mismas reglas de código que la cadena local (disposición según el modelo, tablas pendientes,
    guardas del filtro). Devuelve `(cadena, cuentas de la clave externo)`; la cadena es `None` si
    la etapa no pudo terminar (bloqueo, falla, tope o etapa frenada): entonces nada de lo externo
    se aplicó, quedan las anomalías y la propuesta sigue por la cadena local. Deja la clave
    `externo` en `models`, `parameters` y `prompt_versions` de la propuesta (P6)."""
    started = time.monotonic()
    stage = external.Stage(run, loaded, numbers, measurement=measurement, user=user,
                           channel=channel)
    workers.append(stage)
    trial = dict(decisions)
    found_anomalies = []
    try:
        extracted = stage.extract(to_model)
        by_pk = {unit.segment.pk: unit for unit in loaded.units}
        for pk, outcome in extracted.outcomes.items():
            trial[pk] = model_decision(
                by_pk[pk], outcome, found_anomalies,
                technical_annex=is_technical_annex(loaded.reading_of[pk].document))
        rows = [(row.unit, row.found)
                for row in row_filter.candidates(_body(loaded, trial))]
        completion, row_pass = stage.complete_and_filter(external_candidates(loaded, trial),
                                                         rows)
    except external.Unavailable as failure:
        anomalies.extend(failure.anomalies)
        record = stage.record(False)
        _record_external(run, record)
        timings["externo"] = round(time.monotonic() - started, 3)
        return None, record["counts"]
    anomalies.extend(extracted.anomalies + found_anomalies + stage.anomalies)
    apply_completeness(trial, completion)
    anomalies.extend(completion.anomalies)
    keep_tables_pending(loaded, trial)
    filtered = None
    if settings.FILTER_ENABLED:
        filtered = filter_decisions(row_pass, loaded, trial, None)
        anomalies.extend(filtered.anomalies)
    record = stage.record(True)
    _record_external(run, record)
    timings["externo"] = round(time.monotonic() - started, 3)
    requests = {external.STAGE_EXTRACTION: extracted.stats["requests"],
                external.STAGE_COMPLETION: 1}
    completion_stats = {key: completion.stats[key] for key in ("segments", "added", "invalid")}
    return (trial, requests, [extracted.stats], completion_stats, None, filtered), \
        record["counts"]


def _record_external(run, record):
    """La clave `externo` de la propuesta en `models`, `parameters` y `prompt_versions` (plan
    016, «Modelo de datos»); la de `counts` la escribe `_save`."""
    run.models = {**run.models, "externo": record["models"]}
    run.parameters = {**run.parameters, "externo": record["parameters"]}
    run.prompt_versions = {**run.prompt_versions, "externo": record["prompt_versions"]}
    run.save(update_fields=["models", "parameters", "prompt_versions"])


def _record_support_pass(run):
    """Anota en la propuesta que corrió el respaldo normativo y con qué instrucciones (P6).
    Solo si corrió: sin sugerencias no hay consulta y no hay nada que registrar."""
    passes = list(run.parameters["passes"])
    if "respaldo_normativo" not in passes:
        passes.insert(passes.index("filtro") + 1, "respaldo_normativo")
    run.parameters = {**run.parameters, "passes": passes}
    registry = extraction.instruction_registry(["respaldo"])
    run.prompt_versions = {**run.prompt_versions,
                           "respaldo": registry["respaldo"],
                           "huellas": {**run.prompt_versions.get("huellas", {}),
                                       **registry["huellas"]}}
    run.save(update_fields=["parameters", "prompt_versions"])


def completeness_candidates(loaded, decisions):
    """Los tramos para la completitud, en el orden del pliego: los que el modelo dejó con
    requisitos, y los que descartó teniendo marcadores de obligación. Solo pasan por acá
    tramos que ya pasaron por el modelo, así que nunca los de una sección técnica."""
    candidates = []
    for unit in loaded.units:
        decision = decisions[unit.segment.pk]
        if decision.source != DispositionSource.MODELO.value:
            continue
        if decision.outcome == DispositionOutcome.REQUISITOS.value and decision.found:
            candidates.append(completeness.Candidate(unit, list(decision.found)))
        elif (decision.outcome == DispositionOutcome.DESCARTADO.value
              and has_obligation_markers(unit.segment.text)):
            candidates.append(completeness.Candidate(unit, []))
    return candidates


def unify_decisions(run, loaded, decisions):
    """Junta las filas formales y económicas que repiten la misma condición (`dedup.py`):
    quita de la disposición de su tramo las filas unidas y deja el pedido de la pasada en
    `tenders_run_step`. Devuelve el `dedup.Result`."""
    result = dedup.unify(_body(loaded, decisions))
    gone = {id(found) for group in result.merged for found in
            (row.found for row in group.repeated)}
    for unit in loaded.units:
        decision = decisions[unit.segment.pk]
        if any(id(found) in gone for found in decision.found):
            decision.found = [f for f in decision.found if id(f) not in gone]
    result.steps = [dedup.record(run, result)]
    return result


# Los motivos del filtro que la disposición de un tramo no tiene (`DiscardReason`): se
# registran con el más cercano. El motivo exacto queda en la fila descartada. La consecuencia
# y los motivos que sumó el ADR-0054 (T-250) sí están en `DiscardReason`: se registran tal
# cual (antes la consecuencia se registraba como obligación del organismo).
_DISPOSITION_REASON = {"derecho_posterior": "obligacion_organismo"}


def extra_quotes(unification):
    """Las citas adicionales de cada fila, `{id(Found): [(unidad, Found)]}`: las de las filas que
    repiten su condición (`dedup.py`) y las notas de tabla que la unión le sumó (T-258,
    `joining.py`). Si la fila que recibió una nota quedó unida a otra por repetida, la nota pasa a
    la fila que queda."""
    if unification is None:
        return {}
    result = {key: list(value) for key, value in unification.repeated.items()}
    attached = getattr(unification, "attached", None) or {}
    kept_of = {id(row.found): group.kept.found
               for group in unification.merged for row in group.repeated}
    for key, notes in attached.items():
        target = id(kept_of[key]) if key in kept_of else key
        result.setdefault(target, []).extend(notes)
    return result


def filter_decisions(row_pass, loaded, decisions, unification):
    """Pasa por el filtro las filas formales y económicas (`filter.py`), quita de la
    disposición de su tramo las descartadas y deja la disposición `descartado` (origen
    `filtro`) en el tramo cuyas filas se descartaron todas. Devuelve el `filter.Result`."""
    body = _body(loaded, decisions)
    rows = row_filter.candidates(body, extra_quotes(unification))
    result = row_pass.filter_rows(rows)
    protect_offer_guarantee(loaded, decisions, result)
    gone = {id(v.row.found): v for v in result.of(row_filter.DESCARTADA)}
    for unit in loaded.units:
        decision = decisions[unit.segment.pk]
        mine = [v for f in decision.found if (v := gone.get(id(f))) is not None]
        if not mine:
            continue
        decision.found = [f for f in decision.found if id(f) not in gone]
        if decision.found:
            continue
        if decision.marks:
            # Sigue citado por una fila técnica: la disposición es la de ese camino.
            decision.outcome = DispositionOutcome.TECNICO.value
            continue
        reason = mine[0].reason
        decisions[unit.segment.pk] = Decision(
            DispositionOutcome.DESCARTADO.value,
            discard_reason=_DISPOSITION_REASON.get(reason, reason),
            source=DispositionSource.FILTRO.value, step=mine[0].step_a)
    return result


def protect_offer_guarantee(loaded, decisions, result):
    """Guarda en código (T-178, REQ-035, REQ-036): si el pliego nombra la garantía de la
    oferta y ninguna fila firme ni sugerencia cubre una de esas menciones (una fila cubre la
    mención si su cita toca la misma oración), la primera mención entra como sugerencia con
    la duda `duda`. Un pliego que solo la nombra para decir qué pasa si falta la da por
    supuesta; el modelo puede haber descartado esa oración o no haberla propuesto. Si una
    fila descartada toca la oración, esa fila es la que pasa a sugerencia; si no, entra la
    oración como fila nueva. La Comisión decide, con la cita de la norma como respaldo
    (REQ-036), consultada por la condición nombrada y no por la oración de la sanción. No se
    toca un tramo técnico, una tabla ni un título."""
    guarantee = row_filter.OFFER_GUARANTEE
    discarded = {id(v.row.found): v for v in result.verdicts
                 if v.destination == row_filter.DESCARTADA}
    first = None
    for unit in loaded.units:
        segment = unit.segment
        decision = decisions[segment.pk]
        for match in guarantee.finditer(segment.text):
            start, end = sentences.sentence_bounds(segment.text, match.start())
            if any(id(f) not in discarded and f.span[0] < end and f.span[1] > start
                   for f in decision.found):
                return
            skip = (segment.section_class == RequirementClass.TECNICO
                    or segment.segment_type in (SegmentType.TITULO, SegmentType.TABLA)
                    or decision.outcome not in (DispositionOutcome.DESCARTADO.value,
                                                DispositionOutcome.REQUISITOS.value,
                                                DispositionOutcome.TECNICO.value))
            if first is None and not skip:
                first = (unit, decision, match, start, end)
    if first is None:
        return
    unit, decision, match, start, end = first
    for found in decision.found:
        verdict = discarded.get(id(found))
        if verdict is not None and found.span[0] < end and found.span[1] > start:
            verdict.row.query = match.group(0)
            verdict.destination = row_filter.SUGERENCIA
            verdict.doubt_reason = "duda"
            verdict.reason = ""
            verdict.anomaly = row_filter.ANOMALY_OFFER_GUARANTEE
            return
    found = Found(RequirementClass.ECONOMICO.value, (start, end))
    found.passes = [PassName.FILTRO.value]
    if decision.outcome != DispositionOutcome.REQUISITOS.value:
        decisions[unit.segment.pk] = decision = Decision(
            DispositionOutcome.REQUISITOS.value, source=DispositionSource.REGLA.value,
            marks=list(decision.marks))
    decision.found.append(found)
    row = row_filter.Row(unit, found, max([v.row.order for v in result.verdicts], default=0) + 1,
                         query=match.group(0))
    result.verdicts.append(row_filter.Verdict(
        row, row_filter.SUGERENCIA, doubt_reason="duda",
        anomaly=row_filter.ANOMALY_OFFER_GUARANTEE))


def keep_tables_pending(loaded, decisions):
    """Un tramo `tabla` nunca queda descartado (T-093): si el modelo no propuso filas ni
    marca técnica, queda pendiente de revisión con el motivo `tabla`. Se aplica después
    de la completitud, que todavía puede encontrarle filas."""
    for unit in loaded.units:
        decision = decisions[unit.segment.pk]
        if (unit.segment.segment_type == SegmentType.TABLA
                and decision.outcome == DispositionOutcome.DESCARTADO.value):
            decisions[unit.segment.pk] = Decision(
                DispositionOutcome.PENDIENTE.value,
                pending_reason=PendingReason.TABLA.value,
                source=decision.source, step=decision.step)


def apply_completeness(decisions, completion):
    """Pasa a las disposiciones lo que dijo la completitud. Un descartado con marcadores
    en que no se encontró nada queda descartado; si la completitud no dio resultado, queda
    pendiente por los marcadores."""
    for pk, result in completion.results.items():
        decision = decisions[pk]
        discarded = decision.outcome == DispositionOutcome.DESCARTADO.value
        if not result.valid:
            if discarded:
                decisions[pk] = Decision(
                    DispositionOutcome.PENDIENTE.value,
                    pending_reason=PendingReason.MARCADORES.value,
                    source=DispositionSource.MODELO.value, step=decision.step)
            continue
        if result.found:
            decisions[pk] = Decision(
                DispositionOutcome.REQUISITOS.value, found=result.found,
                marks=list(decision.marks), source=DispositionSource.MODELO.value,
                step=result.step if discarded else decision.step)


def _requirement_sort_key(item):
    unit, found = item
    return (unit.position, found.span[0])


def _body(loaded, decisions):
    """Los requisitos formales y económicos como `[(unidad, Found)]`, en el orden del
    pliego."""
    body = []
    for unit in loaded.units:
        for found in decisions[unit.segment.pk].found:
            body.append((unit, found))
    body.sort(key=_requirement_sort_key)
    return body


def _found_text(segment, found):
    """El texto literal de la cita de un requisito: el fragmento, o el tramo entero."""
    if found.flag == quotes.WIDE:
        return segment.text
    return segment.text[found.span[0]:found.span[1]]


def _original_fields(source, circular_readings):
    """Dónde está el texto que la fuente reemplaza cuando no es la cita (anexo sin
    requisitos; T-113). La base no garantiza que el tramo sea de la lectura de las posiciones
    ni que sea del pliego: se comprueba acá, como toda cita."""
    original = getattr(source, "original", None)
    if original is None:
        return {}
    segment = original.segment
    reading = segment.reading
    if (reading.pk in circular_readings
            or not segment.char_start <= original.start < original.end <= len(reading.canonical_text)
            or original.start >= segment.char_end):
        raise RuntimeError(
            "El original de una fuente de circular no es un recorte de la lectura de un "
            f"documento del pliego ({segment.key} {original.start}:{original.end}): no se "
            "guardó la matriz.")
    return {"original_segment": segment, "original_char_start": original.start,
            "original_char_end": original.end}


def _save_circulars(version, dated, result, created, quote_of, by_class):
    """Crea las fuentes de las circulares (`tenders_requirement_source`), una por requisito
    alcanzado, y los requisitos que agregan. Un formal o económico que una circular suprime
    queda `quitado`, visible y con su cita."""
    circular_readings = {d.reading.pk for d in dated.documents}
    for source in result.sources:
        reading = dated.reading_of[source.segment.pk]
        _check_quote(reading, source.start, source.end, source.text)
        for target in source.candidate.targets:
            requirement = created[target.number]
            RequirementSource.objects.create(
                requirement=requirement, quote=quote_of[(target.number, target.order)],
                effect=source.effect, segment=source.segment, char_start=source.start,
                char_end=source.end, text=source.text, issued_on=source.issued_on,
                step=source.step, **_original_fields(source, circular_readings),
            )
            if (source.effect == SourceEffect.SUPRIME.value
                    and target.category != RequirementClass.TECNICO.value):
                requirement.state = RequirementState.QUITADO
                requirement.save(update_fields=["state"])
            elif (source.effect == SourceEffect.MODIFICA.value
                    and target.category != RequirementClass.TECNICO.value
                    and requirement.state == RequirementState.QUITADO):
                # Una circular posterior que lo modifica lo vuelve a poner vigente.
                # Una sugerencia quitada por una circular vuelve como sugerencia.
                requirement.state = (RequirementState.SUGERIDO if requirement.doubt_reason
                                     else RequirementState.PROPUESTO)
                requirement.save(update_fields=["state"])
    for new in result.new_requirements:
        reading = dated.reading_of[new.segment.pk]
        _check_quote(reading, new.start, new.end, new.text)
        flag = quotes.WIDE if new.wide else ""
        record = _quote_record(new.segment, new.start, new.end, new.text, flag=flag)
        requirement = created[new.number] = Requirement.objects.create(
            version=version, number=new.number,
            category=new.category, items=list(new.segment.items),
            origin=RequirementOrigin.CIRCULAR,
            state=(RequirementState.SUGERIDO if new.suggested else RequirementState.PROPUESTO),
            doubt_reason=DoubtReason.DUDA if new.suggested else "",
            proposed={"category": new.category, "items": list(new.segment.items),
                      "quotes": [record]},
            step=new.step, passes=[],
        )
        RequirementQuote.objects.create(
            requirement=requirement, order=1, segment=new.segment, char_start=new.start,
            char_end=new.end, text=new.text, scope="", quote_flag=flag,
        )
        by_class[new.category] += 1


def _repeated_quotes(loaded, segment, start, end, repeated):
    """Las citas de las filas que repiten una condición, `[(tramo, inicio, fin, texto)]`,
    cada una comprobada contra el texto canónico y sin la que coincide con la principal."""
    extra = []
    for other_unit, other in repeated:
        other_start, other_end = _wide_or_span(other_unit.segment, other)
        other_text = _found_text(other_unit.segment, other)
        _check_quote(loaded.reading_of[other_unit.segment.pk], other_start, other_end,
                     other_text)
        if (other_unit.segment.pk, other_start, other_end) != (segment.pk, start, end):
            extra.append((other_unit.segment, other_start, other_end, other_text))
    return extra


def _save_discarded(run, version, loaded, repeated, filtered):
    """Guarda las filas que el filtro descartó (`tenders_discarded_row`) con su cita, sus
    citas adicionales, el motivo, el indicio y las dos respuestas."""
    for verdict in filtered.of(row_filter.DESCARTADA):
        row = verdict.row
        segment = row.segment
        start, end = _wide_or_span(segment, row.found)
        _check_quote(loaded.reading_of[segment.pk], start, end, row.text)
        evidence = verdict.evidence
        # El indicio está dentro del tramo: se comprueba como toda cita.
        _check_quote(loaded.reading_of[segment.pk], evidence["char_start"],
                     evidence["char_end"], evidence["text"])
        extra = _repeated_quotes(loaded, segment, start, end, row.repeated)
        DiscardedRow.objects.create(
            run=run, version=version, order=row.order, segment=segment, char_start=start,
            char_end=end, text=row.text,
            extra_quotes=[{"segment": s.pk, "char_start": a, "char_end": b, "text": t}
                          for s, a, b, t in extra],
            category=row.found.category, items=list(segment.items), reason=verdict.reason,
            evidence_segment=segment, evidence_start=evidence["char_start"],
            evidence_end=evidence["char_end"], evidence_text=evidence["text"],
            vote_a=verdict.vote_a, vote_b=verdict.vote_b, step_a=verdict.step_a,
            step_b=verdict.step_b, source_pass=row.passes[0], passes=row.passes,
        )


def _save(run, loaded, decisions, rows, stats, requests, completion_stats, anomalies,
          timings, clock, user, channel, started, suggestions, dated=None,
          circular_result=None, unification=None, filtered=None, supported=None,
          external=None, classified=None):
    """Crea la versión borrador y todo lo que cuelga de ella, y deja el hecho
    `matrix_proposal`. Corre dentro de una transacción."""
    procedure = run.procedure
    number = (procedure.matrix_versions.aggregate(last=Max("number"))["last"] or 0) + 1
    version = MatrixVersion.objects.create(
        procedure=procedure, number=number, status=VersionStatus.DRAFT, process=run.process,
        run=run, created_by=user,
    )
    by_pk = {unit.segment.pk: unit for unit in loaded.units}

    # Disposiciones: una por tramo.
    Disposition.objects.bulk_create(
        Disposition(
            run=run, segment_id=unit.segment.pk, outcome=decisions[unit.segment.pk].outcome,
            discard_reason=decisions[unit.segment.pk].discard_reason,
            source=decisions[unit.segment.pk].source,
            step=decisions[unit.segment.pk].step,
        )
        for unit in loaded.units
    )
    if circular_result is not None:
        Disposition.objects.bulk_create(
            Disposition(run=run, segment_id=pk, outcome=verdict.outcome,
                        discard_reason=verdict.discard_reason, source=verdict.source,
                        step=verdict.step)
            for pk, verdict in circular_result.verdicts.items()
        )

    # Requisitos formales y económicos, en el orden del pliego.
    body = _body(loaded, decisions)
    repeated = extra_quotes(unification)
    suggested = ({id(v.row.found): v for v in filtered.of(row_filter.SUGERENCIA)}
                 if filtered is not None else {})
    created, quote_of = {}, {}
    counter = 0
    by_class = Counter()
    for unit, found in body:
        counter += 1
        segment = unit.segment
        reading = loaded.reading_of[segment.pk]
        start, end = _wide_or_span(segment, found)
        text = _found_text(segment, found)
        _check_quote(reading, start, end, text)
        record = _quote_record(segment, start, end, text, flag=_quote_flag(found))
        # Citas adicionales de las filas que repiten esta condición (REQ-025, REQ-033).
        extra = _repeated_quotes(loaded, segment, start, end, repeated.get(id(found), ()))
        # Una sugerencia (REQ-035) es un requisito en estado `sugerido` con su duda.
        suggestion = suggested.get(id(found))
        # La clase (T-388, REQ-206): `todos` si la pasada no corrió o no dio una que sirva.
        klass = classified.classified.get(id(found)) if classified is not None else None
        requirement = created[counter] = Requirement.objects.create(
            version=version, number=counter, category=found.category,
            items=list(segment.items), origin=RequirementOrigin.PROPUESTO,
            state=(RequirementState.SUGERIDO if suggestion is not None
                   else RequirementState.PROPUESTO),
            doubt_reason=suggestion.doubt_reason if suggestion is not None else "",
            doubt=suggestion.doubt if suggestion is not None else {},
            applicability=klass.applicability if klass is not None else Applicability.TODOS,
            depends_on=klass.depends_on if klass is not None else "",
            proposed={"category": found.category, "items": list(segment.items),
                      "quotes": [record] + [
                          _quote_record(s, a, b, t, scope="repetida")
                          for s, a, b, t in extra],
                      # La opción de la que la fila es condición (T-258; la usa la evaluación).
                      **({extraction.KEY_OPTION: found.option}
                         if getattr(found, "option", "") else {}),
                      # La clase propuesta con su motivo (T-388, REQ-206): lo que ve quien valida.
                      **({"clase": klass.record} if klass is not None else {})},
            step=found.step, passes=completeness.passes_of(found),
        )
        quote_of[(counter, 1)] = RequirementQuote.objects.create(
            requirement=requirement, order=1, segment=segment, char_start=start,
            char_end=end, text=text, scope="", quote_flag=_quote_flag(found),
        )
        for order, (s, a, b, t) in enumerate(extra, start=2):
            RequirementQuote.objects.create(
                requirement=requirement, order=order, segment=s, char_start=a,
                char_end=b, text=t, scope="repetida", quote_flag="",
            )
        for support in (supported.supports.get(id(found), ()) if supported else ()):
            NormSupport.objects.create(
                requirement=requirement, unit=support.unit, unit_label=support.unit_label,
                char_start=support.char_start, char_end=support.char_end, text=support.text,
                score=support.score, regime=_regime_label(run), step=support.step,
                corpus_version=run.corpus_version)
        by_class[found.category] += 1

    # Filas descartadas por el filtro: solo se guardan, no son requisitos (REQ-033).
    if filtered is not None:
        _save_discarded(run, version, loaded, repeated, filtered)

    # Filas técnicas, una por renglón.
    technical_rows = []
    for row in rows:
        counter += 1
        items = [row.number] if row.number is not None else []
        records = []
        for order, quote in enumerate(row.quotes, start=1):
            segment = quote.segment
            reading = loaded.reading_of[segment.pk]
            _check_quote(reading, segment.char_start, segment.char_end, segment.text)
            records.append((order, segment, quote.scope))
        requirement = created[counter] = Requirement.objects.create(
            version=version, number=counter, category=RequirementClass.TECNICO.value,
            items=items, origin=RequirementOrigin.PROPUESTO,
            state=RequirementState.PROPUESTO,
            proposed={"category": RequirementClass.TECNICO.value, "items": items,
                      "quotes": [_quote_record(segment, segment.char_start,
                                               segment.char_end, segment.text, scope)
                                 for _, segment, scope in records]},
            step=None, passes=[],
        )
        for made in RequirementQuote.objects.bulk_create(
            RequirementQuote(requirement=requirement, order=order, segment=segment,
                             char_start=segment.char_start, char_end=segment.char_end,
                             text=segment.text, scope=scope, quote_flag="")
            for order, segment, scope in records
        ):
            quote_of[(counter, made.order)] = made
        by_class[RequirementClass.TECNICO.value] += 1
        technical_rows.append({
            "item": row.number,
            "quotes": len(records),
            "own": sum(1 for _, _, scope in records if scope == "propia"),
            "general": sum(1 for _, _, scope in records if scope == "general"),
        })

    # Circulares y respuestas: lo que cambian, aclaran o suprimen, y lo que agregan.
    if circular_result is not None:
        _save_circulars(version, dated, circular_result, created, quote_of, by_class)

    # Consecuencias sugeridas: las de cada requisito, o "no determinada".
    Consequence.objects.bulk_create(
        Consequence(requirement=created[number], consequence_type=option.consequence_type,
                    grounds=option.grounds, origin=ConsequenceOrigin.SISTEMA.value,
                    step=option.step)
        for number, options in sorted(suggestions.options.items())
        for option in options
    )

    # Pendientes: uno por tramo.
    pending = {}
    for unit in loaded.units:
        reason = _pending_reason(unit.segment, decisions[unit.segment.pk])
        if reason:
            pending[unit.segment.pk] = reason
    if circular_result is not None:
        circular_units = {u.segment.pk: u for d in dated.documents for u in d.units}
        for pk, verdict in circular_result.verdicts.items():
            reason = _pending_reason(circular_units[pk].segment, verdict)
            if reason:
                pending[pk] = reason
        by_pk = {**by_pk, **circular_units}
    for row in rows:
        if row.pending is not None:
            pending.setdefault(row.pending.pk,
                               PendingReason.RENGLON_SIN_ESPECIFICACIONES.value)
    PendingItem.objects.bulk_create(
        PendingItem(version=version, segment_id=pk, reason=reason)
        for pk, reason in sorted(pending.items(), key=lambda kv: by_pk[kv[0]].position)
    )
    carried = (carryover.carry_over(version, created, anomalies, channel, user)
               if circular_result is not None else None)

    # Artículos que cada requisito cita de una norma (REQ-238, T-467): sin modelo.
    cited = norm_citations.fill_version(version, run.authorization_date, run.corpus_version)

    # Cuentas, tiempos y resultado de la propuesta.
    outcomes = Counter(d.outcome for d in decisions.values())
    discards = Counter(d.discard_reason for d in decisions.values()
                       if d.outcome == DispositionOutcome.DESCARTADO.value)
    wide = sum(1 for unit, found in body if found.flag == quotes.WIDE)
    counts = {
        "documents": len(loaded.readings),
        "segments": len(loaded.units),
        "segments_by_type": dict(Counter(u.segment.segment_type for u in loaded.units)),
        "segments_by_source": dict(Counter(d.source for d in decisions.values())),
        "dispositions": dict(outcomes),
        "discards_by_reason": dict(discards),
        "pending_by_reason": dict(Counter(pending.values())),
        "items": [number for number, _ in loaded.items],
        "requirements": sum(by_class.values()),
        "requirements_by_class": dict(by_class),
        "technical_rows": technical_rows,
        "model_requests": sum(requests.values()),
        "model_requests_by_pass": requests,
        "segments_retried": sum(s["segments_retried"] for s in stats),
        "quotes_retried": sum(s["quotes_retried"] for s in stats),
        "split_batches": sum(s["split_batches"] for s in stats),
        "wide_quotes": wide,
    }
    counts["consequences"] = {key: suggestions.stats[key] for key in (
        "requirements", "options", "undetermined", "invalid", "dropped_options",
        "retried", "split_batches", "norm_units", "requests")}
    if completion_stats is not None:
        counts["completeness"] = completion_stats
    if unification is not None:
        counts["unification"] = {
            "min_similarity": unification.threshold,
            "containment": unification.containment,
            "rows_before": len(unification.groups)
            + sum(len(g.repeated) for g in unification.groups),
            "rows_after": len(unification.groups),
            "merged": len(unification.pairs),
            "groups": len(unification.merged),
        }
    if filtered is not None:
        counts["filter"] = {key: filtered.stats[key] for key in (
            "rows", "firm", "suggestions", "discarded", "discarded_by_reason",
            "discarded_by_pass", "suggestions_by_reason", "suggestions_by_pass",
            "firm_by_failure", "requests_a", "requests_b", "split_batches",
            "failed_requests")}
    if classified is not None:
        counts["classification"] = {key: classified.stats[key] for key in (
            "rows", "by_class", "requests", "failed_requests", "split_batches", "steps")}
    if supported is not None:
        counts["norm_support"] = {key: supported.stats[key] for key in (
            "suggestions", "consulted", "with_support", "supports", "no_regime",
            "failed_retrieval", "failed_requests", "requests", "invalid", "no_units")}
    if carried is not None:
        counts["carried_over"] = carried
    counts["norm_citations"] = cited
    if external is not None:
        # La etapa externa (T-291): pedidos y gasto, por etapa (contrato de T-300).
        counts["externo"] = external
    if circular_result is not None:
        counts["circulars"] = {
            "documents": circulars.circular_record(dated),
            "not_read": circulars.missing_record(dated),
            "dispositions": dict(Counter(v.outcome
                                         for v in circular_result.verdicts.values())),
            **{key: circular_result.stats[key] for key in (
                "segments", "requests", "retried", "effects", "new_requirements",
                "no_effect", "pending", "wide_quotes", "dropped_effects")},
        }
    timings["guardado"] = round(time.monotonic() - started, 3)
    timings["total"] = round(time.monotonic() - clock, 3)
    run.counts = counts
    run.timings = timings
    run.anomalies = anomalies
    run.version = version
    run.save(update_fields=["counts", "timings", "anomalies", "version"])

    audit.record(
        EventType.MATRIX_PROPOSAL, outcome=Outcome.OK, channel=channel, user=user,
        corpus_version=run.corpus_version,
        detail={
            "procedure": procedure.pk,
            "run": run.pk,
            "job": run.job_id,
            "version": version.pk,
            "version_number": version.number,
            "process": run.process,
            "run_channel": run.channel,
            "authorization_date": run.authorization_date.isoformat(),
            "regime": run.regime,
            "corpus_version": run.corpus_version,
            "documents": run.documents,
            "circulars": counts.get("circulars", {}).get("documents", []),
            "models": run.models,
            "parameters": run.parameters,
            "prompt_versions": run.prompt_versions,
            "counts": counts,
            "timings": timings,
            "anomalies": dict(Counter(a["type"] for a in anomalies)),
        },
    )
    return version


def _regime_label(run):
    """El régimen de la propuesta como texto: los nombres de las normas, separados por punto
    y coma."""
    return "; ".join(entry["name"] for entry in run.regime)[:200]


def _record_failure(run, user, channel, error, workers, timings, clock):
    """Deja el hecho `matrix_proposal` fallido. Lo ya guardado en `tenders_run_step`
    queda."""
    timings = {**timings, "total": round(time.monotonic() - clock, 3)}
    audit.record(
        EventType.MATRIX_PROPOSAL, outcome=Outcome.FAILED, channel=channel, user=user,
        detail={
            "procedure": run.procedure_id,
            "run": run.pk,
            "job": run.job_id,
            "process": run.process,
            "run_channel": run.channel,
            "error": f"{type(error).__name__}: {error}",
            "model_requests_saved": sum(len(worker.steps) for worker in workers),
            "timings": timings,
        },
    )
