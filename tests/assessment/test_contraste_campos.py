"""El contraste local guarda su respuesta en campos cerrados (REQ-236; ADR-0104, decisión 4; T-476).
Datos inventados mínimos (P4), sin base ni modelo."""

from dataclasses import fields, replace

import pytest

from evaluon.assessment import combine


def combined_of(outcome):
    return combine.Combined(outcome=outcome, explanation="La oferta lo dice.", question="¿Cumple?",
                            facts={"otro": 1})


@pytest.mark.parametrize("outcome", ["cumple", "no_cumple"])
@pytest.mark.parametrize("answer", ["parcial", "no"])
def test_req_236_the_contrast_answer_is_kept_in_closed_fields(outcome, answer):
    """REQ-236: `facts.contraste` guarda la respuesta, el motivo tal cual y la conclusión de antes."""
    got = combine.apply_contrast(combined_of(outcome), answer, "falta el anexo")
    assert got.facts["contraste"] == {"respuesta": answer, "falta": "falta el anexo",
                                      "antes": {"resultado": outcome}}
    assert got.facts["otro"] == 1


@pytest.mark.parametrize("outcome", ["cumple", "no_cumple"])
@pytest.mark.parametrize("answer", ["parcial", "no"])
@pytest.mark.parametrize("reason", ["", "falta el anexo"])
def test_req_236_nothing_else_changes_with_the_new_field(outcome, answer, reason):
    """REQ-236: salvo `facts.contraste`, el resultado es idéntico al de antes (resultado, motivo, texto de
    la explicación, pregunta, `ask`, `proposed`, citas)."""
    before = combined_of(outcome)
    got = combine.apply_contrast(before, answer, reason)
    note = f"El contraste no corroboró la conclusión ({answer}): {reason}".rstrip(": ")
    expected = replace(before, outcome="no_determinado", doubt="sin_corroborar", question="", ask=True,
                       proposed=outcome, explanation=f"La oferta lo dice. {note}")
    for field in fields(combine.Combined):
        if field.name != "facts":
            assert getattr(got, field.name) == getattr(expected, field.name), field.name
    assert {k: v for k, v in got.facts.items() if k != "contraste"} == before.facts


def test_req_236_a_corroborated_or_not_contrastable_result_is_the_same_object():
    """REQ-236: con `si` o sin conclusión que contrastar, el resultado no cambia."""
    cell = combined_of("cumple")
    assert combine.apply_contrast(cell, "si") is cell
    other = combined_of("no_determinado")
    assert combine.apply_contrast(other, "no", "x") is other
