"""Un punto sin determinar se llama por su causa (feature 026, enmienda del 2026-12-05, T-381;
REQ-198, ADR-0083).

«No determinado» deja de ser un nombre: «Sin dato suficiente para decidir», «Evidencia insuficiente en la
oferta» o «Se resuelve con una consulta externa», según el motivo guardado y si el resultado tiene
una cita de la oferta; «no se encontró el documento» también es «Sin dato suficiente para decidir»
(ampliación del mismo día). Las cuentas dan los tres números donde antes daban uno, y son los mismos
en todas las pantallas. Resultados y citas guardados directo, sin el modelo; todo el material es
inventado (P4)."""

import re
from collections import Counter
from types import SimpleNamespace

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from evaluon.assessment import not_applicable
from evaluon.assessment import models as am
from evaluon.assessment.models import Doubt, Outcome
from evaluon.journey import cuenta as cuenta_unica
from evaluon.journey import memo, opinion, por_hacer
from tests.assessment.test_matrix import decide, three  # noqa: F401  (fixture)
from tests.journey._evidencia import evidencia
from tests.journey.test_opinion_fundada import (  # noqa: F401  (fixture)
    DECLARATION,
    GUARANTEE,
    REGISTRY,
    cell_text,
    cuadro,
    evaluation,
    evaluator,
    opinion_block,
    panel,
    par_page,
    point,
    visible,
)

pytestmark = pytest.mark.django_db

NE = "Sin dato suficiente para decidir"
CS = "Falta saber si este punto aplica"
FD = "Falta el documento"  # T-421 (REQ-222): «no se encontró el documento»
PC = "Probablemente cumple"  # T-440 (REQ-224); T-492: un solo nombre, sin «, a verificar»
PN = "Probablemente no cumple"
EI = "Evidencia insuficiente en la oferta"
DF = "Se resuelve con una consulta externa"
NSE = "No se pudo evaluar"
OLD = re.compile(r"no determinad", re.I)  # «No determinado», «no determinados», «No determinada»
OLD_MISSING = re.compile(r"No cumple\s*[,—-]\s*falta el documento", re.I)


def fake(outcome, doubt="", pk=1, facts=None):
    return SimpleNamespace(outcome=outcome, doubt=doubt, pk=pk, facts=facts or {})


# --- La regla del ADR-0083, fila por fila ------------------------------------------------------------

# (resultado, motivo, tiene cita de la oferta, nombre, frase): la tabla «Los textos» de la enmienda
# de la spec 026, literal, más la fila de la ampliación («no se encontró el documento»).
AMENDMENT_TABLE = [
    # T-382 (REQ-200): sin punto ni parte marcada guardados, la frase dice «lo que pide este punto».
    (Outcome.NO_DETERMINADO, Doubt.DUDA, False, NE,
     "la oferta no trae lo que pide este punto del pliego"),
    (Outcome.NO_DETERMINADO, "", False, NE, "la oferta no trae lo que pide este punto del pliego"),
    (Outcome.NO_DETERMINADO, Doubt.LECTURA_INCOMPLETA, False, NE,
     "no está en lo que se leyó, y una parte de la oferta quedó sin leer"),
    (Outcome.NO_DETERMINADO, Doubt.SIN_DATO, False, NE,
     "la oferta no trae lo que pide este punto del pliego"),
    (Outcome.NO_DETERMINADO, Doubt.SIN_DATO, True, NE,
     "la oferta no trae lo que pide este punto del pliego"),
    (Outcome.NO_DETERMINADO, Doubt.NO_SE_PUDO_LEER, False, NE,
     "no se pudo leer el archivo de la oferta"),
    (Outcome.SIN_DOCUMENTO, "", False, FD, "la oferta no trae lo que pide este punto del pliego"),
    (Outcome.NO_DETERMINADO, Doubt.SIN_CORROBORAR, True, EI,
     "hay un texto, pero al revisarlo no alcanza para afirmar lo que pide este punto del pliego"),
    (Outcome.NO_DETERMINADO, Doubt.SIN_CITA, False, EI,
     "la frase en que se apoyaba no se encontró tal cual en los archivos"),
    (Outcome.NO_DETERMINADO, Doubt.CONTRADICCION, True, EI,
     "dos archivos de la oferta dicen cosas opuestas"),
    (Outcome.NO_DETERMINADO, Doubt.DUDA, True, EI, "con lo que encontró no pudo decidir"),
    (Outcome.NO_DETERMINADO, "", True, EI, "con lo que encontró no pudo decidir"),
    (Outcome.NO_DETERMINADO, Doubt.LECTURA_INCOMPLETA, True, EI,
     "con lo que encontró no pudo decidir, y una parte de la oferta quedó sin leer"),
    (Outcome.NO_DETERMINADO, Doubt.EN_PORTAL, False, EI,
     "el documento está en el Portal de Compras y falta confirmar si responde a lo que pide el "
     "pliego"),
    (Outcome.NO_DETERMINADO, Doubt.FALTA_COINCIDENCIA, True, EI,
     "el dato del Portal de Compras y la oferta no coinciden"),
    (Outcome.NO_DETERMINADO, Doubt.EXTERNO, False, DF, "se verifica fuera de la oferta"),
]


