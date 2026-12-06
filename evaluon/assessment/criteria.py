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
import unicodedata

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


# T-395, identificación positiva por plantillas (R1 a R8 de las reverificaciones; decisión del Coordinador,
# última ronda): una lista de lo que se excluye siempre tiene fugas, así que el requisito ENTERO tiene que
# estar hecho de oraciones de forma conocida. Un requisito puede cumplirse por ausencia solo si CADA oración
# (separada por punto, punto y coma, dos puntos, salto de línea o inciso «a)», «1.») es de una de tres
# plantillas y, quitado su marcador, queda «limpia»:
#   - prohibición: trae un marcador de `_PROHIBITION`;
#   - supletoria: trae un marcador de `_SUPPLETORY`;
#   - mantenimiento de la oferta (R62 de T-257): `_MAINTENANCE` («deberá(n) mantener [y garantizar]» la
#     oferta, «quedará excluido del cómputo del plazo»).
# Una oración que no es de ninguna plantilla (un pedido con cualquier verbo, una frase sin verbo, lo que sea)
# hace que el requisito entero NO sea de ausencia: no hace falta una lista de verbos de pedido.
# «Limpia» (sobre la oración con el marcador quitado; el futuro, sobre el texto con acentos):
#   1. ningún verbo en futuro (`_FUTURE`: -ará, -arán, -erá, -erán, -irá, -irán y los irregulares);
#   2. ninguna obligación en presente (`_PRESENT_OBLIGATION`: «debe», «tiene que», «corresponde»…);
#   3. ningún infinitivo coordinado (`_COORDINATED_INFINITIVE`: «… y cotizar», «… o declarar»);
#   4. en una prohibición, ninguna segunda negación que la vuelva un pedido (`_SECOND_NEGATION`: «sin»,
#      «prescindir», «omitir», «dejar de», «carecer», «faltar», «que no»);
#   5. el veto de documentos de T-257 (`_NOT_ABSENCE`) sobre la oración.
# 6. Un texto de más de 40 caracteres sin ningún acento no es de ausencia (sin acentos no se distingue el
#    futuro de otras formas). Se pierden prohibiciones legítimas escritas de forma rara: es el lado
#    conservador (P3).
#
# Los marcadores (sobre el texto sin acentos; los que se quitan son los de la propia frase):
_PROHIBITION = re.compile(
    r"\bno (?:se )?(?:debera|deberan|podra|podran|aceptara|aceptaran|admitira|admitiran|considerara"
    r"|consideraran|tomara|tomaran|reconocera|reconoceran|permitira|permitiran)\b"
    r"|\bse prohibe\b|\bprohibid[oa]s?\b|\bqueda(?:n)? prohibid\w*")
_SUPPLETORY = re.compile(
    r"\bse entendera\b|\bse entiende\b|\bse entenderan\b|\bse considera(?:ra|n|ran)? prorrogad\w*|\bprorrog\w*"
    r"|\bsalvo (?:manifestacion|indicacion|pacto|disposicion|prevision|estipulacion) (?:expresa )?en contrario\b"
    r"|\bde no (?:indic|manifest|expres|mencion|consign)\w*"
    r"|\ba falta de (?:indicacion|manifestacion|mencion)\b"
    r"|\bsi (?:la oferta|el oferente) no (?:indic|manifest|expres|dice|menciona)\w*")
_MAINTENANCE = re.compile(
    r"\b(?:se )?deber(?:a|an) mantener(?: y garantizar)?\b|\bquedara excluido del computo del plazo\b")
_INDIC = re.compile(r"\bindic\w*")
_FALTA = re.compile(r"\ba falta de (?:indicacion|manifestacion|mencion)\b")
# 1. El futuro, sobre el texto con acentos.
_FUTURE = re.compile(
    r"\b\w+(?:ará|arán|erá|erán|irá|irán)\b"
    r"|\b(?:tendrá|tendrán|hará|harán|pondrá|pondrán|podrá|podrán|deberá|deberán|será|serán|habrá"
    r"|habrán|dirá|dirán|vendrá|vendrán|saldrá|saldrán|querrá|querrán|sabrá|sabrán|valdrá|valdrán"
    r"|cabrá|cabrán)\b")
# 2 a 4. Sobre el texto sin acentos.
_PRESENT_OBLIGATION = re.compile(
    r"\bdeb(?:e|en)\b|\btien(?:e|en) que\b|\bcorresponde(?:n)?\b|\b(?:es|son) (?:obligatori\w*|requisito|necesari\w*)"
    r"|\bobligatori\w*|\bse (?:exige|exigen|requiere|requieren|solicita|solicitan)\b|\bexigid\w*|\ba cargo del?\b")
