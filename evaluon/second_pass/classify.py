"""Clasificación local de los documentos de la oferta en una lista cerrada, con una segunda lectura
de control (REQ-217; plan 030, «Clasificación local de documentos»; ADR-0101, ADR-0095; T-426).

El sistema reconoce con su modelo local los archivos de una oferta que nunca salen a un modelo externo:
los de clase tributaria, previsional, de sanciones y los de identidad de personas. Solo un documento de
clase `otro` puede salir (P4); cualquier duda lo deja `dudoso`, y `dudoso` no sale.

**Cómo se clasifica.** Cada documento vigente con lectura se parte en ventanas de páginas de unos
`WINDOW_TOKENS` tokens (`assessment.sizing.windows`; una página que no se pudo leer va marcada «no se pudo
leer» y no se clasifica). Por cada ventana, dos pedidos al motor de lotes, sin pensamiento y con salida
corta:

1. `clase-documento-v1`: un campo cerrado, `clase`, con cinco valores (`CLASS_SCHEMA`).
2. `clase-documento-control-v1`: cuatro campos cerrados, uno por clase excluida, con `si`, `no` o
   `no_se` (`CONTROL_SCHEMA`). Se pide en toda ventana, también en las que la primera lectura llamó
   `otro`: es la barrera del resultado que deja pasar.

**Cómo se decide** (`decide`, en código, solo sobre esos campos cerrados; ADR-0095: el código nunca lee,
compara ni busca palabras en un texto libre, ni en el del modelo ni en el del documento):

| Lo que dieron las ventanas | Clase | Motivo |
|---|---|---|
| alguna primera lectura dio una clase excluida | esa clase (la primera de `EXCLUDED` si hay varias) | `clase_excluida` |
| un pedido sin respuesta, una salida cortada o fuera del esquema, o una respuesta con un campo de más | `dudoso` | `sin_respuesta` |
| todas las ventanas dieron `otro` y `no` a las cuatro clases | `otro` | `otro_confirmado` |
| cualquier otra cosa (un `si`, un `no_se`, un `otro` contradicho por el control) | `dudoso` | `control_dudoso` |
| ninguna ventana con texto, o sin lectura | `dudoso` | `sin_lectura` |

Un pedido sin respuesta no se reintenta en silencio: el documento queda `dudoso` con su motivo, no se
piden las ventanas que siguen de ese documento (el resto de los documentos sigue) y una nueva petición
(la pantalla deja volver a pedirlo) lo clasifica de nuevo.

**Qué se guarda** (P6): una fila de `second_pass_document_class` por documento, lectura e instrucción,
con la salida cruda de cada pedido de cada ventana en `windows`, y un hecho `second_pass_class` por
oferta con las cuentas. La clase vigente de un documento es la última fila de su lectura vigente y de
la versión de instrucción vigente (`classes_of`); lo clasificado para esa lectura y esa instrucción no se
repite, salvo lo que quedó sin respuesta.

**Alcance** (T-483, plan 033): lo que se clasifica es la unión de los documentos de las ofertas con puntos de
relectura (todos los de cada una) y los documentos que citan los «Cumple» vigentes (`cited_by_offer`; solo esos
en las demás ofertas). Si todos ya tienen clase vigente no se usa el motor local. **Una fila posterior no
vuelve `otro` a un documento reservado:** si una lectura ya tuvo una clase reservada, `classes_of` no deja
que una fila `otro` posterior de esa misma lectura la reemplace (hace falta una lectura nueva).
"""

import hashlib
import json
import logging

from django.conf import settings

from evaluon.ai import AIServiceError, generation
from evaluon.assessment import documents as assessment_documents
from evaluon.assessment import sizing
from evaluon.audit import services as audit
from evaluon.audit.models import Channel, EventType, Outcome
from evaluon.offers.models import DocumentKind as OfferDocumentKind
from evaluon.offers.models import Reading
from evaluon.offers.services import document_history, sheets
from evaluon.offers.services import offers as offers_service
from evaluon.offers import suggestions
from evaluon.second_pass.models import ClassReason, DocumentClass, DocumentKind
from evaluon.tenders import jobs

logger = logging.getLogger(__name__)

# Las clases que nunca salen, en el orden en que se elige la del documento si hay varias.
EXCLUDED = ("tributario", "previsional", "sanciones", "identidad")
OTHER = "otro"
CLASSES = (*EXCLUDED, OTHER)
YES, NO, UNSURE = "si", "no", "no_se"
ANSWERS = (YES, NO, UNSURE)

