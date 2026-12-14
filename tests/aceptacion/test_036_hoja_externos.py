"""Verificación de T-506, T-507 y T-508 (spec 036): casos de borde derivados de los criterios de aceptación,
escritos aparte de los del desarrollador. Caso chico inventado (P4); el modelo es un guion.
"""

import pytest

from evaluon.assessment import combine, externals
from tests.assessment.fakes import model, says  # noqa: F401 - `model` es una fixture
from tests.assessment.test_compliance_sheet import (  # noqa: F401 - las fixtures del caso chico
    CHECKS, DEBT_OK, HABILITY, POLICY_OK, REGISTRY, checks_in_catalog, current, evaluated,
    full_sheet)
from tests.assessment.test_externos_hoja import UNLOCATED, is_sheet_call, load_sheet, script

pytestmark = pytest.mark.django_db

LINES = {"registro": REGISTRY, "habilidad": HABILITY, "deuda": DEBT_OK, "poliza": POLICY_OK}


def _two_cites_second_not_in_the_sheet(call):
    """Una hoja que SÍ trata el registro (línea REGISTRY), pero el modelo apoya la condición en una
    segunda cita que no está en el texto de la hoja, junto a una primera cita bien ubicada."""
    base = script(LINES)(call)
    if "registro de proveedores" in call.requirement and is_sheet_call(call):
        alias, line = call.quote(REGISTRY)
        return says("cumple", (alias, line), (alias, UNLOCATED), exigence="condicion",
                    conditions=[("Registro de Proveedores", UNLOCATED, 2, "cumple")])
    return base


@pytest.mark.xfail(strict=True, reason="H-1 (verificación 036): `_sheet_gap` rotula «la hoja no trata este "
                   "chequeo» un punto cuya cita no se ubicó aunque la hoja lo trate")
def test_req261_req260_the_label_does_not_claim_the_sheet_ignores_a_check_it_does_treat(
        evaluated, procedure, evaluator_user, model, full_sheet):
    """REQ-260, REQ-261: la hoja trata el registro y la condición queda sin resolver porque su cita no se
    ubicó: el punto queda «no determinado» (bien), pero no debe decir que la hoja no trata el chequeo."""
    model.evaluates(_two_cites_second_not_in_the_sheet)
    from evaluon.assessment.services import compliance
    from tests.assessment.test_compliance_sheet import read_and_evaluate
    compliance.upload_sheet(evaluator_user, evaluated.pk, data=full_sheet, file_name="hoja.pdf")
    read_and_evaluate()
    result = current(evaluated, procedure, "registro de proveedores")
    assert result.outcome == "no_determinado"
    assert "no trata este chequeo" not in result.explanation
    assert result.facts.get("regla") != externals.RULE_SHEET_GAP


def test_req261_a_cumple_never_comes_out_of_the_sheet_without_a_located_citation(
        evaluated, procedure, evaluator_user, model, full_sheet):
    """REQ-261: el modelo concluye «cumple» sin ninguna cita (condición sin cita) sobre un punto externo con
    hoja: no queda «Cumple»."""
    def reply(call):
        if "registro de proveedores" in call.requirement and is_sheet_call(call):
            return says("cumple", exigence="condicion",
                        conditions=[("Registro de Proveedores", "inscripto", 0, "cumple")])
        return script(LINES)(call)
    model.evaluates(reply)
    from evaluon.assessment.services import compliance
    from tests.assessment.test_compliance_sheet import read_and_evaluate
    compliance.upload_sheet(evaluator_user, evaluated.pk, data=full_sheet, file_name="hoja.pdf")
    read_and_evaluate()
    result = current(evaluated, procedure, "registro de proveedores")
    assert result.outcome != "cumple"
    assert not result.citations.filter(kind="oferta").exists()
