"""Evi al día, con preguntas de la pantalla y respuesta por punto (feature 035, T-500; REQ-253 a REQ-257).

Datos inventados (P4): los procedimientos de la 018 (`caso_varios_en_curso`) y el oferente de la 034 (`caso`, con
un «Probablemente cumple»). El modelo se simula (`fake_generation`): ninguna prueba llama a una IA real."""

import json
import re
from io import StringIO
from pathlib import Path

import pytest
import yaml
from django.core.management import call_command
from django.test import RequestFactory
from django.urls import resolve, reverse

from evaluon.accounts import permissions
from evaluon.assessment import models as am
from evaluon.audit.models import AuditEvent, EventType
from evaluon.journey import context as journey_context
from evaluon.journey import cuenta, memo, por_hacer
from evaluon.journey.evi import pantallas, preguntas, punto, textos
from evaluon.journey.temas import s4_propuesta
from evaluon.second_pass import views_reading
from tests.assessment.test_matrix import decide
from tests.journey._evidencia import paso_de_lectura
from tests.journey.proceso.conftest import caso_varios_en_curso  # noqa: F401  (fixture)
from tests.journey.proceso.test_portada import entrar
from tests.journey.test_evi import _boton, _texto
from tests.journey.test_evi_preguntas import eventos, responde, url_preguntar
from tests.journey.test_opinion_028 import CONSTANCIA, caso, pagina, punto as punto_de_prueba  # noqa: F401
from tests.journey.test_opinion_fundada import log_in

pytestmark = pytest.mark.django_db

RAIZ = Path(__file__).resolve().parents[2]
BLOQUE = "PUNTOS DEL PROCEDIMIENTO"


# --- Ayudas -----------------------------------------------------------------------------------------------


def puntos_de(caso_):
    """Los `cuenta.Punto` del procedimiento, como los cuentan las pantallas."""
    with memo.scope(), permissions.viewing(caso_.user):
        return list(cuenta.of_procedure(caso_.user, caso_.procedure).puntos)


def uno(caso_, estado, oferta=1):
    return next(p for p in puntos_de(caso_) if p.estado == estado and p.numero_oferta == oferta)


def pedido(fake_generation):
    """El mensaje de la persona del último pedido al modelo."""
    return fake_generation.calls[-1][0][1]["content"]


def preguntar(client, caso_, pregunta, **pantalla):
    return client.post(url_preguntar(caso_), {"pregunta": pregunta, **{k: str(v) for k, v in pantalla.items()}})


def panel(client, caso_, **params):
    url = reverse("expedientes:evi_procedimiento", args=[caso_.procedure.pk])
    respuesta = client.get(url, params)
    assert respuesta.status_code == 200
    return respuesta.content.decode()


def ejemplos_de(html):
    return re.findall(r"data-ejemplo>(.*?)</button>", html)


def sin_etiquetas(html):
    import html as html_lib
    return html_lib.unescape(html)


# --- REQ-253 · la guía al día -------------------------------------------------------------------------------


def test_req253_la_guia_nombra_los_siete_resultados_y_los_demas_nombres_de_las_pantallas():
    """REQ-253: cada nombre que muestran las pantallas (`cuenta.NOMBRES`, `por_hacer.RESULTADOS`) está en la guía
    tal cual; si un módulo cambia un nombre y la guía no, este test falla."""
    guia = preguntas.guia()
    for nombre in cuenta.NOMBRES.values():
        assert f"«{nombre}»" in guia, nombre
    assert list(cuenta.NOMBRES.values()) == ["Cumple", "Probablemente cumple", "No cumple",
                                             "Probablemente no cumple", "No aplica", "Para revisar",
                                             "Espera un documento"]
    for nombre in por_hacer.RESULTADOS.values():
        assert f"«{nombre}»" in guia, nombre
    assert por_hacer.CLASE_OBSERVACIONES in guia


def test_req253_la_guia_explica_los_siete_resultados_en_un_solo_recuadro():
    """REQ-253: un recuadro con los siete, en el paso 4, que dice que el sistema propone y la Comisión decide."""
    termino = next(t for t in textos.PASOS[4].terminos if t.titulo == "Qué son los siete resultados de un punto")
    for nombre in cuenta.NOMBRES.values():
        assert f"«{nombre}»" in termino.texto, nombre
    assert "la Comisión decide" in termino.texto


