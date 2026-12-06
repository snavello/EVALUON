"""Las cuentas entre cifras las hace el código, con las dos cifras citadas (REQ-210; ADR-0091;
T-391; constitución P3).

Catálogo corto de tres tipos, detectados sobre el texto del requisito:

1. **Porcentaje de la garantía sobre el total** (`cuenta_garantia_porcentaje`): el pliego fija la
   garantía como un porcentaje del total cotizado. Se cubre solo cuando la garantía **no** es un dato
   del Portal (si lo es, la compara `portal_facts._guarantee_comparison` y esta regla no actúa). El
   total sale del Portal (`Datum.citation()`); el monto de la garantía, de un texto ubicado de la oferta.
2. **Tope en módulos del pagaré** (`cuenta_pagare_modulos`): el monto del pagaré contra N módulos por
   el valor del módulo. El valor del módulo solo se toma del texto del requisito (pliego); sin esa
   fuente citada no se calcula (no se adivina ni se toma de una norma).
3. **Plazos en días** (`cuenta_plazo_dias`): el plazo que fija el pliego contra el que ofrece la oferta,
   en la misma unidad (corridos u hábiles); las unidades distintas no se convierten. Si la oferta no
   trae un plazo único en sus textos citados, la regla no actúa (lo rige el pliego, `absence.py`).

Cada cifra lleva su fuente (pliego, Portal u oferta) y su cita. Se calcula con `Decimal`, con la
tolerancia de un centavo de `portal_facts`. Un monto rotulado como prima, premio, impuesto o sellado
no es el monto de la garantía; un número de cláusula, de póliza, de expediente o un año no es un
monto. Si falta una cifra o su cita, no se calcula: el punto queda sin determinar y la explicación
dice cuál falta (REQ-210). `facts["cuenta"]` guarda el tipo, las cifras, la operación y el resultado.

La regla va antes de `portal_facts.rule` (ver `rules.py`) y solo actúa con sus tres tipos; lo demás
sigue la cadena como antes.
"""

import re
from dataclasses import replace
from decimal import Decimal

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

# Lo que se dice cuando las únicas cifras de los textos citados son de otro concepto.
ROTULATED = ("Las únicas cifras que figuran en los textos citados están rotuladas como prima, "
             "premio, impuesto u otro concepto, y no son el monto de la garantía.")
# Los motivos de duda con los que la regla puede decir qué cifra falta. Con otro motivo (lectura
# incompleta, cita que no se ubicó, contradicción...) lo que falta puede ser otra cosa y el par sigue
# como lo dejó la lectura.
OPEN_DOUBTS = ("", combine.NO_DATA, combine.DOUBT)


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


def _requirement_cite(text):
    text = " ".join((text or "").split())
    return {"texto": text if len(text) <= CLIP else text[:CLIP].rstrip() + "…"}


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


# --- Montos de la oferta leídos por código ----------------------------------------------------

# Lo que antecede a un número que NO es un monto: el de una póliza, un expediente, una resolución o
# un CUIT (un número con puntos que se parece a un monto). Solo rige sin el signo `$`.
_IDENTIFIER_BEFORE = re.compile(
    r"\b(?:poliza|polizas|expediente|exp|pagare|licitacion|contratacion|resolucion|disposicion"
    r"|decreto|ley|cuit|cuil|certificado|endoso|solicitud|orden)\b\W{0,4}"
    r"(?:(?:n[°ºo]\.?|nro\.?|numero|num\.?)\W{0,3})?$")
_USD = re.compile(r"\b(?:usd|dolares?|u\$s|us\$)\b|u\$s")
_ARS = re.compile(r"\b(?:ars|pesos)\b")


def _currency_near(text, match):
    before = fold(text[max(match.start() - 14, 0):match.start()])
    after = fold(text[match.end():match.end() + 14])
    if _USD.search(before) or re.match(r"^\W{0,3}(?:usd|dolares?|u\$s)\b", after):
        return "USD"
    if _ARS.search(before) or re.match(r"^\W{0,3}(?:pesos|ars)\b", after) or match.group(1):
        return "ARS"
    return ""


def read_amounts(text):
    """Los montos de `text` como `[(literal, Decimal, otro_concepto, moneda)]`, con el mismo criterio
    que `portal_facts.amounts` (sin números de cláusula) y además sin los números de póliza, de
    expediente y similares. `otro_concepto` es `True` si está rotulado como prima, premio, impuesto,
    sellado, etc. (`portal_facts._other_concept`). `literal` es el número tal cual está en el texto."""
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
        found.append((token, value, portal_facts._other_concept(text, match),
                      _currency_near(text, match)))
    return found


