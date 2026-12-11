"""Verificación plena de T-500 (feature 035; REQ-253 a REQ-257): pruebas de aceptación y de borde que no escribió
el desarrollador. Datos inventados (P4); el modelo se simula: ninguna prueba llama a una IA real."""

import dataclasses
import json

import pytest
from django.contrib.auth import get_user_model
from django.test import RequestFactory
from django.urls import reverse

from evaluon.accounts import permissions
from evaluon.assessment import models as am
from evaluon.journey import cuenta, memo
from evaluon.journey.evi import pantallas, preguntas, punto
from evaluon.journey.temas import s4_propuesta
from evaluon.offers import evaluation
from tests.journey.proceso.conftest import caso_varios_en_curso  # noqa: F401  (fixture)
from tests.journey.proceso.test_portada import entrar
from tests.journey.test_evi_035 import eventos, panel, pedido, preguntar, puntos_de, responde
from tests.journey.test_opinion_028 import CONSTANCIA, caso, pagina, punto as punto_de_prueba  # noqa: F401
from tests.journey._evidencia import paso_de_lectura
from tests.offers.conftest import make_offer

pytestmark = pytest.mark.django_db


def _resultado_de(texto):
    return [linea.split("Resultado: ", 1)[1] for linea in texto.splitlines() if linea.startswith("Resultado: ")]


def test_req255_el_resultado_que_recibe_el_modelo_es_el_de_la_pantalla_en_cada_estado(
        client, caso_varios_en_curso, fake_generation):
    """REQ-255: para cada estado presente (cumple, para revisar, espera un documento, no cumple) el «Resultado:»
    del pedido es el nombre que muestra la ficha del punto y el de la cuenta."""
    caso_ = caso_varios_en_curso
    entrar(client, caso_.user)
    vistos = set()
    for p in puntos_de(caso_):
        if p.estado in vistos and p.numero_oferta != 1:
            continue
        vistos.add(p.estado)
        responde(fake_generation)
        preguntar(client, caso_, f"¿Qué pasa con el requisito {p.requisito.number} de la oferta {p.numero_oferta}?")
        texto = pedido(fake_generation)
        bloque = texto.split(f"Punto: requisito {p.requisito.number} de la Oferta {p.numero_oferta}", 1)[1]
        assert bloque.split("Resultado: ", 1)[1].splitlines()[0] == p.estado_nombre
        request = RequestFactory().get("/")
        request.user = caso_.user
        with memo.scope(), permissions.viewing(caso_.user):
            ficha = s4_propuesta.par_context(request, caso_.procedure, p.oferta.pk, p.requisito.pk)
        nombre_ficha = ficha["opinion"].summary.name
        assert nombre_ficha == p.estado_nombre or f"Nombre del resultado en la ficha del punto: {nombre_ficha}" in texto
    assert {"cumple", "revisar", "espera"} <= vistos, vistos


def test_req255_un_probable_llega_con_el_nombre_de_la_ficha(caso, client, fake_generation):
    """REQ-255: «Probablemente cumple» en el pedido y en la ficha, el mismo nombre."""
    result = punto_de_prueba(caso, "constancia de inscripción", am.Outcome.NO_DETERMINADO, am.Doubt.SIN_CORROBORAR,
                             explanation="Texto libre del modelo.")
    paso_de_lectura(caso, result, "constancia.pdf", CONSTANCIA)
    responde(fake_generation)
    numero = result.requirement.number
    preguntar(client, caso, f"requisito {numero} de la oferta {caso.offer.number}")
    assert _resultado_de(pedido(fake_generation)) == ["Probablemente cumple"]
    ficha = client.get(reverse("expedientes:s4_par", args=[caso.procedure.pk, caso.offer.pk, result.requirement.pk]))
    assert "Probablemente cumple" in ficha.content.decode()


def test_req257_numeros_no_enteros_o_enormes_no_rompen(client, caso_varios_en_curso, fake_generation):
    """REQ-257/254: números gigantes, ceros, negativos, decimales y letras en la pregunta o en los parámetros."""
    caso_ = caso_varios_en_curso
    entrar(client, caso_.user)
    responde(fake_generation)
    for pregunta in ("requisito 99999999999999999999 de la oferta 0", "requisito 0", "requisito -3 oferta 1.5",
                     "punto 1,2,3,4,5,6,7,8,9,10,11,12 de la oferta 1 y 2", "oferta 1 requisito"):
        assert preguntar(client, caso_, pregunta).status_code == 200
    for ruta, req, ofe in (("s4_par", "1.5", "x"), ("s4_par", "٣", "١"), ("s4_par", "-1", "0"),
                           ("s4_par", "9" * 30, "1"), ("s4_par", "", "")):
        assert preguntar(client, caso_, "¿Qué es una subsanación?", ruta=ruta, requisito=req, oferta=ofe
                         ).status_code == 200
        assert panel(client, caso_, ruta=ruta, requisito=req, oferta=ofe)