# Nombre de cada instrucción en `OFFERS_PROMPT_VERSIONS`.
FIRST_PROMPT = "clase_documento"
CONTROL_PROMPT = "clase_documento_control"

# Tokens de las páginas de una ventana (plan 030: unos 12.000) y máximo de salida de cada pedido:
# una clase y cuatro respuestas caben holgadas.
WINDOW_TOKENS = 12000
FIRST_MAX_TOKENS = 40
CONTROL_MAX_TOKENS = 80

CLASS_SCHEMA = {
    "type": "object",
    "properties": {"clase": {"type": "string", "enum": list(CLASSES)}},
    "required": ["clase"],
    "additionalProperties": False,
}
CONTROL_SCHEMA = {
    "type": "object",
    "properties": {kind: {"type": "string", "enum": list(ANSWERS)} for kind in EXCLUDED},
    "required": list(EXCLUDED),
    "additionalProperties": False,
}

STEP = "Revisando de qué trata cada archivo"


# --- La instrucción vigente ---------------------------------------------------------------------


def instruction():
    """`(versión, huella)` de las dos instrucciones juntas, tal como se guardan en cada fila: las dos
    versiones unidas con «+» y la huella de las dos huellas (P6). Cambiar cualquiera de las dos deja
    sin clase vigente a lo clasificado antes."""
    first, control = sheets.prompt_record(FIRST_PROMPT), sheets.prompt_record(CONTROL_PROMPT)
    digest = hashlib.sha256(f"{first['sha256']}\n{control['sha256']}".encode()).hexdigest()
    return f"{first['version']}+{control['version']}", digest


# --- La clase vigente ---------------------------------------------------------------------------


def classes_of(documents):
    """`{id del documento: su fila de clase vigente o None}` para cada documento pedido (instancias
    o ids). La vigente es la última de la lectura vigente del documento y de la versión de
    instrucción vigente; `None` si no tiene: ese documento no sale. Un documento sin lectura tiene
    por vigente su fila `sin_lectura` (sin lectura). Es el único punto de entrada de la clase: lo usan
    la lista del evaluador y la puerta."""
    ids = [getattr(document, "pk", document) for document in documents]
    found = dict.fromkeys(ids)
    if not ids:
        return found
    version, sha = instruction()
    current = {}
    for document_id, reading_id in (Reading.objects.filter(document_id__in=ids)
                                    .order_by("sequence").values_list("document_id", "pk")):
        current[document_id] = reading_id
    rows = (DocumentClass.objects.filter(document_id__in=ids, instruction_version=version,
                                         instruction_sha256=sha).order_by("id"))
    reserved = set()
    for row in rows:
        if row.reading_id != current.get(row.document_id):
            continue
        # T-483: la tabla es de solo inserción y una fila posterior NO vuelve `otro` a un documento que
        # ya tuvo una clase reservada para esta lectura: hace falta una lectura nueva (o una
        # instrucción nueva) para que se clasifique de nuevo. Lo contrario (`otro` que pasa a reservado
        # o a `dudoso`) sí vale: es más restrictivo.
        if row.kind in EXCLUDED:
            reserved.add(row.document_id)
        elif row.kind == OTHER and row.document_id in reserved:
            continue
        found[row.document_id] = row
    return found


def _needs_classifying(row):
    """Sin fila vigente, o con la que quedó sin respuesta del motor, que se vuelve a pedir."""
    return row is None or row.reason == ClassReason.SIN_RESPUESTA


# --- Un pedido al motor -------------------------------------------------------------------------


def _request_text(pages, plural):
    field = "los campos pedidos" if plural else "el campo pedido"
    return (f"Páginas del documento, entre <<< y >>>:\n<<<\n{pages}\n>>>\n\n"
            f"Devolvé un objeto JSON con {field}.")


def closed_fields(content, finish_reason, fields, allowed):
    """Los campos de una salida del modelo, o `(None, problema)`. Vale solo una salida terminada, que
    es un objeto JSON con exactamente `fields`, cada uno un texto de los de `allowed`. No se lee
    nada más de la salida."""
    if finish_reason != "stop":
        return None, "salida_cortada"
    try:
        data = json.loads(content)
    except ValueError:
        return None, "salida_invalida"
    if not isinstance(data, dict) or set(data) != set(fields):
        return None, "salida_invalida"
    for field in fields:
        value = data[field]
        if not isinstance(value, str) or value not in allowed:
            return None, "salida_invalida"
    return {field: data[field] for field in fields}, ""


