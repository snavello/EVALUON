"""Por hacer: un solo nombre y un solo número (feature 025, T-377; REQ-187, REQ-188, REQ-189,
REQ-190).

Un procedimiento INVENTADO chico (2 ofertas, 9 requisitos: 6 formales y 3 filas técnicas) reproduce a
escala las clases de la tabla del caso 00: cumple decidido, cumple sin confirmar, no cumple, no
determinado sin decidir con una pregunta abierta, con una subsanación por decidir y con las dos,
no determinado ya confirmado, un punto ya decidido que conserva su pregunta abierta, no aplica sin
confirmar y filas técnicas que esperan el informe. Material inventado (P4).

Oferta 1 (A):  f0 no determinado con pregunta · f1 no determinado con subsanación por decidir ·
               f2 cumple sin confirmar · f3 cumple confirmado · f4 no cumple (con descarte
               propuesto) · f5 no aplica sin confirmar · 3 filas técnicas que esperan el informe.
Oferta 2 (B):  f0 no determinado confirmado con una pregunta abierta · f1 no determinado con
               pregunta y subsanación por decidir · f2 no determinado confirmado con una
               subsanación sin decidir · f3 «no se encontró el documento» sin confirmar (subsanable)
               · f4 no determinado confirmado · f5 cumple confirmado · 3 filas técnicas.

Lo esperado: 18 puntos (9 × 2); 3 cumplen, 1 no cumple, 3 sin dato suficiente para decidir (las dudas sin
cita), 1 sin el documento exigido (el que no se encontró), 3 se resuelven con una consulta externa, 1 no aplica, 6
esperan el informe técnico; 5 decididos de 12; 7 por decidir (1 sin dato suficiente para decidir, 1 sin el documento exigido, 2 se
resuelven con una consulta externa, de esos 4: 2 con pregunta y 3 con subsanación; 1 «cumple», 1
«no cumple», 1 «no aplica»); 2 informes técnicos por cargar; 1 observación por decidir; en total 10;
1 pregunta y 1 subsanación de puntos ya decididos. (T-381, REQ-198: los sin determinar, por causa;
«no se encontró el documento» es «Falta el documento», T-421.)
"""

import re
from collections import Counter

import pytest
from django.urls import reverse
from django.utils import timezone

from evaluon.assessment import models as am
from evaluon.journey import memo, por_hacer
from evaluon.journey.proceso import acciones
from evaluon.journey.sections import sections_for
from evaluon.journey.stages import matriz_evaluacion
from evaluon.tenders import models as m
from tests.assessment.test_matrix import decide, open_matrix
from tests.journey._lista_t442 import seccion_lista, todas_las_listas
from tests.journey.proceso.conftest import (
    DUDA,
    PENDIENTE_INFORME,
    _oferta_con_documentos,
    _pregunta,
    _requirements,
    _total_del_acta,
)
from tests.journey.proceso.test_portada import entrar

pytestmark = pytest.mark.django_db

LISTAS = "<!--LISTAS-->"

EXTERNO = (am.Outcome.NO_DETERMINADO, am.Doubt.EXTERNO)
NO_APLICA = "no_aplica"  # no es un resultado del esquema: es «cumple» con `facts.aplica = false`


def _guardar(user, procedure, offer, resultados):
    """Guarda una evaluación de `offer`: `{requisito: resultado | (resultado, duda) | NO_APLICA}`.
    Como `add_run` de la 004, pero con la marca de «no aplica»."""
    version = procedure.matrix_versions.get(number=1)
    request = am.Request.objects.create(
        procedure=procedure, matrix_version=version, offers=[offer.pk], requirements=None,
        cause=am.Cause.MATRIZ, requested_by=user)
    run = am.Run.objects.create(
        request=request, offer=offer, matrix_version=version, number=1, channel=am.Channel.SCREEN,
        documents=[], norms={}, models_used={}, parameters={}, prompt_versions={})
    guardados = {}
    for requisito, pedido in resultados.items():
        facts = {}
        if pedido == NO_APLICA:
            pedido, facts = am.Outcome.CUMPLE, {"aplica": False, "regla": "opcion_no_usada"}
        resultado, duda = pedido if isinstance(pedido, tuple) else (pedido, "")
        guardado = am.Result.objects.create(
            run=run, offer=offer, requirement=requisito, outcome=resultado, doubt=duda,
            exigence=am.Exigence.CONDICION, explanation="Lo dice el texto.", facts=facts)
        guardados[requisito.pk] = guardado
    return guardados


