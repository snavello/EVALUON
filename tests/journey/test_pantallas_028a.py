"""Las pantallas muestran «No se pudo evaluar» con su nombre y su acción, y la clase del requisito y su
cambio (feature 028, T-408; REQ-206, REQ-211; ADR-0083, ADR-0092).

Un procedimiento INVENTADO chico (2 ofertas, 9 requisitos: 6 formales y 3 filas técnicas), con
resultados guardados directo, sin el modelo (P4):

Oferta A: f0 y f1 «no se pudo evaluar» · f2 y f3 cumple · f4 duda sin cita · f5 no cumple · 3 filas
          técnicas que esperan el informe.
Oferta B: f1 «no se pudo evaluar» · el resto de los seis formales cumple · 3 filas técnicas.

Lo esperado: 3 puntos «No se pudo evaluar» (2 en la oferta A y 1 en la B), ninguno «Evidencia
insuficiente en la oferta»; la suma de los nueve resultados da los 18 puntos.
"""

from html import unescape
import re

import pytest
from django.urls import reverse

from evaluon.assessment import combine
from evaluon.assessment import models as am
from evaluon.journey import memo, opinion, por_hacer
from evaluon.journey import reevaluar as datos
from evaluon.tenders import models as m
from evaluon.tenders.services import review
from tests.accounts.test_session import TEST_PASSWORD
from tests.journey._evidencia import evidencia
from tests.assessment.test_matrix import decide, open_matrix
from tests.journey.proceso.conftest import (
    DUDA,
    PENDIENTE_INFORME,
    _oferta_con_documentos,
    _requirements,
)
from tests.journey.proceso.test_portada import entrar
from tests.assessment.test_clases_no_evaluables import new_version
from tests.journey.test_por_hacer import (  # noqa: F401  (fixture)
    _detalle,
    _mosaicos,
    _texto,
    caso,
)
from tests.tenders.scripted import GARANTIA, PAGO, script  # noqa: F401  (fixture)
from tests.tenders.test_review import case, req  # noqa: F401  (fixture y ayuda)

pytestmark = pytest.mark.django_db

NSE = (am.Outcome.NO_DETERMINADO, am.Doubt.NO_SE_PUDO_EVALUAR)
NOMBRE = "No se pudo evaluar"
EI = "Evidencia insuficiente en la oferta"
JERGA = re.compile(r"modelo|pedido|timeout|time-out|NO_SE_PUDO", re.I)


def _guardar(user, procedure, offer, resultados, *, numero=1):
    """Guarda una evaluación de `offer` con la versión `numero` de la matriz: `{requisito: resultado |
    (resultado, duda)}`. Un punto «no se pudo evaluar» lleva la explicación y la marca que deja
    `evaluate._not_evaluated` (T-392)."""
    version = procedure.matrix_versions.get(number=numero)
    request = am.Request.objects.create(
        procedure=procedure, matrix_version=version, offers=[offer.pk], requirements=None,
        cause=am.Cause.MATRIZ, requested_by=user)
    run = am.Run.objects.create(
        request=request, offer=offer, matrix_version=version, number=1, channel=am.Channel.SCREEN,
        documents=[], norms={}, models_used={}, parameters={}, prompt_versions={})
    guardados = {}
    for requisito, pedido in resultados.items():
        resultado, duda = pedido if isinstance(pedido, tuple) else (pedido, "")
        no_respondio = duda == am.Doubt.NO_SE_PUDO_EVALUAR
        guardados[requisito.pk] = am.Result.objects.create(
            run=run, offer=offer, requirement=requisito, outcome=resultado, doubt=duda,
            exigence=am.Exigence.CONDICION,
            explanation=combine.NOT_EVALUATED_NOTE if no_respondio else "Lo dice el texto.",
            facts={"no_se_pudo_evaluar": {"paso": "lectura", "intentos": 2}} if no_respondio
            else {})
    return guardados


@pytest.fixture
def con_nse(matrix, evaluator_user, fake_ai):
    """El procedimiento inventado de la docstring del módulo."""
    procedure = matrix.procedure
    f, t = _requirements(procedure)
    a = _oferta_con_documentos(procedure, evaluator_user, "Oferente A Sintético")
    b = _oferta_con_documentos(procedure, evaluator_user, "Oferente B Sintético")
    open_matrix()
    cumple = am.Outcome.CUMPLE
    ra = _guardar(evaluator_user, procedure, a, {
        f[0]: NSE, f[1]: NSE, f[2]: cumple, f[3]: cumple, f[4]: DUDA, f[5]: am.Outcome.NO_CUMPLE,
        **{r: PENDIENTE_INFORME for r in t}})
    rb = _guardar(evaluator_user, procedure, b, {
        f[0]: cumple, f[1]: NSE, f[2]: cumple, f[3]: cumple, f[4]: cumple, f[5]: cumple,
        **{r: PENDIENTE_INFORME for r in t}})
    return type("Caso", (), {"procedure": procedure, "user": evaluator_user, "offers": [a, b],
                             "formal": f, "tecnicas": t, "ra": ra, "rb": rb})()