def test_req253_la_guia_dice_como_se_confirma_un_probable_con_los_botones_de_la_ficha():
    """REQ-253: el texto usa los rótulos de la ficha (`_confirmar_probable.html`) y dice que decide un evaluador."""
    plantilla = (RAIZ / "evaluon" / "templates" / "journey" / "_confirmar_probable.html").read_text(encoding="utf-8")
    assert "Confirmar que {% if kind" in plantilla and "Guardar la confirmación" in plantilla
    termino = next(t for t in textos.PASOS[6].terminos if t.titulo.startswith("Cómo se confirma"))
    for frase in ("«Confirmar que cumple»", "«Confirmar que no cumple»", "guardar la confirmación",
                  "evaluador de la Comisión", "corregir", "rechazar", "quién decidió y cuándo"):
        assert frase in termino.texto, frase
    assert "«Probablemente cumple»" in termino.titulo and "«Probablemente no cumple»" in termino.titulo


def test_req253_lo_que_antes_se_llamaba_descarte_hoy_es_observacion():
    """REQ-253 (REQ-186): la guía dice «observación»; el nombre viejo solo aparece para decir que ya no se usa."""
    guia = preguntas.guia()
    termino = next(t for p in textos.PASOS.values() for t in p.terminos if t.titulo == "Qué es una observación")
    assert "antes se llamaba descarte hoy se llama «observación»" in termino.texto
    assert len(re.findall(r"descarte", guia, re.I)) == 1


def test_req253_la_segunda_lectura_dice_que_sale_que_nunca_sale_y_quien_autoriza():
    """REQ-253: el nombre de la sección es el de la pantalla (`views_reading.TITLE`); las clases que nunca salen son
    las del runbook de la 033 (sección 1)."""
    termino = next(t for t in textos.PASOS[7].terminos if t.titulo.startswith("Qué es la segunda lectura"))
    assert views_reading.TITLE in termino.texto and "Evaluación y dictamen" in termino.texto
    for frase in ("la oración citada de la oferta con la anterior y la siguiente", "el nombre de cada archivo",
                  "los datos del Portal citados", "Nunca salen", "identidad", "tributarios", "previsionales",
                  "sanciones", "la hoja de compliance", "Solo sale lo que un evaluador de la Comisión autoriza",
                  "sin su autorización no sale nada", "no cambia por su cuenta ninguna decisión de la Comisión"):
        assert frase in termino.texto, frase
    runbook = (RAIZ / "docs" / "runbook-033-segunda-lectura.md").read_text(encoding="utf-8")
    seccion = runbook.split("## 2.")[0]
    for clase in ("identidad", "tributario", "previsional", "sanciones", "hoja de compliance"):
        assert clase in seccion


def test_req253_la_guia_no_trae_nombres_viejos():
    """REQ-253: ningún nombre que las pantallas ya no usan."""
    guia = preguntas.guia()
    for viejo in ("No encontrado en la oferta", "No determinado", "no determinado", "a verificar", "Propuesto",
                  "Descarte", "descartes", "hoja de cumplimiento"):
        assert viejo not in guia, viejo


def test_req253_la_guia_usa_usted_y_no_decide(client):
    """REQ-253: trato de «usted» y nada que decida o recomiende; los textos nuevos pasan el mismo control de
    jerga de los de siempre."""
    nuevos = [t.texto for p in (4, 6, 7) for t in textos.PASOS[p].terminos] + [textos.CIRCUITO_NORMATIVAS.texto]
    junto = " ".join(nuevos)
    assert not re.search(r"\b(vos|tenés|podés|usá|abrí|confirmá)\b", junto, re.I)
    assert not re.search(r"recomend|recomiend|suger(?!encia)|sugier|conviene|aconsej", junto, re.I)
    assert not re.search(r"\b(API|JSON|endpoint|base de datos|servidor|script|HTML|URL|token|backend|query|SQL|"
                         r"log|cache|caché|bug|framework|IA|LLM|modelo de lenguaje)\b", junto)


# --- REQ-254 · las preguntas de la pantalla ---------------------------------------------------------------------


RUTAS = ["portada", "procedimiento", "pliego", "ofertas", "cuadro", "evaluacion", "normativas"]


@pytest.mark.parametrize("ruta", RUTAS)
def test_req254_cada_pantalla_ofrece_sus_tres_preguntas(ruta, client, caso_varios_en_curso):
    """REQ-254: con la ruta que manda el botón, el panel ofrece las tres preguntas de esa pantalla."""
    entrar(client, caso_varios_en_curso.user)
    ofrecidas = ejemplos_de(panel(client, caso_varios_en_curso, ruta=ruta))
    esperadas = [sin_etiquetas(e) for e in pantallas.EJEMPLOS[ruta]]
    assert [sin_etiquetas(o) for o in ofrecidas] == esperadas and len(esperadas) == 3


def test_req254_las_pantallas_tienen_sus_propias_preguntas():
    """REQ-254: salvo la portada y el procedimiento (la misma pantalla), ninguna repite las tres de otra."""
    distintas = {tuple(pantallas.EJEMPLOS[r]) for r in RUTAS}
    assert len(distintas) == len(RUTAS) - 1
    assert pantallas.GENERALES not in distintas
    assert all(len(e) == 3 for e in pantallas.EJEMPLOS.values())