@pytest.mark.parametrize("outcome, doubt, quoted, name, phrase", AMENDMENT_TABLE)
def test_por_hacer_nombra_cada_causa_con_la_regla_del_adr(outcome, doubt, quoted, name, phrase):
    """REQ-198: la clave de cada fila de la regla del ADR-0083, en `por_hacer` (la celda del
    Cuadro y todas las cuentas salen de acá)."""
    result = fake(outcome, doubt)
    cell = SimpleNamespace(result=result, effective_outcome=outcome, effective_key=outcome,
                           reason=doubt, state="propuesto")
    found = por_hacer.bucket(cell, frozenset({1}) if quoted else frozenset(),
                             {result.pk: evidencia(result)})
    assert por_hacer.RESULTADOS[found] == name
    assert found in por_hacer.SIN_DETERMINAR


@pytest.mark.parametrize("outcome, doubt, quoted, name, phrase", AMENDMENT_TABLE)
def test_la_opinion_dice_el_nombre_de_la_causa_y_la_frase_de_la_enmienda(outcome, doubt, quoted,
                                                                         name, phrase):
    """REQ-198: el encabezado de la opinión, letra por letra, el de la tabla de la enmienda: el
    nombre de la causa y una frase que no la repite."""
    result = fake(outcome, doubt)
    assert (f"{opinion.name_of(result, quoted, evidence=evidencia(result))} — "
            f"{opinion.phrase_of(result, quoted=quoted)}" == f"{name} — {phrase}")


def test_espera_el_informe_y_no_aplica_no_cambian_y_no_cumple_es_solo_el_guardado():
    """REQ-198: «Espera el informe técnico» y «No aplica» siguen aparte; «No cumple» es solo el «no
    cumple» guardado (ADR-0083, punto 4)."""
    waiting = fake(Outcome.NO_DETERMINADO, Doubt.PENDIENTE_INFORME_TECNICO)
    assert opinion.name_of(waiting, evidence=evidencia(waiting)) == "Espera el informe técnico"
    na = fake(Outcome.CUMPLE, facts={"aplica": False, "regla": not_applicable.GUARANTEE_RULE})
    assert opinion.name_of(na, evidence=evidencia(na)) == "No aplica"
    no = fake(Outcome.NO_CUMPLE)
    assert opinion.name_of(no, evidence=evidencia(no)) == "No cumple"
    sd = fake(Outcome.SIN_DOCUMENTO)
    assert opinion.look_of(sd, evidence=evidencia(sd)) == ("nodet", "r-nodet")


def test_once_resultados_y_sus_cuentas_en_plural():
    """REQ-198, REQ-211, REQ-222: once resultados con nombre, una sola definición; las cuentas en plural."""
    assert list(por_hacer.RESULTADOS.values()) == [
        "Cumple", "No cumple", NE, CS, FD, PC, PN, EI, DF, "No se pudo evaluar", "No aplica",
        "Espera el informe técnico", "Sin resultado"]
    assert por_hacer.SIN_DETERMINAR == (por_hacer.NE, por_hacer.CS, por_hacer.FD, por_hacer.PC,
                                        por_hacer.PN, por_hacer.EI, por_hacer.DF, por_hacer.NSE)
    assert [por_hacer.cuenta(c, 1) for c in por_hacer.SIN_DETERMINAR] == [
        "1 sin dato suficiente para decidir", "1 falta saber si aplica",
        "1 sin el documento exigido", "1 probablemente cumple", "1 probablemente no cumple",
        "1 con evidencia insuficiente",
        "1 se resuelve con una consulta externa", "1 no se pudo evaluar"]
    assert [por_hacer.cuenta(c, 3) for c in por_hacer.SIN_DETERMINAR] == [
        "3 sin dato suficiente para decidir", "3 faltan por saber si aplican",
        "3 sin el documento exigido", "3 probablemente cumplen", "3 probablemente no cumplen",
        "3 con evidencia insuficiente",
        "3 se resuelven con una consulta externa", "3 no se pudieron evaluar"]


