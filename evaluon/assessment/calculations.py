"""Las cuentas entre cifras las hace el código, con las dos cifras citadas (REQ-210; ADR-0091;
T-391; constitución P3).

Catálogo corto de tres tipos, detectados sobre el texto del requisito:

1. **Porcentaje de la garantía sobre el total** (`cuenta_garantia_porcentaje`): el pliego fija la
   garantía como un porcentaje del total cotizado. Se cubre solo cuando la garantía **no** es un dato
   del Portal (si lo es, la compara `portal_facts._guarantee_comparison` y esta regla no actúa). El
   total sale del Portal (`Datum.citation()`); el monto de la garantía, de un texto ubicado de la oferta.
2. **Tope en módulos del pagaré** (`cuenta_pagare_modulos`): el monto del pagaré contra N módulos por
   el valor del módulo. El valor del módulo solo se toma del texto del requisito (pliego); sin esa
   fuente citada no se calcula (no se adivina ni se toma de una norma). Solo se compara un pagaré: la
   garantía del Portal debe ser un pagaré, o el texto de la oferta hablar de un pagaré y no de una póliza.
3. **Plazos en días** (`cuenta_plazo_dias`): el plazo que fija el pliego contra el que ofrece la oferta,
   en la misma unidad (corridos u hábiles) y del mismo concepto (entrega, mantenimiento de la oferta,
   pago...); las unidades distintas no se convierten. Si la oferta no trae un plazo de ese concepto,
   la regla no actúa (lo rige el pliego, `absence.py`).

Cada cifra lleva su fuente (pliego, Portal u oferta) y su cita. Se calcula con `Decimal`, con la
tolerancia de un centavo de `portal_facts`.

**Identificación positiva (decisión del Coordinador, 2026-12-06).** Una cifra de la oferta entra a una
cuenta solo si en su misma oración o renglón lleva un rótulo de una lista cerrada que dice qué es
(`GUARANTEE_LABELS`, `PROMISSORY_LABELS`; para los plazos, `SUBJECTS`; para la dirección,
`MAXIMUM_EXPRESSIONS` y `MINIMUM_EXPRESSIONS`). Lo que no tiene rótulo positivo no es una cifra: no se
toma por descarte. Ante la duda no se calcula. Si falta una cifra, hay más de una con valores distintos,
o no se puede saber la dirección de un plazo o de un tope, no se calcula y `facts["cuenta"]` lo dice
(`no_se_calculo`, con el motivo en `faltante`): el par queda sin determinar si ya lo estaba por falta de
dato; si la lectura ya había concluido, su resultado no se cambia y solo se guarda la huella de que la
cuenta no se hizo. `facts["cuenta"]` guarda el tipo, las cifras, la operación y el resultado.

La regla va antes de `portal_facts.rule` (ver `rules.py`) y solo actúa con sus tres tipos; lo demás
sigue la cadena como antes.
"""

import re
from dataclasses import replace
from decimal import Decimal
from typing import NamedTuple

from evaluon.assessment import combine, portal_facts
from evaluon.assessment.externals import fold

RULE_PERCENT = "cuenta_garantia_porcentaje"
RULE_MODULES = "cuenta_pagare_modulos"
RULE_DAYS = "cuenta_plazo_dias"

TYPE_PERCENT = "porcentaje_garantia"
TYPE_MODULES = "tope_modulos_pagare"
TYPE_DAYS = "plazo_en_dias"

SOURCE_PLIEGO = "pliego"
SOURCE_PORTAL = "portal"
SOURCE_OFFER = "oferta"

COINCIDE = "coincide"
DIFIERE = "difiere"
NOT_CALCULATED = "no_se_calculo"

CLIP = 300

# Los tipos de cuenta que la regla hace. El tercero (plazos en días, `_days_rule`) está APAGADO en esta
# feature: las verificaciones de `specs/028-el-sistema-resuelve-lo-que-puede-leer/verificacion/T-391.md`
# siguieron encontrando conclusiones firmes con un «N días» de otra cosa («entrega de muestras dentro de
# 5 días» frente al plazo de entrega de los bienes; «pedido mínimo por lote, con entrega en 30 días»
# tomado como plazo mínimo), y el sistema prefiere no calcular a proponer con la cifra equivocada
# (constitución P3). Pasa a la lista de revisión. El código y sus tests se conservan: para reactivarlo
# basta sumar `TYPE_DAYS` aquí (los tests lo activan con `monkeypatch`).
ACTIVE_TYPES = (TYPE_PERCENT, TYPE_MODULES)

# Lo que se dice cuando las únicas cifras de los textos citados son de otro concepto.
ROTULATED = ("Las únicas cifras que figuran en los textos citados están rotuladas como prima, "
             "premio, impuesto u otro concepto, y no son el monto de la garantía.")
# Los motivos de duda con los que la regla puede dejar el par sin determinar por una cifra que falta.
# Con otro motivo (lectura incompleta, cita que no se ubicó, contradicción...) lo que falta puede ser
# otra cosa y el par sigue como lo dejó la lectura.
OPEN_DOUBTS = ("", combine.NO_DATA, combine.DOUBT)


# --- Las listas cerradas (un solo lugar) ------------------------------------------------------
# Todas se aplican sobre el texto sin acentos ni mayúsculas (`fold`).

