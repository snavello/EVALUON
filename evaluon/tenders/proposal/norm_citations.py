"""Artículos que el texto de un requisito cita de una norma (REQ-238; spec 032, ADR-0104
decisión 6, ADR-0105, pieza G; principios P3, P6, P8).

Sin modelo: un analizador determinista sobre el texto del pliego (las citas de cada
requisito) reconoce «artículo N, inciso x» seguido, en la misma oración, de una norma con
tipo, número y año, lo resuelve contra la base de normativa y lo deja en
`Requirement.norm_citations`. La Comisión lo confirma o lo quita en la matriz (pieza H) y la
evaluación se lo da al modelo antes que los artículos genéricos (pieza I).

**Qué reconoce** (sobre el texto sin tildes ni mayúsculas, con las mismas posiciones que el
original):

- `art.`, `arts.`, `artículo`, `artículos` + número, con `º` o `°` opcional;
- varios artículos de la misma norma: «artículos 16, 17 y 18», «artículos 5 y 6», «artículos
  16 a 18» (rango de hasta 20);
- inciso después del artículo («art. 7, inc. d)», «artículo 7 inciso m») o antes («el inciso d)
  del artículo 7»); varios incisos («incisos a) y b)») dan una cita por inciso;
- la norma: `decreto`, `disposición`, `ley`, `resolución` (también `resolución general`) o
  `decisión administrativa`, con número y año (`297/03`, `1023/2001`, `25.164/99`); año de dos
  cifras: 50 o más es 19xx, menos es 20xx;
- `punto g)` pegado a un artículo vale como inciso;
- cada artículo se asocia con la primera norma que lo sigue en la misma oración, siempre que lo
  de en medio sea un puente de la lista cerrada (ver `_BRIDGE_*`: preposiciones, «Anexo», «Pliego
  Único de Bases y Condiciones Generales [aprobado por]», «Reglamento … aprobado por», «aprobado
  por», «N.º», «séptimo párrafo», otras citas de artículo y paréntesis de organismo): «art. 38 y
  art. 7 inc. d) del Decreto 1023/01» da los dos artículos del Decreto, y «art. 38 de la Ley
  1/2000 y art. 7 del Decreto 2/2001», cada uno con la suya.

**Qué no reconoce** (no asocia ni avisa): un artículo sin una norma con número y año en la
misma oración o con otra cosa en medio («artículo 12 del presente pliego», «artículo 3 del
contrato … Decreto 1023/2001»); un nombre de norma sin número; la norma
escrita antes del artículo («conforme el Decreto 1023/01, art. 38»); `bis`, `ter` y similares;
apartado o párrafo en lugar de inciso; un `a` entre dos números sin ser rango claro; una
lista de artículos separada solo por comas («16, 17, 18»); si un inciso sigue a una lista de
varios artículos, vale para el último.

**Cómo se resuelve:** la norma por tipo, número y año (el organismo no se exige: solo desempata
si la oración lo nombra) entre las que tienen un documento en uso y vigente a la fecha de
autorización; de cada documento (cuerpo y anexos) la lectura vigente; el artículo por número y,
con inciso, su unidad hija. Estados cerrados: `resuelta`, `inciso_no_hallado`,
`norma_no_cargada`, `articulo_no_hallado`, `ambigua` y `con_cambios`.
"""

import re
import unicodedata
from dataclasses import dataclass

from django.db import transaction

from evaluon.norms.models import Document, Norm, Reading, Unit, UnitType
from evaluon.queries import answering

RESUELTA = "resuelta"
INCISO_NO_HALLADO = "inciso_no_hallado"
NORMA_NO_CARGADA = "norma_no_cargada"
ARTICULO_NO_HALLADO = "articulo_no_hallado"
AMBIGUA = "ambigua"
CON_CAMBIOS = "con_cambios"
STATES = (RESUELTA, INCISO_NO_HALLADO, NORMA_NO_CARGADA, ARTICULO_NO_HALLADO, AMBIGUA,
          CON_CAMBIOS)
# Las que se le dan al modelo (si no están quitadas).
GIVEN_TO_MODEL = (RESUELTA, INCISO_NO_HALLADO)

MAX_TEXT = 300
MAX_GAP = 200
MAX_RANGE = 20