def _offer_amount(pair, name):
    """El único monto de la oferta que se lee de sus textos ubicados: `(cifra, moneda, motivo)`. La
    cifra es `None` si falta o si no es una sola; `motivo` dice por qué. Si lo único que hay son
    cifras rotuladas como prima, premio, impuesto o similar, el motivo lo dice (`ROTULATED`)."""
    candidates, rotulated = {}, False
    for found in _offer_texts(pair):
        for literal, value, other, currency in read_amounts(found.text):
            if other:
                rotulated = True
                continue
            candidates.setdefault(value, (literal, currency, found))
    if not candidates:
        why = (f" {ROTULATED}" if rotulated else " Ningún texto citado de la oferta trae un monto.")
        return None, "", f"falta el {name} de la oferta con su cita.{why}"
    if len(candidates) > 1:
        shown = "; ".join(ar(v) for v in sorted(candidates))
        return None, "", (f"hay más de un monto posible para el {name} en los textos citados de la "
                          f"oferta ({shown}) y el sistema no elige uno.")
    value, (literal, currency, found) = next(iter(candidates.items()))
    return _figure(name, value, literal, SOURCE_OFFER, _offer_cite(found)), currency, ""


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

def _may_report_missing(combined, why=""):
    """Si la regla puede dejar el par sin determinar por una cifra que falta: solo cuando ya estaba
    sin determinar por falta de dato, o cuando lo único que hay son cifras de otro concepto (un premio
    no es la garantía, aunque el modelo haya concluido con él). Una conclusión de la lectura con otras
    citas o un motivo distinto (lectura incompleta, contradicción) no se pisa."""
    if ROTULATED in why:
        return True
    return combined.outcome == combine.OUT_NO_DETERMINADO and combined.doubt in OPEN_DOUBTS


def _facts(combined, rule, kind, figures, operation, result, **extra):
    cuenta = {"tipo": kind, "cifras": figures, "operacion": operation, "resultado": result, **extra}
    return {**combined.facts, "regla": rule, "cuenta": cuenta}


def _undetermined(combined, rule, kind, figures, missing, question):
    """No se calculó: el punto queda sin determinar y la explicación dice qué falta."""
    return replace(
        combined, outcome=combine.OUT_NO_DETERMINADO, doubt=combine.NO_DATA, ask=True,
        question=question, explanation=f"No se pudo hacer la cuenta: {missing}",
        facts=_facts(combined, rule, kind, figures, "", NOT_CALCULATED, faltante=missing))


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
                     _requirement_cite(text))
    figures = [pliego]
    missing = []
    total = _portal_total(ctx.offer)
    if total is None:
        missing.append("falta el total ofertado, que el Portal no informa para esta oferta.")
    else:
        figures.append(total[0])
    amount, currency, why = _offer_amount(pair, name)
    if amount is None:
        missing.append(why)
    else:
        figures.append(amount)
    if missing:
        text_missing = " ".join(missing)
        if not _may_report_missing(combined, text_missing):
            return None
        return _undetermined(
            combined, RULE_PERCENT, TYPE_PERCENT, figures, text_missing,
            f"El pliego fija la garantía en el {_plain(percent)} % del total cotizado: "
            "¿cuál es el monto de la garantía que ofrece la oferta y cuál su total? "
            f"{text_missing[0].upper() + text_missing[1:]}")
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
_CAP = re.compile(r"\btope\b|\bhasta\b|\bmaxim\w+|\bno (?:podra|puede|debera) (?:super|exced)\w*"
                  r"|\bno (?:mayor|superior)\b|\bno super\w+|\bnunca (?:super|exced)\w*")


def _module_value(folded):
    for pattern in _MODULE_VALUE:
        match = pattern.search(folded)
        if match:
            value = portal_facts._parse_amount(match.group(1))
            if value is not None:
                return match.group(1), value
    return None


def _modules_rule(pair, ctx, text):
    folded = fold(text)
    if "pagare" not in folded or not _CAP.search(folded):
        return None
    count = _MODULES.search(folded)
    if count is None:
        return None
    modules = Decimal(count.group(1).replace(".", ""))
    combined = pair.combined
    name = "monto del pagaré"
    figures = [_figure("cantidad de módulos del tope", modules, count.group(1), SOURCE_PLIEGO,
                       _requirement_cite(text), unit="módulos")]
    missing = []
    module = _module_value(folded)
    if module is None:
        missing.append("falta el valor del módulo: el requisito no lo dice y el sistema no lo toma "
                       "de otra fuente sin cita.")
    else:
        figures.append(_figure("valor del módulo", module[1], module[0], SOURCE_PLIEGO,
                               _requirement_cite(text)))
    portal = portal_facts.read(ctx.offer, portal_facts.GARANTIA, text, [])
    portal_cites = []
    if len(portal) == 1:
        datum = portal[0]
        amount = _figure(name, datum.value, ar(datum.value), SOURCE_PORTAL, datum.citation())
        currency, found, why = "", None, ""
        portal_cites = [datum.citation()]
    else:
        amount, currency, why = _offer_amount(pair, name)
        found = None if amount is None else _located_of(pair, amount)
    if amount is None:
        missing.append(why)
    else:
        figures.append(amount)
    if missing:
        text_missing = " ".join(missing)
        if not _may_report_missing(combined, text_missing):
            return None
        return _undetermined(
            combined, RULE_MODULES, TYPE_MODULES, figures, text_missing,
            f"El pliego topea el pagaré en {count.group(1)} módulos: ¿cuál es el valor del módulo "
            f"y el monto del pagaré de la oferta? {text_missing[0].upper() + text_missing[1:]}")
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
    r"(?<![\d.,])(\d{1,4})\s*\)?\s*dias(?:\s+(habiles administrativos|habiles|corridos|calendario"
    r"|naturales|administrativos|laborables))?\b")