@pytest.fixture
def caso(matrix, evaluator_user, fake_ai):
    """El procedimiento inventado de la docstring del módulo."""
    procedure = matrix.procedure
    f, t = _requirements(procedure)
    a = _oferta_con_documentos(procedure, evaluator_user, "Oferente A Sintético")
    b = _oferta_con_documentos(procedure, evaluator_user, "Oferente B Sintético")
    open_matrix()
    # Un descarte propuesto para la oferta A: el no cumple del requisito f4 tiene una consecuencia.
    m.Consequence.objects.create(
        requirement=f[4], consequence_type="desestimacion", grounds=[], origin="persona",
        chosen=True, chosen_by=evaluator_user, chosen_at=timezone.now(),
        chosen_note="El pliego desestima sin subsanar.")
    ra = _guardar(evaluator_user, procedure, a, {
        f[0]: DUDA, f[1]: EXTERNO, f[2]: am.Outcome.CUMPLE, f[3]: am.Outcome.CUMPLE,
        f[4]: am.Outcome.NO_CUMPLE, f[5]: NO_APLICA, **{r: PENDIENTE_INFORME for r in t}})
    rb = _guardar(evaluator_user, procedure, b, {
        f[0]: DUDA, f[1]: EXTERNO, f[2]: EXTERNO, f[3]: am.Outcome.SIN_DOCUMENTO, f[4]: DUDA,
        f[5]: am.Outcome.CUMPLE, **{r: PENDIENTE_INFORME for r in t}})
    decide(evaluator_user, ra[f[3].pk], am.Action.CONFIRMAR)
    for requisito in (f[0], f[2], f[4], f[5]):
        decide(evaluator_user, rb[requisito.pk], am.Action.CONFIRMAR)
    preguntas = {"a_f0": _pregunta(procedure, a, f[0], ra[f[0].pk]),
                 "b_f1": _pregunta(procedure, b, f[1], rb[f[1].pk]),
                 "b_f0": _pregunta(procedure, b, f[0], rb[f[0].pk])}  # de un punto ya decidido
    _total_del_acta(a, "21750.00")
    _total_del_acta(b, "23100.00")
    return type("Caso", (), {
        "procedure": procedure, "user": evaluator_user, "offers": [a, b], "formal": f,
        "tecnicas": t, "preguntas": preguntas})()


@pytest.fixture
def cuentas(caso):
    """Las cuentas del módulo de la evaluación del caso."""
    with memo.scope():
        page = memo.matrix_page(caso.user, caso.procedure.pk)
        return por_hacer.de(page)


# --- Las cuentas del módulo, una por una ------------------------------------------------------------


def test_req189_las_cuentas_del_modulo_son_las_del_procedimiento_inventado(cuentas):
    """REQ-189: total de puntos, puntos por resultado y decididos de los que no esperan el informe."""
    assert (cuentas.requisitos, cuentas.ofertas, cuentas.total_puntos) == (9, 2, 18)
    assert dict(cuentas.por_resultado) == {"ok": 3, "no": 1, "ne": 3, "fd": 1, "df": 3, "na": 1,
                                       "esp": 6}
    assert cuentas.por_resultado["pe"] == 0
    assert (cuentas.decididos, cuentas.de_los_que_no_esperan) == (5, 12)
    assert dict(cuentas.por_oferta[1]) == {"ok": 2, "no": 1, "ne": 1, "df": 1, "na": 1, "esp": 3}
    assert dict(cuentas.por_oferta[2]) == {"ok": 1, "ne": 2, "fd": 1, "df": 2, "esp": 3}


def test_req189_los_puntos_por_decidir_y_su_desglose(cuentas, caso):
    """REQ-189: 7 puntos por decidir, cada uno con su resultado propuesto; el desglose suma el total."""
    assert cuentas.por_decidir == 7
    assert Counter(p.estado for p in cuentas.puntos) == {"ne": 1, "fd": 1, "df": 2, "ok": 1,
                                                         "no": 1, "na": 1}
    # El orden es el de la matriz: por requisito y, dentro de cada uno, por oferta.
    assert [(p.requirement.number, p.offer.number) for p in cuentas.puntos] == sorted(
        (p.requirement.number, p.offer.number) for p in cuentas.puntos)
    assert (cuentas.sin_determinar_por_decidir, cuentas.sin_determinar_con_pregunta,
            cuentas.sin_determinar_con_subsanacion) == (4, 2, 3)
    assert cuentas.sin_determinar(sin_decidir=True) == {"ne": 1, "cs": 0, "fd": 1, "pc": 0,
                                                        "pn": 0, "ei": 0, "df": 2, "nse": 0}
    assert (cuentas.cumple_sin_confirmar, cuentas.no_cumple_sin_confirmar,
            cuentas.no_aplica_sin_confirmar) == (1, 1, 1)
    assert (cuentas.sin_determinar_por_decidir + cuentas.cumple_sin_confirmar
            + cuentas.no_cumple_sin_confirmar + cuentas.no_aplica_sin_confirmar) == 7


def test_req189_cada_punto_trae_su_pregunta_y_su_subsanacion(cuentas):
    """REQ-189, REQ-190: la pregunta abierta y la subsanación por decidir son parte de su punto."""
    por_clave = {(p.offer.number, p.requirement.number): p for p in cuentas.puntos}
    con_pregunta = {k for k, p in por_clave.items() if p.pregunta is not None}
    con_subsanacion = {k for k, p in por_clave.items() if p.subsanacion}
    assert len(con_pregunta) == 2 and len(con_subsanacion) == 3  # f1 de A y f1 y f3 de B
    ambas = con_pregunta & con_subsanacion
    assert len(ambas) == 1  # el f1 de B tiene las dos y cuenta una sola vez
    assert cuentas.preguntas == 2 and cuentas.subsanaciones == 3


def test_req189_informes_observaciones_y_total(cuentas):
    """REQ-189: las tres clases de «Por hacer» y su total."""
    assert (cuentas.n_informes_por_cargar, cuentas.n_informes_sin_ok) == (2, 0)
    assert cuentas.n_observaciones == 1
    assert cuentas.total == 7 + 2 + 1 == 10


