"""La opinión del sistema sobre un punto: la única definición de lo que se muestra (feature 026,
T-380; REQ-193, REQ-195, REQ-196, REQ-197).

Un punto (un requisito mirado en una oferta) abre con «Opinión del sistema»: qué opina, por qué y con
qué evidencia, y qué le pregunta a la Comisión. Este módulo arma eso para muchos resultados de una vez
(`build`) y lo dibuja el parcial `journey/_opinion.html`, el mismo en el panel del Cuadro, la página
del punto, la ficha de «Por hacer», el detalle de «Propuesta del sistema» y «Observaciones».

- **El nombre del resultado** es el de `por_hacer.RESULTADOS`, el mismo de la celda del Cuadro.
  «No se encontró el documento» no es un resultado aparte: es «Falta el documento» (T-421, REQ-222).
  Un punto sin determinar se llama por su causa (REQ-198, ADR-0083, REQ-222): «Sin dato suficiente
  para decidir», «Falta saber si este punto aplica», «Falta el documento»,
  «Evidencia insuficiente en la oferta» o «Se resuelve con una consulta externa»; y el punto cuyo
  pedido no respondió, «No se pudo evaluar» (feature 028, REQ-206) (`por_hacer.cause`), y la frase no repite la causa.
- **La frase llana** dice qué pasó, sin el nombre interno del motivo (`Doubt`). «Lectura incompleta»
  no se muestra como motivo: la frase dice si no encontró o no pudo decidir, y la parte sin leer se
  nombra aparte, con su archivo y su página.
- **El porqué** es la explicación guardada, con tres arreglos de presentación: la conclusión que no
  corroboró la revisión se parte en dos párrafos, los alias de documento del pedido al modelo («D5»)
  se dicen con el nombre del archivo y las frases fijas de `assessment/combine.py` se dicen con
  archivos. El texto guardado no cambia y queda entero en el registro (P6).
- **La evidencia**: la oración del pliego con su punto (T-379), las citas de la oferta con su archivo y
  su página (o los archivos leídos sin encontrarlo), el dato del Portal, la norma y la respuesta de la
  Comisión, y lo que quedó sin leer.

- **La opinión que no afirma** (feature 027, T-382; REQ-199 a REQ-203): un punto sin dato, con la
  condición sin saber, sin el documento o con evidencia insuficiente no se explica con «Por qué» y «Con qué evidencia»
  sino con lo que orienta a la Comisión: «El pliego pide», «Qué falta», «Qué encontró en la oferta»,
  «Dónde se buscó» y «Qué le pregunta a la Comisión». Uno «Se resuelve con una consulta externa» dice
  qué consulta falta y que no sale de los archivos. Todo sale de lo ya guardado.

Solo lee y presenta: no decide ningún resultado ni motivo (P3). Todo sale de lo que ya traen
`journey/basis.py` (las citas), `journey/reading_note.py` (lo leído) y `journey/points.py` (la
oración), con un número fijo de consultas para todos los puntos de una pantalla.
"""

import re
from collections import namedtuple
from dataclasses import dataclass, field
from decimal import Decimal
from functools import cached_property

from django.utils import timezone

from evaluon.assessment import calculations, combine, condition as condition_rule, inclination, not_applicable
from evaluon.assessment import presentation
from evaluon.assessment.absence import CONTRADICTED as ABSENCE_CONTRADICTED
from evaluon.assessment.absence import RULE as ABSENCE_RULE
from evaluon.assessment.models import Doubt, Outcome, Result, Run
from evaluon.assessment.services import external_stages
from evaluon.journey import basis, memo, points, por_hacer, reading_note
from evaluon.offers.models import Offer

LABEL = "Opinión del sistema"
# El aviso de que todo lo del sistema es una propuesta: una vez por pantalla, arriba (REQ-194).
NOTICE = "Todo lo que opina el sistema es una propuesta: decide la Comisión."
DECISION = "Decisión de la Comisión"
UNDECIDED = "Falta su decisión: confirmar, corregir o rechazar la propuesta."

# --- El nombre del resultado (REQ-197) --------------------------------------------------------------

# El «no determinado» no tiene un nombre fijo: se nombra por su causa (`name_of`, `outcome_name`).
NAMES = {
    Outcome.CUMPLE: por_hacer.RESULTADOS[por_hacer.OK],
    Outcome.NO_CUMPLE: por_hacer.RESULTADOS[por_hacer.NO],
    Outcome.SIN_DOCUMENTO: por_hacer.RESULTADOS[por_hacer.FD],
}
NOT_APPLICABLE = por_hacer.RESULTADOS[por_hacer.NA]
WAITING = por_hacer.RESULTADOS[por_hacer.ESP]
WITHOUT = por_hacer.RESULTADOS[por_hacer.PE]
# «Falta el documento» ya es el nombre del resultado «no se encontró el documento» (T-421): esta frase
# solo se usa en el registro de las decisiones.
MISSING_SHORT = "falta el documento"

# Resultado -> (ícono, clase que tiñe la opinión).
LOOK = {
    Outcome.CUMPLE: ("cumple", "r-cumple"),
    Outcome.NO_CUMPLE: ("nocumple", "r-nocumple"),
    Outcome.SIN_DOCUMENTO: ("nodet", "r-nodet"),  # un punto sin determinar (ADR-0083, punto 4)
    Outcome.NO_DETERMINADO: ("nodet", "r-nodet"),
}
NOT_APPLICABLE_LOOK = ("na", "r-nodet")
# Un punto sin determinar (y «no se encontró el documento») lleva el tono de su causa
# (`por_hacer.TONOS`, REQ-198): el ícono (el «?» de siempre, en ese color) y la clase que tiñe la caja.
TONE_LOOK = {"nd": ("nodet", "r-nodet"), "mute": ("nodet-mute", "r-mute"),
             "ext": ("nodet-ext", "r-ext"),
             # T-496: los dos probables, con la caja de su estado (`r-prob-cumple`, `r-prob-nocumple`).
             "okp": ("prob-cumple", "r-prob-cumple"), "nop": ("prob-nocumple", "r-prob-nocumple")}


def undetermined_look(clave):
    """`(ícono, clase)` de una causa de `por_hacer.SIN_DETERMINAR`."""
    return TONE_LOOK[por_hacer.TONOS[clave]]
WAITING_LOOK = ("pend", "r-nodet")

# --- La frase llana (REQ-196; spec 026, tablas «Los textos» y de la enmienda, REQ-198) ----------------

# «No se encontró el documento» sin el punto del pliego guardado (REQ-200).
MISSING_DOCUMENT = "la oferta no trae lo que pide este punto del pliego"
PART_MAX = 60  # una parte marcada más larga no entra en la frase
# Motivo -> (con un texto de la oferta, sin texto de la oferta). Las de un punto sin determinar son
# las de la enmienda del 2026-12-05: el nombre ya dice la causa y la frase no la repite.
DOUBT_PHRASES = {
    Doubt.DUDA: ("con lo que encontró no pudo decidir",
                 "ningún archivo leído trae un texto que lo responda"),
    Doubt.SIN_CORROBORAR: ("hay un texto, pero al revisarlo de nuevo no alcanza para afirmarlo",) * 2,
    Doubt.CONTRADICCION: ("dos archivos de la oferta dicen cosas opuestas",) * 2,
    Doubt.LECTURA_INCOMPLETA: (
        "con lo que encontró no pudo decidir, y una parte de la oferta quedó sin leer",
        "no está en lo que se leyó, y una parte de la oferta quedó sin leer"),
    Doubt.SIN_DATO: ("la oferta no trae el dato que pide el pliego",) * 2,
    Doubt.SIN_CITA: ("la frase en que se apoyaba no se encontró tal cual en los archivos",) * 2,
    Doubt.EXTERNO: ("falta cargar la hoja de compliance",) * 2,
    Doubt.NO_SE_PUDO_LEER: ("no se pudo leer el archivo de la oferta",) * 2,
    Doubt.PENDIENTE_INFORME_TECNICO: ("se decide con el informe técnico del área, que todavía no "
                                      "tiene el ok de la Comisión",) * 2,
    Doubt.EN_PORTAL: ("el documento está en el Portal de Compras y falta confirmar si responde a lo "
                      "que pide el pliego",) * 2,
    Doubt.FALTA_COINCIDENCIA: ("el dato del Portal de Compras y la oferta no coinciden",) * 2,
    Doubt.NO_SE_PUDO_EVALUAR: ("el sistema no llegó a evaluar este punto; se puede volver a "
                               "intentar",) * 2,
}
# Sin motivo guardado: como la duda (tabla de la enmienda, «duda o sin motivo»).
UNDETERMINED = DOUBT_PHRASES[Doubt.DUDA]
# Un «no cumple» sin texto de la oferta (lo decidió una regla).
NO_QUOTE_PORTAL = "según los datos del Portal de Compras"
NO_QUOTE = "sin un texto de la oferta que lo muestre"
NOT_APPLICABLE_PHRASES = {
    not_applicable.GUARANTEE_RULE: "la oferta eligió otra forma de garantía",
    not_applicable.OPTION_RULE: "es la condición de una opción que la oferta no usa",
    # T-397 (REQ-205): la condición que pone el pliego y la oferta no cumple.
    not_applicable.CONDITION_RULE: "la condición que pone el pliego no se da en esta oferta",
}

# --- El porqué: las frases fijas de `assessment/combine.py`, dichas con archivos (REQ-193) -----------

# Los valores de `combine.NO_REASON`, por motivo. Un test falla si aparece uno sin su versión.
PLAIN_NO_REASON = {
    combine.DOUBT: "No pudo decidir este requisito con lo que leyó de la oferta.",
    combine.NO_CITATION: ("Llegó a una conclusión, pero la frase en que se apoyaba no se encontró "
                          "tal cual en los archivos de la oferta: sin esa frase no se da por "
                          "concluido."),
    combine.NO_DATA: "La oferta no trae el dato que pide el pliego.",
    combine.INCOMPLETE: "Una parte de la oferta quedó sin leer.",
    combine.CONTRADICTION: "Dos archivos de la oferta dicen cosas opuestas sobre este requisito.",
    combine.EXTERNAL: ("Este requisito se verifica fuera de la oferta: falta cargar la hoja de "
                       "compliance."),
}
# Las que `combine()` escribe como literales: se comparan por su texto exacto.
ALL_READ = ("Se leyeron todos los documentos de la oferta y ninguno es el documento que el "
            "pliego exige.")
ALL_READ_PLAIN = ("Se leyeron {n}archivos de la oferta y ninguno es el documento que pide este "
                  "punto del pliego.")
SOME_UNREAD = ("No se puede afirmar que el documento falta: hay partes de la oferta que no se "
               "pudieron leer.")
SOME_UNREAD_PLAIN = ("No encontró el documento en lo que leyó, pero no puede afirmar que falta: una "
                     "parte de la oferta quedó sin leer.")
NOTHING_READ = "La oferta no tiene documentos leídos."
NOTHING_READ_PLAIN = "La oferta no tiene archivos leídos."

# Otros textos fijos que `assessment/` guarda en la explicación o en la pregunta de un resultado
# (inventario de T-380): `(original, versión llana)`, en este orden. Los que son constantes se
# importan; los literales se copian tal cual (los prueba `tests/journey/test_opinion_fundada.py`).
INVALID_OUTPUT = "El modelo no devolvió una salida válida."  # services/evaluate.py
CLAUSE_INVALID = "el contraste por cláusula no devolvió una salida válida"  # services/evaluate.py
CONTRAST_INVALID = "el contraste no devolvió una salida válida"  # services/evaluate.py
CONTRAST_TOO_LONG = "el pedido no entra en el contexto"  # services/evaluate.py
TOO_LONG_NOTE = ("El pedido no entra en el contexto del modelo: una parte de los documentos de la "
                 "oferta no se pudo leer para este requisito.")  # services/evaluate.TOO_LONG_NOTE