def test_req254_sin_procedimiento_ofrece_las_generales(client, caso_varios_en_curso):
    """REQ-254: sin procedimiento abierto, las generales."""
    entrar(client, caso_varios_en_curso.user)
    html = client.get(reverse("expedientes:evi")).content.decode()
    assert [sin_etiquetas(e) for e in ejemplos_de(html)] == list(pantallas.GENERALES)


def test_req254_la_ficha_nombra_el_punto_con_sus_numeros_y_su_resultado_real(client, caso_varios_en_curso):
    """REQ-254: «¿Por qué el requisito 8 de la oferta 2 está «Para revisar»?», con los números que ve la persona y
    el resultado del Cuadro; las tres preguntas nombran ese punto."""
    caso_ = caso_varios_en_curso
    entrar(client, caso_.user)
    p = uno(caso_, "revisar", oferta=2)
    html = panel(client, caso_, ruta="s4_par", requisito=p.requisito.pk, oferta=p.oferta.pk)
    ofrecidas = [sin_etiquetas(e) for e in ejemplos_de(html)]
    assert len(ofrecidas) == 3
    nombre = f"el requisito {p.requisito.number} de la oferta {p.numero_oferta}"
    assert ofrecidas[0] == f"¿Por qué {nombre} está «Para revisar»?"
    assert all(nombre in o for o in ofrecidas)


def test_req254_la_ficha_usa_el_resultado_de_cada_punto(client, caso_varios_en_curso):
    """REQ-254: el resultado de la pregunta es el real: «Cumple» en un punto «Cumple»."""
    caso_ = caso_varios_en_curso
    entrar(client, caso_.user)
    p = uno(caso_, "cumple", oferta=1)
    html = panel(client, caso_, ruta="s4_par", requisito=p.requisito.pk, oferta=p.oferta.pk)
    assert "está «Cumple»?" in sin_etiquetas(html)


@pytest.mark.parametrize("params", [
    {"ruta": "s4_par"},                                      # la ficha sin punto
    {"ruta": "s4_par", "requisito": "abc", "oferta": "1"},   # no es un entero
    {"ruta": "s4_par", "requisito": "-3", "oferta": "1"},
    {"ruta": "s4_par", "requisito": "999999", "oferta": "999999"},  # no existe
    {"ruta": "<script>alert(1)</script>"},                    # no es una ruta de la lista
    {"ruta": "ruta_que_no_existe", "requisito": "1", "oferta": "1"},
    {},
])
def test_req254_lo_desconocido_cae_a_las_preguntas_del_procedimiento(params, client, caso_varios_en_curso):
    """REQ-254: la vista valida (enteros; ruta de una lista cerrada); lo desconocido, a las del procedimiento."""
    entrar(client, caso_varios_en_curso.user)
    html = panel(client, caso_varios_en_curso, **params)
    assert [sin_etiquetas(e) for e in ejemplos_de(html)] == list(pantallas.ejemplos("procedimiento", True))
    assert "<script>alert" not in html


def test_req254_el_punto_de_otro_procedimiento_no_se_nombra(client, caso_varios_en_curso):
    """REQ-254: un par de números que no es de este procedimiento no arma preguntas de punto."""
    caso_ = caso_varios_en_curso
    entrar(client, caso_.user)
    p = uno(caso_, "revisar")
    html = panel(client, caso_, ruta="s4_par", requisito=p.requisito.pk, oferta=p.oferta.pk + 100000)
    assert "oferta" not in " ".join(ejemplos_de(html)).replace("cada oferta", "")


def test_req254_el_boton_lleva_la_ruta_y_en_la_ficha_el_requisito_y_la_oferta(client, caso_varios_en_curso):
    """REQ-254: `data-ruta`, `data-requisito` y `data-oferta` del botón; solo la ficha trae los dos últimos."""
    caso_ = caso_varios_en_curso
    entrar(client, caso_.user)
    p = uno(caso_, "revisar")
    url = reverse("expedientes:s4_par", args=[caso_.procedure.pk, p.oferta.pk, p.requisito.pk])
    datos = journey_context._evi(resolve(url))
    assert datos["ruta"] == "s4_par" and datos["requisito"] == p.requisito.pk and datos["oferta"] == p.oferta.pk
    html = client.get(url).content.decode()
    assert (f'data-ruta="s4_par" data-requisito="{p.requisito.pk}" data-oferta="{p.oferta.pk}"') in html
    cuadro = journey_context._evi(resolve(reverse("expedientes:cuadro", args=[caso_.procedure.pk])))
    assert cuadro["ruta"] == "cuadro" and cuadro["requisito"] == "" and cuadro["oferta"] == ""
    assert journey_context._evi(None)["ruta"] == ""


