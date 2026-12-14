"""El punto externo con la hoja cargada: el resultado no depende de cómo se reparta la oferta, lo que la
condición del pliego manda sigue mandando y sin la hoja nada cambia (spec 036: REQ-259, REQ-262, REQ-263;
ADR-0111; T-508).

Caso chico inventado (P4); el modelo es un guion (`tests/assessment/fakes.py`). La oferta con la hoja se arma
con `make_offer` (la hoja es un documento de tipo `compliance` ya leído); el corte vertical previo a la
medición corre las tres variantes de hoja (cumple, no cumple, control ausente) de punta a punta con la cola,
como en `test_compliance_sheet.py`.
"""

from decimal import Decimal
from types import SimpleNamespace

import pytest

from evaluon.assessment import combine, not_applicable, rules
from evaluon.assessment import models as am
from evaluon.assessment.services import compliance, evaluate, remedy
from evaluon.portal import models as pm
from tests.assessment.fakes import model, says  # noqa: F401 - `model` es una fixture
from tests.assessment.test_compliance_sheet import (  # noqa: F401 - las fixtures del caso chico
    CHECKS, DEBT_BAD, DEBT_OK, HABILITY, POLICY_OK, REGISTRY, checks_in_catalog, current,
    evaluated, read_and_evaluate, sheet_pdf)
from tests.assessment.test_evaluate import (DECLARATION, requirement_of, results_of, run_all,
                                            words)
from tests.assessment.test_externals import debt_in_catalog, execute_remedy, not_flagged  # noqa: F401
from tests.assessment.test_externos_hoja import is_sheet_call, load_sheet, script
from tests.assessment.test_ordering import portal  # noqa: F401 - `portal` es fixture
from tests.assessment.test_remedy import POLICY, policy, read_documents
from tests.offers.conftest import make_offer

pytestmark = pytest.mark.django_db

SHEET_LINES = (REGISTRY, HABILITY, DEBT_OK, POLICY_OK)
# La oración del pliego del punto externo de la póliza, condicionado a que sea electrónica (inventada).
CONDITIONED = ("En caso de póliza de caución electrónica, la Comisión verificará la póliza ante la "
               "Superintendencia de Seguros de la Nación.")


def sheet_page(*lines):
    return "HOJA DE COMPLIANCE\n" + "\n".join(lines)


def sheet_reply(lines_by_check):
    """El guion de `test_externos_hoja`, pero sin ninguna salida para un pedido que no sea el de la hoja:
    si un punto externo con hoja se leyera con los documentos de la oferta, el modelo diría «no cumple»
    y la prueba lo vería."""
    base = script(lines_by_check)

    def reply(call):
        if "registro de proveedores" in call.requirement and not is_sheet_call(call):
            return says("no_cumple", call.quote(DECLARATION), exigence="condicion")
        return base(call)
    return reply


# --- REQ-259: el reparto de la oferta no cambia el resultado --------------------------------------------


