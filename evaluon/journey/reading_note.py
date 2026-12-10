"""Qué se leyó y dónde, cuando un resultado no tiene cita de la oferta (plan 014, T-228; REQ-089;
P3, P6).

Un resultado sin texto de la oferta que lo respalde dice «Sin texto de la oferta que respalde una
conclusión»; sin más, la Comisión no sabe si el sistema leyó la oferta o no. La corrida guarda
cada pedido al modelo (`Step.documents`: documento y, si fue una ventana, sus páginas) y los
documentos analizados (`Run.documents`: título, páginas y páginas ilegibles). Este módulo arma, con
eso, una frase que dice qué documentos y páginas se leyeron para ese requisito; si la corrida no
guardó nada, lo dice. Solo lee lo registrado: no cambia ningún resultado ni su explicación.
"""

from collections import defaultdict
from dataclasses import dataclass, field

from evaluon.assessment.models import Doubt, Outcome, Purpose, Step

NOTHING = "No quedó registrado qué se leyó."


def _range_text(ranges):
    """`[(1, 2), (2, 3), (5, 5)]` -> «páginas 1 a 3 y 5»."""
    merged = []
    for first, last in sorted(ranges):
        if merged and first <= merged[-1][1] + 1:
            merged[-1][1] = max(merged[-1][1], last)
        else:
            merged.append([first, last])
    parts = [str(a) if a == b else f"{a} a {b}" for a, b in merged]
    plural = len(merged) > 1 or merged[0][0] != merged[0][1]
    return f"{'páginas' if plural else 'página'} {' y '.join(parts)}"


def _unread(documents):
    found = []
    for entry in documents:
        pages = entry.get("unread_pages") or []
        numbers = [p["page"] if isinstance(p, dict) else p for p in pages]
        if numbers:
            found.append(f"{'página' if len(numbers) == 1 else 'páginas'} "
                         f"{', '.join(str(n) for n in numbers)} de «{entry.get('title', '')}»")
    return found


def note_for(run, steps):
    """La frase de lo leído para un par. `run` es la corrida (con `documents`) y `steps` son los
    `documents` de cada pedido al modelo del par (lista de listas)."""
    record = {entry["document"]: entry for entry in (run.documents or [])
              if isinstance(entry, dict) and "document" in entry}
    read = defaultdict(list)
    for step in steps:
        for entry in step or []:
            if not isinstance(entry, dict) or "document" not in entry:
                continue  # la nota de relevancia del pedido no es un documento
            known = record.get(entry["document"], {})
            pages = entry.get("pages") or ([1, known["pages"]] if known.get("pages") else None)
            read[entry["document"]].append(tuple(pages) if pages else None)
    unread = _unread(record.values())
    tail = f" No se pudieron leer: {'; '.join(unread)}." if unread else ""
    if read:
        shown = []
        for document, ranges in read.items():
            title = record.get(document, {}).get("title", f"documento {document}")
            known = [r for r in ranges if r]
            where = f" ({_range_text(known)})" if known else ""
            shown.append(f"«{title}»{where}")
        return f"Se leyó: {'; '.join(shown)}.{tail}"
    if record:
        shown = []
        for entry in record.values():
            count = entry.get("pages")
            shown.append(f"«{entry.get('title', '')}»" + (f" ({count} página"
                                                         f"{'' if count == 1 else 's'})"
                                                         if count else ""))
        return ("La evaluación de la oferta analizó " + "; ".join(shown)
                + f"; no quedó registrado cuáles se leyeron para este requisito.{tail}")
    return NOTHING


def notes_for(results):
    """`{id del resultado: frase}` de los `results` dados (con su corrida cargada), con una sola
    consulta a los pedidos al modelo. Los resultados «falta la hoja de compliance» no llevan frase:
    no se resuelven leyendo la oferta, y decir qué se leyó no aporta."""
    results = [r for r in results
               if not (r.outcome == Outcome.NO_DETERMINADO and r.doubt == Doubt.EXTERNO)]
    if not results:
        return {}
    steps = steps_for(results)
    return {r.pk: note_for(r.run, steps.get((r.run_id, r.requirement_id), [])) for r in results}


@dataclass
class ReadDocuments:
    """Lo leído de un resultado como lista (la ficha de preguntas, feature 024): `items` son los
    documentos, cada uno con sus páginas si se conocen; `exact` dice si los pedidos al modelo
    registraron cuáles se leyeron para ese requisito (si no, son los documentos que analizó la
    evaluación de la oferta); `unread` son las partes que no se pudieron leer.

    Feature 026 (T-380, REQ-193): lo mismo por archivo, para decirlo con archivos: `files` son
    `(título, páginas)` («páginas 1 a 3», o vacío si no se conocen) y `gaps` son `(título, [páginas
    sin leer])`.

    Feature 027 (T-382, REQ-201): `gap_documents` es el id del archivo de cada `gaps` (en el mismo
    orden), para ofrecer el original de lo que no se pudo leer; `partial` son los títulos de los
    archivos de los que se leyeron solo algunas páginas (la ventana que se le mostró al modelo)."""

    items: list = field(default_factory=list)
    exact: bool = True
    unread: list = field(default_factory=list)
    files: list = field(default_factory=list)
    gaps: list = field(default_factory=list)
    gap_documents: list = field(default_factory=list)  # el id del archivo de cada uno de `gaps`
    partial: list = field(default_factory=list)  # títulos de los archivos leídos solo en parte


def _is_derived(result):
    """La corrida del resultado es una evaluación derivada (segunda lectura externa, REQ-243): lo dice su
    `parameters["derivada_de"]`, ya cargado con la corrida (sin consultas)."""
    parameters = getattr(result.run, "parameters", None)
    return isinstance(parameters, dict) and parameters.get("derivada_de") is not None