@pytest.fixture
def cuentas(con_nse):
    with memo.scope():
        return por_hacer.de(memo.matrix_page(con_nse.user, con_nse.procedure.pk))


def pagina(client, caso, nombre, *args, query=""):
    entrar(client, caso.user)
    respuesta = client.get(reverse(f"expedientes:{nombre}", args=[caso.procedure.pk, *args]) + query)
    assert respuesta.status_code == 200
    return respuesta.content.decode()


# --- REQ-211: el nombre, en la única definición ------------------------------------------------------


def test_req211_el_punto_que_no_se_pudo_evaluar_tiene_nombre_y_no_es_evidencia_insuficiente(
        cuentas):
    """REQ-211: «No se pudo evaluar» es un resultado con nombre propio en la definición única, un
    cuarto sin determinar; sus cuentas, en singular y plural; los 3 puntos no son «evidencia
    insuficiente»."""
    assert por_hacer.RESULTADOS[por_hacer.NSE] == NOMBRE
    assert por_hacer.NSE in por_hacer.SIN_DETERMINAR
    assert [por_hacer.cuenta(por_hacer.NSE, n) for n in (1, 3)] == [
        "1 no se pudo evaluar", "3 no se pudieron evaluar"]
    assert por_hacer.cause(am.Doubt.NO_SE_PUDO_EVALUAR, quoted=True) == por_hacer.NSE
    assert por_hacer.cause(am.Doubt.NO_SE_PUDO_EVALUAR, quoted=False) == por_hacer.NSE
    assert cuentas.por_resultado[por_hacer.NSE] == 3
    assert cuentas.por_resultado[por_hacer.EI] == 0


def test_req211_la_suma_de_los_nueve_resultados_da_el_total_de_puntos(cuentas):
    """REQ-211: la suma de las cuentas por resultado sigue dando el total (también por oferta)."""
    assert list(por_hacer.RESULTADOS) == ["ok", "no", "ne", "cs", "fd", "pc", "pn", "ei", "df", "nse",
                                          "na", "esp", "pe"]
    assert cuentas.total_puntos == 18
    assert sum(cuentas.por_resultado.values()) == 18
    for numero, contados in cuentas.por_oferta.items():
        assert sum(contados.values()) == 9, numero
    assert cuentas.por_oferta[1][por_hacer.NSE] == 2 and cuentas.por_oferta[2][por_hacer.NSE] == 1
    # Se decide como los otros sin determinar: 3 por decidir, 5 + ... = los mismos T de siempre.
    assert cuentas.sin_determinar(sin_decidir=True)[por_hacer.NSE] == 3
    assert cuentas.por_decidir + cuentas.decididos == cuentas.de_los_que_no_esperan


# --- REQ-211: cada pantalla ----------------------------------------------------------------------------


def test_req211_el_cuadro_lo_nombra_lo_filtra_y_lo_cuenta_una_vez(client, con_nse, cuentas):
    """REQ-211: celdas, filtro, pie por oferta y leyenda del Cuadro dicen «No se pudo evaluar»; el
    filtro de «evidencia insuficiente» cuenta 0 y el filtro nuevo deja las dos filas con el punto."""
    html = pagina(client, con_nse, "cuadro", query="?estado=revisar")
    filtros = {a.group(1): int(a.group(2)) for a in re.finditer(
        r'<a class="rv-chip" href="[^"]*"[^>]*>([^<]*?) \((\d+)\)</a>', html)}
    assert filtros[NOMBRE] == 3  # T-446: las causas de «Para revisar»
    assert filtros[EI] == 0
    assert html.count(f'<small class="cu-nota">{NOMBRE}</small>') == 3  # la celda y su causa debajo
    # Las causas, en su orden, con «No se pudo evaluar» al final; los dos probables ya no son causas de
    # «Para revisar» (034, REQ-249: son estados propios).
    causas = re.findall(r'<a class="rv-chip" href="[^"]*causa=[^"]*"[^>]*>([^<]*?) \(\d+\)</a>', html)
    assert causas[:5] == ["Sin dato suficiente para decidir", "Falta saber si este punto aplica",
                          "Falta el documento", EI, NOMBRE]
    assert not [c for c in causas if "robablemente" in c]
    filtrado = pagina(client, con_nse, "cuadro", query="?filtro=no-se-pudo-evaluar")
    assert re.findall(r'class="cu-cel nd[^"]*"[^>]*>[^<]*<span class="cu-sr">[^<]*</span>'
                      r'Para revisar<small class="cu-nota">' + NOMBRE, filtrado)
    filas = filtrado.count('<th scope="row" class="cu-req">') - 1  # el pie también es «row»
    assert filas == 2  # f0 y f1