_NUM = r"\d{1,4}(?![\d/])(?!\s*(?:bis|ter|quater|quinquies|sexies|dias|horas|meses|anos|%|por\s+ciento))"
_ORD = r"(?:\s*[º°])?"
_ORDW = (r"(?:primer|primero|segundo|tercer|tercero|cuarto|quinto|sexto|septimo|octavo|noveno|"
         r"decimo|ultimo)")
_PARA = rf"(?:{_ORDW}\s+parrafos?|parrafos?\s+{_ORDW})"
_ITEM_P = r"(?:[a-z]|\d{1,2})\)"
_ITEM = r"(?:[a-z]|\d{1,2})\)?(?![a-z0-9])"
_SEP = r"(?:\s*,\s*|\s+(?:y|e|o)\s+)"
_ITEMS = rf"{_ITEM}(?:{_SEP}{_ITEM_P})*"


def _kw(named):
    """El inciso («inc. d)», «incisos a) y b)», «punto g)»), con o sin nombres de grupo."""
    return (rf"(?:incs?(?:isos?)?\.?\s*(?P<incs>{_ITEMS})|puntos?\s*(?P<pts>[a-z])\))" if named
            else rf"(?:incs?(?:isos?)?\.?\s*{_ITEMS}|puntos?\s*[a-z]\))")


def _elem(named):
    """Un artículo de la lista con sus complementos: número, y párrafo e inciso en cualquier orden
    («38 párrafo octavo», «64 inciso a)», «7, inciso m), párrafo octavo», «32, tercer párrafo»)."""
    num = rf"(?P<num>{_NUM}){_ORD}" if named else rf"{_NUM}{_ORD}"
    return rf"{num}(?:\s*,?\s*{_PARA})?(?:\s*,?\s*{_kw(named)})?(?:\s*,?\s*{_PARA})?"


_ELEM = re.compile(_elem(True))
_LIST_SEP = r"(?:\s*,\s*|\s+(?:y|e|a|al)\s+)"
_ART = re.compile(
    rf"\b(?:arts?\.?|articulos?)\s*(?:n(?:ro)?\.?\s*[º°]?\s*)?"
    rf"(?P<body>{_elem(False)}(?:{_LIST_SEP}{_elem(False)})*)")
_KW_NAMED = _kw(True)
_INC_BEFORE = re.compile(rf"\b{_KW_NAMED}\s*,?\s*(?:del|de\s+el)\s*$")
_INC_ANY = re.compile(rf"\b{_kw(False)}\s*,?\s*(?:del|de\s+el)\b")
_NORM = re.compile(
    r"\b(?P<type>decreto|disposicion|ley|resolucion(?:\s+general)?|decision\s+administrativa)\b"
    r"[^0-9]{0,40}?(?P<num>\d{1,3}(?:\.\d{3})+|\d{1,5})\s*/\s*(?P<year>\d{4}|\d{2})\b(?!\s*/)")
_SENTENCE_END = re.compile(r"\.\s+(?=[A-ZÁÉÍÓÚ][a-záéíóú]+)")
# Un artículo «huérfano» (sin norma propia) hereda la de un artículo posterior de su oración solo si:
# (1) justo después de su número y sus complementos viene una coma o «y»/«e» y no «de/del …»
#     (que lo ata a un documento: la norma, «del contrato», «de la circular»);
# (2) entre ambos no hay punto y coma ni palabra de otro documento (`_OTHER_DOC`: circular,
#     cláusula, contrato, oferta, licitación, manual, PBCP, «presente/este pliego», un tipo de norma
#     con o sin número, «N.º/Nro. + número»);
# (3) no hay otra norma con año en el medio (es la misma norma del siguiente) y la distancia no
#     pasa de `MAX_ORPHAN_SPAN`; y todo en la misma oración.
_ORPHAN_START = re.compile(r"\s*(?:,|(?:y|e)\b)[\s,]*(?![\s,])(?!(?:de|del)\b)")
_OTHER_DOC = re.compile(
    r"\b(?:circular\w*|clausulas?|contratos?|ofertas?|licitacion\w*|manual\w*|pbcp"
    r"|(?:presente|este)\s+pliego|leyes|ley|decretos?|resoluc\w+|disposic\w+"
    r"|decision(?:es)?\s+administrativa\w*|(?:n[º°]|nro\.?)\s*\d)")

