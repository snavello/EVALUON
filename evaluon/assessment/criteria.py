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
IMPOSED = "parte_impuesta_verificada"

DECISIONS = {
    IVA: "2026-10-12, «Precio del Portal = final con IVA»",
    ABSENCE: "2026-10-12, «Cumple por ausencia, con fundamento»",
    IMPOSED: "2026-12-06, «Sí, cumplida» (REQ-214, ADR-0094)",
}
NOTES = {
    IVA: ("Criterio de la Comisión (2026-10-12): el precio cotizado en el Portal se toma como "
          "precio final con IVA incluido, salvo que la oferta diga lo contrario."),
}

# El impuesto que el pliego pide incluido en el precio.
TAX = re.compile(r"\biva\b|alicuotas?|impuestos?|tributos?")

# T-257, reverificación (decisión del Coordinador, estricta): la ausencia rige solo si la ORACIÓN
# ENTERA del requisito es una de estas formas cerradas (patrones de oración completa sobre el texto
# sin acentos, sin el número de la cláusula y sin el punto final), nunca por palabras sueltas:
# - la prohibición de condicionar la oferta;
# - el plazo de mantenimiento de la oferta, con su cómputo y su prórroga automática.
_LEGAL = r"(?:(?:de acuerdo con|conforme(?: a| con)?|segun) [^.]*?, )?"
_SUBJECT = r"(?:(?:los|las|el|la) (?:oferentes?|proponentes?) )?"
# Tercera pasada (Q1, Q2, Q13): el complemento de «condicionadas a …» no admite otra exigencia
# (sin coma, sin «y»/«e», sin otro verbo de lo que pide el pliego, hasta 80 caracteres), y el plazo es
# un número (en letras o en cifras), no un texto libre.
_OTHER_VERB = (r"(?:cotiz|deber|debe|presentar|indic|inform|acompan|adjunt|ofrec|ofert|inclu|expres"
               r"|mantener|mantendr|establez|fij|consign|detall|suscrib|firm|entreg|acredit)\w*")
_COMPLEMENT = (r"(?: a (?=[a-z ]{1,80}$)(?!(?:.*\s)?(?:y|e)\s)(?!(?:.*\s)?" + _OTHER_VERB + r"\b)"
               r"[a-z ]+?)?")
_NUMBER = (r"(?:(?:uno|un|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece"
           r"|catorce|quince|veinte|veinticinco|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta"
           r"|noventa|cien|ciento|y) ){1,4}(?:\(\d+\) )?|\d+ ")
_DAYS = (r"(?:(?:un |el )?(?:plazo|termino|lapso) de )?(?:" + _NUMBER + r")dias"
         r"(?: corridos| habiles(?: administrativos)?)?")
_FROM = (r"(?:,? (?:contados?|computados?) (?:a partir|desde) (?:de )?(?:la fecha (?:del|de) |el |la )?"
         r"(?:acto de )?apertura(?: de (?:las )?ofertas)?|,? desde (?:la fecha (?:del|de) |el |la )?"
         r"(?:acto de )?apertura(?: de (?:las )?ofertas)?)?")
ABSENCE_FORMS = {
    "condicionar": [
        re.compile(r"no se (?:aceptaran|admitiran|consideraran|tomaran en cuenta)(?: las)? ofertas"
                   r"(?: que (?:esten|se encuentren))? condicionadas" + _COMPLEMENT),
        re.compile(r"(?:la|las) ofertas? no (?:podra|podran|debera|deberan) (?:estar|ser|encontrarse)"
                   r" condicionadas?" + _COMPLEMENT),
        re.compile(r"(?:el|los) (?:oferentes?|proponentes?) no (?:podra|podran) condicionar (?:su|sus|la"
                   r"|las) ofertas?" + _COMPLEMENT),
    ],
    "mantenimiento": [
        # el plazo de mantenimiento con su cómputo
        re.compile(_LEGAL + _SUBJECT + r"(?:(?:debera|deberan) )?(?:mantener|mantendra|mantendran)"
                   r"(?: y garantizar)?(?:, en (?:el|los) casos? que corresponda,)? (?:la validez de )?"
                   r"(?:su|sus|la|las) ofertas? (?:por|durante) " + _DAYS + _FROM),
        re.compile(r"(?:la validez de )?(?:la|las) ofertas? se mantendr(?:a|an) (?:por|durante) "
                   + _DAYS + _FROM),
        re.compile(r"el dia de (?:la )?apertura quedara excluido del computo del plazo"),
        # su prórroga automática, y la voluntad de no renovarla (que solo usa quien quiere)
        re.compile(r"(?:la|las) ofertas? se considerar(?:a|an) prorrogadas? automaticamente(?: por un"
                   r" (?:lapso|plazo|periodo) igual(?: al inicial)?)?(?: y asi sucesivamente)?"),
        re.compile(r"(?:si el oferente no manifestara [a-z ,]+?, )?se producira la prorroga"
                   r" automatica(?: por un (?:lapso|plazo|periodo) igual al inicial)?"),
        re.compile(r"si el oferente (?:quisiera|deseara|decidiera) manifestar su voluntad de no renovar"
                   r" [a-z0-9 ,()]+"),
    ],
}
# Lo que le pasa a la oferta que no cumple, dicho al final de la prohibición («, bajo apercibimiento de
# desestimar …»): es la consecuencia, no otro pedido, y no se mira al comparar con la forma (T-401).
# Lista CERRADA de cierres: el verbo (o el sustantivo) de desestimar, su objeto y nada más; cualquier otra
# palabra después, y no se quita.
_CONSEQUENCE = re.compile(
    r",? (?:bajo apercibimiento|so pena) de (?:desestimar|desestimacion|rechazar|rechazo|descartar|descarte"
    r"|desechar)(?: por esa causal)?(?: de)?(?: la oferta| la propuesta| la presentacion)?"
    r"(?: en cuestion)?(?: sin mas tramite)?$")
