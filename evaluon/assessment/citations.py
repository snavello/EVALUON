"""Ubicar la cita del modelo en el texto canónico del documento y sacar su página (REQ-053;
plan 004, "Cita"; ADR-0038; T-150).

El modelo copia un fragmento de un documento; el sistema lo busca en el texto canónico de la
lectura con `evaluon.tenders.proposal.quotes.locate` (igual con cualquier cantidad de espacios,
como en la 003). Si lo ubica, la cita guarda las posiciones y **el recorte del texto
canónico**, no lo que escribió el modelo; la página sale de las líneas de ese recorte
(`pages_at`) y la que diga el modelo no se usa. Si no lo ubica, se descarta y queda la
anomalía.

T-235 (REQ-104): la cita de la oferta se amplía por código a la oración completa del texto
canónico (`widen`); el fragmento que señaló el modelo queda en `Located.fragment_*` (P6). Si la
oración supera `ASSESSMENT_CITATION_MAX_CHARS` queda el fragmento con la anomalía `cita_amplia`.
La cita guardada sigue siendo un recorte contiguo del texto canónico. Las oraciones vecinas de la
misma página (`context_of`) son el contexto que ve el contraste.

T-237: la oración y su unidad de sentido (las oraciones cortas contiguas que siguen el mismo
asunto) las lee `evaluon/tenders/proposal/sentences.py`, el mismo módulo que usa la matriz (T-234):
`expand_to_sentence` para la cita y `sentence_bounds` para el contexto. Se aplican sobre una
ventana de texto alrededor de la cita (`WINDOW_CHARS`) y no sobre el documento entero: leer las
oraciones de un documento de cien mil caracteres cada vez que se ubica una cita sería muy lento.

El texto canónico se arma de nuevo desde la lectura guardada una vez por lectura (como la
pantalla de la matriz); si no coincide con el guardado, la página sale de los pasajes, que
nunca cruzan una página.
"""

import re
import unicodedata
from collections import namedtuple
from dataclasses import dataclass
from functools import lru_cache

from django.conf import settings

from evaluon.norms.splitting.canonical import build_canonical_text
from evaluon.offers.models import Passage
from evaluon.offers.reading import rebuild_reading
from evaluon.tenders.proposal import quotes, sentences

ANOMALY_NOT_FOUND = "cita_no_ubicada"
ANOMALY_UNKNOWN_ALIAS = "alias_inexistente"
ANOMALY_TOO_LONG = "cita_larga"
ANOMALY_REPEATED = "cita_repetida"
ANOMALY_ELLIPSIS = "cita_con_puntos_suspensivos"
ANOMALY_OTHER_DOCUMENT = "cita_en_otro_documento"
ANOMALY_WIDE_SENTENCE = "cita_amplia"
# T-390 (REQ-209): la cita coincide con más de un lugar del documento en los niveles tolerantes y no
# se ubica; y la que se ubicó por un nivel tolerante (3 o 4) deja constancia del nivel.
ANOMALY_AMBIGUOUS = "cita_ambigua"
ANOMALY_TOLERANT = "cita_ubicada_tolerante"

# Contexto de la cita para el contraste (T-235): hasta tantos caracteres de las oraciones vecinas
# de la misma página, a repartir entre la anterior y la siguiente. Se registra en el pedido.
CONTEXT_MAX_CHARS = 600


@dataclass(frozen=True)
class Located:
    """Una cita de la oferta ya ubicada: documento, lectura, página y posiciones en el
    texto canónico; `text` es el recorte de ese texto."""

    document: object
    reading: object
    page: int
    char_start: int
    char_end: int
    text: str
    # El fragmento que señaló el modelo, antes de ampliarlo a la oración (T-235; P6).
    fragment_start: int | None = None
    fragment_end: int | None = None
    # Con qué nivel de `locate_text_level` se ubicó (1 literal, 2 sin ruido, 3 sin mayúsculas ni
    # acentos, 4 diferencias chicas de escaneo); T-390.
    level: int = 1

    @property
    def span(self):
        return (self.document.pk, self.char_start, self.char_end)