def test_req211_por_hacer_el_mosaico_y_la_lista_lo_cuentan_una_vez(client, con_nse, cuentas):
    """REQ-211: en «Evaluación y dictamen» hay un mosaico propio, el de «evidencia insuficiente»
    dice 0 y la lista «Por hacer» lo cuenta con las otras causas, sin sumarlo dos veces."""
    html = pagina(client, con_nse, "evaluacion")
    from tests.journey._lista_t442 import mosaicos_de_la_propuesta, texto_de
    # T-442: «Evaluación y dictamen» ya no dibuja los mosaicos; se leen los que declara el tema.
    mosaicos = {k: texto_de(t) for k, t in mosaicos_de_la_propuesta(con_nse.user,
                                                                    con_nse.procedure).items()}
    assert mosaicos["nosepudoevaluar"].startswith(f"{NOMBRE} 3 puntos")
    assert "volver a evaluar desde el Cuadro de cumplimiento" in mosaicos["nosepudoevaluar"]
    assert mosaicos["evidenciainsuficiente"].startswith(f"{EI} 0 puntos")
    lista = _texto(_detalle(html, "d-pendientes"))
    assert "3 no se pudieron evaluar" in lista
    assert cuentas.sin_determinar_por_decidir == 3 + 1  # f0, f1 (A y B) y la duda sin cita de A
    # La dona y su leyenda: los cuatro sin determinar con su nombre.
    assert html.count(f">{NOMBRE}<") >= 1


def test_req211_la_portada_y_el_mapa_lo_cuentan_una_vez(client, con_nse, cuentas):
    """REQ-211: el paso 4, su nota y el paso 6 de la portada (el mapa del proceso)."""
    texto = _texto(pagina(client, con_nse, "portada"))
    assert "3 no se pudieron evaluar" in texto
    assert "con evidencia insuficiente" not in texto
    # T-450: los cinco estados de la cuenta; los 3 que no se pudieron evaluar son parte de «Para revisar».
    assert ("De 18 puntos (9 requisitos × 2 ofertas evaluadas): 7 cumplen, 1 no cumple, 4 para revisar y "
            "6 esperan un documento (6 el informe técnico, 0 la hoja de compliance). Los 4 para revisar "
            "son 1 sin dato suficiente para decidir y 3 no se pudieron evaluar.") in texto


@pytest.mark.parametrize("pantalla", ["evaluacion", "portada", "cuadro"])
def test_req211_ninguna_pantalla_cuenta_el_punto_como_evidencia_insuficiente(
        client, con_nse, pantalla):
    """REQ-211: con tres puntos que no se pudieron evaluar y ninguna evidencia insuficiente, ninguna
    pantalla suma una cifra distinta de 0 a «Evidencia insuficiente en la oferta»."""
    texto = _texto(pagina(client, con_nse, pantalla))
    assert not re.search(r"[1-9]\d* con evidencia insuficiente", texto)
    assert not re.search(rf"{EI} [1-9]", texto)


def test_req211_el_resumen_de_la_propuesta_y_la_tabla_de_evaluacion_lo_nombran(client, con_nse):
    """REQ-211, T-453: «Resultado por oferta» es la tabla de los cinco estados y «No se pudo evaluar» va
    como aclaración agrupada bajo «Para revisar», con su número por oferta."""
    html = pagina(client, con_nse, "evaluacion")
    texto = _texto(html)
    encabezados = [h for h in re.findall(r"<th[^>]*>([^<]*)</th>", html)]
    assert NOMBRE not in encabezados
    assert re.search(r"Para revisar \d+: [^·]*\d+ no se pudieron? evaluar", texto)
    assert "nodeterminado" not in texto


# --- REQ-211: la frase, la pregunta y la opinión -----------------------------------------------------