# Qué rótulo hace que un importe sea el monto de la garantía: tiene que estar en la misma oración o
# renglón y a no más de `LABEL_REACH` caracteres antes del importe, sin otro número en el medio.
GUARANTEE_LABELS = (
    r"suma asegurada", r"monto asegurado", r"capital asegurado", r"importe asegurado",
    r"suma garantizada", r"monto garantizado", r"importe garantizado",
    r"(?:monto|importe|valor|suma) de (?:la |esta )?\bgarantia\b",
    r"garantiza\b[^\d$]{0,40}?\b(?:la suma|el monto|el importe)(?: de)?",
    r"asegura(?:n)?\b[^\d$]{0,30}?\b(?:la suma|el monto|el importe)(?: de)?",
    r"\bgarantia\b[^\d$:]{0,60}?\b(?:por|asciende a)\b"
    r"(?: la suma| el monto| un monto| el importe| un importe)?(?: de)?",
    r"\bgarantia\b[^\d$:]{0,50}:",
)
PROMISSORY_LABELS = (
    r"pagare\b[^\d$:]{0,60}?\bpor\b(?: la suma| el monto| un monto| el importe| un importe)?(?: de)?",
)
LABEL_REACH = 40
# Lo que, entre el rótulo y el importe (o delante del importe), lo vuelve de otro concepto: no es la
# garantía aunque haya un rótulo de garantía antes («premio total» no es la garantía).
OTHER_CONCEPT_WORDS = re.compile(
    r"\b(?:premios?|primas?|cuotas?|costos?|gastos?|franquicias?|deducibles?|sellados?|impuestos?"
    r"|iva|tasas?|comisi\w+|recargos?|intereses|abonar|pagar|pago|honorarios|derechos|cargos?)\b")
# Lo que sigue a un número y lo vuelve una magnitud o una cantidad, no un importe.
_MAGNITUDE_AFTER = re.compile(r"^\s*(?:millon|millones|mil\b|miles|billon|billones|mm\b)")

# Sujetos de un plazo en esta feature: solo dos, cada uno con su lista cerrada de frases. La frase del
# sujeto tiene que estar pegada a la cifra de días (a no más de `SUBJECT_REACH` caracteres) en la misma
# oración, tanto en el requisito como en la oferta, y las dos tienen que ser del MISMO sujeto. Todo otro
# plazo (garantía técnica, pago, firma del contrato, presentación, impugnación, notificación...) no se
# calcula en esta feature.
SUBJECTS = {
    "entrega": (r"\bentrega\w*", r"\bprovision\b", r"\bplazo de ejecucion\b",
                r"\bprestacion del servicio\b"),
    "mantenimiento de la oferta": (
        r"\bmantenimiento de (?:la |su )?oferta\b", r"\bmanten\w+ (?:la |su )?oferta\b",
        r"\bvalidez de (?:la |su )?oferta\b", r"\bvigencia de (?:la |su )?oferta\b"),
}
SUBJECT_REACH = 40
# Una oración que nombra otro plazo u otro origen de cómputo junto al sujeto no es candidata: «garantía
# de mantenimiento de oferta ... vigencia N días» es la vigencia del instrumento, no el mantenimiento de
# la oferta.
OTHER_PERIOD_WORDS = (
    r"\bgarantias?\b", r"\bpagos?\b", r"\bpagar\w*", r"\babonar\w*", r"\bfactur\w*", r"\bfirma\b",
    r"\bcontratos?\b", r"\borden de compra\b", r"\bpresent\w+", r"\bimpugn\w+", r"\bnotific\w+",
    r"\badjudic\w+", r"\bconsultas?\b", r"\baclaraci\w+", r"\bperfeccion\w+", r"\breclamos?\b",
    r"\bobservaci\w+", r"\bpoliza\b", r"\bcaucion\b",
)
# Las clases de garantía que un rótulo puede nombrar: si el rótulo nombra una que el requisito no
# nombra, ese importe no es el de la garantía que pide el requisito.
# Calificativos de la garantía que el sistema reconoce como la que pide el requisito. Cuando el rótulo es
# «garantía» seguido de un calificativo («garantía de X», «garantía del X», «garantía técnica»...), el
# importe cuenta solo si el calificativo completo (hasta «:» o «por») coincide con uno de estos de una
# clase que el requisito nombra. Un calificativo que no se reconoce no es candidato. Un rótulo sin
# calificativo («suma asegurada», «monto de la garantía:») vale. «Contragarantía» no es «garantía».
_OFFER_Q = r"(?:de |del )(?:la |su )?(?:mantenimiento(?: de (?:la |su )?oferta)?|oferta)"
_PERFORMANCE_Q = (r"(?:de |del )(?:la |el )?(?:fiel )?cumplimiento"
                  r"(?: (?:de|del) (?:la |el )?(?:contrato|obligaciones?|orden de compra))?"
                  r"|(?:de|del) contrato")
