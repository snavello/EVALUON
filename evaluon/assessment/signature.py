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
4. ninguna condición ni el resultado del modelo dicen «no cumple»; lo que el modelo escribió sobre la
   firma (el dato de la condición de firma y las explicaciones del grupo y del punto) es de la forma
   «no se puede comprobar» (`CANNOT_CHECK`, lista cerrada de frases positivas) o no dice nada de la
   firma; ningún dato ni cita de ninguna condición, ni la explicación, dicen que el documento está sin
   firma o que falta otra cosa; y el modelo no citó para la firma un texto que no se encontró en la
   oferta (`cita_no_ubicada`);
5. el documento está: una condición del requisito que no es de firma quedó «cumple» con su cita de la
   oferta (un requisito solo de firma no alcanza), y el punto tiene citas de la oferta.

**Cómo se distingue «no se puede comprobar la firma» de «el documento no está firmado».** Por lo que el
modelo escribe, con criterio positivo (H-412-1): solo habilitan «no consta», «no se puede/pudo
verificar, comprobar, determinar, apreciar, constatar, ver o visualizar», «no es/resulta posible
verificar…», «no surge», «texto extraído», o la condición de firma sin dato alguno. Cualquier otra
cosa sobre la firma («ausente», «en blanco», «falta», «incompleta», «ilegible», «no hay», «no obra»,
«no aparece», «no cuenta con», «No aplica…») o algo que no se reconoce deja el punto como estaba;
`SAYS_UNSIGNED` y `SAYS_OTHER_PROBLEM` son una segunda guarda. Las notas que arma el sistema («Falta el
dato de la condición…») no cuentan como lo que dijo el modelo.

Si rige: el resultado pasa a «Cumple» con `facts.regla = cumple_firma_sin_comprobar` y `facts.firma`
(las condiciones de firma, con su texto, el archivo y la página de cada cita del documento, y `lectura`, la explicación original del modelo); las
citas de la oferta se conservan. No lleva pregunta a la Comisión: es un «Cumple» que ella confirma de a
uno, después de mirar el original (el punto no entra en la confirmación en bloque:
`services/review.block_checks`). La lectura completa no es condición (hay evidencia positiva citada)
y el aviso de páginas sin leer de la oferta sigue como esté.