NOT_HELD_QUESTION = ("¿Cómo resuelve la Comisión este requisito? El resultado que propuso el "
                     "modelo no coincide con el de sus condiciones.")  # services/evaluate.py
OPTION_REASONS = (  # options._unsure
    ("el modelo no marcó que la oferta no use la opción",
     "la lectura no indicó que la oferta no use la opción"),
    ("el modelo dice algo sobre la opción y el sistema no ubicó su texto",
     "la lectura dice algo sobre la opción, pero ese texto no se encontró en la oferta"),
    ("el modelo concluyó sobre una condición de la opción",
     "la lectura concluyó algo sobre una condición de la opción"),
    ("el modelo concluyó sobre la opción", "la lectura concluyó algo sobre la opción"),
)
# Textos de una regla que ya no existe (`options._unsure`, retirada en T-394): siguen en los resultados
# evaluados antes y se siguen diciendo en llano, pero ya no están escritos en `assessment/`.
RETIRED_ORIGINALS = frozenset(original for original, _ in OPTION_REASONS)
FIXED = (
    (combine.NOT_EVALUATED_NOTE, ("No se pudo evaluar este requisito: el sistema no obtuvo "
                                  "respuesta a tiempo (dos intentos). Se puede volver a intentar.")),
    # La pregunta por defecto de ese punto (`combine._default_ask`), en lenguaje llano.
    ("El sistema no pudo evaluarlo porque el pedido al modelo no respondió; también puede volver a "
     "evaluarse solo este punto.",
     "El sistema no llegó a evaluarlo: se puede volver a intentar solo con este punto."),
    (INVALID_OUTPUT, ("El sistema no obtuvo una respuesta utilizable al leer la oferta para este "
                      "requisito.")),
    (CLAUSE_INVALID, "la revisión no dio un resultado utilizable"),
    (CONTRAST_INVALID, "la revisión no dio un resultado utilizable"),
    (CONTRAST_TOO_LONG, "el texto era demasiado largo para revisarlo"),
    (TOO_LONG_NOTE, ("Una parte de los archivos de la oferta no se pudo leer para este requisito: "
                     "era demasiado larga para leerla junto con el resto.")),
    (NOT_HELD_QUESTION, ("¿Cómo resuelve la Comisión este requisito? El resultado de la lectura no "
                         "coincide con el de sus condiciones, revisadas una por una.")),
    # prompting.missing_note y missing_question
    ("no se encontró letra por letra en los documentos de la oferta",
     "no se encontró tal cual en los archivos de la oferta"),
    # criteria (cumple por ausencia), options (no aplica), presentation, combine (preguntas)
    ("todos los documentos de la oferta", "todos los archivos de la oferta"),
    ("ni los documentos de la oferta (", "ni los archivos de la oferta ("),
    ("ninguno de los documentos leídos (", "ninguno de los archivos leídos ("),
    ("¿Cuál de los documentos de la oferta rige", "¿Cuál de los archivos de la oferta rige"),
    # verifier.REASONED_LABEL (cierre de una pregunta)
    ("Lo que observó el verificador", "Lo que observó la revisión"),
    *OPTION_REASONS,
    *((a[:1].upper() + a[1:], b[:1].upper() + b[1:]) for a, b in OPTION_REASONS),
)
# services/evaluate.py: la conclusión que no coincide con la de sus condiciones.
NOT_SUSTAINED = re.compile(r"El resultado que propuso el modelo \(«(?P<said>[^»]*)»\) no coincide con "
                           r"el de sus condiciones: el sistema no lo da por concluido\.")
SAID = {"cumple": "cumple", "no_cumple": "no cumple", "no_consta": "no consta",
        "no_determinado": "no se puede afirmar"}  # REQ-198: «no determinado» no es un nombre
# Las palabras que ninguna versión llana conserva (un test lo comprueba).
JARGON = re.compile(r"modelo|contraste|salida válida|corrida|pedido|\bgrupos?\b|ancla|"
                    r"documentos? de la oferta|verificador", re.I)


# Las frases fijas que arman `options.py`, `criteria.py` y `presentation.py` con la lista de los
# archivos leídos entre paréntesis (ya dichas con «archivos»): con más de 3 nombres se dice la
# cantidad; la lista entera está en «Con qué evidencia».
NAMED_LIST = re.compile(r"(?P<all>todos )?los archivos (?P<kind>de la oferta|leídos) "
                        r"\((?P<names>«[^»]*»(?:, «[^»]*»)*)\)")
LIST_MAX = 3


def _count_names(match):
    count = len(re.findall(r"«[^»]*»", match["names"]))
    if count <= LIST_MAX:
        return match.group(0)
    return f"los {count} archivos {match['kind']}"


def _sustained(match):
    said = SAID.get(match["said"], match["said"].replace("_", " "))
    return (f"La lectura concluyó «{said}», pero eso no coincide con el resultado de sus "
            "condiciones, revisadas una por una: no se da por concluido.")


# `combine.apply_contrast`: «… El contraste no corroboró la conclusión (no|parcial): motivo»; y
# `verifier.decide`, lo mismo con «El verificador externo» (y un punto final si no hay motivo).
CONTRAST = re.compile(r"\s*El (?:contraste|verificador externo) no corroboró la conclusión "
                      r"\((?P<answer>[^)]*)\)(?::\s*(?P<reason>.*?)|\.)?\s*$", re.S)
FIRST_READING = "En una primera lectura concluyó: {}"
NOT_HELD = "Al revisar esa conclusión contra el texto citado, no se sostuvo"
PARTLY_HELD = "Al revisar esa conclusión contra el texto citado, se sostuvo solo en parte"

# Los alias de documento del pedido al modelo (`prompting.doc_alias`). Nunca se muestran. Es alias
# `[D12]` entre corchetes, siempre; sin corchetes, solo después de «documento(s)», «archivo(s)» o
# «doc.», o solo entre paréntesis «(D5)», y nunca si le sigue «:» y un número o una unidad («D3:
# 1.100 UI» es la vitamina). Con su sustantivo se reemplaza la frase entera: «El documento de la
# oferta [D1]» → «El archivo «título» de la oferta».
_BRACKET = r"\[D\d{1,3}\]"
_BARE = (r"D\d{1,3}(?![\w\]])(?!\s*:\s*\d)"
         r"(?!\s*(?:UI|mg|mcg|µg|g|kg|ml|cc|l|%)(?![\w]))")
_ITEM = rf"(?:{_BRACKET}|{_BARE})"
_SEP = r"\s*(?:,|\by\b|\be\b|\bo\b|\ba\b)\s*"  # «[D2] a [D10]» es un rango
_PRE = r"(?P<pre>(?:[Ee]n el|[Dd]el|[Aa]l|[Ee]l|[Dd]e los|[Ee]n los|[Ll]os|[Uu]n)\s+)?"
WITH_NOUN = re.compile(
    rf"(?<![\w\[]){_PRE}(?P<noun>[Dd]ocumentos?|[Aa]rchivos?|[Dd]oc\.)(?P<mid>\s+de la oferta)?"
    rf"\s+(?P<list>{_ITEM}(?:{_SEP}{_ITEM})*)")
BRACKETS = re.compile(rf"(?<![\w\[]){_PRE}(?P<list>{_BRACKET}(?:{_SEP}{_BRACKET})*)(?![\w\]])")
IN_PARENS = re.compile(r"(?<=\()(?P<list>D\d{1,3})(?=\s*[),])")
# T-477: un alias suelto («el texto del D1», «los D1 y D2») sin sustantivo ni corchetes; exige el artículo para
# no tocar una sigla que casualmente empieza con D y un número. Solo fuera de las citas entre «».
_PRE_BARE = r"(?P<pre>(?:[Ee]n el|[Dd]el|[Aa]l|[Ee]l|[Dd]e los|[Ee]n los|[Ll]os)\s+)"
BARE_ALIAS = re.compile(rf"(?<![\w\[]){_PRE_BARE}(?P<list>{_BARE}(?:{_SEP}{_BARE})*)")
_NUMBER = re.compile(r"D(\d{1,3})")
UNKNOWN_FILE = "un archivo de la oferta"
UNKNOWN_FILES = "archivos de la oferta"


def _join(items):
    """«a», «a y b», «a, b y c»."""
    items = list(items)
    if len(items) < 2:
        return "".join(items)
    return ", ".join(items[:-1]) + " y " + items[-1]


def _keep_case(original, text):
    return text[:1].upper() + text[1:] if original[:1].isupper() else text


def _numbers(listed):
    """Los números de alias de una lista («[D1], [D2] y [D3]»), con los rangos («[D2] a [D10]»)
    abiertos, sin repetir."""
    parts = re.split(r"\s*(,|\by\b|\be\b|\bo\b|\ba\b)\s*", listed)
    numbers, previous, ranged = [], None, False
    for part in parts:
        if part == "a":
            ranged = True
            continue
        found = _NUMBER.search(part)
        if not found:
            continue
        number = int(found.group(1))
        if ranged and previous is not None and number > previous:
            numbers.extend(range(previous + 1, number + 1))
        else:
            numbers.append(number)
        previous, ranged = number, False
    return list(dict.fromkeys(numbers))


def _files_noun(names, unknown, tail):
    """`(texto, plural)` de los archivos nombrados: hasta 3 se nombran; con más, su cantidad. Los que
    no se resuelven se dicen «otro archivo de la oferta» (o «otros N…»)."""
    total = len(names) + unknown
    if total > 3:
        return f"{total} archivos de la oferta", True
    if not unknown:
        quoted = _join(f"«{name}»" for name in names)
        return (f"archivos {quoted}" if total > 1 else f"archivo {quoted}") + tail, total > 1
    if not names:
        return (UNKNOWN_FILES if total > 1 else UNKNOWN_FILE), total > 1
    other = "otro archivo de la oferta" if unknown == 1 else f"otros {unknown} archivos de la oferta"
    return "archivos " + _join([f"«{name}»" for name in names] + [other]), True


def _alias_text(match, titles, parens=False):
    """El reemplazo de un alias (o una lista o un rango de alias, con su sustantivo y su artículo)
    con el nombre de los archivos que se resuelven sin ambigüedad; el que no, «un archivo de la
    oferta» (o «otro archivo de la oferta» junto a los que sí)."""
    groups = match.groupdict()
    numbers = _numbers(match["list"])
    names = list(dict.fromkeys(titles[n] for n in numbers if titles.get(n)))
    unknown = sum(1 for n in numbers if not titles.get(n))
    pre = (groups.get("pre") or "").strip()
    noun_word = groups.get("noun") or ""
    tail = " de la oferta" if groups.get("mid") else ""
    article = pre.lower()
    start, end = match.start(), match.end()
    if (not pre and not noun_word and match.string[start - 1:start] == "("
            and match.string[end:end + 1] == ")"):
        parens = True  # «una Póliza ([D4])» → «una Póliza (archivo «t»)»
    noun, many = _files_noun(names, unknown, tail)
    definite = bool(names) and (not unknown or len(names) + unknown > 1) or len(names) + unknown > 3
    if parens:
        return noun
    if definite:
        if article in ("del", "de los"):
            text = f"de los {noun}" if many else f"del {noun}"
        elif article == "al":
            text = f"a los {noun}" if many else f"al {noun}"
        elif article in ("en el", "en los"):
            text = f"en los {noun}" if many else f"en el {noun}"
        else:
            text = f"los {noun}" if many else f"el {noun}"
    else:
        if article in ("del", "de los"):
            text = f"de {noun}"
        elif article == "al":
            text = f"a {noun}"
        elif article in ("en el", "en los"):
            text = f"en {noun}"
        else:
            text = noun
    sentence_start = start == 0 or match.string[:start].rstrip().endswith((".", ":", "\n"))
    if pre:
        return _keep_case(pre, text)
    if noun_word[:1].isupper():
        return text[:1].upper() + text[1:]
    return text[:1].upper() + text[1:] if sentence_start else text


