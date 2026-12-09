"""La lista «Por hacer» de «Evaluación y dictamen» (feature 025, T-378; REQ-191 y REQ-190).

El detalle del mosaico «Por hacer» es UNA lista con tres clases (puntos por decidir, informes técnicos
por cargar y observaciones por decidir); cada punto por decidir se ve con una sola ficha (desde la feature 026: la opinión del
sistema con lo que pregunta o necesita, el texto del pliego y de la oferta y «Decisión de la Comisión»
con todas sus acciones); lo que
tenía el bloque de preguntas y no es de un punto por decidir sigue a la vista en dos grupos plegados.
El bloque y el mosaico de preguntas ya no existen como lista aparte. Procedimiento INVENTADO de
`test_por_hacer.py` (P4): 18 puntos, 7 por decidir (2 sin dato suficiente para decidir y 2 que se resuelven
con una consulta externa, REQ-198; de ellos 2 con pregunta y 3 con subsanación), 2 informes técnicos
por cargar, 1 observación por decidir; 1 pregunta y 1 subsanación de puntos ya decididos.
"""

import re
from pathlib import Path

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from evaluon.assessment import models as am
from evaluon.assessment.services import remedy
from evaluon.journey import por_hacer
from tests.assessment.test_matrix import decide
from tests.journey._lista_t442 import seccion_lista, todas_las_listas
from tests.journey.proceso.conftest import _pregunta
from tests.journey.proceso.test_portada import entrar
from tests.journey.test_por_hacer import (  # noqa: F401  (fixtures y ayudas)
    _detalle,
    _mosaicos,
    _pagina,
    _texto,
    caso,
    caso_completo,
    cuentas,
)
from tests.offers.conftest import DATA

pytestmark = pytest.mark.django_db

STATIC = Path(__file__).resolve().parents[2] / "evaluon" / "static" / "journey"
TABLERO_JS = STATIC / "tablero.js"
LISTA_CSS = STATIC / "por_hacer_lista.css"


def completa(client, url):
    """La página `url` con las listas de puntos de los cinco estados detrás de `<!--LISTAS-->`
    (`_pagina` hace lo mismo con la dirección sin parámetros)."""
    html = client.get(url).content.decode()
    return html + "<!--LISTAS-->" + todas_las_listas(client, url.split("?", 1)[0], ya=html)


def lista_de(html):
    """Las fichas de los puntos (en la lista de puntos, feature 031) y el detalle «Por hacer»."""
    listas = html.split("<!--LISTAS-->", 1)[1] if "<!--LISTAS-->" in html else ""
    return (listas or seccion_lista(html)) + _detalle(html, "d-pendientes")


def fichas_de(html):
    """Los `<article>` de las fichas de puntos por decidir de la lista, en el orden en que están."""
    lista = lista_de(html)
    principal = lista[:lista.index('id="ph-decididos"')] if 'id="ph-decididos"' in lista else lista
    return re.findall(r'<article class="dec ph-ficha"[^>]*id="punto-[^"]*".*?</article>',
                      principal, re.S)


def ficha_con(html, ancla):
    """La ficha (de cualquier grupo) que contiene el elemento con ese id (`preg-N`, `sub-N`)."""
    lista = lista_de(html)
    corte = lista[:lista.index(f'id="{ancla}"')]
    inicio = corte.rindex("<article")
    fin = lista.index("</article>", inicio) + len("</article>")
    return lista[inicio:fin]


def donde(ficha):
    """`(número de oferta, número de requisito)` del encabezado de una ficha."""
    cab = re.search(r'<header class="dec-cab">.*?</header>', ficha, re.S).group(0)
    return (int(re.search(r"<b>Oferta (\d+)</b>", cab).group(1)),
            int(re.search(r"<b>Requisito (\d+)</b>", cab).group(1)))


def resultado_de(caso, oferta, requisito):
    return am.Result.objects.get(offer=caso.offers[oferta], requirement=caso.formal[requisito])


def tab(caso):
    return reverse("expedientes:evaluacion", args=[caso.procedure.pk])


def post_y_aviso(client, caso, respuesta):
    """Una acción hecha desde la ficha vuelve a la pestaña, al aviso que dibuja la lista «Por
    hacer», que queda en su detalle abierto. `(ok, texto, HTML de la pestaña)`."""
    assert respuesta.status_code == 302, respuesta.status_code
    destino = respuesta["Location"]
    assert destino.startswith(tab(caso) + "?aviso=") and destino.endswith("#por-hacer-aviso")
    html = completa(client, destino.split("#", 1)[0])
    aviso = re.search(r'<p class="aviso (aviso-ok|aviso-error)" id="por-hacer-aviso"[^>]*>(.*?)</p>',
                      lista_de(html), re.S)
    assert aviso, "el aviso no está en la lista «Por hacer»"
    return aviso.group(1) == "aviso-ok", _texto(aviso.group(2)), html


# --- Las tres clases ------------------------------------------------------------------------------


def test_req191_la_lista_muestra_las_tres_clases_con_la_cuenta_del_modulo(client, caso, cuentas):
    """REQ-191, T-453: «Qué falta para dictaminar» (las líneas de la cuenta única) y «Observaciones por
    decidir» con su cuenta; los puntos ya no llevan una cifra propia distinta de la del resumen."""
    lista = lista_de(_pagina(client, caso, "evaluacion"))
    clases = re.findall(r'<section class="ph-grupo"[^>]*>\s*<header><h3>(.*?)</h3>', lista)
    assert clases[:1] == ["Qué falta para dictaminar"] and clases[-1] == "Observaciones por decidir"
    assert re.search(r'<li data-falta="revisar">\s*<span class="rv-n[^"]*">4</span>', lista)
    assert f'<span class="ph-n">{cuentas.n_observaciones}</span>' in lista


