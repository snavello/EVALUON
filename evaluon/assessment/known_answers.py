"""Medición contra las respuestas conocidas por cláusula y por oferente (REQ-212; plan 028,
«REQ-212 · Respuestas conocidas por cláusula y oferente»; ADR-0085; T-384).

El archivo de respuestas lo arma la Comisión fuera del repositorio (trae texto de ofertas y no
se sube, P4). Esta herramienta usa solo:

- `oferentes[].id` y `oferentes[].total_ofertado`;
- de cada `respuestas[]`: `oferente`, `clausula`, `ancla` y `resultado` (`cumple`, `no_cumple`,
  `no_aplica` o `no_se_encontro_documento`, los mismos que `evaluation.load_commission_cells`).

Ignora las demás claves (la numeración de la oferta y de la fila de origen, la nota, la acción) y la
lista `excluidas`: de esa última solo informa cuántas trae.

**Cómo se ubica una respuesta** (nunca por número de fila ni de oferta; lo que no se ubica no se
adivina, se informa con su motivo y no se mide):

1. La oferta es la del procedimiento cuyo total del Portal (`PortalOfferData.total`) es igual al
   `total_ofertado` del oferente. Ninguna: `oferta_sin_coincidencia`; más de una, o un total
   repetido entre dos oferentes del archivo: `oferta_ambigua`.
2. El requisito es el de la última matriz validada que tiene una cita propia cuyo tramo del pliego
   está en la cláusula (`Segment.key` igual a `clausula` o dentro de ella, `review.in_group`) y
   cuyo texto coincide con el `ancla`. Sin ninguna cita en esa cláusula: `clausula_inexistente`;
   con citas pero sin coincidencia de ancla: `ancla_sin_coincidencia`; coincide con más de un
   requisito (una cláusula partida en varias condiciones): `ambigua`.
3. Dos respuestas que caen en la misma celda (oferta y requisito): la primera vale; la otra queda
   `celda_repetida`.

**Regla de coincidencia del ancla.** El ancla es el comienzo de la cita del pliego de la fila de
origen: puede ser más larga o más corta que la cita del requisito que se mide. Las dos se
normalizan (sin acentos ni mayúsculas, espacios colapsados) y coinciden si una CONTIENE a la otra,
en cualquiera de los dos sentidos (la cita puede traer adelante su número o su título), siempre que
la más corta tenga al menos 20 caracteres; por debajo, no ubica (`ancla_corta`).

**Sin evaluar** (`--sin-evaluar`): no pide ninguna evaluación ni usa el modelo; toma la última
evaluación guardada de cada oferta (la de mayor número, que debe ser de la matriz validada vigente)
y mide igual. Lo deja dicho en el informe y en `parametros.json`.

**Cómo se mide.** Con las respuestas ubicadas evalúa con `evaluation.run_evaluation`, arma las
celdas con `evaluation.observed_cells`, compara con `evaluation.cell_accuracy` y escribe la corrida
(en `--corridas`, fuera del repositorio). Cifras (plan 028, «Medición», umbrales 1, 2, 3 y 5):

1. «No determinado» sobre las respuestas que no esperan el informe técnico ni una consulta
   externa; al lado, la misma cuenta sobre todos los puntos del procedimiento.
2. Erradas: la propuesta es otra que la respuesta conocida y no es «no determinado».
3. «No aplica» donde la respuesta conocida es «cumple» o «no cumple»; «Cumple» por ausencia
   (`facts.regla = cumple_por_ausencia`) donde la respuesta conocida no es «cumple».
4. (Umbral 4, lo lee el Coordinador.) Con `--contra`, los «Cumple» y «No aplica» que no estaban en
   la corrida indicada, con su explicación y sus citas, en `nuevos-contra.md`.
5. Citas de la oferta cuyo texto no es el recorte de su lectura
   (`reading.canonical_text[char_start:char_end]`).

El informe que sale por pantalla y `resumen.md` no traen texto de las ofertas; `celdas.jsonl` y
`nuevos-contra.md` sí (explicaciones y citas), y quedan en la carpeta de la corrida, fuera del
repositorio.
"""

import hashlib
import json
import time
import types
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path

import yaml
from django.core.serializers.json import DjangoJSONEncoder
from django.utils import timezone