def alias_titles(run, step_documents):
    """`{número de alias: título del archivo}` de un resultado: el alias `D<n>` es el documento n.º
    `n` de un pedido de lectura (`prompting.render_documents`). Se resuelve si en todos los pedidos
    del requisito ese número es el mismo documento; si no, queda `None` (ambiguo)."""
    record = {entry["document"]: entry for entry in (getattr(run, "documents", None) or [])
              if isinstance(entry, dict) and "document" in entry}
    seen = {}
    for documents in step_documents:
        entries = [e for e in documents or [] if isinstance(e, dict) and "document" in e]
        for number, entry in enumerate(entries, start=1):
            seen.setdefault(number, set()).add(entry["document"])
    titles = {}
    for number, ids in seen.items():
        title = record.get(next(iter(ids)), {}).get("title") if len(ids) == 1 else None
        titles[number] = title or None
    return titles


def _stored_texts(result):
    """La explicación y el texto y el dato de cada condición guardada, juntos."""
    parts = [result.explanation or ""]
    for item in (result.facts or {}).get("condiciones") or []:
        parts += [str(item.get("condicion") or ""), str(item.get("dato") or "")]
    return " ".join(parts)


def _names_files(text):
    """Si la explicación trae un alias de documento o la frase de «se leyeron todos»."""
    return bool(text) and (ALL_READ in text or any(
        pattern.search(text) for pattern in (WITH_NOUN, BRACKETS, IN_PARENS, BARE_ALIAS)))


def name_files(text, titles):
    """`text` con cada alias de documento dicho con el nombre del archivo (ver `alias_titles`)."""
    text = WITH_NOUN.sub(lambda match: _alias_text(match, titles), text or "")
    text = BRACKETS.sub(lambda match: _alias_text(match, titles), text)
    text = IN_PARENS.sub(lambda match: _alias_text(match, titles, parens=True), text)
    parts = _QUOTED.split(text)
    for i in range(0, len(parts), 2):  # el alias suelto, solo fuera de las citas literales (T-477)
        parts[i] = BARE_ALIAS.sub(lambda match: _alias_text(match, titles), parts[i])
    return "".join(parts)


# T-455: lo que el sistema dice con sus palabras sale con el formato de acá (montos y cantidades con coma
# decimal y punto de mil, fechas día/mes/año); lo que va entre comillas angulares es una cita literal y no
# se toca.
_QUOTED = re.compile(r"(«[^»]*»)")
_NUMBER_PHRASE = re.compile(r"\b(monto|importe|precio|total de la oferta|total|cantidad)(:?) (\d+\.\d{2,4})\b",
                            re.IGNORECASE)
# T-458: un número suelto con punto decimal (2 a 4 decimales) y al menos 4 dígitos enteros, como lo manda el
# Portal («5045030.00»). No toca números de punto o artículo del pliego (7.5.1), códigos con letras o
# guiones, fechas ni cantidades que ya llevan coma o punto de mil.
# Un número suelto se toma por monto solo si tiene la forma en que el Portal los escribe: cinco o más dígitos
# enteros con dos decimales, o cuatro decimales. «versión 2022.05» o «Dec. 1030.16» no se tocan (T-459).
_BARE_AMOUNT = re.compile(r"(?<![\w.,/-])(\d{5,}\.\d{2}|\d{4,}\.\d{4})(?![\d%]|[.,]\d|\w|-)")
_ISO_DATE = re.compile(r"(?<![\d-])(\d{4})-(\d{2})-(\d{2})(?![\d-])")


def local_number(value, money=True):
    """`5045030.00` como `5.045.030,00` (`7390.1250` como `7.390,125`; una cantidad entera, sin decimales)."""
    number = Decimal(value)
    if not money and number == number.to_integral_value():
        return f"{int(number):,}".replace(",", ".")
    exponent = -number.normalize().as_tuple().exponent
    decimals = max(2, exponent) if money else max(0, exponent)
    return f"{number:,.{decimals}f}".translate(str.maketrans(",.", ".,"))


def _local_phrase(found):
    name, colon, value = found.groups()
    money = name.lower() != "cantidad"
    shown = local_number(value, money)
    return f"{name}{colon} {'$ ' if name.lower() in ('monto', 'importe') else ''}{shown}"


def local_format(text):
    """`text` con los montos, las cantidades y las fechas del Portal en formato local, solo fuera de las
    citas literales entre «»."""
    parts = _QUOTED.split(text or "")
    for i in range(0, len(parts), 2):
        done = _NUMBER_PHRASE.sub(_local_phrase, parts[i])
        done = _BARE_AMOUNT.sub(lambda found: local_number(found.group(1)), done)
        parts[i] = _ISO_DATE.sub(r"\3/\2/\1", done)
    return "".join(parts)


def plain_fixed(text, files=None):
    """`text` con las frases fijas de `combine.py` dichas con archivos y sin «el modelo». `files`
    es cuántos archivos se leyeron (o `None` si no se sabe)."""
    for doubt, original in combine.NO_REASON.items():
        text = text.replace(original, PLAIN_NO_REASON[doubt])
    count = f"los {files} " if files else "los "
    text = text.replace(ALL_READ, ALL_READ_PLAIN.format(n=count))
    text = text.replace(SOME_UNREAD, SOME_UNREAD_PLAIN)
    text = text.replace(NOTHING_READ, NOTHING_READ_PLAIN)
    text = NOT_SUSTAINED.sub(_sustained, text)
    for original, plain in FIXED:
        text = text.replace(original, plain)
    return local_format(NAMED_LIST.sub(_count_names, text))


def why_of(explanation, titles=None, files=None):
    """Los párrafos del porqué: la explicación guardada con los tres arreglos de presentación (el
    contraste en dos párrafos, los alias con el nombre del archivo y las frases fijas con archivos).
    No cambia el texto guardado."""
    text = (explanation or "").strip()
    if not text:
        return []
    paragraphs = []
    found = CONTRAST.search(text)
    if found:
        first = text[:found.start()].strip()
        reason = (found["reason"] or "").strip()
        held = PARTLY_HELD if found["answer"].strip() == "parcial" else NOT_HELD
        if first:
            paragraphs.append(FIRST_READING.format(first))
        paragraphs.append(f"{held}: {reason}" if reason else f"{held}.")
    else:
        paragraphs.append(text)
    return [name_files(plain_fixed(p, files), titles or {}) for p in paragraphs]


# --- Los nombres -----------------------------------------------------------------------------------


def is_waiting_report(result):
    return result.outcome == Outcome.NO_DETERMINADO and result.doubt == Doubt.PENDIENTE_INFORME_TECNICO


def undetermined_name(result, quoted=False, *, evidence):
    """El nombre de un «no determinado» de `result`: el de su causa (`por_hacer.cause_of`, REQ-198).
    `quoted`: el resultado tiene una cita de la oferta. `evidence`: su `inclination.Evidence`
    (obligatoria, T-492: es de donde sale «Probablemente cumple» o «no cumple»; ver `Opinion.evidence`
    y `por_hacer.evidence_of_page`)."""
    return por_hacer.RESULTADOS[por_hacer.cause_of(result, quoted, evidence)]


def name_of(result, quoted=False, *, evidence):
    """El nombre del resultado que propuso el sistema, el de `por_hacer.RESULTADOS`; el de un «no
    determinado», el de su causa. `quoted`: el resultado tiene una cita de la oferta; `evidence`, como
    en `undetermined_name`."""
    if not_applicable.shows_not_applicable(result):
        # T-397 (REQ-205): el «No aplica» por una condición que no se da lleva su nombre completo.
        if (result.facts or {}).get("regla") == not_applicable.CONDITION_RULE:
            return not_applicable.CONDITION_LABEL
        return NOT_APPLICABLE
    if is_waiting_report(result):
        return WAITING
    if por_hacer.is_signature_pending(result):
        return por_hacer.NOMBRE_FIRMA  # T-413 (REQ-213): «Cumple, falta mirar la firma»
    if result.outcome == Outcome.NO_DETERMINADO:
        return undetermined_name(result, quoted, evidence=evidence)
    return NAMES[result.outcome]


def look_of(result, quoted=False, *, evidence):
    """`(ícono, clase)` del resultado que propuso el sistema; el de un sin determinar, el tono de su
    causa. `quoted`: el resultado tiene una cita de la oferta; `evidence`, como en `undetermined_name`."""
    if not_applicable.shows_not_applicable(result):
        return NOT_APPLICABLE_LOOK
    if is_waiting_report(result):
        return WAITING_LOOK
    if result.outcome == Outcome.SIN_DOCUMENTO:
        return undetermined_look(por_hacer.FD)
    if result.outcome == Outcome.NO_DETERMINADO:
        return undetermined_look(por_hacer.cause_of(result, quoted, evidence))
    return LOOK[result.outcome]


Where = namedtuple("Where", "label part")  # el punto del pliego y la parte marcada de su oración
NO_WHERE = Where("", "")


def _point(label):
    return f"el punto {label} del pliego" if label else "este punto del pliego"


def missing_phrase(where=None):
    """«falta «…» · punto 7.5.3 del pliego» si la parte marcada del requisito es corta; si no, o sin
    punto guardado, «la oferta no trae lo que pide el punto 7.5.3 del pliego» (REQ-200)."""
    label, part = where or NO_WHERE
    if label and part and len(part) <= PART_MAX:
        return f"falta «{part}» · punto {label} del pliego"
    return f"la oferta no trae lo que pide {_point(label)}"


def _more(count, one, many):
    return "" if count < 1 else f" y {count} {one if count == 1 else many} más"


def unreadable_phrase(found):
    """«no se pudo leer la página 3 del archivo «X»» (con varias páginas, la primera y cuántas más)
    de lo guardado en `facts["ilegible"]`; vacío si no trae lo necesario."""
    if not isinstance(found, dict):
        return ""
    pages = [p for p in [found.get("pagina"), *(found.get("paginas") or [])] if p]
    title = found.get("documento") or found.get("archivo") or ""
    if not pages or not title:
        return ""
    return (f"no se pudo leer la página {pages[0]} del archivo «{title}»"
            + _more(len(set(pages)) - 1, "página", "páginas"))


def _gap_text(gaps):
    """«la página N del archivo «X»» (con más, la primera y cuántas más) de `read.gaps`."""
    title, pages = gaps[0]
    total = sum(len(set(numbers)) for _, numbers in gaps)
    return (f"la página {pages[0]} del archivo «{title}»" + _more(total - 1, "página", "páginas"))


def unread_phrase(gaps):
    """«no está en lo que se leyó, y quedó sin leer la página N del archivo «X»» de `read.gaps`
    (`(título, [páginas])`); vacío si no quedó nada sin leer."""
    if not gaps:
        return ""
    return f"no está en lo que se leyó, y quedó sin leer {_gap_text(gaps)}"


def consultas_of(result):
    """Los nombres de las consultas externas guardados (`facts["externo"]["consultas"]`): vacío si no
    hay registro."""
    found = (result.facts or {}).get("externo") if getattr(result, "facts", None) else None
    names = found.get("consultas") if isinstance(found, dict) else None
    return [str(n).strip() for n in names or [] if str(n).strip()] if isinstance(
        names, (list, tuple)) else []


def _consulta_form(name):
    """`(preposición, nombre)`: «al» y «Registro de Proveedores». Si el nombre guardado no empieza con
    artículo (ni es un registro) no se inventa el género: «a: situación de deuda del oferente»."""
    low = name.lower()
    if low.startswith("el "):
        return "al ", name[3:]
    if low.startswith(("la ", "los ", "las ")):
        return "a ", name
    if low.startswith("registro "):
        return "al ", name
    return "a: ", name


def consultas_phrase(names):
    """«al Registro de Proveedores» (con varias, «… y a …»); sin registro guardado, «se verifica
    fuera de la oferta»."""
    if not names:
        return "se verifica fuera de la oferta"
    return " y ".join(f"{prefix}{name}" for prefix, name in map(_consulta_form, names))