def test_the_same_sheet_gives_the_same_result_in_a_small_offer_and_in_one_read_in_many_groups(
        procedure, operator_user, model, settings):
    """REQ-259: la misma hoja en una oferta de dos documentos y en otra cuyos documentos reparten su
    lectura en varios grupos (con `ASSESSMENT_GROUP_TOKENS` reducido) da el mismo resultado y la misma cita;
    en las dos el punto se lee en un solo pedido, con solo la hoja."""
    settings.ASSESSMENT_GROUP_TOKENS = 150
    small = make_offer(procedure, operator_user, "Oferente chico", {
        "oferta.pdf": [DECLARATION], "hoja.pdf": [sheet_page(*SHEET_LINES)]},
        kinds={"hoja.pdf": "compliance"})
    big = make_offer(procedure, operator_user, "Oferente grande", {
        "uno.pdf": [f"Primera. {DECLARATION}. {words(90, 'u')}"],
        "dos.pdf": [f"Segunda. El plazo es de sesenta días. {words(90, 'd')}"],
        "tres.pdf": [f"Tercera. {words(90, 't')}"],
        "hoja.pdf": [sheet_page(*SHEET_LINES)]}, kinds={"hoja.pdf": "compliance"})
    model.evaluates(sheet_reply({"registro": REGISTRY, "habilidad": HABILITY, "deuda": DEBT_OK,
                                 "poliza": POLICY_OK}))
    outcomes = {}
    for offer in (small, big):
        before = len(model.calls)
        run_all(operator_user, procedure, offers=[offer.pk])
        asked = [c for c in model.calls[before:] if "registro de proveedores" in c.requirement]
        assert len(asked) == 1 and is_sheet_call(asked[0]), offer.bidder
        assert len(asked[0].documents) == 1
        result = evaluate.current_result(offer, requirement_of(procedure, "registro de proveedores"))
        cited = result.citations.get(kind="oferta")
        outcomes[offer.pk] = (result.outcome, result.doubt, cited.text, cited.document.file_name)
    assert outcomes[small.pk] == outcomes[big.pk]
    outcome, doubt, text, file_name = outcomes[small.pk]
    assert (outcome, doubt, file_name) == ("cumple", "", "hoja.pdf") and REGISTRY in text
    # La oferta grande sí se leyó en varios grupos para los puntos que no son externos.
    grouped = [c for c in model.calls if not is_sheet_call(c)
               and "Segunda" in " ".join(c.documents.values())]
    assert grouped and not any("Primera" in " ".join(c.documents.values()) for c in grouped), (
        "la oferta grande reparte su lectura en varios grupos")


def test_a_sheet_split_in_windows_still_reads_only_the_sheet(
        procedure, operator_user, model, settings):
    """REQ-259: una hoja de varias páginas que no entra en un grupo se parte en ventanas y el punto se lee
    solo con ellas; el resultado es el mismo que con la hoja entera y ninguna ventana trae documentos de la
    oferta."""
    settings.ASSESSMENT_GROUP_TOKENS = 150
    pages = [sheet_page(HABILITY, words(60, "h")), f"Segunda página de la hoja. {words(60, 'k')}",
             f"{REGISTRY} {words(20, 'r')}"]
    offer = make_offer(procedure, operator_user, "Oferente con hoja larga", {
        "oferta.pdf": [DECLARATION], "hoja.pdf": pages}, kinds={"hoja.pdf": "compliance"})
    model.evaluates(sheet_reply({"registro": REGISTRY}))
    run_all(operator_user, procedure, offers=[offer.pk])
    asked = [c for c in model.calls if "registro de proveedores" in c.requirement]
    assert len(asked) >= 2 and all(is_sheet_call(c) for c in asked)
    assert all("Declaro bajo juramento" not in " ".join(c.documents.values()) for c in asked)
    result = evaluate.current_result(offer, requirement_of(procedure, "registro de proveedores"))
    assert (result.outcome, result.doubt) == ("cumple", "")
    assert REGISTRY in result.citations.get(kind="oferta").text


# --- REQ-262: la condición del pliego sigue mandando ---------------------------------------------------


def _guarantee(portal, offer, form):
    data = pm.PortalOfferData.objects.create(
        offer=offer, cuit="30-00000000-0", currency="ARS", total=Decimal("435000.00"), item=portal)
    pm.PortalGuarantee.objects.create(
        offer_data=data, guarantee_type="Garantía de mantenimiento de oferta",
        guarantee_form=form, amount=Decimal("21750.00"), item=portal)


def _sheet_pair(procedure, combined):
    """Un punto externo de la póliza, condicionado a que sea electrónica, ya leído de la hoja."""
    return SimpleNamespace(
        combined=combined, text=SimpleNamespace(text=CONDITIONED, context=None, opening=None),
        requirement=requirement_of(procedure, "garantía de mantenimiento"), groups=[],
        external_flagged=False, sheet_read=True, condition=None, rule=None)


@pytest.mark.parametrize("combined", [
    combine.Combined(outcome=combine.OUT_CUMPLE),
    combine.Combined(outcome=combine.OUT_NO_CUMPLE),
    combine.Combined(outcome=combine.OUT_NO_DETERMINADO, doubt=combine.NO_DATA),
    combine.Combined(outcome=combine.OUT_NO_DETERMINADO, doubt=combine.NO_CITATION)])