def test_corregir_nombra_el_no_determinado_por_la_causa_que_tendria_su_celda():
    """REQ-198: en «Corregir», la opción «no determinado» lleva el nombre de la causa que tendría la
    celda (un resultado corregido no tiene motivo: según tenga cita); «no se encontró el documento»
    se lee «Falta el documento»."""
    met = fake(Outcome.CUMPLE)
    ev = evidencia(met)
    assert dict(opinion.corrected_options(met, quoted=True, evidence=ev))[Outcome.NO_DETERMINADO] == EI
    assert dict(opinion.corrected_options(met, quoted=False, evidence=ev))[Outcome.NO_DETERMINADO] == NE
    assert dict(opinion.corrected_options(met, evidence=ev))[Outcome.SIN_DOCUMENTO] == FD
    external = fake(Outcome.NO_DETERMINADO, Doubt.EXTERNO)
    assert opinion.outcome_name(Outcome.NO_DETERMINADO, external, evidence=evidencia(external)) == DF


# --- Un procedimiento con las tres causas a la vez ---------------------------------------------------


@pytest.fixture
def causas(three, procedure, evaluator):  # noqa: F811
    """Las tres ofertas × los tres requisitos inventados, un resultado de cada clase:

    A: declaración cumple · garantía duda sin cita (no encontrado) · constancia espera el informe
    B: declaración no cumple · garantía duda con cita (evidencia insuficiente) · constancia externa
       (se resuelve con un documento)
    C: declaración no se encontró el documento (no encontrado) · garantía rechazada (sin resultado)
       · constancia no aplica."""
    a, b, c = three
    rejected = point(procedure, evaluator, c, GUARANTEE, Outcome.NO_CUMPLE, quotes=1)
    decide(evaluator, rejected, am.Action.RECHAZAR, note="Inventado.")
    return SimpleNamespace(
        cumple=point(procedure, evaluator, a, DECLARATION, Outcome.CUMPLE, quotes=1),
        no_encontrado=point(procedure, evaluator, a, GUARANTEE, Outcome.NO_DETERMINADO,
                            Doubt.DUDA),
        espera=point(procedure, evaluator, a, REGISTRY, Outcome.NO_DETERMINADO,
                     Doubt.PENDIENTE_INFORME_TECNICO),
        no_cumple=point(procedure, evaluator, b, DECLARATION, Outcome.NO_CUMPLE, quotes=1),
        insuficiente=point(procedure, evaluator, b, GUARANTEE, Outcome.NO_DETERMINADO, Doubt.DUDA,
                           quotes=1),
        documento=point(procedure, evaluator, b, REGISTRY, Outcome.NO_DETERMINADO,
                        Doubt.EXTERNO),
        falta=point(procedure, evaluator, c, DECLARATION, Outcome.SIN_DOCUMENTO),
        rechazado=rejected,
        no_aplica=point(procedure, evaluator, c, REGISTRY, Outcome.CUMPLE, facts={
            "aplica": False, "regla": not_applicable.GUARANTEE_RULE}),
    )


EXPECTED = {NE: 1, FD: 1, EI: 1, DF: 1}
PLURAL = {NE: ("sin dato suficiente para decidir", "sin dato suficiente para decidir"),
          FD: ("sin el documento exigido", "sin el documento exigido"),
          EI: ("con evidencia insuficiente", "con evidencia insuficiente"),
          DF: ("se resuelve con una consulta externa", "se resuelven con una consulta externa")}


def cuentas_de(user, procedure):
    with memo.scope():
        return por_hacer.de(memo.matrix_page(user, procedure.pk))


def test_las_cuentas_del_procedimiento_inventado(procedure, causas, evaluator):
    """REQ-198: dos «Sin dato suficiente para decidir» (la duda sin cita y el documento que no se
    encontró), una «Evidencia insuficiente» y una «Se resuelve con una consulta externa»; «No
    cumple» es solo el guardado."""
    found = cuentas_de(evaluator, procedure)
    by_name = {por_hacer.RESULTADOS[k]: n for k, n in found.por_resultado.items()}
    assert {name: by_name.get(name, 0) for name in EXPECTED} == EXPECTED
    assert by_name.get("No cumple") == 1 and by_name.get("Cumple") == 1