def phrase_of(result, quoted=False, portal=False, where=None, gaps=None):
    """La frase llana de qué pasó, sin el nombre interno del motivo. Vacía para «Cumple» y para un
    «No cumple» con un texto de la oferta. `quoted`: el resultado tiene una cita de la oferta;
    `portal`: tiene un dato del Portal; `where`: el punto del pliego y la parte marcada de su
    oración (`Where`); `gaps`: lo que quedó sin leer (`ReadDocuments.gaps`). Feature 027 (REQ-200)
    dice qué falta cuando el sistema no afirma."""
    if not_applicable.shows_not_applicable(result):
        rule = (result.facts or {}).get("regla")
        return NOT_APPLICABLE_PHRASES.get(rule, NOT_APPLICABLE_PHRASES[
            not_applicable.GUARANTEE_RULE])
    if result.outcome == Outcome.CUMPLE:
        return ""
    if result.outcome == Outcome.NO_CUMPLE:
        if quoted:
            return ""
        return NO_QUOTE_PORTAL if portal else NO_QUOTE
    if result.doubt != Doubt.EXTERNO and causal_phrase(result):
        return causal_phrase(result)  # T-397: la causa la dijo la condición o la ausencia
    if result.outcome == Outcome.SIN_DOCUMENTO:
        return missing_phrase(where)
    doubt = result.doubt or ""
    label = (where or NO_WHERE).label
    if doubt == Doubt.EXTERNO:
        return consultas_phrase(consultas_of(result))
    if doubt == Doubt.NO_SE_PUDO_LEER:
        found = (unreadable_phrase((result.facts or {}).get("ilegible"))
                 or (f"no se pudo leer {_gap_text(gaps)}" if gaps else ""))
        if found:
            return found
    elif doubt == Doubt.SIN_DATO or (doubt in ("", Doubt.DUDA) and not quoted):
        # T-441: con un motivo propio guardado, el genérico «la oferta no trae…» lo contradice: se calla.
        explanation = (getattr(result, "explanation", "") or "").strip()
        phrase = missing_phrase(where)
        if (doubt == Doubt.SIN_DATO and explanation and not is_fixed_explanation(explanation)
                and not phrase.startswith("falta «")):
            return ""
        return phrase
    elif doubt == Doubt.SIN_CORROBORAR:
        return ("hay un texto, pero al revisarlo no alcanza para afirmar lo que pide "
                f"{_point(label)}")
    elif doubt == Doubt.LECTURA_INCOMPLETA and not quoted and gaps:
        return unread_phrase(gaps)
    phrases = DOUBT_PHRASES.get(doubt) or UNDETERMINED
    return phrases[0] if quoted else phrases[1]


def outcome_name(value, result=None, quoted=False, *, evidence):
    """El nombre de un resultado guardado (`Outcome`) para la lista de «Corregir» y la línea de una
    decisión: «Falta el documento» para `sin_documento` (T-421); el «no determinado» de `result` con el nombre de su causa (el que tendría su celda:
    REQ-197, REQ-198); si no, el de `RESULTADOS`. `quoted`: `result` tiene una cita de la oferta;
    `evidence`: la de `result` (obligatoria, como en `undetermined_name`)."""
    if value == Outcome.SIN_DOCUMENTO:
        return NAMES[value]
    if value == Outcome.NO_DETERMINADO:
        return por_hacer.RESULTADOS[
            por_hacer.cause_of(result, quoted, evidence) if result is not None
            else por_hacer.cause("", quoted)]
    return NAMES.get(value, "")


def options(choices, result=None, quoted=False, *, evidence):
    """Las opciones de «Corregir» (`(valor, etiqueta)` de `Outcome`) con los nombres de arriba."""
    return [(value, outcome_name(value, result, quoted, evidence=evidence)) for value, _ in choices]


def corrected_options(result, quoted=False, *, evidence):
    """Los resultados a los que se puede corregir: todos menos el propuesto."""
    return options([(v, label) for v, label in Outcome.choices if v != result.outcome],
                   result, quoted, evidence=evidence)


def cell_name(cell, waiting, quoted, evidence):
    """El nombre del resultado vigente de una celda de la matriz, el de la celda del Cuadro.
    `quoted`: los ids de los resultados con una cita de la oferta (`por_hacer.PorHacer.citados`);
    `evidence`: `{id del resultado: Evidence}` (`por_hacer.PorHacer.evidencias`)."""
    return por_hacer.RESULTADOS[por_hacer.visible_state(cell, waiting, quoted, evidence)]


def cell_note(cell):
    """Lo que va debajo del nombre en la celda: nada (T-421). «Falta el documento» ya es el nombre del
    resultado «no se encontró el documento» y no se repite debajo."""
    return ""


# --- La evidencia ----------------------------------------------------------------------------------


