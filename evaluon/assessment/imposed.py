"""Lo que el pliego impone y la oferta, leída completa, no contradice se da por cumplido (REQ-214; ADR-0094;
spec 028; constitución P3 y P6; T-414).

Muchos requisitos traen PARTES (condiciones) que el pliego impone y que ninguna oferta tiene por qué escribir:
«los precios serán fijos e inamovibles», «la oferta se mantiene por N días», «podrá cotizar una alternativa». El
sistema buscaba un texto de la oferta que lo confirmara, no lo encontraba y dejaba el punto sin determinar. La
ausencia de T-395 (`absence.py`) lo resuelve solo cuando el requisito ENTERO es una prohibición o una regla
supletoria. Este módulo la extiende a la parte.

Una parte (la condición del modelo) es **impuesta** si pasa una compuerta cerrada (`form_of`): una de las formas de
`FORMS` y ninguna palabra del veto (`VETO`: presentar, acompañar, declarar, indicar, constituir, acreditar, suscribir,
incluir, un documento, una garantía, una cifra a comparar con la oferta…). Ante la duda, no rige.

Rige solo si se dan **todas** estas cosas:

1. el punto está sin determinar (`no_determinado` por falta de dato; sin regla o con `portal_cubre_parte`), con la
   lectura completa (`criteria.complete`), sin una conclusión «no cumple», sin duda ni texto de la oferta que el
   modelo haya citado y que no sostenga una condición cumplida (`portal_facts.criteria_doubt`);
2. cada condición está cumplida con su fuente (`resultado = cumple`: cita ubicada, dato del Portal o cuenta) o es una
   parte impuesta;
3. cada parte impuesta no trae cita ni dato que diga algo (el dato, si lo hay, es negación pura:
   `criteria.says_no_content`);
4. la revisión dirigida de la ausencia (`ausencia-revision-v1`, la misma instrucción de T-395, sin cambios) de cada
   parte no encuentra nada que la contradiga (`absence.decide`).

El punto sale «Cumple» con `facts.regla = cumple_con_partes_impuestas` y `facts.impuestas` (cada parte con su forma,
su revisión y la cuenta de archivos leídos). Con un texto que contradice, no sale «Cumple»: queda como estaba, con la
cita a la vista (`keep`). La Comisión confirma cada punto.

T-415 (segunda vuelta de la medición), tres ajustes de la compuerta, todos cerrados (ante la duda no rige):

- A1: el dato del modelo de una parte puede ser, además de la negación pura, la negación de la parte misma
  (`criteria.says_part_absent`): «No hay texto en la oferta que declare explícitamente que los precios son fijos».
- A2: el nombre entrecomillado de un apartado del Portal admite su porcentaje en forma cerrada: «del SESENTA Y CINCO
  POR CIENTO (65%)» (números en letras de lista, el mismo número entre paréntesis; `_QUOTE_PERCENT`).
- A3: forma propia `iva_portal`: la parte «las cotizaciones deberán incluir IVA» cuando el Portal informa el precio o
  el total y el criterio de la Comisión del 2026-10-12 («el precio del Portal se toma como precio final con IVA
  incluido, salvo que la oferta diga lo contrario») rige de no ser porque la oferta nombra el impuesto sin ninguna
  forma fuerte (`criteria.strong_price_talk`). La marca la pone `portal_facts.cover`; la revisión dirigida puede
  frenarla; con «Cumple» quedan los dos criterios en `facts.criterios` y la explicación dice las dos cosas.
"""

import re
from dataclasses import dataclass, field, replace

from evaluon.assessment import absence, combine, criteria, portal_facts
from evaluon.assessment.externals import fold

RULE = "cumple_con_partes_impuestas"
FACTS_KEY = "impuestas"

# Por qué la revisión de una parte no deja «Cumple»: los de `absence.WHY`.
REASON = ("Es una imposición del pliego: rige sin que la oferta la escriba. Se busca si algún texto de la oferta "
          "dice otra cosa.")

# T-401 (G13): el mantenimiento, sin ningún patrón de texto libre.
_DAYS_N = r"(?:" + criteria._NUMBER + r")dias(?: corridos| habiles)?"
_FROM_N = (r"(?:,? (?:contados?|computados?))?(?: (?:a partir de|desde)(?: la fecha (?:del|de))?(?: el| la)?"
           r" (?:acto de )?apertura(?: de (?:las )?ofertas)?)?")
