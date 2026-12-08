"""El texto de la subcláusula a la que remite un requisito (REQ-219, T-429).

Un requisito puede decir «en los términos de la sub cláusula 7.3». La remisión se reconoce en el
texto del pliego del requisito (sus citas, con el texto vigente si una circular lo cambió), nunca en
lo que escribe un modelo (ADR-0095); el tramo se busca por su etiqueta en la lectura del pliego.
Lo que no se puede resolver con seguridad no se manda y queda dicho por qué (`notes`):

- `no_encontrada`: ningún tramo del pliego tiene esa etiqueta.
- `ambigua`: más de un tramo la tiene; no se elige uno.
- `sin_numero`: «la sub-cláusula anterior» y similares. El plan no dice cómo resolverlas y el orden
  de los tramos no basta para saber a cuál se refiere: no se resuelven.

Solo trae el texto de las subcláusulas nombradas. Sumar después otras piezas del mismo apartado
(duda 3 del plan, ronda 2) es agregar otra función que devuelva más `Found`; este módulo no lo hace.
"""

import re
from dataclasses import dataclass, field

from django.conf import settings
from django.db.models import Q

from evaluon.assessment import grounds
from evaluon.tenders import models as tm

# Tipos de documento donde se busca la subcláusula: el pliego y sus anexos, no las circulares (su
# texto vigente entra por `RequirementSource`).
BASE_KINDS = (tm.DocumentKind.PLIEGO, tm.DocumentKind.ANEXO, tm.DocumentKind.ESPECIFICACIONES)
DEFAULT_MAX_CHARS = 6000
MIN_ROOM = 50  # con menos lugar que esto, otra subcláusula no entra: se anota y no se manda un pedazo

NOT_FOUND, AMBIGUOUS, NO_NUMBER, CAP = "no_encontrada", "ambigua", "sin_numero", "tope"

_NUM = r"\d+(?:\.\d+)*"
_KEYWORD = r"sub[\s\-]?cl[aá]usulas?"
# Otras formas de nombrar una parte del pliego (no «artículo»: el pliego los usa para las normas).
_PART = rf"(?:{_KEYWORD}|cl[aá]usulas?|puntos?|numeral(?:es)?|apartados?)"
_REFERENCE = re.compile(
    rf"\b{_PART}\s*(?:n[°ºo]\.?\s*)?(?P<nums>{_NUM}(?:\s*(?:,|y|e)\s*{_NUM})*)", re.I)
# Lo que sigue al número y lo vuelve una remisión a una norma externa y no al pliego:
# «del Decreto…», «de la Disposición…», «del Anexo I de la Resolución…».
_NORM = r"(?:Decreto|Disposici[oó]n|Resoluci[oó]n|Ley|Reglamento|Manual)"
_EXTERNAL = re.compile(
    rf"\s*,?\s*(?:del?|de\s+la)\s+(?:{_NORM}|Anexo\s+\S+\s+(?:del?|de\s+la)\s+{_NORM})\b", re.I)
_NUMBERS = re.compile(_NUM)
# «la sub-cláusula anterior», «la subcláusula precedente»: sin número.
_RELATIVE = re.compile(rf"\b{_KEYWORD}\s+(?P<word>anterior(?:es)?|precedente|siguiente|posterior|previa)\b", re.I)


@dataclass
class Found:
    """Una subcláusula ubicada: su tramo, el documento y el texto que va en el pedido."""

    label: str
    segment: object
    document: object
    text: str
    original: str = ""      # el texto del pliego antes de la circular, si una lo cambió
    source: object = None   # la `RequirementSource` que fija el texto vigente
    suppressed: bool = False
    truncated: bool = False


@dataclass
class Note:
    """Una remisión que no se resolvió y por qué."""

    reference: str
    reason: str
    detail: str = ""


@dataclass
class Subclauses:
    found: list = field(default_factory=list)
    notes: list = field(default_factory=list)

    def __bool__(self):
        return bool(self.found)

    def render(self):
        """El texto que va en el mensaje del pedido; vacío si no hay nada que mandar."""
        parts = []
        for item in self.found:
            head = f"Subcláusula {item.label} ({item.document.title})"
            if item.suppressed:
                body = (f"[Suprimida por {item.source.issued_on:%d/%m/%Y}]\n"
                        f"Texto original: {item.text}")
            elif item.original:
                body = f"{item.text}\nTexto original, antes de la circular: {item.original}"
            else:
                body = item.text
            if item.truncated:
                body += "\n[Texto recortado por largo]"
            parts.append(f"{head}\n{body}")
        return "\n\n".join(parts)


