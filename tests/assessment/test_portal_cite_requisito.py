"""T-471, corrección H1 (REQ-233, REQ-239): en el arnés de medición, la cita del Portal de clase `requisito`
(la escribe la regla de presentación, no el modelo) cuenta como literal si su texto corresponde al dato guardado
de los requisitos de participación del procedimiento; sin dato, no. Datos inventados (P4)."""

import pytest

from evaluon.assessment import combine
from evaluon.assessment import evaluation as ev
from evaluon.assessment import models as am
from tests.assessment.test_comite_t257 import MARKED
from tests.assessment.test_ordering import portal  # noqa: F401 - `portal` es fixture
from tests.assessment.test_presentacion_portal import ELECTRONIC, item, save, save_requirements

pytestmark = pytest.mark.django_db


def _saved_cite(rows, offer, procedure, portal, value):
    save_requirements(procedure, portal, value)
    result, _ = save(rows, offer, MARKED, combine.Combined(outcome="sin_documento"))
    return result.citations.get(kind=am.CitationKind.PORTAL)


def test_the_cite_written_by_the_rule_is_literal(rows, offer, procedure, portal):
    """REQ-233: la cita que escribe la regla de presentación coincide con el dato guardado: es literal."""
    cite = _saved_cite(rows, offer, procedure, portal,
                       {"leida": True, "items": [item(1, ELECTRONIC), item(2, ELECTRONIC, "tecnicos")]})
    assert cite.portal_kind == "requisito"
    assert ev._portal_cite_is_literal(cite, offer)


def test_a_cite_that_no_longer_matches_the_saved_data_is_not_literal(rows, offer, procedure, portal):
    """REQ-233: si el dato guardado cambió o el texto de la cita no nombra sus requisitos, no es literal."""
    cite = _saved_cite(rows, offer, procedure, portal, {"leida": True, "items": [item(1, ELECTRONIC)]})
    save_requirements(procedure, portal, {"leida": True, "items": [item(9, ELECTRONIC)]})
    assert not ev._portal_cite_is_literal(cite, offer)
    save_requirements(procedure, portal, {"leida": True, "items": [item(1, ELECTRONIC)]})
    assert ev._portal_cite_is_literal(cite, offer)
    cite.text = "Requisitos de participación del Portal: otra cosa"
    assert not ev._portal_cite_is_literal(cite, offer)


@pytest.mark.parametrize("value", [{}, {"leida": False, "items": [item(1, ELECTRONIC)]},
                                   {"leida": True, "items": []}, {"leida": True}])
def test_without_saved_data_the_cite_is_not_literal(rows, offer, procedure, portal, value):
    """REQ-233: sin dato guardado de los requisitos (sin leer, lista vacía), no hay con qué comparar."""
    cite = _saved_cite(rows, offer, procedure, portal, {"leida": True, "items": [item(1, ELECTRONIC)]})
    save_requirements(procedure, portal, value)
    assert not ev._portal_cite_is_literal(cite, offer)


def test_without_a_procedure_data_row_the_cite_is_not_literal(rows, offer, procedure, portal):
    """REQ-233: sin fila de datos del procedimiento, no es literal."""
    from evaluon.portal import models as pm

    cite = _saved_cite(rows, offer, procedure, portal, {"leida": True, "items": [item(1, ELECTRONIC)]})
    pm.PortalProcedureData.objects.filter(procedure=procedure).delete()
    assert not ev._portal_cite_is_literal(cite, offer)


def _other_item(portal):
    from evaluon.portal import models as pm

    return pm.PortalItem.objects.create(proposal=portal.proposal, kind="oferta", key="otro", payload={},
                                        content_sha256="c" * 64, page=portal.page)


def test_a_cite_of_another_portal_item_is_not_literal(rows, offer, procedure, portal):
    """REQ-233 (T-476): con el mismo texto y el mismo dato guardado, una cita de OTRO ítem del Portal no es
    literal: el ítem de la cita tiene que ser el de la fila de datos del procedimiento (una cita no se
    modifica: lo que cambia es el ítem de la fila de datos)."""
    value = {"leida": True, "items": [item(1, ELECTRONIC)]}
    cite = _saved_cite(rows, offer, procedure, portal, value)
    assert ev._portal_cite_is_literal(cite, offer)
    other = _other_item(portal)
    save_requirements(procedure, other, value)
    assert cite.portal_item_id != other.pk
    assert not ev._portal_cite_is_literal(cite, offer)
    save_requirements(procedure, portal, value)
    assert ev._portal_cite_is_literal(cite, offer)