def test_req211_la_opinion_del_punto_dice_su_nombre_su_frase_y_su_pregunta_sin_jerga(
        client, con_nse):
    """REQ-211: la opinión del punto lleva el nombre «No se pudo evaluar», una frase llana que dice que
    el sistema no llegó a evaluarlo y que se puede volver a intentar, y la pregunta por defecto en
    lenguaje de la Comisión (lo guardado no cambia)."""
    a = con_nse.offers[0]
    result = con_nse.ra[con_nse.formal[0].pk]
    assert result.doubt == am.Doubt.NO_SE_PUDO_EVALUAR
    guardada = combine._default_ask(combine.Combined(
        outcome=combine.OUT_NO_DETERMINADO, doubt=combine.NOT_EVALUATED,
        explanation=combine.NOT_EVALUATED_NOTE, ask=True))
    assert "el pedido al modelo no respondió" in guardada  # lo guardado no cambia
    am.Question.objects.create(procedure=con_nse.procedure, requirement=con_nse.formal[0],
                               offer=a, result=result, text=guardada, reason="duda")
    entrar(client, con_nse.user)
    url = reverse("expedientes:s4_par", args=[con_nse.procedure.pk, a.pk, con_nse.formal[0].pk])
    texto = _texto(client.get(url).content.decode())
    assert f"{NOMBRE} — el sistema no llegó a evaluar este punto; se puede volver a intentar" in texto
    assert "El sistema no llegó a evaluarlo: se puede volver a intentar solo con este punto." in texto
    assert "No se pudo evaluar este requisito: el sistema no obtuvo respuesta a tiempo" in texto
    cuerpo = texto[texto.index("Opinión del sistema"):]
    cuerpo = cuerpo[:cuerpo.index("Decisión de la Comisión")]
    assert not JERGA.search(cuerpo), JERGA.search(cuerpo)
    assert opinion.name_of(result, evidence=evidencia(result)) == NOMBRE
    # El panel del Cuadro dice lo mismo.
    panel = client.get(reverse("expedientes:cuadro", args=[con_nse.procedure.pk])
                       + f"?celda={a.pk}-{con_nse.formal[0].pk}").content.decode()
    assert NOMBRE in _texto(panel[panel.index('id="cu-panel"'):])


def test_req211_lo_que_guarda_assessment_no_cambia():
    """REQ-211: solo se cambia lo que se muestra: el motivo y la explicación guardados son los de la
    T-392."""
    assert am.Doubt.NO_SE_PUDO_EVALUAR == "no_se_pudo_evaluar"
    assert combine.NOT_EVALUATED_NOTE == ("No se pudo evaluar este requisito: el pedido al modelo "
                                          "no respondió a tiempo (dos intentos).")
    assert not JERGA.search(opinion.DOUBT_PHRASES[am.Doubt.NO_SE_PUDO_EVALUAR][0])
    assert not JERGA.search(opinion.plain_fixed(combine.NOT_EVALUATED_NOTE))


# --- REQ-211: la acción de volver a evaluar -----------------------------------------------------------


def test_req211_la_accion_aparece_solo_con_puntos_que_no_se_pudieron_evaluar(client, caso):
    """REQ-211: en un procedimiento sin puntos «No se pudo evaluar» el Cuadro no ofrece la acción."""
    html = pagina(client, caso, "cuadro")
    assert "cu-reevaluar" not in html and "Volver a evaluar" not in html


def test_req211_la_accion_dice_a_cuantos_puntos_se_aplica_y_es_un_formulario_con_csrf(
        client, con_nse):
    """REQ-211: un botón por oferta, con la cantidad de puntos, que envía por POST con CSRF (sin
    JavaScript)."""
    html = pagina(client, con_nse, "cuadro")
    franja = html[html.index('id="cu-reevaluar"'):]
    franja = franja[:re.search(r"</div>\s*</div>", franja).start()]
    botones = franja[franja.index('class="cu-botones"'):]
    assert botones.count("<form") == 2  # los dos botones, juntos en un mismo contenedor
    a, b = con_nse.offers
    assert "No se pudieron evaluar 3 puntos y siguen sin decidir." in _texto(franja)
    assert "Oferta 1 · Volver a evaluar 2 puntos" in _texto(franja)
    assert "Oferta 2 · Volver a evaluar 1 punto" in _texto(franja)
    assert franja.count('<form method="post"') == 2 and franja.count("csrfmiddlewaretoken") == 2
    assert reverse("expedientes:cuadro_reevaluar", args=[con_nse.procedure.pk, a.pk]) in franja
    assert "<script" not in franja


def _requests(procedure):
    return list(am.Request.objects.filter(procedure=procedure, cause=am.Cause.MANUAL))


def test_req211_pide_solo_los_puntos_de_esa_oferta_que_no_se_pudieron_evaluar(client, con_nse):
    """REQ-211: el POST pide la evaluación de esa oferta y de los requisitos de sus puntos «No se
    pudo evaluar», nada más, y vuelve al Cuadro con el mensaje."""
    a = con_nse.offers[0]
    entrar(client, con_nse.user)
    url = reverse("expedientes:cuadro_reevaluar", args=[con_nse.procedure.pk, a.pk])
    respuesta = client.post(url, follow=True)
    pedidos = _requests(con_nse.procedure)
    assert len(pedidos) == 1
    assert pedidos[0].offers == [a.pk]
    assert sorted(pedidos[0].requirements) == sorted(r.pk for r in con_nse.formal[:2])
    assert pedidos[0].requested_by == con_nse.user
    texto = _texto(respuesta.content.decode())
    assert ("Se pidió volver a evaluar 2 puntos de la oferta 1 que no se pudieron evaluar."
            in texto)