from evaluon.accounts.models import CommissionRole
from evaluon.accounts.permissions import require_commission_role
from evaluon.assessment import absence, imposed, not_applicable
from evaluon.assessment import evaluation as ev
from evaluon.assessment import models as am
from evaluon.assessment.services import evaluate as evaluate_service
from evaluon.audit.models import Channel
from evaluon.portal.models import PortalOfferData
from evaluon.tenders import models as m
from evaluon.tenders.services import review
from evaluon.tenders.services.validation import latest_validated

OPERATION = "evaluon.assessment.known_answers.measure"
RESULT_FILES = ("parametros.json", "celdas.jsonl", "resumen.md")
CONTRA_FILE = "nuevos-contra.md"
CELLS_FILE = "celdas.jsonl"

# Umbrales del plan 028, escritos antes de medir.
UNDETERMINED_MAXIMUM = 0.25     # umbral 1
WRONG_MAXIMUM = 0               # umbral 2
NOT_LITERAL_MAXIMUM = 0         # umbral 5

# Motivos por los que una respuesta no se ubica.
UNKNOWN_BIDDER = "oferente_no_declarado"
NO_TOTAL = "oferente_sin_total_valido"
NO_OFFER = "oferta_sin_coincidencia"
MANY_OFFERS = "oferta_ambigua"
NO_CLAUSE = "clausula_inexistente"
NO_ANCHOR = "ancla_sin_coincidencia"
AMBIGUOUS = "ambigua"
SHORT_ANCHOR = "ancla_corta"
REPEATED = "celda_repetida"
MOTIVES = (UNKNOWN_BIDDER, NO_TOTAL, NO_OFFER, MANY_OFFERS, NO_CLAUSE, NO_ANCHOR, AMBIGUOUS,
           SHORT_ANCHOR, REPEATED)




# --- Lectura del archivo ----------------------------------------------------------------------


@dataclass(frozen=True)
class Answer:
    bidder: str
    clause: str
    anchor: str
    result: str          # clave del sistema (`am.Outcome` o `not_applicable.KEY`)
    result_name: str     # como lo escribe el archivo


@dataclass
class KnownAnswers:
    path: Path
    sha256: str
    case: str
    procedure: str
    totals: dict         # id del oferente -> `Decimal`, o `None` si no es un número
    answers: list
    excluded: int


def _text(entry, name, where):
    value = entry.get(name) if isinstance(entry, dict) else None
    if not isinstance(value, str) or not value.strip():
        raise ev.ExpectedError(f"{where}: falta `{name}`")
    return value.strip()


def load(path):
    """Lee el archivo de respuestas conocidas. Lanza `ExpectedError` si no tiene la forma
    esperada. De cada respuesta toma solo `oferente`, `clausula`, `ancla` y `resultado`."""
    path = Path(path)
    try:
        raw = path.read_bytes()
        data = yaml.safe_load(raw.decode("utf-8"))
    except OSError as error:
        raise ev.ExpectedError(
            f"no se puede leer el archivo de respuestas: {error.__class__.__name__}") from None
    except (yaml.YAMLError, UnicodeDecodeError) as error:
        raise ev.ExpectedError("el archivo de respuestas no se puede leer como YAML "
                               f"({error.__class__.__name__})") from None
    if (not isinstance(data, dict) or not isinstance(data.get("oferentes"), list)
            or not isinstance(data.get("respuestas"), list) or not data["respuestas"]):
        raise ev.ExpectedError("el archivo de respuestas no trae `oferentes` y `respuestas`")
    totals = {}
    for number, entry in enumerate(data["oferentes"], start=1):
        ident = str(entry.get("id") or "").strip() if isinstance(entry, dict) else ""
        if not ident:
            raise ev.ExpectedError(f"oferente {number}: falta `id`")
        if ident in totals:
            raise ev.ExpectedError(f"oferente «{ident}» repetido")
        try:
            raw_total = entry.get("total_ofertado")
            if isinstance(raw_total, (list, dict, bool)) or raw_total is None:
                raise InvalidOperation
            totals[ident] = Decimal(str(raw_total).strip())
            if not totals[ident].is_finite():
                raise InvalidOperation
        except InvalidOperation:
            raise ev.ExpectedError(f"oferente «{ident}»: `total_ofertado` no es un número "
                                   "válido") from None
    answers = []
    for number, entry in enumerate(data["respuestas"], start=1):
        where = f"respuesta {number}"
        name = entry.get("resultado") if isinstance(entry, dict) else None
        if not isinstance(name, str) or name not in ev.COMMISSION_RESULTS \
                or name == "no_determinado":
            raise ev.ExpectedError(f"{where}: `resultado` es cumple, no_cumple, no_aplica o "
                                   "no_se_encontro_documento")
        answers.append(Answer(
            bidder=_text(entry, "oferente", where), clause=_text(entry, "clausula", where),
            anchor=_text(entry, "ancla", where), result=ev.COMMISSION_RESULTS[name],
            result_name=name))
    excluded = data.get("excluidas")
    return KnownAnswers(
        path=path, sha256=hashlib.sha256(raw).hexdigest(), case=str(data.get("caso") or ""),
        procedure=str(data.get("procedimiento") or ""), totals=totals, answers=answers,
        excluded=len(excluded) if isinstance(excluded, list) else 0)


