"""Tema s5_rigen: normas que rigen al procedimiento y cuáles faltan cargar (REQ-095, REQ-097; plan
014, T-215), en la sección «normativas».

Según la fecha de autorización, `applicable_regimes` (de la 001, sin tocarla) dice qué régimen
rige. Junto a él se listan el marco nacional, las modificatorias registradas sin cargar y las
normas que cita el pliego en su encuadre legal. Cada norma lleva por qué rige, su estado, de dónde
vino y su acción; la que falta cargar lleva «Subir archivo» (el ancla de subida es la de T-214).
Si el sistema no tiene cargada ninguna norma del régimen aplicable a la fecha, la norma que la
fecha fija sale de la regla del ADR-0006 (Disp. 247/2022 desde el 2 de enero de 2023; antes, la
297/03). Solo lee; no decide nada (P3). Las fechas se muestran en hora local.
"""

import re
from dataclasses import dataclass
from datetime import date

from django.db.models import Prefetch, Q
from django.urls import reverse
from django.utils import timezone

from evaluon.journey import memo
from evaluon.journey.sections.base import Missing, TemaStatus
from evaluon.journey.tablero import charts
from evaluon.journey.tablero.tiles import Tile
from evaluon.norms.models import (
    BODY_PART,
    Category,
    Document,
    Norm,
    PendingAmendment,
    Reading,
    ReadingStatus,
)
from evaluon.portal.models import PortalProcedureData
from evaluon.queries.services import applicable_regimes

KEY = "s5_rigen"
SECTION = "normativas"
PARTIAL = "journey/temas/s5_rigen.html"
urlpatterns = []

# Primer día bajo la Disp. 247/2022 (ADR-0006, corrección del 2026-10-03).
NEW_REGIME_FROM = date(2023, 1, 2)
# (número, año, nombre) de las normas que el sistema espera tener cargadas.
NEW_REGIME = ("247", 2022, "Disp. AFIP 247/2022")
OLD_REGIME = ("297", 2003, "Disp. AFIP 297/03")
NATIONAL_FRAMEWORK = (("1023", 2001, "Decreto 1023/2001"), ("1030", 2016, "Decreto 1030/2016"))

LOADED, UNVALIDATED, MISSING, NOT_APPLICABLE = "validada", "sin_validar", "falta", "no_aplica"
STATES = {
    LOADED: ("cumple", "Validada"),
    UNVALIDATED: ("nodet", "Cargada, sin validar"),
    MISSING: ("nocumple", "Falta cargar"),
}

# «Decreto 1023/2001», «Decreto Delegado N° 1023/01», «Disp. AFIP N° 247/22», «Disposición N° 247/2022
# (AFIP)», «Resolución General N° 4000/2017», «Ley N° 24.156» (la ley puede ir sin año).
_CITED = re.compile(
    r"\b(Ley|Decreto(?:\s+Delegado|\s+de\s+Necesidad\s+y\s+Urgencia)?|Disposici[oó]n|Disp\.|"
    r"Resoluci[oó]n(?:\s+General|\s+Conjunta)?|Res\.(?:\s+Gral\.)?)"
    r"(?:\s+(?:AFIP|ARCA))?(?:\s+(?:N\.?\s?[º°o]\.?|n[º°]|Nro\.?))?"
    r"\s*(\d[\d.]*\d|\d)(?:\s*/\s*(\d{2,4}))?(?!\d)", re.I)
KINDS = (("ley", "Ley", "ley"), ("decreto", "Decreto", "decreto"),
         ("disp", "Disposición", "disposicion"), ("resol", "Resolución", "resolucion"),
         ("res.", "Resolución", "resolucion"))
TYPE_NAMES = {"ley": "Ley", "decreto": "Decreto", "disposicion": "Disposición",
              "resolucion": "Resolución", "decision": "Decisión"}