def test_req190_las_preguntas_y_subsanaciones_de_puntos_decididos_no_cuentan(cuentas):
    """REQ-190: la pregunta del punto ya confirmado y la subsanación del no determinado confirmado
    se cuentan aparte y no suman a «Por hacer»."""
    assert cuentas.preguntas_de_decididos == 1
    assert cuentas.subsanaciones_de_decididos == 1
    assert cuentas.total == 10  # sin esas dos


def test_req189_la_etapa_toma_las_mismas_cuentas(caso, cuentas):
    """REQ-189: `matriz_evaluacion.counts` y su detalle salen del módulo; la pregunta no es un
    pendiente aparte (REQ-190)."""
    with memo.scope():
        page = memo.matrix_page(caso.user, caso.procedure.pk)
        found = matriz_evaluacion.counts(page)
        etapa = matriz_evaluacion.compute(caso.user, caso.procedure)
    # T-442 (REQ-226): los propuestos por el sistema («cumple», «no cumple», «no aplica» sin confirmar)
    # ya no suman a lo pendiente: son las sugerencias de la etapa.
    assert tuple(found) == (4, 2, 1) and found.pending == cuentas.total - 3 == etapa.pending == 7
    assert etapa.suggestions == 3
    assert etapa.detail == ("Por hacer: 2 para revisar; 2 esperan la hoja de compliance; "
                            "2 informes técnicos por cargar; 1 observación por decidir; "
                            "3 propuestos por el sistema, sin confirmar.")


# --- Lo que ve cada pantalla ------------------------------------------------------------------------


def _texto(html):
    sin_codigo = re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", sin_codigo)).strip()


def _mosaicos(html):
    """`{clave: HTML del mosaico}` de la página."""
    return {p.split('id="m-')[1].split('"')[0]: '<a class="tile' + p.split("</a>")[0]
            for p in html.split('<a class="tile')[1:] if 'id="m-' in p}


def _detalle(html, ident):
    """El HTML del detalle `ident` (hasta el siguiente detalle)."""
    inicio = html.index(f'<div class="inline-detail" id="{ident}"')
    resto = html[inicio + 10:]
    fin = resto.find('<div class="inline-detail"')
    return resto if fin < 0 else resto[:fin]


def _pagina(client, caso, nombre, *args):
    """La página de la sección. En «Evaluación y dictamen» (feature 031) las fichas de los puntos están
    en la lista de puntos, que solo dibuja el filtro activo: se agregan, tras `LISTAS`, las listas de
    los cinco estados (la de «Para revisar» ya está en la página)."""
    entrar(client, caso.user)
    url = reverse(f"expedientes:{nombre}", args=[caso.procedure.pk, *args])
    respuesta = client.get(url)
    assert respuesta.status_code == 200
    html = respuesta.content.decode()
    if nombre == "evaluacion" and not args:
        html += LISTAS + todas_las_listas(client, url, ya=html)
    return html


def _contador_del_menu(html, clave):
    pestana = html[html.index(f'data-seccion="{clave}"'):]
    pestana = pestana[:pestana.index("</a>")]
    encontrado = re.search(r'<span class="c" aria-hidden="true">(\d+)</span>', pestana)
    return int(encontrado.group(1)) if encontrado else 0


def test_req189_la_pestana_evaluacion_da_en_todos_sus_lugares_los_numeros_del_modulo(
        client, caso, cuentas):
    """REQ-189 (criterio 1), T-442 (REQ-225, REQ-226): el resumen del evaluador, el resumen de la
    propuesta, la lista «Por hacer», el contador del menú y «Qué hay y qué falta» dicen lo mismo que
    el módulo. La pestaña ya no tiene mosaicos (feature 031)."""
    html = _pagina(client, caso, "evaluacion")
    assert not _mosaicos(html)
    # El resumen de «Propuesta del sistema»: «Para revisar» y los propuestos, aparte (REQ-226).
    resumen = _texto(re.search(r'<div class="resumen" id="e-resumen">.*?</div>', html, re.S).group(0))
    assert resumen == (f"Requisitos {cuentas.requisitos} Ofertas {cuentas.ofertas} "
                       f"Puntos {cuentas.total_puntos} Para revisar 4 Propuestos sin confirmar "
                       f"{cuentas.propuestos}")
    assert "9 requisitos × 2 ofertas evaluadas = 18 puntos" in _texto(html)
    # El resumen del evaluador: «Para revisar» sin lo propuesto; los propuestos, en su línea.
    tabla = html[html.index('class="rv-tabla"'):html.index("</table>")]
    assert 'aria-label="4 Para revisar, todas las ofertas"' in tabla
    assert re.search(r'data-falta="propuestos">\s*<span class="rv-n rv-c-cumple">3</span>', html)
    # El contador del menú no suma lo que el sistema propone: son las sugerencias.
    assert _contador_del_menu(html, "evaluacion") == cuentas.total - cuentas.propuestos == 7
    # La lista «Por hacer» (feature 025, T-378), sin las fichas: están en la lista de puntos.
    lista = _detalle(html, "d-pendientes")
    cifras = [int(n) for n in re.findall(r'<span class="ph-n[^"]*">(\d+)</span>', lista)]
    assert cifras == [4, cuentas.n_informes_por_cargar, cuentas.n_observaciones]
    assert lista.count('<article class="dec ph-ficha"') == 0
    assert "Por hacer" in _texto(lista) and "Pendientes de decidir" not in _texto(html)
    # Nada de «preguntas abiertas» como pendiente aparte (REQ-190).
    assert "pregunta abierta" not in _texto(lista)
    # «Qué hay y qué falta»: el detalle lo dice completo.
    assert ("Por hacer: 2 para revisar; 2 esperan la hoja de compliance; 2 informes técnicos por "
            "cargar; 1 observación por decidir; 3 propuestos por el sistema, sin confirmar"
            ) in _texto(html)


