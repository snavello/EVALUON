"""Qué páginas sin leer podían responder un requisito (REQ-208, parte a; T-396; plan 028,
«REQ-208 · Página ilegible acotada»).

El informe de lectura dice qué páginas de la oferta no se pudieron leer (`OfferText.unread`). Este
módulo dice, para un requisito, cuáles de esos documentos **podían responderlo**, por el tipo del
requisito y el `Document.kind` de la oferta. Sirve para dos cosas, y solo para ellas:

- el aviso por punto (`facts.lectura`): cuántas páginas no se pudieron leer, de qué archivos y si
  alguna podía responder ese requisito (`record`);
- el nombre del motivo de una duda: pasa a `lectura_incompleta` solo si lo ilegible podía
  responder el requisito (`combine.combine`).

No decide nada más. Lo que frena con la lectura incompleta de **toda** la oferta (la ausencia, el
«No aplica» por condición, el documento faltante) sigue como estaba: es la parte (b), que cambia la
constitución y espera el ADR-0086.

Es la única definición de la tabla. Un documento `otro`, sin tipo o de un tipo que la tabla no
nombra (hoja de compliance, informe técnico del área) puede responder cualquier requisito: lo
conservador, porque no se sabe qué trae.
"""

from evaluon.assessment import unreadable
from evaluon.assessment.externals import fold

GUARANTEE = "garantia"
TECHNICAL = "tecnico"
ECONOMIC = "economico"
FORMAL = "formal"

# Los tipos de documento (`offers.models.DocumentKind`).
ECONOMICA = "economica"
TECNICA = "tecnica"
GARANTIA = "garantia"
ANEXO_TECNICO = "anexo_tecnico"
OTRO = "otro"
ALL_KINDS = ("economica", "tecnica", "garantia", "compliance", "informe_tecnico", "anexo_tecnico",
             "otro")

# La tabla: qué tipos de documento pueden responder cada tipo de requisito.
ANSWERS = {
    GUARANTEE: {GARANTIA, OTRO},
    TECHNICAL: {TECNICA, ANEXO_TECNICO, OTRO},
    ECONOMIC: {ECONOMICA, OTRO},
    FORMAL: {kind for kind in ALL_KINDS if kind not in (TECNICA, GARANTIA)},
}
# Siempre pueden responder: sin tipo y los tipos que la tabla no nombra por requisito.
ALWAYS = {"", OTRO, "compliance", "informe_tecnico"}


def requirement_kind(category, text):
    """El tipo de requisito para la tabla: «garantía» si su texto nombra una garantía (la técnica,
    la de fábrica o la del bien no: sigue su clase) y, si no, su clase de la matriz."""
    folded = fold(text)
    if unreadable.GUARANTEE.search(folded) and "tecnica" not in unreadable.obligations_of(text):
        return GUARANTEE
    return category if category in ANSWERS else FORMAL


def can_answer(category, text, kind):
    """Si un documento del tipo `kind` podía responder el requisito (su clase y su texto)."""
    kind = kind or ""
    if kind in ALWAYS:
        return True
    return kind in ANSWERS[requirement_kind(category, text)]


def relevant(category, text, unread, kinds):
    """Las páginas sin leer (`{"document", "title", "page"}`) cuyo documento podía responder el
    requisito. `kinds`: `{id del documento: tipo}`."""
    return [u for u in unread if can_answer(category, text, kinds.get(u["document"], ""))]


def kinds_of(documents):
    """`{id: tipo}` de los documentos de la oferta (`OfferText.documents`)."""
    return {d.document.pk: d.document.kind for d in documents}


def record(category, text, unread, documents):
    """El aviso por punto (`facts.lectura`), solo con datos del sistema (P6): cuántas páginas no se
    pudieron leer, de qué archivos (nombre, tipo y páginas) y si alguna podía responder el
    requisito. `None` si no hay páginas sin leer."""
    if not unread:
        return None
    by_id = {d.document.pk: d.document for d in documents}
    files = []
    for entry in unread:
        document = by_id.get(entry["document"])
        kind = document.kind if document is not None else ""
        name = document.file_name if document is not None else entry["title"]
        found = next((f for f in files if f["documento_id"] == entry["document"]), None)
        if found is None:
            found = {"documento_id": entry["document"], "archivo": name, "tipo": kind,
                     "paginas": [], "podia_responder": can_answer(category, text, kind)}
            files.append(found)
        found["paginas"].append(entry["page"])
    return {"paginas_sin_leer": len(unread), "archivos": files,
            "podia_responder": any(f["podia_responder"] for f in files)}
