"""«Cumple» con aviso cuando lo único que falta es ver la firma (REQ-213; spec 028; ADR-0093;
constitución P3 y P6; T-412).

El sistema lee texto. Una firma es un trazo en una imagen o una firma digital del archivo: no está en
el texto. Cuando el pliego pide un documento «firmado por el oferente», el modelo encuentra el
documento, lo cita y deja el punto sin determinar porque no puede comprobar la firma. Esta regla, la
penúltima de `rules.py` (justo antes de `absence.rule`, o sea, después de todas las que deciden por
otra causa), lo deja en «Cumple» con el aviso de que la firma hay que mirarla en el original.

Rige **solo si se dan todas** estas cosas; ante la duda no rige y el punto queda como estaba (P3: un
«Cumple» de más es una propuesta firme errada):

1. el punto está sin determinar por falta de dato (`sin_dato`: el modelo dejó una condición sin dato,
   o con un dato sin la oración de la oferta que lo muestre). Nunca por `no_se_pudo_evaluar`,
   `no_se_pudo_leer`, `externo`, una lectura incompleta, una contradicción, una conclusión sin
   corroborar ni una cita sin ubicar; ni una fila técnica; ni un punto que otra regla ya decidió;
2. la lectura trae las condiciones del modelo y **todas** las que no son de firma están cumplidas
   con su cita de la oferta ubicada por el sistema (o con un dato del Portal);
3. las condiciones que faltan son **todas** de firma (`SIGNATURE_FORMS`, lista cerrada, sobre texto
   sin acentos ni mayúsculas);
4. ninguna condición ni el resultado del modelo dicen «no cumple» y el modelo no dijo que el
   documento no está firmado (`SAYS_UNSIGNED`); ni citó, para la firma, un texto que no se encontró
   en los documentos de la oferta (`cita_no_ubicada`: una lectura que no es de fiar);
5. hay al menos una cita de la oferta, ubicada por el sistema, para el requisito: el documento está.

**Cómo se distingue «no se puede comprobar la firma» de «el documento no está firmado».** Con lo que
el modelo devuelve por cada condición (`condicion`, `dato`, `cita`, `resultado`) y su explicación:
- «no se puede comprobar»: la condición de firma sin resultado («no consta» o «no determinado»), sea
  sin dato («Falta el dato de la condición…») o con un dato sin la oración que lo muestre, y un
  texto que solo dice que la firma no consta o no se ve en lo leído («no consta la firma»);
- «no está firmado»: la condición de firma con resultado «no cumple» del modelo (aunque el sistema
  la haya bajado por no tener cita), o un dato o una explicación que dicen que falta o que no hay
  firma («sin firma», «no está firmado», «carece de firma», «falta la firma», «no lleva firma»,
  «no firmó»): ahí la regla no rige.

Si rige: el resultado pasa a «Cumple» con `facts.regla = cumple_firma_sin_comprobar` y `facts.firma`
(las condiciones de firma, con su texto, y el archivo y la página de cada cita del documento); las
citas de la oferta se conservan. No lleva pregunta a la Comisión: es un «Cumple» que ella confirma de a
uno, después de mirar el original (el punto no entra en la confirmación en bloque:
`services/review.block_checks`). La lectura completa no es condición (hay evidencia positiva citada)
y el aviso de páginas sin leer de la oferta sigue como esté.
"""

import re
from dataclasses import replace

from evaluon.assessment import combine
from evaluon.assessment.externals import fold

RULE = "cumple_firma_sin_comprobar"

# Lo que firma un documento: la lista cerrada de formas con que una condición nombra la firma (sobre
# texto sin acentos ni mayúsculas, `externals.fold`). «Firma» como sustantivo solo cuenta con lo que
# la hace una firma de persona («firma del oferente», «con firma ológrafa», «su firma», «firma y
# aclaración»): «la firma oferente», «contratar con firma extranjera» (la firma como empresa),
# «confirma», «afirma» y «firma digital del certificado» no cuentan.
_PERSON = (r"(?:la |el |los |las )?(?:oferente|representante|apoderad[oa]|titular|proponente|"
           r"declarante|responsable|presentante|autoridad|firmante|socio|gerente|presidente|"
           r"director)\w*")
SIGNATURE_FORMS = (
    re.compile(r"\bfirmad[oa]s?\b"),                 # firmado, firmada, firmados, firmadas
    re.compile(r"\bfirmar\b"),
    re.compile(r"\bfirmantes?\b"),
    re.compile(r"\bsuscript[oa]s?\b"),               # suscripto, suscripta, ...
    re.compile(r"\bsuscrit[oa]s?\b"),                # suscrito, suscrita, ...
    re.compile(r"\brubrica(?:d[oa]s?)?\b"),          # rúbrica, rubricado, rubricada
    re.compile(r"\bfirma y aclaracion\b"),
    re.compile(r"\bcon firma (?:de|del|y|ologr\w+|manuscrit\w+|autograf\w+|digital|certificad\w+|"
               r"legalizad\w+|original)\b"),         # «con firma»
    re.compile(r"\bfirmas? (?:digital |ologr\w+ |manuscrit\w+ |autograf\w+ )?(?:de|del) " + _PERSON),
    re.compile(r"\bfirma (?:ologr\w+|manuscrit\w+|autograf\w+)\b"),
    re.compile(r"\bsu firma(?= (?:ologr|manuscrit|autograf|digital|y aclaracion|en |al |ante )"
               r"|[ ,.;:)]*$)"),
)