# Los organismos se guardan en minúscula y sin tildes (la carga los normaliza); acá se escriben
# como se leen. Lo que no está en la lista se muestra con mayúsculas iniciales.
ISSUER_NAMES = {
    "administracion federal de ingresos publicos": "Administración Federal de Ingresos Públicos",
    "agencia de recaudacion y control aduanero": "Agencia de Recaudación y Control Aduanero",
    "poder ejecutivo nacional": "Poder Ejecutivo Nacional",
    "jefatura de gabinete de ministros": "Jefatura de Gabinete de Ministros",
    "ministerio de economia": "Ministerio de Economía",
    "congreso de la nacion": "Congreso de la Nación",
    "oficina nacional de contrataciones": "Oficina Nacional de Contrataciones",
    "secretaria de hacienda": "Secretaría de Hacienda",
}
SMALL_WORDS = {"de", "del", "la", "las", "los", "el", "y", "e"}


@dataclass(frozen=True)
class Row:
    name: str
    why: str
    state: str
    source: str = ""
    version: str = ""
    original_url: str = ""
    validate_url: str = ""
    upload_url: str = ""
    amendment: bool = False


def upload_url(procedure):
    """El ancla de subida de normas (T-214), dentro de la pestaña."""
    return reverse("expedientes:normativas", args=[procedure.pk]) + "#s5-subir"


def _day(value):
    return f"{timezone.localtime(value):%d/%m/%Y}"


def _plain_number(value):
    return value.replace(".", "").lstrip("0")


def _full_year(value):
    year = int(value)
    if year < 100:
        year += 2000 if year <= 30 else 1900
    return year


class _Index:
    """Las normas que la tabla puede necesitar, traídas de una vez con sus documentos en uso y
    sus lecturas (tres consultas en total, no una por norma)."""

    def __init__(self, applicable_ids, cited):
        numbers = {r[0] for r in (NEW_REGIME, OLD_REGIME) + NATIONAL_FRAMEWORK}
        numbers |= {c.number for c in cited}
        readings = Reading.objects.exclude(status=ReadingStatus.SUPERSEDED).order_by("-sequence")
        documents = Document.objects.filter(in_use=True).prefetch_related(
            Prefetch("readings", queryset=readings))
        self.norms = list(
            Norm.objects.filter(Q(pk__in=applicable_ids) | Q(number__in=numbers)
                                | Q(category=Category.MARCO_NACIONAL))
            .prefetch_related(Prefetch("documents", queryset=documents)).order_by("pk"))

    def by_pk(self, pk):
        return next(n for n in self.norms if n.pk == pk)

    def marco(self):
        return [n for n in self.norms if n.category == Category.MARCO_NACIONAL]

    def find(self, number, year, norm_type=None):
        """La norma cargada con ese número y año, si hay (el organismo no se exige). Sin año
        (solo las leyes), se busca por tipo y número."""
        for norm in self.norms:
            if norm.number != number:
                continue
            if year is not None and norm.year != year:
                continue
            if year is None and norm_type and norm.norm_type != norm_type:
                continue
            return norm
        return None


def _type_name(norm_type):
    return TYPE_NAMES.get(norm_type.lower(), norm_type.capitalize())


def issuer_name(issuer):
    """El organismo como se lee: con tildes y mayúsculas si es uno conocido; una sigla, en
    mayúsculas; el resto, con mayúscula inicial en cada palabra. Si ya trae mayúsculas, se deja."""
    text = " ".join(issuer.split())
    if not text or any(c.isupper() for c in text):
        return text
    if text in ISSUER_NAMES:
        return ISSUER_NAMES[text]
    if " " not in text and len(text) <= 6:
        return text.upper()
    return " ".join(w if i and w in SMALL_WORDS else w.capitalize()
                    for i, w in enumerate(text.split()))


def amendment_name(entry):
    """«Disposición 393/2005 (Administración Federal de Ingresos Públicos)» de una modificatoria
    (la carga la guarda en minúscula y sin tildes): la misma escritura en toda la pestaña."""
    return (f"{_type_name(entry.norm_type)} {entry.number}/{entry.year} "
            f"({issuer_name(entry.issuer)})")


