"""El pliego general y su disposición, que el Portal lista y no deja bajar, ya están en la normativa del
sistema y no «faltan» (feature 031, T-460; REQ-227). Todo inventado (P4): la página del Portal es un HTML
mínimo con la sección de condiciones generales."""

import hashlib

import pytest
from django.urls import reverse

from evaluon.journey import cuenta, memo, pliego_simple
from evaluon.journey.temas import s2_documentos
from evaluon.portal import models as p
from tests.journey.proceso.test_portada import entrar
from tests.journey.temas.test_s2_t338 import (  # noqa: F401  (fixtures y datos)
    DISPOSITION,
    ERROR_SCREEN,
    GENERAL,
    listed,
    plain,
)
from tests.journey.temas.test_s2_matriz import two_versions  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db

PAGINA = f"""<html><body>
<table id="ctl00_CPH1_UCVistaPreviaPliego_UCCondicionesGenerales_gvCondicionesGenerales"><tbody>
<tr><td>{GENERAL}</td><td></td><td>01/02/2023</td>
<td><a id="x_lnkPliego" href="javascript:__doPostBack('t1','a1')">ver</a>
<a id="x_lnkDisposicion" href="javascript:__doPostBack('t2','a2')">ver</a></td></tr>
</tbody></table></body></html>""".encode()

FRASE_NORMATIVA = ("el Portal lista 2 más, el pliego general y su disposición, que ya están en la "
                   "normativa del sistema")


def guardar_pagina(link):
    p.PortalPage.objects.create(link=link, exploration=1, kind=p.PageKind.PROCESO, url=link.url,
                                sha256=hashlib.sha256(PAGINA).hexdigest(), content=PAGINA)


@pytest.fixture
def norma_general(make_norm):
    return make_norm(number="32", year=2023, issuer="SDG ADF")


def docs(evaluator_user, procedure):
    with memo.scope():
        return cuenta.of_procedure(evaluator_user, procedure).docs_pliego


def test_req227_con_la_norma_en_la_base_los_dos_no_faltan(
        procedure, matrix, listed, norma_general, evaluator_user):  # noqa: F811
    """REQ-227: la sección de condiciones generales del Portal y la norma en la base: no faltan."""
    guardar_pagina(listed)
    d = docs(evaluator_user, procedure)
    assert (d.listados, d.faltan, d.normativa) == (1, 0, 2)
    assert pliego_simple.frase_documentos(d) == f"Pliego, 0 anexos, 0 circulares; {FRASE_NORMATIVA}"


def test_req227_sin_la_norma_en_la_base_siguen_faltando(
        procedure, matrix, listed, evaluator_user):  # noqa: F811
    """REQ-227: si la base de normativa no la tiene, no se dice que está."""
    guardar_pagina(listed)
    d = docs(evaluator_user, procedure)
    assert (d.listados, d.faltan, d.normativa) == (3, 2, 0)


def test_req227_sin_la_pagina_guardada_siguen_faltando(
        procedure, matrix, listed, norma_general, evaluator_user):  # noqa: F811
    """REQ-227: sin el dato del Portal (la sección) no se adivina por el nombre."""
    d = docs(evaluator_user, procedure)
    assert (d.faltan, d.normativa) == (2, 0)


def test_req227_mixto_lo_que_falta_se_sigue_diciendo(
        procedure, matrix, listed, norma_general, evaluator_user):  # noqa: F811
    """REQ-227: un documento de otra sección que no bajó sigue faltando, con su llamado a subirlo."""
    guardar_pagina(listed)
    propuesta = listed.proposals.get()
    propuesta.anomalies = propuesta.anomalies + [
        {"parte": "documento «Anexo inventado»", "motivo": ERROR_SCREEN}]
    propuesta.save()
    d = docs(evaluator_user, procedure)
    assert (d.listados, d.faltan, d.normativa) == (2, 1, 2)
    assert pliego_simple.frase_documentos(d) == (
        "Pliego, 0 anexos, 0 circulares; el Portal lista 2: faltan 1; "
        "el pliego general y su disposición ya están en la normativa del sistema")


def test_req227_las_pantallas_dicen_lo_mismo(
        client, procedure, matrix, listed, norma_general, evaluator_user):  # noqa: F811
    """REQ-227: portada y pestaña dicen la frase nueva; la lista de documentos dice que no hace falta
    subirlos y no los cuenta como faltantes."""
    guardar_pagina(listed)
    entrar(client, evaluator_user)
    portada = plain(client.get(reverse("expedientes:portada", args=[procedure.pk])).content.decode())
    pestana = client.get(reverse("expedientes:pliego", args=[procedure.pk])).content.decode()
    for texto in (portada, plain(pestana)):
        assert FRASE_NORMATIVA in texto
        assert "faltan 2" not in texto and "no se pudieron bajar" not in texto
    assert plain(pestana).count("Está en la normativa del sistema: no hace falta subirlo") == 2
    assert s2_documentos.not_downloaded(procedure) == []