def test_req191_una_linea_define_el_punto(client, caso, cuentas):
    """REQ-191 (REQ-187): arriba, la línea que define el punto y dice de dónde sale el total."""
    lista = _texto(lista_de(_pagina(client, caso, "evaluacion")))
    assert ("Un punto es un requisito mirado en una oferta: 9 requisitos × 2 ofertas evaluadas = "
            "18 puntos." in lista)


def test_req191_los_puntos_por_decidir_se_desglosan_con_las_cuentas_del_modulo(client, caso):
    """REQ-191, REQ-198, T-453: los para revisar se desglosan por causa una sola vez y suman el total de
    la cuenta; lo propuesto va en su línea («Confirmar lo que el sistema propone») y no en etiquetas."""
    lista = lista_de(_pagina(client, caso, "evaluacion"))
    assert 'class="ph-chip"' not in lista
    causas = _texto(re.search(r'id="ph-causas">(.*?)</p>', lista, re.S).group(1))
    assert causas == "Los 4 para revisar son 3 sin dato suficiente para decidir y 1 sin el documento exigido."
    assert "Confirmar lo que el sistema propone: 1 «Cumple», 1 «No cumple», 1 «No aplica»" in _texto(lista)


def test_req191_los_puntos_por_decidir_traen_su_explicacion(client, caso):
    """REQ-191, T-453: cada línea explica qué falta, con los nombres de la cuenta (para revisar, espera un
    documento, propuestos sin confirmar)."""
    html = lista_de(_pagina(client, caso, "evaluacion"))
    lista = _texto(html[html.index('id="ph-puntos"'):html.index("</section>", html.index('id="ph-puntos"'))])
    assert "Revisar los puntos que el sistema no pudo decidir" in lista
    assert "Son propuestas: no están confirmadas hasta que la Comisión las confirme" in lista
    assert "por decidir" not in lista.replace("observaciones por decidir", "").replace(
        "Observaciones por decidir", "").replace("observación por decidir", "")


def test_req191_una_clase_sin_cuenta_se_muestra_con_su_cero_y_su_frase(client, caso_completo):
    """REQ-191: con cero observaciones la clase sigue ahí, con su cero y su frase."""
    lista = lista_de(_pagina(client, caso_completo, "evaluacion"))
    obs = re.search(r'<section class="ph-grupo" id="ph-observaciones">.*?</section>', lista, re.S)
    assert obs and '<span class="ph-n ph-cero">0</span>' in obs.group(0)
    assert ("El sistema no tiene observaciones sobre ninguna oferta ni renglón."
            in _texto(obs.group(0)))
    assert "<a " not in obs.group(0)


def test_req191_las_observaciones_llevan_al_bloque_que_no_cambia(client, caso):
    """REQ-191: con observaciones, la cuenta y un enlace al bloque de observaciones."""
    lista = lista_de(_pagina(client, caso, "evaluacion"))
    obs = re.search(r'<section class="ph-grupo" id="ph-observaciones">.*?</section>', lista, re.S)
    assert '<a href="#s4-descartes"' in obs.group(0) and "1 observación" in _texto(obs.group(0))


def test_req191_cada_oferta_sin_informe_es_una_fila_con_sus_puntos_y_su_enlace(
        client, caso, cuentas):
    """REQ-191: una fila por oferta sin informe, con cuántos puntos esperan ese informe y el enlace
    al lugar donde se sube."""
    lista = lista_de(_pagina(client, caso, "evaluacion"))
    informes = re.search(r'<section class="ph-grupo" id="ph-informes">.*?</section>', lista, re.S)
    filas = re.findall(r"<li>(.*?)</li>", informes.group(0), re.S)
    assert len(filas) == cuentas.n_informes_por_cargar == 2
    for oferta, fila in zip(caso.offers, filas):
        assert f"Oferta {oferta.number}" in _texto(fila) and "3 puntos esperan" in _texto(fila)
        assert f'href="#informe-oferta-{oferta.number}"' in fila and "Subir el informe" in fila
    assert "6 puntos esperan ese informe" in _texto(lista)


# --- Una ficha por punto ---------------------------------------------------------------------------


def test_req191_hay_una_ficha_por_cada_punto_por_decidir_en_el_orden_de_la_matriz(
        client, caso, cuentas):
    """REQ-191: tantas fichas como puntos por decidir, en el orden de la matriz (requisito, oferta);
    un punto con pregunta y subsanación es UNA ficha."""
    fichas = fichas_de(_pagina(client, caso, "evaluacion"))
    claves = [donde(f) for f in fichas]
    assert len(fichas) == cuentas.por_decidir == 7
    esperado = [(p.offer.number, p.requirement.number) for p in cuentas.puntos]
    # T-442: la lista se arma por estado (para revisar, cumple, no cumple, no aplica) y, dentro de cada
    # uno, por oferta y requisito; las fichas son las mismas, sin repetirse.
    assert sorted(claves) == sorted(esperado)
    assert len(set(claves)) == 7
    # El punto de la oferta 2 con la pregunta y la subsanación: una ficha con las dos franjas.
    pregunta = caso.preguntas["b_f1"]
    mia = ficha_con(_pagina(client, caso, "evaluacion"), f"preg-{pregunta.pk}")
    assert f'id="sub-{resultado_de(caso, 1, 1).pk}"' in mia
    assert [donde(mia)] == [k for k in claves if k == donde(mia)] and mia.count("<article") == 1