def test_req189_el_mosaico_de_preguntas_ya_no_existe_y_la_lista_da_sus_cuentas(
        client, caso, cuentas):
    """REQ-190, REQ-191 (reemplaza al del mosaico de preguntas, que ya no existe): la lista «Por
    hacer» dice cuántos puntos por decidir tienen pregunta y subsanación (los números del módulo) y
    cuántas son de puntos ya decididos, sin sumarlas."""
    html = _pagina(client, caso, "evaluacion")
    assert "preguntas" not in _mosaicos(html)
    lista = _texto(_detalle(html, "d-pendientes"))
    assert ("1 sin dato suficiente para decidir 1 sin el documento exigido 2 se resuelven "
            "con una consulta externa de ellos, "
            f"{cuentas.sin_determinar_con_pregunta} con una pregunta del sistema "
            f"y {cuentas.sin_determinar_con_subsanacion} con una subsanación por decidir") in lista
    assert ("De puntos ya decididos: 1 pregunta y 1 subsanación a la vista") in lista
    assert "por resolver" not in lista


def test_req189_la_portada_y_el_mapa_dan_los_numeros_del_modulo(client, caso, cuentas):
    """REQ-189: pasos 4 y 6 y «Qué se puede hacer ahora», con los nombres de la tabla de la spec."""
    html = _pagina(client, caso, "portada")
    texto = _texto(html)
    r = cuentas.por_resultado
    assert (f"{r['ok']} cumplen · {r['no']} no cumple · {r['ne']} sin dato suficiente para decidir · "
            f"{r['fd']} sin el documento exigido · {r['df']} se resuelven con una consulta externa · "
            f"{r['na']} no aplican · {r['esp']} esperan el informe técnico") in texto
    assert (f"{cuentas.decididos} de {cuentas.de_los_que_no_esperan} puntos decididos") in texto
    assert "Decidir" not in texto.replace("Decidir qué", "")
    assert "Contestar" not in texto and "puntos no determinados" not in texto
    assert "propuestas «cumple»" not in texto and not re.search(r"(?<!\w)a decidir", texto)
    assert ("Para revisar: 1 sin dato suficiente para decidir, 1 sin el documento exigido y 2 se "
            "resuelven con una consulta externa. Propuestos por el sistema, sin confirmar: 1 «no "
            "cumple», 1 «cumple» y 1 «no aplica».") in texto
    assert ("De 18 puntos (9 requisitos × 2 ofertas evaluadas): 3 cumplen, 1 no cumple, 3 sin dato "
            "suficiente para decidir, 1 sin el documento exigido, 3 se resuelven con una "
            "consulta externa, ") in texto
    assert _contador_del_menu(html, "evaluacion") == cuentas.total - cuentas.propuestos


def test_req189_la_lista_de_procedimientos_dice_lo_mismo(client, caso, cuentas):
    """REQ-189, T-442 (REQ-226): la fila del procedimiento en el inicio trae la acción «Revisar N
    puntos», con los que el sistema no pudo decidir solo (sin lo que propone)."""
    entrar(client, caso.user)
    html = client.get(reverse("expedientes:fila", args=[caso.procedure.pk])).content.decode()
    assert f"Revisar {cuentas.para_revisar + cuentas.esperan_hoja} puntos" in _texto(html)
    assert "Contestar" not in _texto(html)


def test_req189_el_cuadro_da_los_numeros_del_modulo(client, caso, cuentas):
    """REQ-189 (criterio 1), REQ-198: los números de los filtros y del pie del cuadro son los del
    módulo; la celda sin determinar dice el nombre de su causa y «por decidir» debajo si nadie lo
    decidió."""
    html = _pagina(client, caso, "cuadro")
    filtros = {a.group(1): int(a.group(2)) for a in re.finditer(
        r'<a href="[^"]*filtro=[^"]*"[^>]*>([^<]*?) <b>(\d+)</b>', html)}
    r = cuentas.por_resultado
    assert filtros == {"Todos": cuentas.total_puntos, "Con puntos por decidir": cuentas.por_decidir,
                       "Sin dato suficiente para decidir": r["ne"],
                       "Falta saber si este punto aplica": r["cs"], "Falta el documento": r["fd"],
                       "Probablemente cumple, a verificar": r["pc"],
                       "Probablemente no cumple, a verificar": r["pn"],
                       "Evidencia insuficiente en la oferta": r["ei"],
                       "Se resuelven con una consulta externa": r["df"],
                       "No se pudieron evaluar": r["nse"], "No cumple": r["no"],
                       "Esperan el informe técnico": r["esp"]}
    texto = _texto(html[html.index('<div class="cu-dos'):])
    assert "Con algo pendiente" not in texto and "A decidir" not in texto
    # El pie, por oferta.
    for numero, contados in cuentas.por_oferta.items():
        assert (f"No cumple {contados['no']} · Sin dato suficiente para decidir {contados['ne']} · "
                f"Falta saber si este punto aplica {contados['cs']} · "
                f"Falta el documento {contados['fd']} · "
                f"Probablemente cumple, a verificar {contados['pc']} · "
                f"Probablemente no cumple, a verificar {contados['pn']} · "
                f"Evidencia insuficiente en la oferta {contados['ei']} · Se resuelve con una "
                f"consulta externa {contados['df']} · No se pudo evaluar {contados['nse']} · "
                f"Espera el informe técnico {contados['esp']}") in texto
    # La celda: el nombre de la causa y debajo «por decidir» para los cuatro por decidir.
    assert (html.count('<small class="cu-nota">por decidir</small>')
            == cuentas.sin_determinar_por_decidir)
    assert html.count('<small class="cu-nota">sin confirmar</small>') == (
        cuentas.cumple_sin_confirmar + cuentas.no_cumple_sin_confirmar
        + cuentas.no_aplica_sin_confirmar)
    assert html.count("Espera el informe técnico</a>") + html.count(
        "Espera el informe técnico</span>") == r["esp"]