_CLAUSE_NUMBER = re.compile(r"^\s*(?:\d+(?:\.\d+)*\.?\s*)+")
_SENTENCES = re.compile(r"(?<!\d)\.\s+(?=[a-z0-9])")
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
# Lo que la oferta puede decir sobre el precio y que frena el criterio del IVA (D-257-3; T-401): SOLO lo que dice
# lo contrario del criterio de la Comisión del 2026-10-12 («el precio cotizado en el Portal se toma como precio
# final con IVA incluido, salvo que la oferta diga lo contrario») o condiciona el precio. Lista cerrada: «más
# IVA», «+ IVA», «sin IVA / impuestos», «no incluye(n) IVA / impuestos», «IVA no incluido», «neto(s)», «neto de
# IVA», «antes de impuestos», «excluye IVA / impuestos» y el ajuste o condicionamiento del precio (ajuste,
# actualización, revisión, variación, indexación, redeterminación, «sujeto a», «condicionado a»).
PRICE_TALK = re.compile(
    r"\bmas (?:el )?(?:iva|impuestos?)\b|\+ ?(?:el )?iva\b|\bsin (?:el |los )?(?:iva|impuestos?)\b"
    r"|\bno (?:incluy\w+|comprend\w+|contempl\w+) (?:el |los |ni )?(?:iva|impuestos?)\b"
    r"|\b(?:iva|impuestos?) (?:no incluid\w+|aparte|a parte|adicional\w*)\b"
    r"|\bnet[oa]s?\b|\bantes de (?:el |los )?(?:iva|impuestos?)\b|\bexcluy\w+ (?:el |los )?(?:iva|impuestos?)\b")
# T-401 (G7): toda mención del impuesto (IVA, impuestos, gravámenes, tributos, alícuota) en un texto de la oferta o
# en un dato del modelo frena, salvo que la oración entera sea una mención neutra o confirmatoria de una lista
# CERRADA. Cualquier negación o palabra de adición en la oración la saca de la lista. El ajuste o el
# condicionamiento («ajust-», «actualiz-», «redetermin-», «index-», «sujet- a», «condicionad- a», «variación»)
# frena siempre, salvo que la oración nombre la garantía, la póliza o la suma asegurada y no nombre el precio, la
# oferta, la cotización, el importe, el valor ni el total.
_CONDITIONING = re.compile(
    r"\bajust\w*|\bactualiz\w*|\bredetermin\w*|\bindex\w*|\bsujet[oa]s? a\b|\bcondicionad[oa]s? a\b|\bvariaci\w*")
_GUARANTEE = re.compile(r"\bgarantia\w*|\bpoliza\w*|\bsuma asegurada\b")
_PRICE_WORD = re.compile(r"\bprecios?\b|\boferta\w*|\bcotiz\w*|\bimportes?\b|\bvalor\w*|\btotal\w*")
_TAX_WORD = re.compile(r"\b(?:iva|impuestos?|gravamen\w*|tributos?|alicuotas?)\b")
_NOT_NEUTRAL = re.compile(
    r"\b(?:no|sin|ni|excluy\w*|exent\w*|libre|adicion\w*|mas|sum\w*|aparte|separad\w*|discriminad\w*|cargo"
    r"|cuenta|fuera|luego|salvo|pero|antes|neto\w*)\b|\+")