QUALIFIERS_BY_CLASS = {
    "oferta": (_OFFER_Q,),
    "cumplimiento": (_PERFORMANCE_Q,),
}
# Cómo se reconoce que el requisito pide cada clase (sobre su texto sin acentos).
REQUIREMENT_CLASSES = {
    "oferta": r"garantia de (?:la )?(?:oferta|mantenimiento)|mantenimiento de (?:la )?oferta",
    "cumplimiento": r"cumplimiento",
}
# Lo que puede seguir al calificativo sin cambiarlo («de la oferta mediante póliza», «de la oferta presentada»).
_Q_CONTINUATION = r"(?:\s+(?:mediante|constituida|emitida|presentada|otorgada|a traves|en forma|con)\b.*)?$"
# Segunda guardia (la lista de clases ajenas): un rótulo que no es «garantía» seguido de calificativo
# («suma asegurada de la póliza de cumplimiento») pero nombra una clase ajena al requisito.
GUARANTEE_OTHER_CLASSES = (
    r"\bde cumplimiento\b", r"\bde ejecucion\b", r"\bde adjudicacion\b", r"\bde anticipo\b",
    r"\bde impugnacion\b", r"\bcontragarantia\b", r"\bgarantia tecnica\b",
    r"\bde fabrica\b", r"\bde los bienes\b",
)
# Dirección: solo una expresión explícita pegada al número (antes: hasta `DIRECTION_BEFORE` caracteres
# sin otro número; después: pegada a la unidad). «Plazo de entrega» solo no es señal de máximo.
MAXIMUM_EXPRESSIONS = (
    r"maximo", r"hasta", r"dentro de", r"tope", r"a mas tardar",
    r"no (?:sera |podra ser |puede ser |debera ser |es )?(?:mayor|superior) (?:a|de|que)",
    r"no (?:podra|puede|debera|debe) (?:exceder|superar|sobrepasar)",
    r"no (?:excedera|superara|sobrepasara)",
)
MINIMUM_EXPRESSIONS = (
    r"minimo", r"al menos", r"por lo menos",
    r"no (?:sera |podra ser |puede ser |debera ser |es )?(?:menor|inferior) (?:a|de|que)",
)
MAXIMUM_AFTER = r"^\W{0,3}(?:como maximo|a lo sumo|o menos|maximo)\b"
MINIMUM_AFTER = r"^\W{0,3}(?:como minimo|o mas|minimo|por lo menos|al menos)\b"
DIRECTION_BEFORE = 45
DIRECTION_FILLER = 12
WORD_ONLY = (r"maximo", r"minimo")
DIRECTION_WORD_FILLER = 30


# --- Formato argentino ------------------------------------------------------------------------

def ar(value, places=2):
    """Un número como se escribe en los archivos: punto de miles y coma decimal."""
    text = f"{Decimal(value):,.{places}f}"
    return text.replace(",", "\0").replace(".", ",").replace("\0", ".")


def _plain(value):
    text = f"{Decimal(value):f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


# --- Cifras con su fuente y su cita -----------------------------------------------------------

def _figure(name, value, literal, source, cite, unit=""):
    return {"nombre": name, "valor": str(value), "literal": literal, "unidad": unit,
            "fuente": source, "cita": cite}