_WITHDRAW = (r"(?:salvo que|si) (?:el oferente )?(?:no )?manifestara(?: en forma (?:expresa|fehaciente))? su "
             r"voluntad de (?:no renovarla|no renovar la oferta|retirarla)(?: con una antelacion(?: minima)? de "
             + _DAYS_N + r" al vencimiento(?: de cada plazo)?)?")
_MAINTAIN = re.compile(
    r"(?:(?:el|los) oferentes? )?(?:(?:debera|deberan) mantener|mantendra|mantendran|mantener)(?: y garantizar)?"
    r" (?:su|la|sus|las) ofertas? (?:por|durante) (?:(?:el|un) (?:termino|plazo|lapso) de )?" + _DAYS_N + _FROM_N)
_EXTEND = re.compile(
    r"(?:" + _WITHDRAW + r", )?(?:(?:dicho|el) plazo se prorrogara|la oferta se considerara prorrogada)"
    r"(?: automaticamente)? por (?:(?:un|el) (?:lapso|periodo) igual al inicial|iguales periodos|periodos iguales"
    r"|" + _DAYS_N + r")(?: y asi sucesivamente)?(?:, " + _WITHDRAW + r")?")
# El nombre entrecomillado de un apartado (G14): de 1 a 4 palabras de una lista cerrada, sin coma.
_QUOTE_WORDS = frozenset("oferta ofertas alternativa alternativas variante variantes cotizacion apartado de la "
                         "el".split())


# T-415 (A2): el nombre entrecomillado de un apartado del Portal puede traer su porcentaje en forma cerrada: «del
# sesenta y cinco por ciento (65%)». Los números en letras son los de esta lista, «y» une la decena con la
# unidad, «del» o «al» lo preceden y el mismo porcentaje va entre paréntesis con dígitos y «%». Sin coma.
_UNITS = {"uno": 1, "un": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7,
          "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14,
          "quince": 15, "veinte": 20, "veinticinco": 25}
_TENS = {"treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60, "setenta": 70, "ochenta": 80,
         "noventa": 90}
_NUMBER_WORD = r"(?:" + "|".join(sorted([*_UNITS, *_TENS, "cien", "ciento", "y"], key=len, reverse=True)) + r")"
_QUOTE_PERCENT = re.compile(r"(?:(?:del|al) )?((?:" + _NUMBER_WORD + r" )+)por ciento \((\d{1,3}) ?%\)")


def _words_value(words):
    """El valor (entero) de un número en letras de la lista cerrada, o `None` si no es uno."""
    total = 0
    if words and words[0] in ("cien", "ciento"):
        total, words = 100, words[1:]
        if not words:
            return total
    if len(words) == 1 and (words[0] in _UNITS or words[0] in _TENS):
        return total + _UNITS.get(words[0], _TENS.get(words[0]))
    if len(words) == 3 and words[0] in _TENS and words[1] == "y" and 1 <= _UNITS.get(words[2], 0) <= 9:
        return total + _TENS[words[0]] + _UNITS[words[2]]
    return None


def _quotes_are_closed(text):
    """Si cada nombre entrecomillado del texto tiene de 1 a 4 palabras de `_QUOTE_WORDS` y ninguna coma, con a lo
    sumo un porcentaje en forma cerrada (`_QUOTE_PERCENT`: en letras y el mismo número entre paréntesis)."""
    for match in _QUOTED.finditer(text):
        inner = " ".join(match.group(0).strip("“”«»\" ").split())
        percent = _QUOTE_PERCENT.search(inner)
        if percent:
            if _words_value(percent.group(1).split()) != int(percent.group(2)):
                return False
            inner = f"{inner[:percent.start()]} {inner[percent.end():]}"
        words = re.findall(r"[^\W\d_]+|\S", inner)
        if not 1 <= len(words) <= 4 or any(w not in _QUOTE_WORDS for w in words):
            return False
    return True


