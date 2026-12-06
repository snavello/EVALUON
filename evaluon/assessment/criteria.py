"""Los criterios de la Comisión del 2026-10-12 que la evaluación aplica por regla (REQ-103,
REQ-104; spec 015, decisiones literales del 2026-10-12; ADR-0058; constitución 1.4, P3; T-257).

Decisiones literales del responsable (spec 015):

- **IVA.** «Precio del Portal = final con IVA»: salvo que la oferta diga lo contrario, el precio
  cotizado en el Portal se toma como precio final con IVA incluido; el sistema propone «cumple»
  citando el Portal y este criterio, registrado como criterio de la Comisión.
- **Ausencia.** «Cumple por ausencia, con fundamento»: un requisito negativo o supletorio (por
  ejemplo, no condicionar la oferta, mantenerla el plazo del pliego) se propone «cumple» diciendo
  qué documentos se leyeron y que ninguno lo contradice; si alguno lo contradice, «no cumple» con la
  cita.
- **Prórroga.** «En la misma fila del plazo»: el plazo de mantenimiento y su prórroga automática se
  evalúan por ausencia salvo que la oferta limite el plazo o rechace la prórroga.

Este módulo tiene lo que comparten las reglas que los aplican (`portal_facts.py` y `absence.py`):
qué condición nombra un impuesto, qué requisito nunca se cumple por ausencia (el veto `_NOT_ABSENCE`,
sobre el texto, versionado con `ASSESSMENT_RULES_VERSION`; desde T-395 la propuesta de ausencia es del
modelo y la lista cerrada de formas se retiró), las condiciones que revisó el modelo para el par y el
registro de cada criterio en `facts` (P6).

La ausencia es fundamento solo si la lectura de la oferta fue completa (sin páginas sin leer, sin
documentos sin lectura y con todos los grupos leídos: `Combined.unread_warning` falso) y ninguna
condición ni ningún grupo concluyó «no cumple» (P3, constitución 1.4).
"""

import re

from django.conf import settings

from evaluon.assessment.externals import fold

IVA = "iva_precio_final_portal"
ABSENCE = "ausencia_verificada"

DECISIONS = {
    IVA: "2026-10-12, «Precio del Portal = final con IVA»",
    ABSENCE: "2026-10-12, «Cumple por ausencia, con fundamento»",
}
NOTES = {
    IVA: ("Criterio de la Comisión (2026-10-12): el precio cotizado en el Portal se toma como "
          "precio final con IVA incluido, salvo que la oferta diga lo contrario."),
}

# El impuesto que el pliego pide incluido en el precio.
TAX = re.compile(r"\biva\b|alicuotas?|impuestos?|tributos?")

# Lo que nunca es ausencia (D-257-1): un documento pedido en negativo («no se aceptarán ofertas sin
# la constancia», «que carezcan de», «que omitan», «desprovistas de», «que no incluyan»), un tope o
# un mínimo de un valor («no podrá superar»), que se compara con un dato, y la garantía (se evalúa
# con su monto y su forma).
_NOT_ABSENCE = re.compile(
    r"\bsin (?:el|la|los|las|su|sus|un|una)\b|\bcarezc\w*|\bcarec\w*|\bomit\w*|\bdesprovist\w*"
    r"|\bfalta de\b|\bque no\b|\bdeclaracion\w*|\bcertificad\w*|\bconstancia\w*|\bformulario\w*"
    r"|\bnota\b|\bdocument\w*|\bcopia\w*|\boriginal\w*|\bplanilla\w*|\bacompan\w*|\badjunt\w*"
    r"|\bindiqu\w*|\bindicar\w*|\binform\w*|\bconsign\w*|\bdetall\w*|\bpresentar\b"
    r"|\bpresentacion\b|\bsuscri\w*|\bfirm\w*|\bentreg\w*|\bmesa de entradas?\b"
    r"|\bno podra(?:n)? (?:superar|exceder|ser (?:menor|inferior|mayor|superior))\b"
    r"|\bgarantia\b|\bpagare\b|\bpoliza\b|\bcaucion\b")
# Lo que la oferta puede decir sobre el precio y que frena el criterio del IVA (D-257-3).
PRICE_TALK = re.compile(r"\biva\b|alicuotas?|impuestos?|tributos?|\bajust\w*|\bactualiz\w*"
                        r"|\brevis\w*|\bvariaci\w*|\bindexa\w*|\bredetermin\w*|\bnet[oa]s?\b"
                        r"|\bgravad\w*|\bgravamen\w*|\bgravar\w*|\bexent\w*|\bpercepci\w*"
                        r"|\bretenci\w*")
# «I.V.A.», «I. V. A.»: la sigla con puntos se lee como «iva» antes de buscar (tercera pasada, Q7).
_DOTTED_VAT = re.compile(r"\bi\s*\.\s*v\s*\.\s*a\b\.?")