def test_req211_con_un_pedido_en_curso_lo_dice_y_no_ofrece_la_accion(client, con_nse):
    """REQ-211: el servicio admite un solo pedido en curso por procedimiento: la pantalla lo dice en
    lugar de ofrecer la acción y un segundo POST no pide nada."""
    a, b = con_nse.offers
    entrar(client, con_nse.user)
    client.post(reverse("expedientes:cuadro_reevaluar", args=[con_nse.procedure.pk, a.pk]))
    html = client.get(reverse("expedientes:cuadro", args=[con_nse.procedure.pk])).content.decode()
    franja = _texto(html[html.index('id="cu-reevaluar"'):html.index('id="cu-reevaluar"') + 900])
    assert "Ya hay una evaluación de este procedimiento en espera o en curso" in franja
    assert "Volver a evaluar" not in franja
    segunda = client.post(reverse("expedientes:cuadro_reevaluar",
                                  args=[con_nse.procedure.pk, b.pk]), follow=True)
    assert "Ya hay un pedido de evaluación de este procedimiento" in _texto(
        segunda.content.decode())
    assert len(_requests(con_nse.procedure)) == 1


def test_req211_la_accion_exige_el_rol_y_no_acepta_get(client, con_nse, read_user):
    """REQ-211: sin rol de la Comisión, 403 y ningún pedido; un GET no pide nada (405)."""
    a = con_nse.offers[0]
    url = reverse("expedientes:cuadro_reevaluar", args=[con_nse.procedure.pk, a.pk])
    entrar(client, con_nse.user)
    assert client.get(url).status_code == 405
    client.logout()
    assert client.login(username=read_user.username, password=TEST_PASSWORD)
    assert client.post(url).status_code == 403
    assert _requests(con_nse.procedure) == []
    # Quien no tiene el rol tampoco ve la acción en el Cuadro.
    html = client.get(reverse("expedientes:cuadro", args=[con_nse.procedure.pk])).content.decode()
    assert "Volver a evaluar" not in html


def test_req211_una_oferta_ajena_da_404_y_los_puntos_se_calculan_en_el_servidor(client, con_nse):
    """REQ-211: una oferta que no es del procedimiento da 404; los puntos del pedido salen de la
    evaluación guardada, no del formulario."""
    entrar(client, con_nse.user)
    assert client.post(reverse("expedientes:cuadro_reevaluar",
                               args=[con_nse.procedure.pk, 999999])).status_code == 404
    with memo.scope():
        page = memo.matrix_page(con_nse.user, con_nse.procedure.pk)
        assert set(datos.requirement_ids_by_offer(page)) == {o.pk for o in con_nse.offers}


# --- REQ-211: la acción en el detalle del punto -------------------------------------------------------


def _url_punto(con_nse, offer, requirement):
    return reverse("expedientes:punto_reevaluar", args=[con_nse.procedure.pk, offer.pk,
                                                         requirement.pk])


def test_req211_el_detalle_ofrece_volver_a_evaluar_solo_en_un_punto_que_no_se_pudo_evaluar(
        client, con_nse):
    """REQ-211: la página y el panel del Cuadro traen «Volver a evaluar este punto» (POST con CSRF)
    antes de «Decisión de la Comisión», solo en un punto «No se pudo evaluar»."""
    a, f = con_nse.offers[0], con_nse.formal
    entrar(client, con_nse.user)
    pk = con_nse.procedure.pk
    paginas = (reverse("expedientes:s4_par", args=[pk, a.pk, f[0].pk]),
               reverse("expedientes:cuadro", args=[pk]) + f"?celda={a.pk}-{f[0].pk}")
    for url in paginas:
        html = client.get(url).content.decode()
        html = html[html.index('id="cu-panel"'):] if "cu-panel" in html else html
        assert "Volver a evaluar este punto" in html, url
        assert html.index("Volver a evaluar este punto") < html.index("Decisión de la Comisión")
        assert _url_punto(con_nse, a, f[0]) in html and "csrfmiddlewaretoken" in html
    otro = client.get(reverse("expedientes:s4_par", args=[pk, a.pk, f[2].pk])).content.decode()
    assert "Volver a evaluar este punto" not in otro


def test_req211_volver_a_evaluar_el_punto_pide_solo_ese_par(client, con_nse):
    """REQ-211: el POST pide esa oferta y solo ese requisito (aunque la oferta tenga otro punto
    «No se pudo evaluar») y vuelve al detalle del punto con el aviso."""
    a, f = con_nse.offers[0], con_nse.formal
    entrar(client, con_nse.user)
    respuesta = client.post(_url_punto(con_nse, a, f[1]), {"desde": "par"}, follow=True)
    pedidos = _requests(con_nse.procedure)
    assert len(pedidos) == 1 and pedidos[0].offers == [a.pk]
    assert pedidos[0].requirements == [f[1].pk]
    assert "Se pidió volver a evaluar este punto de la oferta 1." in _texto(
        respuesta.content.decode())
    # Un punto que no es «No se pudo evaluar» no pide nada.
    client.post(_url_punto(con_nse, a, f[2]))
    assert len(_requests(con_nse.procedure)) == 1