# El PUENTE: lo único que puede haber entre el artículo (con su inciso o párrafo) y la norma que
# lo aprueba o lo contiene. Lista cerrada de formas del pliego, sobre el texto sin tildes; otra
# cosa en el medio («del contrato», «la circular», «la oferta», «presente pliego») y el artículo
# no se asocia. Antes de comparar se quitan los paréntesis (organismo: «(AFIP)») y las otras citas
# de artículo de la misma lista («16, 17 y 18», «art. 7 inc. d)»); un «)» suelto se tolera.
_BRIDGE_COMMON = (
    r"(?:y|e|de|del|la|el|los|las|al|a|,|;|\)|n[º°o]?\.?"
    rf"|{_PARA}|parrafo|anexo(?:\s+(?:[ivx]+|unico|\d+))?"
    r"|aprobad[oa]s?\s+por"
    r"|(?:reglamento|regimen)(?:\s+[a-z]+){0,8}?\s+aprobado\s+por)")
# El Pliego Único (o un pliego) solo va al final y, de nombrar la norma, es porque ella lo aprueba.
_BRIDGE_PLIEGO = (r"pliego(?:\s+unico)?(?:\s+de\s+bases\s+y\s+condiciones"
                  r"(?:\s+generales|\s+particulares)?)?(?:\s+aprobad[oa]\s+por(?:\s+(?:la|el))?)?")
_BRIDGE = re.compile(rf"(?:{_BRIDGE_COMMON}\s*)*(?:{_BRIDGE_PLIEGO}\s*,?\s*)?")
_PAREN = re.compile(r"\([^)]{0,60}\)")
MAX_ORPHAN_SPAN = 500


def _is_bridge(text):
    """Si `text` (lo que hay entre un artículo y una norma) es solo un puente de la lista cerrada."""
    text = _PAREN.sub(" ", text)
    text = _ART.sub(" ", _INC_ANY.sub(" ", text))
    text = re.sub(r"\s+", " ", text).strip()
    return _BRIDGE.fullmatch(text) is not None

_LABELS = {"decreto": "Decreto", "disposicion": "Disposición", "ley": "Ley",
           "resolucion": "Resolución", "resolucion general": "Resolución General",
           "decision administrativa": "Decisión Administrativa"}


def fold(text):
    """El texto en minúscula y sin tildes, carácter por carácter: el largo y las posiciones
    quedan iguales a los del original."""
    out = []
    for char in text:
        base = unicodedata.normalize("NFD", char)[0]
        out.append(base.lower() if len(base.lower()) == 1 else char.lower())
    return "".join(out)


def _year(text):
    year = int(text)
    if len(text) == 4:
        return year
    return 1900 + year if year >= 50 else 2000 + year


@dataclass(frozen=True)
class Cite:
    """Un artículo citado con su norma, tal como lo escribe el requisito."""

    text: str
    norm_type: str
    norm_number: str
    norm_year: int
    article: str
    inciso: str
    sentence: str = ""

    @property
    def norma(self):
        return f"{_LABELS[self.norm_type]} {self.norm_number}/{self.norm_year}"


def _items(text):
    return [x.strip(" )") for x in re.split(_SEP, text)] if text else []


def _elements(body):
    """`[(número, [incisos])]` de lo que cita una mención: «16, 17 y 18», «16 a 18», «38 párrafo
    octavo, 63 y 64 inciso a)» (cada inciso es del artículo que lo trae)."""
    found, last = [], 0
    for elem in _ELEM.finditer(body):
        between = body[last:elem.start()].strip()
        number = elem.group("num")
        if between in ("a", "al") and found:
            low, high = int(found[-1][0]), int(number)
            if low < high <= low + MAX_RANGE:
                found.extend((str(n), []) for n in range(low + 1, high))
        incs = _items(elem.group("incs")) or ([elem.group("pts")] if elem.group("pts") else [])
        found.append((number, incs))
        last = elem.end()
    return found


def _sentences(original):
    start = 0
    for end in _SENTENCE_END.finditer(original):
        yield start, end.start()
        start = end.end()
    yield start, len(original)


