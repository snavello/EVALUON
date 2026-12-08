"""El pedido externo de un punto de la segunda lectura (REQ-216, REQ-218, REQ-219, REQ-220; plan 030,
«Segunda lectura externa»; ADR-0100, ADR-0102; constitución, P3, P4 y P6; T-428).

Lo que sale a un modelo externo es **solo** lo que el evaluador autorizó, y se arma con las piezas de la
puerta (`guard.*`): nunca texto suelto.

- **En el sistema** (el proveedor lo guarda en caché por oferta; es el mismo texto para todos los puntos
  de una oferta): la instrucción `relectura-v1` y cada documento autorizado de la oferta con su número
  (`numero_en_pedido` de la lista, `[D1]`…), como una pieza `guard.offer_document`, en el orden de la
  lista. De cada documento se manda **solo lo que la clasificación vigente vio**
  (`classify.classified_pages`) y **solo si su clase vigente es `otro`**, está en la lista autorizada,
  no está quitado y no cambió; una página que no se mandó va marcada «no se pudo leer».
- **En el mensaje** de cada punto: el requisito con su punto del pliego (`guard.requirement`), los datos del
  Portal de esa oferta (`guard.portal`) y, si el requisito remite a otra subcláusula, su texto
  (`guard.tender_document`; REQ-219).

El texto de un documento de la oferta entra solo como `guard.offer_document`: ni como instrucción ni como
dato del Portal. Un documento que ya no se puede mandar (clase distinta de `otro`, cambió, no está
vigente, sin páginas clasificadas, o de las que nunca salen) **no se lee**: entra a la puerta como una
pieza sin texto, que lo bloquea con su motivo registrado, y el pedido entero no sale. La puerta
(`guard.build`, regla 5) vuelve a comprobarlo todo desde la base y no confía en esta capa.

No arma ningún pedido por su cuenta ni abre conexiones: devuelve lo que decide la puerta (`Admitted` o
`Blocked`), que se manda con `ledger.send(..., mode="directo")` (ver `run.py`).
"""

from dataclasses import dataclass, field
from pathlib import Path

from django.conf import settings

from evaluon.ai.external import guard
from evaluon.ai.external.payload import THINKING_LEVELS
from evaluon.assessment import grounds, portal_block, portal_facts, sizing
from evaluon.assessment.documents import read_document
from evaluon.assessment.prompting import prompt_hash
from evaluon.offers.models import Document as OfferDocument
from evaluon.offers.services import document_history
from evaluon.second_pass import classify
from evaluon.second_pass import plan as plan_module
from evaluon.second_pass.models import DocumentKind
from evaluon.second_pass.subclauses import Subclauses

STAGE = plan_module.STAGE
INSTRUCTION_NAME = "relectura"
RUN_KIND = "segunda_pasada"
DEFAULT_MAX_TOKENS = plan_module.MAX_TOKENS
CACHE_TTL = "1h"
EFFORTS = ("low", "medium", "high")
PROMPTS_DIR = Path(__file__).resolve().parent.parent / "assessment" / "prompts"

RESULTS = ("cumple", "no_cumple", "no_aplica", "no_determinado")

# El esquema que se manda con el pedido (`output_config.format`): cerrado, sin largos (los valida el
# código). El orden de los campos es el de la prueba del 2026-12-08.
OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "resultado": {"type": "string", "enum": list(RESULTS)},
        "fundamento": {"type": "string"},
        "citas": {"type": "array", "items": {
            "type": "object",
            "properties": {"documento": {"type": "integer"}, "texto": {"type": "string"}},
            "required": ["documento", "texto"],
            "additionalProperties": False}},
        "falta": {"type": "string"},
    },
    "required": ["resultado", "fundamento", "citas", "falta"],
    "additionalProperties": False,
}

# Por qué un documento de la lista no se puede mandar (los guarda el bloqueo; la puerta tiene los suyos).
R_OTHER_OFFER = "documento_de_otra_oferta"
R_MISSING = "documento_inexistente"
R_CHANGED = "documento_cambiado"
R_NEVER = "nunca_sale"
R_CLASS = "clase_no_permitida"
R_NO_PAGES = "sin_paginas_clasificadas"


class PlanError(ValueError):
    """La lista autorizada de una oferta no tiene la forma que se espera (falla cerrada: no sale)."""


# --- La instrucción -----------------------------------------------------------------------------


@dataclass(frozen=True)
class Instruction:
    version: str
    text: str
    sha256: str