_COORDINATED_INFINITIVE = re.compile(r"\b(?:y|e|o|ni) \w+(?:ar|er|ir)\b")
_SECOND_NEGATION = re.compile(
    r"\bsin\b|\bprescind\w*|\bomit\w*|\bdej\w* de\b|\bcarec\w*|\bcarez\w*|\bfalt\w*|\bque no\b")
_ACCENTED = re.compile(r"[áéíóú]")
_SPLIT = re.compile(r"(?<!\d)[.;:]\s+|\s(?=[a-z]\)\s)")
_LEADING = re.compile(r"^(?:(?:[a-z]|\d+)\)\s*|\d+(?:\.\d+)*\.?\s+)")


def _plain(text):
    """El texto en minúsculas, con los espacios colapsados y los saltos de línea como fin de oración."""
    return " ".join(unicodedata.normalize("NFC", text or "").lower().replace("\n", " . ").split())


def _base(text):
    """El texto sin acentos letra por letra: mismo largo que el original, para mapear posiciones."""
    return "".join(unicodedata.normalize("NFKD", ch)[0] for ch in text)


def _pieces(text):
    """Las oraciones del texto (minúsculas con acentos), sin incisos ni numeración al comienzo."""
    out = []
    for piece in _SPLIT.split(_plain(text)):
        piece = _LEADING.sub("", piece.strip(" .;:,"))
        piece = piece.strip(" .;:,")
        if re.search(r"\w", piece):
            out.append(piece)
    return out


def _template(piece):
    """`(marcador de prohibición, oración sin marcadores con acentos, la misma sin acentos)` si la oración es
    de una plantilla, o `None`."""
    folded = _base(piece)
    spans, prohibits, found = [], False, False
    for rx in (_PROHIBITION, _SUPPLETORY, _MAINTENANCE):
        for match in rx.finditer(folded):
            spans.append(match.span())
            found = True
            prohibits = prohibits or rx is _PROHIBITION
    if not found:
        return None
    clean = list(piece)
    for a, b in spans:
        clean[a:b] = " " * (b - a)
    clean = "".join(clean)
    return prohibits, clean, _base(clean)


def marked_sentences(text):
    """Las oraciones del requisito que son de una plantilla (sin acentos ni mayúsculas): donde puede caer la
    cita de la propuesta."""
    return [_base(piece) for piece in _pieces(text) if _template(piece) is not None]


def in_marked_sentence(quote, text):
    """Si `quote` (la cita de la propuesta de ausencia) está dentro de una oración de plantilla del requisito
    (condición 3)."""
    needle = fold(quote).strip(" .;,")
    return bool(needle) and any(needle in sentence for sentence in marked_sentences(text))


def vetoed(text):
    """Si el texto del requisito nunca se cumple por ausencia, aunque el modelo lo proponga (REQ-207; plan 028,
    «Ausencia»): alguna oración no es de una plantilla (prohibición, supletoria o mantenimiento de la
    oferta), o no queda limpia (futuro, obligación en presente, infinitivo coordinado, segunda negación en
    una prohibición, documento o dato de `_NOT_ABSENCE`), o el texto no tiene acentos."""
    plain = _plain(text)
    if len(plain) > 40 and not _ACCENTED.search(plain):
        return True
    pieces = _pieces(text)
    if not pieces:
        return True
    for piece in pieces:
        found = _template(piece)
        if found is None:
            return True
        prohibits, clean, folded = found
        sentence = _base(piece)
        supplied = bool(_SUPPLETORY.search(sentence))
        if _NOT_ABSENCE.search(_INDIC.sub(" ", _FALTA.sub(" ", sentence)) if supplied else sentence):
            return True
        if _FUTURE.search(clean) or _PRESENT_OBLIGATION.search(folded):
            return True
        if _COORDINATED_INFINITIVE.search(folded):
            return True
        if prohibits and _SECOND_NEGATION.search(folded):
            return True
    return False


# La cita de la propuesta de ausencia tiene al menos tres palabras (H2 de la verificación de T-395): una
# palabra suelta («de», «ajuste») no muestra qué hace del requisito una prohibición o una regla supletoria.
MIN_QUOTE_WORDS = 3


def literal_in(quote, text):
    """Si `quote` está letra por letra en `text` (con los espacios colapsados, sin tocar mayúsculas ni
    acentos) y tiene al menos `MIN_QUOTE_WORDS` palabras: la comprobación de la cita de la propuesta de
    ausencia (REQ-207). Una cita vacía o más corta no vale."""
    needle = " ".join((quote or "").split())
    return (len(re.findall(r"\w+", needle)) >= MIN_QUOTE_WORDS
            and needle in " ".join((text or "").split()))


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
