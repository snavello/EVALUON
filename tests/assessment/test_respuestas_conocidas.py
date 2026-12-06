"""La medición contra las respuestas conocidas por cláusula y por oferente (REQ-212; plan 028,
«REQ-212 · Respuestas conocidas por cláusula y oferente»; ADR-0085; T-384). Caso chico y
respuestas INVENTADAS (P4: `data/respuestas-inventadas.yaml`); el modelo es un guion (`fakes.py`):
las pruebas comprueban la herramienta, no al modelo."""

import dataclasses
import json
from decimal import Decimal
from io import StringIO
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from django.apps import apps
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone

from evaluon.accounts import permissions
from evaluon.assessment import absence, not_applicable
from evaluon.assessment import evaluation as ev
from evaluon.assessment import known_answers as ka
from evaluon.assessment import models as am
from evaluon.assessment.services import evaluate as evaluate_service
from evaluon.audit.models import Channel
from evaluon.tenders import jobs
from evaluon.tenders import models as m
from evaluon.assessment.management.commands.medir_evaluacion import Command
from evaluon.portal import models as pm
from tests.assessment.fakes import model, says  # noqa: F401 - `model` es fixture
from tests.offers.conftest import make_offer

pytestmark = pytest.mark.django_db

ANSWERS = Path(__file__).resolve().parent / "data" / "respuestas-inventadas.yaml"
DECLARATION = "Declaro bajo juramento que me encuentro habilitado para contratar"
TOTALS = {"A": "535000.00", "B": "612000.50"}
BIDDER_NAMES = {"A": "Oferente A inventado", "B": "Oferente B inventado"}
DOCUMENTS = {"oferta.pdf": [DECLARATION + ". La oferta mantiene su validez por sesenta días."]}


def add_portal_totals(user, procedure, offers):
    """El total del Portal de cada oferta (`{id: oferta}`), inventado."""
    link = pm.PortalLink.objects.create(url="https://portal.invalid/proceso",
                                        procedure=procedure, created_by=user)
    page = pm.PortalPage.objects.create(link=link, exploration=1, kind="cuadro",
                                        url="https://portal.invalid/cuadro", sha256="a" * 64,
                                        content=b"x")
    proposal = pm.PortalProposal.objects.create(link=link, exploration=1, origin="importacion")
    item = pm.PortalItem.objects.create(proposal=proposal, kind="oferta", key="o", payload={},
                                        content_sha256="b" * 64, page=page)
    for ident, offer in offers.items():
        pm.PortalOfferData.objects.create(offer=offer, cuit="30-00000000-0",
                                          total=Decimal(TOTALS[ident]), item=item)


def build(user, procedure, order="AB"):
    offers = {i: make_offer(procedure, user, BIDDER_NAMES[i], DOCUMENTS) for i in order}
    add_portal_totals(user, procedure, offers)
    return offers


@pytest.fixture
def case(matrix, operator_user, fake_ai):
    offers = build(operator_user, matrix.procedure)
    return SimpleNamespace(procedure=matrix.procedure, version=matrix.version, offers=offers)


@pytest.fixture
def known():
    return ka.load(ANSWERS)


def declaration_only(call):
    """Un guion: la declaración jurada cumple y cita su texto; el resto, «no consta»."""
    if "declaración jurada" in call.requirement:
        return says("cumple", call.quote(DECLARATION), exigence="condicion")
    return None


def placed(location):
    """`{(oferente, cláusula): texto de la cita del requisito}` de las respuestas ubicadas."""
    return {(i.answer.bidder, i.answer.clause): i.requirement.quotes.first().text
            for i in location.located}


# --- El archivo -----------------------------------------------------------------------------------


def test_the_file_is_read_with_only_what_the_tool_uses(known):
    """REQ-212: lee `oferentes` (id y total) y de cada respuesta oferente, cláusula, ancla y
    resultado; cuenta las excluidas y no las usa."""
    assert known.totals == {"A": Decimal("535000.00"), "B": Decimal("612000.50"),
                            "C": Decimal("999999.99")}
    assert len(known.answers) == 10 and known.excluded == 1
    first = known.answers[0]
    assert (first.bidder, first.clause, first.result_name) == ("A", "sec-i/2.1", "cumple")
    assert {a.result_name for a in known.answers} == {"cumple", "no_aplica",
                                                       "no_se_encontro_documento"}
    assert [a for a in known.answers if a.result_name == "no_aplica"][0].result == \
        not_applicable.KEY


@pytest.mark.parametrize("mutate", [
    lambda d: d.pop("respuestas"), lambda d: d.pop("oferentes"),
    lambda d: d["respuestas"][0].pop("ancla"),
    lambda d: d["respuestas"][0].update(resultado="quizas"),
    lambda d: d["oferentes"].append(dict(d["oferentes"][0])),
    lambda d: d["respuestas"][0].update(resultado=["cumple"]),
    lambda d: d["oferentes"][0].update(total_ofertado="no es un número"),
    lambda d: d["oferentes"][0].update(total_ofertado=[1]),
    lambda d: d["oferentes"][0].update(total_ofertado="NaN"),
    lambda d: d["oferentes"][0].pop("total_ofertado"),
    lambda d: d["oferentes"].append({"total_ofertado": "1.00"}),
    lambda d: d["respuestas"].append("no es una fila"),
])
def test_a_file_without_the_expected_shape_is_refused(tmp_path, mutate):
    """REQ-212: sin la forma esperada, la herramienta no mide (y no adivina)."""
    data = yaml.safe_load(ANSWERS.read_text(encoding="utf-8"))
    mutate(data)
    path = tmp_path / "r.yaml"
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    with pytest.raises(ev.ExpectedError):
        ka.load(path)


