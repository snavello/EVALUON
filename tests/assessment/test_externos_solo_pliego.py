"""Un punto espera la hoja de compliance solo si el texto del pliego nombra una consulta del
catálogo (REQ-237, T-466; ADR-0104, decisión 5). Textos inventados (P4); el modelo es un guion."""

import re
from types import SimpleNamespace

import pytest

from evaluon.assessment import combine, externals, rules, verifier
from evaluon.assessment import models as am
from evaluon.assessment.combine import Combined
from tests.assessment.fakes import model, says  # noqa: F401 - `model` es una fixture
from tests.assessment.test_evaluate import DECLARATION, number_of, results_of, run_all

pytestmark = pytest.mark.django_db

DEBT = "libre deuda"
REGISTRY = "El oferente deberá estar inscripto en el Registro de Proveedores del organismo."
OTHER = "Acompañar la declaración jurada de domicilio constituido del oferente."


def _pair(text, *, flagged, doubt="", outcome="cumple"):
    return SimpleNamespace(
        combined=Combined(outcome=outcome, doubt=doubt), text=SimpleNamespace(text=text),
        requirement=0, groups=[], external_flagged=flagged)


def _apply(pair):
    return rules.apply(pair, SimpleNamespace(offer=0))


def test_a_mark_without_catalog_entry_is_not_external_and_leaves_a_note():
    """REQ-237: sin entrada del catálogo, `externals.rule` devuelve `None` aunque el modelo haya
    marcado el punto; la marca queda como nota en `facts.externo_nota`."""
    pair = _pair(OTHER, flagged=True)
    assert externals.rule(pair, SimpleNamespace(offer=0)) is None
    _apply(pair)
    assert pair.combined.doubt != "externo"
    assert pair.combined.facts["externo_nota"] == {"marcado_por_el_modelo": True}
    assert "externo" not in pair.combined.facts


def test_no_note_without_the_mark():
    """REQ-237: sin marca del modelo no hay nota."""
    pair = _pair(OTHER, flagged=False)
    _apply(pair)
    assert "externo_nota" not in pair.combined.facts


@pytest.mark.parametrize("flagged", [True, False])
def test_a_requirement_that_names_a_catalog_query_is_external_with_its_query(flagged):
    """REQ-237: el pliego nombra el Registro de Proveedores: espera la hoja, marque o no el
    modelo, y dice qué consulta espera; todo `Doubt.EXTERNO` nuevo trae `consultas`."""
    pair = _pair(REGISTRY, flagged=flagged)
    assert _apply(pair) == "externo_catalogo"
    assert pair.combined.doubt == "externo"
    assert pair.combined.facts["externo"]["consultas"] == ["Registro de Proveedores"]
    assert "externo_nota" not in pair.combined.facts


def test_an_old_result_with_the_model_rule_is_still_read(offer, operator_user, procedure):
    """REQ-237: un resultado viejo con la regla `externo_modelo` se sigue leyendo en las cuentas
    y las pantallas (la constante vive en `evaluation`)."""
    from evaluon.assessment import evaluation
    assert evaluation.MODEL_EXTERNAL_RULE == "externo_modelo"
    assert not hasattr(externals, "RULE_MODEL")
    result = {"regla": "externo_modelo", "externo": {"tipos": [], "consultas": []}}
    assert result["externo"].get("consultas") == []


@pytest.fixture
def debt_in_catalog(monkeypatch):
    extra = externals.ExternalCheck("libre_deuda", "constancia fiscal de deuda",
                                    re.compile("libre deuda"))
    monkeypatch.setattr(externals, "CATALOG", (*externals.CATALOG, extra))


def test_the_gate_still_sees_the_model_mark(offer, operator_user, procedure, model, monkeypatch):
    """REQ-237 (la puerta de la salida externa no cambia): aunque el punto ya no espere la hoja,
    `pair.external_flagged` sigue verdadero, y `verifier.skip_reason` lo sigue saltando."""
    seen = {}
    original = rules.apply

    def spy(pair, ctx):
        if DEBT in pair.text.text:
            seen["flagged"] = pair.external_flagged
        return original(pair, ctx)

    monkeypatch.setattr(rules, "apply", spy)
    model.evaluates(lambda call: says("cumple", call.quote(DECLARATION), external=True)
                    if DEBT in call.requirement else None)
    run_all(operator_user, procedure)
    assert seen["flagged"] is True
    cell = SimpleNamespace(
        combined=Combined(outcome="cumple", citations=[object()]), external_flagged=True,
        text=SimpleNamespace(context=OTHER, text=OTHER), group_documents=())
    assert verifier.skip_reason(cell) == verifier.SKIP_EXTERNAL


@pytest.mark.parametrize("reply, want", [
    ("si", ("cumple", "")),
    ("parcial", ("no_determinado", "sin_corroborar")),
    ("no", ("no_determinado", "sin_corroborar"))])
def test_the_marked_point_is_contrasted_like_any_other(
        reply, want, offer, operator_user, procedure, model):
    """REQ-237, REQ-239: el punto marcado sin catálogo sigue su lectura normal, incluido el contraste (la
    respuesta del contraste es `{"respuesta": ...}`): `si` lo deja «Cumple»; `parcial` o `no` lo dejan
    `sin_corroborar`, no «Cumple»."""
    model.evaluates(lambda call: says("cumple", call.quote(DECLARATION), external=True)
                    if DEBT in call.requirement else None)
    model.contrasts(lambda contrast: {"respuesta": reply, "motivo": "Motivo inventado."})
    _, runs = run_all(operator_user, procedure)
    result = results_of(runs[0])[number_of(procedure, DEBT)]
    assert model.contrast_calls
    assert (result.outcome, result.doubt) == want
    assert result.facts["externo_nota"] == {"marcado_por_el_modelo": True}


def test_a_catalog_requirement_waits_in_every_offer_with_its_query(
        offer, operator_user, procedure, model, debt_in_catalog):
    """REQ-237: el pliego nombra la consulta: espera la hoja en la oferta aunque el modelo no lo
    marque, con la consulta nombrada."""
    model.evaluates(lambda call: says("cumple", call.quote(DECLARATION))
                    if DEBT in call.requirement else None)
    _, runs = run_all(operator_user, procedure)
    result = results_of(runs[0])[number_of(procedure, DEBT)]
    assert (result.outcome, result.doubt) == ("no_determinado", "externo")
    assert result.facts["externo"]["consultas"] == ["constancia fiscal de deuda"]
    assert am.Result.objects.filter(doubt="externo").exclude(facts__externo__consultas=[]).exists()