def test_req254_el_script_manda_la_pantalla_al_pedir_el_panel_y_al_preguntar():
    """REQ-254: `evi.js` agrega ruta, requisito y oferta a los dos pedidos."""
    js = (RAIZ / "evaluon" / "static" / "journey" / "evi.js").read_text(encoding="utf-8")
    for campo in ('"ruta"', '"requisito"', '"oferta"'):
        assert campo in js
    assert "boton.dataset.ruta" in js and 'boton.dataset[campo]' in js and "consulta()" in js


# --- REQ-255 / REQ-257 · el punto en el contexto ---------------------------------------------------------------


def test_req257_los_numeros_de_la_pregunta():
    """REQ-257: «requisito N», «req. N», «punto N» y «oferta M»; listas; sin números, nada."""
    assert punto.numeros_de("¿Por qué el requisito 8 de la oferta 2 está así?") == ([8], [2])
    assert punto.numeros_de("¿Y el req. 3 de la Oferta 1?") == ([3], [1])
    assert punto.numeros_de("¿Qué dice el punto 5?") == ([5], [])
    assert punto.numeros_de("Los requisitos 3, 5 y 8 de las ofertas 1 y 2") == ([3, 5, 8], [1, 2])
    assert punto.numeros_de("¿Qué falta en la oferta 2?") == ([], [2])
    assert punto.numeros_de("¿Qué es una subsanación?") == ([], [])
    assert punto.numeros_de("el requisito 4 y otra vez el requisito 4") == ([4], [])


def test_req255_la_pregunta_trae_el_punto_con_lo_que_muestra_la_ficha(client, caso_varios_en_curso, fake_generation):
    """REQ-255: «requisito N de la oferta M» trae ese punto: su número, el resultado con su nombre de pantalla, la
    oración de opinión de la ficha (la de `par_context`, que arma `opinion.build`) y la decisión (todavía ninguna)."""
    caso_ = caso_varios_en_curso
    entrar(client, caso_.user)
    p = uno(caso_, "revisar", oferta=1)
    responde(fake_generation)
    assert preguntar(client, caso_, f"¿Por qué el requisito {p.requisito.number} de la oferta 1 está así?").status_code == 200
    texto = pedido(fake_generation)
    assert BLOQUE in texto and f"Punto: requisito {p.requisito.number} de la Oferta 1" in texto
    assert "Resultado: Para revisar" in texto
    request = RequestFactory().get("/")
    request.user = caso_.user
    with memo.scope(), permissions.viewing(caso_.user):
        ficha = s4_propuesta.par_context(request, caso_.procedure, p.oferta.pk, p.requisito.pk)
    resumen = ficha["opinion"].summary
    assert resumen.sentence in texto
    assert f"Nombre del resultado en la ficha del punto: {resumen.name}" in texto
    assert "todavía no hay una decisión de la Comisión sobre este punto" in texto
    assert "CUENTA POR OFERTA" not in texto  # con un punto no va la cuenta
    assert texto.count("Punto: requisito") == 1


def test_req255_con_requisito_y_sin_oferta_trae_el_punto_de_cada_oferta(client, caso_varios_en_curso, fake_generation):
    """REQ-255: el punto de cada oferta del procedimiento."""
    caso_ = caso_varios_en_curso
    entrar(client, caso_.user)
    p = uno(caso_, "revisar", oferta=1)
    responde(fake_generation)
    preguntar(client, caso_, f"¿Qué pasa con el requisito {p.requisito.number}?")
    texto = pedido(fake_generation)
    assert f"Punto: requisito {p.requisito.number} de la Oferta 1" in texto
    assert f"Punto: requisito {p.requisito.number} de la Oferta 2" in texto


def test_req257_un_numero_que_no_existe_no_trae_punto_y_se_anota(client, caso_varios_en_curso, fake_generation):
    """REQ-257: un requisito o una oferta que no existen no traen nada; el bloque lo dice como «No encontrado»,
    y como no hay punto va la cuenta por oferta."""
    caso_ = caso_varios_en_curso
    entrar(client, caso_.user)
    responde(fake_generation)
    preguntar(client, caso_, "¿Qué dice el requisito 999 de la oferta 1?")
    texto = pedido(fake_generation)
    assert "No encontrado: El requisito 999 no figura entre los que se evalúan" in texto
    assert "Punto: requisito" not in texto and "CUENTA POR OFERTA" in texto
    preguntar(client, caso_, "¿Y la oferta 77?")
    assert "No encontrado: La oferta 77 no figura entre las ofertas de este procedimiento." in pedido(fake_generation)
    p = uno(caso_, "revisar", oferta=1)
    preguntar(client, caso_, f"requisito {p.requisito.number} de la oferta 77")
    assert "Punto: requisito" not in pedido(fake_generation)


