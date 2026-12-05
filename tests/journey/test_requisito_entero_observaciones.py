"""REQ-192 (T-379): «Observaciones» muestra el requisito de cada fundamento con la oración
completa del pliego y su punto. Material inventado (P4)."""

import pytest

from tests.assessment.test_matrix import (  # noqa: F401  (fixtures y ayudas)
    add_run,
    open_matrix,
    requirement,
    three,
)
from tests.assessment.test_ordering import portal, quote_data  # noqa: F401  (fixtures y ayudas)
from tests.journey.temas.test_s4_descartes import block
from tests.journey.temas.test_s4_propuesta import log_in, page
from tests.journey.test_observaciones import observed  # noqa: F401
from tests.journey.test_requisito_entero import fragmentar, oracion_en

pytestmark = pytest.mark.django_db


def test_las_observaciones_muestran_el_requisito_con_su_oracion_y_su_punto(
        client, observed, procedure, operator_user):  # noqa: F811
    """REQ-192: el fundamento de una observación lleva la oración y su punto, no el fragmento."""
    fragmentar(requirement(procedure, "declaración jurada"))
    log_in(client, operator_user)
    html = page(client, procedure)
    bloque = block(html, "s4-descartes", "s4-informe")
    oracion_en(bloque)

