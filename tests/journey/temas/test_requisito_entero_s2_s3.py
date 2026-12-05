"""REQ-192 (T-379): la matriz (sección 2) y la ficha de la oferta (sección 3) muestran el requisito
con su oración y su punto. Material inventado (P4)."""

import re

import pytest
from django.urls import reverse

from tests.accounts.test_session import TEST_PASSWORD
from tests.journey.temas.test_s2_matriz import two_versions  # noqa: F401  (fixture)
from tests.journey.temas.test_s3_ficha import found_entry, sheet, tab  # noqa: F401  (fixtures)
from tests.journey.test_requisito_entero import fragmentar, oracion_en
from tests.offers.conftest import (  # noqa: F401  (fixtures)
    _no_minimum_rerank_score,
    script,
)

pytestmark = pytest.mark.django_db


def test_la_matriz_muestra_la_oracion_y_deja_marcada_la_cita_que_se_valida(client, procedure,
                                                                            two_versions,
                                                                            operator_user):
    """REQ-192: en la sección 2 la fila lleva la oración con su punto; el resaltado queda aunque la
    cita sea toda la oración (es lo que se valida)."""
    draft, _ = two_versions
    requisito = draft.requirements.filter(category="formal").order_by("number").first()
    fragmentar(requisito, texto="7.3. Resma de papel A4.", fragmento="Resma de papel A4.",
               label="7.3.")
    assert client.login(username=operator_user.username, password=TEST_PASSWORD)
    html = client.get(reverse("expedientes:pliego", args=[procedure.pk])).content.decode()
    fila = re.search(rf'<tr class="fila-req" data-numero="{requisito.number}".*?</tr>', html,
                     re.S).group(0)
    assert '<span class="rq-punto">punto 7.3</span>' in fila
    assert "<mark>Resma de papel A4.</mark>" in fila


def test_la_ficha_de_la_oferta_muestra_la_oracion_del_requisito(client, procedure, offer, sheet,
                                                                 operator_user):
    """REQ-192: en la ficha de una oferta (sección 3) el requisito va con su oración y su punto."""
    entrada = found_entry(sheet)
    fragmentar(entrada.requirement)
    assert client.login(username=operator_user.username, password=TEST_PASSWORD)
    html = client.get(tab(procedure, offer)).content.decode()
    fila = html.split(f'id="fila-{entrada.pk}"', 1)[1].split("</tr>", 1)[0]
    oracion_en(fila)