@pytest.mark.parametrize("filtro, esperado", [
    ("pendiente", "por_decidir"), ("a-decidir", "nd"), ("no-encontrado", "nd"),
    ("falta-documento", "nd"), ("no-cumple", "no"), ("espera-informe", "esp")])
def test_req189_cada_filtro_deja_las_filas_de_sus_puntos(client, caso, cuentas, filtro, esperado):
    """REQ-189: con un filtro, el cuadro muestra solo las filas que tienen puntos de esa cuenta."""
    entrar(client, caso.user)
    url = reverse("expedientes:cuadro", args=[caso.procedure.pk]) + f"?filtro={filtro}"
    html = client.get(url).content.decode()
    celdas = re.findall(r'<a class="cu-cel ([a-z]+)[^"]*"', html)
    assert celdas  # hay filas con ese tipo de punto
    if esperado == "por_decidir":
        assert html.count('class="cu-nota"') >= cuentas.por_decidir
    else:
        clase = {"nd": "nd", "no": "no", "esp": "esp"}[esperado]
        assert clase in celdas


# --- Un punto cuenta una vez; la pregunta de un punto decidido no cuenta, pero se ve ----------------


def test_req190_un_punto_con_pregunta_abierta_cuenta_una_vez(client, caso, cuentas):
    """REQ-190: el punto con una pregunta y una subsanación es UN pendiente; la pregunta no es otro."""
    with memo.scope():
        resumen = sections_for(caso.user, caso.procedure).get("evaluacion")
    puntos = [i for i in resumen.pending_items if i.kind == "par"]
    # T-442 (REQ-226): los propuestos por el sistema son sugerencias, no «para revisar».
    propuestos = [i for i in resumen.suggestion_items if i.kind == "propuesto"]
    assert len(puntos) == cuentas.por_decidir - cuentas.propuestos == 4
    assert len(propuestos) == cuentas.propuestos == 3
    assert all(i.count == 1 for i in puntos + propuestos)
    assert not [i for i in resumen.pending_items if i.kind == "pregunta"]
    assert resumen.pending == sum(i.count for i in resumen.pending_items) == cuentas.total - 3
    assert resumen.suggestions == sum(i.count for i in resumen.suggestion_items) == 3


def test_req190_la_pregunta_de_un_punto_decidido_no_cuenta_y_se_sigue_viendo_y_respondiendo(
        client, caso, cuentas):
    """REQ-190 (criterio 4), REQ-191: la pregunta del punto confirmado sigue en la lista, en el grupo
    plegado de los puntos ya decididos y con su formulario, y no está entre los puntos por decidir."""
    html = _pagina(client, caso, "evaluacion")
    pregunta = caso.preguntas["b_f0"]
    lista = _detalle(html, "d-pendientes")
    decididos = lista[lista.index('id="ph-decididos"'):lista.index('id="ph-cerradas"')]
    assert f'id="preg-{pregunta.pk}"' in decididos
    assert reverse("expedientes:s4_responder", args=[caso.procedure.pk, pregunta.pk]) in decididos
    por_decidir = lista[:lista.index('id="ph-decididos"')]
    assert f"preg-{pregunta.pk}" not in por_decidir
    assert cuentas.preguntas_de_decididos == 1


def test_req190_el_estado_de_las_preguntas_no_cambia(caso):
    """REQ-190: no se cierra ni se borra nada: las tres preguntas siguen abiertas en la base."""
    assert am.Question.objects.filter(procedure=caso.procedure, answers__isnull=True).count() == 3


# --- Los nombres ----------------------------------------------------------------------------------


@pytest.mark.parametrize("pantalla", ["evaluacion", "portada", "cuadro"])
def test_req187_ninguna_pantalla_dice_par_ni_pares(client, caso, pantalla):
    """REQ-187 (criterio 2): en el texto visible no aparecen «par», «pares» ni «par requisito-oferta»
    referidos a un punto."""
    texto = _texto(_pagina(client, caso, pantalla))
    assert not re.search(r"\bpares?\b", texto, re.I), re.findall(r".{30}\bpares?\b.{30}", texto)
    assert "requisito-oferta" not in texto and "cruces" not in texto


def test_req187_el_panel_de_un_punto_y_la_fila_de_inicio_tampoco(client, caso):
    """REQ-187: el panel del cuadro («Historial del punto») y el inicio dicen «punto»."""
    entrar(client, caso.user)
    f = caso.formal
    celda = f"{caso.offers[0].pk}-{f[0].pk}"
    url = reverse("expedientes:cuadro", args=[caso.procedure.pk]) + f"?celda={celda}"
    panel = _texto(client.get(url).content.decode())
    assert "Historial del punto" in panel and not re.search(r"\bpares?\b", panel, re.I)
    fila = _texto(client.get(reverse("expedientes:fila", args=[caso.procedure.pk])
                             ).content.decode())
    assert not re.search(r"\bpares?\b", fila, re.I)