def _norm_info(norm):
    """Estado, origen y versión de una norma cargada, desde sus documentos en uso y su última
    lectura. Sin documento en uso o con alguna lectura sin validar, queda sin validar."""
    documents = sorted(norm.documents.all(), key=lambda d: (d.part, d.pk))
    state, validated_at, loaded_at, url, pending_reading = LOADED, None, None, "", None
    for document in documents:
        reading = next(iter(document.readings.all()), None)
        if reading is None or reading.status != ReadingStatus.VALIDATED:
            state = UNVALIDATED
            pending_reading = pending_reading or reading
        elif reading.validated_at and (validated_at is None or reading.validated_at > validated_at):
            validated_at = reading.validated_at
        if document.part == BODY_PART or not url:
            url = reverse("norms:original", args=[document.pk])
        if loaded_at is None or document.loaded_at > loaded_at:
            loaded_at = document.loaded_at
    if not documents:
        state = UNVALIDATED
    if state == LOADED and validated_at:
        source = f"Archivo · validada {_day(validated_at)}"
    elif loaded_at:
        source = f"Archivo · subido {_day(loaded_at)}"
    else:
        source = "Archivo"
    versions = sorted({d.version_number for d in documents if d.version_number})
    version = f"versión {versions[-1]}" if versions else ""
    validate = f"?lectura={pending_reading.pk}#s5-lectura" if pending_reading else ""
    return state, source, version, url, validate


def _row(norm, name, why, procedure=None):
    state, source, version, url, validate = _norm_info(norm)
    if validate and procedure is not None:
        validate = reverse("expedientes:normativas", args=[procedure.pk]) + validate
    return Row(name=name or norm.citation, why=why, state=state, source=source,
               version=version, original_url=url, validate_url=validate)


def _missing_row(name, why, procedure):
    return Row(name=name, why=why, state=MISSING, upload_url=upload_url(procedure))


def _expected_regime(authorization_date):
    return NEW_REGIME if authorization_date >= NEW_REGIME_FROM else OLD_REGIME


def _regime_rows(procedure, shown, governs, idx, applicable):
    """Las normas del régimen: el que rige a la fecha y, marcado, el que no aplica."""
    day = procedure.authorization_date
    when = f"{day:%d/%m/%Y}"
    norms = {pk: idx.by_pk(pk) for pk in applicable}
    rows = []
    if applicable:
        for pk in applicable:
            shown.add(pk)
            governs.add(pk)
            rows.append(_row(norms[pk], None, f"Autorizado el {when}, bajo su vigencia",
                             procedure))
        applies = {(n.number, n.year) for n in norms.values()}
    else:
        number, year, name = _expected_regime(day)
        why = (f"Autorizado el {when}, bajo su vigencia" if number == NEW_REGIME[0]
               else f"Autorizado el {when}, antes de la entrada en vigencia de la 247/2022")
        norm = idx.find(number, year)
        if norm is None:
            rows.append(_missing_row(name, why, procedure))
        else:
            shown.add(norm.pk)
            governs.add(norm.pk)
            rows.append(_row(norm, name, why, procedure))
        applies = {(number, year)}
    other = next((r for r in (NEW_REGIME, OLD_REGIME) if (r[0], r[1]) not in applies), None)
    if other is not None:
        norm = idx.find(other[0], other[1])
        if norm:
            shown.add(norm.pk)
        reason = ("No aplica: rige solo para autorizaciones anteriores a la 247/2022"
                  if other is OLD_REGIME else
                  "No aplica: rige solo para autorizaciones desde la 247/2022")
        rows.append(Row(name=norm.citation if norm else other[2], why=reason,
                        state=NOT_APPLICABLE))
    return rows