# --- La regla del ancla ---------------------------------------------------------------------------

QUOTE = "Acompañar la constancia de inscripción del oferente en el registro de proveedores."


@pytest.mark.parametrize("anchor, expected", [
    (QUOTE, True),                                               # igual
    (QUOTE + " Quien no esté inscripto lo hará antes de la apertura.", True),   # ancla más larga
    ("Acompañar la constancia de inscripción", True),            # ancla más corta
    ("ACOMPANAR  la constancia   de INSCRIPCION", True),         # sin acentos, mayúsculas ni espacios
    ("Cláusula 2.2. " + QUOTE, True),                            # el ancla contiene la cita
    ("Acompañar el certificado fiscal", False),                  # otro texto
    ("", False),
    ("Acompañar", False),                                         # ancla de menos de 10 caracteres
])
def test_the_anchor_rule_accepts_either_one_starting_with_the_other_or_containing_the_quote(
        anchor, expected):
    """REQ-212: una de las dos empieza con la otra, o el ancla contiene la cita del requisito,
    después de normalizar (sin acentos ni mayúsculas, espacios colapsados)."""
    assert ka.anchors_match(anchor, QUOTE) is expected


def test_an_empty_quote_matches_nothing():
    """REQ-212: sin texto en la cita del requisito no hay coincidencia (no se adivina)."""
    assert ka.anchors_match("Acompañar", "") is False


# --- Ubicación ------------------------------------------------------------------------------------


def test_good_answers_are_located_and_the_rest_are_reported_with_their_motive(case, known):
    """REQ-212: se ubican las respuestas buenas (el ancla igual, más larga, más corta y con
    prefijo); un oferente cuyo total no coincide, una cláusula inexistente, un ancla que no
    coincide y un ancla que coincide con dos requisitos quedan no ubicadas con su motivo."""
    location = ka.locate(case.procedure, known)
    assert set(placed(location)) == {
        ("A", "sec-i/2.1"), ("A", "sec-i/2.2"), ("A", "sec-i/4.1"), ("A", "sec-i/4.2"),
        ("B", "sec-i/2.1"), ("B", "sec-i/3.1")}
    assert len(location.located) == 6 and len(location.unlocated) == 4
    assert location.motives() == {ka.NO_OFFER: 1, ka.NO_CLAUSE: 1, ka.NO_ANCHOR: 1,
                                  ka.AMBIGUOUS: 1}
    by_motive = {u.motive: (u.answer.bidder, u.answer.clause) for u in location.unlocated}
    assert by_motive == {ka.NO_OFFER: ("C", "sec-i/2.1"), ka.NO_CLAUSE: ("A", "sec-i/9.9"),
                         ka.NO_ANCHOR: ("A", "sec-i/2.3"), ka.AMBIGUOUS: ("A", "sec-i/2")}
    a, b = case.offers["A"], case.offers["B"]
    assert {(i.answer.bidder, i.offer.pk) for i in location.located} == {("A", a.pk),
                                                                         ("B", b.pk)}


def test_a_clause_group_reaches_the_requirement_inside_it(case, known):
    """REQ-212: la cláusula del archivo puede ser el grupo del tramo del pliego (`review.in_group`):
    `sec-i/2` con el ancla de la declaración jurada ubica el requisito de `sec-i/2.1`."""
    extra = dataclasses.replace(known, answers=[dataclasses.replace(
        known.answers[0], clause="sec-i/2")])
    location = ka.locate(case.procedure, extra)
    assert [i.requirement.quotes.first().segment.key for i in location.located] == ["sec-i/2.1"]


@pytest.mark.parametrize("order", ["AB", "BA"])
def test_no_answer_is_located_by_the_number_of_a_row_or_of_an_offer(
        matrix, operator_user, fake_ai, known, order):
    """REQ-212: ni el número de la fila ni el de la oferta de origen ubican nada: cambiar el orden en
    que se cargan las ofertas (su numeración) y los números de origen del archivo no cambia el
    resultado."""
    offers = build(operator_user, matrix.procedure, order)
    assert offers["A"].number == order.index("A") + 1
    scrambled = [dataclasses.replace(a) for a in reversed(known.answers)]
    location = ka.locate(matrix.procedure, dataclasses.replace(known, answers=scrambled))
    assert len(location.located) == 6
    assert {(i.answer.bidder, i.answer.clause): i.offer.bidder for i in location.located} == {
        ("A", "sec-i/2.1"): BIDDER_NAMES["A"], ("A", "sec-i/2.2"): BIDDER_NAMES["A"],
        ("A", "sec-i/4.1"): BIDDER_NAMES["A"], ("A", "sec-i/4.2"): BIDDER_NAMES["A"],
        ("B", "sec-i/2.1"): BIDDER_NAMES["B"], ("B", "sec-i/3.1"): BIDDER_NAMES["B"]}
    assert location.motives() == {ka.NO_OFFER: 1, ka.NO_CLAUSE: 1, ka.NO_ANCHOR: 1,
                                  ka.AMBIGUOUS: 1}


def test_a_total_shared_by_two_bidders_or_an_undeclared_bidder_is_not_located(case, known):
    """REQ-212: un total repetido entre dos oferentes del archivo no identifica una oferta; un
    oferente que el archivo no declara tampoco."""
    shared = dataclasses.replace(
        known, totals={**known.totals, "B": known.totals["A"]},
        answers=[*known.answers, dataclasses.replace(known.answers[0], bidder="Z")])
    location = ka.locate(case.procedure, shared)
    assert location.located == []
    assert location.motives()[ka.MANY_OFFERS] == 9 and location.motives()[ka.UNKNOWN_BIDDER] == 1