def parse(text):
    """Los artículos con norma de número y año que cita `text`, en el orden del texto y sin
    repetir. Solo expresiones sobre el texto del pliego; una cita sin norma no sale. Un artículo
    con la norma al final de una lista («artículos 16, …, 17 y 18 del Anexo de la Disposición X»)
    la hereda con las condiciones de `_ORPHAN_START` y `_OTHER_DOC`."""
    original = text or ""
    folded = fold(original)
    found, seen = [], set()
    for sentence_start, sentence_end in _sentences(original):
        part = folded[sentence_start:sentence_end]
        norms = list(_NORM.finditer(part))
        if not norms:
            continue
        mentions = []
        for mention in _ART.finditer(part):
            elements = _elements(mention.group("body"))
            start = mention.start()
            if not any(incs for _, incs in elements):
                before = _INC_BEFORE.search(part[max(0, start - 80):start])
                if before:
                    incs = _items(before.group("incs")) or [before.group("pts")]
                    elements[-1] = (elements[-1][0], incs)
                    start = max(0, start - 80) + before.start()
            norm = next((n for n in norms if n.start() >= mention.end()), None)
            bridged = (norm is not None and norm.start() - mention.end() <= MAX_GAP
                       and _is_bridge(part[mention.end():norm.start()]))
            orphan = bool(_ORPHAN_START.match(part, mention.end())) and norm is not None
            mentions.append({"start": start, "end": mention.end(), "elements": elements,
                             "norm": norm, "chosen": norm if bridged else None,
                             "orphan": orphan and not bridged})
        for index in range(len(mentions) - 2, -1, -1):
            this, nxt = mentions[index], mentions[index + 1]
            between = part[this["end"]:nxt["start"]]
            if (this["orphan"] and nxt["chosen"] is not None and nxt["chosen"] is this["norm"]
                    and nxt["start"] - this["end"] <= MAX_ORPHAN_SPAN
                    and ";" not in between and not _OTHER_DOC.search(between)):
                this["chosen"] = this["norm"]
        for item in mentions:
            norm = item["chosen"]
            if norm is None:
                continue
            kind = re.sub(r"\s+", " ", norm.group("type"))
            number = norm.group("num").replace(".", "")
            year = _year(norm.group("year"))
            quoted = re.sub(r"\s+", " ", original[sentence_start + item["start"]:
                                                  sentence_start + norm.end()]).strip()[:MAX_TEXT]
            for article, incisos in item["elements"]:
                for inciso in (incisos or [""]):
                    key = (kind, number, year, article, inciso)
                    if key in seen:
                        continue
                    seen.add(key)
                    found.append(Cite(quoted, kind, number, year, article, inciso,
                                      sentence=part))
    return found


# --- Resolución contra la base de normativa -----------------------------------------------------


def _same_number(left, right):
    left, right = left.replace(".", "").strip(), right.replace(".", "").strip()
    if left.isdigit() and right.isdigit():
        return int(left) == int(right)
    return left == right


def _issuer_words(issuer):
    words = [w for w in re.findall(r"[a-z]+", fold(issuer)) if len(w) >= 4]
    initials = "".join(w[0] for w in re.findall(r"[A-Za-zÁÉÍÓÚáéíóú]+", issuer)
                       if w[0].isupper())
    return words, fold(initials)