def _framework_rows(procedure, shown, governs, cited, idx):
    """El marco nacional; si además lo cita el pliego, una sola fila que lo dice."""
    cited_ids = {(c.number, c.year) for c in cited}
    rows = []

    def why(number, year):
        if (number, year) in cited_ids:
            return "Marco nacional · citado por el pliego"
        return "Marco nacional de contrataciones"

    for number, year, name in NATIONAL_FRAMEWORK:
        norm = idx.find(number, year)
        if norm is None:
            rows.append(_missing_row(name, why(number, year), procedure))
        else:
            shown.add(norm.pk)
            governs.add(norm.pk)
            rows.append(_row(norm, name, why(number, year), procedure))
    for norm in [n for n in idx.marco() if n.pk not in shown]:
        shown.add(norm.pk)
        governs.add(norm.pk)
        rows.append(_row(norm, None, why(norm.number, norm.year), procedure))
    return rows


def _amendment_rows(procedure, governs):
    """Las modificatorias registradas y sin cargar, solo de las normas que rigen."""
    entries = (PendingAmendment.objects.filter(loaded_norm__isnull=True, target_norm__in=governs)
               .select_related("target_norm").order_by("pk"))
    return [Row(name=amendment_name(e),
                why=f"Modifica a {e.target_norm.citation}", state=MISSING,
                source=f"Registrada {_day(e.registered_at)}", upload_url=upload_url(procedure),
                amendment=True)
            for e in entries]


def regime_not_applying(procedure):
    """Las normas del régimen general que no aplica a la fecha de autorización: la otra de la
    247/2022 y la 297/03, la que la tabla marca «No aplica» (misma regla que `_regime_rows`)."""
    applicable = [r["norm"] for r in applicable_regimes(procedure.authorization_date)]
    if applicable:
        applies = {(n.number, n.year) for n in Norm.objects.filter(pk__in=applicable)}
    else:
        number, year, _ = _expected_regime(procedure.authorization_date)
        applies = {(number, year)}
    other = next((r for r in (NEW_REGIME, OLD_REGIME) if (r[0], r[1]) not in applies), None)
    if other is None:
        return []
    return list(Norm.objects.filter(number=other[0], year=other[1]).exclude(pk__in=applicable))


def amendments_split(procedure):
    """Las modificatorias registradas y sin cargar, en dos listas: `(faltan, no hacen falta)`.
    No hacen falta las de la norma del régimen que no aplica al procedimiento (N-1 de la revisión
    C); toda otra sigue faltando: no se oculta lo que no se sabe que sobra."""
    def compute():
        skip = {n.pk for n in regime_not_applying(procedure)}
        pending = (PendingAmendment.objects.filter(loaded_norm__isnull=True)
                   .select_related("target_norm").order_by("pk"))
        needed, not_needed = [], []
        for entry in pending:
            (not_needed if entry.target_norm_id in skip else needed).append(entry)
        return needed, not_needed
    return memo.once((KEY, "split", procedure.pk), compute)


def not_needed_by_norm(entries):
    """`[{"norm": cita de la norma alcanzada, "count": cuántas}]`, en el orden de aparición."""
    counts = {}
    for entry in entries:
        name = entry.target_norm.citation or entry.target_norm.title
        counts[name] = counts.get(name, 0) + 1
    return [{"norm": name, "count": count} for name, count in counts.items()]


@dataclass(frozen=True)
class Cited:
    kind: str       # «Decreto», «Ley»…
    norm_type: str  # el de `norms_norm`: «decreto», «ley»…
    number: str     # sin puntos ni ceros a la izquierda
    year: int | None
    text: str       # cómo se muestra: «Decreto 1023/2001»


def _legal_text(procedure):
    """El encuadre legal que el Portal da para el pliego, o texto vacío si no lo hay."""
    def compute():
        data = PortalProcedureData.objects.filter(procedure=procedure).first()
        return data.legal_framework if data else ""
    return memo.once((KEY, "legal", procedure.pk), compute)