def test_two_offers_with_the_same_portal_total_are_not_located(case, known):
    """REQ-212: dos ofertas del procedimiento con el mismo total del Portal: no se adivina cuál es."""
    pm.PortalOfferData.objects.filter(offer=case.offers["B"]).update(total=Decimal(TOTALS["A"]))
    location = ka.locate(case.procedure, known)
    assert {i.answer.bidder for i in location.located} == set()
    assert location.motives()[ka.MANY_OFFERS] >= 6


def test_a_second_answer_on_the_same_cell_is_reported_as_repeated(case, known):
    """REQ-212: dos respuestas que caen en la misma oferta y el mismo requisito: vale la primera."""
    twice = dataclasses.replace(known, answers=[known.answers[0], known.answers[0]])
    location = ka.locate(case.procedure, twice)
    assert len(location.located) == 1 and location.motives() == {ka.REPEATED: 1}


# --- Cifras ---------------------------------------------------------------------------------------


def _cell(row, outcome, doubt="", rule=""):
    return ev.observed_cell(1, row, outcome, doubt=doubt, rule=rule)


def test_the_figures_of_each_threshold_are_counted_on_their_own_cells():
    """REQ-212: sin determinar sobre las respuestas que no esperan informe técnico ni consulta
    externa (y la misma cuenta sobre todos los puntos), erradas, «No aplica» donde se concluye y
    «Cumple» por ausencia donde no es «cumple»."""
    cumple, no_aplica = am.Outcome.CUMPLE, not_applicable.KEY
    observed = [
        _cell(1, cumple),                                              # exacta
        _cell(2, am.Outcome.NO_DETERMINADO, am.Doubt.SIN_DATO),        # sin determinar
        _cell(3, am.Outcome.NO_DETERMINADO, am.Doubt.PENDIENTE_INFORME_TECNICO),   # espera
        _cell(4, no_aplica),                       # «No aplica» donde la respuesta es «cumple»
        _cell(5, cumple, rule=absence.RULE),       # ausencia donde la respuesta no es «cumple»
        _cell(6, am.Outcome.SIN_DOCUMENTO),        # errada
        _cell(7, am.Outcome.NO_DETERMINADO, am.Doubt.SIN_DATO),        # sin respuesta conocida
    ]
    known = {(1, 1): cumple, (1, 2): cumple, (1, 3): cumple, (1, 4): cumple,
             (1, 5): am.Outcome.SIN_DOCUMENTO, (1, 6): cumple}
    out = ka.figures(observed, known)
    assert (out["located"], out["measured"]) == (6, 6)
    assert out["undetermined_known"] == {"ok": 1, "total": 5, "rate": 0.2}
    assert out["undetermined_all"] == {"ok": 2, "total": 6, "rate": 2 / 6}
    assert out["wrong_cells"] == [(1, 4, cumple, no_aplica),
                                  (1, 5, am.Outcome.SIN_DOCUMENTO, cumple),
                                  (1, 6, cumple, am.Outcome.SIN_DOCUMENTO)]
    assert out["not_applicable_where_concluded"] == [(1, 4, cumple, no_aplica)]
    assert out["absence_where_not_cumple"] == [(1, 5, am.Outcome.SIN_DOCUMENTO, cumple)]


def test_a_known_no_aplica_answered_no_aplica_is_not_flagged():
    """REQ-212: «No aplica» donde la respuesta conocida es «no aplica» no es una falla."""
    out = ka.figures([_cell(1, not_applicable.KEY)], {(1, 1): not_applicable.KEY})
    assert out["not_applicable_where_concluded"] == [] and out["wrong_cells"] == []


def test_a_quote_altered_in_the_base_is_detected_as_not_literal(rows):
    """REQ-212: una cita de la oferta cuyo texto no es el recorte de su lectura se detecta."""
    result = rows.result
    cut = rows.reading.canonical_text[:10]
    am.Citation.objects.create(
        result=result, order=2, kind=am.CitationKind.OFERTA, document=rows.document,
        reading=rows.reading, page=1, char_start=0, char_end=10, text=cut.upper() + "!")
    total, bad = ka.non_literal([rows.run])
    assert total == 2 and bad == [(rows.run.offer.number, rows.requirement.number)]


def test_literal_quotes_are_not_flagged(rows):
    """REQ-212: la cita guardada como el recorte no se marca."""
    assert ka.non_literal([rows.run]) == (1, [])


# --- La corrida -----------------------------------------------------------------------------------


def test_a_run_without_any_located_answer_does_not_use_the_model(
        case, known, operator_user, model, tmp_path):
    """REQ-212: si ninguna respuesta se ubica, no se evalúa (no se gasta la GPU) y se dice por qué."""
    nothing = dataclasses.replace(known, totals={k: Decimal("1.00") for k in known.totals})
    with pytest.raises(ev.MeasurementRefused) as error:
        ka.measure(operator_user, case.procedure, nothing, tmp_path)
    assert ka.NO_OFFER in str(error.value) and not model.calls