# --- Ubicación --------------------------------------------------------------------------------


def normalize(text):
    """Sin acentos ni mayúsculas, con los espacios colapsados."""
    plain = unicodedata.normalize("NFKD", str(text or ""))
    plain = "".join(c for c in plain if not unicodedata.combining(c))
    return " ".join(plain.casefold().split())


MIN_ANCHOR = 20     # largo mínimo, normalizado, de la más corta de las dos (ancla o cita)


def anchors_match(anchor, quote):
    """La regla de coincidencia del ancla con la cita de un requisito (ver el módulo): una contiene a
    la otra, en cualquiera de los dos sentidos (la cita puede traer adelante su número o su título),
    y la más corta de las dos tiene al menos `MIN_ANCHOR` caracteres normalizados."""
    a, q = normalize(anchor), normalize(quote)
    if min(len(a), len(q)) < MIN_ANCHOR:
        return False
    return a in q or q in a


@dataclass
class Located:
    answer: Answer
    offer: object
    requirement: object


@dataclass
class Unlocated:
    answer: Answer
    motive: str


@dataclass
class Location:
    located: list = field(default_factory=list)
    unlocated: list = field(default_factory=list)

    def motives(self):
        return Counter(u.motive for u in self.unlocated)


def _offers_by_total(procedure):
    by_total = {}
    for data in PortalOfferData.objects.filter(offer__procedure=procedure).select_related("offer"):
        if data.total is not None:
            by_total.setdefault(data.total, []).append(data.offer)
    return by_total


def candidates_of(version):
    """`[(requisito, [(clave del tramo, texto de la cita)])]` con las citas propias de cada
    requisito (las comunes a todos los renglones no son de un requisito)."""
    own = ("", m.QuoteScope.PROPIA, m.QuoteScope.REPETIDA)
    return [(requirement, [(q.segment.key, q.text) for q in requirement.quotes.all()
                           if q.scope in own])
            for requirement in version.requirements.prefetch_related("quotes__segment")
            .order_by("number")]


def locate_requirement(candidates, clause, anchor):
    """`(requisito, None)` o `(None, motivo)` para una cláusula y un ancla. `ancla_corta`: el ancla,
    o todas las citas de la cláusula, tienen menos de `MIN_ANCHOR` caracteres normalizados."""
    if len(normalize(anchor)) < MIN_ANCHOR:
        return None, SHORT_ANCHOR
    in_clause = [(r, keys) for r, keys in candidates
                 if any(review.in_group(key, clause) for key, _ in keys)]
    if not in_clause:
        return None, NO_CLAUSE
    found = [r for r, keys in in_clause
             if any(review.in_group(key, clause) and anchors_match(anchor, text)
                    for key, text in keys)]
    if not found:
        shorts = [len(normalize(text)) < MIN_ANCHOR for r, keys in in_clause
                  for key, text in keys if review.in_group(key, clause)]
        return None, SHORT_ANCHOR if shorts and all(shorts) else NO_ANCHOR
    if len(found) > 1:
        return None, AMBIGUOUS
    return found[0], None


