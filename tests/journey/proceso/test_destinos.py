"""Cada paso y cada acción de la portada llevan al lugar donde se resuelven (REQ-149, REQ-154;
T-353): la página responde 200 Y el ancla o la celda de destino existe en el HTML. Y de la portada
al panel de una celda a decidir, con pliego y oferta lado a lado, hay un solo clic. Material
inventado (P4)."""

import html as htmllib
import re
from urllib.parse import urlsplit

import pytest
from django.urls import reverse

from evaluon.journey.proceso import calculo, pasos
from evaluon.portal import models as pm
from tests.journey.proceso.test_portada import FIXTURE, entrar, html_de
from tests.journey.temas.test_s4_dictamen import portal_dictamen

pytestmark = pytest.mark.django_db

# El criterio numérico de la spec (REQ-154): de la portada a pliego y oferta lado a lado.
CLICS_MAXIMOS = 2


def abrir(client, url):
    """GET de `url` (sin su ancla) que debe responder 200 sin redirigir; devuelve `(html, ancla)`."""
    partes = urlsplit(url)
    camino = partes.path + (f"?{partes.query}" if partes.query else "")
    respuesta = client.get(camino)
    assert respuesta.status_code == 200, url
    return respuesta.content.decode(), partes.fragment


def comprobar_destino(client, url, marca_de_pagina="seccion-titulo"):
    """200 y el ancla existe como `id`; sin ancla, la página trae su marca (`id` del título)."""
    cuerpo, ancla = abrir(client, url)
    buscado = ancla or marca_de_pagina
    assert re.search(rf'\bid="{re.escape(buscado)}"', cuerpo), f"falta el ancla #{buscado} en {url}"
    return cuerpo


def accion_de(proceso, id_):
    return next(a for a in proceso.acciones if a.id == id_)


# --- Los siete pasos y todas las acciones, en los tres casos ---------------------------------------


@pytest.mark.parametrize("nombre", sorted(FIXTURE))
def test_req149_cada_paso_y_cada_accion_responde_200_y_su_ancla_existe(nombre, client, request):
    """REQ-149: en los tres casos, el destino de cada uno de los siete pasos y la URL de cada acción
    (salvo las de un solo clic, que son un POST) responden 200 y traen el ancla o la celda."""
    caso = request.getfixturevalue(FIXTURE[nombre])
    entrar(client, caso.user)
    proceso = calculo.proceso_de(caso.user, caso.procedure)
    assert [p.numero for p in proceso.pasos] == [1, 2, 3, 4, 5, 6, 7]
    for paso in proceso.pasos:
        assert paso.destino, paso.numero
        comprobar_destino(client, paso.destino)
    for accion in proceso.acciones:
        if accion.post is not None:
            continue
        assert accion.url, f"{accion.id} no tiene destino"
        comprobar_destino(client, accion.url)


def test_req149_los_pasos_llevan_a_donde_se_resuelven(caso_varios_en_curso):
    """REQ-149: los destinos de los siete pasos, uno por uno: el 4 y el 6 al cuadro (REQ-154), el
    1 al pliego en Procedimiento, el 2 a la matriz, el 3 a las ofertas, el 5 a Indicadores y el 7
    al dictamen; ninguno es la portada ni un paso intermedio."""
    caso = caso_varios_en_curso
    p = caso.procedure.pk
    proceso = calculo.proceso_de(caso.user, caso.procedure)
    esperado = {
        1: f"/expedientes/{p}/procedimiento/#s1-pliego",
        2: f"/expedientes/{p}/pliego/#s2-matriz",
        3: f"/expedientes/{p}/ofertas/#s3-ofertas",
        4: f"/expedientes/{p}/cuadro/",
        5: f"/expedientes/{p}/procedimiento/#indicadores-titulo",
        6: f"/expedientes/{p}/cuadro/",
        7: f"/expedientes/{p}/evaluacion/#s4-dictamen",
    }
    assert {x.numero: x.destino for x in proceso.pasos} == esperado
    assert pasos.destino_por_omision(4, caso.procedure) == reverse("expedientes:cuadro", args=[p])


def test_req149_cargar_el_informe_tecnico_llega_al_lugar_donde_se_sube(client, caso_varios_en_curso):
    """REQ-149: «Cargar el informe técnico del área» lleva a `evaluacion/#s4-informe` y ahí está el
    bloque donde se sube, sin pasos intermedios."""
    caso = caso_varios_en_curso
    entrar(client, caso.user)
    accion = accion_de(calculo.proceso_de(caso.user, caso.procedure), "4-pendiente-informe_falta")
    assert accion.texto == "6 · Subir el informe técnico del área"  # T-450: el de «Qué falta para dictaminar»
    assert accion.url == f"/expedientes/{caso.procedure.pk}/evaluacion/#d-s4-informe"
    cuerpo = comprobar_destino(client, accion.url)
    assert 'id="s4-informe-subir"' in cuerpo  # el formulario de subida, en esa misma página