def test_req188_los_once_resultados_tienen_un_solo_nombre():
    """REQ-188, REQ-198, REQ-211: los nombres de los once resultados (el «no determinado», por su
    causa)."""
    assert list(por_hacer.RESULTADOS.values()) == [
        "Cumple", "No cumple", "Sin dato suficiente para decidir", "Falta saber si este punto aplica",
        "Falta el documento", "Probablemente cumple, a verificar",
        "Probablemente no cumple, a verificar", "Evidencia insuficiente en la oferta",
        "Se resuelve con una consulta externa", "No se pudo evaluar", "No aplica",
        "Espera el informe técnico", "Sin resultado"]
    assert por_hacer.POR_HACER == "Por hacer"
    assert por_hacer.CLASES == ("Puntos para revisar", "Informes técnicos por cargar",
                                "Observaciones por decidir")
    assert por_hacer.puntos(1) == "1 punto" and por_hacer.puntos(2) == "2 puntos"


def test_req188_la_accion_de_decidir_en_singular_y_plural():
    """REQ-188, REQ-189, T-442 (REQ-226): «Revisar 1 punto» y «Revisar 34 puntos»."""
    assert acciones._texto_decidir(1) == "Revisar 1 punto"
    assert acciones._texto_decidir(34) == "Revisar 34 puntos"


def test_req189_la_accion_lleva_al_cuadro_con_la_primera_celda_por_decidir(client, caso, cuentas):
    """REQ-189: una sola acción para los puntos por decidir, que abre el cuadro filtrado y parado en
    la primera celda por decidir; ya no hay tres acciones ni «Contestar N preguntas»."""
    with memo.scope():
        resumen = sections_for(caso.user, caso.procedure)
        todas = acciones.armar(caso.user, caso.procedure, resumen)
    del_paso_6 = [a for a in todas if a.paso == 6 and a.tipo == "pendiente"]
    decidir = [a for a in del_paso_6 if a.kind == acciones.K_DECIDIR]
    assert [(a.texto, a.cuenta) for a in decidir] == [("Revisar 4 puntos", 4)]
    assert not [a for a in todas if a.kind in ("pregunta", "no_cumple", "cumple")]
    primera = caso.offers[0].pk, caso.formal[0].pk
    assert decidir[0].url.endswith(f"?filtro=pendiente&celda={primera[0]}-{primera[1]}"
                                      f"#c-{primera[0]}-{primera[1]}")


# --- Ajustes de la revisión del Coordinador (T-377, segundo commit) ---------------------------------


def test_req189_el_dato_del_paso_4_se_ve_entero_en_el_mapa_y_en_la_lista(client, caso):
    """REQ-189, REQ-198: el dato del paso 4 no se corta con «…» en la tarjeta del mapa ni en la
    vista Lista, ni siquiera con el reparto más largo (once partes y cifras de tres dígitos)."""
    from evaluon.journey.proceso import mapa
    largo = ("100 cumplen · 100 no cumple · 100 sin dato suficiente para decidir · 100 faltan por saber "
             "si aplican · 100 sin el documento exigido · 100 probablemente cumplen · "
             "100 probablemente no cumplen · 100 con evidencia insuficiente · "
             "100 se resuelven con una consulta externa · 100 no se pudieron evaluar · "
             "100 no aplican · 100 esperan el informe técnico · 100 sin resultado")
    assert mapa.acortar(largo, mapa.LIMITE_DATO) == largo
    entrar(client, caso.user)
    base = reverse("expedientes:portada", args=[caso.procedure.pk])
    dato = ("3 cumplen · 1 no cumple · 3 sin dato suficiente para decidir · 1 sin el documento exigido · "
            "3 se resuelven con una "
            "consulta externa · 1 no aplican · 6 esperan el informe técnico")
    for vista in ("mapa", "lista"):
        html = client.get(base + f"?vista={vista}").content.decode()
        assert dato in _texto(html), vista
    mapa_html = client.get(base + "?vista=mapa").content.decode()
    assert dato in _texto(mapa_html[mapa_html.index('class="mp-nodos"'):])


def test_req189_los_grupos_de_la_lista_usan_los_numeros_del_modulo(client, caso, cuentas):
    """REQ-189, REQ-190, REQ-191 (reemplaza a la cabecera del bloque de preguntas): el resumen del
    grupo plegado dice cuántas preguntas y subsanaciones son de puntos ya decididos y el de las
    respondidas y cerradas, con las cuentas del módulo."""
    html = _pagina(client, caso, "evaluacion")
    resumenes = [_texto(r) for r in re.findall(
        r'<details class="ph-plegado" id="ph-[a-z]+">\s*<summary>(.*?)</summary>',
        _detalle(html, "d-pendientes"), re.S)]
    por_decidir = cuentas.preguntas + cuentas.subsanaciones
    decididos = cuentas.preguntas_de_decididos + cuentas.subsanaciones_de_decididos
    assert por_decidir == 5 and decididos == 2
    assert resumenes == [
        f"De puntos ya decididos: {cuentas.preguntas_de_decididos} pregunta y "
        f"{cuentas.subsanaciones_de_decididos} subsanación a la vista",
        "Respondidas y cerradas: 0 preguntas y 0 subsanaciones"]