# Ruido típico del reconocimiento de un escaneo: el grado `°` sale como `*` y aparecen barras,
# guiones bajos y marcas sueltas. No cuentan al comparar; las letras, los números y la demás
# puntuación sí (T-156).
SCAN_NOISE = frozenset("*°º˚|¦_~^`´¨·•")
MIN_FOLDED_CHARS = 12


# Marca que el lector de PDF deja donde no pudo traducir un carácter, p. ej. `(cid:13)` (T-157).
READER_MARK = re.compile(r"\(cid:\d+\)")


# T-285 (H-285-2): el guion de corte al final de una línea («contra-\ntista») y el guion blando no
# cuentan: la palabra partida en dos líneas es la misma palabra.
LINE_BREAK_HYPHEN = re.compile("[-­‐][ \t]*\n|­")


def _fold(text):
    """El texto sin espacios, sin ruido de escaneo, sin marcas del lector y sin guiones de corte de
    línea y, para cada carácter que queda, su posición en el original."""
    skipped = set()
    for mark in READER_MARK.finditer(text):
        skipped.update(range(mark.start(), mark.end()))
    for mark in LINE_BREAK_HYPHEN.finditer(text):
        skipped.add(mark.start())
    chars, positions = [], []
    for index, char in enumerate(text):
        if index not in skipped and not char.isspace() and char not in SCAN_NOISE:
            chars.append(char)
            positions.append(index)
    return "".join(chars), positions


Match = namedtuple("Match", "span level ambiguous")
NOT_FOUND = Match(None, None, False)


def _plain(char):
    """`char` en minúscula y sin marcas de acento (puede dar cero, uno o más caracteres)."""
    base = unicodedata.normalize("NFKD", char.casefold())
    return "".join(c for c in base if not unicodedata.combining(c))


def _normalize(folded, positions):
    """El texto plegado (`_fold`) sin mayúsculas ni acentos y, para cada carácter, su posición en
    el original. Quitar un acento o expandir una letra no desalinea el mapa: cada carácter nuevo
    apunta a la posición del carácter del que sale."""
    chars, mapped = [], []
    for char, position in zip(folded, positions):
        for out in _plain(char):
            chars.append(out)
            mapped.append(position)
    return "".join(chars), mapped


def _occurrences(haystack, needle, limit=None):
    """Posiciones de `needle` en `haystack` (se pueden solapar)."""
    found, start = [], haystack.find(needle)
    while start != -1:
        found.append(start)
        if limit is not None and len(found) >= limit:
            break
        start = haystack.find(needle, start + 1)
    return found


# --- Nivel 4: confusiones de escaneo de una lista cerrada, y después coincidencia exacta ---------
#
# No es una comparación aproximada (una razón mide cuánto cambió el texto, no el sentido: «deberá»
# parece «no deberá»). Se pliega un conjunto CERRADO de confusiones de lectura, solo dentro de una
# palabra que tiene letras, y la cita tiene que estar tal cual en el texto plegado.
#
#   `0` y `o`      `5` y `s`      `8` y `b`
#   `rn` -> `m`      `vv` -> `w`      `cl` -> `d`
#   `1`, `|` y `!` pegados a una letra: pueden ser una `l` o una `i` (se prueban las dos y la cita
#   se ubica solo si hay un único candidato en total). Una `l` y una `i` que son letras NO se
#   igualan entre sí («había» y «habla», «regla» y «regia» son palabras distintas).
#
# `1`, `0`, `5` y `8` se pliegan solo con una letra al lado (dentro de una palabra, no junto a otra
# cifra: «15» y «1.234,56» no se tocan); `|` y `!`, también con una letra al lado. Un token sin
# letras (un monto, una fecha, un porcentaje, un número de cláusula) no se pliega: tiene que estar
# igual. El guion de corte de línea se quita.
SCAN_CLASS = {"0": "o", "o": "o", "5": "s", "s": "s", "8": "b", "b": "b"}
DIGIT_CONFUSIONS = frozenset("1058")
PAIR_CONFUSIONS = {("r", "n"): "m", ("v", "v"): "w", ("c", "l"): "d"}
# Un `1`, `|` o `!` junto a una letra: «l» o «i», todavía sin decidir.
EITHER_L_OR_I = ""
LIST_OF_CONFUSIONS = (dict(SCAN_CLASS), dict(PAIR_CONFUSIONS), "1|!")
FOLD_CACHE_ENTRIES = 3