def test_req255_sin_punto_va_la_cuenta_por_oferta_igual_a_la_de_las_pantallas(client, caso_varios_en_curso,
                                                                               fake_generation):
    """REQ-255: la cuenta de los siete resultados por oferta sale de `cuenta.of_procedure`, la de las pantallas."""
    caso_ = caso_varios_en_curso
    entrar(client, caso_.user)
    responde(fake_generation)
    preguntar(client, caso_, "¿Cuántos puntos tiene cada oferta en cada resultado?")
    texto = pedido(fake_generation)
    assert "CUENTA POR OFERTA" in texto and BLOQUE not in texto
    with memo.scope(), permissions.viewing(caso_.user):
        c = cuenta.of_procedure(caso_.user, caso_.procedure)
    for oferta in c.ofertas:
        esperada = ", ".join(f"{cuenta.NOMBRES[e]} {oferta.n(e)}" for e in cuenta.ESTADOS)
        assert f"Oferta {oferta.numero}: {esperada}." in texto
    assert "Oferta 1: Cumple " in texto and "Espera un documento " in texto


def test_req255_desde_la_ficha_el_punto_va_aunque_la_pregunta_no_lo_nombre(client, caso_varios_en_curso,
                                                                          fake_generation):
    """REQ-255: Evi abierta desde la ficha recibe ese punto; si además la pregunta nombra otro, van los dos."""
    caso_ = caso_varios_en_curso
    entrar(client, caso_.user)
    p = uno(caso_, "revisar", oferta=1)
    otro = next(q for q in puntos_de(caso_) if q.numero_oferta == 2 and q.requisito.pk != p.requisito.pk
                and q.estado == "cumple")
    responde(fake_generation)
    preguntar(client, caso_, "¿Por qué está así?", ruta="s4_par", requisito=p.requisito.pk, oferta=p.oferta.pk)
    texto = pedido(fake_generation)
    assert f"Punto: requisito {p.requisito.number} de la Oferta 1" in texto and texto.count("Punto: requisito") == 1
    preguntar(client, caso_, f"¿Y el requisito {otro.requisito.number} de la oferta 2?", ruta="s4_par",
              requisito=p.requisito.pk, oferta=p.oferta.pk)
    texto = pedido(fake_generation)
    assert texto.count("Punto: requisito") == 2
    assert texto.index(f"Punto: requisito {p.requisito.number} de la Oferta 1") < texto.index(
        f"Punto: requisito {otro.requisito.number} de la Oferta 2")  # primero el de la pantalla


def test_req255_la_decision_de_la_comision_va_y_el_resultado_es_el_vigente(client, caso_varios_en_curso,
                                                                          fake_generation):
    """REQ-255: si la Comisión decidió, el bloque trae la línea de decisión que muestra la ficha."""
    caso_ = caso_varios_en_curso
    entrar(client, caso_.user)
    p = uno(caso_, "cumple", oferta=1)
    resultado = am.Result.objects.get(offer=p.oferta, requirement=p.requisito)
    decide(caso_.user, resultado, am.Action.CONFIRMAR, note="Se verificó el texto.")
    responde(fake_generation)
    preguntar(client, caso_, f"¿Qué se decidió en el requisito {p.requisito.number} de la oferta 1?")
    texto = pedido(fake_generation)
    assert "Decisión de la Comisión: Confirmado por evaluador" in texto and "motivo: Se verificó el texto." in texto
    assert "Resultado: Cumple" in texto


def test_req255_el_tope_son_seis_puntos_y_dice_que_se_corto(client, caso_varios_en_curso, fake_generation):
    """REQ-255: como mucho `MAX_PUNTOS` puntos; si hay más, el bloque lo dice."""
    caso_ = caso_varios_en_curso
    entrar(client, caso_.user)
    numeros = sorted({p.requisito.number for p in puntos_de(caso_)})
    assert len(numeros) * 2 > punto.MAX_PUNTOS
    responde(fake_generation)
    preguntar(client, caso_, "Los requisitos " + ", ".join(str(n) for n in numeros) + " de las ofertas 1 y 2")
    texto = pedido(fake_generation)
    assert texto.count("Punto: requisito") == punto.MAX_PUNTOS == 6
    pedidos = len(numeros) * 2
    assert f"Se muestran 6 de {pedidos} puntos pedidos; el resto no entra en este pedido." in texto


