"""El panel del par (Cuadro de cumplimiento y página del par) muestra la pregunta sola y separa lo
que el pliego pide, lo que la oferta dice y lo que el sistema propone (feature 024, REQ-185).
Material inventado (P4)."""

import pytest
from django.urls import reverse

from evaluon.assessment import models as am
from tests.assessment.test_matrix import decide
from tests.assessment.test_result_fundamento import PAGE_URL, make_portal_item
from tests.journey.proceso.conftest import caso_varios_en_curso  # noqa: F401  (fixture)
from tests.journey.proceso.test_cuadro import entrar, url_de

pytestmark = pytest.mark.django_db

PREGUNTA = "¿El certificado presentado está vigente a la fecha de apertura?"
TEXTO = ("Requisito 1: «Presentar el certificado vigente».\n"
         "Conclusión del sistema: no se pudo determinar si el certificado está vigente.\n"
         "Texto de la oferta: «Certificado emitido el 01/01/2020» (oferta.pdf, página 1).\n"
         f"{PREGUNTA} Responder con la fecha de vencimiento.")


def _caso(caso, con_pregunta=True):
    """Un par «cumple» de la oferta 1, con o sin una pregunta abierta en el formato de cuatro
    renglones. Las preguntas no se modifican: se crea una nueva."""
    offer = caso.offers[0]
    result = min((r for r in caso.resultados[offer.pk].values() if r.outcome == am.Outcome.CUMPLE),
                 key=lambda r: r.requirement_id)
    question = None
    if con_pregunta:
        question = am.Question.objects.create(
            procedure=caso.procedure, requirement=result.requirement, offer=offer, result=result,
            text=TEXTO, reason="externo")
    return offer, result.requirement, question


def _cuadro(client, caso, offer, req, extra=""):
    entrar(client, caso.user)
    html = client.get(url_de(caso.procedure, f"?celda={offer.pk}-{req.pk}{extra}")).content.decode()
    return html[html.index('id="cu-panel"'):], html


def _par(client, caso, offer, req):
    entrar(client, caso.user)
    url = reverse("expedientes:s4_par", args=[caso.procedure.pk, offer.pk, req.pk])
    return client.get(url).content.decode()


def _caja(html, clase):
    """El texto de la caja `.fte.<clase>`: de su apertura a su cierre."""
    start = html.index(f'<section class="fte {clase}')
    return html[start:html.index("</section>", start)]


def _pantallas(client, caso, offer, req):
    panel, _ = _cuadro(client, caso, offer, req)
    return {"cuadro": panel, "par": _par(client, caso, offer, req)}


def test_la_pregunta_sale_sola_bajo_su_rotulo_con_enlace_para_responder(client, caso_varios_en_curso):
    """REQ-185: sin el párrafo de cuatro renglones; la pregunta una sola vez bajo «Se le pregunta a
    la Comisión», con su nota y el enlace a su ficha, en el panel del cuadro y en la página del par."""
    offer, req, question = _caso(caso_varios_en_curso)
    for nombre, html in _pantallas(client, caso_varios_en_curso, offer, req).items():
        assert "Conclusión del sistema:" not in html, nombre
        assert "Texto de la oferta:" not in html, nombre
        assert "Pregunta abierta a la Comisión" not in html, nombre
        assert html.count("Se le pregunta a la Comisión") == 1, nombre
        assert html.count(PREGUNTA) == 1, nombre
        assert f'<h4 class="par-q">{PREGUNTA}</h4>' in html, nombre
        assert '<p class="par-nota">Responder con la fecha de vencimiento.</p>' in html, nombre
        enlace = reverse("expedientes:evaluacion", args=[caso_varios_en_curso.procedure.pk])
        assert f'<a href="{enlace}#preg-{question.pk}">Responder en Preguntas a la Comisión</a>' in html
        # Va después de «Estado» y antes de las cajas de las fuentes.
        assert html.index("<h3>Estado</h3>") < html.index("Se le pregunta") < html.index("fte-pliego")


def test_un_texto_de_un_solo_renglon_es_el_titulo_entero(client, caso_varios_en_curso):
    """REQ-185: si el texto guardado no tiene el formato de cuatro renglones, es el título."""
    question = caso_varios_en_curso.preguntas[0]
    offer, req = question.offer, question.requirement
    for nombre, html in _pantallas(client, caso_varios_en_curso, offer, req).items():
        assert '<h4 class="par-q">¿El documento presentado está vigente?</h4>' in html, nombre
        assert "par-nota" not in html, nombre
        assert f"#preg-{question.pk}" in html, nombre


def test_sin_pregunta_abierta_no_hay_bloque_de_pregunta(client, caso_varios_en_curso):
    """REQ-185: sin pregunta abierta no se dibuja el bloque ni su rótulo."""
    offer, req, _ = _caso(caso_varios_en_curso, con_pregunta=False)
    for nombre, html in _pantallas(client, caso_varios_en_curso, offer, req).items():
        assert "Se le pregunta a la Comisión" not in html, nombre
        assert "par-pregunta" not in html and "Responder en Preguntas" not in html, nombre