def test_a_run_with_a_scripted_model_reports_located_and_unlocated_without_offer_text(
        case, known, operator_user, model, tmp_path):
    """REQ-212: corrida a mano sobre el caso chico con un doble del modelo: ubica 6 de 10, mide solo
    esas, escribe la corrida y el informe no trae texto de las ofertas."""
    model.evaluates(declaration_only)
    report = ka.measure(operator_user, case.procedure, known, tmp_path, commit="abc1234")
    text = "\n".join(report.lines())
    assert "Respuestas conocidas: 10 en el archivo (1 excluidas, no se cuentan); ubicadas 6; " \
           "no ubicadas 4" in text
    for motive in (ka.NO_OFFER, ka.NO_CLAUSE, ka.NO_ANCHOR, ka.AMBIGUOUS):
        assert f"No ubicadas · {motive}: 1" in text
    for label in ("Umbral 1", "Umbral 2", "Umbral 3", "Umbral 5"):
        assert label in text
    assert DECLARATION not in text and "sesenta días" not in text
    figures = report.figures
    assert figures["measured"] == 6 and figures["without_cell"] == []
    # La declaración jurada (sec-i/2.1) de A y de B cumple con su cita literal: al menos esas dos
    # son exactas (la garantía de B, que el doble no encuentra, también).
    assert figures["exact"]["ok"] >= 2 and report.cites == (report.cites[0], [])
    assert report.cites[0] >= 2
    assert report.folder.name.endswith("-abc1234")
    assert sorted(p.name for p in report.folder.iterdir()) == sorted(ka.RESULT_FILES)
    parameters = json.loads((report.folder / "parametros.json").read_text(encoding="utf-8"))
    assert parameters["respuestas"]["ubicadas"] == 6 and parameters["respuestas"]["total"] == 10
    assert parameters["respuestas"]["huella"] == known.sha256
    assert len(parameters["evaluaciones"]) == 2
    summary = (report.folder / "resumen.md").read_text(encoding="utf-8")
    assert DECLARATION not in summary and "No ubicadas · ambigua: 1" in summary
    cells = [json.loads(line) for line in
             (report.folder / ka.CELLS_FILE).read_text(encoding="utf-8").splitlines()]
    assert len(cells) == 2 * case.version.requirements.count()
    declared = [c for c in cells if c["clausula"] == "sec-i/2.1"]
    assert {c["oferente"] for c in declared} == {"A", "B"}
    assert all(c["obtenido"] == "cumple" and c["esperado"] == "cumple" for c in declared)
    assert any(DECLARATION in " ".join(c["citas_oferta"]) for c in declared)


def test_the_run_is_reproducible_in_its_figures(case, known, operator_user, model, tmp_path):
    """REQ-212: dos corridas con el mismo guion dan las mismas cifras."""
    model.evaluates(declaration_only)
    first = ka.measure(operator_user, case.procedure, known, tmp_path)
    second = ka.measure(operator_user, case.procedure, known, tmp_path)
    assert first.folder != second.folder
    assert first.figures == second.figures


def test_against_a_previous_run_lists_the_new_cumple_and_no_aplica_to_read(
        case, known, operator_user, model, tmp_path):
    """REQ-212 (umbral 4): `--contra` lista los «Cumple» y «No aplica» que no estaban en la corrida
    indicada, con su explicación y sus citas; con la misma conducta no hay nuevos."""
    model.evaluates(lambda call: None)
    base = ka.measure(operator_user, case.procedure, known, tmp_path)
    assert base.new is None and not (base.folder / ka.CONTRA_FILE).exists()
    model.evaluates(declaration_only)
    later = ka.measure(operator_user, case.procedure, known, tmp_path, contra=base.folder)
    assert later.new and all(c["obtenido"] in ("cumple", "no_aplica") for c in later.new)
    assert {(c["oferente"], c["clausula"]) for c in later.new} >= {("A", "sec-i/2.1"),
                                                                    ("B", "sec-i/2.1")}
    file_text = (later.folder / ka.CONTRA_FILE).read_text(encoding="utf-8")
    assert DECLARATION in file_text and "Explicación:" in file_text
    assert f"{len(later.new)} (en {ka.CONTRA_FILE})" in "\n".join(later.lines())
    again = ka.measure(operator_user, case.procedure, known, tmp_path, contra=later.folder)
    assert again.new == []
    with pytest.raises(ev.MeasurementRefused):
        ka.read_cells(tmp_path)


# --- El comando -----------------------------------------------------------------------------------


def _run(operator_user, monkeypatch, *args):
    from tests.tenders.conftest import TEST_PASSWORD
    monkeypatch.setattr(permissions, "read_password", lambda prompt: TEST_PASSWORD)
    out = StringIO()
    call_command("medir_evaluacion", "--usuario", operator_user.username, *args, stdout=out)
    return out.getvalue()


def test_the_command_has_the_new_options_and_measures_the_answers(
        case, operator_user, model, tmp_path, monkeypatch):
    """REQ-212: `medir_evaluacion --respuestas ARCHIVO --procedimiento NUMERO [--contra CARPETA]`
    guarda la corrida en `--corridas` y escribe el informe; las demás opciones siguen."""
    help_text = Command().create_parser("manage.py", "medir_evaluacion").format_help()
    for option in ("--respuestas", "--procedimiento", "--contra", "--esperada", "--corridas"):
        assert option in help_text
    model.evaluates(declaration_only)
    text = _run(operator_user, monkeypatch, "--respuestas", str(ANSWERS),
                "--procedimiento", case.procedure.number, "--corridas", str(tmp_path),
                "--commit", "abc1234")
    assert text.startswith(f"Corrida guardada en {tmp_path}")
    assert "ubicadas 6; no ubicadas 4" in text and "Umbral 2" in text
    folder = next(tmp_path.iterdir())
    text = _run(operator_user, monkeypatch, "--respuestas", str(ANSWERS),
                "--procedimiento", case.procedure.number, "--corridas", str(tmp_path),
                "--contra", str(folder))
    assert "Umbral 4" in text