def load_instruction():
    """La instrucción de `EXTERNAL_PROMPT_VERSIONS["relectura"]`, con los fines de línea en LF."""
    version = settings.EXTERNAL_PROMPT_VERSIONS[STAGE]
    text = (PROMPTS_DIR / f"{version}.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    return Instruction(version, text, prompt_hash(text))


def custom_id_of(authorization, offer, requirement):
    """`relectura-a<autorización>-o<oferta>-r<requisito>`: único por punto."""
    return (f"{STAGE}-a{getattr(authorization, 'pk', authorization)}"
            f"-o{getattr(offer, 'pk', offer)}-r{getattr(requirement, 'pk', requirement)}")


# --- La lista autorizada de una oferta ----------------------------------------------------------


def as_int(value):
    """El entero de un id de la lista autorizada, o `None` si no lo es."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.isascii() and value.isdigit():
        return int(value)
    return None


def plan_entries(authorization):
    """Las ofertas de la lista autorizada, en orden de número de oferta (ADR-0102). Lanza `PlanError`
    si la lista no es la esperada."""
    plan = authorization.plan if isinstance(authorization.plan, dict) else {}
    entries = plan.get("ofertas")
    if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):
        raise PlanError("la lista autorizada no tiene la forma de ofertas")
    ids = [as_int(e.get("oferta")) for e in entries]
    if None in ids or len(set(ids)) != len(ids):
        raise PlanError("la lista autorizada nombra una oferta sin número o repetida")
    return sorted(entries, key=lambda e: (as_int(e.get("numero")) is None, as_int(e.get("numero")) or 0,
                                          as_int(e["oferta"])))


def points_of(entry):
    """`[(id del requisito, id del resultado vigente al autorizar o None)]` de la lista de una
    oferta, sin repetir."""
    found, seen = [], set()
    items = entry.get("puntos")
    for item in items if isinstance(items, list) else []:
        requirement = as_int(item.get("requisito")) if isinstance(item, dict) else None
        if requirement is None or requirement in seen:
            continue
        seen.add(requirement)
        found.append((requirement, as_int(item.get("resultado"))))
    return found


@dataclass
class SentDocument:
    """Un documento de la lista autorizada tal como sale: su número en el pedido, el documento, su
    lectura (`DocumentText`, para ubicar las citas) y las páginas cuyo texto salió. `refused` es el
    motivo por el que no se pudo mandar (y entonces no se leyó)."""

    number: int
    document_id: int
    document: object = None
    text: object = None
    pages: frozenset = frozenset()
    refused: str | None = None


@dataclass
class OfferPack:
    """Lo que es común a todos los puntos de una oferta: el sistema del pedido y los documentos."""

    offer: object
    system: list
    documents: dict = field(default_factory=dict)   # número en el pedido -> SentDocument

    @property
    def refused(self):
        return {d.document_id: d.refused for d in self.documents.values() if d.refused}


def refusal(document, item, offer_id):
    """Por qué el documento de la lista no se puede mandar (un motivo corto), o `None` si puede salir.
    Es la capa propia de este módulo; la puerta vuelve a comprobar todo."""
    if document is None:
        return R_MISSING
    if document.offer_id != offer_id:
        return R_OTHER_OFFER
    sha = item.get("sha256_archivo")
    if (not isinstance(sha, str) or not sha or document.file_sha256 != sha
            or document_history.state(document) != document_history.STATE_CURRENT):
        return R_CHANGED
    if classify.never_leaves(document):
        return R_NEVER
    row = classify.classes_of([document])[document.pk]
    if row is None or row.kind != DocumentKind.OTRO:
        return R_CLASS
    if not classify.classified_pages(document):
        return R_NO_PAGES
    return None


def _render(text, number, document, seen):
    """El documento como lo lee el modelo: el número, el título y el archivo, y sus páginas; una página
    que la clasificación no vio o que no se pudo leer va marcada «no se pudo leer»."""
    sent = {page["page"] for page in text.pages if page["readable"] and page["page"] in seen}
    body = [sizing.render_page(page if page["page"] in sent else {**page, "readable": False})
            for page in text.pages]
    head = f"[D{number}] {document.title} (archivo: {document.file_name})"
    return "\n".join([head, *body, f"[/D{number}]"]) + "\n\n", frozenset(sent)


def build_pack(authorization, offer, entry, instruction):
    """El sistema del pedido de una oferta y sus documentos. Lanza `PlanError` si la lista de la oferta
    está mal formada. Los documentos quitados por el evaluador no están; los que ya no se pueden
    mandar entran sin texto (ver el módulo)."""
    salen = entry.get("salen")
    if not isinstance(salen, list) or not all(isinstance(i, dict) for i in salen):
        raise PlanError("la lista de archivos que salen no tiene la forma esperada")
    quitados = entry.get("quitados")
    removed = {as_int(v) for v in (quitados if isinstance(quitados, list) else [])}
    items = []
    for item in salen:
        document_id, number = as_int(item.get("documento")), as_int(item.get("numero_en_pedido"))
        if document_id is None or number is None or number <= 0:
            raise PlanError("un archivo de la lista no tiene documento o número en el pedido")
        if document_id not in removed:
            items.append((number, document_id, item))
    if (len({n for n, _, _ in items}) != len(items)
            or len({d for _, d, _ in items}) != len(items)):
        raise PlanError("la lista repite un archivo o un número en el pedido")
    items.sort(key=lambda entry_: entry_[0])
    rows = {d.pk: d for d in OfferDocument.objects.filter(pk__in=[d for _, d, _ in items])}
    pieces = [guard.instruction(instruction.text),
              guard.instruction("\n\nDOCUMENTOS DE LA OFERTA\n\n")]
    pack = OfferPack(offer=offer, system=pieces)
    for number, document_id, item in items:
        document = rows.get(document_id)
        sent = SentDocument(number=number, document_id=document_id, document=document)
        sent.refused = refusal(document, item, offer.pk)
        if sent.refused:
            pieces.append(guard.offer_document(document_id, ""))
        else:
            sent.text = read_document(document, lambda _text: 0)
            body, sent.pages = _render(sent.text, number, document,
                                       set(classify.classified_pages(document) or []))
            pieces.append(guard.offer_document(document, body))
        pack.documents[number] = sent
    return pack


# --- El mensaje de un punto ---------------------------------------------------------------------


def portal_data(offer, requirement):
    """Los datos del Portal de la oferta que se mandan con el punto: total, garantías y la cotización
    (los renglones de la fila, o todos si la fila no nombra ninguno)."""
    data = []
    for kind in portal_block.KINDS:
        items = portal_facts.item_numbers(requirement) if kind == portal_facts.COTIZACION else []
        data.extend(portal_facts.read(offer, kind, "", items))
    return data[:portal_block.MAX_ITEMS]


def message_pieces(offer, requirement, subclauses=None):
    """Las piezas del mensaje de un punto, cada una con su origen."""
    pieces = [guard.instruction("REQUISITO A EVALUAR\n"),
              guard.requirement(requirement, grounds.requirement_text(requirement).render())]
    data = portal_data(offer, requirement)
    if data:
        pieces.append(guard.instruction(
            "\n\nDATOS DEL PORTAL DE COMPRAS DE ESTA OFERTA (fuente oficial):"))
        pieces.extend(guard.portal(f"\n- {datum.text} ({datum.label})", ref=datum.item)
                      for datum in data)
    else:
        pieces.append(guard.instruction(
            "\n\nDATOS DEL PORTAL DE COMPRAS DE ESTA OFERTA: el Portal no trae datos de esta oferta."))
    if subclauses is not None and subclauses.found:
        pieces.append(guard.instruction(
            "\n\nTEXTO DE LA SUBCLÁUSULA A LA QUE REMITE EL REQUISITO:\n"))
        for found in subclauses.found:
            pieces.append(guard.tender_document(
                found.document, Subclauses(found=[found]).render() + "\n\n"))
    pieces.append(guard.instruction(
        "\n\nDevolvé el objeto JSON pedido: el resultado, el fundamento, las citas y lo que falta."))
    return pieces


def _parameters(authorization):
    """Modelo, esfuerzo, pensamiento y `max_tokens` que vio y autorizó el evaluador."""
    saved = authorization.parameters if isinstance(authorization.parameters, dict) else {}
    effort = saved.get("effort") if saved.get("effort") in EFFORTS else None
    thinking = saved.get("thinking") if saved.get("thinking") in THINKING_LEVELS else None
    max_tokens = saved.get("max_tokens")
    if isinstance(max_tokens, bool) or not isinstance(max_tokens, int) or max_tokens <= 0:
        max_tokens = DEFAULT_MAX_TOKENS
    return {"model": authorization.model or None, "effort": effort, "thinking": thinking,
            "max_tokens": max_tokens}


def build(authorization, offer, requirement, pack, instruction, *, subclauses=None, user=None,
          channel=None):
    """El pedido de un punto, por la puerta: `Admitted` o `Blocked` (ya registrado como `bloqueado`,
    sin texto). Es el único camino: `guard.build(stage="relectura", authorization=...)`."""
    parameters = _parameters(authorization)
    return guard.build(
        stage=STAGE, custom_id=custom_id_of(authorization, offer, requirement),
        procedure=authorization.procedure_id, offer=offer, cell=guard.Cell(requirement),
        system=pack.system, messages=[("user", message_pieces(offer, requirement, subclauses))],
        max_tokens=parameters["max_tokens"], output_schema=OUTPUT_SCHEMA,
        model=parameters["model"], effort=parameters["effort"], thinking=parameters["thinking"],
        cache_system_ttl=CACHE_TTL, run_kind=RUN_KIND, run_id=authorization.pk,
        instruction_name=INSTRUCTION_NAME, instruction_version=instruction.version,
        instruction_sha256=instruction.sha256, channel=channel, user=user,
        authorization=authorization.pk)