def _nav(html):
    """La barra de filtros del Cuadro."""
    start = html.index('class="cu-filtros"')
    return html[start:html.index("</nav>", start)]


CINCO = ("Cumple", "No cumple", "No aplica", "Para revisar", "Espera un documento")


def _nav_causas(html):
    """La barra de filtros por causa del Cuadro (con «Para revisar» o «Espera un documento» elegido)."""
    start = html.index('class="cu-causas"')
    return html[start:html.index("</nav>", start)]


def _name(text):
    """La causa de la celda (T-446: debajo del nombre de su estado), sin el estado, el registro ni las
    notas de debajo."""
    for estado in CINCO:
        if text.startswith(estado + " "):
            text = text[len(estado) + 1:]
            break
    return text.split(" falta el documento")[0].split(" · ")[-1]


def test_el_cuadro_celdas_filtros_y_pie_dan_los_tres_numeros(client, procedure, causas, evaluator):
    """REQ-198, REQ-225: la celda dice su estado y, debajo, el nombre de la causa; los filtros de causa (en
    «Para revisar» y «Espera un documento») dan cada número; el pie de cada oferta, los cinco estados."""
    html = cuadro(client, procedure)
    assert cell_text(html, causas.no_encontrado) == f"Para revisar {NE}"
    assert cell_text(html, causas.insuficiente) == f"Para revisar {EI}"
    assert cell_text(html, causas.documento) == f"Espera un documento {DF}"
    assert cell_text(html, causas.falta) == f"Para revisar {FD}"
    assert cell_text(html, causas.no_cumple) == "No cumple propuesto por el sistema, sin confirmar"
    url = reverse("expedientes:cuadro", args=[procedure.pk])
    filters = {}
    for estado in ("revisar", "espera"):
        nav = _nav_causas(client.get(url + f"?estado={estado}").content.decode())
        filters.update({visible(m.group(1)).rsplit(" (", 1)[0]: int(m.group(2))
                        for m in re.finditer(r"<a [^>]*>(.*?) \((\d+)\)</a>", nav, re.S)})
    assert filters["Sin dato suficiente para decidir"] == EXPECTED[NE]
    assert filters["Falta el documento"] == EXPECTED[FD]
    assert filters["Evidencia insuficiente en la oferta"] == EXPECTED[EI]
    assert filters[DF] == EXPECTED[DF]
    estados = {visible(m.group(1)): int(m.group(2))
               for m in re.finditer(r"<a [^>]*>(.*?) \((\d+)\)</a>", _nav(html), re.S)}
    assert estados["No cumple"] == 1
    with memo.scope():
        unica = cuenta_unica.of_procedure(evaluator, procedure)
    for o in unica.ofertas:  # el pie de cada oferta dice los cinco estados de la cuenta
        otros = " · ".join(f"{cuenta_unica.NOMBRES[e]} {o.n(e)}" for e in cuenta_unica.ESTADOS[1:])
        assert f"<b>Cumple {o.n('cumple')} de {o.total}</b><small>{otros}</small>" in html, o.numero


@pytest.mark.parametrize("clave, names", [
    ("no-encontrado", {NE}), ("documento-exigido", {FD}), ("evidencia-insuficiente", {EI}),
    ("falta-documento", {DF}), ("a-decidir", {NE, FD, EI})])
def test_cada_filtro_deja_su_causa_y_la_clave_vieja_los_tres(client, procedure, causas, clave,
                                                            names):
    """REQ-198: el filtro de cada causa deja las filas que la tienen; la clave vieja `a-decidir`
    (enlaces que ya circulan) sigue andando y es «Para revisar» (T-446): muestra las causas de ese estado
    juntas; la consulta externa espera un documento y está en su propio estado."""
    response = client.get(reverse("expedientes:cuadro", args=[procedure.pk]) + f"?filtro={clave}")
    assert response.status_code == 200
    html = response.content.decode()
    shown = {_name(cell_text(html, r))
             for r in vars(causas).values() if f'id="c-{r.offer_id}-{r.requirement_id}"' in html}
    assert names <= shown
    # T-446: la clave vieja se traduce al estado y la causa nuevos; los chips marcados son esos.
    navs = [_nav(html)] + ([_nav_causas(html)] if 'class="cu-causas"' in html else [])
    marked = {visible(a).rsplit(" (", 1)[0] for nav in navs
              for a in re.findall(r'<a [^>]*aria-current="true"[^>]*>(.*?)</a>', nav, re.S)}
    assert marked == {"no-encontrado": {NE}, "documento-exigido": {FD}, "evidencia-insuficiente": {EI},
                      "falta-documento": {DF},
                      "a-decidir": {"Para revisar", "Todas las causas de «Para revisar»"}}[clave]