_ADJ = r"(?:fij[oa]s?|inamovibles?|invariables?|inalterables?)"
# El sujeto de «serán fijos» solo puede ser un sustantivo de precio (T-401, G8): nada antes ni después.
_PRICE_NOUN = r"(?:precios?|importes?|valores?|cotizaciones|totales|unitarios)"
_ADJUSTMENT = r"(?:ajuste|actualizacion|redeterminacion|reajuste)"
FORMS = {
    # «los precios unitarios y totales serán fijos e inamovibles»
    "fijos": [re.compile(
        r"(?:tanto )?(?:(?:los|las|el|la) )?" + _PRICE_NOUN + r"(?: (?:y |como )?(?:(?:los|las|el|la) )?"
        + _PRICE_NOUN + r")* (?:seran|sera|son|es) " + _ADJ + r"(?: (?:e|y) " + _ADJ + r")?")],
    # el mantenimiento de la oferta y su prórroga automática: palabra por palabra de listas cerradas (T-401, G13).
    "mantenimiento": [_MAINTAIN, _EXTEND],
    # una facultad del oferente, sin sujeto ni condición añadidos: «podrá cotizar alternativas», «por renglón»,
    # «parcialmente», «presentar ofertas alternativas», o cotizar en el apartado de alternativas del Portal.
    "facultad": [re.compile(
        r"podra(?:n)? (?:cotizar|presentar) (?:(?:ofertas? )?(?:alternativas?|variantes)|por renglon(?:es)?"
        r"|(?:en forma )?parcial(?:mente)?)"),
        re.compile(r"podra cotizar dentro del apartado X del portal(?: de compras)? diferentes precios"
                   r"(?: considerando los diferentes porcentajes de adjudicacion posibles)?")],
    # «se entenderá / considerará que …»: complementos cerrados del mismo tipo.
    "se_entiende": [re.compile(
        r"(?:se )?(?:entendera|entenderan|considerara|consideraran) que (?:el precio|los precios|las cotizaciones"
        r"|los importes|el valor|los valores) incluye(?:n)? (?:el |los |todos los )?(?:iva|impuestos?)"),
        re.compile(r"(?:se )?(?:entendera|entenderan|considerara|consideraran) que la oferta se "
                   r"(?:mantiene|prorroga)(?: automaticamente)?")],
    # «no se admitirá / aceptará …»: solo lo que la oferta cumple sin escribir nada.
    "no_se_admite": [re.compile(
        r"no se (?:admitir|aceptar|permitir)(?:a|an) (?:ofertas? )?(?:con )?(?:(?:las|la|los) )?(?:"
        r"(?:clausulas?|condiciones) de " + _ADJUSTMENT + r"(?: de (?:los )?precios)?|condicionamientos?"
        r"|reservas?|cesion de (?:la|su) oferta(?: a terceros)?)"),
        # ofertas condicionadas, con un complemento cerrado (T-401, G13)
        re.compile(r"no se (?:aceptar|admitir)(?:a|an)(?: las)? ofertas(?: que esten)? condicionadas"
                   r"(?: a (?:futuros? )?(?:aumentos? (?:paritarios?|salariales)|ajustes?(?: de precios?)?"
                   r"|variaciones? del tipo de cambio|cualquier otra condicion)"
                   r"(?: o a (?:futuros? )?(?:aumentos? (?:paritarios?|salariales)|ajustes?(?: de precios?)?"
                   r"|variaciones? del tipo de cambio|cualquier otra condicion))?)?")],
}
# Lo que nunca es una parte impuesta: un pedido (presentar, acompañar, adjuntar, declarar, indicar, constituir,
# acreditar, suscribir, incluir, cotizar, completar…), un documento o una garantía, y un deber («deberá», «tendrá
# que», «obligatorio»: la facultad no obliga a nada). Las cifras y los montos se miran aparte (`_has_figure`).
VETO = re.compile(
    r"\bpresent\w*|\bacompan\w*|\badjunt\w*|\bdeclar\w*|\bindic\w*|\bconstitu\w*|\bacredit\w*|\bsuscri\w*"
    r"|\bfirm\w*|\binclu\w*|\bcomplet\w*|\binform\w*|\bconsign\w*|\bdetall\w*|\bentreg\w*|\bofrec\w*"
    r"|\bexig\w*|\brequer\w*|\bobligator\w*|\bobligad\w*|\bnecesari\w*|\bdebiendo\b|\btendra(?:n)? que\b"
    r"|\babon\w*|\bpag\w*|\bdeposit\w*|\bintegr\w*|\bejecut\w*|\bdescont\w*|\bmulta\w*|\bsancion\w*"
    r"|\bsiempre que\b|\bsiempre y cuando\b|\ba condicion de\b|\bsalvo\b|\bexcepto\b"
    r"|\bsin\b|\bmenos\b|\bmas de\b|\bmaximo\b|\bminimo\b|\bhasta\b|\bdesde\b(?!.*apertura)")