def test_a_conditioned_external_point_is_not_applicable_to_an_offer_with_another_guarantee(
        procedure, operator_user, portal, combined):
    """REQ-262: la oferta que eligió pagaré y un punto externo de la póliza condicionado a que sea
    electrónica quedan «No aplica» como antes, sea cual sea lo que la hoja asentó o no trató: ni la hoja ni
    `_sheet_gap` pisan esa regla, que va antes."""
    offer = make_offer(procedure, operator_user, "Oferente con pagaré", {
        "oferta.pdf": [DECLARATION], "hoja.pdf": [sheet_page(*SHEET_LINES)]},
        kinds={"hoja.pdf": "compliance"})
    _guarantee(portal, offer, "Pagaré")
    pair = _sheet_pair(procedure, combined)
    assert rules.apply(pair, SimpleNamespace(offer=offer)) == "forma_garantia_no_elegida"
    assert not_applicable.is_not_applicable(pair.combined)
    assert pair.combined.facts["regla"] == "forma_garantia_no_elegida"


def test_a_conditioned_external_point_keeps_what_the_sheet_says_when_the_condition_holds(
        procedure, operator_user, portal):
    """REQ-262: la oferta que sí eligió póliza (la condición se da) conserva el resultado de la hoja:
    «Cumple» con su cita queda «Cumple», sin que ninguna regla lo cambie."""
    offer = make_offer(procedure, operator_user, "Oferente con póliza", {
        "oferta.pdf": [DECLARATION], "hoja.pdf": [sheet_page(*SHEET_LINES)]},
        kinds={"hoja.pdf": "compliance"})
    _guarantee(portal, offer, "Póliza de caución")
    pair = _sheet_pair(procedure, combine.Combined(outcome=combine.OUT_CUMPLE))
    decided = rules.apply(pair, SimpleNamespace(offer=offer))
    assert decided != "forma_garantia_no_elegida" and decided != "externo_hoja_sin_chequeo"
    assert pair.combined.outcome == combine.OUT_CUMPLE
    assert not not_applicable.is_not_applicable(pair.combined)


# --- REQ-263: sin hoja, o sin que el pliego lo marque, nada cambia -------------------------------------


def test_an_offer_without_a_sheet_keeps_waiting_for_it(
        evaluated, procedure, model):
    """REQ-263: la oferta sin hoja deja sus cuatro puntos externos con «Falta la hoja de compliance»
    (`externo`, regla del catálogo), y ningún pedido lleva la instrucción de la hoja."""
    assert not any(is_sheet_call(call) for call in model.calls)
    for needle in CHECKS:
        result = current(evaluated, procedure, needle)
        assert (result.outcome, result.doubt) == ("no_determinado", "externo"), needle
        assert result.facts["regla"] == "externo_catalogo"
        assert result.explanation.startswith("Falta la hoja de compliance")
        assert "hoja_compliance" not in result.facts


def test_a_point_the_tender_does_not_mark_as_external_is_read_as_always_even_if_the_sheet_treats_it(
        procedure, operator_user, model):
    """REQ-263: un punto que el pliego no marca como externo se lee con todos los documentos de la oferta
    y la instrucción de siempre, aunque la hoja nombre su tema; no deja `hoja_compliance`."""
    offer = make_offer(procedure, operator_user, "Oferente con hoja", {
        "oferta.pdf": [DECLARATION],
        "hoja.pdf": [sheet_page("Validez de la oferta: la hoja la menciona pero no la verifica.",
                                *SHEET_LINES)]}, kinds={"hoja.pdf": "compliance"})
    model.evaluates(lambda call: says("cumple", call.quote(DECLARATION))
                    if "validez" in call.requirement and call.alias_with(DECLARATION) else None)
    _, runs = run_all(operator_user, procedure, offers=[offer.pk])
    asked = [c for c in model.calls if "validez" in c.requirement]
    assert asked and not any(is_sheet_call(c) for c in asked)
    assert any("HOJA DE COMPLIANCE" in " ".join(c.documents.values()) for c in asked)
    result = results_of(runs[0])[requirement_of(procedure, "validez").number]
    assert result.outcome == "cumple" and "hoja_compliance" not in result.facts


