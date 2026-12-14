"""«Ofertas» en la vista simple (feature 031, T-444; REQ-230, REQ-231, REQ-232). Procedimiento
INVENTADO de `test_por_hacer` (2 ofertas, 9 requisitos, 18 puntos) y una tercera oferta sin evaluar. P4."""

import hashlib
import re
from html import unescape

import pytest
from django.urls import reverse
from django.utils.html import escape
from django.utils import timezone

from evaluon.journey import control, cuenta, ofertas_simple, resumen_evaluador
from evaluon.offers import models as om
from evaluon.portal import models as pm
from evaluon.tenders import models as m
from evaluon.tenders.services import matrix_page
from tests.journey.proceso.conftest import _oferta_con_documentos, _total_del_acta
from tests.journey.proceso.test_portada import entrar
from tests.journey.test_por_hacer import caso  # noqa: F401

pytestmark = pytest.mark.django_db

CAMPOS = ("Documentos leídos", "Hoja de compliance", "Informe técnico")


def ofertas(client, caso, query=""):  # noqa: F811
    entrar(client, caso.user)
    respuesta = client.get(reverse("expedientes:ofertas", args=[caso.procedure.pk]) + query)
    assert respuesta.status_code == 200
    return respuesta.content.decode()


def tarjetas(html):
    """El HTML de cada tarjeta, por número de oferta."""
    return {int(n): cuerpo for n, cuerpo in
            re.findall(r'<article class="os-tarjeta" id="oferta-(\d+)".*?>(.*?)</article>', html, re.S)}


def texto(html):
    return " ".join(re.sub(r"<[^>]+>", " ", html).split())


def arriba(html):
    """Lo que se ve antes de los detalles de siempre."""
    return html[html.index('data-pieza="ofertas"'):html.index('class="rv-detalles"')]


def sumar_documento(oferta, kind, nombre):
    sha = hashlib.sha256(f"{nombre}-{oferta.pk}".encode()).hexdigest()
    documento = om.Document.objects.create(
        offer=oferta, title=nombre, file_name=nombre, file_format="pdf", file_size=1,
        file_sha256=sha, loaded_by=oferta.created_by, kind=kind)
    om.DocumentFile.objects.create(document=documento, content=b"%PDF-sintetico")
    return documento


def test_req230_una_tarjeta_por_oferta_con_los_mismos_campos_en_el_mismo_orden(client, caso):  # noqa: F811
    """REQ-230: una tarjeta por oferta; cada una con lo mismo y en el mismo orden."""
    html = ofertas(client, caso)
    por_oferta = tarjetas(html)
    assert sorted(por_oferta) == [1, 2]
    for numero, cuerpo in por_oferta.items():
        assert re.findall(r"<h3[^>]*>(.*?)</h3>", cuerpo) == [f"Oferta {numero}"]
        orden = [cuerpo.index(f"<dt>{campo}</dt>") for campo in CAMPOS]
        assert orden == sorted(orden)
        assert cuerpo.index('class="os-oferente"') < cuerpo.index('class="os-precio"') < orden[0]
        assert cuerpo.index("<dl") < cuerpo.index('class="os-acciones"')
    assert "Oferente A Sintético" in por_oferta[1] and "Oferente B Sintético" in por_oferta[2]


def test_req230_los_numeros_de_las_tarjetas_son_los_de_la_cuenta(client, caso):  # noqa: F811
    """REQ-230, REQ-231: cumple, para revisar y esperan salen de `cuenta`, cada uno con su enlace."""
    html = ofertas(client, caso)
    c = cuenta.of_procedure(caso.user, caso.procedure)
    por_oferta = tarjetas(html)
    for o in c.ofertas:
        cuerpo = texto(por_oferta[o.numero])
        assert f"Puntos · {o.total}" in cuerpo
        assert f"{o.docs_leidos} de {o.docs_cargados}" in cuerpo
        for estado in cuenta.ESTADOS:
            url = resumen_evaluador.lista_url(caso.procedure, o.numero, estado)
            assert (f'href="{escape(url)}"' in por_oferta[o.numero]) == bool(o.n(estado))