# «cotizar» pide algo cuando es una obligación; solo la facultad («podrá cotizar») es una imposición.
_QUOTE_VERB = re.compile(r"\bcotiz\w*")
_OBLIGATION = re.compile(r"\bdebera(?:n)?\b|\bdeben\b|\bdebe\b|\bdeber\b")
_FIGURE = re.compile(
    r"\d|[$%]|por ciento|por mil|\bpesos\b|\bdolares\b|\beuros?\b|\bmodulos?\b|\bveces\b"
    r"|\b(?:dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|quince|veinte|treinta|cuarenta|cincuenta"
    r"|sesenta|setenta|ochenta|noventa|cien|ciento|mil|millon\w*|mitad|tercio|doble|triple)\b")
_QUOTED = re.compile(r"[“«\"][^”»\"]*[”»\"]")


def _clean(text):
    """El texto de la parte sin acentos, sin el número de cláusula y sin el punto final."""
    folded = fold(text)
    folded = criteria._CLAUSE_NUMBER.sub("", folded).strip()
    return folded.rstrip(".;, ").strip()


def form_of(text):
    """El nombre de la forma cerrada (`FORMS`) de la parte `text`, o `""` si no es una imposición del pliego:
    una forma no reconocida, una palabra del veto o una cifra a comparar. Ante la duda, no rige."""
    clean = _clean(text or "")
    if not clean:
        return ""
    # El mantenimiento con su plazo en días es una imposición aunque traiga una cifra (el plazo es el del
    # pliego, no un valor a comparar con la oferta; `calculations` tiene los plazos apagados).
    if (any(p.fullmatch(clean) for p in FORMS["mantenimiento"])
            and not criteria._NOT_ABSENCE.search(clean)):
        return "mantenimiento"
    # Lo que va entre comillas es el nombre de un apartado, no una cifra ni un pedido.
    if not _quotes_are_closed(clean):
        return ""
    plain = " ".join(_QUOTED.sub(" X ", clean).split())
    if _FIGURE.search(plain):
        return ""
    names = [name for name, patterns in FORMS.items()
             if name != "mantenimiento" and any(p.fullmatch(plain) for p in patterns)]
    if not names:
        return ""
    name = names[0]
    # Todas las formas son listas cerradas (G8): lo único que se mira además es que no traiga una obligación.
    if _OBLIGATION.search(plain) or criteria._NOT_ABSENCE.search(plain) and name not in ("facultad", "se_entiende"):
        return ""
    return name


@dataclass
class Part:
    """Una parte impuesta: su texto, su forma y la revisión de la ausencia dirigida a ella."""

    text: str
    form: str
    review: object = None

    def record(self, files):
        return {"parte": self.text, "forma": self.form, "archivos_leidos": files,
                "revision": self.review.record() if self.review is not None else None}


@dataclass
class Verdict:
    """Lo que se dejó en el par sobre las partes impuestas: cada parte con su revisión."""

    parts: list = field(default_factory=list)

    def met(self):
        """Si la revisión de TODAS las partes dejó «Cumple» (`absence.decide`)."""
        return bool(self.parts) and all(
            absence.decide(_proposal(p), p.review)[0] == absence.MET for p in self.parts)


def _proposal(part):
    """La propuesta válida que la revisión de `absence.decide` necesita: la parte misma, por defecto."""
    return absence.Proposal(0, reason=REASON, quote=part.text, said="si")


def _records(pair):
    """Las condiciones del punto como están guardadas (con `cubierta_por` si el Portal las cubrió)."""
    combined = pair.combined
    records = (combined.facts or {}).get("condiciones") if combined is not None else None
    return [dict(r) for r in (records or criteria.conditions_of(pair))]