def _fold_token(chars):
    """`chars`: lista de `(carácter, inicio, fin)` de una palabra, ya en minúscula y sin acentos.
    Devuelve la misma forma con las confusiones de escaneo plegadas (solo si tiene letras)."""
    if not any(c.isalpha() for c, _, _ in chars):
        return chars
    out, index, total = [], 0, len(chars)
    while index < total:
        char, start, end = chars[index]
        if index + 1 < total:
            merged = PAIR_CONFUSIONS.get((char, chars[index + 1][0]))
            if merged:
                out.append((merged, start, chars[index + 1][2]))
                index += 2
                continue
        before = chars[index - 1][0].isalpha() if index else False
        after = chars[index + 1][0].isalpha() if index + 1 < total else False
        folded = char
        if char in "1|!":
            if before or after:
                folded = EITHER_L_OR_I
        elif char in DIGIT_CONFUSIONS:
            if before or after:
                folded = SCAN_CLASS[char]
        elif char in SCAN_CLASS:
            folded = SCAN_CLASS[char]
        out.append((folded, start, end))
        index += 1
    return out


# T-401 (REQ-209): un número romano leído de un escaneo. Una palabra hecha solo de `i`, `l`, `|` y `!`
# («I», «II», «Il», «lI», «|») es el mismo número romano si tiene el mismo largo: el reconocimiento
# confunde la `I` con la `l` y con la barra («ANEXO Il», «ANEXO |»). Se prueba solo después de que el
# nivel 4 no ubicó la cita, y la cita sigue teniendo que ser única; «I» y «II» nunca se igualan (largos
# distintos) y ninguna palabra con otra letra se toca.


# El número romano solo se pliega detrás de un rótulo de división del documento (una barra de tabla entre
# dos palabras cualquiera no es un número).
ROMAN_LABELS = frozenset("anexo capitulo titulo clausula articulo apartado seccion punto inciso item "
                         "parte libro modulo".split())


def _has_roman_word(quote):
    """Si la cita tiene una palabra de solo `I` mayúscula detrás de un rótulo (`ROMAN_LABELS`)."""
    words = quote.split()
    return any(re.sub(r"[^a-z]", "", _plain(before)) in ROMAN_LABELS
               and re.fullmatch(r"I+", re.sub(r"[^A-Za-z]", "", word) or "x") is not None
               for before, word in zip(words, words[1:]))