def test_req231_cada_numero_lleva_a_un_listado_con_esa_cantidad_de_filas(client, caso):  # noqa: F811
    """REQ-231: la cantidad de tarjetas del listado que abre cada enlace es el número."""
    html = ofertas(client, caso)
    c = cuenta.of_procedure(caso.user, caso.procedure)
    enlaces = [unescape(u) for u in re.findall(r'href="([^"]*evaluacion[^"]*estado=[^"]*)"', html)]
    assert enlaces
    vistos = 0
    for o in c.ofertas:
        for estado in cuenta.ESTADOS:
            if not o.n(estado):
                continue
            url = resumen_evaluador.lista_url(caso.procedure, o.numero, estado)
            assert url in enlaces
            lista = client.get(url.split("#")[0]).content.decode()
            assert len(re.findall(r'<article class="dec [^"]*"[^>]*id="punto-', lista)) == o.n(estado)
            vistos += 1
    assert vistos >= 4  # ya son cinco estados por oferta


def test_req230_el_monto_sale_con_formato_de_moneda_argentino(client, caso):  # noqa: F811
    """REQ-230: «$ 21.750,00», no «21750.00 ARS»."""
    por_oferta = tarjetas(ofertas(client, caso))
    assert '<p class="os-precio">$ 21.750,00</p>' in por_oferta[1]
    assert '<p class="os-precio">$ 23.100,00</p>' in por_oferta[2]
    assert "21750.00" not in "".join(por_oferta.values()) and "ARS" not in "".join(por_oferta.values())


def test_req230_hoja_e_informe_dicen_esta_o_falta_con_sus_palabras(client, caso):  # noqa: F811
    """REQ-230: «está» o «falta», escritos; «Subir la hoja» solo si falta y el usuario puede."""
    sumar_documento(caso.offers[0], om.DocumentKind.COMPLIANCE, "hoja.pdf")
    por_oferta = tarjetas(ofertas(client, caso))
    assert re.search(r"Hoja de compliance</dt>\s*<dd class=\"os-esta\">está</dd>", por_oferta[1])
    assert re.search(r"Hoja de compliance</dt>\s*<dd class=\"os-falta\">falta</dd>", por_oferta[2])
    assert re.search(r"Informe técnico</dt>\s*<dd class=\"os-falta\">falta</dd>", por_oferta[1])
    assert "Subir la hoja" not in por_oferta[1] and "Subir la hoja" in por_oferta[2]


def test_req230_las_acciones_de_cada_tarjeta(client, caso):  # noqa: F811
    """REQ-230: ver documentos, subir la hoja y subir más documentos, dentro de la tarjeta."""
    por_oferta = tarjetas(ofertas(client, caso))
    pid, pk = caso.procedure.pk, caso.offers[1].pk
    acciones = re.findall(r'<a class="btn [^"]*" href="([^"]*)">([^<]*)</a>', por_oferta[2])
    assert [t for _, t in acciones] == ["Ver documentos", "Subir la hoja", "Subir el informe",
                                        "Subir más documentos"]
    # «Subir el informe» (T-455) va a «Evaluación y dictamen», el mismo destino de «Qué falta para dictaminar».
    assert all(f"oferta={pk}" in u and u.startswith("/") for u, t in acciones if t != "Subir el informe")
    assert all(str(pid) in u for u, _ in acciones)
    assert dict((t, u) for u, t in acciones)["Subir el informe"] == resumen_evaluador.informe_url(caso.procedure)


def test_req230_una_oferta_sin_evaluar_lo_dice(client, caso):  # noqa: F811
    """REQ-230: «Todavía sin evaluar», sin números de puntos."""
    _oferta_con_documentos(caso.procedure, caso.user, "Oferente C Sintético")
    por_oferta = tarjetas(ofertas(client, caso))
    assert sorted(por_oferta) == [1, 2, 3]
    assert "Todavía sin evaluar" in por_oferta[3] and "Todavía sin evaluar" not in por_oferta[1]
    assert "para revisar" not in por_oferta[3]
    assert "Sin total cargado" in por_oferta[3]


def test_req230_la_comparacion_de_precios_va_de_menor_a_mayor(client, caso):  # noqa: F811
    """REQ-230: una línea, de la más baja a la más alta, con la diferencia."""
    html = ofertas(client, caso)
    linea = texto(html[html.index('id="os-precios"'):html.index('id="rv-accesos"')])
    assert linea.index("Oferta 1 $ 21.750,00 (la más baja)") < linea.index("Oferta 2 $ 23.100,00 (+6,2 %)")
    assert html.count('id="os-precios"') == 1