def test_req189_el_mosaico_por_hacer_nombra_lo_que_hay_por_hacer(client, caso):
    """REQ-189, T-442: el renglón de abajo del cuadro «Por hacer» (el de las otras secciones; la de
    Evaluación ya no tiene mosaicos) nombra cada clase con su cuenta y no habla de «grupos»."""
    from evaluon.journey.tablero import resumen as tablero_resumen
    with memo.scope():
        seccion = sections_for(caso.user, caso.procedure).get("evaluacion")
    sub = tablero_resumen.pending_tile(
        seccion.pending, [(seccion, i) for i in seccion.pending_items]).sub
    assert "grupos" not in sub and "uno por uno" not in sub
    assert "4 puntos para revisar · 1 observación por decidir · 2 informes técnicos por cargar" in sub


def test_req189_el_mosaico_por_hacer_corta_en_tres_y_dice_cuantos_mas():
    """REQ-189: con más de tres filas distintas, las tres primeras y «y N más»."""
    from evaluon.journey.sections.base import Item
    from evaluon.journey.tablero import resumen
    filas = [(None, Item(f"x{i}", "/x", i, kind=f"k{i}", noun=f"cosas {i} por hacer"))
             for i in (2, 3, 4, 5)]
    assert resumen.pending_tile(14, filas).sub == (
        "2 cosas 2 por hacer · 3 cosas 3 por hacer · 4 cosas 4 por hacer y 1 más")
    unica = [(None, Item("Uno", "/x", 1, kind="par", noun="puntos para revisar"))]
    assert resumen.pending_tile(1, unica).sub == "1 punto para revisar"


def test_req189_el_orden_economico_dice_puntos_por_decidir_por_oferta(client, caso, cuentas):
    """REQ-189: la columna «Situación» del orden económico total cuenta por oferta los puntos por
    decidir del módulo, no las preguntas abiertas."""
    html = _pagina(client, caso, "evaluacion")
    total = html.split('id="t-orden-total"', 1)[1].split("</table>", 1)[0]
    texto = _texto(total)
    assert "pregunta" not in texto
    # T-442 (REQ-226): «para revisar» no cuenta lo que el sistema propone.
    for numero in (1, 2):
        revisar = sum(1 for p in cuentas.puntos
                      if p.offer.number == numero and p.estado in por_hacer.SIN_DETERMINAR)
        assert f"{revisar} para revisar" in texto


def test_req188_la_guia_de_evi_del_paso_6_dice_lo_mismo_que_la_accion():
    """REQ-188: la guía del paso 6 nombra la acción «Decidir N puntos» y no «Contestar preguntas»."""
    from evaluon.journey.evi import textos
    hacer = textos.PASOS[6].hacer
    assert "Revise los puntos para revisar, confirme lo que propone el sistema y resuelva las observaciones." in hacer
    assert not [t for t in hacer if "Conteste" in t]


# --- Las cuentas cierran siempre (invariantes del módulo) -------------------------------------------


@pytest.fixture
def caso_completo(matrix, evaluator_user, fake_ai):
    """Las clases que faltaban, en un procedimiento inventado de 3 ofertas × 9 requisitos.

    Oferta 1: f0 no determinado con DOS preguntas abiertas (por decidir) · f1 «cumple» que la
    Comisión rechazó (sin resultado) · f2 sin resultado · f3 a f5 «cumple» confirmados · 3 filas
    técnicas con el ok del informe ya dado (decididas por ese ok).
    Oferta 2: f0 «cumple» sin confirmar · f1 a f5 sin resultado · 3 filas técnicas que esperan el
    informe, una con una pregunta abierta.  Oferta 3: sin evaluar.

    Lo esperado: 18 puntos de las ofertas evaluadas (9 × 2): 7 cumplen, 1 sin dato suficiente para decidir
    (la duda sin cita), 3 esperan el informe y 7 sin resultado; T = 8; 6 decididos y 2 por decidir."""
    from evaluon.assessment.services import technical
    procedure = matrix.procedure
    f, t = _requirements(procedure)
    a = _oferta_con_documentos(procedure, evaluator_user, "Oferente A Sintético", con_informe=True)
    b = _oferta_con_documentos(procedure, evaluator_user, "Oferente B Sintético")
    _oferta_con_documentos(procedure, evaluator_user, "Oferente C Sintético")
    open_matrix()
    ra = _guardar(evaluator_user, procedure, a, {
        f[0]: DUDA, f[1]: am.Outcome.CUMPLE, f[3]: am.Outcome.CUMPLE, f[4]: am.Outcome.CUMPLE,
        f[5]: am.Outcome.CUMPLE, **{r: PENDIENTE_INFORME for r in t}})
    rb = _guardar(evaluator_user, procedure, b, {
        f[0]: am.Outcome.CUMPLE, **{r: PENDIENTE_INFORME for r in t}})
    decide(evaluator_user, ra[f[1].pk], am.Action.RECHAZAR, note="No cumple lo que dice.")
    for requisito in (f[3], f[4], f[5]):
        decide(evaluator_user, ra[requisito.pk], am.Action.CONFIRMAR)
    technical.give_ok(evaluator_user, a, verdicts={i: "apto" for i in range(1, len(t) + 1)})
    dos = [_pregunta(procedure, a, f[0], ra[f[0].pk]), _pregunta(procedure, a, f[0], ra[f[0].pk])]
    _pregunta(procedure, b, t[0], rb[t[0].pk])  # de una fila técnica que espera el informe
    return type("Caso", (), {"procedure": procedure, "user": evaluator_user, "offers": [a, b],
                             "formal": f, "tecnicas": t, "dos": dos})()