def _fold_scan(text, roman=False):
    """El texto en palabras (separadas por un espacio) plegado a nivel 4, y para cada carácter
    del resultado el inicio y el fin de lo que ocupa en el original. Con `roman`, además, las
    palabras que son solo un número romano leído de un escaneo (solo `I`, `l` minúscula, `|` y `!`; nunca la `L` mayúscula; ver `flush`) se pliegan a
    `i` por carácter, incluida una barra suelta que sin `roman` se descarta."""
    skipped = set()
    for mark in READER_MARK.finditer(text):
        skipped.update(range(mark.start(), mark.end()))
    for mark in LINE_BREAK_HYPHEN.finditer(text):
        end = mark.end()
        while end < len(text) and text[end] in " \t":
            end += 1
        skipped.update(range(mark.start(), end))
    chars, starts, ends = [], [], []
    token, orig = [], []
    previous = [""]   # la palabra anterior, sin acentos ni mayúsculas

    def flush():
        label = previous[0] in ROMAN_LABELS
        if not label:
            is_roman = False
        elif roman == "quote":
            # Lo que escribió el modelo: un número romano válido, hecho solo de `I` mayúscula.
            is_roman = bool(token) and all(o == "I" for o in orig)
        else:
            # Lo que leyó el escaneo: solo `I`, `l` minúscula, `|` y `!` (nunca la `L` mayúscula), y con una
            # `I` mayúscula o hecha solo de barras: una `l` sola no es un número romano.
            is_roman = (bool(roman) and bool(token) and all(o in "Il|!" for o in orig)
                        and (any(o == "I" for o in orig) or all(o in "|!" for o in orig)))
        if token and (is_roman or not all(c == "|" for c, _, _ in token)):
            if chars:
                chars.append(" ")
                starts.append(starts[-1])
                ends.append(ends[-1])
            folded_token = ([("i", start, end) for _, start, end in token] if is_roman
                            else _fold_token(token))
            for c, start, end in folded_token:
                chars.append(c)
                starts.append(start)
                ends.append(end)
        if token:
            previous[0] = re.sub(r"[^a-z]", "", "".join(c for c, _, _ in token))
        token.clear()
        orig.clear()

    for index, char in enumerate(text):
        if index in skipped:
            continue
        if char.isspace():
            flush()
        elif char in SCAN_NOISE and char != "|":
            continue
        else:
            for out in _plain(char):
                token.append((out, index, index + 1))
                orig.append(char)
    flush()
    return "".join(chars), starts, ends


def _cached(function):
    """Memoria de pocas entradas por texto: el texto del archivo se pliega una vez por lectura y
    no una vez por cita. La clave es el propio texto de la lectura."""
    return lru_cache(maxsize=FOLD_CACHE_ENTRIES)(function)


_fold_cached = _cached(_fold)
_normalized_cached = _cached(lambda text: _normalize(*_fold_cached(text)))
_scanned_cached = _cached(_fold_scan)
_scanned_roman_cached = _cached(lambda text: _fold_scan(text, roman="text"))


def _splits_a_number(haystack, start, end):
    """Si la coincidencia `[start:end]` empieza o termina en medio de una cifra del texto (p. ej.
    «500» dentro de «1500» o de «1.500»): un número tiene que estar entero."""
    if start >= end:
        return False
    if haystack[start].isdigit() and start:
        before = haystack[start - 1]
        if before.isdigit() or (before in ".," and start >= 2 and haystack[start - 2].isdigit()):
            return True
    if haystack[end - 1].isdigit() and end < len(haystack):
        following = haystack[end]
        if following.isdigit() or (following in ".," and end + 1 < len(haystack)
                                   and haystack[end + 1].isdigit()):
            return True
    return False


def _locate_whole(text, quote):
    """Como `quotes.locate`, pero salteando las apariciones que cortan una cifra del archivo."""
    skipped = set()
    while True:
        span = quotes.locate(text, quote, skipped)
        if span is None or not _splits_a_number(text, *span):
            return span
        skipped.add(span)


def _scan_pattern(needle):
    """La cita plegada como expresión: una `l`, una `i` o un `1`, `|` o `!` pegado a una letra se
    comparan sin distinguirse del carácter dudoso del otro lado; nada más es equivalente."""
    parts = []
    for char in needle:
        if char == EITHER_L_OR_I:
            parts.append("[li]")
        elif char in "li":
            parts.append(f"[{char}]")
        else:
            parts.append(re.escape(char))
    return "(?=(" + "".join(parts) + "))"