_N = r"[a-z]+"
_NEUTRAL = tuple(re.compile(p) for p in (
    r"(?:" + _N + r" ){0,8}(?:con )?iva incluido",
    r"(?:(?:los|las|el|la) )?(?:precios?|importes?|valores?|montos?|cotizaciones)(?: " + _N + r"){0,8}? "
    r"(?:incluyen?|con) (?:el |los )?(?:iva|impuestos?)(?: incluidos?)?",
    r"(?:precios?|importes?|valores?|montos?) final(?:es)? con (?:el )?iva",
    r"(?:" + _N + r" ){0,4}responsable inscripto(?: en (?:el )?iva)?",
    r"condicion (?:frente al|ante el|ante) iva[: ]*(?:" + _N + r" ?){1,4}",
    r"(?:" + _N + r" ){0,2}(?:alicuota (?:del )?)?iva[ :]*\d+(?:[.,]\d+)? ?%?",
    # la repetición literal del criterio de la Comisión
    r"los precios en el portal se consideran finales e incluyen impuestos salvo indicacion contraria"
    r"(?:, la cual no consta en la oferta)?",
))
_NEUTRAL_CRITERION = _NEUTRAL[-1]
# «I.V.A.», «I. V. A.»: la sigla con puntos se lee como «iva» antes de buscar (tercera pasada, Q7).
_DOTTED_VAT = re.compile(r"\bi\s*\.\s*v\s*\.\s*a\b\.?")
_SENTENCE_END = re.compile(r"[.;\n]+")


def _neutral_sentence(sentence):
    """Si la oración (sin acentos ni mayúsculas) es una mención neutra o confirmatoria del impuesto de la lista
    cerrada `_NEUTRAL`. La frase literal del criterio se acepta entera; el resto, sin negación ni adición."""
    if _NEUTRAL_CRITERION.fullmatch(sentence):
        return True
    if _NOT_NEUTRAL.search(sentence):
        return False
    return any(pattern.fullmatch(sentence) for pattern in _NEUTRAL)


def _sentences_of(text):
    dotted = _DOTTED_VAT.sub("iva", (text or "").lower())
    return [" ".join(fold(part).split()) for part in _SENTENCE_END.split(dotted) if part.strip()]


def _talks_about_price(text, *, model_note=False):
    """Si el texto dice lo contrario del IVA incluido, condiciona el precio o nombra el impuesto de una forma
    que no está en la lista neutra (`_neutral_sentence`): frena. `model_note`: es un dato que escribió el modelo; la
    oración que es solo una negación pura (`_pure_negative`) no frena."""
    folded = fold(_DOTTED_VAT.sub("iva", (text or "").lower()))
    if PRICE_TALK.search(folded):
        return True
    for sentence in _sentences_of(text):
        if model_note and _pure_negative(sentence):
            continue
        if _TAX_WORD.search(sentence) and not _neutral_sentence(sentence):
            return True
        if _CONDITIONING.search(sentence) and not (
                _GUARANTEE.search(sentence) and not _PRICE_WORD.search(sentence)):
            return True
    return False


def restates_criterion(note, ctx):
    """Si el dato ENTERO que el modelo escribió para una condición del impuesto es la repetición del criterio de
    la Comisión (una sola oración neutra de la lista cerrada) o una negación pura, nombra el impuesto y no es un
    texto de los documentos de la oferta (`offer_says`). Una segunda oración o cláusula lo saca. Sin las páginas a
    mano no se puede saber: no cuenta (T-401, G7)."""
    sentences = _sentences_of(note)
    return (len(sentences) == 1 and names_tax(note)
            and (_neutral_sentence(sentences[0]) or _pure_negative(sentences[0]))
            and not offer_says(note, ctx))


def price_talk(pair, ctx=None):
    """Si la oferta dice algo sobre el impuesto o sobre el precio («netos», «sin IVA», «más IVA»,
    «se ajustarán»): en sus documentos (si están a mano), en lo que el modelo citó y en el dato o la
    explicación del modelo. Con eso el precio del Portal no se presume final con IVA (reverificación
    de T-257, decisión del Coordinador)."""
    texts = list(offer_citations(pair))
    notes = [r.get("dato") or "" for r in conditions_of(pair)]
    offer_text = getattr(ctx, "offer_text", None) if ctx is not None else None
    for document in getattr(offer_text, "documents", None) or []:
        for page in getattr(document, "pages", None) or []:
            texts.append(page.get("text", "") if isinstance(page, dict)
                         else getattr(page, "text", ""))
    return (any(_talks_about_price(t) for t in texts if t)
            or any(_talks_about_price(t, model_note=True) for t in notes if t))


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
    r"|(?:se )?(?:menciona|indica|refiere|detect|observa|encuentr|encontr|hace referencia"
    r"|dice nada|trae nada|contiene nada)\w*)"
    r"|sin (?:mencion|referencia|dato|nada)|nada (?:en contra|al respecto)"
    r"|ningun (?:documento|texto|pasaje)\b[^.]*\b(?:menciona|dice|contradice|trae|contiene))")
