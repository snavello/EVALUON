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

T-415 (A1, A3): `says_part_absent` (el dato del modelo que niega la parte misma) y `strong_price_talk` (las
formas fuertes de lo que la oferta dice del impuesto o del precio: con una, el criterio del IVA no rige; sin
ninguna y con una mención, la parte del IVA pasa a las partes impuestas).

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


def _price_texts(pair, ctx=None, *, comments=True):
    """Los textos donde se busca lo que la oferta dice del impuesto o del precio: lo que el modelo citó, el dato de
    cada condición (con `comments`; sin él, solo los que no son un comentario del modelo que niega, ver
    `_is_model_comment`) y los documentos de la oferta (si están a mano)."""
    texts = list(offer_citations(pair))
    texts += [r.get("dato") or "" for r in conditions_of(pair)
              if comments or not _is_model_comment(r, ctx)]
    offer_text = getattr(ctx, "offer_text", None) if ctx is not None else None
    for document in getattr(offer_text, "documents", None) or []:
        for page in getattr(document, "pages", None) or []:
            texts.append(page.get("text", "") if isinstance(page, dict)
                         else getattr(page, "text", ""))
    return [t for t in texts if t]


def price_talk(pair, ctx=None):
    """Si la oferta dice algo sobre el impuesto o sobre el precio («netos», «sin IVA», «más IVA»,
    «se ajustarán»): en sus documentos (si están a mano), en lo que el modelo citó y en el dato o la
    explicación del modelo. Con eso el precio del Portal no se presume final con IVA (reverificación
    de T-257, decisión del Coordinador)."""
    return any(_talks_about_price(t) for t in _price_texts(pair, ctx))


# T-415 (A3): el criterio de la Comisión sobre el IVA («el precio cotizado en el Portal se toma como precio final
# con IVA incluido, salvo que la oferta diga lo contrario») sigue frenado por una FRASE concreta que dice que el
# precio no es final. La lista es corta y cerrada (corrección de la verificación: una lista amplia frenaba por
# textos que no hablan del precio cotizado, como la prima de una póliza); lo demás que nombra el impuesto (la
# condición del oferente frente al IVA) no frena el criterio, pero tampoco lo aplica solo: la parte que nombra el
# impuesto pasa por la revisión dirigida de las partes impuestas (`imposed.py`), que es la segunda barrera.
#
# 1. Cerca del impuesto (`iva`, `impuestos`, `tributos`; 3 palabras a cada lado, misma oración): «más», «+», «sin»,
#    «aparte», «adicional(es)», «adicionar…/adiciona», «sumar…», «agregar…» (no «agregado»), «añadir…», «neto»,
#    «excluido», «excluye(n)», «discriminado», «antes», «previo(s)», «anterior(es)», y «no» con «inclu…»; además
#    «no se incluye(n)» en la misma oración que el impuesto, a cualquier distancia.
# 2. Cerca de un sustantivo de precio (`precio`, `cotización`, `importe`, `valores`, `tarifa`; 5 palabras a cada lado,
#    misma oración): «ajust…», «actualiz…», «redetermin…», «index…», «reajust…», «variable(s)», «sujeto a revisión»,
#    «neto».
_TAX_WORD = re.compile(r"iva|impuestos?|tributos?")
_STRONG_NEAR_TAX = re.compile(
    r"mas|[+]|sin|aparte|adicionales?|adiciona\w*|adicionar\w*|sumar\w*|agregar\w*|anadir\w*|anadira|net[oa]s?"
    r"|excluid[oa]s?|excluyen?|discriminad[oa]s?|antes|previos?|anteriores?")
_NO_INCLUDE_SENTENCE = re.compile(r"\bno se incluyen?\b")
_PRICE_WORD = re.compile(r"precios?|cotizacion|cotizaciones|importes?|valores|tarifas?")
_STRONG_NEAR_PRICE = re.compile(
    r"\b(?:ajust\w*|actualiz\w*|redetermin\w*|index\w*|reajust\w*|variables?|netos?|sujet[oa]s? a revision)\b")
_TAX_WINDOW = 3
_PRICE_WINDOW = 5
# Solo el punto y el punto y coma cortan: el salto de línea de una página puede partir la oración («no incluyen
# / IVA»).
_SENTENCE = re.compile(r"[.;]+")


def _is_model_comment(record, ctx):
    """Si el dato de la condición es un comentario del modelo que cuenta que no halló nada (no un texto de la
    oferta): `says_no_content` o la negación de la parte misma (`says_part_absent`, A1)."""
    return bool(says_no_content(record, ctx) or says_part_absent(record, record.get("condicion", ""), ctx))


def _strong_text(text):
    folded = _DOTTED_VAT.sub("iva", fold(text or ""))
    folded = re.sub(r"\bimpuesto al valor agregado\b", "iva", folded)
    for sentence in _SENTENCE.split(folded):
        words = re.findall(r"[^\W_]+|[+]", sentence)
        taxed = False
        for index, word in enumerate(words):
            if _TAX_WORD.fullmatch(word):
                taxed = True
                near = words[max(index - _TAX_WINDOW, 0):index] + words[index + 1:index + _TAX_WINDOW + 1]
                if any(_STRONG_NEAR_TAX.fullmatch(w) for w in near) or (
                        "no" in near and any(w.startswith("inclu") for w in near)):
                    return True
            elif _PRICE_WORD.fullmatch(word):
                near = words[max(index - _PRICE_WINDOW, 0):index + _PRICE_WINDOW + 1]
                if _STRONG_NEAR_PRICE.search(" ".join(near)):
                    return True
        if taxed and _NO_INCLUDE_SENTENCE.search(sentence):
            return True
    return False


