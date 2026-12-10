"""La evidencia de un punto «probable» o con evidencia en los dos sentidos, lista para decirla en la ficha
(spec 034, REQ-248, REQ-251; plan 034, pieza E; T-496).

`assessment/inclination.py` dice SI hay evidencia a favor o en contra (`Evidence`) y, para «cumple», el
archivo y la página de la primera cita. Acá se arma lo que la ficha muestra de eso: el archivo con su
nombre (no su número), la página, cuántas citas más hay, el fragmento literal que leyó el sistema (P3) y,
para «no cumple», la cita del grupo que lo concluyó. Todo sale de campos cerrados del paso de lectura
guardado (`Step.parsed.resultado`, `citas_ubicadas`) y de `Result.facts` / `Result.doubt`: nunca del texto
libre del modelo (ADR-0095). Solo lee; no escribe ni decide (P3).

Se calcula solo para los puntos que lo piden (un probable o uno con los dos sentidos), con a lo sumo dos
consultas por punto: los pasos de grupo y el recorte del texto de la lectura.
"""

from dataclasses import dataclass, field

from django.db.models.functions import Substr

from evaluon.assessment.inclination import origin_run_ids
from evaluon.assessment.models import Purpose, Step
from evaluon.offers.models import Document, Reading

CUMPLE = "cumple"
NO_CUMPLE = "no_cumple"
FRAGMENT_MAX = 600  # el fragmento literal que se muestra; el texto entero queda en la lectura


@dataclass(frozen=True)
class Found:
    """Un lugar de la oferta donde el sistema encontró evidencia."""

    title: str = ""
    page: object = None
    document_id: object = None
    fragment: str = ""   # el texto literal de la lectura, recortado a `FRAGMENT_MAX` (vacío si no se pudo leer)
    more: int = 0        # cuántas citas más tiene el mismo grupo de lectura

    @property
    def located(self):
        return bool(self.title)


@dataclass
class Reads:
    """Lo encontrado a favor (`cumple`) y en contra (`no_cumple`) de un punto, según los pasos guardados."""

    cumple: Found = field(default_factory=Found)
    no_cumple: Found = field(default_factory=Found)


def _int(value):
    try:
        return int(value) if not isinstance(value, bool) else None
    except (TypeError, ValueError):
        return None


def _title_of(document, titles):
    """El nombre del archivo: lo que dice la corrida, o el documento guardado; un texto que ya es un nombre
    (y no un número) se deja como está."""
    number = _int(document)
    if number is None:
        return str(document or "")
    if number in titles:
        return titles[number]
    found = Document.objects.filter(pk=number).values_list("title", flat=True).first()
    return found or ""


def _fragment(document, start, end, readings):
    """El recorte literal `[start:end]` del texto canónico de la lectura de `document` (la que usó la
    corrida, o la última). Vacío si no se puede."""
    number, start, end = _int(document), _int(start), _int(end)
    if number is None or start is None or end is None or end <= start:
        return ""
    reading = readings.get(number)
    rows = Reading.objects.filter(document_id=number)
    rows = rows.filter(pk=reading) if reading else rows.order_by("-sequence")
    text = (rows.annotate(piece=Substr("canonical_text", start + 1, min(end - start, FRAGMENT_MAX)))
            .values_list("piece", flat=True).first())
    return " ".join((text or "").split())


def _group_steps(result):
    """El último paso de cada grupo de lectura del punto, por grupo (campos cerrados del `parsed`)."""
    run_id = result.run_id
    if result.previous_id is not None:  # una evaluación derivada lee los pasos de su origen (T-483)
        run_id = origin_run_ids({run_id}).get(run_id)
        if run_id is None:
            return []
    rows = (Step.objects.filter(purpose=Purpose.GRUPO, run_id=run_id,
                                requirement_id=result.requirement_id)
            .order_by("id").values("group_index", "parsed"))
    last = {}
    for row in rows:
        last[row["group_index"] if row["group_index"] is not None else 0] = row["parsed"]
    return [(index, last[index] if isinstance(last[index], dict) else {}) for index in sorted(last)]


def _first_cite(parsed):
    located = [c for c in (parsed.get("citas_ubicadas") or []) if isinstance(c, dict)]
    return located, (located[0] if located else {})


def reads_of(result, evidence):
    """Los `Reads` de `result` (con su `inclination.Evidence`)."""
    run_documents = [d for d in (getattr(result.run, "documents", None) or []) if isinstance(d, dict)]
    titles = {_int(d.get("document")): str(d.get("title") or "") for d in run_documents
              if _int(d.get("document")) is not None and d.get("title")}
    readings = {_int(d.get("document")): _int(d.get("reading")) for d in run_documents
                if _int(d.get("document")) is not None and _int(d.get("reading")) is not None}
    reads = Reads()
    groups = _group_steps(result)

    def found_in(parsed):
        located, first = _first_cite(parsed)
        if not first:
            return Found()
        title = _title_of(first.get("documento"), titles)
        if not title:
            return Found()
        return Found(title=title, page=_int(first.get("pagina")), document_id=_int(first.get("documento")),
                     fragment=_fragment(first.get("documento"), first.get("inicio"), first.get("fin"),
                                        readings), more=len(located) - 1)

    if evidence is not None and evidence.for_cumple and evidence.cumple_group is not None:
        for index, parsed in groups:
            if index == evidence.cumple_group:
                reads.cumple = found_in(parsed)
                break
    if evidence is not None and evidence.for_no_cumple:
        for _index, parsed in groups:
            if parsed.get("resultado") == NO_CUMPLE:
                reads.no_cumple = found_in(parsed)
                if reads.no_cumple.located:
                    break
    return reads