def test_req191_cada_ficha_tiene_encabezado_y_las_tres_cajas_una_vez(client, caso):
    """REQ-191: encabezado «Punto», «Oferta N · oferente / Requisito M» y el estado (T-442: «Para revisar»
    o el resultado propuesto por el sistema);
    «El pliego pide», «La oferta dice» y «Opinión del sistema» una vez cada una (feature 026)."""
    for ficha in fichas_de(_pagina(client, caso, "evaluacion")):
        cab = re.search(r'<header class="dec-cab">.*?</header>', ficha, re.S).group(0)
        assert ">Punto</span>" in cab and "Oferente" in _texto(cab) and (
            "Para revisar" in _texto(cab) or "propuesto por el sistema" in _texto(cab)
            or "Espera un documento" in _texto(cab))
        assert 'class="dec-sep"' in cab and "Requisito" in cab
        for clase, texto in (("m-pliego", "El pliego pide"), ("m-oferta", "La oferta dice"),
                             ("m-sistema", "Opinión del sistema")):
            assert ficha.count(f'class="marca {clase}"') == 1, clase
            # T-382 (REQ-199): un punto que no afirma suma la fila «El pliego pide» de su opinión.
            fila = 1 if texto == "El pliego pide" and 'class="op-et">El pliego pide' in ficha else 0
            assert len(re.findall(rf">{texto}</span>", ficha)) == 1 + fila, texto
        assert ficha.count('<section class="fte fte-') == 2
        assert ficha.count('<section class="op ') == 1


def test_req191_la_caja_del_sistema_lleva_resultado_motivo_explicacion(client, caso):
    """REQ-191, REQ-195: la opinión del sistema lleva el resultado propuesto con su ícono, su frase
    llana y la explicación; se tiñe con el resultado y no repite que decide la Comisión."""
    pregunta = caso.preguntas["a_f0"]
    mia = ficha_con(_pagina(client, caso, "evaluacion"), f"preg-{pregunta.pk}")
    sistema = re.search(r'<section class="op [^"]*".*?</section>\s*<details class="op-puro"', mia,
                        re.S).group(0)
    assert "decide la Comisión" not in sistema.lower()
    assert "<b>Sin dato suficiente para decidir</b>" in sistema and 'class="est nodet"' in sistema
    assert "Lo dice el texto." in sistema and '<section class="op r-nodet"' in sistema


def test_req191_la_franja_de_la_pregunta_trae_la_pregunta_sola_y_la_de_la_subsanacion_lo_que_falta(
        client, caso):
    """REQ-191, REQ-195: «Qué le pregunta a la Comisión» (en la opinión) con el título de la
    pregunta o con la subsanación y qué falta; los puntos sin pregunta ni subsanación no llevan
    esa fila."""
    html = _pagina(client, caso, "evaluacion")
    pregunta = caso.preguntas["a_f0"]
    mia = ficha_con(html, f"preg-{pregunta.pk}")
    franja = re.search(rf'<div class="op-q[^"]*" id="preg-{pregunta.pk}">.*?</div>', mia, re.S)
    assert franja and "Qué le pregunta a la Comisión" in mia
    assert "¿El documento presentado está vigente?" in _texto(franja.group(0))
    assert "Subsanación:" not in mia
    subsanacion = resultado_de(caso, 0, 1)  # f1 de la oferta A: falta la hoja de compliance
    otra = ficha_con(html, f"sub-{subsanacion.pk}")
    franja = re.search(rf'<div class="op-q op-q-sub[^"]*" id="sub-{subsanacion.pk}">.*?</div>', otra,
                       re.S)
    assert franja and "Subsanación:" in franja.group(0)
    assert "hoja de compliance" in _texto(franja.group(0)) and 'id="preg-' not in otra
    sin_nada = [f for f in fichas_de(html) if "op-pide" not in f]
    assert len(sin_nada) == 7 - 4  # 4 puntos con pregunta o subsanación (uno tiene las dos)


def test_req191_el_pie_del_evaluador_trae_todas_las_acciones_del_punto(client, caso):
    """REQ-191: «Decisión de la Comisión» con confirmar, corregir y rechazar la propuesta, responder la
    pregunta y pedir o no pedir la subsanación, con los mismos formularios y campos de siempre."""
    html = _pagina(client, caso, "evaluacion")
    pid = caso.procedure.pk
    mia = ficha_con(html, f"preg-{caso.preguntas['b_f1'].pk}")  # con pregunta y subsanación
    pie = re.search(r'<footer class="ph-dec">.*?</footer>', mia, re.S).group(0)
    resultado = resultado_de(caso, 1, 1)
    decidir = reverse("expedientes:s4_decidir", args=[pid, resultado.pk])
    assert pie.count(f'action="{decidir}"') == 3
    for accion in ("confirmar", "corregir", "rechazar"):
        assert f'name="action" value="{accion}"' in pie
    assert pie.count('name="desde" value="por-hacer"') == 3
    assert 'name="outcome_after"' in pie and 'name="note"' in pie
    responder = reverse("expedientes:s4_responder", args=[pid, caso.preguntas["b_f1"].pk])
    assert f'action="{responder}"' in pie and 'name="text"' in pie and 'name="scope"' in pie
    for nombre in ("s4_pedir_subsanacion", "s4_no_pedir_subsanacion"):
        assert f'action="{reverse(f"expedientes:{nombre}", args=[pid, resultado.pk])}"' in pie
    assert "Decisión de la Comisión" in _texto(pie)
    assert "Responder" in pie and "Pedir que se subsane" in pie and "No pedir" in pie
    assert "Confirmar" in pie and "Corregir" in pie and "Rechazar" in pie


def test_req191_el_operador_ve_la_ficha_sin_botones_y_con_la_nota(client, caso, operator_user):
    """REQ-191: un operador ve la ficha completa, sin formularios y con «Lo decide un evaluador.»."""
    client.logout()
    entrar(client, operator_user)
    html = completa(client, tab(caso))
    lista = lista_de(html)
    assert len(fichas_de(html)) == 7 and "<form" not in lista and "<button" not in lista
    assert lista.count("Lo decide un evaluador.") >= 7


# --- Lo que hace cada acción: vuelve a la lista con su aviso --------------------------------------