def test_req211_el_punto_exige_el_rol_y_con_un_pedido_en_curso_no_se_ofrece(
        client, con_nse, read_user):
    """REQ-211: sin rol, 403 y ningún pedido; con un pedido en curso el detalle lo dice en lugar de
    ofrecer la acción y un segundo POST no pide nada."""
    a, f = con_nse.offers[0], con_nse.formal
    entrar(client, con_nse.user)
    client.post(_url_punto(con_nse, a, f[0]))
    pagina_punto = reverse("expedientes:s4_par", args=[con_nse.procedure.pk, a.pk, f[1].pk])
    texto = _texto(client.get(pagina_punto).content.decode())
    assert "Ya hay una evaluación de este procedimiento en espera o en curso" in texto
    assert "Volver a evaluar este punto" not in texto
    segunda = client.post(_url_punto(con_nse, a, f[1]), follow=True)
    assert "Ya hay un pedido de evaluación de este procedimiento" in _texto(
        segunda.content.decode())
    assert len(_requests(con_nse.procedure)) == 1
    client.logout()
    assert client.login(username=read_user.username, password=TEST_PASSWORD)
    assert client.post(_url_punto(con_nse, a, f[1])).status_code == 403
    assert len(_requests(con_nse.procedure)) == 1


# --- REQ-211 (P3): un punto que la Comisión ya decidió no se ofrece para volver a evaluar -----------------


@pytest.fixture
def con_uno_decidido(con_nse):
    """`con_nse` con el punto f0 de la oferta A confirmado por la Comisión: sigue llamándose «No se pudo
    evaluar», pero ya no está por decidir."""
    decide(con_nse.user, con_nse.ra[con_nse.formal[0].pk], am.Action.CONFIRMAR)
    return con_nse


def test_req211_un_punto_decidido_conserva_su_nombre_y_su_cuenta(con_uno_decidido):
    """REQ-211: el punto decidido sigue «No se pudo evaluar» en las cuentas por resultado."""
    with memo.scope():
        cuentas = por_hacer.de(memo.matrix_page(con_uno_decidido.user,
                                                con_uno_decidido.procedure.pk))
    assert cuentas.por_resultado[por_hacer.NSE] == 3
    assert cuentas.sin_determinar(sin_decidir=True)[por_hacer.NSE] == 2


def test_req211_un_punto_decidido_no_se_ofrece_ni_en_la_franja_ni_en_el_detalle(
        client, con_uno_decidido):
    """REQ-211: la franja cuenta y ofrece solo los puntos sin decidir; el detalle del decidido no trae
    «Volver a evaluar este punto» y el del otro sí."""
    c = con_uno_decidido
    a, f = c.offers[0], c.formal
    html = pagina(client, c, "cuadro")
    franja = _texto(html[html.index('id="cu-reevaluar"'):][:1500])
    assert "No se pudieron evaluar 2 puntos y siguen sin decidir." in franja
    assert "Oferta 1 · Volver a evaluar 1 punto" in franja
    assert "Oferta 2 · Volver a evaluar 1 punto" in franja
    pk = c.procedure.pk
    decidido = client.get(reverse("expedientes:s4_par", args=[pk, a.pk, f[0].pk])).content.decode()
    assert "Volver a evaluar este punto" not in decidido
    assert "Confirmado" in _texto(decidido)
    sin_decidir = client.get(reverse("expedientes:s4_par", args=[pk, a.pk, f[1].pk]))
    assert "Volver a evaluar este punto" in sin_decidir.content.decode()


def test_req211_el_servidor_no_pide_un_punto_decidido_mandado_a_mano(client, con_uno_decidido):
    """REQ-211: un POST a mano sobre el punto decidido no pide nada y avisa; el de la oferta pide solo
    el punto sin decidir."""
    c = con_uno_decidido
    a, f = c.offers[0], c.formal
    entrar(client, c.user)
    respuesta = client.post(_url_punto(c, a, f[0]), follow=True)
    assert _requests(c.procedure) == []
    assert "la Comisión ya lo decidió" in _texto(respuesta.content.decode())
    client.post(reverse("expedientes:cuadro_reevaluar", args=[c.procedure.pk, a.pk]))
    pedidos = _requests(c.procedure)
    assert len(pedidos) == 1 and pedidos[0].requirements == [f[1].pk]