@pytest.mark.parametrize("clave", ["no-se-pudo-evaluar", "a-decidir"])
def test_el_filtro_de_los_que_no_se_pudieron_evaluar_con_puntos_reales(
        client, three, procedure, evaluator, clave):  # noqa: F811
    """REQ-211: con puntos «No se pudo evaluar» de verdad, su filtro y la clave vieja `a-decidir` dejan
    las filas que los tienen, los marcan y los cuentan; la fila de otro resultado no entra."""
    a, b, c = three
    pedidos = [point(procedure, evaluator, a, DECLARATION, Outcome.NO_DETERMINADO,
                     Doubt.NO_SE_PUDO_EVALUAR),
               point(procedure, evaluator, c, DECLARATION, Outcome.NO_DETERMINADO,
                     Doubt.NO_SE_PUDO_EVALUAR)]
    otro = point(procedure, evaluator, b, GUARANTEE, Outcome.CUMPLE, quotes=1)
    response = client.get(reverse("expedientes:cuadro", args=[procedure.pk]) + f"?filtro={clave}")
    html = response.content.decode()
    for result in pedidos:
        assert cell_text(html, result) == f"Para revisar {NSE}"
    if clave == "no-se-pudo-evaluar":  # la fila de otro resultado no entra...
        assert f'id="c-{otro.offer_id}-{otro.requirement_id}"' not in html
    # ...y con «Para revisar» su celda («Cumple») aparece en una fila ajena, pero no cuenta para el filtro.
    assert not re.search(rf'coincide[^>]*id="c-{otro.offer_id}-{otro.requirement_id}"', html)
    chips = {visible(x): int(n) for x, n in re.findall(r"<a [^>]*>(.*?) \((\d+)\)</a>", _nav_causas(html), re.S)}
    assert chips[NSE] == 2 <= chips["Todas las causas de «Para revisar»"]


def test_la_clave_vieja_sigue_al_siguiente_sin_determinar(client, procedure, causas):
    """REQ-198: «Siguiente a decidir» recorre los mismos puntos: sin filtro, primero los sin
    determinar de las tres causas."""
    html = cuadro(client, procedure, causas.cumple)
    found = re.search(r'<a class="btn" href="([^"]+)">Siguiente a decidir', html)
    assert found
    cell = re.search(r"celda=(\d+)-(\d+)", found.group(1)).groups()
    targets = {(str(r.offer_id), str(r.requirement_id)) for r in
               (causas.no_encontrado, causas.insuficiente, causas.documento, causas.falta)}
    assert cell in targets


def _numbers_in(text, name):
    """Las cuentas de `name` en `text`, en las dos formas: «Nombre N» y «N nombre en plural»."""
    one, many = PLURAL[name]
    found = [int(n) for n in re.findall(rf"\b(\d+) (?:{re.escape(one)}|{re.escape(many)})\b", text)]
    return found


def test_evaluacion_mosaicos_tabla_por_hacer_y_propuesta(client, procedure, causas, evaluator):
    """REQ-198: «Evaluación y dictamen» tiene un mosaico por causa con su número, la tabla
    «Resultado por oferta» una columna por causa, la lista «Por hacer» el desglose por causa y la
    leyenda de «Propuesta del sistema» los tres nombres; nada dice «No determinado»."""
    html = evaluation(client, procedure)
    text = visible(html)
    assert not OLD.search(text), OLD.search(text)
    assert not OLD_MISSING.search(text)
    from tests.journey._lista_t442 import mosaicos_de_la_propuesta, texto_de
    tiles = mosaicos_de_la_propuesta(evaluator, procedure)  # T-442: la pantalla ya no los dibuja
    for key, name in (("noencontrado", NE), ("documentoexigido", FD),
                      ("evidenciainsuficiente", EI), ("documentofalta", DF)):
        tile = texto_de(tiles[key])
        n = EXPECTED[name]
        assert tile.startswith(f"{name} {n} punto{'' if n == 1 else 's'}"), tile
    table = html[html.index('data-pieza="tabla-estados"'):]
    table = table[:table.index("</table>")]
    head = [visible(th) for th in re.findall(r"<th scope=\"col\"[^>]*>(.*?)</th>", table, re.S)]
    assert head == ["Oferta", "Cumple", "Probablemente cumple", "No cumple", "Probablemente no cumple",
                    "No aplica", "Para revisar", "Espera un documento"]
    # T-453: las causas van como aclaración agrupada bajo su estado y suman el número del estado.
    aclaracion = visible(html[html.index('class="rv-aclara"'):].split("</ul>", 1)[0])
    for name in (NE, FD, EI):
        assert sum(_numbers_in(aclaracion, name)) == EXPECTED[name], (name, aclaracion)
    assert re.findall(r"(\d+) la hoja de compliance", aclaracion) == [str(EXPECTED[DF])] or         sum(int(n) for n in re.findall(r"(\d+) la hoja de compliance", aclaracion)) == EXPECTED[DF]
    causas = visible(html[html.index('id="ph-causas"'):].split("</p>", 1)[0])
    for name in (NE, FD, EI):
        assert _numbers_in(causas, name) == [EXPECTED[name]], (name, causas)
    legend = html[html.index('<div class="leyenda">'):]
    legend = legend[:legend.index("</div>")]
    for name in EXPECTED:  # la leyenda de «Propuesta del sistema»
        assert f'aria-label="{name}"' in legend, name


