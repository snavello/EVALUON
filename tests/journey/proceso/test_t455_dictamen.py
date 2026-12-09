"""T-455 (feature 031, REQ-231): el paso 7 aclara, en su renglón, que con el dictamen cargado quedan puntos
sin resolver en el sistema, sin cambiar su estado. Procedimientos INVENTADOS (P4)."""

from evaluon.journey.proceso import calculo, pasos
from evaluon.portal import models as pm
from tests.journey.temas.test_s4_dictamen import portal_dictamen

import pytest

pytestmark = pytest.mark.django_db


def _paso7(caso):
    return calculo.proceso_de(caso.user, caso.procedure).pasos[6]


def test_req231_dictamen_cargado_con_puntos_sin_resolver_lo_aclara(caso_varios_en_curso):
    """REQ-231: el dictamen del Portal aprobado deja el paso «Hecho» y su renglón dice que quedan puntos."""
    caso = caso_varios_en_curso
    portal_dictamen(caso.procedure, caso.user, pm.ItemState.APROBADO)
    siete = _paso7(caso)
    assert siete.estado is pasos.Estado.HECHO
    assert siete.dato.startswith("Dictamen cargado")
    assert siete.dato.endswith(" · en el sistema quedan puntos sin resolver")


def test_req231_dictamen_cargado_sin_puntos_pendientes_no_agrega_nada(caso_todo_hecho):
    """REQ-231: sin puntos para revisar, propuestos ni que esperen un documento, el renglón no cambia."""
    siete = _paso7(caso_todo_hecho)
    assert siete.dato.startswith("Dictamen cargado")
    assert "sin resolver" not in siete.dato