def _ask(name, schema, fields, allowed, pages, max_tokens):
    """Un pedido al motor de lotes. Devuelve el registro del pedido (P6): la instrucción, los campos
    cerrados (`None` si no hay una respuesta válida), el problema y la salida cruda."""
    record = {"instruccion": sheets.prompt_record(name), "campos": None, "problema": "",
              "salida": "", "finish_reason": None}
    messages = [{"role": "system", "content": sheets.load_prompt(name)},
                {"role": "user", "content": _request_text(pages, plural=len(fields) > 1)}]
    try:
        result = generation.generate_batch(messages, schema, max_tokens=max_tokens)
    except AIServiceError as error:
        record["problema"] = error.reason
        return record
    record["salida"] = result.content
    record["finish_reason"] = result.finish_reason
    record["campos"], record["problema"] = closed_fields(
        result.content, result.finish_reason, fields, allowed)
    return record


# --- La decisión --------------------------------------------------------------------------------


def _fields(record):
    return record["campos"] if record else None


def decide(windows):
    """`(clase, motivo)` de un documento a partir de las ventanas que se pidieron, solo con campos
    cerrados (ver el cuadro del módulo). Cualquier cosa que no sea «todo `otro` y todo `no`» no
    es `otro`."""
    asked = [window for window in windows if "primera" in window]
    unseen = any(window.get("sin_ver") for window in windows)
    if not asked and not unseen:
        return DocumentKind.DUDOSO, ClassReason.SIN_LECTURA
    firsts = [_fields(window.get("primera")) for window in asked]
    controls = [_fields(window.get("control")) for window in asked]
    found = {first["clase"] for first in firsts if first}
    for kind in EXCLUDED:
        if kind in found:
            return DocumentKind(kind), ClassReason.CLASE_EXCLUIDA
    if any(first is None for first in firsts) or any(control is None for control in controls):
        return DocumentKind.DUDOSO, ClassReason.SIN_RESPUESTA
    if unseen:
        # H-426-1: hay texto leído que la clasificación no vio; el motivo es `sin_lectura` porque el
        # esquema no admite uno propio (la ventana `sin_ver` del registro dice qué páginas).
        return DocumentKind.DUDOSO, ClassReason.SIN_LECTURA
    if (all(first["clase"] == OTHER for first in firsts)
            and all(answer == NO for control in controls for answer in control.values())):
        return DocumentKind.OTRO, ClassReason.OTRO_CONFIRMADO
    return DocumentKind.DUDOSO, ClassReason.CONTROL_DUDOSO


# --- Un documento -------------------------------------------------------------------------------


def _windows(text):
    """Las ventanas de un documento leído: `[{"paginas": [a, b], "tokens": n, "texto": str,
    "con_texto": bool}]`. Una ventana sin ninguna página legible no tiene texto que clasificar."""
    if not text.pages:
        return []
    whole = text.tokens <= WINDOW_TOKENS
    if whole:
        parts = [list(range(len(text.pages)))]
    else:
        parts = sizing.windows(text.page_tokens, max(WINDOW_TOKENS - text.header_tokens, 1))
    result = []
    for part in parts:
        pages = [text.pages[index] for index in part]
        first, last = pages[0]["page"], pages[-1]["page"]
        result.append({
            "paginas": [first, last],
            "tokens": text.header_tokens + sum(text.page_tokens[index] for index in part),
            "texto": text.render() if whole else text.render(first, last),
            # Toda página con texto leído va al modelo, también la marcada «manuscrita»: el pedido
            # externo manda ese texto (`sizing.render_page` solo mira `readable`).
            "con_texto": any(page["readable"] for page in pages),
            "paginas_con_texto": [page["page"] for page in pages
                                  if page["readable"] and (page["text"] or "").strip()],
        })
    return result


def _unseen_pages(parts, windows):
    """Las páginas con texto leído que ningún pedido mostró al modelo (H-426-1)."""
    seen = {page for window in windows if "primera" in window
            for page in range(window["paginas"][0], window["paginas"][1] + 1)}
    with_text = {page for part in parts for page in part["paginas_con_texto"]}
    return sorted(with_text - seen)