def _requirement_cite(text, anchor=None):
    """El recorte del pliego que se guarda como cita: el texto entero si cabe y, si no, un tramo de
    `CLIP` caracteres armado alrededor de la cifra (`anchor` es su expresión), no desde el comienzo."""
    flat = " ".join((text or "").split())
    if len(flat) <= CLIP:
        return {"texto": flat}
    found = re.search(anchor, flat, re.I) if anchor else None
    position = found.start() if found else 0
    start = max(0, min(position - CLIP // 2, len(flat) - CLIP))
    end = start + CLIP
    return {"texto": ("…" if start else "") + flat[start:end].strip() + ("…" if end < len(flat) else "")}


def _offer_cite(found):
    document = getattr(found, "document", None)
    return {"documento": getattr(document, "file_name", "") or getattr(document, "title", ""),
            "pagina": getattr(found, "page", None), "texto": found.text}


def _offer_texts(pair):
    """Los textos ubicados de la oferta que se leen: el campo `datos` y las citas del par."""
    seen, found = set(), []
    for item in [*(getattr(pair, "datos", None) or []), *pair.combined.citations]:
        text = getattr(item, "text", None)
        if not isinstance(text, str) or not text.strip() or id(item) in seen:
            continue
        seen.add(id(item))
        found.append(item)
    return found


def _sentences(text):
    """Las oraciones o renglones de `text` (se parte en el punto seguido, el punto y coma y el salto
    de línea; un importe como «4.819.384,48» no se parte)."""
    return [part for part in re.split(r"\n+|;|\.\s+", text or "") if part.strip()]


# --- Montos de la oferta leídos por código ----------------------------------------------------

# Lo que antecede a un número que NO es un monto: el de una póliza, un expediente, una resolución o
# un CUIT (un número con puntos que se parece a un monto). Solo rige sin el signo `$`.
_IDENTIFIER_BEFORE = re.compile(
    r"\b(?:poliza|polizas|expediente|exp|pagare|licitacion|contratacion|resolucion|disposicion"
    r"|decreto|ley|cuit|cuil|certificado|endoso|solicitud|orden)\b\W{0,4}"
    r"(?:(?:n[°ºo]\.?|nro\.?|numero|num\.?)\W{0,3})?$")
_USD = re.compile(r"\b(?:usd|dolares?|u\$s|us\$)\b|u\$s")
_ARS = re.compile(r"\b(?:ars|pesos)\b")


class Amount(NamedTuple):
    literal: str
    value: Decimal
    other: bool
    currency: str
    start: int
    end: int


def _currency_near(text, match):
    before = fold(text[max(match.start() - 14, 0):match.start()])
    after = fold(text[match.end():match.end() + 14])
    if _USD.search(before) or re.match(r"^\W{0,3}(?:usd|dolares?|u\$s)\b", after):
        return "USD"
    if _ARS.search(before) or re.match(r"^\W{0,3}(?:pesos|ars)\b", after) or match.group(1):
        return "ARS"
    return ""


def read_amounts(text):
    """Los montos de `text` como `[Amount]`, con el mismo criterio que `portal_facts.amounts` (sin
    números de cláusula) y además sin los números de póliza, de expediente y similares. `other` es
    `True` si está rotulado como prima, premio, impuesto, sellado, etc. (`portal_facts._other_concept`).
    `literal` es el número tal cual está en el texto. Que sea un monto no dice que sea la garantía:
    eso lo dice un rótulo positivo (`_guarantee_label`)."""
    found = []
    text = text or ""
    for match in portal_facts._MONEY.finditer(text):
        sign, token = match.groups()
        if not (sign or re.search(r"\.\d{3}|[.,]\d{2}$", token)):
            continue
        if portal_facts._is_clause_number(text, match):
            continue
        before = fold(text[max(match.start() - 30, 0):match.start()])
        joined = bool(re.search(r"\w-$", text[max(match.start() - 2, 0):match.start()]))
        if not sign and (joined or _IDENTIFIER_BEFORE.search(before)):
            continue
        value = portal_facts._parse_amount(token)
        if value is None:
            continue
        found.append(Amount(token, value, portal_facts._other_concept(text, match),
                            _currency_near(text, match), match.start(), match.end()))
    return found


# El importe escrito en letras que antecede al número entre paréntesis («pesos cuatro millones ... con
# 48/100 ($ 4.819.384,48)»): no cuenta entre el rótulo y el importe.
_WORDS_AMOUNT = re.compile(r"\b(?:pesos|dolares)\b[a-z ,]*?(?:con \d{1,2}/100\b)?[ ,]*\(?\s*$")


# Lo que sigue al importe y lo vuelve de otro concepto: «$ 52.000,00 de premio», «$ 52.000,00 (costo)».
# Una palabra de otro concepto seguida de un número es el rótulo del importe siguiente, no de este.
AFTER_REACH = 30
_DESCRIPTOR_AFTER = re.compile(
    r"^\s*[\(\[]?\s*(?:de |por |en concepto de |a titulo de )?" + OTHER_CONCEPT_WORDS.pattern
    + r"(?!\s*[:\-]?\s*[\d$])")


def _qualifier_ok(named, before, requirement):
    """Si el calificativo de la «garantía» del rótulo (`named`: del rótulo al importe; `before`: lo que
    antecede al rótulo) es el de la garantía que pide el requisito. Sin la palabra «garantía», o sin
    calificativo, vale; «contragarantía» nunca."""
    word = re.search(r"\bgarantia\b", named)
    if re.search(r"contra\s*$", before):
        return False
    if word is None:
        return True
    rest = named[word.end():]
    qualifier = re.split(r":|\bpor\b|\basciende\b", rest)[0].strip()
    if not qualifier:
        return True
    asked = [name for name, pattern in REQUIREMENT_CLASSES.items() if re.search(pattern, requirement)]
    return any(re.match("(?:" + q + ")" + _Q_CONTINUATION, qualifier)
               for name in asked for q in QUALIFIERS_BY_CLASS[name])


def _guarantee_label(sentence, amount, labels, requirement=""):
    """El rótulo positivo (de `labels`) que identifica a `amount` como el monto de la garantía, o
    `None`: el rótulo está en la misma oración, a no más de `LABEL_REACH` caracteres antes del importe,
    sin otro número ni otro concepto (premio, cuota, gastos...) entre ambos."""
    if _MAGNITUDE_AFTER.match(fold(sentence[amount.end:amount.end + 15])):
        return None
    if _DESCRIPTOR_AFTER.match(fold(sentence[amount.end:amount.end + AFTER_REACH])):
        return None
    prefix = _WORDS_AMOUNT.sub("", fold(sentence[:amount.start]).replace("u$s", "usd"))
    for pattern in labels:
        for match in re.finditer(pattern, prefix):
            tail = prefix[match.end():]
            if len(tail) > LABEL_REACH or re.search(r"[\d$]", tail) or OTHER_CONCEPT_WORDS.search(tail):
                continue
            named = prefix[match.start():]
            if not _qualifier_ok(named, prefix[:match.start()], requirement):
                continue  # el calificativo de la garantía no es el de la que pide el requisito
            if any(re.search(c, named) and not re.search(c, requirement)
                   for c in GUARANTEE_OTHER_CLASSES):
                continue  # el rótulo nombra otra clase de garantía que la que pide el requisito
            return match.group(0)
    return None


def _is_other_concept(sentence, amount):
    """Si el importe está rotulado como prima, premio, impuesto, etc. (explícito, aunque diga «total»)."""
    near = fold(sentence[max(amount.start - 40, 0):amount.start])
    after = fold(sentence[amount.end:amount.end + AFTER_REACH])
    return (amount.other or bool(OTHER_CONCEPT_WORDS.search(near))
            or bool(_DESCRIPTOR_AFTER.match(after)))


def _offer_amount(pair, name, thing, *, labels=GUARANTEE_LABELS + PROMISSORY_LABELS, only_form=None,
                  exclude=(), requirement=""):
    """El único monto de la oferta con rótulo de garantía en sus textos ubicados:
    `(cifra, moneda, motivo, forzado)`. La cifra es `None` si falta o si hay más de un valor; `motivo`
    dice por qué. `forzado` es `True` si lo único que hay son importes rotulados como otro concepto (un
    premio no es la garantía). `only_form` es una función que dice si un texto ubicado es de la forma
    de garantía que se compara; `exclude`, valores que no son la garantía (el total ofertado)."""
    candidates, other_only, excluded = {}, False, False
    for found in _offer_texts(pair):
        if only_form is not None and not only_form(found.text):
            continue
        for sentence in _sentences(found.text):
            for amount in read_amounts(sentence):
                label = _guarantee_label(sentence, amount, labels, fold(requirement))
                if label is None:
                    other_only = other_only or _is_other_concept(sentence, amount)
                    continue
                if amount.value in exclude:
                    excluded = True
                    continue
                candidates.setdefault(amount.value, (amount.literal, amount.currency, found))
    if len(candidates) > 1:
        shown = "; ".join(ar(v) for v in sorted(candidates))
        return None, "", (f"hay más de un importe con rótulo de {thing} en los textos "
                          f"citados de la oferta ({shown}) y el sistema no pudo saber cuál es."), False
    if not candidates:
        why = " Ninguna cifra de los textos citados de la oferta lleva un rótulo que diga que es el " \
              f"{name} (por ejemplo «suma asegurada» o «monto de la garantía»)."
        if excluded:
            why += " El único importe que lleva rótulo es el total ofertado, que no es la garantía."
        if other_only:
            why += f" {ROTULATED}"
        return None, "", f"falta el {name} de la oferta con su cita.{why}", other_only
    value, (literal, currency, found) = next(iter(candidates.items()))
    return _figure(name, value, literal, SOURCE_OFFER, _offer_cite(found)), currency, "", False


def _portal_total(offer):
    """El total ofertado del Portal como `(cifra, moneda)` o `None`."""
    data = portal_facts.PortalOfferData.objects.filter(offer=offer).first()
    if data is None or data.total is None:
        return None
    datum = portal_facts.read(offer, portal_facts.TOTAL, "", [])[0]
    figure = _figure("total ofertado", data.total, ar(data.total), SOURCE_PORTAL, datum.citation())
    return figure, _currency_code(data.currency)


def _currency_code(value):
    folded = fold(value)
    if folded in {"ars", "peso", "pesos", "pesos argentinos", "$"}:
        return "ARS"
    if folded in {"usd", "u$s", "dolar", "dolares", "dolar estadounidense", "us$"}:
        return "USD"
    return ""


# --- Los resultados ---------------------------------------------------------------------------

_CLAIMED = object()


def _facts(combined, rule, kind, figures, operation, result, **extra):
    cuenta = {"tipo": kind, "cifras": figures, "operacion": operation, "resultado": result, **extra}
    return {**combined.facts, "regla": rule, "cuenta": cuenta}


def _undetermined(combined, rule, kind, figures, missing, question):
    """No se calculó: el punto queda sin determinar y la explicación dice qué falta."""
    return replace(
        combined, outcome=combine.OUT_NO_DETERMINADO, doubt=combine.NO_DATA, ask=True,
        question=question, explanation=f"No se pudo hacer la cuenta: {missing}",
        facts=_facts(combined, rule, kind, figures, "", NOT_CALCULATED, faltante=missing))


def _not_calculated(pair, rule, kind, figures, missing, question, *, forced=False):
    """La cuenta no se puede hacer (falta una cifra, hay varias, no se sabe la dirección). Si el par ya
    estaba sin determinar por falta de dato, o `forced`, queda sin determinar con lo que falta; si la
    lectura ya había decidido otra cosa, su resultado no se cambia y solo se guarda en `facts["cuenta"]`
    que la cuenta no la hizo el sistema, con el motivo (la pantalla lo dice)."""
    combined = pair.combined
    if forced or (combined.outcome == combine.OUT_NO_DETERMINADO and combined.doubt in OPEN_DOUBTS):
        return _undetermined(combined, rule, kind, figures, missing, question)
    cuenta = {"tipo": kind, "cifras": figures, "operacion": "", "resultado": NOT_CALCULATED,
              "faltante": missing}
    pair.combined = replace(combined, facts={**combined.facts, "cuenta": cuenta})
    return _CLAIMED


def _concluded(combined, rule, kind, figures, operation, result, explanation, *, offer=None,
               portal=()):
    """«Cumple» o «no cumple» por la cuenta, con las citas de las cifras."""
    cumple = result == COINCIDE
    citations = [offer] if offer is not None else []
    return replace(
        combined, outcome=combine.OUT_CUMPLE if cumple else combine.OUT_NO_CUMPLE, doubt="",
        citations=citations, portal=list(portal), ask=False, question="", explanation=explanation,
        facts=_facts(combined, rule, kind, figures, operation, result))


def _located_of(pair, figure):
    """El texto ubicado de la oferta del que salió `figure`."""
    for found in _offer_texts(pair):
        if _offer_cite(found) == figure["cita"]:
            return found
    return None


def _capital(text):
    return text[0].upper() + text[1:]


# --- Dirección de un plazo o de un tope -------------------------------------------------------

def _direction(folded, match):
    """`"max"`, `"min"` o `None`: la dirección que dice una expresión explícita pegada al número
    (`match` es la cifra en `folded`). Sin expresión, o con las dos, no hay dirección."""
    before = folded[max(match.start() - DIRECTION_BEFORE, 0):match.start()]
    after = folded[match.end():match.end() + 30]
    def before_hit(expressions):
        # «máximo de entrega de 30 días»: la palabra «máximo» o «mínimo» admite el sujeto en el medio.
        return any(re.search(p + rf"[^\d]{{0,{DIRECTION_WORD_FILLER if p in WORD_ONLY else DIRECTION_FILLER}}}$",
                             before) for p in expressions)

    maximum = before_hit(MAXIMUM_EXPRESSIONS) or bool(re.search(MAXIMUM_AFTER, after))
    minimum = before_hit(MINIMUM_EXPRESSIONS) or bool(re.search(MINIMUM_AFTER, after))
    if maximum == minimum:
        return None
    # Una expresión contraria en cualquier parte de la oración (un mínimo y un máximo, un rango) anula.
    opposite = MINIMUM_EXPRESSIONS if maximum else MAXIMUM_EXPRESSIONS
    if any(re.search(r"\b" + p + r"\b", folded) for p in opposite):
        return None
    return "max" if maximum else "min"


def _both_directions(folded):
    """Si la oración trae una expresión de máximo y otra de mínimo (un rango, dos límites)."""
    def has(expressions):
        return any(re.search(r"\b" + p + r"\b", folded) for p in expressions)
    return has(MAXIMUM_EXPRESSIONS) and has(MINIMUM_EXPRESSIONS)


# --- Tipo 1: porcentaje de la garantía sobre el total -----------------------------------------

def _percent_rule(pair, ctx, text):
    folded = fold(text)
    if portal_facts.kind_of(text, pair.requirement) != portal_facts.GARANTIA:
        return None
    percent = portal_facts.required_percent(text)
    if (percent is None or portal_facts.amounts(text) or portal_facts._LIMIT.search(folded)
            or not portal_facts._percent_base(text)):
        return None
    if portal_facts.read(ctx.offer, portal_facts.GARANTIA, text, []):
        return None  # la garantía es un dato del Portal: la compara `portal_facts`
    combined = pair.combined
    name = "monto de la garantía"
    pliego = _figure("porcentaje de la garantía", percent, f"{_plain(percent)} %", SOURCE_PLIEGO,
                     _requirement_cite(text, r"%|por\s*ciento"))
    figures = [pliego]
    missing, forced = [], False
    total = _portal_total(ctx.offer)
    if total is None:
        missing.append("falta el total ofertado, que el Portal no informa para esta oferta.")
    else:
        figures.append(total[0])
    exclude = (Decimal(total[0]["valor"]),) if total else ()
    amount, currency, why, forced = _offer_amount(pair, name, "garantía", exclude=exclude, requirement=text)
    if amount is None:
        missing.append(why)
    else:
        figures.append(amount)
    if missing:
        text_missing = " ".join(missing)
        return _not_calculated(
            pair, RULE_PERCENT, TYPE_PERCENT, figures, text_missing,
            f"El pliego fija la garantía en el {_plain(percent)} % del total cotizado: "
            "¿cuál es el monto de la garantía que ofrece la oferta y cuál su total? "
            f"{_capital(text_missing)}", forced=forced)
    if currency and total[1] and currency != total[1]:
        return _undetermined(
            combined, RULE_PERCENT, TYPE_PERCENT, figures,
            f"el monto de la garantía está en {currency} y el total del Portal en {total[1]}: "
            "monedas distintas, el sistema no las convierte.",
            "¿En qué moneda debe compararse la garantía con el total? Las dos cifras están en "
            "monedas distintas y el sistema no las convierte.")
    expected = Decimal(total[0]["valor"]) * percent / 100
    offered = Decimal(amount["valor"])
    difference = abs(offered - expected)
    operation = f"{_plain(percent)} % de {total[0]['valor']} = {expected}"
    found = _located_of(pair, amount)
    accounts = f"{amount['literal']} es el {_plain(percent)} % de {total[0]['literal']}"
    if difference <= portal_facts.TOLERANCE:
        return _concluded(
            combined, RULE_PERCENT, TYPE_PERCENT, figures, operation, COINCIDE,
            f"{accounts} (cuenta hecha por el sistema: el {_plain(percent)} % de "
            f"{total[0]['literal']} es {ar(expected)}).", offer=found, portal=[total[0]["cita"]])
    return _concluded(
        combined, RULE_PERCENT, TYPE_PERCENT, figures, operation, DIFIERE,
        f"{amount['literal']} no es el {_plain(percent)} % de {total[0]['literal']}: ese porcentaje "
        f"es {ar(expected)} (diferencia de {ar(difference)}).", offer=found,
        portal=[total[0]["cita"]])


# --- Tipo 2: tope en módulos del pagaré -------------------------------------------------------

_MODULES = re.compile(r"(\d[\d.]*)\s*\)?\s*modulos?\b")
_MODULE_VALUE = (
    re.compile(r"valor (?:unitario )?(?:del|de cada|de un|por) modulo\b[^\d$]{0,40}?"
               r"(?:\$\s*|pesos\s*)(\d[\d.]*(?:,\d{1,2})?)"),
    re.compile(r"(?:\$\s*|pesos\s*)(\d[\d.]*(?:,\d{1,2})?)\s*(?:por|cada)\s*modulo\b"),
)


def _module_value(folded):
    for pattern in _MODULE_VALUE:
        match = pattern.search(folded)
        if match:
            value = portal_facts._parse_amount(match.group(1))
            if value is not None:
                return match.group(1), value
    return None


def _is_promissory_text(text):
    """El texto ubicado habla de un pagaré y no de una póliza o un seguro de caución."""
    folded = fold(text)
    return "pagare" in folded and not re.search(r"\bpoliza\b|\bcaucion\b", folded)


def _modules_rule(pair, ctx, text):
    if "pagare" not in fold(text):
        return None
    count, sentence = None, ""
    for part in _sentences(text):
        count = _MODULES.search(fold(part))
        if count:
            sentence = fold(part)
            break
    if count is None:
        return None
    modules = Decimal(count.group(1).replace(".", ""))
    figures = [_figure("cantidad de módulos del tope", modules, count.group(1), SOURCE_PLIEGO,
                       _requirement_cite(text, r"m[oó]dulos?"), unit="módulos")]
    direction = _direction(sentence, count)
    if direction != "max":
        why = ("el pliego fija un mínimo de módulos, no un tope, y el sistema no lo calcula."
               if direction == "min" else
               "la frase del pliego no dice con una expresión explícita (hasta, tope, no supere...) "
               "que los módulos sean un tope.")
        return _not_calculated(
            pair, RULE_MODULES, TYPE_MODULES, figures, why,
            f"El pliego nombra {count.group(1)} módulos para el pagaré: ¿es un tope o un mínimo? "
            f"{_capital(why)}")
    name = "monto del pagaré"
    missing, forced = [], False
    folded = fold(text)
    module = _module_value(folded)
    if module is None:
        missing.append("falta el valor del módulo: el requisito no lo dice y el sistema no lo toma "
                       "de otra fuente sin cita.")
    else:
        figures.append(_figure("valor del módulo", module[1], module[0], SOURCE_PLIEGO,
                               _requirement_cite(text, r"m[oó]dulo")))
    portal = portal_facts.read(ctx.offer, portal_facts.GARANTIA, text, [])
    portal_cites, found, amount, currency, why = [], None, None, "", ""
    if len(portal) == 1 and "forma pagare" in fold(portal[0].text):
        datum = portal[0]
        amount = _figure(name, datum.value, ar(datum.value), SOURCE_PORTAL, datum.citation())
        portal_cites = [datum.citation()]
    else:
        amount, currency, why, forced = _offer_amount(pair, name, "pagaré", only_form=_is_promissory_text,
                                                      requirement=text)
        found = None if amount is None else _located_of(pair, amount)
        if amount is None and len(portal) == 1:
            why += " La garantía que informa el Portal no es un pagaré."
    if amount is None:
        missing.append(why)
    else:
        figures.append(amount)
    if missing:
        text_missing = " ".join(missing)
        return _not_calculated(
            pair, RULE_MODULES, TYPE_MODULES, figures, text_missing,
            f"El pliego topea el pagaré en {count.group(1)} módulos: ¿cuál es el valor del módulo "
            f"y el monto del pagaré de la oferta? {_capital(text_missing)}", forced=forced)
    combined = pair.combined
    cap = modules * module[1]
    offered = Decimal(amount["valor"])
    operation = f"{modules} módulos x {module[1]} = {cap}; pagaré {offered}"
    figures_text = f"{count.group(1)} módulos de {module[0]} ({ar(cap)})"
    if offered <= cap:
        return _concluded(
            combined, RULE_MODULES, TYPE_MODULES, figures, operation, COINCIDE,
            f"El pagaré es de {amount['literal']}, dentro del tope de {figures_text}: "
            f"{count.group(1)} x {module[0]} es {ar(cap)} (cuenta hecha por el sistema).",
            offer=found, portal=portal_cites)
    return _concluded(
        combined, RULE_MODULES, TYPE_MODULES, figures, operation, DIFIERE,
        f"El pagaré es de {amount['literal']} y supera el tope de {figures_text} en "
        f"{ar(offered - cap)}.", offer=found, portal=portal_cites)


# --- Tipo 3: plazos en días -------------------------------------------------------------------

_DAYS = re.compile(
    r"(?<![\d.,])(\d{1,4})\s*\)?\s*(?:\(\s*[a-z ]+\s*\)\s*)?dias(?:\s+(habiles administrativos|habiles|corridos|calendario"
    r"|naturales|administrativos|laborables))?\b")
_UNITS = {"habiles": "hábiles", "administrativos": "hábiles", "laborables": "hábiles",
          "habiles administrativos": "hábiles", "corridos": "corridos", "calendario": "corridos",
          "naturales": "corridos"}


def _subject_of(folded, match):
    """El sujeto del plazo de una oración: el único de `SUBJECTS` cuya frase está pegada a la cifra
    (`match`), sin ninguna palabra de otro plazo (`OTHER_PERIOD_WORDS`) y sin que otro sujeto aparezca en
    la oración. `None` si no hay uno solo."""
    if any(re.search(p, folded) for p in OTHER_PERIOD_WORDS):
        return None
    found = set()
    for name, phrases in SUBJECTS.items():
        for phrase in phrases:
            for hit in re.finditer(phrase, folded):
                gap = (match.start() - hit.end() if hit.end() <= match.start()
                       else hit.start() - match.end())
                if gap <= SUBJECT_REACH:
                    found.add(name)
    anywhere = {name for name, phrases in SUBJECTS.items()
                if any(re.search(p, folded) for p in phrases)}
    return next(iter(found)) if len(found) == 1 and anywhere == found else None


def _days_in(sentence):
    """Los plazos en días de una oración: `[(días, unidad, texto, match, oración sin acentos)]`; la
    unidad es `corridos`, `hábiles` o `` (el texto no la dice)."""
    folded = fold(sentence)
    return [(int(m.group(1)), _UNITS.get(m.group(2), ""), m.group(0), m, folded)
            for m in _DAYS.finditer(folded)]


def _unit_note(unit):
    return "" if unit else " (no dice si son corridos o hábiles)"


def _days_literal(days, unit):
    return f"{days} días" + (f" {unit}" if unit else "")


def _days_rule(pair, ctx, text):
    required = [item for part in _sentences(text) for item in _days_in(part)]
    if len({(d, u) for d, u, *_ in required}) != 1:
        return None
    req_days, req_unit, _, req_match, req_sentence = required[0]
    if len(_DAYS.findall(req_sentence)) != 1 or re.search(r"\bentre\b", req_sentence):
        return None  # dos cifras de días en la oración (un mínimo y un máximo) o un rango «entre ... y ...»
    subject = _subject_of(req_sentence, req_match)
    if subject is None:
        return None  # el plazo no es de uno de los dos sujetos que el sistema calcula
    combined = pair.combined
    figures = [_figure("plazo que fija el pliego", req_days, _days_literal(req_days, req_unit),
                       SOURCE_PLIEGO, _requirement_cite(text, r"\d+\s*\)?\s*d[ií]as"), unit=req_unit)]
    offered = {}
    for found in _offer_texts(pair):
        for part in _sentences(found.text):
            figures_here = _days_in(part)
            if len(figures_here) != 1:
                continue  # una sola cifra de días por oración
            days, unit, _, match, folded = figures_here[0]
            if _subject_of(folded, match) == subject:
                offered.setdefault((days, unit), found)
    if not offered:
        # Sin un plazo de ese concepto en la oferta no hay cuenta ni se dice que falta una cifra: un plazo
        # que la oferta no dice lo rige el pliego («cumple por ausencia», `absence.py`, ADR-0058).
        return None
    if len(offered) > 1:
        shown = "; ".join(_days_literal(d, u) for d, u in sorted(offered))
        return _not_calculated(
            pair, RULE_DAYS, TYPE_DAYS, figures,
            f"hay más de un plazo del mismo sujeto en los textos citados de la oferta ({shown}) y el "
            "sistema no pudo saber cuál es.",
            f"El pliego fija {_days_literal(req_days, req_unit)}: ¿cuál de los plazos de la oferta "
            f"({shown}) es el que corresponde?")
    (off_days, off_unit), found = next(iter(offered.items()))
    figures.append(_figure("plazo que ofrece la oferta", off_days, _days_literal(off_days, off_unit),
                           SOURCE_OFFER, _offer_cite(found), unit=off_unit))
    if off_unit != req_unit:
        reason = (f"el pliego fija {_days_literal(req_days, req_unit)}{_unit_note(req_unit)} y la "
                  f"oferta {_days_literal(off_days, off_unit)}{_unit_note(off_unit)}: unidades "
                  "distintas, el sistema no las convierte.")
        return _undetermined(
            combined, RULE_DAYS, TYPE_DAYS, figures, reason,
            "¿Los días del pliego y los de la oferta son de la misma clase (corridos u hábiles)? "
            f"Dicen: {reason}")
    operation = f"oferta {off_days} contra pliego {req_days} ({req_unit})"
    mine, theirs = _days_literal(off_days, off_unit), _days_literal(req_days, req_unit)
    if off_days == req_days and not _both_directions(req_sentence):
        return _concluded(
            combined, RULE_DAYS, TYPE_DAYS, figures, operation, COINCIDE,
            f"El plazo ofrecido, {mine}, es el que fija el pliego, {theirs}.", offer=found)
    direction = _direction(req_sentence, req_match)
    if direction is None:
        reason = (f"el pliego fija {theirs} y la oferta {mine}; el pliego no dice con una expresión "
                  "explícita (máximo, no mayor a, mínimo, no menor a...) si ese plazo es un máximo o "
                  "un mínimo.")
        return _not_calculated(
            pair, RULE_DAYS, TYPE_DAYS, figures, reason,
            f"¿El plazo de {theirs} del pliego es un máximo o un mínimo? La oferta ofrece {mine}.")
    within = off_days <= req_days if direction == "max" else off_days >= req_days
    word = "máximo" if direction == "max" else "mínimo"
    if within:
        return _concluded(
            combined, RULE_DAYS, TYPE_DAYS, figures, operation, COINCIDE,
            f"El plazo ofrecido, {mine}, respeta el {word} de {theirs} que fija el pliego.",
            offer=found)
    return _concluded(
        combined, RULE_DAYS, TYPE_DAYS, figures, operation, DIFIERE,
        f"El plazo ofrecido, {mine}, no respeta el {word} de {theirs} que fija el pliego.",
        offer=found)


# --- La regla ---------------------------------------------------------------------------------

def rule(pair, ctx):
    """La regla de `rules.py` (antes de `portal_facts.rule`): hace la cuenta de uno de los tipos activos
    (`ACTIVE_TYPES`) cuando el requisito la pide y devuelve el resultado nuevo del par, o `None` si el
    requisito no es de ninguno o si no corresponde actuar (la cadena sigue como antes). Cuando es de uno
    de los tipos y no puede calcular sobre una lectura que ya concluyó, deja `facts["cuenta"]` con
    `no_se_calculo` en `pair.combined` y devuelve `None`: el resultado de la lectura no cambia. Un
    requisito de plazo no lo toca mientras el tipo de plazos esté apagado."""
    text = getattr(pair.text, "opening", None) or pair.text.text
    builders = ((TYPE_MODULES, _modules_rule), (TYPE_PERCENT, _percent_rule), (TYPE_DAYS, _days_rule))
    for kind, build in builders:
        if kind not in ACTIVE_TYPES:
            continue
        decided = build(pair, ctx, text)
        if decided is _CLAIMED:
            return None
        if decided is not None:
            return decided
    return None