def fold_quote(text):
    """`(comienzo, plegada, caracteres)` de una cita: con el mismo criterio que un punto del pliego
    (`journey/points.py`: las primeras líneas y como máximo esos caracteres), la cita larga muestra su
    comienzo y el texto entero va plegado. Una cita corta se muestra entera (`plegada` es falso). No
    cambia el texto guardado."""
    text = text or ""
    head = "\n".join(text.split("\n")[:points.HEAD_LINES])
    if len(head) > points.HEAD_CHARS:
        cut = head.rfind(" ", 0, points.HEAD_CHARS)
        head = head[:cut if cut > points.HEAD_CHARS // 2 else points.HEAD_CHARS]
    if len(head) >= len(text):
        return text, False, len(text)
    return head.rstrip() + " …", True, len(text)


@dataclass
class Quote:
    """Una cita (de la oferta, de la norma o de una respuesta), con su comienzo y si va plegada."""

    citation: object
    head: str
    folded: bool
    chars: int
    by: str = ""  # de una respuesta de la Comisión: «quién · cuándo»


def _quotes(citations):
    return [Quote(c, *fold_quote(c.text), by=answer_line(c)) for c in citations]


@dataclass
class PortalGroup:
    """Los datos del Portal de una misma fuente: se muestran juntos y la fuente (enlace y fecha) una
    sola vez. `head` son los primeros a la vista y `rest` el resto, plegado."""

    item: object
    label: str
    head: list = field(default_factory=list)
    rest: list = field(default_factory=list)

    @property
    def total(self):
        return len(self.head) + len(self.rest)


SHOWN_PORTAL = 3  # datos del Portal a la vista por fuente; el resto va plegado


# T-477: el texto guardado de un dato del Portal puede cerrar con «(enlace <dirección>, consultado el <fecha>)»
# (la cita de los requisitos de participación). La pantalla ya dice la página y la fecha de consulta en el
# pie de la fuente (`portal/_fuente_dato.html`, con la hora local): se muestra sin esa parte. El texto
# guardado no se toca.
_PORTAL_LINK = re.compile(r"\s*\(enlace \S+, consultado el \d{2}/\d{2}/\d{4}\)")


def portal_text(text):
    """El texto de un dato del Portal para la pantalla: en formato local y sin la dirección ni la fecha
    que el pie de la fuente ya dice."""
    return local_format(_PORTAL_LINK.sub("", text or "")).strip()


def portal_groups(citations):
    """Los datos del Portal agrupados por su fuente (el ítem de origen y la etiqueta), en el orden de
    la evaluación."""
    groups = {}
    for citation in citations:
        # Una misma página del Portal puede traer datos de fuentes distintas (cuadro comparativo, acta
        # de apertura): cada dato queda bajo su propia etiqueta (P3).
        group = groups.setdefault((citation.portal_item_id, citation.label), PortalGroup(
            item=citation.portal_item, label=citation.label))
        (group.head if len(group.head) < SHOWN_PORTAL else group.rest).append(portal_text(citation.text))
    return list(groups.values())


def _pages(numbers):
    numbers = [str(n) for n in numbers]
    return f"la página {numbers[0]}" if len(numbers) == 1 else f"las páginas {_join(numbers)}"


def unread_line(gaps, missing=True):
    """«Quedó sin leer: la página 4 del archivo «x». Lo que falta podría estar ahí.» (vacío si no
    quedó nada sin leer). Con `missing` falso (el sistema concluyó «cumple») no se dice lo último."""
    if not gaps:
        return ""
    parts = [f"{_pages(pages)} del archivo «{title}»" for title, pages in gaps]
    text = f"Quedó sin leer: {'; '.join(parts)}."
    return f"{text} Lo que falta podría estar ahí." if missing else text


def _files(count):
    return "1 archivo" if count == 1 else f"{count} archivos"


@dataclass
class QuestionView:
    """Lo que el sistema le pregunta o le pide a la Comisión sobre el punto: una pregunta o una
    subsanación, con su ancla (las usan los enlaces de otras pantallas)."""

    anchor: str
    title: str
    note: str = ""
    kind: str = "pregunta"
    done: bool = False
    icon: str = ""
    state: str = ""
    registered: list = field(default_factory=list)
    link: str = ""
    link_text: str = ""
    label: str = ""  # «Pregunta 1 de 2» si el punto tiene más de una


@dataclass
class Opinion:
    """La opinión del sistema sobre un punto, lista para `journey/_opinion.html`."""

    result: object
    icon: str
    css: str
    name: str
    phrase: str = ""
    why: list = field(default_factory=list)  # párrafos del porqué
    conditions: list = field(default_factory=list)  # las condiciones del requisito, una por una
    sentences: list = field(default_factory=list)  # la oración del pliego con su punto (T-379)
    pliego_fallback: str = ""  # sin oración guardada: la cita del requisito
    quotes: list = field(default_factory=list)  # citas de la oferta (`Quote`)
    read: object = None  # sin cita: los archivos leídos (`ReadDocuments`)
    external: bool = False  # se verifica con la hoja de compliance, no leyendo la oferta
    portal: list = field(default_factory=list)  # datos del Portal (`PortalGroup`)
    norms: list = field(default_factory=list)  # citas de la norma (`Quote`)
    answers: list = field(default_factory=list)  # citas de respuestas de la Comisión (`Quote`)
    unread: str = ""  # «Quedó sin leer: …»
    questions: list = field(default_factory=list)  # `QuestionView`
    external_line: str = ""  # «Etapas fuera del equipo: …»

    @property
    def nothing_found(self):
        """Lo que dice «Qué encontró en la oferta» cuando no hay nada (T-441)."""
        rule = (getattr(self.result, "facts", None) or {}).get("regla")
        return NO_PRESENTATION if rule in PRESENTATION_RULES else NO_TEXT
    version: object = None  # la versión de la matriz con que se evaluó
    titles: dict = field(default_factory=dict)  # los alias de documento resueltos (`alias_titles`)
    absence: bool = False  # «cumple por ausencia»: la evidencia nombra los archivos leídos (P3)
    # Feature 027 (T-382): la opinión que no afirma.
    cause: str = ""  # `por_hacer.NE`, `EI` o `DF` si el punto está sin determinar; si no, vacío
    where: object = NO_WHERE  # el punto del pliego y la parte marcada de su oración
    missing: list = field(default_factory=list)  # `MissingLine`: «Qué falta»
    searched: object = None  # `Searched`: «Dónde se buscó»
    full: list = field(default_factory=list)  # la explicación completa de la lectura, plegada
    consultas: list = field(default_factory=list)  # las consultas externas guardadas
    offer_number: object = None  # el número de la oferta (para la hoja de compliance)
    clash: bool = False  # la revisión de la ausencia encontró un texto que podría contradecir el punto
    found_first: list = field(default_factory=list)  # `Proof` de `facts` que van primero en «Qué encontró»
    # Feature 028 (T-397): lo que el código verificó y la pantalla muestra.
    account: object = None  # `Account`: la cuenta que hizo el código (REQ-210), o que no pudo hacer
    ground: object = None  # `Ground`: el «No aplica» fundado por una condición que no se da (REQ-205)
    reach: object = None  # `Reach`: las páginas sin leer de este punto y si podían responderlo (REQ-208)
    # Feature 034 (T-492): la evidencia guardada (`inclination.Evidence`) de la que sale el nombre del punto.
    evidence: object = None

    @property
    def probable(self):
        """Hacia dónde se inclina el punto si es «Probablemente cumple» (`"cumple"`) o «Probablemente no
        cumple» (`"no_cumple"`); vacío si no es un probable (T-496)."""
        return {por_hacer.PC: inclination.CUMPLE, por_hacer.PN: inclination.NO_CUMPLE}.get(self.cause, "")

    @property
    def both_senses(self):
        """Hay evidencia en los dos sentidos y el punto sigue «Para revisar» (REQ-248, T-496)."""
        found = self.evidence
        against = found is not None and (found.for_no_cumple or getattr(found, "blocked", ""))
        return bool(found is not None and found.candidate and found.for_cumple and against)

    @cached_property
    def reads(self):
        """Lo que la ficha dice de la evidencia de un probable o de un punto con los dos sentidos (el
        archivo con su nombre, la página y el fragmento literal): se lee del paso guardado solo si hace
        falta (T-496)."""
        from evaluon.journey import opinion_evidencia  # importa este módulo: se carga al usarlo
        if not (self.probable or self.both_senses):
            return opinion_evidencia.Reads()
        return opinion_evidencia.reads_of(self.result, self.evidence)

    @cached_property
    def read_fragments(self):
        """Los fragmentos literales de lo que encontró el sistema (P3) que la lista «Qué encontró en la
        oferta» todavía no muestra: los del paso de lectura que no están entre las citas del resultado."""
        shown = {(q.citation.document_id, q.citation.page) for q in self.quotes}
        found = [item for item in (self.reads.cumple, self.reads.no_cumple)
                 if item.fragment and (item.document_id, item.page) not in shown]
        return [item for i, item in enumerate(found) if item not in found[:i]]

    @cached_property
    def norms_seen(self):
        """T-470: la línea de «Ver el detalle» con los artículos que el sistema tuvo a la vista."""
        return norms_seen_line(self.result)

    @cached_property
    def pliego_pide(self):
        """Lo que pide el punto del pliego, para la línea «El pliego pide:» arriba de la opinión (T-413): la
        oración entera del requisito (o la cita guardada); cortada en palabra entera si pasa de
        `PLIEGO_PIDE_MAX` caracteres. Vacío si no hay."""
        # La oración entera, nunca el fragmento solo (REQ-192).
        text = next((" ".join(s.text.split()) for s in self.sentences if s.text.strip()),
                    "") or " ".join((self.pliego_fallback or "").split())
        if len(text) > PLIEGO_PIDE_MAX:
            cut = text.rfind(" ", 0, PLIEGO_PIDE_MAX)
            text = text[:cut if cut > PLIEGO_PIDE_MAX // 2 else PLIEGO_PIDE_MAX].rstrip(" ,;:") + "…"
        return text

    @cached_property
    def summary(self):
        """Lo que se ve de la ficha del punto: el resultado y su razón, la prueba y qué hacer, en tres
        líneas como máximo (T-413; REQ-205, REQ-207, REQ-208, REQ-210, REQ-213). Todo lo demás de esta
        opinión va plegado en «Ver el detalle»."""
        from evaluon.journey import opinion_frases  # importa este módulo: se carga al usarlo
        return opinion_frases.summary_of(self)

    @property
    def layout(self):
        """`"falta"` (no encontrado o evidencia insuficiente), `"externa"` (una consulta externa) o
        vacío: el punto afirma o espera el informe técnico y se muestra como antes."""
        if self.cause == por_hacer.DF:
            return LAYOUT_EXTERNAL
        return LAYOUT_MISSING if self.cause in por_hacer.CAUSAS_DE_FALTA else ""

    def say(self, text):
        """Un texto guardado del resultado (la explicación, una condición, una pregunta) dicho sin
        jerga ni alias de documento. Todo texto del resultado que muestra la opinión pasa por acá."""
        said = name_files(plain_fixed(text or "", self.read_count or None), self.titles)
        if self.clash:
            said = CLASH_NO_DATA.sub(CLASH_NOTE, CLASH_ASK.sub(CLASH_QUESTION, said))
        return said

    @property
    def read_count(self):
        return len(self.read.files) if self.read is not None else 0

    @property
    def portal_decided(self):
        """El punto «Cumple» por la regla de la presentación atada al Portal: se decide con el dato del
        Portal, igual para todas las ofertas, sin mirar sus archivos (T-477). Se lee el campo cerrado
        `regla`."""
        return (self.result.outcome == Outcome.CUMPLE
                and (self.result.facts or {}).get("regla") == presentation.RULE_PORTAL_ELECTRONIC)

    @property
    def read_line(self):
        """Sin cita de la oferta: qué archivos se leyeron (REQ-193)."""
        if self.portal_decided:
            return "Este punto se decide con el dato del Portal; no depende de los archivos de la oferta."
        if self.external:
            return "No se resuelve leyendo la oferta: se verifica con la hoja de compliance."
        if self.absence and self.read is not None and self.read.files and self.read.exact:
            count = self.read_count
            return (f"se leyó 1 archivo y no lo contradice." if count == 1 else
                    f"se leyeron {count} archivos y ninguno lo contradice.")
        if self.read is None or not self.read.files:
            return "No quedó registrado qué archivos se leyeron."
        count = self.read_count
        if not self.read.exact:
            return (f"La evaluación de la oferta analizó {_files(count)}; no quedó registrado "
                    "cuáles se leyeron para este requisito.")
        if count == 1:
            return ("se leyó 1 archivo y no se encontró en él un texto que responda a este "
                    "requisito.")
        return (f"se leyeron {count} archivos y en ninguno se encontró un texto que responda a "
                "este requisito.")

    @property
    def read_exact(self):
        return (not self.external and not self.portal_decided and self.read is not None
                and bool(self.read.files) and self.read.exact)

    @property
    def read_summary(self):
        """El rótulo de la lista plegada de archivos."""
        count = self.read_count
        if self.read is not None and not self.read.exact:
            return f"Ver {'el archivo analizado' if count == 1 else f'los {count} archivos analizados'}"
        return f"Ver {'el archivo leído' if count == 1 else f'los {count} archivos leídos'}"

    @property
    def box_line(self):
        """Sin cita, la línea de la caja «La oferta dice» (el texto puro, sin opinión)."""
        if self.external:
            return "Este requisito no se resuelve con un texto de la oferta."
        if self.read is None or not self.read.files or not self.read.exact:
            return "No hay un texto de la oferta que responda a este requisito."
        if self.read_count == 1:
            return "En el archivo leído no hay un texto que responda a este requisito."
        return (f"En los {self.read_count} archivos leídos no hay un texto que responda a este "
                "requisito.")


# --- La opinión que no afirma (feature 027, T-382; REQ-199, REQ-201, REQ-202, REQ-203) --------------

PLIEGO_PIDE_MAX = 300  # largo máximo de lo que pide el pliego, arriba de la opinión
LAYOUT_MISSING = "falta"
LAYOUT_EXTERNAL = "externa"
FILES_SHOWN = 5  # archivos que se listan a la vista en «Dónde se buscó»; con más, la cantidad y plegados
NOT_ON_OFFER = "· no consta en la oferta."
NOT_ENOUGH = "· lo que encontró no alcanza para afirmarlo."
ILLEGIBLE_TAIL = "La respuesta puede estar en la página que no se pudo leer."
NO_TEXT = "Ningún texto que responda a este punto del pliego."
NO_PRESENTATION = "Ninguna constancia de presentación física entre los archivos leídos."
PRESENTATION_RULES = (presentation.RULE_MARK, presentation.RULE_CIRCULAR)
EXTERNAL_SEARCH = ("No sale de los archivos de la oferta: es una consulta que la Comisión hace fuera "
                   "del sistema. Cuando la hoja se sube en «Ofertas», este punto se evalúa con ella, "
                   "aunque informe que no cumple.")


@dataclass
class MissingLine:
    """Una línea de «Qué falta»: `segments` son `(texto, en negrita)` y `details` los renglones de
    abajo (el dato de la condición, la primera lectura y lo que dijo la revisión)."""

    segments: list
    details: list = field(default_factory=list)


@dataclass
class UnreadFile:
    """Lo que no se pudo leer de un archivo: «la página 1 del archivo «X»» y el enlace a su original."""

    text: str
    document_id: object = None
    page: object = None


@dataclass
class Searched:
    """«Dónde se buscó»: lo que no se pudo leer (primero), la frase de lo leído y los archivos leídos,
    a la vista (hasta `FILES_SHOWN`) o plegados."""

    unread: list = field(default_factory=list)
    line: str = ""
    files: list = field(default_factory=list)
    folded: bool = False
    summary: str = ""


def where_of(sentences):
    """El punto y la parte marcada de la oración del pliego (`Where`): la del primer fragmento marcado."""
    first = None
    for sentence in sentences:
        first = first or sentence
        pieces = [text.strip() for text, marked in sentence.parts if marked and text.strip()]
        part = " ".join(" ".join(pieces).replace("…", " ").split()).strip(" .,;:")
        if part:
            return Where(sentence.label or "", part)
    return Where(first.label if first is not None else "", "")


def is_fixed_explanation(text):
    """Si la explicación guardada es una de las frases fijas del sistema (no la lectura del modelo)."""
    text = (text or "").strip()
    fixed = {*combine.NO_REASON.values(), ALL_READ, SOME_UNREAD, NOTHING_READ, INVALID_OUTPUT,
             TOO_LONG_NOTE}
    return text in fixed or text.startswith("No se pudo leer la página")


def contrast_of(explanation):
    """`(respuesta, primera lectura, motivo)` si la explicación trae una revisión que no sostuvo la
    primera conclusión (`CONTRAST`); si no, `None`."""
    found = CONTRAST.search((explanation or "").strip())
    if not found:
        return None
    text = explanation.strip()
    return (found["answer"].strip(), text[:found.start()].strip(), (found["reason"] or "").strip())


def _generic_line(view):
    """La línea de «Qué falta» de un punto sin condiciones guardadas (lo decidió una regla)."""
    rule = (view.result.facts or {}).get("regla")
    if rule == presentation.RULE_MARK:
        return MissingLine([("Saber si el Portal marca algún documento de esta oferta como "
                             "«Requiere presentar en Mesa de Entrada» ", False),
                            ("· el sistema no trae esa marca del Portal.", True)])
    if rule == presentation.RULE_CIRCULAR:
        return MissingLine([("Saber si, con la circular, la presentación física sigue haciendo "
                             "falta ", False), ("· lo decide la Comisión.", True)])
    part = view.where.part
    illegible = (view.result.facts or {}).get("ilegible") or view.result.doubt == Doubt.NO_SE_PUDO_LEER
    if illegible:
        lead = (f"Comprobar lo que pide el pliego: «{part}». " if part
                else "Comprobar lo que pide este punto del pliego. ")
        return MissingLine([(lead, False), (ILLEGIBLE_TAIL, True)])
    saved = " ".join(view.say(view.result.explanation).split())
    if saved and not is_fixed_explanation(view.result.explanation):
        return MissingLine([(saved, False)])  # T-441: la explicación guardada, sin «no consta»
    subject = f"«{part}» " if part else "Lo que pide este punto del pliego "
    return MissingLine([(subject, False), (NOT_ON_OFFER, True)])


def first_conclusion(facts):
    """Lo que concluyó la primera lectura (ver `por_hacer.first_conclusion`)."""
    return por_hacer.first_conclusion(facts)


def missing_lines(view):
    """«Qué falta» de un punto sin dato, con la condición sin saber, sin el documento o con evidencia insuficiente:
    una línea por cada condición guardada que no cumple; la revisión que no sostuvo la primera
    conclusión; y, sin condiciones, la parte marcada del requisito (REQ-199)."""
    facts = view.result.facts or {}
    lines = []
    conditions = [c for c in facts.get("condiciones") or [] if isinstance(c, dict)]
    for item in conditions:
        if item.get("resultado") == "cumple":
            continue
        text = view.say(item.get("condicion")).strip().rstrip(" .")
        if not text:
            continue
        datum = view.say(item.get("dato")).strip()
        nothing = item.get("resultado") in ("no_consta", "", None) or not (
            datum or item.get("cita"))  # sin dato ni cita: no consta en la oferta
        tail = NOT_ON_OFFER if nothing else NOT_ENOUGH
        lines.append(MissingLine([(f"«{text}» ", False), (tail, True)], [datum] if datum else []))
    contrast = contrast_of(view.result.explanation)
    if contrast:
        answer, first, reason = contrast
        texts = [view.say(c.get("condicion")).strip().rstrip(" .") for c in conditions
                 if isinstance(c.get("condicion"), str) and c.get("condicion").strip()]
        subject = (texts[0] if len(texts) == 1 else view.where.part) or "este requisito"
        held = "no lo sostuvo entero" if answer == "parcial" else "no la sostuvo"
        said = first_conclusion(facts)
        concluded = f"concluyó «{said}»" if said else "llegó a una conclusión"
        details = []
        if first:
            details.append(f"Primera lectura: {view.say(first)}")
        if reason:
            details.append(f"Al revisarla contra el texto citado: {view.say(reason)}")
        lines.append(MissingLine(
            [(f"«{subject}» ", False),
             (f"· la primera lectura {concluded} y la revisión {held}.", True)], details))
    # T-397: lo que el código verificó va primero: la ausencia que la revisión contradijo (REQ-207) y la
    # condición que no se pudo saber (REQ-205).
    clash = absence_clash_line(view)
    first = [line for line in (account_missing_line(view), clash,
                               unknown_condition_line(view.result)) if line]
    if clash is not None:
        return first  # lo que falta lo dice la contradicción: sin la línea genérica (T-397)
    return (first + lines) or [_generic_line(view)]


def external_line(view):
    """«Qué falta» de una consulta externa: la hoja de compliance de la oferta con el resultado de la
    consulta, con el registro en negrita si se guardó."""
    number = f" {view.offer_number}" if view.offer_number else ""
    lead = f"La hoja de compliance de la oferta{number}, con el resultado de "
    if not view.consultas:
        return MissingLine([(f"{lead}esa consulta.", False)])
    if len(view.consultas) == 1:
        prefix, name = _consulta_form(view.consultas[0])
    else:
        prefix, name = "a: ", " y ".join(view.consultas)
    return MissingLine([(f"{lead}la consulta {prefix}", False), (name, True), (".", False)])


def _files_word(count):
    return "el archivo" if count == 1 else f"los {count} archivos"


def searched_of(view):
    """«Dónde se buscó», siempre, también cuando hay citas: primero lo que no se pudo leer, con el
    enlace al original; después cuántos archivos se leyeron completos, y su lista (REQ-201)."""
    read, result = view.read, view.result
    if read is None or not (read.files or read.gaps):
        return Searched(line="No quedó registrado qué archivos se leyeron.")
    titles = {title for title, _ in read.gaps}
    unread = [UnreadFile(f"{_pages(pages)} del archivo «{title}»", doc, pages[0])
              for (title, pages), doc in zip(read.gaps, list(read.gap_documents)
                                             + [None] * len(read.gaps))]
    # Se listan todos los archivos que se leyeron (también uno leído en parte, con sus páginas); «los
    # otros N» son los que no tienen nada sin leer.
    files = list(read.files)
    whole = [title for title, _ in files if title not in titles]
    count = len(whole)
    if not read.exact:
        count = len(read.files)
        line = (f"La evaluación de la oferta analizó {_files(count)}; no quedó registrado cuáles "
                "se leyeron para este requisito.")
        files = list(read.files)
        word = "analizado" if count == 1 else "analizados"
        summary = f"Ver {'el archivo' if count == 1 else f'los {count} archivos'} {word}"
        return Searched(unread=unread, line=line, files=files, folded=bool(files), summary=summary)
    some = len([title for title in whole if title in set(read.partial)])
    none_is = (" No es ese documento." if count == 1 else " Ninguno es ese documento."
               ) if result.outcome == Outcome.SIN_DOCUMENTO else ""
    if unread:
        line = ("" if not count else
                "Se leyó completo el otro archivo de la oferta." if count == 1 and not some else
                f"Se leyeron completos los otros {count} archivos de la oferta." if not some else
                f"Se leyeron los otros {count} archivos de la oferta; de {some}, solo las páginas "
                "que se indican.")
    elif not count:
        line = "No quedó registrado qué archivos se leyeron."
    elif some:
        line = ("Se leyó el archivo de la oferta, solo las páginas que se indican." if count == 1
                else f"Se leyeron los {count} archivos de la oferta; de {some}, solo las páginas "
                "que se indican.") + none_is
    else:
        line = f"En {_files_word(count)} de la oferta, completo{'' if count == 1 else 's'}." + none_is
    total = len(files)
    summary = f"Ver {'el archivo leído' if total == 1 else f'los {total} archivos leídos'}"
    return Searched(unread=unread, line=line, files=files, folded=total > FILES_SHOWN,
                    summary=summary)


# --- Lo que el código verificó (feature 028, T-397; REQ-205, REQ-207, REQ-208, REQ-210) ---------------
#
# Todo sale de lo ya guardado en `Result.facts` (calculations, condition, absence, reach), con
# tolerancia: una clave que falta o una evaluación anterior dejan la pantalla como estaba.


def _dict(value):
    return value if isinstance(value, dict) else {}


def _list(value):
    return [item for item in value if isinstance(item, dict)] if isinstance(value, (list, tuple)) else []


def _capital(text):
    return text[:1].upper() + text[1:]


def _text(value):
    """`value` si es un texto no vacío; si no, vacío (un dato guardado con otra forma no se muestra)."""
    return value.strip() if isinstance(value, str) else ""


def _texts(value):
    """Los textos no vacíos de una lista; vacío si `value` no es una lista."""
    return [t for t in (_text(v) for v in value) if t] if isinstance(value, (list, tuple)) else []


def _int(value):
    """`value` si es un entero (no un booleano); si no, `None`."""
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _where_of(cite):
    """«Archivo «x», página 3»: el lugar de una cita de la oferta guardada en `facts`."""
    document, page = _text(cite.get("documento")), _int(cite.get("pagina"))
    return ("Archivo" + (f" «{document}»" if document else "") + (f", página {page}" if page else "")
            if document or page else "Oferta")


@dataclass
class Proof:
    """Un texto citado en `facts` (una cifra, una condición): de dónde sale, su comienzo y, si es
    largo, el texto entero plegado."""

    where: str
    head: str
    folded: bool = False
    chars: int = 0
    full: str = ""


def _proof(where, text):
    text = _text(text)
    head, folded, chars = fold_quote(text)
    return Proof(where, head, folded, chars, text)


@dataclass
class Figure:
    """Una cifra de la cuenta: su rótulo, el valor tal como está en el archivo y su fuente."""

    name: str
    value: str
    proof: Proof


@dataclass
class Account:
    """La cuenta (`facts.cuenta`): si la hizo el sistema, la frase llana con las dos cifras; si no,
    por qué no, y las cifras que sí encontró."""

    done: bool
    sentence: str
    figures: list = field(default_factory=list)
    missing: str = ""  # lo que falta para hacerla (`facts.cuenta.faltante`)
    offer_figures: list = field(default_factory=list)  # las cifras de la oferta, si van en otra fila


SOURCE_WORDS = {calculations.SOURCE_PLIEGO: "Del pliego",
                calculations.SOURCE_PORTAL: "Del Portal de Compras"}
_PERCENT_OPERATION = re.compile(r"^\s*(?P<pct>[\d.]+) % de (?P<base>[\d.]+) = (?P<result>[\d.]+)\s*$")
_MODULES_OPERATION = re.compile(r"^\s*(?P<count>[\d.]+) módulos x (?P<value>[\d.]+) = (?P<cap>[\d.]+); "
                                r"pagaré (?P<offered>[\d.]+)\s*$")


def _clean_figures(value):
    """Las cifras de `facts.cuenta` con la forma esperada (rótulo y valor en texto)."""
    return [item for item in _list(value)
            if _text(item.get("nombre")) and (_text(item.get("literal")) or _text(item.get("valor")))]


def _figure_view(item):
    cite = _dict(item.get("cita"))
    source = item.get("fuente")
    if source == calculations.SOURCE_OFFER:
        where = _where_of(cite)
    elif source in SOURCE_WORDS:
        label = _text(cite.get("label"))
        where = SOURCE_WORDS[source] + (f" ({label})" if label else "")
    else:
        where = "Fuente sin identificar"
    literal = _text(item.get("literal")) or _text(item.get("valor"))
    unit = _text(item.get("unidad"))
    value = f"{literal} {unit}" if unit and unit not in literal else literal
    return Figure(_capital(_text(item.get("nombre"))), value,
                  _proof(where, cite.get("texto") or cite.get("text")))


def _literal(figures, name):
    for item in figures:
        if item.get("nombre") == name:
            return _text(item.get("literal")) or _text(item.get("valor"))
    return ""


def _percent_sentence(figures, operation, result):
    found = _PERCENT_OPERATION.match(operation or "")
    amount = _literal(figures, "monto de la garantía")
    percent = _literal(figures, "porcentaje de la garantía")
    total = _literal(figures, "total ofertado")
    if not (found and amount and percent and total):
        return ""
    if result == calculations.COINCIDE:
        return f"{amount} es el {percent} de {total}"
    gap = ""
    try:
        offered = Decimal(str(next(i for i in figures if i.get("nombre") == "monto de la garantía")
                              .get("valor")))
        gap = f" (diferencia de {calculations.ar(abs(offered - Decimal(found['result'])))})"
    except (StopIteration, ArithmeticError, ValueError):
        pass
    return (f"{amount} no es el {percent} de {total}: ese porcentaje es "
            f"{calculations.ar(found['result'])}{gap}")


def _modules_sentence(figures, operation, result):
    found = _MODULES_OPERATION.match(operation or "")
    amount = _literal(figures, "monto del pagaré")
    count = _literal(figures, "cantidad de módulos del tope")
    value = _literal(figures, "valor del módulo")
    if not (found and amount and count and value):
        return ""
    cap = calculations.ar(found["cap"])
    if result == calculations.COINCIDE:
        return f"El pagaré es de {amount}, dentro del tope de {count} módulos de {value} ({cap})"
    over = calculations.ar(Decimal(found["offered"]) - Decimal(found["cap"]))
    return f"El pagaré es de {amount} y supera el tope de {count} módulos de {value} ({cap}) en {over}"


ACCOUNT_SENTENCES = {calculations.TYPE_PERCENT: _percent_sentence,
                     calculations.TYPE_MODULES: _modules_sentence}
NOT_DONE = "No la hizo el sistema"
DONE = "La hizo el sistema"


def account_of(found):
    """La `Account` de `facts.cuenta`. `None` si no hay (una evaluación anterior), si no se entiende o si
    es de un tipo que esta pantalla no dice (solo existen el porcentaje de la garantía y el tope en
    módulos del pagaré: la explicación guardada alcanza)."""
    found = _dict(found)
    if found.get("tipo") not in ACCOUNT_SENTENCES:
        return None
    figures = _clean_figures(found.get("cifras"))
    views = [_figure_view(item) for item in figures]
    result, operation = found.get("resultado"), _text(found.get("operacion"))
    if result == calculations.NOT_CALCULATED:
        missing = _text(found.get("faltante"))
        return Account(False, f"{NOT_DONE}: {missing}" if missing else f"{NOT_DONE}.", views,
                       missing=missing)
    if result not in (calculations.COINCIDE, calculations.DIFIERE) or not operation:
        return None
    try:
        sentence = ACCOUNT_SENTENCES[found["tipo"]](figures, operation, result)
    except (ArithmeticError, ValueError):
        sentence = ""
    if not sentence:
        return None
    return Account(True, f"{DONE}: {sentence}.", views)


@dataclass
class Ground:
    """El «No aplica» fundado (`facts.condicion_verificada`): la condición que pone el pliego y por
    qué no se da en la oferta: las citas (de la oferta o del Portal) o, si sale de leer todo, los
    archivos leídos."""

    condition: str
    clause: str = ""
    proofs: list = field(default_factory=list)
    reading: str = ""


def _read_phrase(titles):
    if not titles:
        return "todos los archivos de la oferta"
    if len(titles) > LIST_MAX:
        return f"los {len(titles)} archivos de la oferta"
    return "todos los archivos de la oferta (" + ", ".join(f"«{t}»" for t in titles) + ")"


def ground_of(result, where=NO_WHERE):
    """El `Ground` de un punto «No aplica» por una condición que no se da; `None` si no es uno."""
    facts = _dict(getattr(result, "facts", None))
    if not (not_applicable.shows_not_applicable(result)
            and facts.get("regla") == not_applicable.CONDITION_RULE):
        return None
    verified = _dict(facts.get("condicion_verificada"))
    text = " ".join(_text(verified.get("condicion")).split())
    if not text:
        return None
    clause = f"punto {where.label} del pliego" if where.label else ""
    proofs = []
    for cite in _list(verified.get("citas")):
        if not _text(cite.get("texto")):
            continue
        place = ("Del Portal de Compras" if cite.get("tipo") == "portal" else _where_of(cite))
        proofs.append(_proof(place, cite.get("texto")))
    if proofs:
        return Ground(text, clause, proofs)
    titles = _texts(verified.get("documentos_leidos")) or _texts(facts.get("documentos_leidos"))
    return Ground(text, clause, [], (
        f"Se leyeron completos {_read_phrase(titles)} y ni ellos ni los datos del Portal de Compras "
        "muestran que la condición se dé."))


# Por qué no se pudo saber si se da una condición, en llano (`condition.WHY` dice lo mismo para la
# explicación guardada): un test falla si falta una de sus causas.
UNKNOWN_CONDITION = {
    "lectura_incompleta": "hay páginas de la oferta que no se pudieron leer",
    "contradiccion": "los archivos de la oferta se contradicen sobre la condición",
    "si_sin_cita": ("la lectura dijo que la condición se da, pero la frase en que se apoyaba no se "
                    "encontró tal cual en los archivos"),
    "citas_sin_ubicar": ("la lectura citó un texto sobre la condición que no se encontró tal cual en "
                         "los archivos"),
    "cita_sin_respuesta": ("la lectura encontró un texto sobre la condición, pero no llegó a decir si "
                           "se da"),
    "salida_invalida": "la lectura de la condición no dio un resultado utilizable",
    "sin_respuesta": "el sistema no obtuvo respuesta a tiempo al comprobar la condición",
    "portal_sin_renglones": "el Portal de Compras no tiene los renglones del procedimiento",
    "sin_lectura": "no hay archivos de la oferta para leer",
    "no_entra": "la condición es demasiado larga para comprobarla junto con los archivos",
    "no_se_comprobo": "la condición no se comprobó",
    # T-465 (REQ-235): la condición sí se comprobó y la lectura del requisito la contradice (`WHY_OWN`).
    "lectura_contradice_condicion": ("la condición no se da según lo leído, pero la lectura del "
                                     "requisito concluyó que no cumple"),
    # T-475 (REQ-234, ADR-0104 punto 9): la lectura no encontró la condición pero copió un párrafo.
    "no_consta_con_texto_mirado": ("la lectura no encontró que se dé la condición, pero copió un "
                                   "párrafo de la oferta que conviene mirar"),
    # T-476 (REQ-234, ADR-0104 punto 9): lo mismo, con un párrafo que el sistema no pudo ubicar.
    "no_consta_con_cita_sin_ubicar": ("la lectura no encontró que se dé la condición, pero escribió un "
                                      "párrafo que el sistema no pudo ubicar en los archivos de la oferta"),
}


def unknown_condition_line(result):
    """«Qué falta» de un punto cuya condición no se pudo saber: la condición y, en llano, por qué."""
    facts = _dict(getattr(result, "facts", None))
    if facts.get("regla") != condition_rule.RULE_UNSURE:
        return None
    verified = _dict(facts.get("condicion_verificada"))
    text = " ".join(_text(verified.get("condicion")).split()).strip(" .")
    if not text:
        return None
    why = UNKNOWN_CONDITION.get(_text(verified.get("por_que_no_se_sabe")),
                                UNKNOWN_CONDITION["no_se_comprobo"])
    return MissingLine([(f"No se pudo saber si se da la condición «{text}» ", False),
                        (f"· {why}.", True)])


# PENDIENTE DE APROBACIÓN DEL RESPONSABLE (T-470, REQ-238): no hay frase aprobada para esta línea.
NORMS_SEEN = "Al evaluar este punto, el sistema tuvo a la vista: {listed}."
NORMS_LEFT_OUT = (" Quedó afuera 1 artículo citado por el requisito, por el límite de lo que se le da a "
                  "leer al sistema.")
NORMS_LEFT_OUT_MANY = (" Quedaron afuera {n} artículos citados por el requisito, por el límite de lo "
                       "que se le da a leer al sistema.")


def norms_seen_line(result):
    """Los artículos de norma que el sistema tuvo a la vista al evaluar el punto (`facts.normas_citadas`,
    T-469), sin repetir y en su orden. Vacío si el campo falta (el punto no se leyó con normas citadas: no se
    dice nada) o no trae unidades."""
    found = _dict(_dict(getattr(result, "facts", None)).get("normas_citadas"))
    names = []
    for unit in _list(found.get("unidades")):
        name = " ".join(_text(_dict(unit).get("norma")).split())
        if name and name not in names:
            names.append(name)
    if not names:
        return ""
    line = NORMS_SEEN.format(listed=_join(names))
    left = _int(found.get("citadas_afuera")) or 0
    if left == 1:
        line += NORMS_LEFT_OUT
    elif left > 1:
        line += NORMS_LEFT_OUT_MANY.format(n=left)
    return line


def clash_quotes(facts):
    """Las citas de la oferta que la revisión de la ausencia ubicó y que podrían contradecir el punto
    (`facts.ausencia`); vacío si el resultado de la ausencia no es una contradicción."""
    found = _dict(_dict(facts).get("ausencia"))
    if found.get("resultado") != ABSENCE_CONTRADICTED:
        return []
    return [q for q in _list(_dict(found.get("revision")).get("citas_ubicadas"))
            if q.get("tipo") != "portal" and _text(q.get("texto"))]


def absence_clash_line(view):
    """«Qué falta» de un punto que se propuso cumplido por ausencia y la revisión encontró en la oferta
    un texto que podría contradecirlo: dónde está. La cita va primero en «Qué encontró en la oferta»."""
    quotes = clash_quotes(view.result.facts)
    if not quotes:
        return None
    places = _join(
        (f"el archivo «{_text(q.get('documento'))}»"
         + (f", página {_int(q.get('pagina'))}" if _int(q.get("pagina")) else ""))
        if _text(q.get("documento")) else "un texto de la oferta" for q in quotes)
    return MissingLine([("Se propuso cumplido por ausencia ", False),
                        (f"· pero la revisión encontró en la oferta un texto que podría "
                         f"contradecirlo: {places}.", True)])


def account_missing_line(view):
    """«Qué falta» de un punto cuya cuenta el sistema no pudo hacer: lo que falta para la cuenta."""
    if view.account is None or view.account.done or not view.account.missing:
        return None
    return MissingLine([("Para hacer la cuenta ", False), (f"· {view.account.missing}", True)])


# Por qué no se pudo saber la condición, en una palabra, para la frase bajo el nombre (ADR-0083).
UNKNOWN_SHORT = {
    "lectura_incompleta": "la lectura de la oferta quedó incompleta",
    "contradiccion": "los archivos se contradicen",
    "si_sin_cita": "la frase en que se apoyaba no se encontró tal cual",
    "citas_sin_ubicar": "la frase en que se apoyaba no se encontró tal cual",
    "salida_invalida": "la lectura no dio un resultado utilizable",
    "sin_respuesta": "no hubo respuesta a tiempo",
    "portal_sin_renglones": "el Portal de Compras no trae los renglones",
    "sin_lectura": "no hay archivos de la oferta para leer",
    "no_entra": "no entra junto con los archivos",
    "no_se_comprobo": "no se comprobó",
    "lectura_contradice_condicion": "la lectura del requisito concluyó que no cumple",
    "no_consta_con_texto_mirado": "la lectura copió un párrafo de la oferta que conviene mirar",
    "no_consta_con_cita_sin_ubicar": "la lectura escribió un párrafo que no se encontró en la oferta",
}


def causal_phrase(result):
    """La frase bajo el nombre de un punto sin determinar cuando la causa la dijo una regla de 028: la
    condición que no se pudo saber o el texto que la revisión de la ausencia encontró. Vacía si no es."""
    if result.outcome not in (Outcome.NO_DETERMINADO, Outcome.SIN_DOCUMENTO):
        return ""
    facts = _dict(result.facts)
    if facts.get("regla") == presentation.RULE_MARK:
        return ("falta saber si el Portal marca algún documento de esta oferta como "
                "«Requiere presentar en Mesa de Entrada»: el sistema no trae esa marca")
    if facts.get("regla") == presentation.RULE_CIRCULAR:
        return ("una circular alcanza a este punto y falta saber si la presentación física "
                "sigue haciendo falta")
    if facts.get("regla") == condition_rule.RULE_UNSURE:
        why = _text(_dict(facts.get("condicion_verificada")).get("por_que_no_se_sabe"))
        short = UNKNOWN_SHORT.get(why, UNKNOWN_SHORT["no_se_comprobo"])
        return f"no se pudo saber si se da la condición que pone el pliego: {short}"
    if clash_quotes(facts):
        return "se encontró en la oferta un texto que podría contradecir este punto"
    cuenta = _dict(facts.get("cuenta"))
    if (cuenta.get("tipo") in ACCOUNT_SENTENCES
            and cuenta.get("resultado") == calculations.NOT_CALCULATED):
        missing = re.split(r",\s|\s\(|\.\s|\.$", _text(cuenta.get("faltante")), 1)[0]
        return f"no se pudo hacer la cuenta: {missing}" if missing else "no se pudo hacer la cuenta"
    return ""


@dataclass
class UnreadPages:
    """Las páginas que no se pudieron leer de un archivo, dichas para este punto, con el enlace."""

    text: str
    document_id: object = None
    page: object = None


@dataclass
class Reach:
    """El aviso por punto de las páginas sin leer (`facts.lectura`): una línea por archivo, que dice si
    alguna página podía responder ESTE requisito."""

    files: list = field(default_factory=list)
    relevant: list = field(default_factory=list)  # `(archivo, [páginas])` de lo que podía responderlo
    relevant_docs: list = field(default_factory=list)  # `(archivo, [páginas], id del archivo)` (T-413)


def _unread_text(name, pages, can):
    count = len(pages)
    subject = "Una página" if count == 1 else (f"{count} páginas" if count else "Hay páginas")
    verb = "no se pudo leer" if count == 1 else "no se pudieron leer"
    if count == 1:
        answer = "podía responder este requisito" if can else "no podía responderlo"
    else:
        answer = "podían responder este requisito" if can else "no podían responderlo"
    lead = f"{subject} de «{name}» {verb}" if count else f"{subject} de «{name}» que no se pudieron leer"
    where = f" ({_pages(pages)})" if pages else ""
    return f"{lead} y {answer}{where}."


def reach_of(found):
    """El `Reach` de `facts.lectura`; `None` si no hay (queda como hasta ahora)."""
    files = _list(_dict(found).get("archivos"))
    lines, relevant, relevant_docs = [], [], []
    for item in files:
        name = _text(item.get("archivo"))
        if not name:
            continue
        pages = sorted({p for p in item.get("paginas") or [] if _int(p) is not None}) if isinstance(
            item.get("paginas"), (list, tuple)) else []
        can = item.get("podia_responder") is True
        lines.append(UnreadPages(_unread_text(name, pages, can), _int(item.get("documento_id")),
                                 pages[0] if pages else None))
        if can and pages:
            relevant.append((name, pages))
            relevant_docs.append((name, pages, _int(item.get("documento_id"))))
    return Reach(lines, relevant, relevant_docs) if lines else None


# La pregunta que el código arma cuando no hay dato («La lectura de la oferta no trae ese dato») no es
# la de un punto cuya ausencia la revisión contradijo; lo guardado no cambia, se dice en llano (T-397).
CLASH_ASK = re.compile(r"¿Cómo resuelve la Comisión [^?]*\?")
CLASH_NO_DATA = re.compile(r"La lectura de la oferta no trae [^.]*\.")
CLASH_QUESTION = "¿Cumple la oferta lo que pide el pliego?"
CLASH_NOTE = "La revisión encontró un texto que podría contradecirlo."


def _place_found(view, facts):
    """«Qué encontró en la oferta» de un punto que no afirma (T-397): la cita que la revisión de la
    ausencia ubicó va primero (la del punto si la guardó; si no, la de `facts`); y las cifras de la
    oferta de una cuenta que no se hizo van ahí, una sola vez, y no en «La cuenta»."""
    if view.layout != LAYOUT_MISSING:
        return
    if _dict(facts).get("regla") == condition_rule.RULE_UNSURE:
        saved = {" ".join(str(q.citation.text).split()) for q in view.quotes}
        for cite in _list(_dict(facts.get("condicion_verificada")).get("citas")):
            text = _text(cite.get("texto"))
            if text and " ".join(text.split()) not in saved:
                place = "Del Portal de Compras" if cite.get("tipo") == "portal" else _where_of(cite)
                view.found_first.append(_proof(place, text))
    clash = clash_quotes(facts)
    if clash:
        texts = [" ".join(str(q["texto"]).split()) for q in clash]
        first = [q for q in view.quotes if " ".join(str(q.citation.text).split()) in texts]
        known = {" ".join(str(q.citation.text).split()) for q in first}
        view.quotes = first + [q for q in view.quotes if q not in first]
        view.found_first += [_proof(_where_of(q), q["texto"]) for q, t in zip(clash, texts)
                             if t not in known]
    account = view.account
    if account is not None and not account.done:
        account.offer_figures = [f for f in account.figures if f.proof.where.startswith("Archivo")
                                 or f.proof.where == "Oferta"]
        account.figures = [f for f in account.figures if f not in account.offer_figures]
        account.sentence = f"{NOT_DONE}."


def _ensure_offers(results):
    """Deja la oferta de cada resultado a mano sin una consulta por resultado: la que trae su corrida
    (`_ensure_runs` la pide junto con ella) y, solo si no está, todas las que faltan en una consulta."""
    offer_field = Result._meta.get_field("offer")
    run_field = Result._meta.get_field("run")
    offer_of_run = Run._meta.get_field("offer")
    missing = set()
    for result in results:
        if offer_field.is_cached(result):
            continue
        if run_field.is_cached(result) and offer_of_run.is_cached(result.run):
            result.offer = result.run.offer
        else:
            missing.add(result.offer_id)
    if not missing:
        return
    offers = {offer.pk: offer for offer in Offer.objects.filter(pk__in=missing)}
    for result in results:
        if not offer_field.is_cached(result):
            result.offer = offers[result.offer_id]


def point_cause(result, quoted=False, *, evidence):
    """`por_hacer.NE`, `CS`, `FD`, `EI` o `DF` si el sistema no afirma este punto (y no espera el informe técnico
    ni es «No aplica»); si no, vacío."""
    if not_applicable.shows_not_applicable(result) or is_waiting_report(result):
        return ""
    if result.outcome == Outcome.SIN_DOCUMENTO:
        return por_hacer.FD
    if result.outcome == Outcome.NO_DETERMINADO:
        return por_hacer.cause_of(result, quoted, evidence)
    return ""


def registry_note(result):
    """Debajo de «Se resuelve con una consulta externa» en la celda del Cuadro: el registro que se
    consulta («Registro de Proveedores»); vacío si no hay registro guardado."""
    return ", ".join(consultas_of(result))


def _ensure_runs(results):
    """Carga, en una sola consulta, la corrida (con su versión de la matriz) de los resultados que no
    la traen."""
    run_field = Result._meta.get_field("run")
    version_field = Run._meta.get_field("matrix_version")

    def loaded(result):
        return run_field.is_cached(result) and version_field.is_cached(result.run)

    missing = {r.run_id for r in results if not loaded(r)}
    if not missing:
        return
    runs = {run.pk: run for run in Run.objects.filter(pk__in=missing)
            .select_related("matrix_version", "offer")}
    for result in results:
        if not loaded(result):
            result.run = runs[result.run_id]


def _steps_of(results):
    """`reading_note.steps_for` de `results`, sin volver a pedir los pares que otra opinión de la misma
    pantalla ya trajo (la página arma la opinión de todos los puntos y la de cada ficha): una sola
    consulta por pantalla para los mismos pedidos de lectura."""
    store = memo.once(("opinion-steps",), dict)
    keys = {(r.run_id, r.requirement_id) for r in results}
    missing = [r for r in results if (r.run_id, r.requirement_id) not in store]
    if missing:
        fetched = reading_note.steps_for(missing)
        for key in {(r.run_id, r.requirement_id) for r in missing}:
            store[key] = fetched.get(key, [])
    return {key: store[key] for key in keys}


def build(results, *, sentences=None, fallbacks=None, conditions=None, estados=None, sin_inclinar=()):
    """`{id del resultado: Opinion}` de los `results` dados, con un número fijo de consultas: las
    citas (`basis.grounds_of`), los pedidos de lectura (`reading_note.steps_for`) y, si falta, la
    corrida. `sentences` es `{id del requisito: [Sentence]}` (`points.sentences_of_page`); sin él,
    se buscan juntas las de todos los requisitos. `fallbacks` es `{id del requisito: cita}` para el que
    no tiene punto guardado. `conditions` arma las condiciones del requisito desde `facts`. `sin_inclinar` son los
    ids (`PorHacer.sin_inclinar`) de los puntos con decisión de la Comisión o a la espera de un documento: su
    opinión no se inclina a «probable»; `estados` (`PorHacer.estados_de_resultados`) dice cuáles esperan (REQ-250)."""
    results = [r for r in results if r is not None]
    if not results:
        return {}
    _ensure_runs(results)
    evidences = inclination.of_results(results)  # una consulta para todos; la misma función de todo
    if sin_inclinar:
        evidences = {pk: (inclination.Evidence() if pk in sin_inclinar else found)
                     for pk, found in evidences.items()}
    grounds = basis.grounds_of([r.pk for r in results])
    # Los pedidos de lectura hacen falta para decir qué se leyó (sin cita de la oferta) y para
    # nombrar los archivos del porqué; si ningún resultado los necesita, no se consultan.
    steps = _steps_of([r for r in results if r.pk not in grounds.offer
                                    or _names_files(_stored_texts(r))
                                    or (r.facts or {}).get("regla") == ABSENCE_RULE
                                    or r.outcome in (Outcome.SIN_DOCUMENTO,
                                                     Outcome.NO_DETERMINADO)])
    reads = reading_note.lists_for(results, steps)
    if sentences is None:
        sentences = points.sentences_of({r.requirement_id: r.requirement
                                         for r in results}.values())
    fallbacks = fallbacks or {}
    _ensure_offers([r for r in results if r.outcome == Outcome.NO_DETERMINADO
                    and r.doubt == Doubt.EXTERNO])
    found = {}
    for result in results:
        offer_quotes = grounds.offer.get(result.pk, [])
        portal = grounds.portal.get(result.pk, [])
        read = reads.get(result.pk)
        # La oración se corta una sola vez, acá, con el tope de T-379 (`points.limit`).
        shown_sentences = points.limit(sentences.get(result.requirement_id, []))
        where = where_of(shown_sentences)
        evidence = evidences[result.pk]
        cause = point_cause(result, bool(offer_quotes), evidence=evidence)
        icon, css = look_of(result, bool(offer_quotes), evidence=evidence)
        name = name_of(result, quoted=bool(offer_quotes), evidence=evidence)
        if (estados and estados.get(result.pk) == por_hacer.ESP
                and result.outcome == Outcome.NO_DETERMINADO):
            name, (icon, css) = WAITING, WAITING_LOOK  # espera un documento: no se nombra por su lectura (REQ-250)
        external = result.outcome == Outcome.NO_DETERMINADO and result.doubt == Doubt.EXTERNO
        concluded = result.outcome == Outcome.CUMPLE
        titles = alias_titles(result.run, steps.get((result.run_id, result.requirement_id), []))
        absence = (result.facts or {}).get("regla") == ABSENCE_RULE
        reach = reach_of((result.facts or {}).get("lectura"))
        gaps = (reach.relevant if reach is not None
                else read.gaps if read is not None else None)
        found[result.pk] = view = Opinion(
            result=result, icon=icon, css=css, name=name,
            phrase=phrase_of(result, quoted=bool(offer_quotes), portal=bool(portal), where=where,
                             gaps=gaps),
            why=why_of(result.explanation, titles,
                       len(read.files) if read is not None and read.files else None),
            # La oración va una sola vez, acá, con el tope de T-379 (`points.limit`).
            sentences=shown_sentences,
            pliego_fallback=fallbacks.get(result.requirement_id, ""),
            quotes=_quotes(offer_quotes),
            read=read if (absence or not offer_quotes or cause in por_hacer.CAUSAS_DE_FALTA)
            else None, absence=absence, cause=cause, where=where,
            titles=titles,
            external=external, portal=portal_groups(portal),
            norms=_quotes(grounds.norm.get(result.pk, [])),
            answers=_quotes(grounds.answer.get(result.pk, [])),
            unread=unread_line(read.gaps if read is not None else [],
                               missing=not concluded),
            external_line=external_stages.line([result.run]),
            version=getattr(result.run, "matrix_version", None), evidence=evidence)
        facts = result.facts or {}
        view.account = account_of(facts.get("cuenta"))
        if view.account is not None and view.account.done:
            view.why = []  # la frase de la cuenta, con sus cifras y sus citas, lo dice (REQ-210)
        if view.layout == LAYOUT_EXTERNAL:
            view.consultas = consultas_of(result)
            view.offer_number = result.offer.number
            view.missing = [external_line(view)]
        elif view.layout == LAYOUT_MISSING:
            view.missing = missing_lines(view)
            view.searched = searched_of(view)
            if (result.explanation or "").strip() and not is_fixed_explanation(result.explanation):
                view.full = view.why
        view.ground = ground_of(result, where)
        if view.ground is not None:
            view.why = []  # lo dicen la condición y por qué no se da (REQ-205)
        view.reach = reach
        view.clash = bool(clash_quotes(facts))
        _place_found(view, facts)
        view.conditions = [{**item, "text": view.say(item.get("text")),
                            "datum": view.say(item.get("datum"))}
                           for item in (conditions(result.facts) if conditions else [])]
    return found


def answer_line(citation):
    """«quién · cuándo» de una respuesta de la Comisión citada."""
    if not getattr(citation, "answer_id", None):
        return ""
    answer = citation.answer
    if answer is None:
        return ""
    who = answer.answered_by.username if answer.answered_by_id else "—"
    return f"{who} · {timezone.localtime(answer.answered_at):%d/%m/%Y %H:%M}"