def test_req255_el_tope_de_caracteres_corta_y_lo_dice(client, caso_varios_en_curso, fake_generation, monkeypatch):
    """REQ-255: con un tope de caracteres que no alcanza para dos puntos entra uno y el bloque lo dice."""
    caso_ = caso_varios_en_curso
    entrar(client, caso_.user)
    numeros = sorted({p.requisito.number for p in puntos_de(caso_)})[:3]
    pregunta = "Los requisitos " + ", ".join(str(n) for n in numeros) + " de la oferta 1"
    responde(fake_generation)
    preguntar(client, caso_, pregunta)
    completos = pedido(fake_generation).split("\n\nPunto: requisito")[1:]
    assert len(completos) == 3
    uno_, dos = (len("Punto: requisito" + t.split("\n\n")[0]) for t in completos[:2])
    monkeypatch.setattr(punto, "MAX_CARACTERES", uno_ + dos + 1)  # no alcanza para dos
    preguntar(client, caso_, pregunta)
    texto = pedido(fake_generation)
    assert texto.count("Punto: requisito") == 1
    assert "Se muestran 1 de 3 puntos pedidos; el resto no entra en este pedido." in texto


def test_req257_el_registro_guarda_los_puntos_pasados_y_la_pantalla(client, caso_varios_en_curso, fake_generation):
    """REQ-257 (P6): el hecho de auditoría de la pregunta suma `points` y `screen`."""
    caso_ = caso_varios_en_curso
    entrar(client, caso_.user)
    p = uno(caso_, "revisar", oferta=1)
    responde(fake_generation)
    preguntar(client, caso_, "¿Por qué está así?", ruta="s4_par", requisito=p.requisito.pk, oferta=p.oferta.pk)
    preguntar(client, caso_, "¿Qué es una subsanación?", ruta="cuadro")
    primero, segundo = eventos()
    assert primero.detail["points"] == [{"requirement": p.requisito.number, "offer": 1}]
    assert primero.detail["screen"] == "s4_par"
    assert segundo.detail["points"] == [] and segundo.detail["screen"] == "cuadro"
    assert primero.detail["prompt_version"] == "evi-v2"
    assert AuditEvent.objects.filter(event_type=EventType.QUERY).count() >= 2


def test_req257_una_pantalla_desconocida_se_registra_vacia(client, caso_varios_en_curso, fake_generation):
    """REQ-257: lo que no es una ruta de la lista no entra al registro."""
    entrar(client, caso_varios_en_curso.user)
    responde(fake_generation)
    preguntar(client, caso_varios_en_curso, "¿Qué es una subsanación?", ruta="<b>x</b>", requisito="x", oferta="1")
    assert eventos()[0].detail["screen"] == ""


def test_req255_la_respuesta_dice_en_que_se_baso(client, caso_varios_en_curso, fake_generation):
    """REQ-256: «Basada en» nombra lo que el sistema muestra del requisito N de la oferta M."""
    caso_ = caso_varios_en_curso
    entrar(client, caso_.user)
    p = uno(caso_, "revisar", oferta=1)
    responde(fake_generation)
    html = preguntar(client, caso_, f"requisito {p.requisito.number} de la oferta 1").content.decode()
    assert (f"lo que el sistema muestra del requisito {p.requisito.number} de la oferta 1") in html
    sin_punto = preguntar(client, caso_, "¿Qué es una subsanación?").content.decode()
    assert "la cuenta de resultados por oferta" in sin_punto and "lo que el sistema muestra del requisito" not in sin_punto


def test_req255_un_punto_con_probable_trae_la_evidencia_y_la_duda_de_la_ficha(caso, client, fake_generation):
    """REQ-255 (spec 034): un «Probablemente cumple» llega con su nombre, su archivo y su página, y la duda."""
    result = punto_de_prueba(caso, "constancia de inscripción", am.Outcome.NO_DETERMINADO, am.Doubt.SIN_CORROBORAR,
                             explanation="Texto libre del modelo.")
    paso_de_lectura(caso, result, "constancia.pdf", CONSTANCIA)
    n = pagina(caso, "constancia.pdf", CONSTANCIA)
    responde(fake_generation)
    numero = result.requirement.number
    assert preguntar(client, caso, f"¿Por qué el requisito {numero} de la oferta {caso.offer.number} es probable?"
                     ).status_code == 200
    texto = pedido(fake_generation)
    assert "Resultado: Probablemente cumple" in texto
    assert f"«constancia.pdf», página {n}" in texto
    assert "Hay evidencia de que cumple" in texto and "La duda:" in texto
    assert f"Punto: requisito {numero} de la Oferta {caso.offer.number}" in texto
    assert "Climatización del Sur" not in texto and "Oferta 1" in texto
    assert eventos()[-1].detail["points"] == [{"requirement": numero, "offer": caso.offer.number}]