_SAYS_SOMETHING = re.compile(
    r"\b(?:no (?:cumpl\w*|acept\w*|mantien\w*|respet\w*|ofrec\w*|incluy\w*|cotiz\w*)"
    r"|incumpl\w*|rechaz\w*|limit\w*|fij\w*|establec\w*|reduc\w*|excluy\w*|condicionad\w* a\b|"
    r"modific\w*|reserv\w*|exced\w*)")


# T-401 (G2, G6): un dato es negación pura SOLO si es una única oración con la forma cerrada «no se
# encontró / detecta / consta / acompaña … + objeto» y el objeto está hecho solo de palabras de una lista
# CERRADA (artículos, preposiciones, «ni», «o», sustantivos del tema y «que» + un subjuntivo de la lista).
# Nada de comas (salvo antes de «ni» u «o»), punto y coma, dos puntos, guiones, paréntesis, barras, puntos
# interiores ni saltos de línea. Cualquier palabra fuera de la lista (un verbo conjugado, un conector) dice
# algo. Se acepta perder algún dato legítimo: lo que no puede pasar es un falso «no dice nada».
_NEGATIVE_START = (r"(?:la oferta|los documentos|el portal|la documentacion) no (?:menciona|trae|contiene|indica"
                   r"|dice)(?:n)?|no (?:se )?(?:encontr(?:o|aron)|detect(?:o|a|an|aron)|consta(?:n)?|menciona(?:n)?"
                   r"|observa(?:n)?|advierte(?:n)?|acompana(?:n)?|figura(?:n)?|aparece(?:n)?|surge(?:n)?"
                   r"|indica(?:n)?)|no hay")
_OBJECT_WORDS = frozenset((
    "ni o u de del a al en el la los las un una lo ninguno ninguna ningun algun alguna nada otro otra "
    "otros otras sobre y"
).split()) - {"y"} | frozenset((
    "mencion menciones referencia referencias dato datos clausula clausulas ajuste ajustes condicion "
    "condiciones reserva reservas restriccion restricciones texto textos documento documentos certificado "
    "certificados portal oferta ofertas tamano empresa empresas plazo plazos precio precios pliego "
    "informacion paritario paritarios aumento aumentos adicional adicionales condicionante condicionantes "
    "cotizacion variacion variaciones cambiaria cambiarias inscripcion registro mipyme mipymes vigencia "
    "tema economica oferente actualizacion actualizaciones revision revisiones redeterminacion indexacion "
    "futuro futuros iva impuesto impuestos gravamen gravamenes tributo tributos"
).split())
_SUBJUNCTIVE = frozenset(
    "condicione condicionen limite limiten modifique modifiquen altere alteren supedite supediten afecte "
    "afecten restrinja restrinjan sea este tenga posea revista".split())


def _pure_negative(folded):
    """Si el dato (sin acentos ni mayúsculas) es solo la negación cerrada de arriba, sin nada más."""
    text = folded.strip().strip("«»\"' ").rstrip(".").strip()
    text = re.sub(r", (?=(?:ni|o|u) )", " ", text)
    if re.search(r"[,;:()/\[\]{}\n\-.!?¿¡]", text):
        return False
    match = re.match(r"(?:" + _NEGATIVE_START + r") (.+)$", text)
    if not match:
        return False
    words = match.group(1).split()
    index = 0
    while index < len(words):
        word = words[index]
        if word == "que":
            # «que» + un subjuntivo de la lista cerrado (con a lo sumo «el/la … oferente» en el medio).
            rest = words[index + 1:index + 4]
            if not any(w in _SUBJUNCTIVE for w in rest):
                return False
        elif word not in _OBJECT_WORDS and word not in _SUBJUNCTIVE:
            return False
        index += 1
    return True


