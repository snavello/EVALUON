"""El punto completo del pliego del que sale un requisito (plan 014, T-228; REQ-089, REQ-090,
REQ-098).

Un requisito cita un fragmento de un tramo del pliego (`RequirementQuote.segment`). Mostrar solo
el fragmento lo deja en pedazos («se deberá adjuntar electrónicamente en el sistema…»): la
Comisión necesita el punto entero (el texto del tramo, con su encabezado, por ejemplo «7.1.») y
ver en él qué parte es el requisito. Este módulo arma ese punto una vez por requisito, con el
fragmento marcado y, si el punto es largo, sus primeras líneas y el texto completo aparte
(«ver todo»). Lo usan la tabla de la evaluación, el detalle del par, los pendientes y las
preguntas, con el mismo parcial (`journey/_punto_pliego.html`).

El punto muestra el texto vigente, el mismo que lee la evaluación (`grounds.requirement_text`): si
una circular modificó el requisito, el texto nuevo va en el lugar del fragmento, marcado, con una
línea «Modificado por la circular N» y el original plegado; si la circular lo suprimió, lo dice y
deja el fragmento original.

Solo lee; no decide nada (P3). Las citas y las circulares de todos los requisitos de una pantalla
se cargan con una consulta cada una (con el tramo y su documento), y por alcance de pedido
(`memo.once`): los pendientes, la tabla y las preguntas no las repiten.
"""

import re
from collections import defaultdict
from dataclasses import dataclass

from evaluon.assessment import grounds
from evaluon.journey import memo
from evaluon.tenders.models import RequirementQuote, RequirementSource

HEAD_LINES = 5  # líneas del punto que se ven antes de «ver todo»
HEAD_CHARS = 420  # y como máximo estos caracteres
LEAD_CHARS = 90  # si el fragmento queda más allá de las primeras líneas, cuánto texto lo antecede


@dataclass(frozen=True)
class Change:
    """Lo que una circular hizo a una cita: `note` dice cuál («Modificado por la circular 3
    (01/02/2026)») y `original` es el texto que reemplazó, plegado en la pantalla (vacío si la
    circular suprimió la cita: el fragmento sigue a la vista)."""

    note: str
    original: str = ""


@dataclass(frozen=True)
class Point:
    """Un punto del pliego listo para mostrar. `parts` y `head` son listas de
    `(texto, marcado)`: el punto entero y lo que se ve antes de «ver todo»."""

    label: str
    where: str
    parts: tuple
    head: tuple
    long: bool
    chars: int
    segment_id: int
    changes: tuple = ()
    path: str = ""  # la ruta del tramo en el pliego («… › 17. Criterios › 17.1 › tabla 1»)

    @property
    def text(self):
        return "".join(text for text, _ in self.parts)


def _label(segment):
    """El encabezado del punto («7.1.»); sin encabezado, el último título de su ruta."""
    label = (segment.label or "").strip()
    if label:
        return label
    path = [p.strip() for p in (segment.path or "").replace("›", ">").split(">") if p.strip()]
    return path[-1] if path else ""


def _where(segment):
    document = segment.reading.document.title
    return f"{document} › {segment.path}" if segment.path else document


def _squash(text):
    return " ".join((text or "").split())


def _locate(segment, quote):
    """`(inicio, fin)` del fragmento dentro del texto del tramo, o `None` si no se encuentra. Primero
    por las posiciones guardadas (relativas al tramo); si el recorte no coincide, buscando el texto
    de la cita; si tampoco, sin marca (no se inventa una)."""
    text = segment.text or ""
    start, end = quote.char_start - segment.char_start, quote.char_end - segment.char_start
    if 0 <= start < end <= len(text) and _squash(text[start:end]) == _squash(quote.text):
        return start, end
    found = text.find(quote.text) if quote.text else -1
    if found >= 0:
        return found, found + len(quote.text)
    return None


def _merge(ranges):
    merged = []
    for start, end in sorted(ranges):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return merged


def _slice(text, ranges, first, last):
    """El tramo `text[first:last]` como `(texto, marcado)`, con las marcas que caen adentro."""
    parts, cursor = [], first
    for start, end in ranges:
        start, end = max(start, first), min(end, last)
        if start >= end:
            continue
        if start > cursor:
            parts.append((text[cursor:start], False))
        parts.append((text[start:end], True))
        cursor = end
    if cursor < last:
        parts.append((text[cursor:last], False))
    return parts