def test_mapa_y_portada_dan_los_tres_numeros(client, procedure, causas):
    """REQ-198, T-450: la nota de la portada dice las causas de «Para revisar» una sola vez, con sus números;
    la consulta externa ya no es una causa de «Para revisar»: espera un documento (la hoja de compliance)."""
    response = client.get(reverse("expedientes:portada", args=[procedure.pk]))
    assert response.status_code == 200
    text = visible(response.content.decode())
    assert not OLD.search(text), OLD.search(text)
    for name in (NE, FD, EI):
        found = _numbers_in(text, name)
        assert found and set(found) == {EXPECTED[name]}, (name, found)
    assert "1 la hoja de compliance" in text and not _numbers_in(text, DF)


@pytest.mark.parametrize("name", ["no_encontrado", "insuficiente", "documento", "falta"])
def test_celda_panel_y_pagina_dicen_el_mismo_nombre(client, procedure, causas, name):
    """REQ-197, REQ-198: para cada causa, la celda del Cuadro, el panel y la página del punto dicen
    el mismo nombre, y ninguno dice «No determinado»."""
    result = getattr(causas, name)
    html = cuadro(client, procedure, result)
    expected = _name(cell_text(html, result))
    assert expected in (NE, FD, EI, DF)
    for detail in (panel(html), par_page(client, procedure, result)):
        block = opinion_block(detail)
        assert visible(block).startswith(f"Opinión del sistema {expected}"), expected
        assert f"<b>{expected}</b>" in block
        assert not OLD.search(visible(detail)), OLD.search(visible(detail))
        assert not OLD_MISSING.search(visible(detail))
    assert not OLD.search(visible(html))


def test_el_primer_panel_tampoco_dice_no_determinado(client, procedure, causas):
    """REQ-198: la sección del procedimiento (primer panel, con su dona por oferta)."""
    response = client.get(reverse("expedientes:procedimiento", args=[procedure.pk]))
    assert response.status_code == 200
    text = visible(response.content.decode())
    assert not OLD.search(text), OLD.search(text)
    for name in EXPECTED:
        assert name in text


def test_las_cuentas_cierran_con_ocho_resultados(procedure, causas, evaluator):
    """REQ-198 (invariantes de `por_hacer`): total = suma de los ocho; T = total − espera − sin
    resultado; decididos + por decidir = T."""
    found = cuentas_de(evaluator, procedure)
    assert set(found.por_resultado) <= set(por_hacer.RESULTADOS)
    assert found.total_puntos == sum(found.por_resultado.values())
    assert found.de_los_que_no_esperan == (found.total_puntos - found.por_resultado[por_hacer.ESP]
                                           - found.por_resultado[por_hacer.PE])
    assert found.decididos + found.por_decidir == found.de_los_que_no_esperan
    assert len(found.puntos) == found.por_decidir


@pytest.mark.parametrize("name", ["barra", "cuadro", "evaluacion", "portada", "procedimiento"])
def test_saber_que_propuestas_tienen_cita_es_una_sola_consulta_por_pantalla(client, procedure,
                                                                           causas, name):
    """REQ-198 (rendimiento): el nombre de un sin determinar pide saber qué propuestas tienen una cita
    de la oferta; es UNA consulta por pantalla para todos los puntos (no una por punto), también en
    la barra que se sondea (arma la lista «Por hacer», que nombra cada punto)."""
    url = reverse(f"expedientes:{name}", args=[procedure.pk])
    client.get(url)
    with CaptureQueriesContext(connection) as queries:
        assert client.get(url).status_code == 200
    citations = [q["sql"] for q in queries.captured_queries
                 if '"assessment_citation"' in q["sql"] and "DISTINCT" in q["sql"]]
    assert len(citations) == 1, citations