def test_req211_el_rol_va_antes_que_la_busqueda_de_la_oferta(client, con_nse, read_user):
    """REQ-211: sin rol, una oferta ajena da 403 (no 404) en las dos vistas: el rol se exige antes de
    buscar la oferta, aunque el servicio también lo exija."""
    assert client.login(username=read_user.username, password=TEST_PASSWORD)
    pk, f = con_nse.procedure.pk, con_nse.formal[0]
    assert client.post(reverse("expedientes:cuadro_reevaluar", args=[pk, 999999])).status_code == 403
    assert client.post(reverse("expedientes:punto_reevaluar",
                               args=[pk, 999999, f.pk])).status_code == 403
    assert _requests(con_nse.procedure) == []


# --- REQ-206: la clase del requisito a la vista -------------------------------------------------------


@pytest.fixture
def con_clases(matrix, evaluator_user, fake_ai):
    """Una oferta con la versión 2 de la matriz, con el 3.º requisito formal condicional y el 4.º de la
    Administración (un requisito validado no cambia: la clase va en una versión nueva)."""
    procedure = matrix.procedure
    f, _ = _requirements(procedure)
    a = _oferta_con_documentos(procedure, evaluator_user, "Oferente A Sintético")
    open_matrix()
    new_version(procedure, evaluator_user, {f[2].number: m.Applicability.CONDICIONAL,
                                            f[3].number: m.Applicability.ADMINISTRACION})
    f2, t2 = _requirements_v2(procedure)
    guardados = _guardar(evaluator_user, procedure, a, {
        **{r: am.Outcome.CUMPLE for r in f2[:3] + f2[4:]}, **{r: PENDIENTE_INFORME for r in t2}},
        numero=2)
    return type("Caso", (), {"procedure": procedure, "user": evaluator_user, "offer": a,
                             "formal": f2, "guardados": guardados})()


def _requirements_v2(procedure):
    rows = list(procedure.matrix_versions.get(number=2).requirements.order_by("number"))
    return ([r for r in rows if r.category != "tecnico"],
            [r for r in rows if r.category == "tecnico"])


DEPENDE = "si la oferta cotiza en moneda extranjera"  # el que deja `new_version`


def test_req206_el_detalle_del_punto_muestra_la_clase_condicional_y_su_depende_de(
        client, con_clases):
    """REQ-206: la página del punto y el panel del Cuadro dicen la clase cuando no es «Obligatorio
    para todos», con su «depende de»; un punto para todos no la repite."""
    a, f = con_clases.offer, con_clases.formal
    esperado = f"Clase del requisito: Condicional · depende de «{DEPENDE}»"
    entrar(client, con_clases.user)
    pk = con_clases.procedure.pk
    pagina_del_punto = reverse("expedientes:s4_par", args=[pk, a.pk, f[2].pk])
    panel = reverse("expedientes:cuadro", args=[pk]) + f"?celda={a.pk}-{f[2].pk}"
    assert esperado in _texto(client.get(pagina_del_punto).content.decode())
    html = client.get(panel).content.decode()
    assert esperado in _texto(html[html.index('id="cu-panel"'):])
    para_todos = client.get(reverse("expedientes:s4_par", args=[pk, a.pk, f[0].pk]))
    assert "Clase del requisito" not in para_todos.content.decode()
    assert m.Applicability.CONDICIONAL.label == "Condicional"


def test_req206_la_clase_usa_los_nombres_de_una_sola_definicion(con_clases):
    """REQ-206: el nombre sale de `Applicability` (`APPLICABILITY_NAMES`), el de toda la matriz, y el
    punto de la Administración no es una fila del Cuadro (no se evalúa)."""
    nombre = review.APPLICABILITY_NAMES["administracion"]
    assert nombre == m.Applicability.ADMINISTRACION.label == "De la Administración"
    f = con_clases.formal
    assert f[3].get_applicability_display() == nombre
    with memo.scope():
        page = memo.matrix_page(con_clases.user, con_clases.procedure.pk)
        assert f[3].pk not in {r.pk for r in page.requirements}


def _historial(client, user, requirement):
    entrar(client, user)
    respuesta = client.get(reverse("tenders:history", args=[requirement.pk]))
    assert respuesta.status_code == 200
    return _texto(respuesta.content.decode())


def test_req206_el_historial_de_un_cambio_de_clase_muestra_la_de_antes_y_la_de_despues(
        client, evaluator_user, case):
    """REQ-206: «Antes» y «Después» del historial dicen la clase y su «depende de»: un cambio solo
    de clase ya no se lee igual antes que después."""
    requirement = req(case, PAGO)
    pedazo = " ".join(PAGO.split())[:20]
    review.correct(evaluator_user, requirement.pk, applicability="condicional", depends_on=pedazo)
    texto = _historial(client, evaluator_user, requirement)
    assert "Antes: Económico · Obligatorio para todos · " in texto
    assert f"Después: Económico · Condicional · depende de «{pedazo}» · " in texto
    antes = re.search(r"Antes: (.*?) Después:", texto).group(1)
    despues = re.search(r"Después: (.*?)(?: «|$)", texto).group(1)
    assert antes != despues