def test_req257_un_punto_de_otro_procedimiento_no_se_filtra(client, caso_varios_en_curso, fake_generation, expected,
                                                              evaluator_user, operator_user):
    """REQ-254/255: el requisito y la oferta de OTRO procedimiento (por la ruta de la ficha o nombrados en la
    pregunta) no traen ningún punto ni dato de ese procedimiento."""
    caso_ = caso_varios_en_curso
    otro, _ = evaluation.build_case(evaluator_user, dataclasses.replace(
        expected, offers=[], matrix={**expected.matrix, "procedimiento": "OTRO-INVENTADO-1"}))
    assert otro.pk != caso_.procedure.pk
    oferta_ajena = make_offer(otro, operator_user, "Ajena Inventada", {"oferta.pdf": ["Texto ajeno inventado."]})
    requisito_ajeno = otro.matrix_versions.get(number=1).requirements.first()
    entrar(client, caso_.user)
    responde(fake_generation)
    preguntar(client, caso_, "¿Qué es una subsanación?", ruta="s4_par", requisito=requisito_ajeno.pk,
              oferta=oferta_ajena.pk)
    texto = pedido(fake_generation)
    assert "Punto: requisito" not in texto and "Ajena" not in texto and "ajeno" not in texto
    assert "CUENTA POR OFERTA" in texto
    assert eventos()[-1].detail["points"] == []
    # mezcla: requisito propio con oferta ajena, y al revés
    p = puntos_de(caso_)[0]
    for rq, of in ((p.requisito.pk, oferta_ajena.pk), (requisito_ajeno.pk, p.oferta.pk)):
        preguntar(client, caso_, "¿Y este punto?", ruta="s4_par", requisito=rq, oferta=of)
        assert "Punto: requisito" not in pedido(fake_generation)
    html = panel(client, caso_, ruta="s4_par", requisito=requisito_ajeno.pk, oferta=oferta_ajena.pk)
    assert "Ajena" not in html


def test_req255_tope_de_seis_puntos_con_requisito_y_oferta_en_listas(client, caso_varios_en_curso, fake_generation):
    caso_ = caso_varios_en_curso
    entrar(client, caso_.user)
    responde(fake_generation)
    preguntar(client, caso_, "los requisitos 1, 2, 3, 4, 5, 6, 7, 8, 9, 10 de las ofertas 1 y 2")
    texto = pedido(fake_generation)
    assert texto.count("Punto: requisito") <= punto.MAX_PUNTOS
    assert len(eventos()[-1].detail["points"]) <= punto.MAX_PUNTOS
    assert len(texto.split(punto.TITULO_PUNTOS, 1)[1]) < punto.MAX_CARACTERES + 6000  # acotado


def test_req256_sin_sesion_no_hay_punto_ni_pedido(client, caso_varios_en_curso, fake_generation):
    """Sin sesión, la pregunta no llega al modelo ni trae ningún punto."""
    p = puntos_de(caso_varios_en_curso)[0]
    respuesta = preguntar(client, caso_varios_en_curso, f"requisito {p.requisito.number} de la oferta 1")
    assert respuesta.status_code in (302, 401, 403)
    assert fake_generation.calls == []


def test_req256_el_usuario_sin_rol_recibe_lo_mismo_que_ve_en_el_panel(client, caso_varios_en_curso, fake_generation,
                                                                       no_commission_user):
    """Mismo permiso que ver el panel: si el panel responde 200, el punto llega; si no, 403 sin llamar al modelo."""
    caso_ = caso_varios_en_curso
    entrar(client, no_commission_user)
    url = reverse("expedientes:evi_procedimiento", args=[caso_.procedure.pk])
    estado_panel = client.get(url).status_code
    responde(fake_generation)
    p = puntos_de(caso_)[0]
    estado_preguntar = preguntar(client, caso_, f"requisito {p.requisito.number} de la oferta 1").status_code
    assert estado_panel == estado_preguntar == 200
    assert "Punto: requisito" in pedido(fake_generation)


@pytest.mark.parametrize("nombre,textos", [
    ("Ñandú Construcciones S.R.L.", ["ÑANDÚ CONSTRUCCIONES SRL", "ñandú_construcciones_srl.pdf", "nandu_construcciones_srl.pdf",
                                      "Ñandú Construcciones S. R. L.", "Ñandú Construcciones"]),
    ("Pérez y Hermanos S.A.", ["Pérez y Hermanos SA", "perez_y_hermanos.pdf", "PÉREZ Y HERMANOS"]),
    ("Acme Obras SRL", ["ACME OBRAS", "acme-obras-garantia.pdf", "Acme  Obras", "acme obras s.r.l."]),
    ("Güemes & Cía. S.A.", ["Güemes & Cía.", "Güemes & Cía. S.A."]),
])
def test_req256_variantes_de_nombre_que_se_escapan(monkeypatch, nombre, textos):
    """REQ-256: informa cada variante que el anonimizador deja pasar (sin afirmar cuáles deberían cubrirse)."""
    class Oferta:
        def __init__(self, bidder, number):
            self.bidder, self.number = bidder, number
    monkeypatch.setattr(punto.memo, "offers", lambda procedure: [Oferta(nombre, 1)])
    anonimizar = punto._anonimizador(None)
    escapadas = [t for t in textos if "Oferta 1" not in anonimizar(t)]
    assert not escapadas, f"{nombre!r}: se escapan {escapadas}"


def test_req257_el_registro_guarda_points_y_screen_aunque_no_haya_punto(client, caso_varios_en_curso, fake_generation):
    caso_ = caso_varios_en_curso
    entrar(client, caso_.user)
    responde(fake_generation)
    preguntar(client, caso_, "¿Qué es una subsanación?", ruta="cuadro")
    detalle = eventos()[-1].detail
    assert detalle["screen"] == "cuadro" and detalle["points"] == [] and detalle["prompt_version"] == "evi-v2"
    json.dumps(detalle)