def locate_text_level(text, quote):
    """`Match(span, level, ambiguous)` de `quote` en `text`. Niveles: 1 literal (espacios
    colapsados, como la 003); 2 sin el ruido de escaneo; 3 sin distinguir mayúsculas ni acentos;
    4 con las confusiones de escaneo de una lista cerrada plegadas (ver arriba) y después
    coincidencia exacta. Los niveles 3 y 4 piden `ASSESSMENT_CITATION_MIN_FUZZY_CHARS` caracteres
    normalizados (0 los apaga) y un solo candidato: si coincide con más de un lugar, no se ubica y
    `ambiguous` es verdadero. El span siempre son posiciones de `text`: lo que se guarda es su
    recorte."""
    span = _locate_whole(text, quote)
    if span is not None:
        return Match(span, 1, False)
    needle, _ = _fold(quote or "")
    if len(needle) >= MIN_FOLDED_CHARS:
        haystack, positions = _fold_cached(text)
        for start in _occurrences(haystack, needle):
            span = (positions[start], positions[start + len(needle) - 1] + 1)
            if not _splits_a_number(text, *span):
                return Match(span, 2, False)
    minimum = settings.ASSESSMENT_CITATION_MIN_FUZZY_CHARS
    if minimum <= 0:
        return NOT_FOUND
    needle, _ = _normalize(*_fold(quote or ""))
    if len(needle) < minimum:
        return NOT_FOUND
    haystack, positions = _normalized_cached(text)
    spans = [(positions[h], positions[h + len(needle) - 1] + 1)
             for h in _occurrences(haystack, needle, 50)]
    spans = [sp for sp in spans if not _splits_a_number(text, *sp)]
    if len(spans) > 1:
        return Match(None, None, True)
    if spans:
        return Match(spans[0], 3, False)
    for roman in (False, True):
        match = _locate_scanned(text, quote, minimum, roman)
        if match.span is not None or match.ambiguous:
            return match
    return NOT_FOUND


def _locate_scanned(text, quote, minimum, roman):
    """El nivel 4 sobre el texto plegado (con o sin los números romanos de escaneo, `roman`)."""
    needle = _fold_scan(quote or "", "quote" if roman else False)[0]
    if roman and not _has_roman_word(quote or ""):
        return NOT_FOUND   # la cita no trae ningún número romano tras un rótulo: no hay nada que plegar
    scanned, starts, ends = (_scanned_roman_cached if roman else _scanned_cached)(text)
    if len(needle.replace(" ", "")) < minimum:
        return NOT_FOUND
    spans = []
    for found in re.finditer(_scan_pattern(needle), scanned):
        h = found.start()
        span = (starts[h], ends[h + len(needle) - 1])
        if not _splits_a_number(text, *span):
            spans.append(span)
            if len(spans) > 1:
                return Match(None, None, True)
    if spans:
        return Match(spans[0], 4, False)
    return NOT_FOUND


def locate_text(text, quote):
    """Posiciones de `quote` en `text` (ver `locate_text_level`), o `None` si no se ubica. Lo que
    se guarda sigue siendo el recorte de `text`."""
    return locate_text_level(text, quote).span


class PageFinder:
    """Página de un tramo del texto canónico de una lectura."""

    def __init__(self):
        self._canonical = {}
        self._passages = {}

    def _canonical_of(self, reading):
        if reading.pk not in self._canonical:
            try:
                canonical = build_canonical_text(rebuild_reading(reading.pages))
            except Exception:  # noqa: BLE001 - sin líneas, se cae a los pasajes
                canonical = None
            if canonical is not None and canonical.text != reading.canonical_text:
                canonical = None
            self._canonical[reading.pk] = canonical
        return self._canonical[reading.pk]

    def _passages_of(self, reading):
        if reading.pk not in self._passages:
            self._passages[reading.pk] = list(
                Passage.objects.filter(reading=reading).order_by("order")
                .values_list("page", "char_start", "char_end"))
        return self._passages[reading.pk]

    def page_of(self, reading, start, end):
        """La primera página del tramo `canonical_text[start:end]`, o `None` si no se puede
        decir (una lectura sin líneas ni pasajes que lo cubran)."""
        canonical = self._canonical_of(reading)
        if canonical is not None:
            first, _ = canonical.pages_at(start, end)
            if first is not None:
                return first
        pages = [page for page, p_start, p_end in self._passages_of(reading)
                 if p_start < end and p_end > start]
        return min(pages) if pages else None