def test_req206_un_cambio_que_no_toca_la_clase_no_la_repite_y_lo_anterior_no_cambia(
        client, evaluator_user, case):
    """REQ-206: un cambio de renglones de un requisito «Obligatorio para todos» se lee como antes (sin
    clase), y un cambio guardado antes de que existieran las clases (sin la clave) tampoco la dice."""
    requirement = req(case, PAGO)
    review.correct(evaluator_user, requirement.pk, category="formal", items="1, 2")
    texto = _historial(client, evaluator_user, requirement)
    assert "Antes: Económico · Propuesto" in texto and "Después: Formal · renglones 1, 2" in texto
    assert "Obligatorio para todos" not in texto and "Clase" not in texto
    cambio = m.RequirementChange.objects.get(requirement=requirement)
    for lado in ("before", "after"):
        datos_lado = getattr(cambio, lado)
        datos_lado.pop("applicability")
        datos_lado.pop("depends_on")
        setattr(cambio, lado, datos_lado)
    assert review_class_lines(cambio) == ("", "")


def review_class_lines(cambio):
    from evaluon.tenders.views import review as vista
    return vista.class_lines(cambio.before, cambio.after)


def test_req206_la_pantalla_vieja_de_la_matriz_muestra_la_clase_de_cada_fila(
        client, evaluator_user, case):
    """REQ-206: `tenders/matrix.html` (la que dibuja una corrección rechazada) dice la clase de cada
    fila, con el «depende de» si es condicional."""
    requirement = req(case, PAGO)
    pedazo = " ".join(PAGO.split())[:20]
    review.correct(evaluator_user, requirement.pk, applicability="condicional", depends_on=pedazo)
    entrar(client, evaluator_user)
    respuesta = client.post(reverse("tenders:review_correct", args=[requirement.pk]),
                            {"applicability": "inventada"})
    assert respuesta.status_code == 400
    texto = _texto(unescape(respuesta.content.decode()))
    assert f"Condicional · depende de «{pedazo}»" in texto
    assert texto.count("Obligatorio para todos") >= 1


# --- REQ-206: el paso que dice «N requisitos» -------------------------------------------------------


def test_req206_el_paso_2_dice_cuantos_requisitos_se_evaluan_y_cuantos_no(client, caso):
    """REQ-206: con filas posteriores o de la Administración, el paso 2 dice cuántos requisitos se
    evalúan y cuántos no; con una matriz donde todos se evalúan, el texto queda como antes."""
    antes = _texto(pagina(client, caso, "portada"))
    assert "9 requisitos · versión 1 validada" in antes
    assert "se evalúan contra las ofertas" not in antes
    f = caso.formal
    new_version(caso.procedure, caso.user, {
        f[3].number: m.Applicability.CONDICIONAL, f[4].number: m.Applicability.POSTERIOR,
        f[5].number: m.Applicability.ADMINISTRACION})
    despues = _texto(pagina(client, caso, "portada"))
    assert ("9 requisitos: 7 se evalúan contra las ofertas; 2 son posteriores a la adjudicación "
            "o de la Administración · versión 2 validada") in despues
    new_version(caso.procedure, caso.user, {f[4].number: m.Applicability.TODOS})
    uno = _texto(pagina(client, caso, "portada"))
    assert ("9 requisitos: 8 se evalúan contra las ofertas; 1 es posterior a la adjudicación o "
            "de la Administración · versión 3 validada") in uno


# --- REQ-211: un procedimiento anterior no cambia ----------------------------------------------------


def test_req211_sin_puntos_que_no_se_pudieron_evaluar_ninguna_cuenta_cambia(client, caso):
    """REQ-211: con una matriz anterior (todas las clases «para todos», sin el motivo nuevo) las
    cuentas por resultado son las de antes, la suma da el total y las pantallas no ofrecen nada
    nuevo salvo el nombre en el filtro y el pie, en cero."""
    with memo.scope():
        page = memo.matrix_page(caso.user, caso.procedure.pk)
        cuentas = por_hacer.de(page)
        assert cuentas.por_resultado[por_hacer.NSE] == 0
        assert sum(cuentas.por_resultado.values()) == cuentas.total_puntos == 18
        assert datos.of(page, caso.user, caso.procedure) is None
    html = pagina(client, caso, "cuadro", query="?estado=revisar")
    texto = _texto(html)
    assert f"{NOMBRE} (0)" in texto  # la causa, en cero
    assert "Clase del requisito" not in html
    portada = _texto(pagina(client, caso, "portada"))
    assert "no se pudo evaluar" not in portada and "no se pudieron evaluar" not in portada