def classified_pages(document):
    """Las páginas del documento que vio la clasificación vigente: `[número de página]`, o `None` si
    el documento no tiene clase vigente. Es todo lo que el pedido externo puede mandar de ese
    documento, y solo si su clase es `otro`: cualquier página con texto fuera de esta lista no pasó por
    la clasificación (y entonces el documento no es `otro`)."""
    row = classes_of([document])[getattr(document, "pk", document)]
    if row is None:
        return None
    pages = set()
    for window in row.windows:
        if "primera" in window:
            pages.update(range(window["paginas"][0], window["paginas"][1] + 1))
    return sorted(pages)


def never_leaves(document):
    """Los documentos que nunca salen por su tipo —la hoja de compliance, el que el sistema sugiere
    como compliance y el informe técnico— no se clasifican: no gastan motor local ni tienen clase."""
    if document.kind in (OfferDocumentKind.COMPLIANCE, OfferDocumentKind.INFORME_TECNICO):
        return True
    suggestion = offers_service.suggestion_of(document)
    return bool(suggestion and suggestion.get("kind") == suggestions.SUGGEST_COMPLIANCE)


def classify_document(document, count=None):
    """Clasifica un documento y guarda su fila. Un documento sin lectura es `dudoso` con motivo
    `sin_lectura`. Devuelve la fila."""
    count = count or generation.count_tokens_batch
    text = assessment_documents.read_document(document, count)
    windows = []
    parts = _windows(text) if text.reading is not None else []
    if parts:
        for window in parts:
            entry = {"paginas": window["paginas"], "tokens": window["tokens"]}
            if not window["con_texto"]:
                windows.append({**entry, "sin_texto": True})
                continue
            entry["primera"] = _ask(FIRST_PROMPT, CLASS_SCHEMA, ("clase",),
                                    CLASSES, window["texto"], FIRST_MAX_TOKENS)
            entry["control"] = None
            if entry["primera"]["campos"] is not None:
                entry["control"] = _ask(CONTROL_PROMPT, CONTROL_SCHEMA, EXCLUDED, ANSWERS,
                                        window["texto"], CONTROL_MAX_TOKENS)
            windows.append(entry)
            if _fields(entry["primera"]) is None or _fields(entry["control"]) is None:
                break   # sin respuesta válida: no se piden las ventanas que siguen
        unseen = _unseen_pages(parts, windows)
        if unseen:
            windows.append({"paginas": [unseen[0], unseen[-1]], "tokens": 0, "sin_ver": unseen})
    kind, reason = decide(windows)
    version, sha = instruction()
    return DocumentClass.objects.create(
        document=document, reading=text.reading, kind=kind, reason=reason, windows=windows,
        instruction_version=version, instruction_sha256=sha,
        model=generation.model_for(settings.GENERATION_BATCH_URL))


# --- Una oferta y un procedimiento --------------------------------------------------------------


def _pending(offer, only=None):
    """Los documentos vigentes de la oferta que faltan clasificar y cuántos ya lo estaban. `only`: solo
    esos documentos (los citados por los «Cumple», T-483); sin `only`, todos los de la oferta."""
    keep = None if only is None else {getattr(document, "pk", document) for document in only}
    documents = [document for document in document_history.current_documents(offer)
                 if not never_leaves(document) and (keep is None or document.pk in keep)]
    rows = classes_of(documents)
    pending = [document for document in documents if _needs_classifying(rows[document.pk])]
    return pending, len(documents) - len(pending)


def _counts(rows, already):
    by_kind, by_reason = {}, {}
    for row in rows:
        by_kind[row.kind] = by_kind.get(row.kind, 0) + 1
        by_reason[row.reason] = by_reason.get(row.reason, 0) + 1
    return {"clasificados": len(rows), "ya_clasificados": already, "por_clase": by_kind,
            "por_motivo": by_reason}