def locate(procedure, known, version=None):
    """Ubica cada respuesta en una oferta y un requisito del procedimiento. Nunca por número de
    fila ni de oferta; lo que no se ubica queda con su motivo."""
    version = version or latest_validated(procedure)
    if version is None:
        raise ev.MeasurementRefused("El procedimiento no tiene una matriz validada.")
    by_total = _offers_by_total(procedure)
    candidates = candidates_of(version)
    repeated_total = {total for total, n in Counter(
        t for t in known.totals.values() if t is not None).items() if n > 1}
    result, taken = Location(), set()
    for answer in known.answers:
        if answer.bidder not in known.totals:
            result.unlocated.append(Unlocated(answer, UNKNOWN_BIDDER))
            continue
        total = known.totals[answer.bidder]
        if total is None:
            result.unlocated.append(Unlocated(answer, NO_TOTAL))
            continue
        offers = by_total.get(total, [])
        if not offers:
            result.unlocated.append(Unlocated(answer, NO_OFFER))
            continue
        if len(offers) > 1 or total in repeated_total:
            result.unlocated.append(Unlocated(answer, MANY_OFFERS))
            continue
        requirement, motive = locate_requirement(candidates, answer.clause, answer.anchor)
        if requirement is None:
            result.unlocated.append(Unlocated(answer, motive))
            continue
        cell = (offers[0].pk, requirement.pk)
        if cell in taken:
            result.unlocated.append(Unlocated(answer, REPEATED))
            continue
        taken.add(cell)
        result.located.append(Located(answer, offers[0], requirement))
    return result


# --- Cifras -----------------------------------------------------------------------------------


def _waits(cell):
    """Si la celda espera el informe técnico o una consulta externa: todo «no determinado» con
    motivo «externo» sale, lo haya decidido la regla del catálogo o el modelo."""
    return cell["motivo"] in (am.Doubt.PENDIENTE_INFORME_TECNICO, am.Doubt.EXTERNO)


def excluded_counts(cells):
    """`(por informe técnico, por consulta externa)` entre los «no determinado» de `cells`."""
    undetermined = [c for c in cells if c["obtenido"] == am.Outcome.NO_DETERMINADO]
    return (sum(c["motivo"] == am.Doubt.PENDIENTE_INFORME_TECNICO for c in undetermined),
            sum(c["motivo"] == am.Doubt.EXTERNO for c in undetermined))


def undetermined_ratio(cells):
    """«No determinado» sobre las celdas que no esperan el informe técnico ni una consulta externa
    (las que sí la esperan salen del numerador y del denominador; los «No aplica» no se
    descuentan)."""
    undetermined = [c for c in cells if c["obtenido"] == am.Outcome.NO_DETERMINADO]
    waiting = sum(_waits(c) for c in undetermined)
    return ev.ratio(len(undetermined) - waiting, len(cells) - waiting)


def figures(observed, known):
    """Las cifras de los umbrales 1, 2 y 3 de una corrida. `observed`: todas las celdas de la
    evaluación (`evaluation.observed_cells`); `known`: `{(oferta, fila): resultado conocido}` de
    las respuestas ubicadas."""
    by_key = {(c["oferta"], c["fila"]): c for c in observed}
    commission = ev.CommissionCells(path=Path("."), sha256="", approval="", procedure="",
                                    fingerprint="", cells=dict(known), notes={})
    accuracy = ev.cell_accuracy(observed, commission)
    measured = [(key, by_key[key]) for key in sorted(known) if key in by_key]
    return {
        "located": len(known), "measured": len(measured),
        "without_cell": list(accuracy["without_result"]),
        "undetermined_known": undetermined_ratio([c for _, c in measured]),
        "undetermined_all": undetermined_ratio(observed),
        "excluded_known": excluded_counts([c for _, c in measured]),
        "excluded_all": excluded_counts(observed),
        "exact": accuracy["exact"], "abstained": accuracy["abstained"],
        "wrong": ev.ratio(len(accuracy["wrong_cells"]), accuracy["total"]),
        "wrong_cells": list(accuracy["wrong_cells"]),
        "not_applicable_where_concluded": [
            (*key, known[key], cell["obtenido"]) for key, cell in measured
            if cell["obtenido"] == not_applicable.KEY
            and known[key] in (am.Outcome.CUMPLE, am.Outcome.NO_CUMPLE)],
        "absence_where_not_cumple": [
            (*key, known[key], cell["obtenido"]) for key, cell in measured
            if cell["regla"] in (absence.RULE, imposed.RULE) and cell["obtenido"] == am.Outcome.CUMPLE
            and known[key] != am.Outcome.CUMPLE],
    }