@pytest.mark.parametrize("accion, datos, requisito, oferta, texto", [
    ("confirmar", {}, 2, 0, "Se confirmó la propuesta de la oferta 1 para el requisito"),
    ("corregir", {"outcome_after": "no_cumple", "note": "No lo acredita."}, 2, 0,
     "Se corrigió la propuesta"),
    ("rechazar", {"note": "No es ese documento."}, 5, 0, "Se rechazó la propuesta"),
])
def test_req191_decidir_desde_la_ficha_vuelve_a_la_lista_y_el_punto_sale(
        client, caso, cuentas, accion, datos, requisito, oferta, texto):
    """REQ-191: confirmar, corregir y rechazar desde la ficha dejan la misma decisión, vuelven a la
    lista «Por hacer» con el aviso y el punto deja de estar por decidir."""
    resultado = resultado_de(caso, oferta, requisito)
    entrar(client, caso.user)
    url = reverse("expedientes:s4_decidir", args=[caso.procedure.pk, resultado.pk])
    ok, aviso, html = post_y_aviso(client, caso, client.post(
        url, {"action": accion, "desde": "por-hacer", **datos}))
    assert ok and texto in aviso and "quién y cuándo" in aviso
    assert am.Decision.objects.filter(result=resultado, action=accion).count() == 1
    assert len(fichas_de(html)) == cuentas.por_decidir - 1
    assert (oferta + 1, requisito + 1) not in [donde(f) for f in fichas_de(html)] or accion == "x"


def test_req191_una_decision_rechazada_vuelve_a_la_lista_con_el_motivo(client, caso):
    """REQ-191: sin el motivo que pide, la decisión no cambia nada y la lista lo dice."""
    resultado = resultado_de(caso, 0, 4)
    entrar(client, caso.user)
    url = reverse("expedientes:s4_decidir", args=[caso.procedure.pk, resultado.pk])
    ok, aviso, html = post_y_aviso(client, caso, client.post(
        url, {"action": "corregir", "desde": "por-hacer", "outcome_after": "cumple", "note": " "}))
    assert not ok and "motivo" in aviso.lower()
    assert not am.Decision.objects.filter(result=resultado).exists()
    assert len(fichas_de(html)) == 7


def test_req191_la_decision_desde_la_tabla_de_la_propuesta_no_cambia_de_destino(client, caso):
    """REQ-191: sin `desde`, la decisión sigue volviendo al aviso de la propuesta."""
    resultado = resultado_de(caso, 0, 2)
    entrar(client, caso.user)
    url = reverse("expedientes:s4_decidir", args=[caso.procedure.pk, resultado.pk])
    respuesta = client.post(url, {"action": "confirmar"})
    assert respuesta["Location"].endswith("#s4-aviso")


def test_req191_responder_desde_la_ficha_guarda_la_respuesta_con_su_alcance_y_la_pasa_a_respondidas(
        client, caso):
    """REQ-191 (criterio 6): la respuesta queda con su alcance, quién y cuándo; vuelve a la lista; la
    pregunta pasa a «Respondidas y cerradas» y ya no es una franja de su punto; el punto sigue por
    decidir hasta una evaluación nueva."""
    pregunta = caso.preguntas["a_f0"]
    entrar(client, caso.user)
    url = reverse("expedientes:s4_responder", args=[caso.procedure.pk, pregunta.pk])
    ok, aviso, html = post_y_aviso(client, caso, client.post(
        url, {"text": "Vigente hasta 2027.", "scope": "requisito"}))
    assert ok and "Se registró la respuesta" in aviso
    respuesta = am.Answer.objects.get(question=pregunta)
    assert respuesta.scope == "requisito" and respuesta.answered_by == caso.user
    cerradas = re.search(r'<details class="ph-plegado" id="ph-cerradas">.*?</details>\s*(?=<|$)',
                         lista_de(html), re.S).group(0)
    assert f'id="preg-{pregunta.pk}"' in cerradas and "Vigente hasta 2027." in cerradas
    assert f'id="preg-{pregunta.pk}"' not in "".join(fichas_de(html))
    assert len(fichas_de(html)) == 7 and "Respondidas y cerradas: 1 pregunta y 0 subsanaciones" in _texto(cerradas)
    # El botón de evaluar de nuevo lo respondido aparece al comienzo de la lista, antes de las clases.
    lista = lista_de(html)
    boton = lista.index('id="preg-reevaluar"')
    assert boton < lista.index('id="ph-puntos"')
    assert "Evaluar de nuevo el punto respondido" in _texto(lista)


def test_req191_pedir_no_pedir_y_revertir_la_subsanacion_desde_la_ficha(client, caso):
    """REQ-191: pedir, no pedir y revertir «no pedir» dejan su decisión y vuelven a la lista; la
    ficha del punto muestra el recorrido (quién, cuándo y motivo) y cambia sus acciones."""
    pid = caso.procedure.pk
    pedir = resultado_de(caso, 0, 1)  # falta la hoja de compliance
    no_pedir = resultado_de(caso, 1, 3)  # «no se encontró el documento»
    entrar(client, caso.user)
    ok, aviso, html = post_y_aviso(client, caso, client.post(
        reverse("expedientes:s4_pedir_subsanacion", args=[pid, pedir.pk]),
        {"note": "Se pide la hoja."}))
    assert ok and "Se pidió la subsanación de la oferta 1" in aviso
    mia = ficha_con(html, f"sub-{pedir.pk}")
    assert "Pedida por" in mia and "motivo: Se pide la hoja." in mia and "Agregar el documento" in mia
    assert "Pedir que se subsane" not in mia and len(fichas_de(html)) == 7
    ok, aviso, html = post_y_aviso(client, caso, client.post(
        reverse("expedientes:s4_no_pedir_subsanacion", args=[pid, no_pedir.pk]),
        {"note": "No es esencial."}))
    assert ok and "no pedir la subsanación" in aviso
    mia = ficha_con(html, f"sub-{no_pedir.pk}")
    assert "Se decidió no pedirla" in mia and "motivo: No es esencial." in mia
    assert "Revertir" in mia and "Pedir que se subsane" not in mia
    ok, aviso, html = post_y_aviso(client, caso, client.post(
        reverse("expedientes:s4_revertir_no_pedir", args=[pid, no_pedir.pk]),
        {"note": "Era esencial."}))
    assert ok and "revirtió" in aviso
    mia = ficha_con(html, f"sub-{no_pedir.pk}")
    assert "Se revirtió «no pedir»" in mia and "Pedir que se subsane" in mia and "No pedir" in mia