class Resolver:
    """Resuelve citas contra la normativa a una fecha. Guarda lo que ya buscó."""

    def __init__(self, reference_date, corpus_version):
        self.date = reference_date
        self.corpus_version = corpus_version
        self._readings = {}

    def _norms(self, cite):
        norms = [n for n in Norm.objects.filter(year=cite.norm_year)
                 if fold(n.norm_type) == cite.norm_type
                 and _same_number(n.number, cite.norm_number)]
        if len(norms) > 1:
            # El organismo solo desempata, y solo si la oración lo nombra.
            named = []
            for norm in norms:
                words, initials = _issuer_words(norm.issuer)
                sentence = cite.sentence
                if (initials and re.search(rf"\b{re.escape(initials)}\b", sentence)) or (
                        words and all(w in sentence for w in words)):
                    named.append(norm)
            if len(named) == 1:
                norms = named
        return norms

    def _current_readings(self, norms):
        readings = []
        for norm in norms:
            if norm.pk not in self._readings:
                found = []
                documents = Document.objects.filter(norm=norm, in_use=True,
                                                    effective_from__lte=self.date)
                for document in documents.order_by("pk"):
                    if document.effective_to is not None and document.effective_to <= self.date:
                        continue
                    reading = (Reading.objects.filter(document=document,
                                                      superseded_at__isnull=True)
                               .order_by("-sequence").first())
                    if reading is not None:
                        found.append(reading)
                self._readings[norm.pk] = found
            readings.extend(self._readings[norm.pk])
        return readings

    def _changed(self, units):
        if not units:
            return False
        changes = answering.load_changes(self.date, units)[0]
        return any(changes.get(unit.pk) for unit in units)

    def resolve(self, cite):
        """`(estado, unit_id)` de la cita."""
        readings = self._current_readings(self._norms(cite))
        if not readings:
            return NORMA_NO_CARGADA, None
        hits, partial = [], []
        for reading in readings:
            for article in Unit.objects.filter(reading=reading, unit_type=UnitType.ARTICULO,
                                               number=cite.article):
                if not cite.inciso:
                    hits.append((article, article))
                    continue
                inciso = Unit.objects.filter(parent=article, unit_type=UnitType.INCISO,
                                             number__iexact=cite.inciso).first()
                if inciso is not None:
                    hits.append((inciso, article))
                else:
                    partial.append((article, article))
        if len(hits) > 1 or (not hits and len(partial) > 1):
            return AMBIGUA, None
        if not hits and not partial:
            return ARTICULO_NO_HALLADO, None
        found, article = (hits or partial)[0]
        if self._changed(list({found.pk: found, article.pk: article}.values())):
            return CON_CAMBIOS, found.pk
        return (RESUELTA if hits else INCISO_NO_HALLADO), found.pk


def entries_for(texts, resolver, previous=()):
    """La lista de `norm_citations` de un requisito con las citas `texts`. Una cita que la
    Comisión ya quitó sigue quitada; una quitada que el texto ya no trae también se conserva."""
    removed = {(e.get("norma"), e.get("articulo"), e.get("inciso", ""))
               for e in previous if e.get("quitada")}
    entries, keys = [], set()
    for text in texts:
        for cite in parse(text):
            key = (cite.norma, cite.article, cite.inciso)
            if key in keys:
                continue
            keys.add(key)
            state, unit_id = resolver.resolve(cite)
            entries.append({
                "texto_citado": cite.text, "norma": cite.norma, "articulo": cite.article,
                "inciso": cite.inciso, "estado": state, "unit_id": unit_id,
                "corpus_version": resolver.corpus_version, "quitada": key in removed})
    for entry in previous:
        key = (entry.get("norma"), entry.get("articulo"), entry.get("inciso", ""))
        if entry.get("quitada") and key not in keys:
            entries.append(entry)
    return entries


def fill_version(version, reference_date, corpus_version):
    """Llena `norm_citations` de cada requisito de `version` (un borrador) con lo que citan
    sus textos. Repetible: recalcula y no duplica; no pisa una cita marcada `quitada`. Solo
    escribe donde cambia. Devuelve las cuentas (sin texto del pliego)."""
    from evaluon.tenders.models import Requirement

    resolver = Resolver(reference_date, corpus_version)
    stats = {"requisitos": 0, "requisitos_con_citas": 0, "citas": 0, "cambiados": 0,
             "por_estado": {}}
    with transaction.atomic():
        for requirement in (Requirement.objects.filter(version=version).order_by("number")
                            .prefetch_related("quotes")):
            stats["requisitos"] += 1
            texts = [q.text for q in sorted(requirement.quotes.all(), key=lambda q: q.order)]
            entries = entries_for(texts, resolver, requirement.norm_citations or [])
            if entries:
                stats["requisitos_con_citas"] += 1
            for entry in entries:
                stats["citas"] += 1
                stats["por_estado"][entry["estado"]] = (
                    stats["por_estado"].get(entry["estado"], 0) + 1)
            if entries != (requirement.norm_citations or []):
                Requirement.objects.filter(pk=requirement.pk).update(norm_citations=entries)
                stats["cambiados"] += 1
    return stats