def test_the_command_refuses_what_it_cannot_measure(case, operator_user, model, tmp_path,
                                                    monkeypatch):
    """REQ-212: sin `--procedimiento`, con un procedimiento que no existe o con `--contra` sin
    `--respuestas`, el comando termina con error y no usa el modelo."""
    with pytest.raises(CommandError):
        _run(operator_user, monkeypatch, "--respuestas", str(ANSWERS))
    with pytest.raises(CommandError):
        _run(operator_user, monkeypatch, "--respuestas", str(ANSWERS), "--procedimiento", "NO-EXISTE")
    with pytest.raises(CommandError):
        _run(operator_user, monkeypatch, "--contra", str(tmp_path))
    assert not model.calls



def test_every_external_consultation_leaves_the_denominator_of_threshold_1():
    """REQ-212 (umbral 1): todo «no determinado» con motivo «externo» sale del denominador, lo haya
    decidido el catálogo o el modelo; el informe cuenta los excluidos por informe técnico y por
    consulta externa."""
    nd = am.Outcome.NO_DETERMINADO
    observed = [
        _cell(1, am.Outcome.CUMPLE),
        _cell(2, nd, am.Doubt.SIN_DATO),
        _cell(3, nd, am.Doubt.EXTERNO, rule=ev.MODEL_EXTERNAL_RULE),    # lo marcó el modelo
        _cell(4, nd, am.Doubt.EXTERNO, rule="externo_catalogo"),        # lo marcó el catálogo
        _cell(5, nd, am.Doubt.PENDIENTE_INFORME_TECNICO),
    ]
    known = {(1, row): am.Outcome.CUMPLE for row in range(1, 6)}
    out = ka.figures(observed, known)
    assert out["undetermined_known"] == {"ok": 1, "total": 2, "rate": 0.5}
    assert out["excluded_known"] == (1, 2) and out["excluded_all"] == (1, 2)


def test_the_report_says_how_many_points_each_exclusion_left_out(
        case, known, operator_user, model, tmp_path):
    """REQ-212 (umbral 1): el informe trae la línea de los puntos excluidos del denominador."""
    model.evaluates(declaration_only)
    text = "\n".join(ka.measure(operator_user, case.procedure, known, tmp_path).lines())
    assert "puntos excluidos del denominador: sobre las respuestas ubicadas 0 por informe "\
           "técnico y 0 por consulta externa" in text


def test_the_key_of_a_cell_does_not_depend_on_any_number(
        case, known, operator_user, model, tmp_path):
    """REQ-212 (umbral 4): la clave de `--contra` es la oferta por su total del Portal más el tramo
    del pliego y la huella de la cita; no cambia si cambia la numeración de la oferta y de la fila."""
    model.evaluates(lambda call: None)
    base = ka.measure(operator_user, case.procedure, known, tmp_path)
    row = next(c for c in base.cells if c["oferente"] == "A" and c["clausula"] == "sec-i/2.1")
    assert row["clave"].startswith("535000.00|sec-i/2.1|")
    assert row["clave"] == ka.cell_key("535000.00", "sec-i/2.1", row["huella"])
    saved = [json.loads(line) for line in
             (base.folder / ka.CELLS_FILE).read_text(encoding="utf-8").splitlines()]
    assert row["clave"] in {c["clave"] for c in saved}
    assert len({c["clave"] for c in saved}) == len(saved)
    # La misma celda con otra numeración de oferta y de fila sigue siendo la misma celda.
    renumbered = dict(row, oferta=9, fila=77, obtenido="cumple")
    previous = {row["clave"]: dict(row, oferta=9, fila=77, obtenido="cumple")}
    assert ka.new_conclusions([renumbered], previous) == []
    assert ka.new_conclusions([renumbered], {}) == [renumbered]


def test_an_offer_without_portal_total_keys_by_its_number_and_the_report_says_so(
        case, known, operator_user, model, tmp_path):
    """REQ-212 (umbral 4): sin total del Portal la clave usa el número de la oferta, y el informe
    lo avisa."""
    pm.PortalOfferData.objects.filter(offer=case.offers["B"]).delete()
    model.evaluates(lambda call: None)
    report = ka.measure(operator_user, case.procedure, known, tmp_path)
    assert any(c["clave"].startswith(f"oferta {case.offers['B'].number}|") for c in report.cells)
    assert "Aviso · 1 oferta(s) sin total del Portal" in "\n".join(report.lines())


def lines_of(report):
    return chr(10).join(report.lines())


def test_a_malformed_file_says_which_row_and_which_field(tmp_path):
    """REQ-212 (H4): un `resultado` que es una lista o un `total_ofertado` inválido dan el error
    esperado con la fila y el campo, no un traceback."""
    data = yaml.safe_load(ANSWERS.read_text(encoding="utf-8"))
    data["respuestas"][2]["resultado"] = ["cumple"]
    path = tmp_path / "r.yaml"
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    with pytest.raises(ev.ExpectedError, match="respuesta 3: `resultado`"):
        ka.load(path)
    data["respuestas"][2]["resultado"] = "cumple"
    data["oferentes"][1]["total_ofertado"] = "doce"
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    with pytest.raises(ev.ExpectedError, match="oferente «B»: `total_ofertado`"):
        ka.load(path)


def test_the_command_answers_a_malformed_file_with_a_command_error(
        case, operator_user, tmp_path, monkeypatch):
    """REQ-212 (H4): por el comando, un archivo mal formado termina con `CommandError` y dice el
    campo."""
    data = yaml.safe_load(ANSWERS.read_text(encoding="utf-8"))
    data["oferentes"][0]["total_ofertado"] = [1]
    path = tmp_path / "r.yaml"
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    with pytest.raises(CommandError, match="total_ofertado"):
        _run(operator_user, monkeypatch, "--respuestas", str(path),
             "--procedimiento", case.procedure.number)