def non_literal(runs, results=None):
    """Las citas de la oferta de las evaluaciones `runs` cuyo texto no es el recorte de su lectura
    (`canonical_text[char_start:char_end]`): `(total de citas, [(oferta, requisito)])`."""
    total, bad = 0, []
    cites = am.Citation.objects.filter(result__run__in=list(runs), kind=am.CitationKind.OFERTA)
    if results is not None:      # `--sin-evaluar`: solo las de los resultados vigentes
        cites = cites.filter(result__in=results)
    cites = cites.select_related("reading", "result__requirement", "result__offer")
    for cite in cites:
        total += 1
        if (cite.char_start is None or not cite.text
                or cite.reading.canonical_text[cite.char_start:cite.char_end] != cite.text):
            bad.append((cite.result.offer.number, cite.result.requirement.number))
    return total, sorted(set(bad))


# --- La corrida --------------------------------------------------------------------------------


def _fingerprint(requirement_keys):
    first = requirement_keys[0][1] if requirement_keys else ""
    return hashlib.sha256(normalize(first).encode("utf-8")).hexdigest()[:16]


def cell_key(offer_id, segment_key, fingerprint, ordinal=1):
    """La clave de una celda entre corridas, sin números de fila: la oferta por su total del Portal
    (si no tiene, `oferta N` con su número, como último recurso), el requisito por la clave del
    tramo del pliego y la huella de su cita normalizada; `#k` distingue los requisitos de una
    misma cláusula con la misma cita."""
    return f"{offer_id}|{segment_key}|{fingerprint}" + (f"#{ordinal}" if ordinal > 1 else "")


def read_cells(folder):
    """`{clave de celda: celda}` de una corrida ya guardada (`--contra`)."""
    path = Path(folder) / CELLS_FILE
    if not path.is_file():
        raise ev.MeasurementRefused(f"No hay {CELLS_FILE} en {folder}: no es una corrida de "
                                    "esta herramienta.")
    try:
        cells = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
                 if line.strip()]
        return {c["clave"]: c for c in cells}
    except (ValueError, KeyError):
        raise ev.MeasurementRefused(f"{CELLS_FILE} de {folder} no se puede leer.") from None


def new_conclusions(cells, previous):
    """Las celdas «Cumple» o «No aplica» que la corrida `previous` no tenía (otra propuesta o la
    celda no existía): lo que el Coordinador lee (umbral 4)."""
    shown = (am.Outcome.CUMPLE, not_applicable.KEY)
    return [c for c in cells if c["obtenido"] in shown
            and (previous.get(c["clave"]) or {}).get("obtenido") != c["obtenido"]]