# T-415 (A3): la parte que pide el impuesto incluido en el precio cuando el Portal informa el precio o el total y el
# criterio de la Comisión del 2026-10-12 («el precio del Portal se toma como precio final con IVA incluido, salvo
# que la oferta diga lo contrario») rige de no ser porque la oferta nombra el impuesto sin decir nada fuerte (ver
# `criteria.strong_price_talk`). Forma cerrada, sobre texto sin acentos: «las cotizaciones deberán incluir IVA».
IVA_FORM = "iva_portal"
_IVA_PORTAL = re.compile(
    r"(?:(?:el |los |las |la )?(?:precios?|cotizaciones?|ofertas?|importes?|valores?) )?"
    r"(?:(?:debera|deberan|deben|debe) )?(?:incluir|incluyan|incluya|incluyen|incluye)"
    r" (?:el |los |todos los )?(?:iva|impuestos?)")


def _iva_portal(pair, ctx, item):
    """Si la condición `item` es la parte del IVA del Portal (T-415, A3): la marcó `portal_facts.cover` (el criterio
    del Portal sería aplicable de no ser por la mención del impuesto), el punto es el que dejó el Portal con su dato
    coincidente, la condición es de la forma cerrada `_IVA_PORTAL` y la oferta no dice nada fuerte del precio."""
    facts = pair.combined.facts or {}
    text = _clean(item.get("condicion", ""))
    return (item.get("forma_impuesta") == IVA_FORM
            and getattr(pair, "rule", None) == portal_facts.RULE_PARTIAL
            and (facts.get("comparacion") or {}).get("estado") == portal_facts.COINCIDE
            and bool(facts.get("portal")) and criteria.names_tax(text)
            and bool(_IVA_PORTAL.fullmatch(text))
            and not criteria.strong_price_talk(pair, ctx))


# T-416: el comentario libre del modelo (`dato`) ya no es un filtro de las partes impuestas: decide la revisión dirigida
# (`ausencia-revision-v1`, sin cambios). El dato solo frena si trae algo de lo que sigue (veto cerrado, ante la
# duda no rige):
#
# a) una forma fuerte (`criteria._strong_text`) o una palabra de movimiento del precio (`_PRICE_MOVE`: ajuste,
#    actualización, redeterminación, índice, variación, revisión);
# b) un texto entre comillas de 3 o más palabras que no es de la condición misma (algo atribuido a la oferta);
# c) una cifra, un porcentaje, un monto o un plazo que no está en la condición;
# d) una reserva o una negación de `criteria._NOT_FROM_PART` («no», «sin», «pero», «salvo»…), una vez quitado el
#    comienzo de negación de decir («no hay texto…», «no consta…») y la cola «salvo/pero … no consta»;
# e) una afirmación en afirmativo de que la oferta (o los documentos) dicen, ofrecen, establecen, condicionan,
#    proponen… (`_OFFER_SAYS`, `_PASSIVE_SAYS`), sin negación ni «si» antes del verbo en la oración.
_PRICE_MOVE = re.compile(r"\b(?:ajust|actualiz|redetermin|reajust|index|variaci|variabl|revis|atad)\w*|\bvari(?:a|an|ar|e|en|o)\b")
_OFFER_SUBJECT = (r"(?:la oferta|el oferente|la propuesta|los documentos|el documento|la documentacion"
                  r"|la cotizacion|las cotizaciones)")
_SAY_VERBS = (r"(?:dice|declara|ofrece|establece|condiciona|propone|indica|menciona|manifiesta|fija|estipula"
              r"|afirma|sostiene|expresa|limita|modifica|reserva|aplica|ajusta|incluye|cotiza|contiene|trae"
              r"|exige|aclara|aclaro|dijo|declaro|ofrecio|establecio|condiciono|propuso)")
_OFFER_SAYS = re.compile(r"\b" + _OFFER_SUBJECT + r"(?: \w+){0,2} " + _SAY_VERBS + r"n?\b")
_PASSIVE_SAYS = re.compile(r"\bse (?:ofrece|establece|condiciona|propone|aclara|dice|declara|fija|estipula)\b")
_SENTENCE_NEGATION = re.compile(r"\b(?:no|sin|ni|nunca|tampoco|si)\b")
_NEGATED_SAY_START = re.compile(
    r"^(?:(?:la oferta|los documentos|el portal|la documentacion) no (?:menciona|trae|contiene|indica|dice)(?:n)?"
    r"|no (?:se )?(?:encontr(?:o|aron)|detect(?:o|a|an|aron)|consta(?:n)?|menciona(?:n)?|observa(?:n)?"
    r"|advierte(?:n)?|acompana(?:n)?|figura(?:n)?|aparece(?:n)?|surge(?:n)?|indica(?:n)?)|no hay|no existe)\b")