def test_req191_agregar_el_documento_y_evaluar_de_nuevo_desde_la_ficha(client, caso):
    """REQ-191: agregar el documento vuelve a la lista y la ficha muestra el documento agregado y
    «Evaluar de nuevo este requisito»; el pedido (que espera la lectura) vuelve con su aviso."""
    pid = caso.procedure.pk
    resultado = resultado_de(caso, 0, 1)
    entrar(client, caso.user)
    client.post(reverse("expedientes:s4_pedir_subsanacion", args=[pid, resultado.pk]),
                {"note": "Se pide la hoja."})
    subir = SimpleUploadedFile("hoja.pdf", (DATA / "poliza-caucion.pdf").read_bytes(),
                               content_type="application/pdf")
    ok, aviso, html = post_y_aviso(client, caso, client.post(
        reverse("expedientes:s4_agregar_documento", args=[pid, resultado.pk]),
        {"file": subir, "note": "Llegó hoy."}))
    assert ok and "Se agregó el documento a la oferta 1" in aviso
    mia = ficha_con(html, f"sub-{resultado.pk}")
    assert "Documento agregado: «" in mia and "Evaluar de nuevo este requisito" in mia
    evaluar = reverse("expedientes:s4_evaluar_subsanacion", args=[pid, resultado.pk])
    assert f'action="{evaluar}"' in mia
    ok, aviso, html = post_y_aviso(client, caso, client.post(evaluar))
    assert aviso  # se acepta o se rechaza (mientras se lee), pero vuelve con su aviso


def test_req191_evaluar_de_nuevo_lo_respondido_vuelve_a_la_lista(client, caso):
    """REQ-191: el pedido de evaluar de nuevo los puntos respondidos vuelve a la lista «Por hacer»;
    sin nada respondido se rechaza y el aviso lo dice."""
    entrar(client, caso.user)
    url = reverse("expedientes:s4_evaluar_respondidas", args=[caso.procedure.pk])
    ok, aviso, _ = post_y_aviso(client, caso, client.post(url))
    assert not ok and aviso


# --- Lo que tenía el bloque de preguntas y no es de un punto por decidir ---------------------------


def grupo(lista, ident):
    """El HTML del grupo plegado `ident`: desde su `<details>` hasta el siguiente grupo (o el fin)."""
    inicio = lista.index(f'<details class="ph-plegado" id="{ident}"')
    siguiente = lista.find('<details class="ph-plegado"', inicio + 10)
    return lista[inicio:] if siguiente < 0 else lista[inicio:siguiente]


def test_req191_los_grupos_plegados_traen_su_cuenta_y_sus_fichas(client, caso, cuentas):
    """REQ-191 (REQ-190): «De puntos ya decididos: N preguntas y N subsanaciones a la vista» y
    «Respondidas y cerradas: N», plegados; sus fichas se pueden seguir atendiendo; no cuentan en
    «Por hacer»."""
    html = _pagina(client, caso, "evaluacion")
    lista = lista_de(html)
    grupos = re.findall(r'<details class="ph-plegado" id="(ph-[a-z]+)">\s*<summary>(.*?)</summary>',
                        lista, re.S)
    assert [(i, _texto(t)) for i, t in grupos] == [
        ("ph-decididos", "De puntos ya decididos: 1 pregunta y 1 subsanación a la vista"),
        ("ph-cerradas", "Respondidas y cerradas: 0 preguntas y 0 subsanaciones")]
    assert " open" not in re.findall(r'<details class="ph-plegado"[^>]*>', lista)[0]
    decididos = grupo(lista, "ph-decididos")
    pregunta = caso.preguntas["b_f0"]  # de un punto ya confirmado
    assert f'id="preg-{pregunta.pk}"' in decididos
    assert reverse("expedientes:s4_responder", args=[caso.procedure.pk, pregunta.pk]) in decididos
    sub = resultado_de(caso, 1, 2)  # no determinado confirmado con una subsanación sin decidir
    assert f'id="sub-{sub.pk}"' in decididos
    assert reverse("expedientes:s4_pedir_subsanacion", args=[caso.procedure.pk, sub.pk]) in decididos
    # Son fichas del mismo punto, con el estado «Decidido», sus tres cajas y sin confirmar ni corregir.
    assert decididos.count('<section class="fte fte-pliego"') == 2
    assert decididos.count("Decidido") >= 2 and 'name="action"' not in decididos
    assert 'name="desde"' not in decididos
    assert cuentas.preguntas_de_decididos == 1 and cuentas.subsanaciones_de_decididos == 1
    assert cuentas.total == 10
    assert f"preg-{pregunta.pk}" not in "".join(fichas_de(html))


def test_req191_las_cuentas_de_los_grupos_son_las_del_modulo_con_otras_clases(
        client, caso_completo):
    """REQ-191: con una oferta sin evaluar, filas técnicas con ok y una pregunta de una fila técnica
    que espera el informe, el grupo de puntos decididos dice 0 y esa pregunta queda en el grupo de los
    que esperan el informe: no se pierde y no suma."""
    lista = lista_de(_pagina(client, caso_completo, "evaluacion"))
    assert "De puntos ya decididos: 0 preguntas y 0 subsanaciones a la vista" in _texto(lista)
    otros = grupo(lista, "ph-otros")
    assert "Abiertas de otros puntos: 1 pregunta y 0 subsanaciones" in _texto(otros)
    assert "Espera el informe técnico" in _texto(otros) and otros.count("<article") == 1


def test_req191_un_punto_con_dos_preguntas_es_una_ficha_con_las_dos(client, caso_completo):
    """REQ-191: dos preguntas abiertas del mismo punto: una ficha, dos preguntas numeradas en «Qué le
    pregunta a la Comisión» y una acción de responder por cada una."""
    html = _pagina(client, caso_completo, "evaluacion")
    con_dos = [f for f in fichas_de(html) if len(re.findall(r'<div class="op-q[^"]*" id="preg-', f)) == 2]
    assert len(con_dos) == 1
    ficha = con_dos[0]
    assert "Pregunta 1 de 2" in _texto(ficha) and "Pregunta 2 de 2" in _texto(ficha)
    assert ficha.count('name="scope"') == 2 and "Responder la pregunta 1" in _texto(ficha)