def _head_window(text, ranges):
    """`(desde, hasta, corta)`: las primeras líneas del punto; si el fragmento queda más allá, la
    ventana que lo contiene (con un poco del texto que lo antecede)."""
    lines = text.split("\n")
    head = "\n".join(lines[:HEAD_LINES])
    if len(head) > HEAD_CHARS:
        cut = head.rfind(" ", 0, HEAD_CHARS)
        head = head[:cut if cut > HEAD_CHARS // 2 else HEAD_CHARS]
    last = len(head)
    first = 0
    if ranges and ranges[0][0] >= last:
        first = max(0, ranges[0][0] - LEAD_CHARS)
        space = text.find(" ", first, ranges[0][0])
        first = space + 1 if 0 <= space < ranges[0][0] else first
        last = min(len(text), first + HEAD_CHARS)
    return first, last, (first > 0 or last < len(text))


def _circular(source):
    """«la circular 3 (01/02/2026)»: el documento de la circular sin el prefijo «Circular», y su
    fecha."""
    title = (source.segment.reading.document.title or "").strip()
    name = re.sub(r"^circular\s*", "", title, flags=re.IGNORECASE) or title
    day = f" ({source.issued_on:%d/%m/%Y})" if source.issued_on else ""
    return f"la circular {name}{day}"


def _change(quote_text):
    """El `Change` de una cita que una circular modificó o suprimió, o `None`."""
    if quote_text.source is None:
        return None
    if quote_text.suppressed:
        return Change(f"Suprimido por {_circular(quote_text.source)}: el texto marcado ya no rige.")
    return Change(f"Modificado por {_circular(quote_text.source)}", quote_text.original)


def _current(text, located):
    """`(texto vigente del tramo, rangos marcados)`: el texto vigente de cada cita va en el lugar
    del fragmento original. `located` son `(inicio, fin, texto vigente)`."""
    pieces, ranges, cursor, size = [], [], 0, 0
    for start, end, now in sorted(located):
        if start < cursor:
            continue  # dos citas que se pisan: la segunda se deja como estaba
        pieces.append(text[cursor:start])
        size += start - cursor
        pieces.append(now)
        ranges.append((size, size + len(now)))
        size += len(now)
        cursor = end
    pieces.append(text[cursor:])
    return "".join(pieces), _merge(ranges)


def build(segment, quote_texts):
    """El `Point` de `segment` con sus citas (`grounds.QuoteText`, con el texto vigente) marcadas."""
    original = segment.text or ""
    located, changes = [], []
    for quote_text in quote_texts:
        found = _locate(segment, quote_text.quote)
        if found:
            now = original[found[0]:found[1]] if quote_text.suppressed else quote_text.text
            located.append((found[0], found[1], now))
        change = _change(quote_text)
        if change:
            changes.append(change)
    text, ranges = _current(original, located)
    first, last, long = _head_window(text, ranges)
    head = _slice(text, ranges, first, last)
    if first > 0:
        head = [("… ", False)] + head
    if last < len(text):
        head = head + [(" …", False)]
    return Point(label=_label(segment), where=_where(segment),
                 parts=tuple(_slice(text, ranges, 0, len(text))), head=tuple(head), long=long,
                 chars=len(text), segment_id=segment.pk, changes=tuple(changes),
                 path=segment.path or "")


# T-231 (E-11): la lectura del documento trae el texto canónico y las páginas enteras del pliego
# (cientos de miles de caracteres de JSON); cada cita las traería de nuevo. Se necesita el tramo y
# el título del documento, nada de eso.
HEAVY_READING = tuple(f"segment__reading__{name}" for name in (
    "pages", "tables", "canonical_text", "items", "tool_versions", "report"))


def quotes_of(requirement_ids):
    """`{id del requisito: [citas]}` en su orden, con el tramo y su documento cargados (una sola
    consulta, sin el texto completo de la lectura)."""
    found = defaultdict(list)
    for quote in (RequirementQuote.objects.filter(requirement_id__in=requirement_ids)
                  .select_related("segment__reading__document").defer(*HEAVY_READING)
                  .order_by("requirement_id", "order")):
        found[quote.requirement_id].append(quote)
    return found


def quotes_of_page(page):
    """Las citas de los requisitos de `page` (la matriz de evaluación), una vez por pedido."""
    key = ("quotes", page.procedure.pk, page.version.pk if page.version else None)
    return memo.once(key, lambda: quotes_of([r.pk for r in page.requirements]))


def sources_of(requirement_ids):
    """`{id del requisito: [circulares que tocan sus citas]}` en el orden de la evaluación (por
    fecha), con el documento de la circular cargado (una sola consulta)."""
    found = defaultdict(list)
    for source in (RequirementSource.objects.filter(requirement_id__in=requirement_ids)
                   .exclude(quote=None).select_related("segment__reading__document")
                   .defer(*HEAVY_READING).order_by("issued_on", "pk")):
        found[source.requirement_id].append(source)
    return found


def texts_of(requirements, quotes=None):
    """`{id del requisito: RequirementText}` con el texto vigente de cada cita, el que lee la
    evaluación (`grounds.requirement_text`), armado con una consulta de citas y una de circulares
    para todos los requisitos."""
    requirements = list(requirements)
    ids = [r.pk for r in requirements]
    quotes = quotes if quotes is not None else quotes_of(ids)
    sources = sources_of(ids)
    return {r.pk: grounds.requirement_text(r, quotes.get(r.pk, []), sources.get(r.pk, []))
            for r in requirements}


def texts_of_page(page):
    """`texts_of` para los requisitos de `page`, una vez por pedido."""
    key = ("texts", page.procedure.pk, page.version.pk if page.version else None)
    return memo.once(key, lambda: texts_of(page.requirements, quotes_of_page(page)))


def _points_of(text):
    """Los puntos de un requisito: uno por tramo del que salen sus citas (casi siempre uno), con
    todas sus citas de ese tramo marcadas."""
    by_segment, order = defaultdict(list), []
    for quote_text in text.quotes:
        segment = quote_text.quote.segment
        if segment.pk not in by_segment:
            order.append(segment)
        by_segment[segment.pk].append(quote_text)
    return [build(segment, by_segment[segment.pk]) for segment in order]


def points_of_page(page):
    """`{id del requisito: [Point]}` de todos los requisitos de `page`, una vez por pedido."""
    key = ("points", page.procedure.pk, page.version.pk if page.version else None)
    return memo.once(key, lambda: {pk: _points_of(text)
                                   for pk, text in texts_of_page(page).items()})


def points_of(requirements):
    """`{id del requisito: [Point]}` para requisitos sueltos (dos consultas)."""
    return {pk: _points_of(text) for pk, text in texts_of(requirements).items()}


# --- La oración del requisito (feature 026, T-379, REQ-192) ---------------------------------------
#
# Mostrar el fragmento solo («se deberá adjuntar electrónicamente en el sistema…») no dice de qué se
# trata. Donde se nombra un requisito se muestra la oración del pliego que lo contiene, con su número
# de punto y el fragmento resaltado. Sale del `Point` ya armado (el texto vigente tras una circular):
# no hace consultas ni rearma nada.

SENTENCE_CHARS = 320  # hasta este largo la oración se muestra entera
OPENERS = "\"«“¿¡(‘'"
# Abreviaturas del pliego que terminan en punto sin terminar la oración («Art. Siguiente»).
ABBREVIATIONS = frozenset({
    "art", "arts", "inc", "incs", "disp", "decr", "dec", "res", "n", "nº", "n°", "nro", "núm", "num",
    "cap", "ap", "pto", "ptos", "ej", "etc", "sr", "sra", "dr", "dra", "vs", "cf", "cfr", "apdo",
    "párr", "parr", "pág", "pag", "págs", "p", "pp", "s", "tít", "tit", "secc", "ref", "aprox"})
_BREAK = re.compile(r"[.;](?=\s+[A-ZÁÉÍÓÚÑÜ" + re.escape(OPENERS) + r"])")
_NUMBERED = re.compile(r"\d+(\.\d+)*")
NUMBER_LABEL = re.compile(r"(\d+(\.\d+)*[a-z]?|[A-Za-z])\)?")
# Una oración que empieza con una referencia a lo anterior, o con un verbo sin sujeto, no dice de
# qué habla: se le antepone la oración anterior del punto.
ANAPHORA = re.compile(
    r"(?:(?:el|la|los|las)\s+mism[oa]s?|dich[oa]s?|en\s+(?:tal|ese|dicho)\s+caso|este|estos|esta|estas"
    r"|ello|a\s+tal\s+(?:efecto|fin)|(?:se\s+)?deber[áa]n?|debe|deben|ser[áa]n?|podr[áa]n?"
    r"|debiendo)\b", re.IGNORECASE)
LEAD_MAX = 180  # largo de la oración anterior antes de mostrar solo su final
ROW_CHARS = 340  # tope del texto de un requisito en una fila del Cuadro, el panel y la ficha
_PATH_NUMBER = re.compile(r"(\d+(?:\.\d+)*)\.?(?:\s|$)")
_PATH_TITLE = re.compile(r"\d+(?:\.\d+)*\.?\s+(\S.*)")
_TABLE_LABEL = re.compile(r"(?:tabla|cuadro|planilla)\b", re.IGNORECASE)


def _path_parts(path):
    return [p.strip() for p in re.split(r"[›>]", path or "") if p.strip()]


def _path_number(path):
    """El último número de punto de la ruta («… › 17.1 › tabla 1» da «17.1»), o `""`."""
    for part in reversed(_path_parts(path)):
        found = _PATH_NUMBER.match(part)
        if found:
            return found.group(1)
    return ""


def _path_title(path, own):
    """El título del antecesor titulado más cercano, sin su número («17. Criterios de adjudicación»
    da «Criterios de adjudicación»); `""` si no hay. No cuenta el documento ni el propio tramo."""
    parts = _path_parts(path)
    if parts and parts[-1] == own:
        parts = parts[:-1]
    for part in reversed(parts[1:]):
        found = _PATH_TITLE.fullmatch(part)
        if found:
            return found.group(1).strip()
    return ""


def _lead_of(text, spans, first, bare):
    """La oración anterior a `first` como texto para anteponer: sin su encabezado y, si es larga,
    solo su final con «…» adelante; `""` si no hay."""
    a, b = spans[first - 1]
    before = text[a:b]
    head = re.match(re.escape(bare) + r"\.?(?=\s|$)", before) if bare else None
    before = " ".join((before[head.end():] if head else before).split())
    if len(before) > LEAD_MAX:
        tail = before[-LEAD_MAX:]
        cut = tail.find(" ")
        before = "… " + (tail[cut + 1:] if cut >= 0 else tail)
    return before


@dataclass(frozen=True)
class Sentence:
    """La oración del pliego de un requisito, lista para mostrar. `label`: el número del punto sin
    el punto final («7.1»; vacío si no tiene). `parts`: `(texto, marcado)`; si se recortó, el
    «…» va en las partes. `trimmed`: se recortó por el principio, por el final o por los dos."""

    label: str
    parts: tuple
    trimmed: bool = False

    @property
    def text(self):
        return "".join(text for text, _ in self.parts)


def _boundaries(text):
    """Los límites de oración de `text`: `[(inicio, fin)]` sin los saltos de línea ni los espacios de
    los bordes. Se corta en un salto de línea y en un punto o punto y coma seguido de espacio y
    mayúscula o comilla de apertura; no en una abreviatura ni en un número de encabezado («7.1.»)."""
    cuts = []
    for found in _BREAK.finditer(text):
        at = found.start()
        token = re.search(r"(\S+)$", text[:at])
        word = token.group(1) if token else ""
        line_start = text.rfind("\n", 0, at) + 1
        if text[at] == "." and (
                word.lower().rstrip(".") in ABBREVIATIONS or (len(word.rstrip(".")) == 1 and word[0].isalpha())
                or "." in word.strip(".") and word.rstrip(".").split(".")[-1].isupper()
                or (_NUMBERED.fullmatch(word) and text[line_start:at].strip() == word)):
            continue
        cuts.append(at + 1)
    spans, cursor = [], 0
    for cut in sorted(set(cuts + [n + 1 for n, ch in enumerate(text) if ch == "\n"] + [len(text)])):
        chunk = text[cursor:cut]
        lead = len(chunk) - len(chunk.lstrip())
        if chunk.strip():
            spans.append((cursor + lead, cursor + len(chunk.rstrip())))
        cursor = cut
    return spans


def _sentence_of(point, ranges, spans, first, last):
    """La `Sentence` que va de la oración `first` a la `last` de `spans`, con el fragmento marcado y,
    si pasa del largo, recortada por palabras alrededor del fragmento (que nunca se corta)."""
    text = point.text
    start, end = spans[first][0], spans[last][1]
    # Solo un número de punto («7.1», «9.2.1», «a)») va a la pastilla; un título («OBJETO») no.
    raw = point.label.strip()
    bare = raw.rstrip(".").strip()
    own = bare if NUMBER_LABEL.fullmatch(bare) else ""
    bare = own
    # Un tramo sin número propio (una tabla) usa el número del punto que lo contiene y, delante, el
    # título de ese punto: «Criterios de adjudicación: …».
    number = own or _path_number(point.path)
    title = _path_title(point.path, raw) if not own and (not raw or _TABLE_LABEL.match(raw)) else ""
    # El encabezado («7.1.») va en la pastilla: no se repite al comienzo de la oración.
    head = re.match(re.escape(bare) + r"\.?(?=\s|$)", text[start:end]) if bare else None
    if head:
        skip = start + head.end()
        while skip < end and text[skip].isspace():
            skip += 1
        if any(b > skip for a, b in ranges if a < end):  # queda fragmento después del encabezado
            start = skip
    start0, end0 = start, end
    marks = [(max(a, start), min(b, end)) for a, b in ranges if a < end and b > start]
    marks = [(a, b) for a, b in marks if text[a:b].strip()]
    # Sin nada marcado dentro de la oración (lo marcado era solo espacio), la oración va sin resaltar.
    low, high = (marks[0][0], marks[-1][1]) if marks else (start, start)
    cut_before = cut_after = False
    if end - start > SENTENCE_CHARS:
        budget = max(0, SENTENCE_CHARS - (high - low))
        lo = max(start, low - budget // 2)
        hi = min(end, high + budget - (low - lo))
        lo = max(start, low - (budget - (hi - high)))
        while lo > start and lo < low and not text[lo - 1].isspace():
            lo += 1
        while hi < end and hi > high and not text[hi].isspace():
            hi -= 1
        start, end = lo, hi
        cut_before, cut_after = lo > start0, hi < end0
        while start < low and text[start].isspace():
            start += 1
        while end > high and text[end - 1].isspace():
            end -= 1
    parts = []
    for chunk, marked in _slice(text, [m for m in marks if m[0] < m[1]], start, end):
        parts.append((re.sub(r"\s+", " ", chunk), marked))
    if cut_before:
        parts.insert(0, ("… ", False))
    if cut_after:
        parts.append((" …", False))
    if first > 0 and ANAPHORA.match(text[spans[first][0]:spans[first][1]].lstrip()):
        lead = _lead_of(text, spans, first, own)
        if lead:
            parts.insert(0, (lead + " ", False))
    if title:
        parts.insert(0, (f"{title}: ", False))
    return Sentence(label=number, parts=tuple(parts),
                    trimmed=cut_before or cut_after)


def sentences_of_point(point):
    """Las oraciones de `point` que contienen lo marcado: de donde empieza la oración del primer
    fragmento hasta donde termina la del último; las oraciones contiguas (o la misma) van juntas y
    las separadas, cada una en la suya. Un punto sin nada marcado no da ninguna."""
    ranges, cursor = [], 0
    for text, marked in point.parts:
        if marked and text:
            ranges.append((cursor, cursor + len(text)))
        cursor += len(text)
    if not ranges:
        return []
    # Un resaltado que es solo espacio o un salto de línea no marca nada (auditoría de la 026): se
    # descarta; si no queda otro, sirve solo para ubicar la oración, que sale sin resaltar.
    ranges = [(a, b) for a, b in ranges if point.text[a:b].strip()] or ranges
    spans = _boundaries(point.text)
    if not spans:
        return []

    def index(position):
        return next((i for i, (a, b) in enumerate(spans) if position < b), len(spans) - 1)

    groups = []
    for a, b in ranges:
        first, last = index(a), index(max(a, b - 1))
        if groups and first <= groups[-1][1] + 1:
            groups[-1][1] = max(groups[-1][1], last)
        else:
            groups.append([first, last])
    return [_sentence_of(point, ranges, spans, first, last) for first, last in groups]


def _plain(sentence):
    """La misma oración sin resaltar nada."""
    return Sentence(label=sentence.label, parts=((sentence.text, False),), trimmed=sentence.trimmed)


def _all_marked(sentence):
    """Si lo marcado es toda la oración (lo demás es solo espacio o «…»)."""
    return all(marked or text.strip() in ("", "…") for text, marked in sentence.parts)


def sentences_of_points(point_list, keep_marks=False):
    """Las oraciones de un requisito: las de cada uno de sus puntos (una por tramo, como mínimo).
    El resaltado sirve para distinguir una parte: si lo marcado es toda la oración (o todas las
    mostradas) no se marca nada, salvo con `keep_marks` (la matriz, donde lo marcado es la cita que
    se valida)."""
    found = [s for point in point_list for s in sentences_of_point(point)]
    if not keep_marks and found and all(_all_marked(s) for s in found):
        found = [_plain(s) for s in found]
    return found


def _cut(parts, room):
    """Las `parts` hasta `room` caracteres, cortadas por palabras, con « …» al final."""
    out, used = [], 0
    for text, marked in parts:
        if used + len(text) <= room:
            out.append((text, marked))
            used += len(text)
            continue
        piece = text[:max(0, room - used)]
        if text[len(piece):len(piece) + 1].strip() and " " in piece:  # no cortar una palabra
            piece = piece[:piece.rfind(" ")]
        if piece.strip():
            out.append((piece.rstrip(), marked))
        break
    out.append((" …", False))
    return out


def limit(sentences, chars=ROW_CHARS):
    """Las oraciones en orden hasta `chars` caracteres en total; lo que pasa se corta por palabras
    con «…» (acá sí puede cortarse un fragmento largo: el texto entero está a un clic)."""
    out, used = [], 0
    for sentence in sentences:
        size = len(sentence.text)
        if used + size <= chars:
            out.append(sentence)
            used += size
            continue
        room = chars - used
        if room >= 40 or not out:
            out.append(Sentence(label=sentence.label, parts=tuple(_cut(sentence.parts, room)),
                                trimmed=True))
        elif not out[-1].text.endswith("…"):
            last = out[-1]
            out[-1] = Sentence(label=last.label, parts=last.parts + ((" …", False),), trimmed=True)
        break
    return out


RENGLON = re.compile(r"\s*\d+\.\s*RENGL[ÓO]N(?:ES)?\s*N[°º.]*\s*(\d+)\s*[-–—]\s*(\S.*)", re.IGNORECASE | re.DOTALL)


def technical_lead(sentences, items):
    """Para una fila técnica, la primera línea es el renglón: «Renglón 1 · ALIMENTO…», sin repetir
    «1. RENGLÓN N° 1 -» si la cita ya lo trae. Sin esa forma se antepone «Renglón N · » al texto."""
    if not sentences:
        return sentences
    first = sentences[0]
    found = RENGLON.fullmatch(first.text)
    if found:
        line = f"Renglón {found.group(1)} · {' '.join(found.group(2).split())}"
        return [Sentence(label="", parts=((line, False),), trimmed=first.trimmed)] + list(sentences[1:])
    number = ", ".join(str(i) for i in items)
    if not number:
        return sentences
    return [Sentence(label=first.label, parts=(("Renglón " + number + " · ", False),) + first.parts,
                     trimmed=first.trimmed)] + list(sentences[1:])


def sentences_of_page(page):
    """`{id del requisito: [Sentence]}` de todos los requisitos de `page`, una vez por pedido
    (sale de `points_of_page`: ninguna consulta nueva)."""
    key = ("sentences", page.procedure.pk, page.version.pk if page.version else None)
    return memo.once(key, lambda: {pk: sentences_of_points(found)
                                   for pk, found in points_of_page(page).items()})


def sentences_of(requirements, keep_marks=False):
    """`{id del requisito: [Sentence]}` para requisitos sueltos."""
    return {pk: sentences_of_points(found, keep_marks)
            for pk, found in points_of(requirements).items()}