def test_los_tres_rotulos_y_lo_que_va_en_cada_caja(client, caso_varios_en_curso):
    """REQ-185: un rótulo por fuente; el punto del pliego en la caja del pliego, las citas con su
    documento y página en la de la oferta, la explicación y las condiciones en la del sistema."""
    offer, req, _ = _caso(caso_varios_en_curso)
    result = am.Result.objects.get(offer=offer, requirement=req)
    for nombre, html in _pantallas(client, caso_varios_en_curso, offer, req).items():
        for clase in ("m-pliego", "m-oferta", "m-sistema"):
            assert html.count(f'class="marca {clase}"') == 1, (nombre, clase)
        for rotulo in ("El pliego pide", "La oferta dice", "El sistema propone"):
            assert f"</svg>{rotulo}</span>" in html, (nombre, rotulo)
        assert html.count("<h3>Lo que exige el pliego</h3>") == 0
        pliego, oferta, sistema = (_caja(html, c) for c in ("fte-pliego", "fte-oferta", "fte-sistema"))
        assert "Punto del pliego" in pliego and "Matriz versión" in pliego, nombre
        assert "oferta.pdf · página 1" in oferta and 'class="cita"' in oferta, nombre
        assert "Punto del pliego" not in oferta and "oferta.pdf" not in pliego, nombre
        assert "/original" in oferta or "document_original" in oferta or "<a href" in oferta, nombre
        assert "No es texto del pliego ni de la oferta. Decide la Comisión." in sistema, nombre
        assert "Explicación del sistema" not in html, nombre
        assert (result.explanation or "sin explicación") in sistema, nombre
        assert "fte-result" in sistema and result.get_outcome_display() in sistema, nombre


def test_el_dato_del_portal_va_en_la_caja_de_la_oferta_con_su_fuente(client, caso_varios_en_curso):
    """REQ-185: el dato del Portal figura dentro de «La oferta dice», con su origen."""
    caso = caso_varios_en_curso
    offer, req, _ = _caso(caso)
    result = am.Result.objects.get(offer=offer, requirement=req)
    am.Citation.objects.create(
        result=result, order=9, kind=am.CitationKind.PORTAL, label="Portal: acta de apertura",
        portal_item=make_portal_item(caso.procedure, caso.user), portal_kind=am.PortalKind.GARANTIA,
        text="Garantía: tipo inventado, monto 1000.00")
    for nombre, html in _pantallas(client, caso, offer, req).items():
        oferta = _caja(html, "fte-oferta")
        assert "Dato del Portal: Garantía: tipo inventado, monto 1000.00" in oferta, nombre
        assert f'<a href="{PAGE_URL}">página del Portal</a>' in oferta, nombre
        assert "Dato del Portal" not in _caja(html, "fte-pliego"), nombre


def test_la_caja_del_sistema_dice_lo_que_propuso_aunque_la_comision_corrija(
        client, caso_varios_en_curso):
    """REQ-185: la caja se tiñe y nombra el resultado de origen; una corrección de la Comisión no
    lo cambia (la corrección se ve en «Estado»)."""
    caso = caso_varios_en_curso
    offer, req, _ = _caso(caso)
    result = am.Result.objects.get(offer=offer, requirement=req)
    antes = {n: _caja(h, "fte-sistema") for n, h in _pantallas(client, caso, offer, req).items()}
    decide(caso.user, result, am.Action.CORREGIR, outcome_after=am.Outcome.NO_CUMPLE,
           note="La constancia no alcanza.")
    for nombre, html in _pantallas(client, caso, offer, req).items():
        sistema = _caja(html, "fte-sistema")
        assert result.get_outcome_display() in sistema, nombre
        assert 'fte-sistema r-cumple"' in sistema, nombre
        assert sistema == antes[nombre], nombre
        assert "La constancia no alcanza." in html, nombre  # la corrección se ve fuera de la caja


def test_sin_original_las_citas_siguen_sin_enlace(client, caso_varios_en_curso):
    """REQ-185: quien no tiene rol de la Comisión ve el documento y la página sin enlace al original
    (y el panel no trae acciones)."""
    caso = caso_varios_en_curso
    offer, req, _ = _caso(caso)
    caso.user.commission_role = ""
    caso.user.save()
    panel, _ = _cuadro(client, caso, offer, req)
    oferta = _caja(panel, "fte-oferta")
    assert "oferta.pdf · página 1" in oferta and "document_original" not in oferta
    assert "<a href" not in oferta


