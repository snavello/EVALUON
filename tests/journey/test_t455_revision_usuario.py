"""T-455 (feature 031, REQ-225 a REQ-232): correcciones de presentación de una revisión hecha como
usuario sobre un procedimiento con varias ofertas. Procedimiento INVENTADO de `test_por_hacer` (P4)."""

import re
from io import StringIO

import pytest
from django.core.management import call_command
from django.urls import reverse

from evaluon.journey import cuenta, memo, por_hacer
from tests.journey.proceso.test_portada import entrar
from tests.journey.test_por_hacer import caso, caso_completo  # noqa: F401 - procedimientos inventados

pytestmark = pytest.mark.django_db


def texto(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def pagina(client, caso, nombre, query="", **kw):  # noqa: F811
    entrar(client, caso.user)
    url = reverse(f"expedientes:{nombre}", args=[caso.procedure.pk]) + query
    respuesta = client.get(url)
    assert respuesta.status_code == 200
    return respuesta.content.decode()


def cuenta_de(caso):  # noqa: F811
    with memo.scope():
        return cuenta.of_procedure(caso.user, caso.procedure)


# --- 1 · La hoja de compliance por oferta -------------------------------------------------------------


def test_req231_la_hoja_dice_por_oferta_que_puntos_esperan_de_verdad(client, caso):  # noqa: F811
    """REQ-231: el detalle de cada oferta dice cuántos y cuáles puntos esperan su hoja, no el total de
    requisitos externos del procedimiento."""
    c = cuenta_de(caso)
    vistos = set()
    for o in c.ofertas:
        esperan = sorted({p.requisito.number for p in o.puntos if p.causa == por_hacer.DF})
        assert esperan, "el caso tiene puntos que esperan la hoja"
        html = texto(pagina(client, caso, "ofertas", f"?oferta={o.oferta.pk}"))
        frase = ("1 punto espera" if len(esperan) == 1 else f"{len(esperan)} puntos esperan")
        cuales = ", ".join(f"requisito {n}" for n in esperan)
        assert f"{frase} esta hoja ({cuales})" in html
        assert "requisitos externos esperan" not in html
        vistos.add(tuple(esperan))
    assert len(vistos) > 1, "las ofertas del caso esperan puntos distintos"


def test_req231_el_comando_controla_los_que_esperan_la_hoja(caso, monkeypatch):  # noqa: F811
    """REQ-231: el comando compara los puntos que esperan la hoja con el listado, y detecta una
    diferencia sembrada."""
    from evaluon.journey.temas import s3_ofertas

    salida = StringIO()
    call_command("controlar_numeros", str(caso.procedure.pk), "--usuario", caso.user.username,
                 stdout=salida)
    assert "requisitos que esperan la hoja" in salida.getvalue()
    assert "0 diferencias" in salida.getvalue()
    monkeypatch.setattr(s3_ofertas, "externals_of", lambda *a: ((1, 2, 3, 4, 5, 6, 7), 0))
    salida = StringIO()
    with pytest.raises(Exception):
        call_command("controlar_numeros", str(caso.procedure.pk), "--usuario", caso.user.username,
                     stdout=salida)
    assert "requisitos que esperan la hoja" in salida.getvalue() and "DIFERENCIA" in salida.getvalue()


# --- 2 · «Todas evaluadas» ------------------------------------------------------------------------------


def test_req227_la_oferta_leida_no_se_dice_evaluada(client, caso):  # noqa: F811
    """REQ-227: «Qué hay cargado» dice que el sistema ya las leyó y opinó, no que están evaluadas."""
    html = texto(pagina(client, caso, "evaluacion"))
    assert "Todas leídas, con la opinión del sistema" in html
    assert "Todas evaluadas" not in html


def test_req227_con_una_oferta_sin_evaluar_lo_dice(caso_completo):  # noqa: F811
    """REQ-227: la variante cuando falta alguna oferta."""
    from evaluon.journey import resumen_evaluador

    c = cuenta_de(caso_completo)
    detalle = resumen_evaluador._cargado(c, c.procedure)[2].detalle
    assert detalle == "2 de 3 leídas, con la opinión del sistema; 1 sin evaluar"


# --- 4 · Propuestas que parecen decisiones --------------------------------------------------------------


def test_req226_la_tabla_separa_lo_confirmado_de_lo_propuesto(client, caso):  # noqa: F811
    """REQ-226: debajo de la tabla, una línea destacada con los confirmados y los propuestos de «Cumple»,
    «No cumple» y «No aplica», con el enlace a los propuestos; en el resumen y en el detalle."""
    c = cuenta_de(caso)
    total = sum(c.totales[e] for e in ("cumple", "no_cumple", "no_aplica"))
    assert c.propuestos and total > c.propuestos
    esperada = (f"De esos {total} «Cumple», «No cumple» y «No aplica», la Comisión confirmó "
                f"{total - c.propuestos}; {c.propuestos} ")
    html = pagina(client, caso, "evaluacion")
    assert html.count('data-pieza="confirmacion"') == 2  # el resumen y «Resultado por oferta»
    assert esperada in texto(html)
    enlace = re.search(r'<p class="rv-confirma"[^>]*>.*?<a href="([^"]+)">', html, re.S).group(1)
    assert "estado=propuestos" in enlace
    cantidad = len(cuenta.filas(c, estado=cuenta.PROPUESTOS))
    assert cantidad == c.propuestos


def test_req231_el_comando_controla_confirmados_y_propuestos(caso, monkeypatch):  # noqa: F811
    """REQ-231: el comando compara los dos números de la línea y detecta una diferencia sembrada."""
    from evaluon.journey import resumen_evaluador

    salida = StringIO()
    call_command("controlar_numeros", str(caso.procedure.pk), "--usuario", caso.user.username,
                 stdout=salida)
    assert "Confirmados y propuestos (el resumen): confirmados" in salida.getvalue()
    assert "0 diferencias" in salida.getvalue()
    original = resumen_evaluador.confirmacion

    def torcida(c, procedure):
        conf = original(c, procedure)
        return resumen_evaluador.Confirmacion(conf.total, conf.confirmados + 3, conf.propuestos, conf.url)

    monkeypatch.setattr(resumen_evaluador, "confirmacion", torcida)
    salida = StringIO()
    with pytest.raises(Exception):
        call_command("controlar_numeros", str(caso.procedure.pk), "--usuario", caso.user.username,
                     stdout=salida)
    assert "DIFERENCIA" in salida.getvalue()


# --- 6 · «Informe técnico: falta» en la tarjeta de «Ofertas» -----------------------------------------------


def test_req230_la_tarjeta_sin_informe_ofrece_subirlo_donde_lo_ofrece_que_falta(client, caso):  # noqa: F811
    """REQ-230: «Subir el informe» en la tarjeta, al mismo destino que el botón de «Qué falta para
    dictaminar»."""
    from evaluon.journey import resumen_evaluador

    destino = resumen_evaluador.informe_url(caso.procedure)
    falta = pagina(client, caso, "evaluacion")
    assert re.search(r'data-falta="informe".*?href="%s"' % re.escape(destino), falta, re.S)
    tarjeta = pagina(client, caso, "ofertas")
    assert len(re.findall(r'<a class="btn [^"]*" href="%s">Subir el informe</a>' % re.escape(destino),
                          tarjeta)) == 2  # una por oferta sin informe


# --- 5 · Tarjetas que esperan un documento ------------------------------------------------------------------


def tarjetas_de(html):
    """Las tarjetas de la lista de puntos (la sección `#lista`), no las de los detalles de abajo."""
    html = html[html.index('id="lista"'):]
    html = html[:html.index('id="rv-accesos"')]
    return re.findall(r'<article class="dec [^"]*".*?</article>', html, re.S)


def test_req228_la_tarjeta_que_espera_el_informe_lo_dice_y_ofrece_subirlo(client, caso):  # noqa: F811
    """REQ-228: «Espera el informe técnico del área» y el botón «Subir el informe técnico» al mismo destino
    que «Qué falta para dictaminar»; nunca «Falta su decisión»."""
    from evaluon.journey import resumen_evaluador

    destino = resumen_evaluador.informe_url(caso.procedure)
    html = pagina(client, caso, "evaluacion", "?estado=informe")
    tarjetas = tarjetas_de(html)
    assert tarjetas
    for t in tarjetas:
        assert "Espera el informe técnico del área" in t
        assert re.search(r'<a class="btn primario chico" href="%s">Subir el informe técnico</a>'
                         % re.escape(destino), t)
        assert "Falta su decisión" not in t


def test_req228_la_tarjeta_que_espera_la_hoja_lo_dice_y_ofrece_subirla(client, caso):  # noqa: F811
    """REQ-228: «Espera la hoja de compliance: haga la consulta y cargue el resultado» y «Subir la hoja de
    compliance» de esa oferta."""
    from evaluon.journey import ofertas_simple

    html = pagina(client, caso, "evaluacion", "?estado=hoja")
    tarjetas = tarjetas_de(html)
    assert tarjetas
    for t in tarjetas:
        assert "Espera la hoja de compliance: haga la consulta y cargue el resultado" in t
        assert "Falta su decisión" not in t
        oferta = int(re.search(r"<b>Oferta (\d+)</b>", t).group(1))
        pk = next(o.pk for o in caso.offers if o.number == oferta)
        assert f'href="{ofertas_simple.hoja_url(caso.procedure, next(o for o in caso.offers if o.pk == pk))}">'\
               "Subir la hoja de compliance</a>" in t


def test_req228_una_propuesta_sigue_pidiendo_su_decision(client, caso):  # noqa: F811
    """REQ-228: el rótulo de la decisión queda para los puntos con propuesta."""
    tarjetas = tarjetas_de(pagina(client, caso, "evaluacion", "?estado=propuestos"))
    assert tarjetas and all("Falta su decisión: confirmar, corregir o rechazar la propuesta." in t
                            for t in tarjetas)


# --- 7 · Colores de estado coherentes ----------------------------------------------------------------------


def test_req228_cada_tarjeta_lleva_el_color_de_su_estado(client, caso):  # noqa: F811
    """REQ-228: el ícono, la caja de opinión y el borde de cada tarjeta son los de su estado de la cuenta:
    no_aplica gris, espera azul (no el violeta de la consulta externa), revisar ocre."""
    esperado = {"cumple": ("cumple", "r-cumple"), "no_cumple": ("nocumple", "r-nocumple"),
                "no_aplica": ("na", "r-na"), "revisar": ("nodet", "r-nodet"), "espera": ("pend", "r-espera")}
    vistos = set()
    for estado, (icono, caja) in esperado.items():
        for t in tarjetas_de(pagina(client, caso, "evaluacion", f"?estado={estado}")):
            assert f'<i class="rv-marca" data-estado="{estado}" hidden></i>' in t
            assert f'class="op {caja}"' in t
            assert t.count(f'class="est {icono}"') >= 2  # el de la cabecera y el de la caja
            for otro in ("nodet-ext", "nodet-mute"):
                assert f'class="est {otro}"' not in t
            vistos.add(estado)
    assert vistos == set(esperado)


def test_req228_el_estilo_de_cada_estado_es_uno_solo():
    """REQ-228: las hojas de estilo dan un solo color por estado (variables del resumen) a los íconos,
    la caja de opinión, el borde de la tarjeta y las celdas del Cuadro; «Espera» no lleva «?»."""
    from pathlib import Path
    raiz = Path(__file__).resolve().parents[2] / "evaluon" / "static" / "journey"
    css = lambda n: re.sub(r"/\*.*?\*/", "", (raiz / n).read_text(encoding="utf-8"), flags=re.S)  # noqa: E731
    assert ".est.na { color: var(--s2); }" in css("secciones.css")
    assert ".op.r-espera { background: var(--pe-bg); outline-color: var(--pe); }" in css("opinion.css")
    cuadro = css("cuadro.css")
    assert re.search(r'\.cu-cel\.esp, \.cu-cel\[data-causa="df"\] \{ color: var\(--pe-ink\)', cuadro)
    assert r'.cu-cel[data-causa="df"]::before { content: "\2026"; }' in cuadro
    assert '.cu-cel[data-causa="ei"] { color: var(--nd-ink)' in cuadro
    assert "border-color: var(--rv)" in css("resumen_evaluador.css")


def test_req228_el_cuadro_marca_cada_celda_con_su_causa(client, caso):  # noqa: F811
    """REQ-228: cada celda del Cuadro lleva su causa (`data-causa`) para darle el color de su estado."""
    html = pagina(client, caso, "cuadro")
    claves = set(re.findall(r'class="cu-cel [^"]*"[^>]* data-causa="([a-z]+)"', html))
    assert {"df", "esp"} <= claves


# --- 8 · Frases cortadas ---------------------------------------------------------------------------------


def test_req205_el_corte_cae_en_fin_de_oracion_o_de_clausula():
    """REQ-205: un texto largo se corta donde termina una oración; sin fin de oración, en una cláusula;
    nunca a mitad de una."""
    from evaluon.journey.opinion_frases import cut_text

    dos = "El pliego exige presentar la constancia vigente. La oferta trae una constancia vencida desde hace meses."
    assert cut_text(dos, 70) == "El pliego exige presentar la constancia vigente."
    uno = "La oferta trae una constancia vencida desde hace meses, y además el domicilio no coincide con el del pliego"
    corte = cut_text(uno, 70)
    assert corte == "La oferta trae una constancia vencida desde hace meses…"
    assert cut_text("corto.", 70) == "corto."


def test_req205_la_pregunta_de_que_hacer_va_entera():
    """REQ-205: «Qué hacer» muestra la pregunta completa aunque pase de 200 caracteres."""
    from types import SimpleNamespace

    from evaluon.journey import opinion_frases

    pregunta = ("¿" + "La oferta presentó la constancia de inscripción vigente a la fecha de apertura de las ofertas "
                "y la firmó quien tiene el poder para obligar a la empresa según el estatuto presentado" * 2 + "?")
    assert len(pregunta) > 200
    view = SimpleNamespace(questions=[SimpleNamespace(title=pregunta + " Nota aparte.", done=False)])
    assert opinion_frases._todo_answer(view) == f"responda: {pregunta}"


# --- 9 · Número de la tarjeta ------------------------------------------------------------------------------


def test_req228_el_numero_de_la_tarjeta_dice_su_lugar_en_la_lista(client, caso):  # noqa: F811
    """REQ-228: el número es «N de M», chico y con su explicación, no un número suelto."""
    html = pagina(client, caso, "evaluacion", "?estado=espera")
    lista = html[html.index('id="lista"'):html.index('id="rv-accesos"')]
    rotulos = re.findall(r'<span class="dec-num" title="Lugar de este punto en la lista"[^>]*>(\d+) de (\d+)</span>',
                         lista)
    assert rotulos and [int(n) for n, _ in rotulos] == list(range(1, len(rotulos) + 1))
    assert {int(m) for _, m in rotulos} == {len(rotulos)}


# --- 10 · Renglones técnicos --------------------------------------------------------------------------------


def con_renglones(caso):  # noqa: F811
    """Los renglones del procedimiento inventado, como los trae el Portal (material inventado)."""
    from decimal import Decimal

    from evaluon.portal import models as pm
    from evaluon.portal.models import PortalLine

    link = pm.PortalLink.objects.create(url="https://portal.invalid/proceso", procedure=caso.procedure,
                                        created_by=caso.user)
    page_ = pm.PortalPage.objects.create(link=link, exploration=1, kind="cuadro",
                                         url="https://portal.invalid/cuadro", sha256="a" * 64, content=b"x")
    proposal = pm.PortalProposal.objects.create(link=link, exploration=1, origin="importacion")
    item = pm.PortalItem.objects.create(proposal=proposal, kind="oferta", key="o", payload={},
                                        content_sha256="b" * 64, page=page_)
    for numero, bien, cantidad in ((1, "Resma de papel A4", "2700"), (2, "Cartucho de tóner negro", "40"),
                                   (3, "Archivador de palanca", "300")):
        PortalLine.objects.create(procedure=caso.procedure, number=numero, description=bien,
                                  quantity=Decimal(cantidad), unit="unidades", item=item)
    return {1: "Renglón 1 · Resma de papel A4 · 2700 unidades",
            2: "Renglón 2 · Cartucho de tóner negro · 40 unidades",
            3: "Renglón 3 · Archivador de palanca · 300 unidades"}


def test_req228_la_tarjeta_de_un_renglon_lleva_el_titulo_de_la_matriz(client, caso):  # noqa: F811
    """REQ-228: el encabezado de la tarjeta técnica es el título del renglón de la matriz, no «punto N»."""
    titulos = con_renglones(caso)
    html = pagina(client, caso, "evaluacion", "?estado=espera")
    visto = set()
    for t in tarjetas_de(html):
        cabecera = texto(t[:t.index("</header>")])
        hallado = re.search(r"Renglón (\d+) ·", cabecera)
        if hallado is None:  # una fila formal que espera la hoja
            continue
        renglon = int(hallado.group(1))
        assert titulos[renglon] in cabecera
        assert "del pliego" not in cabecera
        visto.add(renglon)
    assert visto == {1, 2, 3}


def test_req228_el_cuadro_titula_el_renglon_como_la_matriz(client, caso):  # noqa: F811
    """REQ-228: la fila técnica del Cuadro dice el mismo título."""
    titulos = con_renglones(caso)
    html = texto(pagina(client, caso, "cuadro"))
    for titulo in titulos.values():
        assert titulo in html


def test_req228_sin_saber_que_se_compra_no_se_inventa_el_titulo():
    """REQ-228: sin tabla ni renglón del procedimiento, no hay título y la tarjeta queda como estaba."""
    from types import SimpleNamespace

    from evaluon.journey import renglones

    assert renglones.titulo(SimpleNamespace(items=[1]), ["1. RENGLÓN N° 1 - texto suelto"], -1) is None
    assert renglones.titulo(SimpleNamespace(items=[1, 2]), [], -1) is None


# --- 11 · Cuadro de cumplimiento, grupos, y los filtros de «Pliego y matriz» -----------------------------------


def test_req229_el_grupo_del_cuadro_dice_cuantos_no_se_evaluan():
    """REQ-229: «Formales · 14 de 15 (1 no se evalúa contra las ofertas)»; sin requisitos fuera, como siempre."""
    from evaluon.journey.views.cuadro import cuantos

    assert cuantos(14, 14, 15) == "14 de 15 (1 no se evalúa contra las ofertas)"
    assert cuantos(12, 12, 15) == "12 de 15 (3 no se evalúan contra las ofertas)"
    assert cuantos(14, 14, 14) == "14 requisitos" and cuantos(1, 1, 1) == "1 requisito"
    assert cuantos(14, 5, 14) == "5 de 14 requisitos"
    assert cuantos(14, 5, 15) == "5 de 14 que se evalúan (1 no se evalúa contra las ofertas)"


def test_req229_el_cuadro_usa_el_numero_de_pliego_y_matriz(client, caso, monkeypatch):  # noqa: F811
    """REQ-229: si la matriz tiene un formal más que los que se evalúan, el grupo del Cuadro lo dice."""
    from dataclasses import replace

    original = cuenta._requisitos

    def con_uno_mas(page):
        r = original(page)
        return replace(r, total=r.total + 1,
                       por_tipo_total={**r.por_tipo_total, "Formal": r.por_tipo_total.get("Formal", 0) + 1})

    monkeypatch.setattr(cuenta, "_requisitos", con_uno_mas)
    c = cuenta_de(caso)
    formales = c.requisitos.por_tipo_total["Formal"]
    html = texto(pagina(client, caso, "cuadro"))
    assert f"Formales · {formales - 1} de {formales} (1 no se evalúa contra las ofertas)" in html


def test_req229_cada_boton_de_filtro_abre_la_cantidad_que_dice(client, caso):  # noqa: F811
    """REQ-229: con el tipo elegido, «Todos» y los demás botones dicen lo que abren, no el total de la matriz."""
    base = reverse("expedientes:pliego", args=[caso.procedure.pk])
    entrar(client, caso.user)
    html = client.get(base + "?tipo=tecnico").content.decode()
    botones = re.findall(r'<button type="submit" name="filtro" value="([^"]*)" aria-pressed="[a-z]+">[^<]*<b>(\d+)</b>',
                         html)
    assert {v for v, _ in botones} == {"", "falta", "conf", "circ"}
    for valor, cantidad in botones:
        abierto = client.get(base + f"?tipo=tecnico&filtro={valor}").content.decode()
        mostradas = int(re.search(r"Se muestran (\d+) de", abierto).group(1))
        assert mostradas == int(cantidad), valor
    assert int(dict(botones)[""]) == len(caso.tecnicas)


# --- 12 · Montos crudos y redacción ------------------------------------------------------------------------


def test_req205_los_montos_del_portal_salen_con_formato_local_y_las_citas_no_se_tocan():
    """REQ-205: «monto 5045030.00» sale «monto $ 5.045.030,00» y «precio 7390.0000», «precio 7.390,00»; lo que
    va entre «» es una cita literal y queda igual."""
    from evaluon.journey import opinion

    assert opinion.local_format("Garantía: tipo X, forma Y, monto 5045030.00") == \
        "Garantía: tipo X, forma Y, monto $ 5.045.030,00"
    assert opinion.local_format("Renglón 1: precio 7390.0000, cantidad 5.0000") == \
        "Renglón 1: precio 7.390,00, cantidad 5"
    assert opinion.local_format("Total de la oferta: 21750.00 ARS") == "Total de la oferta: 21.750,00 ARS"
    assert opinion.local_format("La oferta dice «monto 5045030.00 pesos» y el Portal monto 100.50") == \
        "La oferta dice «monto 5045030.00 pesos» y el Portal monto $ 100,50"


def test_req205_los_datos_del_portal_de_la_opinion_salen_con_formato_local():
    """REQ-205: los datos del Portal de «Qué encontró en la oferta» pasan por el formato local."""
    from types import SimpleNamespace

    from evaluon.journey import opinion

    citas = [SimpleNamespace(portal_item_id=1, label="Acta", portal_item=None,
                             text="Garantía: tipo mantenimiento, forma póliza, monto 5045030.00"),
             SimpleNamespace(portal_item_id=1, label="Acta", portal_item=None,
                             text="Renglón 1: precio 7390.0000, cantidad 5.0000")]
    grupo = opinion.portal_groups(citas)[0]
    assert grupo.head == ["Garantía: tipo mantenimiento, forma póliza, monto $ 5.045.030,00",
                          "Renglón 1: precio 7.390,00, cantidad 5"]


def test_req205_las_fechas_iso_de_lo_que_dice_el_sistema_salen_dia_mes_anio():
    """REQ-205: «Criterio de la Comisión 2026-10-12» se ve «12/10/2026»; una fecha entre «» no se toca."""
    from evaluon.journey import opinion

    assert opinion.plain_fixed("Criterio de la Comisión (2026-10-12): el precio es final.") == \
        "Criterio de la Comisión (12/10/2026): el precio es final."
    assert opinion.plain_fixed("La oferta dice «vence 2026-10-12».") == "La oferta dice «vence 2026-10-12»."


def test_req205_una_condicion_con_mayuscula_no_deja_mayuscula_a_mitad_de_frase():
    """REQ-205: «Este punto rige solo si En caso de…» pasa a «…rige solo si se da la condición «En caso de…»»;
    una condición en minúscula también va citada (T-477)."""
    from evaluon.journey import opinion_frases

    assert opinion_frases._inline_condition("En caso de subcontratar, el oferente informa") == \
        "se da la condición «En caso de subcontratar, el oferente informa»"
    assert opinion_frases._inline_condition("el oferente subcontrata") ==         "se da la condición «el oferente subcontrata»"  # T-477: siempre entre comillas
    assert opinion_frases._inline_condition("IVA incluido en el precio") ==         "se da la condición «IVA incluido en el precio»"


def test_req232_los_tramos_a_revisar_se_explican():
    """REQ-232: «Leído; 5 tramos a revisar» ya no existe: dice qué hacer con esas partes."""
    from evaluon.journey.temas import s2_documentos

    assert s2_documentos.reading_review_text(5) ==         "Leído; 5 partes del texto para volver a mirar en el original"
    assert s2_documentos.reading_review_text(1) ==         "Leído; 1 parte del texto para volver a mirar en el original"