def _cited(procedure):
    """Las normas que cita el encuadre legal del pliego. Solo lo que se reconoce: número y año
    (dos o cuatro cifras); sin año, solo las leyes."""
    text = _legal_text(procedure)
    found, seen = [], set()
    for match in _CITED.finditer(text):
        raw = match.group(1).lower()
        kind, norm_type = next((k, t) for prefix, k, t in KINDS if raw.startswith(prefix))
        number = _plain_number(match.group(2))
        year = _full_year(match.group(3)) if match.group(3) else None
        if (year is None and norm_type != "ley") or not number:
            continue
        if (norm_type, number, year) in seen:
            continue
        seen.add((norm_type, number, year))
        shown_number = match.group(2) if year is None else number
        name = f"{kind} {shown_number}" + (f"/{year}" if year else "")
        found.append(Cited(kind, norm_type, number, year, name))
    return found


def _cited_rows(procedure, shown, cited, idx):
    rows = []
    why = "La cita el pliego (encuadre legal)"
    for c in cited:
        norm = idx.find(c.number, c.year, c.norm_type)
        if norm is not None and norm.pk in shown:
            continue
        if norm is None:
            if any(n == c.number and y == c.year for n, y, _ in _EXPECTED):
                continue  # ya figura como faltante del régimen o del marco
            rows.append(_missing_row(c.text, why, procedure))
        else:
            shown.add(norm.pk)
            rows.append(_row(norm, None, why, procedure))
    return rows


_EXPECTED = (NEW_REGIME, OLD_REGIME) + NATIONAL_FRAMEWORK


def rows(procedure):
    """Las filas de la tabla, calculadas una vez por carga (`memo.once`)."""
    return memo.once((KEY, procedure.pk), lambda: _build_rows(procedure))


def _regimes(procedure):
    """Los regímenes que rigen a la fecha de autorización (`applicable_regimes`, de la 001)."""
    return memo.once((KEY, "regimes", procedure.pk),
                     lambda: applicable_regimes(procedure.authorization_date))


def _build_rows(procedure):
    shown, governs = set(), set()
    cited = _cited(procedure)
    applicable = [r["norm"] for r in _regimes(procedure)]
    idx = _Index(applicable, cited)
    result = _regime_rows(procedure, shown, governs, idx, applicable)
    result += _framework_rows(procedure, shown, governs, cited, idx)
    result += _amendment_rows(procedure, governs)
    result += _cited_rows(procedure, shown, cited, idx)
    return result


def status(user, procedure):
    """Lo que falta cargar, con «Subir archivo». No suma pendientes: validar una lectura es de
    la carga de normas (T-214)."""
    url = upload_url(procedure)
    missing = tuple(Missing(f"Falta cargar {r.name}", url, "Subir archivo")
                    for r in rows(procedure) if r.state == MISSING and not r.amendment)
    source = (f"Normas que rigen: calculadas desde la fecha de autorización, "
              f"{procedure.authorization_date:%d/%m/%Y}.")
    return TemaStatus(missing=missing, sources=(source,))


def citations(procedure):
    """Las normas que cita el pliego y cuáles están cargadas: `{"text", "total", "loaded",
    "items": [(cómo se nombra, está cargada)]}`. Cuenta normas, no menciones en el texto (plan
    017, D). `total` es 0 si no hay encuadre legal o si no se reconoce ninguna norma en él."""
    def compute():
        text = _legal_text(procedure)
        cited = _cited(procedure)
        idx = _Index([], cited) if cited else None
        items = [(c.text, idx.find(c.number, c.year, c.norm_type) is not None) for c in cited]
        return {"text": bool(text.strip()), "total": len(items),
                "loaded": sum(1 for _, there in items if there), "items": items}
    return memo.once((KEY, "citations", procedure.pk), compute)