# --- Oraciones (T-235, T-237; ver la nota del módulo) -------------------------------------------

# Cuántos caracteres a cada lado de la cita se leen para encontrar sus oraciones. Una oración que
# pasa de `ASSESSMENT_CITATION_MAX_CHARS` no se usa, así que alcanza de sobra.
WINDOW_CHARS = 3000


def widen(text, span):
    """`(inicio, fin, unidad, demasiado_larga)` de la unidad de sentido del texto canónico que
    contiene `span`: sus oraciones completas y las oraciones cortas contiguas que siguen el mismo
    asunto (`sentences.expand_to_sentence`), sin los espacios de los bordes. `unidad` es la que
    calculó el sistema (o `None`); `demasiado_larga` es verdadero si pasa del largo máximo de una
    cita y quedan el inicio y el fin del fragmento."""
    low = max(0, span[0] - WINDOW_CHARS)
    high = min(len(text), span[1] + WINDOW_CHARS)
    found = sentences.expand_to_sentence(text[low:high], (span[0] - low, span[1] - low))
    unit = None if found.unit is None else (found.unit[0] + low, found.unit[1] + low)
    return found.span[0] + low, found.span[1] + low, unit, found.too_long


def _sentence_at(text, position):
    """`(inicio, fin)` de la oración que contiene `position`, o `None` si es un espacio."""
    if not 0 <= position < len(text) or text[position].isspace():
        return None
    low = max(0, position - WINDOW_CHARS)
    high = min(len(text), position + WINDOW_CHARS)
    start, stop = sentences.sentence_bounds(text[low:high], position - low)
    return start + low, stop + low


def context_of(found, finder, max_chars=CONTEXT_MAX_CHARS):
    """`(antes, después)`: la oración anterior y la siguiente a la cita, solo si son de la misma
    página, con tope `max_chars` entre las dos (T-235). Vacías si no hay."""
    text = found.reading.canonical_text
    half = max_chars // 2
    before = after = ""
    position = found.char_start - 1
    while position > 0 and text[position].isspace():
        position -= 1
    previous = _sentence_at(text, position) if found.char_start > 0 else None
    if (previous and previous[1] <= found.char_start
            and finder.page_of(found.reading, *previous) == found.page):
        before = text[previous[0]:previous[1]]
        before = before if len(before) <= half else "…" + before[-half:]
    position = found.char_end
    while position < len(text) and text[position].isspace():
        position += 1
    following = _sentence_at(text, position)
    if (following and following[0] >= found.char_end
            and finder.page_of(found.reading, *following) == found.page):
        after = text[following[0]:following[1]]
        after = after if len(after) <= half else after[:half] + "…"
    return before, after


MIN_PIECE_CHARS = 20
ELLIPSIS = re.compile(r"\.{3,}|…")


def _locate_in(reading, quote):
    return locate_text_level(reading.canonical_text, quote) if reading is not None \
        else NOT_FOUND


def _make(document, reading, span, finder, anomalies, used, expand=False, level=1):
    """La `Located` de `span`, o `None` (con la anomalía) si repite una ya ubicada o no se puede
    decir su página. Con `expand`, `span` se amplía a la oración completa (T-235)."""
    fragment = span
    if expand:
        start, end, unit, too_long = widen(reading.canonical_text, span)
        if too_long:
            anomalies.append({"type": ANOMALY_WIDE_SENTENCE, "document": document.pk,
                              "chars": (unit[1] - unit[0]) if unit else end - start})
        elif (finder.page_of(reading, start, start + 1)
              == finder.page_of(reading, span[0], span[0] + 1)):
            # Una oración que arranca en otra página (un título o un pie sin punto antes) no se
            # une al fragmento: la cita sigue en la página donde el modelo la señaló.
            span = (start, end)
    if (document.pk, *span) in used:
        anomalies.append({"type": ANOMALY_REPEATED, "document": document.pk})
        return None
    start, end = span
    page = finder.page_of(reading, start, end)
    if page is None:
        anomalies.append({"type": ANOMALY_NOT_FOUND, "document": document.pk,
                          "reason": "sin página"})
        return None
    return Located(document=document, reading=reading, page=page, char_start=start,
                   char_end=end, text=reading.canonical_text[start:end],
                   fragment_start=fragment[0], fragment_end=fragment[1], level=level)