def references(text):
    """(etiquetas con número, remisiones sin número) que nombra el texto, sin repetir y en orden."""
    labels, relative = [], []
    for found in _REFERENCE.finditer(text or ""):
        if _EXTERNAL.match(text, found.end()):
            continue
        for number in _NUMBERS.findall(found.group("nums")):
            if number not in labels:
                labels.append(number)
    for found in _RELATIVE.finditer(text or ""):
        phrase = found.group(0).strip()
        if phrase.lower() not in (p.lower() for p in relative):
            relative.append(phrase)
    return labels, relative


def _label_matches(label, number):
    """`7.3` es la etiqueta «7.3.» o «7.3. Garantía», no «7.3.1.» ni «7.30.»."""
    return re.match(rf"\s*{re.escape(number)}\.?(?!\d|\.\d)", label or "") is not None


def _readings(procedure, quotes):
    """Una lectura por documento del pliego: la de las citas del requisito si el documento la
    tiene, y si no la última. Es la lectura vigente de cada documento base."""
    cited = {q.segment.reading.document_id: q.segment.reading for q in quotes}
    readings = []
    documents = tm.Document.objects.filter(procedure=procedure, kind__in=BASE_KINDS).order_by("pk")
    for document in documents:
        reading = cited.get(document.pk) or document.readings.order_by("-sequence").first()
        if reading is not None:
            readings.append(reading)
    return readings


def _current(segment, procedure):
    """(texto vigente, original, fuente, suprimido) del tramo: el último cambio de una circular
    por fecha, ya sea sobre una cita que lo tiene o sobre el tramo que reemplaza."""
    changes = tm.RequirementSource.objects.filter(
        requirement__version__procedure=procedure,
        effect__in=(tm.SourceEffect.MODIFICA, tm.SourceEffect.SUPRIME)).filter(
        Q(original_segment=segment)
        | Q(original_segment__isnull=True, quote__segment=segment)).order_by("issued_on", "pk")
    last = changes.last()
    if last is None:
        return segment.text, "", None, False
    if last.effect == tm.SourceEffect.SUPRIME:
        return segment.text, "", last, True
    return last.text, segment.text, last, False


def _clip(text, room):
    """`text` recortado a `room` caracteres sin partir una palabra (en el último espacio antes del
    tope); devuelve (texto, si se recortó)."""
    if len(text) <= room:
        return text, False
    if room <= 0:
        return "", True
    if not text[room].isspace():
        space = max(text.rfind(" ", 0, room), text.rfind("\n", 0, room))
        if space > 0:
            return text[:space].rstrip(), True
    return text[:room].rstrip(), True


def for_requirement(requirement, max_chars=None):
    """Los tramos a los que remite el requisito, con su texto vigente; `Subclauses` vacío si no
    remite a ninguno."""
    max_chars = max_chars or getattr(settings, "SECOND_PASS_SUBCLAUSE_CHARS_MAX", DEFAULT_MAX_CHARS)
    procedure = requirement.version.procedure
    quotes = list(requirement.quotes.select_related("segment__reading").order_by("order"))
    text = "\n".join(q.text for q in grounds.requirement_text(requirement, quotes=quotes).quotes)
    labels, relative = references(text)
    result = Subclauses()
    for phrase in relative:
        result.notes.append(Note(phrase, NO_NUMBER,
                                 "la referencia no trae número y no se resuelve por orden"))
    if not labels:
        return result
    segments = list(tm.Segment.objects.filter(
        reading__in=_readings(procedure, quotes)).select_related("reading__document")
        .order_by("reading__document_id", "order"))
    remaining = max_chars
    own = {q.segment_id for q in quotes}
    for number in labels:
        candidates = [s for s in segments if _label_matches(s.label, number)]
        if not candidates:
            result.notes.append(Note(number, NOT_FOUND, "ningún tramo del pliego tiene esa etiqueta"))
            continue
        if len(candidates) > 1:
            where = ", ".join(sorted({s.reading.document.title for s in candidates}))
            result.notes.append(Note(number, AMBIGUOUS,
                                     f"{len(candidates)} tramos con esa etiqueta ({where})"))
            continue
        segment = candidates[0]
        if segment.pk in own:   # el propio punto del requisito: no se trae a sí mismo
            continue
        text, original, source, suppressed = _current(segment, procedure)
        if remaining <= 0 or (result.found and remaining < MIN_ROOM):
            result.notes.append(Note(number, CAP, "se alcanzó el largo máximo del texto agregado"))
            continue
        text, cut = _clip(text, remaining)
        remaining -= len(text)
        if original:
            original, cut_original = _clip(original, remaining)
            remaining -= len(original)
            cut = cut or cut_original
        result.found.append(Found(label=segment.label.strip(), segment=segment,
                                  document=segment.reading.document, text=text, original=original,
                                  source=source, suppressed=suppressed, truncated=cut))
    return result