def test_a_short_anchor_is_not_located_and_says_why(case, known):
    """REQ-212: un ancla de menos de 10 caracteres normalizados no ubica, con su motivo."""
    short = dataclasses.replace(known, answers=[dataclasses.replace(known.answers[0],
                                                                    anchor="Presentar")])
    location = ka.locate(case.procedure, short)
    assert location.located == [] and location.motives() == {ka.SHORT_ANCHOR: 1}


def test_a_cumple_by_absence_where_the_known_answer_is_cumple_is_not_flagged():
    """REQ-212 (H2, umbral 3): el «Cumple» por ausencia donde la respuesta conocida es «cumple» no se
    marca; donde no es «cumple», sí."""
    cell = _cell(1, am.Outcome.CUMPLE, rule=absence.RULE)
    assert ka.figures([cell], {(1, 1): am.Outcome.CUMPLE})["absence_where_not_cumple"] == []
    assert ka.figures([cell], {(1, 1): am.Outcome.NO_CUMPLE})["absence_where_not_cumple"] == [
        (1, 1, am.Outcome.NO_CUMPLE, am.Outcome.CUMPLE)]


def test_a_located_answer_without_a_cell_is_reported_everywhere(
        case, known, operator_user, model, tmp_path, monkeypatch):
    """REQ-212 (H1): una respuesta ubicada cuyo requisito no tiene celda en la evaluación se dice en
    el informe, en `resumen.md` y en `parametros.json`, con la lista (oferente, cláusula, motivo) y
    sobre cuántas se midió cada umbral; no trae texto de las ofertas."""
    original = ev.observed_cells
    monkeypatch.setattr(ev, "observed_cells", lambda run, number, *a: [
        c for c in original(run, number, *a)
        if not (number == case.offers["A"].number and c["fila"] == 4)])
    model.evaluates(declaration_only)
    report = ka.measure(operator_user, case.procedure, known, tmp_path)
    assert report.figures["without_cell"] == [(case.offers["A"].number, 4)]
    text = lines_of(report)
    assert "Respuestas ubicadas sin celda en la evaluación: 1" in text
    assert "  - oferente A · sec-i/4.1 · sin_celda" in text
    assert text.count("medidas 5 de 6 ubicadas") == 4
    assert "Respuestas ubicadas sin celda en la evaluación: 1" in (
        report.folder / "resumen.md").read_text(encoding="utf-8")
    parameters = json.loads((report.folder / "parametros.json").read_text(encoding="utf-8"))
    assert parameters["ubicadas_sin_celda"] == [
        {"oferente": "A", "clausula": "sec-i/4.1", "motivo": "sin_celda"}]
    assert DECLARATION not in text


def test_with_no_point_to_measure_the_thresholds_do_not_say_no_cumple(
        case, known, operator_user, model, tmp_path, monkeypatch):
    """REQ-212 (denominador cero): sin celdas sobre las que medir, las líneas dicen que no hay puntos
    sobre los que medir y no «no cumple»."""
    monkeypatch.setattr(ev, "observed_cells", lambda *a, **k: [])
    model.evaluates(declaration_only)
    report = ka.measure(operator_user, case.procedure, known, tmp_path)
    umbrales = [line for line in report.lines() if line.startswith(("Umbral 1 · sin", "Umbral 2",
                                                                    "Umbral 3"))]
    assert len(umbrales) == 4
    assert all("no hay puntos sobre los que medir" in line and "· no cumple" not in line
               for line in umbrales)
    assert "Respuestas ubicadas sin celda en la evaluación: 6" in lines_of(report)


def test_two_offers_with_the_same_portal_total_do_not_share_the_key_of_a_cell(
        case, known, operator_user, model, tmp_path):
    """REQ-212 (H3): con un total del Portal repetido entre ofertas, la clave de esas ofertas suma su
    número y el informe lo avisa; ninguna celda pisa a otra."""
    third = make_offer(case.procedure, operator_user, "Oferente C inventado", DOCUMENTS)
    item = pm.PortalItem.objects.first()
    pm.PortalOfferData.objects.create(offer=third, cuit="30-00000000-0", item=item,
                                      total=Decimal(TOTALS["B"]))
    model.evaluates(lambda call: None)
    report = ka.measure(operator_user, case.procedure, known, tmp_path)
    keys = [c["clave"] for c in report.cells]
    assert len(keys) == len(set(keys)) == 3 * case.version.requirements.count()
    assert any(k.startswith(f"612000.50|oferta {case.offers['B'].number}|") for k in keys)
    assert any(k.startswith(f"612000.50|oferta {third.number}|") for k in keys)
    assert any(k.startswith("535000.00|sec-i/") for k in keys)
    assert "Aviso · 2 oferta(s) con un total del Portal repetido" in lines_of(report)


SENTENCE = "Acompañar la constancia de inscripción del oferente en el registro de proveedores."