def test_req230_sin_dos_totales_no_hay_comparacion(client, caso):  # noqa: F811
    """REQ-230: con un solo total, no hay con qué comparar y la línea no aparece."""
    pm.PortalOfferData.objects.filter(offer=caso.offers[1]).delete()
    html = ofertas(client, caso)
    assert 'id="os-precios"' not in html
    assert "Sin total cargado" in tarjetas(html)[2]


def test_req230_ningun_bloque_se_repite(client, caso):  # noqa: F811
    """REQ-230: cada oferta, la comparación y los accesos salen una sola vez arriba de los detalles."""
    html = arriba(ofertas(client, caso))
    assert html.count('class="os-tarjeta"') == 2
    assert html.count("Accesos directos") == 1 and html.count("Precios, de menor a mayor") == 1
    for numero in (1, 2):
        assert html.count(f"<h3 id=\"os-of-{numero}\">") == 1
    nombres = re.findall(r'<li><a class="btn secundario" href="[^"]*">([^<]*)</a></li>', html)
    assert len(nombres) == len(set(nombres))
    assert not re.search(r"Hoja de compliance.*Hoja de compliance.*Hoja de compliance.*Hoja de compliance"
                         r".*Hoja de compliance", html, re.S)


def test_req230_sin_mosaicos_ni_tablero(client, caso):  # noqa: F811
    """REQ-230: la pestaña no abre con el tablero de mosaicos ni con «Por hacer 0»."""
    html = ofertas(client, caso)
    assert 'class="board"' not in html and 'class="tile ' not in html and 'id="m-' not in html
    assert "Por hacer" not in arriba(html)


def test_req230_los_accesos_directos_llevan_a_los_detalles_de_siempre(client, caso):  # noqa: F811
    """REQ-230: ninguna acción se pierde: cada acceso lleva a su detalle y los demás están en «Más detalle»."""
    html = ofertas(client, caso)
    accesos = html[html.index('id="rv-accesos"'):html.index('class="rv-detalles"')]
    for nombre in ("Fichas opcionales", "Anexos y hojas de compliance", "Circulares",
                   "Ofertas y sus documentos", "Agregar una oferta", "Agregar oferta del acta del Portal",
                   "Más detalle"):
        assert f"<b>{nombre}</b>" in accesos, nombre
    for ident in ("d-s3-ofertas", "d-s3-ficha", "d-s3-anexos", "d-s3-circulares", "d-s3-orden"):
        assert f'id="{ident}"' in html, ident
    mas = html[html.index('id="mas-detalle"'):]
    assert 'id="d-s3-orden"' in mas and 'id="d-s3-ofertas"' not in mas
    # Las acciones de la tabla de ofertas siguen: subir documentos y la hoja de cada oferta.
    assert "s3_ofertas_documentos" in html or "/documentos" in html
    assert html.count('type="file"') >= 3


def test_req230_ver_documentos_abre_la_oferta_con_su_detalle_abierto(client, caso):  # noqa: F811
    """REQ-230: el enlace de una tarjeta lleva a la oferta, con el detalle abierto aun sin JavaScript."""
    html = ofertas(client, caso, f"?oferta={caso.offers[1].pk}")
    assert re.search(r'<details class="rv-detalle" id="x-d-s3-ofertas" open>', html)
    assert 'id="s3-documentos"' in html and 'id="s3-subir-documentos"' in html


def test_req232_sin_textos_operativos(client, caso):  # noqa: F811
    """REQ-232: nada de procesos terminados, pasadas, etapas internas ni plazos vencidos."""
    visible = texto(arriba(ofertas(client, caso))).lower()
    for palabra in ("terminó", "pasada", "etapa", "vencid", "plazo", "lectura de «", "en espera de lectura"):
        assert palabra not in visible, palabra


def pedido_de_lectura(caso, titulo):  # noqa: F811
    """Un pedido de lectura terminado de un documento del pliego con ese título (puede ser vacío)."""
    documento = m.Document.objects.filter(procedure=caso.procedure).first()
    m.Document.objects.filter(pk=documento.pk).update(title=titulo)
    documento.refresh_from_db()
    return m.Job.objects.create(kind=m.JobKind.READ_DOCUMENT, procedure=caso.procedure,
                                requested_by=caso.user, target_id=documento.pk, document=documento,
                                status=m.JobStatus.DONE, finished_at=timezone.now())