_RESERVE_TAIL = re.compile(
    r"\b(?:salvo|excepto|pero|a menos que)\b[^.;]*?\bno (?:consta(?:n)?|hay|existe|se (?:menciona|indica|encontro"
    r"|observa))\b[^.;]*$")
_FIGURE_TOKEN = re.compile(
    r"\d+(?:[.,]\d+)*|\b(?:dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|quince|veinte|treinta"
    r"|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|mil|millon|millones|mitad|tercio|doble|triple"
    r"|veces|dolares|euros?|usd)\b")


def datum_veto(item, ctx):
    """El motivo por el que el dato del modelo de la parte `item` frena (`a`…`e`, ver arriba), o `""` si pasa a la
    revisión dirigida. Un dato vacío pasa."""
    datum = (item.get("dato") or "").strip()
    if not datum:
        return ""
    condition = _clean(item.get("condicion", ""))
    # Sin el punto final ni los espacios: la cola «salvo … no consta» llega hasta el final del dato (T-417).
    folded = fold(datum).strip(" .;")
    if criteria._strong_text(datum) or _PRICE_MOVE.search(folded):
        return "a"
    for quoted in _QUOTED.findall(datum):
        inner = fold(quoted.strip("“”«»" + chr(34) + " "))
        if len(re.findall(r"\w+", inner)) >= 3 and inner not in condition:
            return "b"
    in_condition = {m.replace(",", ".") for m in _FIGURE_TOKEN.findall(condition)}
    for token in _FIGURE_TOKEN.findall(folded):
        if token.replace(",", ".") not in in_condition:
            return "c"
    plain = _RESERVE_TAIL.sub("", folded).strip(" .,;")
    plain = _NEGATED_SAY_START.sub("", plain, count=1)
    if any(re.search(r"\b" + w + r"\b", plain) for w in criteria._NOT_FROM_PART):
        return "d"
    for sentence in re.split(r"[.;]", folded):
        for pattern in (_OFFER_SAYS, _PASSIVE_SAYS):
            for found in pattern.finditer(sentence):
                # La negación que exime tiene que estar en la misma cláusula que el verbo (T-416, H1): «y», «pero»,
                # «aunque», «,» y «;» la cortan.
                clause = re.split(r",|;|\by\b|\bpero\b|\baunque\b", sentence[:found.start()])[-1]
                if not _SENTENCE_NEGATION.search(clause):
                    return "e"
    return ""


def _datum_of(pair, text):
    """El dato del modelo de la condición `text`, tal cual (P6)."""
    for item in _records(pair):
        if item.get("condicion", "").strip() == text:
            return item.get("dato") or ""
    return ""


def candidate(pair, ctx):
    """`[(texto, forma)]` de las partes impuestas del punto, o `None` si la regla no puede regir (ver el módulo).
    No pide nada al modelo."""
    combined = getattr(pair, "combined", None)
    if combined is None or combined.outcome != combine.OUT_NO_DETERMINADO:
        return None
    if getattr(pair, "rule", None) not in (None, "", portal_facts.RULE_PARTIAL):
        return None
    if combined.doubt not in ("", combine.NO_DATA) or combined.proposed:
        return None
    records = _records(pair)
    if not records or not criteria.documents_read(ctx):
        return None
    if portal_facts.criteria_doubt(pair, records, strays=False):
        return None
    # Un texto citado que no sostiene ninguna condición no frena (T-416), pero no puede traer una forma fuerte.
    if any(criteria._strong_text(t) or _PRICE_MOVE.search(fold(t))
           for t in portal_facts.stray_citations(pair, records)):
        return None
    parts = []
    for item in records:
        if item.get("resultado") == "cumple":
            continue
        model = item.get("resultado_modelo") or item.get("resultado")
        # T-416 (B): un «cumple» del modelo sin cita (que el sistema bajó) también es candidato; con cita, no.
        if (model not in ("no_consta", "no_determinado", "cumple") or item.get("resultado") == "no_cumple"
                or item.get("cita") or item.get("cita_no_ubicada")):
            return None
        form = form_of(item.get("condicion", "")) or (IVA_FORM if _iva_portal(pair, ctx, item) else "")
        if not form:
            return None
        # T-416 (A): el dato del modelo no es un filtro; solo el veto cerrado `datum_veto` lo frena.
        if datum_veto(item, ctx):
            return None
        parts.append((item.get("condicion", "").strip(), form))
    return parts or None