def strong_price_talk(pair, ctx=None):
    """Si lo que la oferta dice del impuesto o del precio trae alguna forma fuerte (`_STRONG_NEAR_TAX`,
    `_STRONG_NEAR_PRICE`): con una, el precio del Portal no se presume final con IVA y todo queda como antes de T-415.
    Sin ninguna (y con alguna mención, `price_talk`), el IVA del Portal pasa por la revisión de las partes
    impuestas. Los comentarios del modelo que niegan no cuentan como lo que dice la oferta."""
    return any(_strong_text(t) for t in _price_texts(pair, ctx, comments=False))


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
    "futuro futuros"
).split())
_SUBJUNCTIVE = frozenset(
    "condicione condicionen limite limiten modifique modifiquen altere alteren supedite supediten afecte "
    "afecten restrinja restrinjan sea este tenga posea revista".split())


# La puntuación que un dato de negación no puede traer (comas, puntos y coma, dos puntos, paréntesis, barras,
# guiones, puntos interiores, saltos de línea).
_PUNCTUATION = re.compile(r"[,;:()/\[\]{}\n\-.!?¿¡]")


def _pure_negative(folded):
    """Si el dato (sin acentos ni mayúsculas) es solo la negación cerrada de arriba, sin nada más."""
    text = folded.strip().strip("«»\"' ").rstrip(".").strip()
    text = re.sub(r", (?=(?:ni|o|u) )", " ", text)
    if _PUNCTUATION.search(text):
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


# T-415 (A1, REQ-214): el comentario del modelo sobre una parte que el pliego impone puede ser la negación de la
# parte misma («No hay texto en la oferta que declare explícitamente que los precios son fijos e inamovibles»).
# Rige solo para una parte que ya pasó la compuerta de `imposed.form_of`, sin cita; todo lo demás sigue como antes
# (`_pure_negative` no se afloja). El dato vale si empieza con un comienzo de negación de `_NEGATIVE_START`, no tiene
# la puntuación de `_PUNCTUATION`, no está en los documentos de la oferta y **cada** palabra que sigue es del
# vocabulario cerrado de la negación pura (`_OBJECT_WORDS`, `_SUBJUNCTIVE`), o una palabra del texto de la propia
# parte, o una palabra de «decir» de `_SAYING_WORDS`. Una negación o una reserva (`_NOT_FROM_PART`: «no», «sin»,
# «salvo»…) nunca vale, aunque la parte la traiga. Cualquier otra palabra: no rige.
_SAYING_WORDS = frozenset(
    "declare declaren declara declaran declaracion declaraciones explicita explicitas explicito explicitos "
    "explicitamente expresa expresas expreso expresos expresamente texto textos mencion menciones mencione "
    "mencionen indique indiquen diga digan manifieste manifiesten clausula clausulas oferta ofertas documento "
    "documentos presentacion apartado que se es son sea sean sera seran".split())
# Lo que el dato tiene que decir para ser el de una ausencia de la parte y no su contradicción («No hay precios
# fijos» dice que la oferta no tiene precios fijos): una palabra de «decir» del medio (`_CORE_SAYING`) o un verbo de
# decir en el comienzo de la negación (`_SAYING_START`).
_CORE_SAYING = frozenset(
    "declare declaren declara declaran declaracion declaraciones explicita explicitas explicito explicitos "
    "explicitamente expresa expresas expreso expresos expresamente texto textos mencion menciones mencione "
    "mencionen indique indiquen diga digan manifieste manifiesten clausula clausulas presentacion".split())
_SAYING_START = re.compile(
    r"(?:(?:la oferta|los documentos|el portal|la documentacion) no (?:menciona|indica|dice)(?:n)?"
    r"|no (?:se )?(?:menciona|indica|consta)(?:n)?) ")
_NOT_FROM_PART = frozenset(
    "no ni sin nunca jamas tampoco salvo excepto pero aunque sino mas menos solo solamente unicamente".split())
_WORD_OR_SIGN = re.compile(r"[^\W_]+|%")


def says_part_absent(record, part_text, ctx):
    """Si el «dato» de una condición de la lectura del modelo es la negación de la parte `part_text` misma
    (T-415, A1; ver arriba): un comentario del modelo, no un texto de la oferta, que no dice nada más que la
    parte negada. Sin las páginas a mano no se puede saber: no cuenta."""
    text = record.get("dato") or ""
    model = record.get("resultado_modelo") or record.get("resultado")
    if model in ("cumple", "no_cumple") or not text.strip():
        return False
    folded = fold(text).strip().strip("«»\"' ").rstrip(".").strip()
    if _PUNCTUATION.search(folded) or offer_says(text, ctx):
        return False
    match = re.match(r"(?:" + _NEGATIVE_START + r") (.+)$", folded)
    if not match:
        return False
    part_words = set(_WORD_OR_SIGN.findall(fold(part_text or ""))) - _NOT_FROM_PART
    words = _WORD_OR_SIGN.findall(match.group(1))
    for word in words:
        if word in _NOT_FROM_PART or not (word in _OBJECT_WORDS or word in _SUBJUNCTIVE
                                          or word in _SAYING_WORDS or word in part_words):
            return False
    if not (_SAYING_START.match(folded) or any(word in _CORE_SAYING for word in words)):
        return False
    # Lo que la oferta «dice» (`_SAYS_SOMETHING`), sin las palabras de la propia parte («fijos» es de la parte).
    rest = " ".join(w for w in words if w not in part_words)
    return bool(words) and not _SAYS_SOMETHING.search(rest)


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