@pytest.mark.parametrize("quote, anchor, expected", [
    ("6.1. " + SENTENCE, SENTENCE, True),                                  # cita con número adelante
    ("Constancia de inscripción: " + SENTENCE + " Vence al año.", SENTENCE, True),   # con título
    (SENTENCE, SENTENCE + " Quien no esté inscripto lo hará antes de la apertura.", True),  # larga
    (SENTENCE, SENTENCE, True),                                            # igual, como antes
    ("6.1. " + SENTENCE, "Acompañar la constancia", True),                 # fragmento de 23: alcanza el mínimo de 20
    ("6.1. " + SENTENCE, "Acompañar la cons", False),                      # un fragmento corto no
    ("Cotizar en pesos", "Cotizar en pesos con impuestos incluidos", False),   # cita de menos de 20
    ("6.1. " + SENTENCE, "Acompañar el certificado fiscal de libre deuda", False),   # otro texto
])
def test_the_anchor_contained_in_the_quote_or_the_quote_in_the_anchor_locates(
        quote, anchor, expected):
    """REQ-212 (T-407): coinciden si una contiene a la otra, en cualquiera de los dos sentidos, y la
    más corta tiene al menos 20 caracteres normalizados."""
    assert ka.anchors_match(anchor, quote) is expected


def test_an_anchor_inside_a_quote_with_a_number_in_front_is_located_and_stays_ambiguous(
        case, known):
    """REQ-212 (T-407): en la matriz, la cita con número o título adelante se ubica por el ancla sin
    ese comienzo; si el ancla coincide con dos requisitos de la cláusula, sigue ambigua."""
    quote = case.version.requirements.get(number=2).quotes.first()
    answer = dataclasses.replace(known.answers[1], anchor=quote.text[:40])
    location = ka.locate(case.procedure, dataclasses.replace(known, answers=[answer]))
    assert [i.requirement.number for i in location.located] == [2]
    # Cuando la cita del requisito es «6.1. <oración>», la oración sola ubica.
    candidates = [(r, [("sec-i/6.1", "6.1. " + SENTENCE)]) for r in (1,)]
    assert ka.locate_requirement(candidates, "sec-i/6.1", SENTENCE)[0] == 1
    twin = candidates + [(2, [("sec-i/6.2", "6.2. " + SENTENCE)])]
    assert ka.locate_requirement(twin, "sec-i/6", SENTENCE) == (None, ka.AMBIGUOUS)


# --- Medir sin evaluar -----------------------------------------------------------------------------


def _no_model(*args, **kwargs):
    raise AssertionError("se usó el modelo")


def test_measuring_without_evaluating_gives_the_same_figures_and_keys(
        case, known, operator_user, model, tmp_path, monkeypatch):
    """REQ-212 (T-407): una corrida normal y una `--sin-evaluar` sobre lo que dejó la primera dan las
    mismas cifras y las mismas claves; la segunda no pide evaluación ni usa el modelo y lo dice."""
    model.evaluates(declaration_only)
    first = ka.measure(operator_user, case.procedure, known, tmp_path, commit="abc1234")
    calls = len(model.calls)
    tables = [*apps.get_app_config("assessment").get_models(), m.Job]
    before = {t.__name__: t.objects.count() for t in tables}
    monkeypatch.setattr(ev, "run_evaluation", _no_model)
    model.evaluates(_no_model)
    second = ka.measure(operator_user, case.procedure, known, tmp_path, evaluate=False,
                        contra=first.folder)
    assert len(model.calls) == calls
    assert {t.__name__: t.objects.count() for t in tables} == before
    assert second.figures == first.figures and second.cites == first.cites
    assert [c["clave"] for c in second.cells] == [c["clave"] for c in first.cells]
    assert second.new == []
    text = lines_of(second)
    assert "Medido sobre la evaluación guardada (no se evaluó ni se usó el modelo)" in text
    assert "Tiempo total de la evaluación" not in text
    parameters = json.loads((second.folder / "parametros.json").read_text(encoding="utf-8"))
    saved = parameters["evaluacion_guardada"]
    assert parameters["modo"] == "sobre la evaluación guardada"
    assert saved["evaluaciones"] == [r.pk for r in am.Run.objects.order_by("offer__number")]
    assert saved["fecha"] and saved["instrucciones"] and saved["modelos"]
    first_parameters = json.loads((first.folder / "parametros.json").read_text(encoding="utf-8"))
    assert first_parameters["modo"] == "evaluación nueva"


def test_measuring_without_evaluating_takes_the_last_saved_evaluation_of_each_offer(
        case, known, operator_user, model, tmp_path):
    """REQ-212 (T-407): con dos evaluaciones guardadas toma la última (la que muestra la pantalla)."""
    model.evaluates(lambda call: None)
    ka.measure(operator_user, case.procedure, known, tmp_path)
    model.evaluates(declaration_only)
    last = ka.measure(operator_user, case.procedure, known, tmp_path)
    again = ka.measure(operator_user, case.procedure, known, tmp_path, evaluate=False)
    assert again.figures == last.figures
    newest = [am.Run.objects.filter(offer=o).order_by("-number").first().pk
              for o in case.offers.values()]
    assert sorted(again.saved["evaluaciones"]) == sorted(newest)


def test_an_offer_without_a_saved_evaluation_stops_the_measurement(
        case, known, operator_user, model, tmp_path):
    """REQ-212 (T-407): sin evaluación guardada de alguna oferta, error claro y sin usar el modelo."""
    with pytest.raises(ev.MeasurementRefused, match="no tiene una evaluación guardada"):
        ka.measure(operator_user, case.procedure, known, tmp_path, evaluate=False)
    assert not model.calls


def test_the_command_measures_without_evaluating(case, operator_user, model, tmp_path,
                                                 monkeypatch):
    """REQ-212 (T-407): `--sin-evaluar` con `--respuestas` y `--procedimiento`; sin `--respuestas`,
    error; la ayuda lo describe."""
    assert "--sin-evaluar" in Command().create_parser("manage.py", "medir_evaluacion").format_help()
    model.evaluates(declaration_only)
    args = ("--respuestas", str(ANSWERS), "--procedimiento", case.procedure.number,
            "--corridas", str(tmp_path))
    _run(operator_user, monkeypatch, *args)
    calls = len(model.calls)
    model.evaluates(_no_model)
    text = _run(operator_user, monkeypatch, *args, "--sin-evaluar")
    assert "Medido sobre la evaluación guardada" in text and len(model.calls) == calls
    with pytest.raises(CommandError):
        _run(operator_user, monkeypatch, "--sin-evaluar")