def test_la_pregunta_guardada_no_dice_no_determinado(client, procedure, causas, evaluator):
    """REQ-198 (guarda): la pregunta que el sistema guarda para la Comisión
    (`combine.compose_question`) trae el renglón «Conclusión del sistema: no determinado (duda): …»;
    «Qué le pregunta a la Comisión» muestra solo la pregunta de cierre (`split_question`), así que
    ese renglón no llega a la pantalla. El texto guardado no cambia."""
    from evaluon.assessment import combine

    result = causas.no_encontrado
    text = combine.compose_question(
        result.requirement.number, "La garantía de mantenimiento de la oferta.",
        combine.Combined(outcome=Outcome.NO_DETERMINADO, doubt=Doubt.DUDA,
                         explanation="Inventado sin cita."))
    assert "no determinado (duda)" in text  # lo guardado sigue igual
    am.Question.objects.create(procedure=procedure, requirement=result.requirement,
                               offer=result.offer, result=result, text=text, reason="duda")
    for html in (panel(cuadro(client, procedure, result)), par_page(client, procedure, result)):
        shown = visible(html)
        assert not OLD.search(shown), OLD.search(shown)
        assert "Qué le pregunta a la Comisión" in shown


# --- Ajustes de la revisión del Coordinador con el procedimiento 9 ----------------------------------

ROOT = __import__("pathlib").Path(__file__).resolve().parents[2] / "evaluon"


def _css(name):
    text = (ROOT / "static" / "journey" / name).read_text(encoding="utf-8")
    return re.sub(r"/\*.*?\*/", "", text, flags=re.S)


def test_los_encabezados_largos_se_parten_y_la_tabla_no_ensancha_la_pagina(client, procedure,
                                                                          causas):
    """REQ-198: en «Resultado por oferta» los nombres de las causas son encabezados que se parten en
    dos o tres líneas (sin `nowrap`), y una tabla ancha se desplaza dentro de su caja: el detalle que
    la contiene puede achicarse (`min-width: 0`), así la página no se ensancha."""
    secciones = _css("secciones.css")
    rule = re.search(r"\.matriz thead th\.partido \{([^}]*)\}", secciones)
    assert rule and "white-space: normal" in rule.group(1) and "width: 8.5rem" in rule.group(1)
    tablero = _css("tablero.css")
    assert re.search(r"\.detalles \{[^}]*grid-template-columns: minmax\(0, 1fr\)", tablero)
    assert re.search(r"\.inline-detail \{[^}]*min-width: 0", tablero)
    assert re.search(r"\.inline-detail > div, \.inline-detail \.dt \{ min-width: 0; \}", tablero)
    assert re.search(r"\.con-js \.inline-detail \{[^}]*grid-template-columns: minmax\(0, 1fr\)",
                     tablero)
    html = evaluation(client, procedure)
    table = html[html.index('data-pieza="tabla-estados"'):]
    table = table[:table.index("</thead>")]
    assert 'class="n partido"' not in table  # T-453: la tabla es la de los cinco estados


def test_el_mosaico_de_pliego_y_matriz_da_los_tres_numeros(client, procedure, causas, evaluator):
    """REQ-198: el mosaico de cumplimiento de «Pliego y matriz» da las tres causas con los plurales
    de `por_hacer` y no dice «no determinado»."""
    from tests.journey._pliego_t443 import mosaicos_del_pliego, texto_de
    tile = texto_de(mosaicos_del_pliego(evaluator, procedure)["cumplimiento"])  # T-443: ya no se dibuja
    assert not OLD.search(tile), tile
    assert ("1 no cumple · 1 sin dato suficiente para decidir · 0 faltan por saber si aplican · "
            "1 sin el documento exigido · 0 probablemente cumplen · 0 probablemente no cumplen · "
            "1 con evidencia insuficiente · 1 se resuelve con una consulta externa · ") in tile, tile