def only_says_nothing(record, ctx):
    """Si el «dato» de la condición `record` cuenta solo que la oferta no dice nada sobre ella
    (T-285, D-283-6 d y H-285-3): la condición vino «no_consta» del modelo, el dato es una frase de
    ausencia (`_SAYS_NOTHING`) y no una negación de contenido (`_SAYS_SOMETHING`), y su texto no está
    en ningún documento de la oferta. Cualquier otro dato frena la ausencia, como antes de T-285."""
    text = record.get("dato") or ""
    model = record.get("resultado_modelo") or record.get("resultado")
    folded = fold(text)
    return (model == "no_consta" and bool(_SAYS_NOTHING.search(folded)) and _pure_negative(folded)
            and not _SAYS_SOMETHING.search(folded) and not offer_says(text, ctx))


# T-401 (H4): el modelo cuenta que la oferta no trae un documento («no se acompaña el certificado»). Solo
# cuenta para saber si el dato de una condición dice algo del tema (`says_no_content`), no para la ausencia.
_NOT_BROUGHT = re.compile(r"\bno se (?:acompana|adjunta|presenta|aporta|incluye|trae)\w*")


def says_no_content(record, ctx):
    """Si el «dato» de una condición de la lectura del modelo solo cuenta que no encontró nada sobre ella
    (T-401, H4): como `only_says_nothing` pero con cualquier resultado que no sea «cumple» ni «no cumple»
    (también «no determinado», que el modelo escribe cuando no puede comprobarla) y con la frase «no se
    acompaña …». Es un comentario del modelo, no un texto de la oferta: no lo es si está en sus documentos
    ni si dice algo (`_SAYS_SOMETHING`). Sin las páginas a mano no se puede saber: no cuenta."""
    text = record.get("dato") or ""
    model = record.get("resultado_modelo") or record.get("resultado")
    folded = fold(text)
    return (model not in ("cumple", "no_cumple") and bool(text.strip())
            and bool(_SAYS_NOTHING.search(folded) or _NOT_BROUGHT.search(folded))
            and _pure_negative(folded) and not _SAYS_SOMETHING.search(folded) and not offer_says(text, ctx))


# Las dudas que frenan la ausencia y el IVA (D-257-2, D-257-3): el contraste no corroboró, partes sin
# leer, una cita que no se ubicó, textos que se contradicen, o una «duda» sin motivo.
DOUBTFUL = ("sin_corroborar", "lectura_incompleta", "sin_cita", "contradiccion", "duda",
            "externo", "no_se_pudo_leer")


def names_tax(text):
    """Si el texto (de una condición o del requisito) nombra el impuesto que va en el precio."""
    return bool(TAX.search(fold(text)))


def vetoed(text):
    """Si el texto del requisito no puede cumplirse por ausencia: no es una de las formas cerradas de
    `ABSENCE_FORMS` (oración completa, sin documento ni dato: `_NOT_ABSENCE`). Desde la tercera
    reverificación de T-395 la lista cerrada de T-257 es la compuerta (decisión del Coordinador): ella decide
    QUÉ requisitos pueden ser de ausencia; el modelo y la revisión (REQ-207) solo pueden frenar, nunca
    ampliar. La ampliación a formas nuevas pasa a la lista de revisión."""
    return not by_absence(text)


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


def _sentences(text):
    """Las oraciones del texto, sin acentos, sin el número de cláusula, sin comillas y sin el punto
    final."""
    folded = fold(text).replace("«", "").replace("»", "").replace('"', "")
    out = []
    for part in _SENTENCES.split(folded):
        part = _CLAUSE_NUMBER.sub("", part).strip().rstrip(".;").strip()
        if part:
            out.append(" ".join(part.split()))
    return out


def absence_form(text):
    """El nombre de la forma cerrada (`ABSENCE_FORMS`) que tiene **cada** oración del texto, o `""`
    si alguna oración no es una forma de la lista, si mezcla dos formas, o si nombra un documento o
    un dato (`_NOT_ABSENCE`). Patrones de oración completa, no palabras sueltas."""
    folded = fold(text)
    if _NOT_ABSENCE.search(folded):
        return ""
    found = set()
    sentences = _sentences(text)
    if not sentences:
        return ""
    for sentence in sentences:
        sentence = _CONSEQUENCE.sub("", sentence)
        names = [name for name, patterns in ABSENCE_FORMS.items()
                 if any(pattern.fullmatch(sentence) for pattern in patterns)]
        if not names:
            return ""
        found.add(names[0])
    return found.pop() if len(found) == 1 else ""


def by_absence(text):
    """Si el texto (del requisito o de una condición) es negativo o supletorio de la lista cerrada:
    se cumple si la oferta no dice algo en contra (decisión del 2026-10-12)."""
    return bool(absence_form(text))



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
