"""Volcado del HTML de las pantallas donde aparece un punto (verificación conjunta de T-430, T-431 y
T-432; REQ-221).

Sirve para comparar, con la función apagada, el HTML de la rama con el de `main`: el mismo archivo se
corre sobre las dos versiones del código y escribe lo que ve cada rol en la carpeta de
`VERLOTE_OUT`. No depende de `evaluon.second_pass`, así corre igual sobre `main`. Sin esa variable
de entorno no hace nada. Datos inventados (P4).
"""

import os
import re
from pathlib import Path

import pytest
from django.urls import reverse

from tests.accounts.test_session import TEST_PASSWORD
from tests.journey.test_pantallas_028a import con_nse  # noqa: F401  (fixture)

pytestmark = [pytest.mark.django_db,
              pytest.mark.skipif(not os.environ.get("VERLOTE_OUT"), reason="sin carpeta de salida")]


def normalized(html):
    html = re.sub(r'name="csrfmiddlewaretoken" value="[^"]*"', 'name="csrfmiddlewaretoken" value="X"', html)
    html = re.sub(r'nonce="[^"]*"', 'nonce="N"', html)
    return html


def dump(client, user, label, con_nse, who):
    assert client.login(username=user.username, password=TEST_PASSWORD)
    pk = con_nse.procedure.pk
    offer, req = con_nse.offers[0], con_nse.formal[0]
    urls = {
        "evaluacion": reverse("expedientes:evaluacion", args=[pk]),
        "cuadro": reverse("expedientes:cuadro", args=[pk]) + f"?celda={offer.pk}-{req.pk}",
        "punto": reverse("expedientes:s4_par", args=[pk, offer.pk, req.pk]),
        "ficha_por_hacer": reverse("expedientes:evaluacion", args=[pk]) + "?ph=1",
    }
    out = Path(os.environ["VERLOTE_OUT"]) / label
    out.mkdir(parents=True, exist_ok=True)
    for name, url in urls.items():
        client.get(url)  # el aviso de pedidos terminados se muestra una sola vez
        response = client.get(url)
        (out / f"{who}-{name}.html").write_text(
            f"{response.status_code}\n" + normalized(response.content.decode()), encoding="utf-8")


def test_dump(client, con_nse, operator_user, request):
    label = os.environ.get("VERLOTE_LABEL", "x")
    dump(client, con_nse.user, label, con_nse, "evaluador")
    client.logout()
    dump(client, operator_user, label, con_nse, "operador")