T-415 (A5): la segunda lectura de control (`verifier.py`) también puede dejar el punto en «Cumple» con este aviso
cuando es la única que objeta y lo único que dice que falta es la evidencia de la firma (`after_verifier`; sus
condiciones, más abajo). La regla de arriba corre sobre la lectura del modelo local; esta, sobre la respuesta del
verificador, y deja `facts.firma.origen = verificador`.
"""

import re
from dataclasses import replace

from django.conf import settings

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

# Lo que dice que el documento NO está firmado (no que la firma no se ve en el texto): segunda guarda
# de la regla. La primera es la lista positiva de `CANNOT_CHECK`: lo que no está en ella no habilita.
SAYS_UNSIGNED = tuple(re.compile(p) for p in (
    r"\bsin (?:la |su |una |ninguna |el |ni )?(?:\w+ ni )?(?:firma|firmar|firmad[oa]|rubrica|suscripcion)\b",
    r"\bno (?:esta|estan|fue|fueron|ha sido|han sido|se encuentra|se encuentran) (?:\w+ ){0,2}?"
    r"(?:firmad|suscript|suscrit|rubricad)\w*",
    r"\bno (?:firmad|suscript|suscrit|rubricad)\w*",
    r"\bno (?:lleva|llevan|tiene|tienen|posee|poseen|presenta|presentan|incluye|incluyen|trae|"
    r"traen|contiene|contienen|cuenta con|hay|obra|aparece|aparecen|se observa|se advierte) "
    r"(?:la |su |ninguna |una |las )?(?:firma|firmas|rubrica)\b",
    r"\bno (?:aparece|aparecen|esta|estan) (?:\w+ ){0,2}?(?:firmad|rubricad|suscript)\w*",
    r"\bno (?:firmo|firmaron|suscribio|suscribieron)\b",
    r"\bcarece(?:n)? de (?:la |su |una )?(?:firma|rubrica)\b",
    r"\bcareciendo de (?:la |su |una )?(?:firma|rubrica)\b",
    r"\bfalta(?:n)? (?:la |su |una |de )?(?:firma|firmas|rubrica)\b",
    r"\b(?:ausencia|ausente|falta|espacio|campo|lugar|casillero)\b[^.]{0,30}\b(?:firma|rubrica)",
    r"\b(?:firma|firmas|rubrica)\b[^.]{0,40}\b(?:ausente|ausentes|en blanco|incomplet\w*|ilegible\w*|"
    r"invalid\w*|nula|falsa|vacia|no coincide\w*)",
))

# Lo que, en el texto que el modelo escribe sobre la firma (explicaciones y dato de la condición de
# firma), la regla habilita: lo único que dice que la firma no se puede ver en el texto. Lista
# cerrada; cualquier otra cosa sobre la firma (ausente, en blanco, falta, incompleta, no hay, no obra,
# no aparece, no cuenta con…) o algo que no se reconoce, deja el punto como estaba.
CANNOT_CHECK = tuple(re.compile(p) for p in (
    r"\bno consta\b",
    r"\bno se (?:puede|pudo|logra|permite|alcanza a) (?:\w+ ){0,2}?"
    r"(?:verificar|comprobar|determinar|apreciar|constatar|ver|visualizar)\b",
    r"\bno (?:es|resulta|fue) posible (?:\w+ ){0,2}?"
    r"(?:verificar|comprobar|determinar|apreciar|constatar|ver|visualizar)\b",
    r"\bno surge\b",
    r"\btexto extraido\b",
))
# Lo que dice que falta otra cosa o que algo está mal, en cualquier oración que no sea la nota que arma
# el sistema (H-412-2): «falta el anexo II», «no cumple», «no hay», «no obra»…
SAYS_OTHER_PROBLEM = re.compile(
    r"\bfalta\w*|\bausen\w*|\bno cumple\w*|\bno hay\b|\bno obra\b|\bincomplet\w*|\bilegible\w*"
    r"|\binvalid\w*|\bno coincide\w*|\bcarece\w*|\bsin (?:firma|firmar|anexo|el|la)\b")
_MENTIONS_SIGNATURE = re.compile(r"\bfirm\w*|\brubric\w*|\bsuscri\w*")
# Las notas que arma el sistema (`prompting.missing_note`): nombran la condición y no son lo que dijo
# el modelo.
_SYSTEM_NOTE = re.compile(
    r"^falta el dato de (?:la|las) condicion|tiene(?:n)? un dato de la lectura sin la oracion"
    r"|^la cita que dio la lectura para|no se encontro letra por letra")
# Firmar el contrato, el convenio… es un acto posterior a la oferta, no la firma del documento.
_LATER_ACT = re.compile(r"\bfirma(?:r|rse)? (?:de|del|de la|el|la|los|las) (?:contrato|convenio|orden|acta)")

_OPEN = ("no_consta", "no_determinado")


def names_signature(text):
    """Si el texto de una condición nombra la firma del documento por una de las formas cerradas."""
    folded = fold(text)
    if _LATER_ACT.search(folded):
        return False
    return any(form.search(folded) for form in SIGNATURE_FORMS)


def says_unsigned(text):
    """Si el texto dice que el documento no está firmado (no solo que la firma no se ve)."""
    folded = fold(text)
    return any(form.search(folded) for form in SAYS_UNSIGNED)


def _sentences(text):
    plain = fold(text).replace("«", "").replace("»", "")
    return [x.strip() for x in re.split(r"(?<=[.!?])\s+", plain) if x.strip()]


def says_only_cannot_check(text):
    """Si lo que el modelo escribió sobre la firma es de la forma «no se puede comprobar» y nada más
    (H-412-1): sin las notas del sistema, ninguna oración dice que falta algo o que está mal, ni que el
    documento no está firmado, y toda oración que nombra la firma trae una frase de `CANNOT_CHECK`.
    Un texto vacío cuenta: no dice nada sobre la firma."""
    for sentence in _sentences(text):
        if _SYSTEM_NOTE.search(sentence):
            continue
        if SAYS_OTHER_PROBLEM.search(sentence) or says_unsigned(sentence):
            return False
        if _MENTIONS_SIGNATURE.search(sentence) and not any(c.search(sentence)
                                                           for c in CANNOT_CHECK):
            return False
    return True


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


def _cite_text(cite):
    if isinstance(cite, dict):
        return cite.get("texto") or ""
    return getattr(cite, "text", "") or ""


def _read(pair):
    """`(condiciones de firma que faltan, citas del documento pedido)` si la lectura cumple las
    condiciones 2, 3 y 4 de la regla; `None` si no. El documento está si una condición del requisito
    que no es de firma quedó «cumple» con su cita de la oferta (H-412-3)."""
    groups = _doubtful_groups(pair)
    by_group = getattr(pair, "conditions", None) or {}
    if not groups:
        return None
    missing, document_cites = [], []
    for group in groups:
        if group.doubt != combine.NO_DATA or group.external:
            return None
        records = by_group.get(group.index) or []
        if not records:
            return None
        if not says_only_cannot_check(group.explanation or ""):
            return None
        for record in records:
            result = record.get("resultado")
            model = record.get("resultado_modelo") or result
            if "no_cumple" in (result, model):
                return None          # una condición falla o el modelo la dio por no cumplida
            cite = record.get("cita")
            # H-412-2: ningún dato ni cita de ninguna condición dice que el documento está sin firma.
            if says_unsigned(record.get("dato") or "") or (cite and says_unsigned(_cite_text(cite))):
                return None
            if names_signature(record.get("condicion") or ""):
                if record.get("cita_no_ubicada"):
                    return None      # el modelo citó un texto que no está en la oferta: no se confía
                datum = record.get("dato") or ""
                if datum.strip() and not (says_only_cannot_check(datum) and any(
                        c.search(fold(datum)) for c in CANNOT_CHECK)):
                    return None      # «No aplica…», «ausente»…: no es «no se puede comprobar»
                if result in _OPEN:
                    missing.append(record["condicion"])
                elif result != "cumple":
                    return None
            elif result != "cumple" or not cite:
                return None          # falta algo que no es la firma: el punto queda como estaba
            elif isinstance(cite, dict) and cite.get("tipo") == "oferta":
                document_cites.append(cite)
    if not missing or not document_cites:
        return None
    return missing, document_cites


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
    if not says_only_cannot_check(combined.explanation or ""):
        return None
    documents = _documents([], record_cites)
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
               "firma": {"condiciones": list(missing), "documentos": documents,
                         "lectura": combined.explanation}})


# --- Cuando solo el verificador externo objeta la firma (T-415, A5; REQ-213) ---------------------------------
#
# El modelo local dijo «Cumple» con el documento citado y el verificador externo respondió `parcial`: lo único que
# dice que falta es la evidencia de la firma («no contiene evidencia de que estén suscritos/firmados por el
# oferente»). REQ-213: en ese caso el sistema propone «Cumple» con el aviso de mirar la firma en el original.
# Rige solo si se dan **todas** estas cosas; ante la duda no rige y el verificador pasa el punto a «no determinado»
# como siempre (P3):
#
# 1. el verificador respondió `parcial` (nunca `no`) y antes el punto era «cumple» sin regla y con citas;
# 2. el requisito o alguna de sus condiciones pide la firma (`names_signature`);
# 3. el modelo trajo las condiciones y todas estaban «cumple» con su cita de la oferta ubicada, ninguna dada por
#    «no cumple» por el modelo, y ni sus datos, ni sus citas, ni la explicación local, ni el razonamiento del
#    verificador dicen que el documento está sin firma;
# 4. lo que el verificador dijo que falta (`falta`; vacío, no rige) nombra la firma con una forma de
#    `SIGNATURE_FORMS` y todas sus demás palabras son de `VERIFIER_VOCABULARY` (lista cerrada); no dice que el
#    documento está sin firma ni que falta otra cosa (`SAYS_UNSIGNED`, `SAYS_OTHER_PROBLEM`).
#
# Si rige, queda «Cumple» con `facts.regla = cumple_firma_sin_comprobar` y `facts.firma` de la misma forma que la
# de la regla de arriba, más `origen: verificador` y `falta`; el punto tampoco entra en la confirmación en bloque.
VERIFIER_VOCABULARY = frozenset(
    "no contiene contienen consta constan se evidencia evidencian evidencias constancia constancias muestra "
    "muestran oferente oferentes documento documentos declaracion declaraciones jurada juradas anexo anexos sobre "
    "en si misma mismo mismas mismos explicita explicitas explicito explicitos explicitamente que de del la el los "
    "las un una por y e o ni este esten estan esta sea sean sido haya hayan ser fue fueron su sus al a con".split())
_WORDS = re.compile(r"[^\W_]+")


def _signature_words(folded):
    """Las palabras de lo que `SIGNATURE_FORMS` reconoce en el texto (ya sin acentos): son parte del nombre de la
    firma y no cuentan como otra palabra de contenido."""
    found = set()
    for form in SIGNATURE_FORMS:
        for match in form.finditer(folded):
            found.update(_WORDS.findall(match.group(0)))
    return found


def closed_missing(missing):
    """Si lo que el verificador dijo que falta es de la forma cerrada de arriba (punto 4): nombra la firma y no dice
    nada más que palabras de `VERIFIER_VOCABULARY`. Un texto vacío no rige."""
    folded = fold(missing or "")
    if not folded.strip() or not names_signature(folded):
        return False
    if says_unsigned(folded) or SAYS_OTHER_PROBLEM.search(folded):
        return False
    allowed = VERIFIER_VOCABULARY | _signature_words(folded)
    return all(word in allowed for word in _WORDS.findall(folded))


def after_verifier(cell, answer, missing, reasoning=""):
    """El resultado de la celda `cell` (`verifier.Cell`, con sus condiciones) si el verificador solo objetó la
    firma (ver arriba), o `None`. No pide nada a ningún modelo."""
    combined = cell.combined
    facts = combined.facts or {}
    conditions = list(getattr(cell, "conditions", None) or [])
    if (answer != "parcial" or combined.outcome != combine.OUT_CUMPLE or facts.get("regla")
            or facts.get("criterios") or combined.proposed or not combined.citations or not conditions
            or not closed_missing(missing)):
        return None
    requirement = getattr(getattr(cell, "text", None), "text", "") or ""
    if not (names_signature(requirement)
            or any(names_signature(r.get("condicion") or "") for r in conditions)):
        return None
    if says_unsigned(combined.explanation or "") or says_unsigned(reasoning or ""):
        return None
    cites = []
    for record in conditions:
        result = record.get("resultado")
        cite = record.get("cita")
        if (result != "cumple" or "no_cumple" in (result, record.get("resultado_modelo"))
                or record.get("cita_no_ubicada") or not isinstance(cite, dict)
                or cite.get("tipo") != "oferta" or not (cite.get("texto") or "").strip()
                or says_unsigned(record.get("dato") or "") or says_unsigned(_cite_text(cite))):
            return None
        cites.append(cite)
    documents = _documents(combined.citations, cites)
    if not documents:
        return None
    names = [r["condicion"] for r in conditions if names_signature(r.get("condicion") or "")]
    shown = "; ".join(f"«{c.strip(' .')}»" for c in names) or f"«{' '.join((missing or '').split()).strip(' .')}»"
    explanation = (
        f"El documento está en la oferta ({_where(documents)}), pero la firma no se puede comprobar "
        f"leyendo el texto: hay que mirarla en el original. Lo que falta ver: {shown}. "
        "Todo lo demás que pide el requisito está en la oferta.")
    return replace(
        combined, outcome=combine.OUT_CUMPLE, doubt="", question="", ask=False, proposed="",
        explanation=explanation,
        facts={**facts, "regla": RULE, "version_reglas": settings.ASSESSMENT_RULES_VERSION,
               "firma": {"condiciones": names or [" ".join((missing or "").split())], "documentos": documents,
                         "lectura": combined.explanation, "origen": "verificador",
                         "falta": " ".join((missing or "").split())}})