def _records_of(pair, verdict, files):
    """`facts.impuestas` (P6): cada parte con su revisión y, tal cual, el dato del modelo, con la marca de que no se
    usó como filtro de la parte (decide la revisión dirigida; solo lo frena el veto cerrado)."""
    return [{**p.record(files), "dato_modelo": _datum_of(pair, p.text), "dato_usado_como_filtro": False}
            for p in verdict.parts]


def rule(pair, ctx):
    """El resultado nuevo del par con las partes impuestas dadas por cumplidas, o `None` (ver el módulo)."""
    verdict = getattr(pair, "imposed", None)
    if verdict is None or not verdict.met() or candidate(pair, ctx) is None:
        return None
    combined = pair.combined
    titles = criteria.documents_read(ctx)
    texts = [p.text for p in verdict.parts]
    shown = []
    for item in _records(pair):
        if item.get("resultado") != "cumple":
            item = {**item, "resultado": "cumple", "por_impuesta": True}
        shown.append(item)
    explanation = (f"La oferta no trae nada que contradiga: {'; '.join(f'«{t}»' for t in texts)}. "
                   f"Se leyeron completos los {len(titles)} archivos de la oferta.")
    used = [criteria.record(criteria.IMPOSED, documentos_leidos=titles)]
    if any(p.form == IVA_FORM for p in verdict.parts):
        # T-415 (A3): las dos cosas, el criterio de la Comisión y que la oferta, leída completa, no dice otra cosa.
        used.insert(0, criteria.record(criteria.IVA))
        tax = "; ".join(f"«{p.text}»" for p in verdict.parts if p.form == IVA_FORM)
        explanation = (f"{criteria.NOTES[criteria.IVA]} La oferta nombra el impuesto, pero leída completa no dice "
                       f"otra cosa sobre el precio: {tax}. {explanation}")
    return replace(
        combined, outcome=combine.OUT_CUMPLE, doubt="", question="", ask=False, proposed="",
        explanation=explanation,
        facts={**combined.facts, "regla": RULE, "condiciones": shown, "criterios": used,
               FACTS_KEY: _records_of(pair, verdict, len(titles))})


def keep(pair, ctx):
    """Lo que queda cuando las partes no se dieron por cumplidas: el resultado anterior con `facts.impuestas`
    (P6) y, si la revisión de una parte encontró un texto que la contradice, esa cita a la vista. Nunca «Cumple»."""
    verdict = getattr(pair, "imposed", None)
    combined = pair.combined
    if verdict is None or combined is None:
        return combined
    titles = criteria.documents_read(ctx)
    facts = {**combined.facts, FACTS_KEY: _records_of(pair, verdict, len(titles))}
    citations, notes = list(combined.citations), []
    known = {c.span for c in citations if hasattr(c, "span")}
    for part in verdict.parts:
        answer, why = absence.decide(_proposal(part), part.review)
        if answer == absence.CONTRADICTED:
            citations += [c for c in part.review.located if c.span not in known]
            shown = "; ".join(absence._quote_text(q) for q in part.review.quotes)
            notes.append(f"La revisión de la parte «{part.text}» encontró un texto que podría contradecirla: "
                         f"{shown}. Por eso no se da por cumplida.")
        elif answer == absence.UNVERIFIED and absence.WHY.get(why):
            notes.append(f"La parte «{part.text}» se propuso como impuesta por el pliego, pero {absence.WHY[why]}. "
                         "Por eso no se da por cumplida.")
    explanation = f"{combined.explanation} {' '.join(notes)}".strip() if notes else combined.explanation
    return replace(combined, citations=citations, explanation=explanation, facts=facts)