def _talks_about_price(text):
    folded = _DOTTED_VAT.sub("iva", fold(text))
    return bool(PRICE_TALK.search(folded))


def price_talk(pair, ctx=None):
    """Si la oferta dice algo sobre el impuesto o sobre el precio («netos», «sin IVA», «más IVA»,
    «se ajustarán»): en sus documentos (si están a mano), en lo que el modelo citó y en el dato o la
    explicación del modelo. Con eso el precio del Portal no se presume final con IVA (reverificación
    de T-257, decisión del Coordinador)."""
    texts = list(offer_citations(pair))
    texts += [r.get("dato") or "" for r in conditions_of(pair)]
    offer_text = getattr(ctx, "offer_text", None) if ctx is not None else None
    for document in getattr(offer_text, "documents", None) or []:
        for page in getattr(document, "pages", None) or []:
            texts.append(page.get("text", "") if isinstance(page, dict)
                         else getattr(page, "text", ""))
    return any(_talks_about_price(t) for t in texts if t)


def _pages_of(ctx):
    """Los textos de las páginas de la oferta, o `None` si no están a mano."""
    offer_text = getattr(ctx, "offer_text", None) if ctx is not None else None
    texts = [page.get("text", "") if isinstance(page, dict) else getattr(page, "text", "")
             for document in getattr(offer_text, "documents", None) or []
             for page in getattr(document, "pages", None) or []]
    return texts or None


def offer_says(text, ctx):
    """Si `text` (el «dato» que el modelo escribió para una condición) está en los documentos de la
    oferta, sin acentos ni mayúsculas y con los espacios colapsados (T-285, D-283-6, d). Sin las
    páginas a mano no se puede saber: cuenta como que lo dice (la regla no decide)."""
    needle = " ".join(fold(text).split()).strip(" «»\"'.;,")
    if not needle:
        return False
    pages = _pages_of(ctx)
    if pages is None:
        return True
    return any(needle in " ".join(fold(page).split()) for page in pages)


# Lo que dice un «dato» que solo cuenta que la oferta no dice nada sobre la condición (T-285,
# H-285-3): frases de ausencia, no negaciones de contenido. «No consta», «no se menciona», «no se
# encontró», «sin mención», «ningún documento lo menciona»… Una negación de lo que la oferta hace
# («no cumple», «no acepta», «rechaza», «limita», «fija») no es ausencia y frena la regla.
_SAYS_NOTHING = re.compile(
    r"\b(?:no (?:consta|figura|aparece|surge|hay (?:mencion|referencia|nada|ningun\w*)"
    r"|(?:se )?(?:menciona|indica|refiere|detecta|observa|encuentra|encontro|hace referencia"
    r"|dice nada|trae nada|contiene nada)\w*)"
    r"|sin (?:mencion|referencia|dato|nada)|nada (?:en contra|al respecto)"
    r"|ningun (?:documento|texto|pasaje)\b[^.]*\b(?:menciona|dice|contradice|trae|contiene))")
_SAYS_SOMETHING = re.compile(
    r"\b(?:no (?:cumpl\w*|acept\w*|mantien\w*|respet\w*|ofrec\w*|incluy\w*|cotiz\w*)"
    r"|incumpl\w*|rechaz\w*|limit\w*|fij\w*|establec\w*|reduc\w*|excluy\w*|condicion\w* a|"
    r"modific\w*|reserv\w*|exced\w*)")


def only_says_nothing(record, ctx):
    """Si el «dato» de la condición `record` cuenta solo que la oferta no dice nada sobre ella
    (T-285, D-283-6 d y H-285-3): la condición vino «no_consta» del modelo, el dato es una frase de
    ausencia (`_SAYS_NOTHING`) y no una negación de contenido (`_SAYS_SOMETHING`), y su texto no está
    en ningún documento de la oferta. Cualquier otro dato frena la ausencia, como antes de T-285."""
    text = record.get("dato") or ""
    model = record.get("resultado_modelo") or record.get("resultado")
    folded = fold(text)
    return (model == "no_consta" and bool(_SAYS_NOTHING.search(folded))
            and not _SAYS_SOMETHING.search(folded) and not offer_says(text, ctx))


# Las dudas que frenan la ausencia y el IVA (D-257-2, D-257-3): el contraste no corroboró, partes sin
# leer, una cita que no se ubicó, textos que se contradicen, o una «duda» sin motivo.
DOUBTFUL = ("sin_corroborar", "lectura_incompleta", "sin_cita", "contradiccion", "duda",
            "externo", "no_se_pudo_leer")


def names_tax(text):
    """Si el texto (de una condición o del requisito) nombra el impuesto que va en el precio."""
    return bool(TAX.search(fold(text)))


