"""T-408 (REQ-211): la herramienta de medición conoce el motivo «no se pudo evaluar» y puede nombrar
los puntos que no se pudieron evaluar. Datos inventados (P4)."""

import pytest

from evaluon.assessment import evaluation as ev
from evaluon.assessment import models as am


def test_the_measurement_knows_the_not_evaluated_motive():
    """REQ-211: `MOTIVES` traduce `no_se_pudo_evaluar` al motivo guardado."""
    assert ev.MOTIVES["no_se_pudo_evaluar"] == am.Doubt.NO_SE_PUDO_EVALUAR


def test_a_list_pair_can_name_the_not_evaluated_motive():
    """REQ-211: una entrada de la lista con ese motivo se lee con su duda; uno inventado se rechaza."""
    entry = {"requisito": "M-001", "resultado": "no_determinado", "motivo": "no_se_pudo_evaluar"}
    pair = ev._pair(entry, "oferta 1", "evaluacion")
    assert pair.doubt == am.Doubt.NO_SE_PUDO_EVALUAR
    with pytest.raises(ev.ExpectedError, match="motivo"):
        ev._pair({**entry, "motivo": "inventado"}, "oferta 1", "evaluacion")