_UNITS = {"habiles": "hábiles", "administrativos": "hábiles", "laborables": "hábiles",
          "habiles administrativos": "hábiles", "corridos": "corridos", "calendario": "corridos",
          "naturales": "corridos"}
_DAYS_SUBJECT = re.compile(r"\bplazos?\b|\bvigencia\b|\bvalidez\b")
_MAXIMUM = re.compile(
    r"\bmaxim\w+|\bno (?:mayor|superior|mas) (?:a|de|que)\b|\bno (?:podra|puede) (?:super|exced)\w*"
    r"|\ba mas tardar\b|\bdentro de\b|\bplazos? de (?:entrega|ejecucion|cumplimiento)\b"
    r"|\bhasta\b")
_MINIMUM = re.compile(
    r"\bminim\w+|\bno (?:menor|inferior) (?:a|de|que)\b|\bal menos\b|\bpor lo menos\b"
    r"|\bmantener(?:se)? (?:la |su )?oferta\b|\bmantenimiento de (?:la )?oferta\b|\bvalidez\b")


def _days_in(text):
    """Los plazos en días de `text`: `{(días, unidad): literal}`; la unidad es `corridos`, `hábiles`
    o `` (el texto no la dice)."""
    found = {}
    for match in _DAYS.finditer(fold(text)):
        unit = _UNITS.get(match.group(2), "")
        found.setdefault((int(match.group(1)), unit), match.group(0))
    return found


def _unit_note(unit):
    return "" if unit else " (no dice si son corridos o hábiles)"


def _days_literal(days, unit):
    return f"{days} días" + (f" {unit}" if unit else "")


def _days_rule(pair, ctx, text):
    if not _DAYS_SUBJECT.search(fold(text)):
        return None
    required = _days_in(text)
    if len(required) != 1:
        return None
    (req_days, req_unit), _ = next(iter(required.items()))
    combined = pair.combined
    figures = [_figure("plazo que fija el pliego", req_days, _days_literal(req_days, req_unit),
                       SOURCE_PLIEGO, _requirement_cite(text), unit=req_unit)]
    offered = {}
    for found in _offer_texts(pair):
        for key in _days_in(found.text):
            offered.setdefault(key, found)
    if len(offered) != 1:
        # Sin un plazo único de la oferta no hay cuenta ni se dice que falta una cifra: un plazo que la
        # oferta no dice lo rige el pliego («cumple por ausencia», `absence.py`, ADR-0058), y con dos
        # plazos distintos en los textos citados el sistema no elige. La cadena sigue como hoy.
        return None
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
    folded = fold(text)
    maximum, minimum = bool(_MAXIMUM.search(folded)), bool(_MINIMUM.search(folded))
    operation = f"oferta {off_days} contra pliego {req_days} ({req_unit})"
    mine, theirs = _days_literal(off_days, off_unit), _days_literal(req_days, req_unit)
    if off_days == req_days:
        return _concluded(
            combined, RULE_DAYS, TYPE_DAYS, figures, operation, COINCIDE,
            f"El plazo ofrecido, {mine}, es el que fija el pliego, {theirs}.", offer=found)
    if maximum == minimum:
        reason = (f"el pliego fija {theirs} y la oferta {mine}; el sistema no puede saber si el "
                  "plazo del pliego es un máximo o un mínimo.")
        return _undetermined(
            combined, RULE_DAYS, TYPE_DAYS, figures, reason,
            f"¿El plazo de {theirs} del pliego es un máximo o un mínimo? La oferta ofrece {mine}.")
    within = off_days <= req_days if maximum else off_days >= req_days
    word = "máximo" if maximum else "mínimo"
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
    """La regla de `rules.py` (antes de `portal_facts.rule`): hace la cuenta de uno de los tres tipos
    cuando el requisito la pide y devuelve el resultado nuevo del par, o `None` si el requisito no es
    de ninguno de los tres o si no corresponde actuar (la cadena sigue como antes)."""
    text = getattr(pair.text, "opening", None) or pair.text.text
    for build in (_modules_rule, _percent_rule, _days_rule):
        decided = build(pair, ctx, text)
        if decided is not None:
            return decided
    return None