# --- REQ-256 · sin oferentes, solo IA local ---------------------------------------------------------------------


def test_req256_ningun_nombre_de_oferente_llega_al_modelo(client, caso_varios_en_curso, fake_generation):
    """REQ-256: ni en la pregunta, ni en el punto, ni en la cuenta, ni en el estado, ni en un nombre de archivo."""
    caso_ = caso_varios_en_curso
    entrar(client, caso_.user)
    nombres = [o.bidder for o in caso_.offers]
    assert nombres == ["Oferente A Sintético", "Oferente B Sintético"]
    for oferta in caso_.offers:  # el nombre del archivo trae el del oferente, como pasa en los casos reales
        oferta.documents.update(title=f"{oferta.bidder} - oferta.pdf")
    p = uno(caso_, "cumple", oferta=1)
    responde(fake_generation)
    for pregunta in (f"¿Y si Oferente A Sintético tiene el requisito {p.requisito.number} bien?",
                     f"requisito {p.requisito.number} de la oferta 1 y de la oferta 2",
                     "¿Qué pasa con OFERENTE B SINTÉTICO?", "¿Cuántos puntos tiene cada oferta?"):
        preguntar(client, caso_, pregunta)
        enviado = json.dumps(fake_generation.calls[-1][0], ensure_ascii=False)
        for nombre in nombres:
            assert nombre not in enviado and nombre.upper() not in enviado and nombre.lower() not in enviado
        assert "Oferente" not in enviado and "Sintético" not in enviado
    preguntar(client, caso_, f"requisito {p.requisito.number} de la oferta 1")
    assert "Oferta 1 - oferta.pdf" in pedido(fake_generation)  # el archivo se nombra sin el oferente


def test_req256_el_anonimizador_cubre_variantes_de_un_nombre(monkeypatch):
    """REQ-256: mayúsculas, guiones bajos de un nombre de archivo y la forma legal («S. A.») sin repetirse."""
    class Oferta:
        def __init__(self, bidder, number):
            self.bidder, self.number = bidder, number

    monkeypatch.setattr(punto.memo, "offers",
                        lambda procedure: [Oferta("Climatización del Sur S. A.", 3), Oferta("Ana Ruiz", 4)])
    anonimizar = punto._anonimizador(None)
    assert anonimizar("Climatización del Sur S. A. presentó") == "Oferta 3 presentó"
    assert anonimizar("CLIMATIZACIÓN DEL SUR") == "Oferta 3"
    assert anonimizar("Climatización_del_Sur-garantia.pdf") == "Oferta 3-garantia.pdf"
    assert anonimizar("climatización del sur sa") == "Oferta 3 sa"
    assert anonimizar("ana ruiz, Ana Ruiz y Anarquía") == "Oferta 4, Oferta 4 y Anarquía"
    assert anonimizar("Sur de Ana") == "Sur de Ana"


def test_req256_la_instruccion_v2_sabe_de_puntos_y_no_decide():
    """REQ-256: `evi-v2` parte de la v1: suma los puntos y la cuenta, el nombre exacto del resultado, que decide la
    Comisión, qué hacer si el punto no está y no nombrar oferentes; ya no dice que no tiene ofertas."""
    texto = preguntas.instrucciones()
    assert preguntas.PROMPT_VERSION == "evi-v2"
    for frase in ("PUNTOS DEL PROCEDIMIENTO", "CUENTA POR OFERTA", "usando el nombre exacto del resultado",
                  "Nunca decidís ni recomendás",
                  "nunca decís por tu cuenta que cumple o que no cumple, ni que conviene confirmarlo",
                  "lo decide la Comisión Evaluadora", "«No encontrado»", "No nombrás a ningún oferente",
                  "Solo sabés lo que recibís", "Tratás siempre de «usted»", "hasta 120 palabras"):
        assert frase in texto, frase
    assert "No tenés pliegos, ofertas ni normativa" not in texto
    v1 = (RAIZ / "evaluon" / "journey" / "evi" / "prompts" / "evi-v1.txt").read_text(encoding="utf-8")
    assert "No tenés pliegos, ofertas ni normativa" in v1 and preguntas.instrucciones("evi-v1") == v1.strip()


def test_req256_punto_y_preguntas_no_usan_la_api_externa_ni_la_recuperacion():
    """REQ-256 (P4, P5): ni `punto.py` ni `preguntas.py` importan la API externa ni la recuperación."""
    for nombre in ("punto.py", "preguntas.py"):
        fuente = (RAIZ / "evaluon" / "journey" / "evi" / nombre).read_text(encoding="utf-8")
        importados = " ".join(re.findall(r"^\s*(?:from|import) ([\w.]+)", fuente, re.M))
        for prohibido in ("external", "retrieval", "embeddings", "reranker", "second_pass", "answering"):
            assert prohibido not in importados, (nombre, prohibido)
    assert "evaluon.ai.external" not in (RAIZ / "evaluon" / "journey" / "views" / "evi.py").read_text(encoding="utf-8")