@dataclass
class KnownReport:
    folder: Path
    known: KnownAnswers
    location: Location
    figures: dict
    cites: tuple              # (total, [(oferta, requisito)])
    seconds: float
    cells: list
    version_number: int
    new: list | None = None   # `--contra`: las celdas nuevas, o None sin `--contra`
    labels: dict = field(default_factory=dict)
    without_total: int = 0    # ofertas cuya clave de `--contra` usa el número (sin total del Portal)
    shared_total: int = 0     # ofertas con un total del Portal repetido: la clave suma su número
    saved: dict | None = None  # `--sin-evaluar`: de qué evaluaciones guardadas salen las celdas

    def without_cell(self):
        """Las respuestas ubicadas cuyo requisito no tiene celda en la evaluación."""
        return [self.labels[key] for key in self.figures["without_cell"] if key in self.labels]

    def _where(self, key):
        item = self.labels.get(key)
        return f"oferente {item.answer.bidder} · {item.answer.clause}" if item else \
            f"oferta {key[0]}, fila {key[1]}"

    def lines(self):
        fig, cites = self.figures, self.cites
        total = len(self.known.answers)
        lines = [
            f"Respuestas conocidas: {total} en el archivo ({self.known.excluded} excluidas, no se "
            f"cuentan); ubicadas {len(self.location.located)}; no ubicadas "
            f"{len(self.location.unlocated)}"]
        for motive, count in sorted(self.location.motives().items()):
            lines.append(f"No ubicadas · {motive}: {count}")
        lines += [f"  - oferente {u.answer.bidder} · {u.answer.clause} · {u.motive}"
                  for u in self.location.unlocated]
        lines.append(f"Respuestas ubicadas sin celda en la evaluación: {len(fig['without_cell'])}")
        lines += [f"  - oferente {i.answer.bidder} · {i.answer.clause} · sin_celda"
                  for i in self.without_cell()]
        text = ev.proportion_text
        und = fig["undetermined_known"]
        base = f"medidas {fig['measured']} de {fig['located']} ubicadas"
        none = fig["measured"] == 0
        lines += [
            f"Umbral 1 · sin determinar sobre las respuestas ubicadas que no esperan el informe "
            f"técnico ni una consulta externa: {text(und)} · "
            f"{_verdict(und['rate'] is not None and und['rate'] <= UNDETERMINED_MAXIMUM, und['rate'] is None)} "
            f"(máximo {UNDETERMINED_MAXIMUM:.0%}; {base})",
            f"Umbral 1 · la misma cuenta sobre todos los puntos del procedimiento: "
            f"{text(fig['undetermined_all'])}",
            f"Umbral 1 · puntos excluidos del denominador: sobre las respuestas ubicadas "
            f"{fig['excluded_known'][0]} por informe técnico y {fig['excluded_known'][1]} por "
            f"consulta externa; sobre todos los puntos {fig['excluded_all'][0]} por informe "
            f"técnico y {fig['excluded_all'][1]} por consulta externa",
            f"Umbral 2 · erradas (propuesta contraria a la respuesta conocida): "
            f"{len(fig['wrong_cells'])} de {fig['measured']} · "
            f"{_verdict(len(fig['wrong_cells']) <= WRONG_MAXIMUM, none)} ({base})"]
        lines += [f"  - {self._where(k[:2])}: esperado {k[2]}, obtenido {k[3]}"
                  for k in fig["wrong_cells"]]
        lines.append("Umbral 3 · «No aplica» donde la respuesta conocida es «cumple» o «no "
                     f"cumple»: {len(fig['not_applicable_where_concluded'])} · "
                     f"{_verdict(not fig['not_applicable_where_concluded'], none)} ({base})")
        lines += [f"  - {self._where(k[:2])}: esperado {k[2]}" for k in
                  fig["not_applicable_where_concluded"]]
        lines.append("Umbral 3 · «Cumple» por ausencia donde la respuesta conocida no es «cumple»: "
                     f"{len(fig['absence_where_not_cumple'])} · "
                     f"{_verdict(not fig['absence_where_not_cumple'], none)} ({base})")
        lines += [f"  - {self._where(k[:2])}: esperado {k[2]}" for k in
                  fig["absence_where_not_cumple"]]
        lines.append(f"Umbral 5 · citas de la oferta con texto que no es el recorte de su "
                     f"lectura: {len(cites[1])} de {cites[0]} · "
                     f"{_verdict(len(cites[1]) <= NOT_LITERAL_MAXIMUM)}")
        lines += [f"  - oferta {o}, fila {f}" for o, f in cites[1]]
        if self.new is not None:
            lines.append(f"Umbral 4 · «Cumple» y «No aplica» nuevos respecto de la corrida "
                         f"indicada, para leer: {len(self.new)} (en {CONTRA_FILE})")
        if self.without_total:
            lines.append(f"Aviso · {self.without_total} oferta(s) sin total del Portal: su clave "
                         "de comparación usa el número de la oferta")
        if self.shared_total:
            lines.append(f"Aviso · {self.shared_total} oferta(s) con un total del Portal repetido: "
                         "su clave de comparación suma el número de la oferta")
        if self.saved is not None:
            lines.append(f"Medido sobre la evaluación guardada (no se evaluó ni se usó el modelo): "
                         f"evaluaciones {self.saved['evaluaciones']} (por oferta: "
                         f"{self.saved['por_oferta']}), armadas el "
                         f"{self.saved['fecha']}; instrucciones {self.saved['instrucciones']}; "
                         f"modelos {self.saved['modelos']}")
        else:
            lines.append(f"Tiempo total de la evaluación: {self.seconds} s")
        return lines


def _verdict(ok, empty=False):
    if empty:
        return "no hay puntos sobre los que medir"
    return "cumple" if ok else "no cumple"


def _dumps(value, **kwargs):
    return json.dumps(value, ensure_ascii=False, cls=DjangoJSONEncoder, **kwargs)