def test_req191_llegar_por_un_ancla_de_un_grupo_plegado_lo_abre():
    """REQ-191: el tablero abre los `<details>` que contienen el elemento al que apunta la
    dirección (`#preg-N`, `#sub-N`), además del detalle del tablero."""
    js = TABLERO_JS.read_text(encoding="utf-8")
    assert 'closest("details")' in js and ".open = true" in js


def test_req191_la_pestana_ya_no_tiene_el_bloque_ni_el_mosaico_de_preguntas(client, caso):
    """REQ-191 (criterio 5): ni mosaico «Preguntas a la Comisión» ni el bloque con ese título."""
    html = _pagina(client, caso, "evaluacion")
    assert "preguntas" not in _mosaicos(html)
    assert 'id="d-s4-preguntas"' not in html and 'id="m-preguntas"' not in html
    assert "Preguntas a la Comisión y pedidos de subsanación" not in html
    assert "Preguntas a la Comisión" not in _texto(html)
    assert html.count('id="s4-preguntas"') == 1 and 'id="s4-preguntas"' in lista_de(html)


def test_req191_los_mosaicos_de_la_seccion_y_el_numero_de_por_hacer_no_cambian(
        client, caso, cuentas):
    """REQ-191, T-442: «Evaluación y dictamen» ya no tiene mosaicos: el resumen del evaluador dice la
    misma cuenta de «Por hacer» (sin lo propuesto) y los accesos llevan a los detalles de siempre."""
    html = _pagina(client, caso, "evaluacion")
    assert not _mosaicos(html)
    assert 'aria-label="4 Para revisar, todas las ofertas"' in html
    for detalle in ("d-s4-propuesta", "d-s4-descartes", "d-s4-informe", "d-s4-dictamen",
                    "d-pendientes"):
        assert f'<div class="inline-detail" id="{detalle}"' in html, detalle


def test_req191_las_direcciones_viejas_abren_por_hacer(client, caso):
    """REQ-191: `?preg=abiertas` abre el detalle «Por hacer» y el ancla `s4-preguntas` está en su
    lista; los regresos de las acciones de preguntas llevan al aviso de esa lista."""
    entrar(client, caso.user)
    html = client.get(tab(caso) + "?preg=abiertas").content.decode()
    # T-442: el detalle «Por hacer» está en «Más detalle» y llega abierto.
    assert 'id="x-d-pendientes" open' in html and 'id="mas-detalle" open' in html
    assert 'id="s4-preguntas"' in lista_de(html)
    pregunta = caso.preguntas["a_f0"]
    respuesta = client.post(reverse("expedientes:s4_responder", args=[caso.procedure.pk, pregunta.pk]),
                            {"text": " "})
    assert respuesta["Location"].endswith("#por-hacer-aviso")


def test_req191_el_enlace_del_punto_responde_en_por_hacer(client, caso):
    """REQ-191: el panel del punto dice «Responder en Por hacer» y lleva a `#preg-N`, que existe."""
    entrar(client, caso.user)
    pregunta = caso.preguntas["a_f0"]
    url = reverse("expedientes:s4_par", args=[caso.procedure.pk, pregunta.offer_id,
                                              pregunta.requirement_id])
    html = client.get(url).content.decode()
    assert f'#preg-{pregunta.pk}">Responder en Por hacer</a>' in html
    assert "Responder en Preguntas a la Comisión" not in html
    assert f'id="preg-{pregunta.pk}"' in lista_de(completa(client, tab(caso)))


# --- Los grupos plegados dicen lo que contienen (REQ-190, REQ-191) ------------------------------------


@pytest.fixture
def caso_grupos(caso):
    """El procedimiento inventado más completo: además de lo de `caso`, un punto decidido con una
    subsanación pedida que espera el documento (B f3, «no se encontró el documento», confirmado), un
    punto decidido con el documento ya agregado (B f2), una subsanación que se decidió no pedir (A f1,
    confirmado) y una pregunta abierta de un punto rechazado (A f5)."""
    user, pid = caso.user, caso.procedure.pk
    por_a, por_b = caso.offers
    b3, b2, a1, a5 = (resultado_de(caso, 1, 3), resultado_de(caso, 1, 2), resultado_de(caso, 0, 1),
                      resultado_de(caso, 0, 5))
    decide(user, b3, am.Action.CONFIRMAR)  # ahora está decidido
    decide(user, a1, am.Action.CONFIRMAR)
    remedy.request_remedy(user, b3.pk, "Se pide la constancia.")
    remedy.request_remedy(user, b2.pk, "Se pide la hoja.")
    remedy.add_document(user, b2.pk, data=(DATA / "poliza-caucion.pdf").read_bytes(),
                        file_name="hoja.pdf", note="Llegó.")
    remedy.decline_remedy(user, a1.pk, "No es esencial.")
    decide(user, a5, am.Action.RECHAZAR, note="No es ese documento.")
    caso.rechazada = _pregunta(caso.procedure, por_a, caso.formal[5], a5)
    caso.b3, caso.b2, caso.a1, caso.a5 = b3, b2, a1, a5
    return caso


def _grupos(html):
    lista = lista_de(html)
    nombres = ("ph-decididos", "ph-cerradas", "ph-otros")
    return {n: grupo(lista, n) if f'id="{n}"' in lista else "" for n in nombres}, lista


def _resumen(bloque):
    return _texto(re.search(r"<summary>(.*?)</summary>", bloque, re.S).group(1))


def _por_clase(bloque):
    """`(preguntas, subsanaciones)` de las fichas que un grupo muestra."""
    return (len(re.findall(r'<div class="op-q[^"]*" id="preg-', bloque)),
            len(re.findall(r'<div class="op-q[^"]*" id="sub-', bloque)))