def steps_for(results):
    """`{(corrida, requisito): [documentos de cada pedido de lectura]}` de los `results` dados, con
    una sola consulta a los pedidos al modelo (en el orden en que se hicieron). Una evaluación derivada no
    tiene pedidos propios: se leen de su evaluación de origen (`inclination.origin_run_ids`, una consulta
    más por nivel, solo si hay alguna derivada) y se guardan bajo la clave de la corrida del resultado."""
    from evaluon.assessment.inclination import origin_run_ids

    steps = defaultdict(list)
    results = list(results)
    if not results:
        return steps
    derived = {r.run_id for r in results if _is_derived(r)}
    origins = origin_run_ids(derived) if derived else {}
    # id de la corrida que tiene los pedidos -> corridas de los resultados que los leen
    readers = defaultdict(set)
    for r in results:
        source = origins.get(r.run_id) if r.run_id in derived else r.run_id
        if source is not None:
            readers[source].add(r.run_id)
    for run_id, requirement_id, documents in (
            Step.objects.filter(run_id__in=set(readers),
                                requirement_id__in={r.requirement_id for r in results},
                                purpose=Purpose.GRUPO)
            .order_by("pk").values_list("run_id", "requirement_id", "documents")):
        for reader in readers[run_id]:
            steps[(reader, requirement_id)].append(documents)
    return steps


def lists_for(results, steps=None):
    """`{id del resultado: ReadDocuments}` de los `results` dados (con su corrida cargada): lo
    mismo que `notes_for`, pero como lista y no como frase. Una sola consulta a los pedidos al
    modelo (ninguna si se pasan ya traídos, `steps_for`); los resultados «falta la hoja de
    compliance» no figuran."""
    results = [r for r in results
               if not (r.outcome == Outcome.NO_DETERMINADO and r.doubt == Doubt.EXTERNO)]
    if not results:
        return {}
    if steps is None:
        steps = steps_for(results)
    return {r.pk: _list_for(r.run, steps.get((r.run_id, r.requirement_id), [])) for r in results}


def _list_for(run, steps):
    record = {entry["document"]: entry for entry in (run.documents or [])
              if isinstance(entry, dict) and "document" in entry}
    read = defaultdict(list)
    for step in steps:
        for entry in step or []:
            if not isinstance(entry, dict) or "document" not in entry:
                continue
            known = record.get(entry["document"], {})
            pages = entry.get("pages") or ([1, known["pages"]] if known.get("pages") else None)
            read[entry["document"]].append(tuple(pages) if pages else None)
    unread = _unread(record.values())
    gaps = _gaps(record.values())
    gap_documents = [entry["document"] for entry in record.values() if _numbers(entry)]
    missing = {entry["document"]: set(numbers) for entry in record.values()
               for numbers in [_numbers(entry)] if numbers}
    items, files, partial = [], [], []
    # Un archivo del que no se pudo leer ninguna página no cuenta como leído: va solo en lo que
    # quedó sin leer. Uno leído en parte dice qué páginas se leyeron (feature 026, REQ-193).
    if read:
        for document, ranges in read.items():
            entry = record.get(document, {})
            title = entry.get("title", f"documento {document}")
            known = [r for r in ranges if r]
            pages = {n for first, last in known for n in range(first, last + 1)}
            lost = missing.get(document, set())
            available = pages or _whole(entry)
            if lost and available and not available - lost:
                continue
            if lost and pages:
                where = _range_text(_runs(pages - lost))
            elif lost:
                where = _range_text(_runs(_whole(entry) - lost)) if _whole(entry) else ""
            else:
                where = _range_text(known) if known else ""
            items.append(f"«{title}»" + (f" ({where})" if where else ""))
            files.append((title, where))
            readable = _whole(entry) - lost
            if pages and readable and not readable <= pages:
                partial.append(title)
        return ReadDocuments(items=items, exact=True, unread=unread, files=files, gaps=gaps,
                             gap_documents=gap_documents, partial=partial)
    for entry in record.values():
        count = entry.get("pages")
        lost = missing.get(entry["document"], set())
        if lost and count and not _whole(entry) - lost:
            continue
        if lost and count:
            where = _range_text(_runs(_whole(entry) - lost))
        else:
            where = f"{count} página{'' if count == 1 else 's'}" if count else ""
        items.append(f"«{entry.get('title', '')}»" + (f" ({where})" if where else ""))
        files.append((entry.get("title", ""), where))
    return ReadDocuments(items=items, exact=False, unread=unread, files=files, gaps=gaps,
                         gap_documents=gap_documents)


def _numbers(entry):
    pages = entry.get("unread_pages") or []
    return [p["page"] if isinstance(p, dict) else p for p in pages]


def _whole(entry):
    """Todas las páginas del documento, si se conoce cuántas tiene."""
    count = entry.get("pages")
    return set(range(1, count + 1)) if isinstance(count, int) and count > 0 else set()


def _runs(pages):
    """`{1, 2, 3, 5}` -> `[(1, 3), (5, 5)]`."""
    runs = []
    for page in sorted(pages):
        if runs and page == runs[-1][1] + 1:
            runs[-1][1] = page
        else:
            runs.append([page, page])
    return [tuple(run) for run in runs]


def _gaps(documents):
    """`[(título, [páginas sin leer])]` de los documentos de la corrida que tienen alguna."""
    found = []
    for entry in documents:
        pages = entry.get("unread_pages") or []
        numbers = [p["page"] if isinstance(p, dict) else p for p in pages]
        if numbers:
            found.append((entry.get("title", ""), numbers))
    return found