# Lo que dice que el documento NO está firmado (no que la firma no se ve en el texto): con esto la
# regla no rige. «No consta la firma», «no se ve la firma» y «no figura la firma» no están acá: dicen
# que el texto no la muestra, que es justo lo que esta regla cubre.
SAYS_UNSIGNED = tuple(re.compile(p) for p in (
    r"\bsin (?:la |su |una |ninguna )?(?:firma|firmar|firmad[oa]|rubrica|suscripcion)\b",
    r"\bno (?:esta|estan|fue|fueron|ha sido|han sido|se encuentra|se encuentran) (?:\w+ ){0,2}?"
    r"(?:firmad|suscript|suscrit|rubricad)\w*",
    r"\bno (?:firmad|suscript|suscrit|rubricad)\w*",
    r"\bno (?:lleva|llevan|tiene|tienen|posee|poseen|presenta|presentan|incluye|incluyen|trae|"
    r"traen|contiene|contienen) (?:la |su |ninguna |una )?(?:firma|rubrica)\b",
    r"\bno (?:firmo|firmaron|suscribio|suscribieron)\b",
    r"\bcarece(?:n)? de (?:la |su |una )?(?:firma|rubrica)\b",
    r"\bfalta(?:n)? (?:la |su |una |de )?(?:firma|firmas|rubrica)\b",
))

_OPEN = ("no_consta", "no_determinado")


def names_signature(text):
    """Si el texto de una condición nombra la firma por una de las formas cerradas."""
    folded = fold(text)
    return any(form.search(folded) for form in SIGNATURE_FORMS)


def says_unsigned(text):
    """Si el texto dice que el documento no está firmado (no solo que la firma no se ve)."""
    folded = fold(text)
    return any(form.search(folded) for form in SAYS_UNSIGNED)


def _doubtful_groups(pair):
    return [g for g in getattr(pair, "groups", None) or [] if g.result == combine.NO_DETERMINADO]


def _document_of(cite):
    """`{"archivo", "pagina"}` de una cita de la oferta (`Located` o registro de condición)."""
    if isinstance(cite, dict):
        if cite.get("tipo") != "oferta" or not cite.get("documento"):
            return None
        return {"archivo": cite["documento"], "pagina": cite.get("pagina")}
    document = getattr(cite, "document", None)
    title = getattr(document, "title", "") if document is not None else ""
    return {"archivo": title, "pagina": getattr(cite, "page", None)} if title else None


def _read(pair):
    """`(condiciones de firma que faltan, citas de la oferta)` si la lectura cumple las condiciones 2,
    3 y 4 de la regla; `None` si no."""
    groups = _doubtful_groups(pair)
    by_group = getattr(pair, "conditions", None) or {}
    if not groups:
        return None
    missing, texts = [], []
    for group in groups:
        if group.doubt != combine.NO_DATA or group.external:
            return None
        records = by_group.get(group.index) or []
        if not records:
            return None
        texts += [group.explanation or ""]
        for record in records:
            result = record.get("resultado")
            model = record.get("resultado_modelo") or result
            if "no_cumple" in (result, model):
                return None          # una condición falla o el modelo la dio por no cumplida
            if names_signature(record.get("condicion") or ""):
                texts.append(record.get("dato") or "")
                if record.get("cita_no_ubicada"):
                    return None      # el modelo citó un texto que no está en la oferta: no se confía
                if result in _OPEN:
                    missing.append(record["condicion"])
                elif result != "cumple":
                    return None
            elif result != "cumple" or not record.get("cita"):
                return None          # falta algo que no es la firma: el punto queda como estaba
    if not missing or any(says_unsigned(t) for t in texts):
        return None
    return missing, [c for g in groups for r in by_group.get(g.index) or []
                     for c in [r.get("cita")] if c]


def _documents(citations, record_cites):
    found = []
    for cite in [*citations, *record_cites]:
        document = _document_of(cite)
        if document is not None and document not in found:
            found.append(document)
    return found


def _where(documents):
    parts = [f"«{d['archivo']}», página {d['pagina']}" if d["pagina"] else f"«{d['archivo']}»"
             for d in documents]
    return "; ".join(parts)


def rule(pair, ctx):
    """La regla de `rules.py`: devuelve el resultado nuevo del par o `None` (ver el docstring del
    módulo para las cinco condiciones)."""
    combined = pair.combined
    if combined is None or combined.facts.get("regla"):
        return None
    if combined.outcome != combine.OUT_NO_DETERMINADO or combined.doubt != combine.NO_DATA:
        return None
    if getattr(getattr(pair, "requirement", None), "category", "") == "tecnico":
        return None
    if combined.proposed or not combined.citations:
        return None                   # sin una cita de la oferta ubicada, el documento no está
    read = _read(pair)
    if read is None:
        return None
    missing, record_cites = read
    if says_unsigned(combined.explanation or ""):
        return None
    documents = _documents(combined.citations, record_cites)
    if not documents:
        return None
    names = "; ".join(f"«{c.strip(' .')}»" for c in missing)
    explanation = (
        f"El documento está en la oferta ({_where(documents)}), pero la firma no se puede comprobar "
        f"leyendo el texto: hay que mirarla en el original. Lo que falta ver: {names}. "
        "Todo lo demás que pide el requisito está en la oferta.")
    return replace(
        combined, outcome=combine.OUT_CUMPLE, doubt="", question="", ask=False, proposed="",
        explanation=explanation,
        facts={**combined.facts, "regla": RULE,
               "firma": {"condiciones": list(missing), "documentos": documents}})