def test_req232_un_aviso_sin_nombre_de_documento_no_se_anuncia(caso):  # noqa: F811
    """REQ-232: no sale «La lectura de «» terminó»; con nombre, sí; el pedido queda visto igual."""
    matrix_page.finished_notice(caso.user)  # los avisos que ya había
    sin_nombre = pedido_de_lectura(caso, "")
    assert matrix_page.finished_notice(caso.user) == []
    sin_nombre.refresh_from_db()
    assert sin_nombre.seen_at is not None
    con_nombre = pedido_de_lectura(caso, "Pliego sintético")
    assert [a.job.pk for a in matrix_page.finished_notice(caso.user)] == [con_nombre.pk]


def test_req232_la_pagina_no_dibuja_un_aviso_vacio(client, caso):  # noqa: F811
    """REQ-232: ninguna pantalla muestra «La lectura de «» terminó»."""
    matrix_page.finished_notice(caso.user)
    pedido_de_lectura(caso, "")
    m.Job.objects.create(kind=m.JobKind.CLASSIFY_DOCUMENTS, procedure=caso.procedure,
                         requested_by=caso.user, target_id=1, status=m.JobStatus.DONE,
                         finished_at=timezone.now())
    html = ofertas(client, caso)
    assert "La lectura de «»" not in html and 'aria-label="Pedidos terminados"' not in html


def test_req230_lo_que_falta_dice_lo_mismo_que_el_resumen(client, caso):  # noqa: F811
    """REQ-230, REQ-231: las ofertas a las que el resumen les pide la hoja o el informe figuran con «falta»."""
    c = cuenta.of_procedure(caso.user, caso.procedure)
    html = ofertas(client, caso)
    por_oferta = tarjetas(html)
    for clave, campo in ((cuenta.F_HOJA, "Hoja de compliance"), (cuenta.F_INFORME, "Informe técnico")):
        falta = c.falta(clave)
        assert falta is not None and falta.ofertas
        for numero in falta.ofertas:
            assert re.search(rf"{campo}</dt>\s*<dd class=\"os-falta\">falta</dd>", por_oferta[numero])
    vista = ofertas_simple.build(caso.user, caso.procedure, c, []).tarjetas
    assert [t.numero for t in vista] == [o.numero for o in c.ofertas]


def test_req231_el_control_de_ofertas_no_encuentra_diferencias(caso):  # noqa: F811
    """REQ-231: los números de las tarjetas coinciden con sus detalles, con una consulta aparte y con el resumen."""
    resultados = [r for r in control.controlar(caso.user, caso.procedure) if r.pantalla == "Ofertas"]
    assert resultados and all(r.coincide for r in resultados), [r for r in resultados if not r.coincide]
    nombres = {r.nombre for r in resultados}
    for esperado in ("Cantidad de tarjetas", "Oferta 1: documentos cargados", "Oferta 2: documentos leídos",
                     "Oferta 1: hoja de compliance (1 está, 0 falta)", "Oferta 2: Para revisar",
                     "Oferta 1: Cumple", "Oferta 2: Para revisar (contra el resumen)"):
        assert esperado in nombres, esperado


def test_req231_el_control_de_ofertas_detecta_una_diferencia_sembrada(caso, monkeypatch):  # noqa: F811
    """REQ-231: si el listado no da el número de la tarjeta, el control lo marca."""
    original = cuenta.filas

    def sembrada(c, oferta=None, estado=None):
        encontrados = original(c, oferta, estado)
        return encontrados[1:] if (oferta, estado) == (2, "revisar") else encontrados

    monkeypatch.setattr(cuenta, "filas", sembrada)
    malos = [r for r in control.controlar(caso.user, caso.procedure)
             if r.pantalla == "Ofertas" and not r.coincide]
    assert [(r.nombre, r.numero, r.filas) for r in malos] == [("Oferta 2: Para revisar", 3, 2)]


def test_req231_el_control_cuenta_los_documentos_por_aparte(caso):  # noqa: F811
    """REQ-231: un documento cargado sin lectura cuenta como cargado y no como leído, en la tarjeta y
    en la consulta aparte."""
    sumar_documento(caso.offers[0], om.DocumentKind.ANEXO_TECNICO, "anexo.pdf")
    resultados = {r.nombre: r for r in control.controlar(caso.user, caso.procedure)
                  if r.pantalla == "Ofertas"}
    cargados, leidos = (resultados[f"Oferta 1: documentos {x}"] for x in ("cargados", "leídos"))
    assert (cargados.numero, cargados.filas, cargados.coincide) == (2, 2, True)
    assert (leidos.numero, leidos.filas, leidos.coincide) == (1, 1, True)