def _made(document, reading, found, finder, anomalies, used, expand):
    """`_make` de una ubicación; si fue por un nivel tolerante (3 o 4) lo deja anotado."""
    located = _make(document, reading, found.span, finder, anomalies, used, expand, found.level)
    if located is not None and found.level >= 3:
        anomalies.append({"type": ANOMALY_TOLERANT, "document": document.pk,
                          "level": found.level, "start": located.fragment_start,
                          "end": located.fragment_end})
    return located


def locate_quote(document, quote, finder, used=(), anomalies=None, others=(),
                 expand=False):
    """Ubica `quote` (texto del modelo) en el documento `document` (`DocumentText`). Devuelve
    una `Located`, o `None` con la anomalía anotada en `anomalies` (una lista) si no está,
    es más larga que `ASSESSMENT_CITATION_MAX_CHARS` o repite una ya ubicada (`used`, de
    `Located.span`).

    Dos tolerancias (T-157) que no aceptan nada que no sea literal: si el texto no está en el
    documento que el modelo nombró pero está en exactamente uno de `others` (los demás
    documentos que recibió), se ubica ahí; y si la cita une trozos con puntos suspensivos, se
    guarda el trozo literal más largo.

    Con `expand` (T-235, REQ-104) la cita guardada es la oración completa que contiene al
    fragmento: el recorte contiguo del texto canónico; el fragmento queda en
    `fragment_start` y `fragment_end`. El valor por omisión no amplía: lo usan también el
    informe técnico y la comparación con el Portal (`datos`), que necesitan el fragmento."""
    anomalies = anomalies if anomalies is not None else []
    if len(quote or "") > settings.ASSESSMENT_CITATION_MAX_CHARS:
        anomalies.append({"type": ANOMALY_TOO_LONG, "document": document.document.pk,
                          "chars": len(quote)})
        return None
    ambiguous = False
    found = _locate_in(document.reading, quote)
    if found.span is not None:
        return _made(document.document, document.reading, found, finder, anomalies, used,
                     expand)
    ambiguous = found.ambiguous
    pieces = sorted((p.strip() for p in ELLIPSIS.split(quote or "")), key=len, reverse=True)
    pieces = [p for p in pieces if p]
    candidates = [p for p in pieces if len(p) >= MIN_PIECE_CHARS] if len(pieces) > 1 else [quote]
    for candidate in candidates:
        hits = [(entry, _locate_in(entry.reading, candidate)) for entry in (document, *others)]
        ambiguous = ambiguous or any(where.ambiguous for _, where in hits)
        hits = [(entry, where) for entry, where in hits if where.span is not None]
        own = [hit for hit in hits if hit[0] is document]
        hits = own or hits
        if len(hits) != 1:
            continue
        entry, where = hits[0]
        if candidate is not quote:
            anomalies.append({"type": ANOMALY_ELLIPSIS, "document": entry.document.pk})
        if entry is not document:
            anomalies.append({"type": ANOMALY_OTHER_DOCUMENT,
                              "declared": document.document.pk,
                              "document": entry.document.pk})
        return _made(entry.document, entry.reading, where, finder, anomalies, used, expand)
    if ambiguous:
        anomalies.append({"type": ANOMALY_AMBIGUOUS, "document": document.document.pk,
                          "quote": (quote or "")[:120]})
    anomalies.append({"type": ANOMALY_NOT_FOUND, "document": document.document.pk,
                      "quote": (quote or "")[:120]})
    return None