def test_an_offer_with_a_subsanation_decision_and_no_sheet_is_read_as_always(
        offer, operator_user, evaluator_user, procedure, model, debt_in_catalog):
    """REQ-263: la oferta con una decisión de subsanación sobre su punto externo y un documento que no es
    la hoja no cambia: el punto se lee con todos los documentos de la oferta (no con la instrucción de la
    hoja) y la conclusión queda con la cita del documento subido."""
    model.evaluates(not_flagged)
    run_all(operator_user, procedure)
    external = evaluate.current_result(offer, requirement_of(procedure, "libre deuda"))
    assert (external.outcome, external.doubt) == ("no_determinado", "externo")
    remedy.request_remedy(evaluator_user, external.pk, "Se pide la hoja de compliance.")
    remedy.add_document(evaluator_user, external.pk, data=policy(), file_name="compliance.pdf")
    read_documents()
    model.evaluates(lambda call: says("no_cumple", call.quote(POLICY), exigence="documento")
                    if "libre deuda" in call.requirement and call.alias_with(POLICY)
                    else not_flagged(call))
    before = len(model.calls)
    runs = execute_remedy(remedy.reevaluate(evaluator_user, external.pk), evaluator_user)
    asked = [c for c in model.calls[before:] if "libre deuda" in c.requirement]
    assert asked and not any(is_sheet_call(c) for c in asked)
    result = results_of(runs[0])[requirement_of(procedure, "libre deuda").number]
    assert result.outcome == "no_cumple" and "hoja_compliance" not in result.facts
    assert result.citations.filter(kind="oferta").first().document.file_name == "compliance.pdf"


# --- Corte vertical previo a la medición ----------------------------------------------------------------

VARIANTS = {
    "cumple": ((REGISTRY, HABILITY, DEBT_OK, POLICY_OK),
               {"registro": REGISTRY, "habilidad": HABILITY, "deuda": DEBT_OK, "poliza": POLICY_OK},
               {"registro de proveedores": "cumple", "declaración jurada": "cumple",
                "libre deuda": "cumple", "garantía de mantenimiento": "cumple"}),
    "no cumple": ((REGISTRY, HABILITY, DEBT_BAD, POLICY_OK),
                  {"registro": REGISTRY, "habilidad": HABILITY, "deuda": DEBT_BAD,
                   "poliza": POLICY_OK},
                  {"registro de proveedores": "cumple", "declaración jurada": "cumple",
                   "libre deuda": "no_cumple", "garantía de mantenimiento": "cumple"}),
    "control ausente": ((REGISTRY, DEBT_OK),
                        {"registro": REGISTRY, "deuda": DEBT_OK},
                        {"registro de proveedores": "cumple", "declaración jurada": "no_determinado",
                         "libre deuda": "cumple", "garantía de mantenimiento": "no_determinado"}),
}


@pytest.mark.parametrize("variant", sorted(VARIANTS))
def test_the_three_variants_of_the_sheet_run_end_to_end_with_the_queue(
        variant, evaluated, procedure, evaluator_user, model):
    """REQ-258, REQ-260, REQ-263 (corte vertical previo a la medición): la hoja que cumple, la que no
    cumple y la que no trata dos controles, subidas sobre la oferta evaluada sin hoja, se leen y se evalúan
    solas con la cola: cada punto externo queda como la hoja lo asienta, con un solo pedido por punto y solo
    con la hoja; el punto que no era externo no se toca."""
    lines, by_check, expected = VARIANTS[variant]
    load_sheet(evaluator_user, evaluated, model, by_check, sheet_pdf(*lines))
    for needle, outcome in expected.items():
        result = current(evaluated, procedure, needle)
        assert result.outcome == outcome, (variant, needle)
        if outcome == "no_determinado":
            assert result.facts["regla"] == "externo_hoja_sin_chequeo"
        else:
            assert result.citations.get(kind="oferta").document.kind == "compliance"
    asked = [c for c in model.calls if is_sheet_call(c)]
    assert len(asked) == 4 and all(len(c.documents) == 1 for c in asked)
    assert current(evaluated, procedure, "validez").run.number == 1
    request = am.Request.objects.order_by("-pk").first()
    assert request.cause == "subsanacion" and request.offers == [evaluated.pk]
    assert compliance.sheets_of(evaluated)