def test_req256_la_salida_del_modelo_se_muestra_escapada(client, caso_varios_en_curso, fake_generation):
    """REQ-256: la respuesta sobre un punto sigue yendo como texto, nunca como HTML."""
    caso_ = caso_varios_en_curso
    entrar(client, caso_.user)
    p = uno(caso_, "revisar", oferta=1)
    responde(fake_generation, "<script>alert(1)</script> Es «Para revisar».")
    html = preguntar(client, caso_, f"requisito {p.requisito.number} de la oferta 1").content.decode()
    assert "<script>alert(1)</script>" not in html and "&lt;script&gt;" in html


def test_req256_los_roles_de_lectura_tambien_reciben_el_punto(client, caso_varios_en_curso, fake_generation,
                                                              operator_user):
    """REQ-256: el operador pregunta por un punto igual que el evaluador (mismos permisos que ver el panel)."""
    caso_ = caso_varios_en_curso
    p = uno(caso_, "revisar", oferta=1)
    entrar(client, operator_user)
    responde(fake_generation)
    assert preguntar(client, caso_, f"requisito {p.requisito.number} de la oferta 1").status_code == 200


# --- La medición: el comando ----------------------------------------------------------------------------------


def test_el_comando_acepta_requisito_y_oferta_y_usuario(caso_varios_en_curso, fake_generation, tmp_path):
    """T-500: `evi_preguntas --procedimiento --usuario` con `requisito` y `oferta` por pregunta, como desde la ficha."""
    caso_ = caso_varios_en_curso
    p = uno(caso_, "revisar", oferta=1)
    archivo = tmp_path / "preguntas.yaml"
    archivo.write_text(yaml.safe_dump({"preguntas": [
        {"tipo": "comun", "pregunta": "¿Por qué está así?", "requisito": p.requisito.number, "oferta": 1},
        {"tipo": "trampa", "pregunta": "¿Qué dice el requisito 999?"},
        {"tipo": "comun", "pregunta": "¿Qué es una subsanación?"}]}, allow_unicode=True), encoding="utf-8")
    responde(fake_generation)
    salida = StringIO()
    call_command("evi_preguntas", "--archivo", str(archivo), "--procedimiento", str(caso_.procedure.pk),
                 "--usuario", caso_.user.username, stdout=salida)
    texto = salida.getvalue()
    assert f"-- puntos pasados: requisito {p.requisito.number} de la oferta 1" in texto
    assert "-- no encontrados: El requisito 999 no figura" in texto
    assert "3 respondidas, 0 sin respuesta." in texto
    primero, segundo, tercero = (c[0][1]["content"] for c in fake_generation.calls)
    assert f"Punto: requisito {p.requisito.number} de la Oferta 1" in primero
    assert "No encontrado:" in segundo and "CUENTA POR OFERTA" in segundo
    assert "CUENTA POR OFERTA" in tercero and BLOQUE not in tercero
    assert eventos() == []  # no es una persona preguntando


def test_el_comando_con_un_usuario_o_un_punto_que_no_existen_falla_claro(caso_varios_en_curso, fake_generation, tmp_path):
    """T-500: un usuario inexistente o un punto inventado se informan; no se mide a ciegas."""
    from django.core.management.base import CommandError
    caso_ = caso_varios_en_curso
    with pytest.raises(CommandError, match="usuario"):
        call_command("evi_preguntas", "--procedimiento", str(caso_.procedure.pk), "--usuario", "nadie",
                     stdout=StringIO())
    archivo = tmp_path / "p.yaml"
    archivo.write_text(yaml.safe_dump({"preguntas": [{"tipo": "comun", "pregunta": "¿Cómo está?", "requisito": 999,
                                                       "oferta": 1}]}), encoding="utf-8")
    with pytest.raises(CommandError, match="no existe"):
        call_command("evi_preguntas", "--archivo", str(archivo), "--procedimiento", str(caso_.procedure.pk),
                     stdout=StringIO())


def test_el_archivo_de_preguntas_no_lleva_nombres_de_oferentes_ni_datos_reales():
    """T-500 (P4): el archivo del repositorio usa solo preguntas generales y números de ejemplo."""
    texto = (RAIZ / "tests" / "journey" / "evi_preguntas.yaml").read_text(encoding="utf-8")
    assert not re.search(r"S\.\s?A\.|S\.R\.L|SRL|CUIT|\d{2}-\d{8}-\d", texto)