def vetoed(text):
    """Si el texto del requisito nombra un documento o un dato, o es un tope o la garantía
    (`_NOT_ABSENCE`): nunca se cumple por ausencia, aunque el modelo lo proponga (REQ-207; plan 028,
    «Ausencia»). Es el veto que se conserva de la lista cerrada de T-257."""
    return bool(_NOT_ABSENCE.search(fold(text)))


def literal_in(quote, text):
    """Si `quote` está letra por letra en `text` (con los espacios colapsados, sin tocar mayúsculas ni
    acentos): la comprobación de la cita de la propuesta de ausencia (REQ-207). Una cita vacía no
    está."""
    needle = " ".join((quote or "").split())
    return bool(needle) and needle in " ".join((text or "").split())


def offer_citations(pair):
    """Los textos de la oferta que el sistema ubicó para el par: los del resultado, los de cada grupo
    y los de cada condición."""
    combined = pair.combined
    texts = [c.text for c in getattr(combined, "citations", None) or []]
    for group in getattr(pair, "groups", None) or []:
        texts += [c.text for c in getattr(group, "citations", None) or []]
    for item in conditions_of(pair):
        cite = item.get("cita")
        if isinstance(cite, dict) and cite.get("tipo") == "oferta":
            texts.append(cite.get("texto", ""))
    return texts


def unverified(pair):
    """Por qué no se puede verificar la ausencia ni aplicar el IVA (D-257-2, D-257-3), o `""`: el
    contraste rechazó una conclusión del modelo, la lectura está incompleta, una cita no se ubicó,
    hay una duda, un grupo concluyó, o el modelo citó un texto de la oferta (en el grupo o en una
    condición)."""
    combined = pair.combined
    if not complete(combined):
        return "la lectura de la oferta está incompleta"
    if combined.doubt in DOUBTFUL or combined.proposed:
        return "hay un texto dudoso o el contraste no corroboró una conclusión"
    if any(getattr(g, "result", "") in ("cumple", "no_cumple")
           for g in getattr(pair, "groups", None) or []):
        return "el modelo concluyó con un texto de la oferta"
    if offer_citations(pair):
        return "el modelo citó un texto de la oferta sobre el requisito"
    return ""


def conditions_of(pair):
    """Las condiciones que revisó el modelo para el par, ya controladas por el sistema (REQ-104):
    las del grupo que sostiene el resultado (el que concluyó lo mismo que el par) o, si ninguno, las
    del primer grupo que las tiene. Lista vacía si no hay (salida anterior a `evaluacion-v6` o un
    par que no leyó el modelo)."""
    combined = getattr(pair, "combined", None)
    wanted = (getattr(combined, "proposed", "") or getattr(combined, "outcome", "")) if combined \
        else ""
    by_group = getattr(pair, "conditions", None) or {}
    first = []
    for group in getattr(pair, "groups", None) or []:
        records = by_group.get(group.index) or []
        if not records:
            continue
        if group.result == wanted:
            return [dict(r) for r in records]
        first = first or records
    return [dict(r) for r in first]


def complete(combined):
    """La lectura de la oferta fue completa: sin páginas sin leer, sin documentos sin lectura y con
    todos los grupos leídos."""
    return not getattr(combined, "unread_warning", False)


def contradicted(pair):
    """Si algo de la oferta contradice el requisito: un grupo o una condición concluyó «no cumple»
    (también uno que el contraste no corroboró)."""
    combined = pair.combined
    if combined.outcome == "no_cumple" or combined.proposed == "no_cumple":
        return True
    if any(getattr(g, "result", "") == "no_cumple" for g in getattr(pair, "groups", None) or []):
        return True
    return any((r.get("resultado_modelo") or r.get("resultado")) == "no_cumple"
               for r in conditions_of(pair))


def documents_read(ctx):
    """Los títulos de los documentos de la oferta que se leyeron (para decir qué se leyó)."""
    offer_text = getattr(ctx, "offer_text", None)
    if offer_text is None:
        return []
    return [d.document.title for d in offer_text.documents]


def record(name, **extra):
    """El registro del criterio en `facts` (P6): cuál, qué decisión literal lo fija y la versión de
    las reglas."""
    return {"nombre": name, "decision": DECISIONS[name],
            "version_reglas": settings.ASSESSMENT_RULES_VERSION, **extra}


def absence_note(titles, what=""):
    """La explicación de un «cumple» por ausencia: qué se leyó y que ninguno lo contradice."""
    read = ", ".join(f"«{t}»" for t in titles) if titles else "todos los documentos de la oferta"
    subject = f" {what}" if what else ""
    return (f"Cumple por ausencia{subject}: se leyeron todos los documentos de la oferta ({read}) "
            "y ninguno lo contradice.")