def test_la_hoja_de_compliance_nombra_el_resultado_como_el_cuadro(client, procedure, causas):
    """REQ-198: mientras falte la hoja de compliance, los requisitos externos quedan como «Se
    resuelve con una consulta externa» (el nombre de `por_hacer`), en el detalle «Hojas de
    compliance» y en el bloque de la oferta."""
    response = client.get(reverse("expedientes:ofertas", args=[procedure.pk]))
    assert response.status_code == 200
    text = visible(response.content.decode())
    assert f"quedan como «{DF}»" in text
    assert not re.search(r"quedan «no determinado»", text, re.I)


@pytest.mark.parametrize("name, tone, cell", [
    ("no_encontrado", "nd", "nd"), ("insuficiente", "mute", "mute"), ("documento", "ext", "nd"),
    ("falta", "nd", "nd")])  # «falta» es «Falta el documento» (T-421)
def test_cada_causa_lleva_su_tono_en_la_celda_la_opinion_y_el_icono(client, procedure, causas,
                                                                    name, tone, cell):
    """REQ-198: un tono por causa, definido una vez (`por_hacer.TONOS`), en la celda del Cuadro, la
    caja «Opinión del sistema» y el ícono de estado. En la celda del Cuadro, el lila de lo externo
    no se usa (REQ-157): «Se resuelve con una consulta externa» queda con el tono de «No
    encontrado en la oferta» (decisión del Coordinador del 2026-12-05)."""
    icon, css = {"nd": ("nodet", "r-nodet"), "mute": ("nodet-mute", "r-mute"),
                 "ext": ("nodet-ext", "r-ext")}[tone]
    result = getattr(causas, name)
    html = cuadro(client, procedure, result)
    assert re.search(rf'<a class="cu-cel {cell}( sel)?" id="c-{result.offer_id}-'
                     rf'{result.requirement_id}"', html)
    block = opinion_block(panel(html))
    assert block.startswith(f'<section class="op {css}"')
    assert f'<span class="est {icon}"' in block and f'href="#i-{icon}"' in block


def test_el_tono_se_define_una_vez_y_vale_en_todas_partes(client, procedure, causas, evaluator):
    """REQ-198: la dona, la celda y el mosaico toman el tono de `por_hacer.TONOS`; cada tono tiene su
    regla en las hojas (celda, opinión, ícono, mosaico) solo con tokens que ya existen; la ayuda del
    Cuadro muestra los tres nombres con su tono."""
    from evaluon.journey.tablero import charts
    from evaluon.journey.views import cuadro as vista
    assert por_hacer.TONOS == {"ne": "nd", "cs": "nd", "fd": "nd", "pc": "okp", "pn": "nop", "ei": "mute", "df": "ext",
                               "nse": "nd"}
    for clave, tone in por_hacer.TONOS.items():
        assert charts.DONUT_TONES[clave] == tone
        assert vista.TEXTO_CELDA[clave][1] == vista.SIN_LILA.get(tone, tone)
    cells, op, est, tiles = (_css("cuadro.css"), _css("opinion.css"), _css("secciones.css"),
                             _css("tablero.css"))
    assert ".cu-cel.mute::before" in cells and "--ext" not in cells  # REQ-157
    for tone, token in (("mute", "--s2"), ("ext", "--ext")):
        assert re.search(rf"\.op\.r-{tone} \{{[^}}]*outline-color: var\({token}\)", op)
        assert re.search(rf"\.est\.nodet-{tone} \{{ color: var\({token}\); \}}", est)
    for tone, token in (("nd", "--nd"), ("mute", "--s2"), ("ext", "--ext")):
        assert re.search(rf"\.tile\.acento-{tone} \{{[^}}]*var\({token}\)", tiles)
    for css in (cells, op, tiles):
        assert not re.findall(r"#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?)\(", css)
    from tests.journey._lista_t442 import mosaicos_de_la_propuesta
    tiles = mosaicos_de_la_propuesta(evaluator, procedure)  # T-442: la pantalla ya no dibuja mosaicos
    for key, tone in (("noencontrado", "nd"), ("documentoexigido", "nd"),
                      ("evidenciainsuficiente", "mute"), ("documentofalta", "ext")):
        assert tiles[key].classes == f"tile w1 acento-{tone}", key
    html = cuadro(client, procedure)  # el tono de cada celda es el de su causa (el lila queda reservado)
    for result, tone in ((causas.no_encontrado, "nd"), (causas.falta, "nd"), (causas.insuficiente, "mute"),
                         (causas.documento, "nd")):
        assert re.search(rf'class="cu-cel {tone}[ "][^>]*id="c-{result.offer_id}-{result.requirement_id}"', html)