def _cuentas_de(caso):
    with memo.scope():
        return por_hacer.de(memo.matrix_page(caso.user, caso.procedure.pk))


def _cierran(c):
    """Las tres igualdades, para el total y para cada oferta."""
    r = c.por_resultado
    assert c.total_puntos == sum(r[k] for k in por_hacer.RESULTADOS) == sum(r.values())
    assert c.de_los_que_no_esperan == c.total_puntos - r["esp"] - r["pe"]
    assert c.decididos + c.por_decidir == c.de_los_que_no_esperan
    for numero, cuenta in c.por_oferta.items():
        t_oferta = sum(cuenta.values()) - cuenta["esp"] - cuenta["pe"]
        assert c.decididos_de.get(numero, 0) + c.por_decidir_de.get(numero, 0) == t_oferta
    assert sum(c.decididos_de.values()) == c.decididos
    assert sum(c.por_decidir_de.values()) == c.por_decidir


def test_req189_las_tres_igualdades_cierran_en_el_caso_chico(cuentas):
    """REQ-189: en el procedimiento de siempre, total = suma de resultados, T = total − espera −
    sin resultado y decididos + por decidir = T."""
    _cierran(cuentas)


def test_req189_las_tres_igualdades_cierran_con_ok_tecnico_rechazo_y_ofertas_sin_evaluar(
        caso_completo):
    """REQ-189: fila técnica con el ok dado (decidida por ese ok), punto rechazado y punto sin
    resultado (sin resultado, fuera de T), oferta sin evaluar (no aporta puntos)."""
    c = _cuentas_de(caso_completo)
    _cierran(c)
    assert (c.requisitos, c.ofertas, c.total_puntos) == (9, 2, 18)
    assert dict(c.por_resultado) == {"ok": 7, "ne": 1, "esp": 3, "pe": 7}
    assert (c.de_los_que_no_esperan, c.decididos, c.por_decidir) == (8, 6, 2)
    assert dict(c.por_oferta[1]) == {"ok": 6, "ne": 1, "pe": 2}
    assert c.decididos_de == {1: 6} and c.por_decidir_de == {1: 1, 2: 1}
    assert 3 not in c.por_oferta  # la oferta sin evaluar no aporta puntos


def test_req190_un_punto_con_dos_preguntas_cuenta_una_vez(caso_completo):
    """REQ-190: el punto con dos preguntas abiertas es UN punto por decidir; las preguntas de una
    fila técnica que espera el informe no son de un punto decidido y no se cuentan."""
    c = _cuentas_de(caso_completo)
    con_dos = [p for p in c.puntos if len(p.preguntas) == 2]
    assert len(con_dos) == 1 and c.por_decidir == 2
    assert c.sin_determinar_con_pregunta == 1 and c.preguntas == 2
    assert c.preguntas_de_decididos == 0 and c.subsanaciones_de_decididos == 0
    with memo.scope():
        resumen = sections_for(caso_completo.user, caso_completo.procedure).get("evaluacion")
    assert len([i for i in resumen.pending_items if i.kind == "par"]) == 1  # el otro es un propuesto


def test_req189_las_pantallas_dan_lo_mismo_que_el_modulo_con_esas_clases(client, caso_completo):
    """REQ-189: «D de T» del paso 6, la tabla «Resultado por oferta» y el resumen de la propuesta
    dicen lo del módulo también con ok técnico, rechazo, punto sin resultado y oferta sin evaluar."""
    c = _cuentas_de(caso_completo)
    html = _pagina(client, caso_completo, "evaluacion")
    resumen = _texto(re.search(r'<div class="resumen" id="e-resumen">.*?</div>', html, re.S).group(0))
    from evaluon.journey import cuenta as cuenta_unica  # T-442: «Para revisar» y propuestos
    with memo.scope():
        contada = cuenta_unica.of_procedure(caso_completo.user, caso_completo.procedure)
    assert resumen == (f"Requisitos {c.requisitos} Ofertas {c.ofertas} Puntos {c.total_puntos} "
                       f"Para revisar {contada.para_revisar} Propuestos sin confirmar "
                       f"{contada.propuestos}")
    tabla = html.split('id="s4-resultado"', 1)[1].split("</table>", 1)[0]
    filas = {int(n): [int(x) for x in re.findall(r'<td class="n">(\d+)</td>', fila)]
             for n, fila in re.findall(r'<th scope="row">(\d+) · .*?</th>(.*?)</tr>', tabla, re.S)}
    for numero in (1, 2):
        cuenta = c.por_oferta[numero]
        assert filas[numero] == [cuenta["ok"], cuenta["no"], cuenta["ne"], cuenta["cs"],
                                 cuenta["fd"], cuenta["pc"], cuenta["pn"], cuenta["ei"], cuenta["df"], cuenta["nse"], cuenta["na"],
                                 cuenta["esp"], cuenta["pe"], c.por_decidir_de.get(numero, 0),
                                 c.decididos_de.get(numero, 0)]
    portada = _texto(_pagina(client, caso_completo, "portada"))
    assert f"{c.decididos} de {c.de_los_que_no_esperan} puntos decididos" in portada
    assert "6 de 8 puntos decididos" in portada