def context(user, procedure, request):
    listed = rows(procedure)
    return {
        "pid": procedure.pk,
        "citations": citations(procedure),
        "regimes": [r["name"] for r in _regimes(procedure)],
        "not_needed": not_needed_by_norm(amendments_split(procedure)[1]),
        "date": f"{procedure.authorization_date:%d/%m/%Y}",
        "rows": [{"row": r, "icon": STATES.get(r.state, ("", ""))[0],
                  "state_name": STATES.get(r.state, ("", ""))[1]} for r in listed],
        "loaded": sum(1 for r in listed if r.state in (LOADED, UNVALIDATED)),
        "unvalidated": sum(1 for r in listed if r.state == UNVALIDATED),
        "missing": sum(1 for r in listed if r.state == MISSING),
        # Todas las del sistema, para no confundirlas con las que rigen este procedimiento (T-513).
        "total": Norm.objects.count(),
        "upload_url": upload_url(procedure),
    }


# --- Mosaicos del tablero (plan 017, T-329) ---------------------------------------------------


def _short_regime(name):
    """«Disposición AFIP 247/2022» -> «247/2022» (cabe en la cifra grande); sin número, el nombre."""
    found = re.findall(r"\d[\d.]*/\d{2,4}", name)
    return found[-1] if found else name


def _rigen_tile(ctx):
    counted = [item["row"] for item in ctx["rows"] if item["row"].state != NOT_APPLICABLE]
    validated = sum(1 for r in counted if r.state == LOADED)
    pieces = ["validadas"]
    if ctx["unvalidated"]:
        pieces.append(f"{ctx['unvalidated']} sin validar")
    if ctx["missing"]:
        pieces.append(f"{ctx['missing']} {'falta' if ctx['missing'] == 1 else 'faltan'}")
    return Tile(key="rigen", title="Normas que rigen", detail="d-s5-rigen",
                big=str(validated) if ctx["loaded"] else None, unit=f"de {len(counted)}",
                sub=" · ".join(pieces), missing="Falta cargar las normas")


def _citas_tile(ctx):
    cited = ctx["citations"]
    if not cited["total"]:
        why = ("No se reconoció ninguna norma citada" if cited["text"]
               else "Falta el encuadre legal del pliego")
        return Tile(key="citas", title="Citas del pliego", detail="d-s5-rigen", width=2,
                    missing=why)
    shown = cited["items"][:5]
    chart = charts.Bars(uid="s5-citas", title="Normas citadas por el pliego", maximum=1, rows=[
        charts.BarRow(label=text, value=1 if there else 0, text="Cargada" if there else "Falta",
                      tone="ink" if there else "nd") for text, there in shown])
    more = cited["total"] - len(shown)
    sub = f"{cited['loaded']} {'cargada' if cited['loaded'] == 1 else 'cargadas'} en el sistema"
    if more > 0:
        sub += f" · se muestran {len(shown)} de {cited['total']}"
    return Tile(key="citas", title="Citas del pliego", detail="d-s5-rigen", width=2,
                big=str(cited["total"]), unit="citadas" if cited["total"] != 1 else "citada",
                sub=sub, chart=chart)


def _regimen_tile(procedure, ctx):
    names = ctx["regimes"]
    when = f"{procedure.authorization_date:%d/%m/%Y}"
    if not names:
        return Tile(key="regimen", title="Régimen que rige", detail="d-s5-rigen",
                    missing=f"Falta cargar la {_expected_regime(procedure.authorization_date)[2]}")
    not_applying = [item["row"].name for item in ctx["rows"]
                    if item["row"].state == NOT_APPLICABLE and not item["row"].amendment]
    sub = f"{' y '.join(names)}, por la autorización del {when}."
    if not_applying:
        sub += f" La {not_applying[0]} no aplica."
    return Tile(key="regimen", title="Régimen que rige", detail="d-s5-rigen",
                width=2 if len(names) > 1 else 1,
                big=" y ".join(_short_regime(n) for n in names), sub=sub)


def tiles(user, procedure, ctx):
    """Normas que rigen, Citas del pliego y Régimen que rige. Los tres abren el parcial del tema
    (`d-s5-rigen`). Sin normas cargadas dicen «Falta …» y no traen cifra (REQ-141)."""
    if procedure is None or ctx is None:
        return []
    return [_rigen_tile(ctx), _citas_tile(ctx), _regimen_tile(procedure, ctx)]