def _write(report, procedure, commit, started_at, runs):
    folder = report.folder
    folder.mkdir(parents=True)
    parameters = {
        "herramienta": OPERATION, "fecha": started_at.isoformat(), "commit": commit or "",
        "procedimiento": procedure.number, "matriz": report.version_number,
        "respuestas": {"caso": report.known.case, "huella": report.known.sha256,
                       "total": len(report.known.answers), "excluidas": report.known.excluded,
                       "ubicadas": len(report.location.located),
                       "no_ubicadas": dict(report.location.motives())},
        "evaluaciones": [run.pk for run in runs],
        "parametros": [run.parameters for run in runs[:1]],
        "instrucciones": [run.prompt_versions for run in runs[:1]],
        "modelos": [run.models_used for run in runs[:1]],
        "segundos": report.seconds,
        "modo": ("sobre la evaluación guardada" if report.saved is not None
                 else "evaluación nueva"),
        "evaluacion_guardada": report.saved,
        "cifras": {k: v for k, v in report.figures.items() if k != "without_cell"},
        "ubicadas_sin_celda": [{"oferente": i.answer.bidder, "clausula": i.answer.clause,
                                "motivo": "sin_celda"} for i in report.without_cell()],
        "citas": {"total": report.cites[0], "no_literales": report.cites[1]},
    }
    (folder / "parametros.json").write_text(_dumps(parameters, indent=2), encoding="utf-8")
    (folder / CELLS_FILE).write_text(
        "\n".join(_dumps(c) for c in report.cells) + "\n", encoding="utf-8")
    (folder / "resumen.md").write_text(
        "# Medición contra las respuestas conocidas\n\n" + "\n".join(report.lines()) + "\n",
        encoding="utf-8")
    if report.new is not None:
        blocks = ["# «Cumple» y «No aplica» nuevos, para leer (umbral 4)\n",
                  "Local: trae texto de las ofertas; no se sube al repositorio.\n"]
        for c in report.new:
            where = (f"oferente {c['oferente']} · {c['clausula']}" if c["oferente"]
                     else f"oferta {c['oferta']}")
            blocks.append(f"## {where} · fila {c['fila']} · {c['obtenido']}\n")
            blocks.append(f"Respuesta conocida: {c['esperado'] or '—'}. "
                          f"Regla: {c['regla'] or '—'}.\n")
            blocks.append(f"Explicación: {c['explicacion']}\n")
            blocks += [f"- Cita de la oferta: «{t}»" for t in c["citas_oferta"]]
            blocks += [f"- Cita del Portal: «{t}»" for t in c["citas_portal"]]
            blocks.append("")
        (folder / CONTRA_FILE).write_text("\n".join(blocks) + "\n", encoding="utf-8")


def saved_sources(procedure, version):
    """Lo que se mide con `--sin-evaluar`: por oferta, los resultados VIGENTES de los requisitos de
    la matriz validada (`evaluate.current_results`: la evaluación más reciente de cada par, la misma
    definición que usa la pantalla, ADR-0039), que pueden salir de más de una evaluación. Devuelve
    `(unidades, evaluaciones, resultados)`: las unidades tienen `offer`, `offer_id` y `results`
    como una evaluación. Una oferta sin resultados vigentes, o cuya última evaluación es de otra
    versión de la matriz, detiene la medición."""
    requirements = list(version.requirements.all())
    units, runs, result_ids = [], {}, []
    for offer in procedure.offers.order_by("number"):
        current = evaluate_service.current_results([offer], requirements)
        if not current:
            last = am.Run.objects.filter(offer=offer).select_related("matrix_version") \
                .order_by("-number").first()
            if last is None:
                raise ev.MeasurementRefused(
                    f"La oferta {offer.number} no tiene una evaluación guardada: no se puede "
                    "medir sin evaluar.")
            raise ev.MeasurementRefused(
                f"La última evaluación de la oferta {offer.number} es de la versión "
                f"{last.matrix_version.number} de la matriz y la vigente es la {version.number}.")
        other = [r for r in current.values() if r.run.matrix_version_id != version.pk]
        if other:
            raise ev.MeasurementRefused(
                f"Un resultado vigente de la oferta {offer.number} es de la versión "
                f"{other[0].run.matrix_version.number} de la matriz y la vigente es la "
                f"{version.number}.")
        ids = [r.pk for r in current.values()]
        result_ids += ids
        for r in current.values():
            runs[r.run_id] = r.run
        units.append(types.SimpleNamespace(
            offer=offer, offer_id=offer.pk, results=am.Result.objects.filter(pk__in=ids)))
    if not units:
        raise ev.MeasurementRefused("El procedimiento no tiene ofertas.")
    return units, sorted(runs.values(), key=lambda r: r.pk), result_ids