def classify_offer(offer, user, *, pending=None, already=0, job=None, progress=None, count=None):
    """Clasifica los documentos vigentes de una oferta que faltan y deja el hecho
    `second_pass_class` con las cuentas (con resultado `failed` si algo falla, y la falla sube).
    Devuelve las filas guardadas. `progress` es `[hechos, total]` del pedido."""
    if pending is None:
        pending, already = _pending(offer)
    version, sha = instruction()
    detail = {"procedure": offer.procedure_id, "offer": offer.pk, "number": offer.number,
              "job": job.pk if job else None,
              "model": generation.model_for(settings.GENERATION_BATCH_URL),
              "instrucciones": [sheets.prompt_record(FIRST_PROMPT),
                                sheets.prompt_record(CONTROL_PROMPT)],
              "instruction_version": version, "instruction_sha256": sha}
    rows = []
    try:
        for document in pending:
            rows.append(classify_document(document, count))
            if job is not None and progress is not None:
                progress[0] += 1
                jobs.report(job, STEP, progress[0], progress[1], scope=f"Oferta {offer.number}")
    except Exception as error:
        audit.record(EventType.SECOND_PASS_CLASS, outcome=Outcome.FAILED, channel=Channel.COMMAND,
                     user=user, detail={**detail, "counts": _counts(rows, already),
                                        "error": f"{type(error).__name__}: {error}"})
        raise
    audit.record(EventType.SECOND_PASS_CLASS, outcome=Outcome.OK, channel=Channel.COMMAND,
                 user=user, detail={**detail, "counts": _counts(rows, already)})
    return rows


def cited_by_offer(procedure):
    """`{id de la oferta: [documentos vigentes que citan sus «Cumple» vigentes]}` de la matriz validada
    (plan 033, «Clasificación»): lo que la segunda lectura de los «Cumple» necesita saber de cada
    documento antes de poder mostrarlo o enviarlo. Solo lee, con datos cerrados (las citas guardadas);
    deja afuera los documentos que nunca salen por su tipo y los que ya no están vigentes."""
    from evaluon.assessment import models as am
    from evaluon.assessment.services import evaluate
    from evaluon.tenders.services.validation import latest_validated

    version = latest_validated(procedure)
    offers = list(procedure.offers.order_by("number"))
    if version is None or not offers:
        return {}
    requirements = sheets.evaluable_requirements(version)
    if not requirements:
        return {}
    results = [r for r in evaluate.current_results(offers, requirements).values()
               if r.outcome == am.Outcome.CUMPLE]
    cited = {}
    for citation in (am.Citation.objects.filter(result__in=results, document__isnull=False)
                     .select_related("result")):
        cited.setdefault(citation.result.offer_id, set()).add(citation.document_id)
    found = {}
    for offer in offers:
        wanted = cited.get(offer.pk)
        if not wanted:
            continue
        documents = [document for document in document_history.current_documents(offer)
                     if document.pk in wanted and not never_leaves(document)]
        if documents:
            found[offer.pk] = documents
    return found


def classify_procedure(procedure, user, *, offers=None, cited=None, job=None, count=None):
    """Clasifica los documentos vigentes de las ofertas del procedimiento (o de `offers`). Devuelve
    `{"ofertas": n, "documentos": m}`.

    `cited` (T-483, la segunda lectura de los «Cumple»): `{id de oferta: [documentos]}` de
    `cited_by_offer`. El alcance pasa a ser la unión de los documentos de `offers` (todos los de cada
    una) y los documentos citados (solo esos, en las ofertas que no están en `offers`). Lo que ya
    tiene clase vigente no se vuelve a pedir; si todo está clasificado no se usa el motor local."""
    offers = list(procedure.offers.order_by("number") if offers is None else offers)
    plan = [(offer, *_pending(offer)) for offer in offers]
    if cited:
        known = {offer.pk for offer in offers}
        extra = list(procedure.offers.filter(pk__in=[pk for pk in cited if pk not in known])
                     .order_by("number"))
        for offer in extra:
            pending, already = _pending(offer, only=cited[offer.pk])
            plan.append((offer, pending, already))
        plan.sort(key=lambda item: (item[0].number, item[0].pk))
        offers = [item[0] for item in plan]
    progress = [0, sum(len(pending) for _, pending, _ in plan)]
    saved = 0
    for offer, pending, already in plan:
        saved += len(classify_offer(offer, user, pending=pending, already=already, job=job,
                                    progress=progress, count=count))
    return {"ofertas": len(offers), "documentos": saved}


def run_classify_documents(job, offers=None, cited=None):
    """Manejador del pedido `classify_documents` (ADR-0101): clasifica los documentos de las ofertas
    del procedimiento del pedido, o solo los de `offers` (el manejador pasa las que tienen puntos
    consultables, T-427) más los documentos citados `cited` (T-483). No marca el estado del pedido:
    eso es de `jobs.run`."""
    procedure = job.procedure
    if procedure is None or (job.target_id is not None and job.target_id != procedure.pk):
        raise ValueError("El procedimiento del pedido no es el que se pidió clasificar.")
    return classify_procedure(procedure, job.requested_by, offers=offers, cited=cited, job=job)