def test_los_formularios_conservan_action_desde_y_filtro(client, caso_varios_en_curso):
    """REQ-185: las acciones quedan debajo de la caja del sistema, con los mismos formularios."""
    caso = caso_varios_en_curso
    offer, req, _ = _caso(caso)
    result = am.Result.objects.get(offer=offer, requirement=req)
    accion = reverse("expedientes:s4_decidir", args=[caso.procedure.pk, result.pk])
    panel, _ = _cuadro(client, caso, offer, req, "&filtro=a-decidir")
    assert panel.count(f'action="{accion}"') == 3
    assert panel.count('name="desde" value="cuadro"') == 3
    assert panel.count('name="filtro" value="a-decidir"') == 3
    assert 'id="cu-decidir"' in panel
    assert panel.index("</section>", panel.index("fte-sistema")) < panel.index('id="cu-decidir"')
    par = _par(client, caso, offer, req)
    assert par.count(f'action="{accion}"') == 3
    assert par.count('name="desde" value="par"') == 3 and 'id="cu-decidir"' not in par


def test_las_dos_pantallas_cargan_la_hoja_de_las_fuentes(client, caso_varios_en_curso):
    """REQ-185: `fuentes.css` se carga en el Cuadro y en la página del par."""
    offer, req, _ = _caso(caso_varios_en_curso)
    _, cuadro = _cuadro(client, caso_varios_en_curso, offer, req)
    par = _par(client, caso_varios_en_curso, offer, req)
    assert "journey/fuentes.css" in cuadro and "journey/fuentes.css" in par


def _con_norma(caso, texto, make_norm, make_document, make_reading, order=8):
    offer, req, _ = _caso(caso)
    unit = make_reading(make_document(make_norm()), [("art-1", "Artículo 1. Texto.")]
                        ).units_by_key["art-1"]
    result = am.Result.objects.get(offer=offer, requirement=req)
    am.Citation.objects.create(result=result, order=order, kind=am.CitationKind.NORMA,
                               norm_unit=unit, label="Norma inventada, art. 7", text=texto)
    return offer, req


def test_una_cita_de_norma_larga_muestra_su_comienzo_y_el_resto_va_plegado(
        client, caso_varios_en_curso, make_norm, make_document, make_reading):
    """REQ-185: la cita larga muestra su comienzo y «Ver toda la cita (N caracteres)» abre el texto
    entero (que sigue en la página); el rótulo queda a la vista; una cita corta no se pliega."""
    larga = " ".join(f"palabra{n}" for n in range(300))
    offer, req = _con_norma(caso_varios_en_curso, larga, make_norm, make_document, make_reading)
    for nombre, html in _pantallas(client, caso_varios_en_curso, offer, req).items():
        bloque = html[html.index("<h3>Normativa y respuestas de la Comisión</h3>"):
                      html.index('id="par-historial"')]
        assert f"Ver toda la cita ({len(larga)} caracteres)" in bloque, nombre
        antes = bloque[:bloque.index("<details")]
        assert "palabra0 palabra1" in antes and "palabra299" not in antes, nombre
        pliegue = bloque[bloque.index("<details"):bloque.index("</details>")]
        assert larga in pliegue, nombre
        assert bloque.index("</details>") < bloque.index("Norma inventada, art. 7"), nombre


def test_una_cita_de_norma_corta_no_se_pliega(
        client, caso_varios_en_curso, make_norm, make_document, make_reading):
    """REQ-185: una cita corta se muestra entera, sin «Ver toda la cita»."""
    offer, req = _con_norma(caso_varios_en_curso, "Artículo 7. Texto breve inventado.", make_norm,
                            make_document, make_reading)
    for nombre, html in _pantallas(client, caso_varios_en_curso, offer, req).items():
        assert "Artículo 7. Texto breve inventado." in html, nombre
        assert "Ver toda la cita" not in html, nombre
        assert "Norma inventada, art. 7" in html, nombre


def test_la_normativa_va_despues_de_la_propuesta_del_sistema_y_sus_acciones(
        client, caso_varios_en_curso, make_norm, make_document, make_reading):
    """REQ-185: orden Estado, pregunta, pliego, oferta, sistema con sus acciones, normativa e
    historial; el título «Propuesta del sistema» ya no está sobre la caja."""
    offer, req = _con_norma(caso_varios_en_curso, "Artículo 7. Breve.", make_norm,
                            make_document, make_reading)
    for nombre, html in _pantallas(client, caso_varios_en_curso, offer, req).items():
        orden = [html.index(x) for x in (
            "<h3>Estado</h3>", "Se le pregunta a la Comisión", "fte fte-pliego", "fte fte-oferta",
            "fte fte-sistema", 'class="bloque-pie acciones-fila"',
            "<h3>Normativa y respuestas de la Comisión</h3>", 'id="par-historial"')]
        assert orden == sorted(orden), nombre
        assert "<h3>Propuesta del sistema</h3>" not in html, nombre