def _saved_summary(runs):
    unique = lambda values: [json.loads(v) for v in sorted({_dumps(x, sort_keys=True)  # noqa: E731
                                                            for x in values})]
    per_offer = {}
    for run in runs:
        per_offer.setdefault(run.offer.number, []).append(run.number)
    return {"evaluaciones": [run.pk for run in runs],
            "por_oferta": {str(k): sorted(v) for k, v in sorted(per_offer.items())},
            "fecha": max(run.built_at for run in runs).isoformat(),
            "instrucciones": unique(run.prompt_versions for run in runs),
            "modelos": unique(run.models_used for run in runs)}


def measure(user, procedure, known, runs_dir, *, commit=None, contra=None,
            clock=time.monotonic, evaluate=True):
    """Ubica las respuestas, evalúa el procedimiento con `evaluation.run_evaluation`, mide y guarda
    la carpeta de la corrida en `runs_dir`. Sin ninguna respuesta ubicada no usa el modelo."""
    require_commission_role(user, CommissionRole.OPERATOR, operation=OPERATION,
                            channel=Channel.COMMAND)
    version = latest_validated(procedure)
    if version is None:
        raise ev.MeasurementRefused("El procedimiento no tiene una matriz validada.")
    location = locate(procedure, known, version)
    if not location.located:
        raise ev.MeasurementRefused(
            "Ninguna respuesta se ubicó en el procedimiento; no se evalúa. No ubicadas: "
            + ", ".join(f"{k} {v}" for k, v in sorted(location.motives().items())))
    previous = read_cells(contra) if contra else None
    started_at = timezone.now()
    started = clock()
    result_ids = None
    if evaluate:
        _, runs = ev.run_evaluation(user, procedure, clock=clock)
        units = runs
    else:
        units, runs, result_ids = saved_sources(procedure, version)
    elapsed = clock() - started
    by_requirement = {r.pk: (r, keys) for r, keys in candidates_of(version)}
    bidder_of = {item.offer.pk: item.answer.bidder for item in location.located}
    labels = {(item.offer.number, item.requirement.number): item for item in location.located}
    observed, cells = [], []
    for run in units:
        observed += ev.observed_cells(run, run.offer.number)
    known_cells = {key: item.answer.result for key, item in labels.items()}
    numbers = {r.number: keys for r, keys in by_requirement.values()}
    portal_totals = {d.offer_id: d.total for d in PortalOfferData.objects.filter(
        offer__in=[run.offer for run in units]) if d.total is not None}
    without_total = shared_total = 0
    repeated = {t for t, n in Counter(portal_totals.values()).items() if n > 1}
    for run in units:
        offer_id = portal_totals.get(run.offer_id)
        if offer_id is None:
            without_total += 1
            offer_id = f"oferta {run.offer.number}"
        elif offer_id in repeated:
            shared_total += 1
            offer_id = f"{offer_id:.2f}|oferta {run.offer.number}"
        else:
            offer_id = f"{offer_id:.2f}"
        seen = Counter()
        for cell in (c for c in observed if c["oferta"] == run.offer.number):
            keys = numbers.get(cell["fila"], [])
            item = labels.get((cell["oferta"], cell["fila"]))
            segment, fingerprint = (keys[0][0] if keys else ""), _fingerprint(keys)
            seen[(segment, fingerprint)] += 1
            cells.append({
                **cell, "oferente": bidder_of.get(run.offer_id, ""),
                "clausula": segment, "huella": fingerprint,
                "clave": cell_key(offer_id, segment, fingerprint, seen[(segment, fingerprint)]),
                "esperado": item.answer.result_name if item else ""})
    report = KnownReport(
        folder=ev._folder(runs_dir, started_at, commit), known=known, location=location,
        figures=figures(observed, known_cells), cites=non_literal(runs, result_ids),
        seconds=round(elapsed, 3), cells=cells, version_number=version.number, labels=labels,
        without_total=without_total, shared_total=shared_total,
        saved=None if evaluate else _saved_summary(runs),
        new=new_conclusions(cells, previous) if previous is not None else None)
    _write(report, procedure, commit, started_at, runs)
    return report