def test_req191_cada_caso_cae_en_el_grupo_que_le_corresponde(client, caso_grupos):
    """REQ-190, REQ-191: la subsanación pedida y la con documento agregado, de puntos decididos, van
    con lo que sigue en curso; la que no se pide y la pregunta respondida, a lo cerrado; la pregunta
    abierta de un punto rechazado, a «de otros puntos», con el estado de su punto."""
    c = caso_grupos
    grupos, lista = _grupos(_pagina(client, c, "evaluacion"))
    en_curso = grupos["ph-decididos"]
    for resultado in (c.b3, c.b2):
        assert f'id="sub-{resultado.pk}"' in en_curso
        assert f'id="sub-{resultado.pk}"' not in grupos["ph-cerradas"]
    assert "Pedida, falta el documento" in _texto(ficha_en(en_curso, f"sub-{c.b3.pk}"))
    assert "Documento agregado" in _texto(ficha_en(en_curso, f"sub-{c.b2.pk}"))
    assert f'id="sub-{c.a1.pk}"' in grupos["ph-cerradas"]
    assert "No se pide" in _texto(ficha_en(grupos["ph-cerradas"], f"sub-{c.a1.pk}"))
    otros = grupos["ph-otros"]
    assert f'id="preg-{c.rechazada.pk}"' in otros
    assert "Sin resultado" in _texto(ficha_en(otros, f"preg-{c.rechazada.pk}"))
    assert f'id="preg-{c.rechazada.pk}"' not in en_curso + grupos["ph-cerradas"]


def test_req191_cada_resumen_cuenta_las_fichas_de_su_grupo_por_clase(client, caso_grupos):
    """REQ-191: el resumen de cada grupo es «N preguntas y N subsanaciones» de las fichas que ese grupo
    muestra; los números del módulo (abiertas y por decidir de puntos decididos) coinciden con esas
    fichas."""
    c = caso_grupos
    html = _pagina(client, c, "evaluacion")
    grupos, _ = _grupos(html)
    for nombre, antes in (("ph-decididos", "De puntos ya decididos: "),
                          ("ph-cerradas", "Respondidas y cerradas: "),
                          ("ph-otros", "Abiertas de otros puntos: ")):
        preguntas, subsanaciones = _por_clase(grupos[nombre])
        assert grupos[nombre].count("<article") == preguntas + subsanaciones
        esperado = (f"{antes}{preguntas} pregunta{'' if preguntas == 1 else 's'} y "
                    f"{subsanaciones} subsanaci{'ón' if subsanaciones == 1 else 'ones'}")
        assert _resumen(grupos[nombre]).startswith(esperado), nombre
    with __import__("evaluon.journey.memo", fromlist=["x"]).scope():
        from evaluon.journey import memo
        modulo = por_hacer.de(memo.matrix_page(c.user, c.procedure.pk))
    en_curso = grupos["ph-decididos"]
    abiertas = len(re.findall(r'<div class="op-q" id="preg-', en_curso))
    por_decidir = len(re.findall(r'<div class="op-q op-q-sub" id="sub-', en_curso))
    assert (abiertas, por_decidir) == (modulo.preguntas_de_decididos,
                                       modulo.subsanaciones_de_decididos) == (1, 0)
    # Lo pedido y lo con documento están en la misma lista, pero ya no son «por decidir»: el módulo no
    # los cuenta y no hay subsanación por decidir en un punto decidido (el caso base trae la que sí).
    assert _por_clase(en_curso) == (1, 2)


def test_req190_ninguno_de_esos_casos_suma_en_por_hacer(client, caso_grupos):
    """REQ-190: las subsanaciones en curso, la que no se pide y la pregunta de un punto rechazado no
    suman a «Por hacer»: el total es el del módulo y no hay fichas de ellos entre los puntos por decidir."""
    c = caso_grupos
    html = _pagina(client, c, "evaluacion")
    with __import__("evaluon.journey.memo", fromlist=["x"]).scope():
        from evaluon.journey import memo
        modulo = por_hacer.de(memo.matrix_page(c.user, c.procedure.pk))
    cifras = [int(n) for n in re.findall(r'<span class="ph-n[^"]*">(\d+)</span>', lista_de(html))]
    from evaluon.journey import cuenta as cuenta_unica  # T-442: «Para revisar» es el de la cuenta única
    with __import__("evaluon.journey.memo", fromlist=["x"]).scope():
        revisar = cuenta_unica.of_procedure(c.user, c.procedure).para_revisar
    # T-453: los puntos y los informes son las líneas de «Qué falta para dictaminar»; la cifra es la de las observaciones.
    assert cifras[:1] == [modulo.n_observaciones]
    assert re.search(rf'<li data-falta="revisar">\s*<span class="rv-n[^"]*">{revisar}</span>', lista_de(html))
    por_decidir = "".join(fichas_de(html))
    for ancla in (f"sub-{c.b3.pk}", f"sub-{c.b2.pk}", f"sub-{c.a1.pk}", f"preg-{c.rechazada.pk}"):
        assert f'id="{ancla}"' not in por_decidir
    assert not _mosaicos(html)  # T-442: la pestaña no tiene mosaicos


def test_req191_las_acciones_siguen_ofrecidas_en_cada_grupo(client, caso_grupos):
    """REQ-191: agregar el documento, evaluar de nuevo y responder siguen ofrecidas donde están."""
    c, pid = caso_grupos, caso_grupos.procedure.pk
    grupos, _ = _grupos(_pagina(client, c, "evaluacion"))
    pedida = ficha_en(grupos["ph-decididos"], f"sub-{c.b3.pk}")
    assert reverse("expedientes:s4_agregar_documento", args=[pid, c.b3.pk]) in pedida
    agregada = ficha_en(grupos["ph-decididos"], f"sub-{c.b2.pk}")
    assert reverse("expedientes:s4_evaluar_subsanacion", args=[pid, c.b2.pk]) in agregada
    assert "Evaluar de nuevo este requisito" in agregada and "Agregar otro documento" in agregada
    rechazada = ficha_en(grupos["ph-otros"], f"preg-{c.rechazada.pk}")
    assert reverse("expedientes:s4_responder", args=[pid, c.rechazada.pk]) in rechazada
    no_pide = ficha_en(grupos["ph-cerradas"], f"sub-{c.a1.pk}")
    assert reverse("expedientes:s4_revertir_no_pedir", args=[pid, c.a1.pk]) in no_pide