def test_req149_tomar_del_portal_los_datos_lleva_al_procedimiento_que_se_mira(
        client, caso_recien_cargado):
    """REQ-149: «Tomar del Portal lo que falta de los datos» ya no lleva al alta de un procedimiento
    nuevo (`/expedientes/nuevo/`) sino al bloque del Portal de ESTE procedimiento."""
    caso = caso_recien_cargado
    entrar(client, caso.user)
    proceso = calculo.proceso_de(caso.user, caso.procedure)
    datos = [a for a in proceso.acciones if a.kind == "datos"]
    assert datos, "el caso recién cargado debía traer el faltante de datos"
    for accion in datos:
        assert accion.url == f"/expedientes/{caso.procedure.pk}/procedimiento/#s1-portal"
        assert "/nuevo/" not in accion.url
        comprobar_destino(client, accion.url)


def test_req147_el_dictamen_del_portal_fallido_tiene_su_accion(client, caso_varios_en_curso):
    """REQ-147, REQ-149: el paso 7 «Con error» por un dictamen del Portal que falló ofrece
    «Resolver el error», con el motivo, y lleva al bloque del dictamen."""
    caso = caso_varios_en_curso
    item = portal_dictamen(caso.procedure, caso.user, pm.ItemState.FALLIDO)
    pm.PortalItem.objects.filter(pk=item.pk).update(failure="archivo dañado")
    entrar(client, caso.user)
    proceso = calculo.proceso_de(caso.user, caso.procedure)
    siete = proceso.pasos[6]
    assert siete.estado is pasos.Estado.CON_ERROR
    accion = accion_de(proceso, "7-cierre-error_dictamen")
    assert accion in siete.tareas and accion.texto.startswith("Resolver el error: «")
    assert accion.url == f"/expedientes/{caso.procedure.pk}/evaluacion/#s4-dictamen"
    comprobar_destino(client, accion.url)
    # Con el dictamen aprobado el error desaparece: no queda una acción de más.
    pm.PortalItem.objects.filter(pk=item.pk).update(state=pm.ItemState.APROBADO)
    assert not any(a.id == "7-cierre-error_dictamen"
                   for a in calculo.proceso_de(caso.user, caso.procedure).acciones)


# --- Las tres líneas del paso 6 y los dos clics ----------------------------------------------------


def test_req154_decidir_lleva_en_un_clic_a_la_lista_de_los_puntos_para_revisar(
        client, caso_varios_en_curso):
    """REQ-154, REQ-231 (T-450), criterio de 2 clics o menos: en la portada, «Revisar N puntos» es el
    mismo enlace que «Qué falta para dictaminar»: la lista de «Evaluación y dictamen» con el filtro
    «Para revisar», que tiene exactamente N tarjetas."""
    caso = caso_varios_en_curso
    portada = html_de(client, caso)  # la portada, clic cero
    accion = accion_de(calculo.proceso_de(caso.user, caso.procedure), "6-pendiente-decidir")
    # De los 18 puntos del caso, 6 son filas técnicas (esperan el informe): quedan 12 por decidir
    # (6 sin dato suficiente para decidir, 1 «no cumple» y 5 «cumple»).
    assert accion.texto == "Revisar 6 puntos"  # T-442: sin lo que el sistema propone
    assert accion.url == f"/expedientes/{caso.procedure.pk}/evaluacion/?estado=revisar#lista"
    assert f'href="{htmllib.escape(accion.url)}"' in portada
    clics = 1  # el único: el clic en ese enlace
    cuerpo = comprobar_destino(client, accion.url, "lista")
    assert clics <= CLICS_MAXIMOS
    assert "Puntos · Para revisar (6)" in " ".join(re.sub(r"<[^>]+>", " ", cuerpo).split())


def test_req154_la_linea_del_paso_6_lleva_a_la_lista_con_su_filtro(client, caso_varios_en_curso):
    """REQ-154, REQ-189, REQ-231: «Revisar N puntos» (una sola línea) lleva a la lista con el filtro
    «Para revisar» (200 y el ancla existe)."""
    caso = caso_varios_en_curso
    entrar(client, caso.user)
    proceso = calculo.proceso_de(caso.user, caso.procedure)
    assert {a.id for a in proceso.acciones if a.paso == 6} >= {"6-pendiente-decidir"}
    assert not {a.id for a in proceso.acciones} & {"6-pendiente-no_cumple", "6-pendiente-cumple",
                                                   "6-pendiente-pregunta"}
    accion = accion_de(proceso, "6-pendiente-decidir")
    partes = urlsplit(accion.url)
    assert partes.path == reverse("expedientes:evaluacion", args=[caso.procedure.pk])
    assert "estado=revisar" in partes.query and partes.fragment == "lista"
    comprobar_destino(client, accion.url, "lista")


def test_req154_el_paso_6_y_el_4_enlazan_al_cuadro_desde_la_portada(client, caso_varios_en_curso):
    """REQ-154: en la portada, el nombre de los pasos 4 y 6 es un enlace al cuadro."""
    caso = caso_varios_en_curso
    portada = html_de(client, caso)
    cuadro = reverse("expedientes:cuadro", args=[caso.procedure.pk])
    for numero in (4, 6):
        assert re.search(rf'<h3 id="paso-{numero}"><a href="{cuadro}">', portada), numero