def test_an_anchor_never_locates_in_another_clause():
    """REQ-212 (T-407, H1): un requisito con dos citas en cláusulas distintas: el ancla de la cita de
    la otra cláusula no lo ubica con la cláusula pedida, y sí con la suya."""
    first = "El oferente deberá acompañar la constancia de inscripción en el registro."
    second = "La oferta mantendrá su validez por sesenta días corridos desde la apertura."
    candidates = [("req", [("sec-i/6.1", "6.1. " + first), ("sec-i/7.1", "7.1. " + second)])]
    assert ka.locate_requirement(candidates, "sec-i/6", second) == (None, ka.NO_ANCHOR)
    assert ka.locate_requirement(candidates, "sec-i/7", second) == ("req", None)
    assert ka.locate_requirement(candidates, "sec-i/6", first) == ("req", None)


def test_a_clause_whose_quotes_are_all_too_short_reports_the_short_motive():
    """REQ-212 (T-407): un solo mínimo (20 caracteres normalizados) y un solo motivo
    (`ancla_corta`): el ancla o todas las citas de la cláusula por debajo del mínimo."""
    candidates = [("req", [("sec-i/6.1", "Cotizar en pesos")])]
    assert ka.locate_requirement(candidates, "sec-i/6", "Cotizar en pesos con impuestos") == (
        None, ka.SHORT_ANCHOR)
    assert ka.locate_requirement(candidates, "sec-i/6", "corto") == (None, ka.SHORT_ANCHOR)
    assert not hasattr(ka, "MIN_SHARED")


def reevaluate(user, procedure, offer, requirement):
    """Evalúa de nuevo un solo requisito de una oferta (como desde la pantalla)."""
    requested = evaluate_service.request_evaluation(
        user, procedure, offers=[offer], requirements=[requirement], cause=am.Cause.MANUAL)
    try:
        evaluate_service.execute(requested.request, user, channel=am.Channel.EVAL,
                                 audit_channel=Channel.EVAL, job=requested.job)
    finally:
        jobs.finish(requested.job)


def test_measuring_without_evaluating_uses_the_current_result_of_each_pair(
        case, known, operator_user, model, tmp_path):
    """REQ-212 (T-407, H2): después de una evaluación completa, volver a evaluar un solo requisito
    deja una evaluación parcial; `--sin-evaluar` mide los resultados vigentes por par (ADR-0039): la
    misma cantidad de celdas y las mismas cifras, salvo el par reevaluado, que toma su resultado
    nuevo; dice de qué evaluaciones salió."""
    model.evaluates(declaration_only)
    full = ka.measure(operator_user, case.procedure, known, tmp_path)
    requirement = case.version.requirements.get(number=1)
    model.evaluates(lambda call: None)      # ahora la declaración jurada no se encuentra
    reevaluate(operator_user, case.procedure, case.offers["A"], requirement)
    assert am.Run.objects.filter(offer=case.offers["A"]).count() == 2
    saved = ka.measure(operator_user, case.procedure, known, tmp_path, evaluate=False)
    assert len(saved.cells) == len(full.cells) == 2 * case.version.requirements.count()
    assert saved.figures["without_cell"] == [] and saved.figures["measured"] == 6
    assert [c["clave"] for c in saved.cells] == [c["clave"] for c in full.cells]
    changed = [(a["clave"], a["obtenido"], b["obtenido"])
               for a, b in zip(full.cells, saved.cells) if a["obtenido"] != b["obtenido"]]
    assert len(changed) == 1 and changed[0][0].startswith("535000.00|sec-i/2.1|")
    assert changed[0][1] == "cumple"
    assert saved.figures["exact"]["ok"] == full.figures["exact"]["ok"] - 1
    runs = saved.saved["evaluaciones"]
    assert len(runs) == 3 and saved.saved["por_oferta"] == {"1": [1, 2], "2": [1]}
    text = lines_of(saved)
    assert "por oferta: {'1': [1, 2], '2': [1]}" in text
    parameters = json.loads((saved.folder / "parametros.json").read_text(encoding="utf-8"))
    assert parameters["evaluacion_guardada"]["por_oferta"] == {"1": [1, 2], "2": [1]}


def test_measuring_without_evaluating_stops_when_the_matrix_version_changed(
        case, known, operator_user, model, tmp_path):
    """REQ-212 (T-407, H3): si después de evaluar se valida una versión 2 de la matriz, los
    resultados vigentes son de la versión 1 y la medición se detiene con un error claro."""
    model.evaluates(declaration_only)
    ka.measure(operator_user, case.procedure, known, tmp_path)
    second = m.MatrixVersion.objects.create(
        procedure=case.procedure, number=2, status=m.VersionStatus.DRAFT, created_by=operator_user)
    ev.copy_version(case.version, second)
    second.status = m.VersionStatus.VALIDATED
    second.validated_at = timezone.now()
    second.validated_by = operator_user
    second.save(update_fields=["status", "validated_at", "validated_by"])
    with pytest.raises(ev.MeasurementRefused, match="es de la versión 1 de la matriz y la vigente "
                                                    "es la 2"):
        ka.measure(operator_user, case.procedure, known, tmp_path, evaluate=False)