def ficha_en(bloque, ancla):
    """La ficha de `bloque` que contiene el elemento con ese id."""
    en = bloque.index(f'id="{ancla}"')
    return bloque[bloque.rindex("<article", 0, en):bloque.index("</article>", en)]


# --- El primer panel -------------------------------------------------------------------------------


def test_req188_el_primer_panel_tiene_un_solo_por_hacer_y_nombra_los_puntos_por_decidir(
        client, caso, cuentas):
    """REQ-188, REQ-191: el primer panel ya no muestra «Preguntas a la Comisión» ni un segundo «Por
    hacer»; el general nombra los puntos por decidir con el número del módulo, y su detalle lleva cada
    punto por decidir a la lista «Por hacer» de Evaluación y dictamen."""
    entrar(client, caso.user)
    primero = client.get(reverse("expedientes:procedimiento", args=[caso.procedure.pk])
                         ).content.decode()
    assert "Preguntas a la Comisión" not in _texto(primero) and 'id="m-preguntas"' not in primero
    assert 'id="m-por-hacer-evaluacion"' not in primero
    general = _texto(_mosaicos(primero)["pendientes"])
    # T-442 (REQ-226): sin lo que el sistema propone; T-453: lo que espera la hoja es «espera un documento».
    assert "2 puntos para revisar · 2 puntos que esperan un documento" in general
    detalle = _detalle(primero, "d-pendientes")
    enlaces = re.findall(r'href="[^"]*evaluacion/\?oferta=\d+&amp;estado=\w+#(punto-\d+-\d+)"', detalle)
    assert len(enlaces) == cuentas.por_decidir - cuentas.propuestos  # cada punto, a su ficha en la lista


def test_req188_ninguna_pantalla_repite_el_titulo_de_un_mosaico(client, caso):
    """REQ-188: en la portada, las cinco secciones y el Cuadro de un procedimiento con evaluación no
    hay dos mosaicos con el mismo título en la misma pantalla."""
    entrar(client, caso.user)
    pid = caso.procedure.pk
    pantallas = [reverse(f"expedientes:{n}", args=[pid]) for n in
                 ("portada", "procedimiento", "pliego", "ofertas", "evaluacion", "normativas",
                  "cuadro")]
    for url in pantallas:
        respuesta = client.get(url, follow=True)
        assert respuesta.status_code == 200, url
        html = respuesta.content.decode()
        titulos = [_texto(t) for t in re.findall(r'<span class="th"><span>(.*?)</span>', html, re.S)]
        repetidos = {t for t in titulos if titulos.count(t) > 1}
        assert not repetidos, (url, repetidos)


# --- La hoja ----------------------------------------------------------------------------------------


def test_req191_la_hoja_de_la_lista_usa_solo_tokens_y_el_contraste_cubre_la_franja():
    """REQ-191: la hoja no trae colores propios (solo `var(--…)`) y el contraste de la franja «El
    sistema pregunta» (`--bg` sobre `--ink`) está declarado en `test_contraste.py`."""
    css = re.sub(r"/\*.*?\*/", "", LISTA_CSS.read_text(encoding="utf-8"), flags=re.S)
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(", css)
    assert "--ink" in css and "--bg" in css
    prueba = (Path(__file__).parent / "test_contraste.py").read_text(encoding="utf-8")
    assert "franja «El sistema pregunta»" in prueba


def test_req191_pliego_y_oferta_lado_a_lado_desde_1280_y_una_columna_bajo_900():
    """REQ-191: dos columnas mínimas desde 1280 px (el prototipo aprobado), una bajo 900 px; nada
    ensancha la página (columnas `minmax(0, 1fr)`, texto que corta en cualquier punto)."""
    css = LISTA_CSS.read_text(encoding="utf-8")
    assert re.search(r"@media \(max-width: 900px\)[^{]*\{[^}]*\.dec-fuentes\s*\{[^}]*minmax\(0, 1fr\);",
                     css)
    assert "minmax(0, 1fr) minmax(0, 1fr)" in css and "overflow-wrap: anywhere" in css
    assert "min-width: 0" in css


def test_req223_cada_punto_trae_su_numero_grande_y_su_recuadro_propio(client, caso, cuentas):
    """REQ-223: cada punto de la lista va en su recuadro (`article.dec`) con su número de orden (1, 2, 3 ...)
    decorativo (`aria-hidden`), y los estilos traen el espacio entre recuadros, el foco y la impresión."""
    entrar(client, caso.user)
    # La lista de «Espera un documento» (9 puntos): cada tarjeta, numerada desde 1 (feature 031).
    lista = seccion_lista(client.get(tab(caso) + "?estado=espera").content.decode())
    fichas = re.findall(r'<article class="dec [^"]*".*?</article>', lista, re.S)
    assert len(fichas) >= 3
    numeros = [re.search(r'<span class="dec-num"[^>]*>(\d+) de %d</span>' % len(fichas), f) for f in fichas]
    assert all(numeros) and [int(m.group(1)) for m in numeros] == list(range(1, len(fichas) + 1))
    assert all(f.count("dec-num") == 1 for f in fichas)
    css = LISTA_CSS.read_text(encoding="utf-8")
    for regla in (".ph .dec-num", ".ph .dec:hover", ".ph .dec:focus-within", ":has(details[open])",
                  ".ph .dec:target", "prefers-reduced-motion", "@media print"):
        assert regla in css
