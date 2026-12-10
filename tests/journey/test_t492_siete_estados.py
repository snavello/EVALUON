"""La cuenta única de siete estados y la clasificación de «probable» desde una sola función (feature 034,
T-492; REQ-246 a REQ-250 y REQ-252; ADR-0109 y ADR-0110).

Material INVENTADO (P4). Dos ofertas, nueve requisitos (seis formales y tres filas técnicas), 18 puntos:

Oferta 1 (A): f0 sin determinar con una lectura «cumple» y su cita → Probablemente cumple · f1 sin
              determinar con una condición «no cumple» → Probablemente no cumple · f2 sin determinar sin
              evidencia → Para revisar · f3 sin determinar con evidencia en los dos sentidos → Para revisar
              · f4 cumple sin confirmar (propuesto) · f5 no aplica · 3 filas técnicas que esperan el informe
              (con una lectura «cumple» y su cita: no se clasifican).
Oferta 2 (B): f0 sin determinar con una lectura «cumple» y su cita, pero confirmado por la Comisión → manda
              su decisión (Para revisar) · f1 se resuelve con una consulta externa (con una lectura «cumple»
              y su cita: espera un documento) · f2 cumple · f3 «no se encontró el documento» · f4 no cumple
              · f5 cumple · 3 filas técnicas que esperan el informe.

Lo esperado: cumple 3 · probablemente cumple 1 · no cumple 1 · probablemente no cumple 1 · no aplica 1 ·
para revisar 4 · espera un documento 7; total 18 (9 por oferta).
"""

import re

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from evaluon.assessment import consistency
from evaluon.assessment import inclination
from evaluon.assessment import models as am
from evaluon.journey import bloque, cuenta, memo, opinion, por_hacer, resumen_evaluador
from evaluon.journey.stages import matriz_evaluacion
from tests.assessment.test_matrix import decide, open_matrix
from tests.journey.proceso.conftest import (
    PENDIENTE_INFORME,
    _oferta_con_documentos,
    _requirements,
)

pytestmark = pytest.mark.django_db

ND, DUDA = am.Outcome.NO_DETERMINADO, am.Doubt.DUDA
CITA = {"documento": 7, "pagina": 3, "inicio": 0, "fin": 9}
FACTS_NO_CUMPLE = {"condiciones": [{"condicion": "x", "resultado_modelo": "no_cumple", "resultado": "no_cumple"}]}
SIETE = ("cumple", "prob_cumple", "no_cumple", "prob_no_cumple", "no_aplica", "revisar", "espera")


def _crear(user, procedure, offer, resultados, numero=1):
    """Guarda una evaluación de `offer`: `{requisito: (resultado, duda, facts)}`."""
    version = procedure.matrix_versions.get(number=1)
    request = am.Request.objects.create(
        procedure=procedure, matrix_version=version, offers=[offer.pk], requirements=None,
        cause=am.Cause.MATRIZ, requested_by=user)
    run = am.Run.objects.create(
        request=request, offer=offer, matrix_version=version, number=numero, channel=am.Channel.SCREEN,
        documents=[], norms={}, models_used={}, parameters={}, prompt_versions={})
    return {requisito.pk: am.Result.objects.create(
        run=run, offer=offer, requirement=requisito, outcome=outcome, doubt=doubt,
        exigence=am.Exigence.CONDICION, explanation="Inventado.", facts=facts)
        for requisito, (outcome, doubt, facts) in resultados.items()}


def _paso(result, answer="cumple", cita=True, index=0):
    """Un paso de grupo guardado del punto, con la forma actual (trae `resultado_derivado`)."""
    return am.Step.objects.create(
        run=result.run, offer=result.offer, requirement=result.requirement, purpose="grupo",
        group_index=index, parsed={"resultado": answer, "resultado_derivado": answer,
                                   "citas_ubicadas": [CITA] if cita else [], "citas_portal": []})


@pytest.fixture
def caso(matrix, evaluator_user):
    procedure = matrix.procedure
    f, t = _requirements(procedure)
    a = _oferta_con_documentos(procedure, evaluator_user, "Oferente A Sintético")
    b = _oferta_con_documentos(procedure, evaluator_user, "Oferente B Sintético")
    open_matrix()
    informe = (am.Outcome.NO_DETERMINADO, am.Doubt.PENDIENTE_INFORME_TECNICO, {})
    ra = _crear(evaluator_user, procedure, a, {
        f[0]: (ND, DUDA, {}), f[1]: (ND, DUDA, FACTS_NO_CUMPLE), f[2]: (ND, DUDA, {}),
        f[3]: (ND, am.Doubt.CONTRADICCION, {}), f[4]: (am.Outcome.CUMPLE, "", {}),
        f[5]: (am.Outcome.CUMPLE, "", {"aplica": False, "regla": "opcion_no_usada"}),
        **{r: informe for r in t}})
    rb = _crear(evaluator_user, procedure, b, {
        f[0]: (ND, DUDA, {}), f[1]: (ND, am.Doubt.EXTERNO, {}), f[2]: (am.Outcome.CUMPLE, "", {}),
        f[3]: (am.Outcome.SIN_DOCUMENTO, "", {}), f[4]: (am.Outcome.NO_CUMPLE, "", {}),
        f[5]: (am.Outcome.CUMPLE, "", {}), **{r: informe for r in t}})
    _paso(ra[f[0].pk])
    _paso(ra[f[3].pk])  # evidencia «cumple» con cita Y la contradicción: los dos sentidos
    for r in t:
        _paso(ra[r.pk])  # esperan el informe técnico: no se clasifican
    _paso(rb[f[0].pk])
    _paso(rb[f[1].pk])
    decide(evaluator_user, rb[f[0].pk], am.Action.CONFIRMAR)
    decide(evaluator_user, rb[f[2].pk], am.Action.CONFIRMAR)
    decide(evaluator_user, rb[f[5].pk], am.Action.CONFIRMAR)
    return type("Caso", (), {"procedure": procedure, "user": evaluator_user, "offers": [a, b],
                             "formal": f, "tecnicas": t, "ra": ra, "rb": rb})()


@pytest.fixture
def c(caso):
    with memo.scope():
        return cuenta.of_procedure(caso.user, caso.procedure)


def _celdas(caso):
    return {(e.requisito.number, e.numero_oferta): e.estado
            for e in cuenta.of_procedure(caso.user, caso.procedure).puntos}


# --- REQ-249: los siete estados ---------------------------------------------------------------------


def test_req249_los_siete_estados_tienen_su_orden_su_clave_y_su_nombre():
    """REQ-249: siete estados, en el orden de la spec."""
    assert cuenta.ESTADOS == SIETE
    assert [cuenta.NOMBRES[e] for e in cuenta.ESTADOS] == [
        "Cumple", "Probablemente cumple", "No cumple", "Probablemente no cumple", "No aplica",
        "Para revisar", "Espera un documento"]
    assert cuenta.state_of_key(por_hacer.PC) == "prob_cumple"
    assert cuenta.state_of_key(por_hacer.PN) == "prob_no_cumple"
    assert (por_hacer.RESULTADOS[por_hacer.PC], por_hacer.RESULTADOS[por_hacer.PN]) == (
        "Probablemente cumple", "Probablemente no cumple")


def test_req249_los_siete_suman_el_total_por_oferta_y_en_total(c):
    """REQ-249: por oferta y en total, la suma de los siete es la cantidad de puntos."""
    a, b = c.ofertas
    assert a.total == b.total == 9 == c.requisitos.se_evaluan
    assert sum(c.totales.values()) == 18
    assert [a.n(e) for e in cuenta.ESTADOS] == [1, 1, 0, 1, 1, 2, 3]
    assert [b.n(e) for e in cuenta.ESTADOS] == [2, 0, 1, 0, 0, 2, 4]
    assert c.totales == {"cumple": 3, "prob_cumple": 1, "no_cumple": 1, "prob_no_cumple": 1,
                         "no_aplica": 1, "revisar": 4, "espera": 7}
    assert cuenta.diferencias(c) == []
    assert c.probables == 2


def test_req249_cada_estado_abre_exactamente_sus_puntos(c):
    """REQ-249 / REQ-231: la cantidad de filas de cada número es el número."""
    for estado in cuenta.ESTADOS:
        assert len(cuenta.filas(c, estado=estado)) == c.totales[estado]
        for oferta in c.ofertas:
            assert len(cuenta.filas(c, oferta=oferta.numero, estado=estado)) == oferta.n(estado)
    assert len(cuenta.filas(c, estado=cuenta.PROBABLES)) == 2


# --- REQ-246, REQ-247, REQ-248: qué es probable ----------------------------------------------------


def test_req246_req247_req248_los_dos_probables_y_los_que_siguen_para_revisar(caso):
    """REQ-246/247/248: lectura «cumple» con cita → probablemente cumple; condición «no cumple» →
    probablemente no cumple; sin evidencia o en los dos sentidos → para revisar."""
    with memo.scope():
        estados = _celdas(caso)
    n = {r.pk: r.number for r in caso.formal}
    assert estados[(n[caso.formal[0].pk], 1)] == "prob_cumple"
    assert estados[(n[caso.formal[1].pk], 1)] == "prob_no_cumple"
    assert estados[(n[caso.formal[2].pk], 1)] == "revisar"
    assert estados[(n[caso.formal[3].pk], 1)] == "revisar"


def test_req246_el_camino_viejo_por_contraste_no_corroborado_ya_no_da_probable(caso, evaluator_user):
    """REQ-246: una conclusión de la primera lectura sin cita ubicada (la definición vieja, solo por
    `sin_corroborar` y `resultado_modelo`) ya no alcanza: no quedan dos definiciones."""
    request = caso.ra[caso.formal[0].pk].run.request
    run = am.Run.objects.create(
        request=request, offer=caso.offers[0], matrix_version=request.matrix_version, number=9,
        channel=am.Channel.SCREEN, documents=[], norms={}, models_used={}, parameters={},
        prompt_versions={})
    result = am.Result.objects.create(
        run=run, offer=caso.offers[0], requirement=caso.formal[2],
        outcome=ND, doubt=am.Doubt.SIN_CORROBORAR, exigence=am.Exigence.CONDICION, explanation="x",
        facts={"condiciones": [{"condicion": "x", "resultado_modelo": "cumple", "resultado": "no_consta"}]})
    assert por_hacer.cause_of(result, False, inclination.Evidence()) == por_hacer.EI
    _paso(result, cita=False)
    assert por_hacer.cause_of(result, False, inclination.of_results([result])[result.pk]) == por_hacer.EI
    _paso(result, cita=True)
    assert por_hacer.cause_of(result, False, inclination.of_results([result])[result.pk]) == por_hacer.PC


# --- REQ-250: un probable no es «Cumple», «No cumple» ni propuesto ---------------------------------


def test_req250_un_probable_no_es_propuesto_ni_cuenta_como_cumple_o_no_cumple(c):
    """REQ-250: «Propuestos» sigue siendo cumple + no aplica (+ no cumple) sin confirmar."""
    assert c.propuestos_por_estado == {"cumple": 1, "no_cumple": 1, "no_aplica": 1}
    assert c.propuestos == 3
    probables = cuenta.filas(c, estado=cuenta.PROBABLES)
    assert len(probables) == 2
    assert not any(p.propuesto or p.estado in ("cumple", "no_cumple") for p in probables)
    assert all(p.propuesto for p in cuenta.filas(c, estado=cuenta.PROPUESTOS))
    assert not {p.key for p in probables} & {p.key for p in cuenta.filas(c, estado=cuenta.PROPUESTOS)}
    assert c.totales["cumple"] == 3 and c.totales["no_cumple"] == 1  # los probables no se suman


def test_req250_un_probable_no_entra_en_la_confirmacion_en_conjunto(caso):
    """REQ-250 (ADR-0110): `bloque` solo toma «Cumple» y «No aplica»; un probable no se confirma en bloque."""
    with memo.scope():
        page = memo.matrix_page(caso.user, caso.procedure.pk)
        found = por_hacer.de(page)
        probables = {p.cell.result.pk for p in found.puntos if p.estado in (por_hacer.PC, por_hacer.PN)}
        confirmables = {i.result.pk for items in bloque.confirmables(page).values() for i in items}
    assert len(probables) == 2 and not (probables & confirmables)


def test_req250_la_decision_de_la_comision_manda_sobre_la_clasificacion(caso):
    """REQ-250: B f0 tiene evidencia «cumple» pero la Comisión lo confirmó: no se reclasifica."""
    with memo.scope():
        estados = _celdas(caso)
    assert estados[(caso.formal[0].number, 2)] == "revisar"
    # Y si la Comisión corrige un probable, vale su corrección.
    decide(caso.user, caso.ra[caso.formal[0].pk], am.Action.CORREGIR,
           outcome_after=am.Outcome.CUMPLE, note="Lo verifiqué en el original.")
    with memo.scope():
        despues = cuenta.of_procedure(caso.user, caso.procedure)
        assert _celdas(caso)[(caso.formal[0].number, 1)] == "cumple"
        assert despues.totales["prob_cumple"] == 0 and despues.totales["cumple"] == 4
        assert cuenta.diferencias(despues) == []


# --- REQ-252: lo que espera un documento no se clasifica --------------------------------------------


def test_req252_lo_que_espera_un_documento_no_se_clasifica(c, caso):
    """REQ-252: la hoja de compliance (B f1) y las filas técnicas sin ok esperan un documento aunque
    tengan una lectura «cumple» con cita."""
    estados = {p.key: p.estado for p in c.puntos}
    b = caso.offers[1]
    assert estados[(b.pk, caso.formal[1].pk)] == "espera"
    for r in caso.tecnicas:
        assert estados[(caso.offers[0].pk, r.pk)] == "espera"
    assert c.totales["espera"] == 7


def test_req252_abrir_las_pantallas_no_escribe_nada(caso):
    """REQ-252: ninguna fila de resultados ni de pasos cambia al calcular la cuenta."""
    antes = (am.Result.objects.count(), am.Step.objects.count(), am.Decision.objects.count())
    with memo.scope():
        cuenta.of_procedure(caso.user, caso.procedure)
        por_hacer.export_names(memo.matrix_page(caso.user, caso.procedure.pk))
    assert (am.Result.objects.count(), am.Step.objects.count(), am.Decision.objects.count()) == antes


# --- Una sola función para todos --------------------------------------------------------------------


@pytest.mark.parametrize("devuelve, estado", [("", "revisar"), ("no_cumple", "prob_no_cumple"),
                                              ("cumple", "prob_cumple")])
def test_req249_la_misma_funcion_alimenta_por_hacer_la_cuenta_y_la_medicion(
        caso, monkeypatch, devuelve, estado):
    """REQ-249: si se cambia `inclination.inclination`, cambian a la vez `por_hacer`, `cuenta` y
    `consistency.screen_states`: no hay otra definición."""
    monkeypatch.setattr(inclination, "inclination", lambda evidence: devuelve if evidence.candidate else "")
    pendientes = [caso.ra[r.pk] for r in caso.formal[:4]]  # los cuatro sin determinar de A
    with memo.scope():
        page = memo.matrix_page(caso.user, caso.procedure.pk)
        found = por_hacer.de(page)
        de_por_hacer = {c.result.pk: cuenta.state_of_key(found.estados[k])
                        for k, c in page.cells.items() if c.result is not None}
        de_la_cuenta = {p.celda.result.pk: p.estado
                        for p in cuenta.of_procedure(caso.user, caso.procedure).puntos}
    latest = am.Result.objects.filter(run__request__procedure=caso.procedure).select_related(
        "offer", "requirement")
    de_la_medicion = consistency.screen_states(latest)
    for result in pendientes:
        esperado = estado
        assert de_por_hacer[result.pk] == de_la_cuenta[result.pk] == de_la_medicion[result.pk] == esperado
    # Los que no se clasifican siguen igual en las tres.
    espera = caso.ra[caso.tecnicas[0].pk]
    assert de_por_hacer[espera.pk] == de_la_cuenta[espera.pk] == de_la_medicion[espera.pk] == "espera"


def test_req249_consistency_informa_los_siete_estados(caso):
    """REQ-249: `screen_states` devuelve los estados nuevos y la medición los informa."""
    latest = am.Result.objects.filter(run__request__procedure=caso.procedure).select_related(
        "offer", "requirement")
    estados = consistency.screen_states(latest)
    assert set(estados.values()) == set(SIETE)
    assert sum(1 for e in estados.values() if e == "prob_cumple") == 1
    assert sum(1 for e in estados.values() if e == "prob_no_cumple") == 1


def test_req252_una_sola_consulta_de_pasos_por_pedido(caso):
    """REQ-252: la clasificación pide los pasos en una consulta para todos los puntos, memorizada: pedirla
    de nuevo (estados, cuenta, evidencias, exportación) no suma otra."""
    with memo.scope():
        page = memo.matrix_page(caso.user, caso.procedure.pk)
        with CaptureQueriesContext(connection) as q:
            por_hacer.de(page).estados
            por_hacer.de(page).evidencias
            por_hacer.evidence_of_page(page)
            por_hacer.de(page).estados
        pasos = [s for s in q.captured_queries if 'FROM "assessment_step"' in s["sql"]]
        assert len(pasos) == 1
        with CaptureQueriesContext(connection) as q:
            cuenta.of_procedure(caso.user, caso.procedure)
    # Calcular la cuenta entera (que además cuenta lo suyo) pide los pasos de grupo una sola vez.
    with memo.scope():
        with CaptureQueriesContext(connection) as q:
            cuenta.of_procedure(caso.user, caso.procedure)
        assert len([s for s in q.captured_queries if 'FROM "assessment_step"' in s["sql"]]) == 1


def test_req249_la_evidencia_es_obligatoria_para_nombrar_un_punto(caso):
    """REQ-249: ni `visible_state` ni `bucket` ni `cause_of` se pueden llamar sin la evidencia; y un punto por
    clasificar que no está en la evidencia es un error, no una diferencia silenciosa."""
    with memo.scope():
        page = memo.matrix_page(caso.user, caso.procedure.pk)
        cell = page.cells[(caso.offers[0].pk, caso.formal[0].pk)]
        with pytest.raises(TypeError):
            por_hacer.visible_state(cell, False, frozenset())
        with pytest.raises(TypeError):
            por_hacer.bucket(cell, frozenset())
        with pytest.raises(TypeError):
            por_hacer.cause_of(cell.result, False)
        with pytest.raises(KeyError):
            por_hacer.visible_state(cell, False, frozenset(), {})


# --- El número del menú -----------------------------------------------------------------------------


def test_req249_el_numero_del_menu_suma_los_probables_y_cierra_con_su_desglose(caso):
    """REQ-249 (D-4): total del menú = para revisar + probables + lo que ya contaba, y el texto lo desglosa."""
    with memo.scope():
        page = memo.matrix_page(caso.user, caso.procedure.pk)
        found = por_hacer.de(page)
        contado = matriz_evaluacion.counts(page)
        texto = resumen_evaluador._menu(caso.user, caso.procedure)
    # Por decidir: 9; propuestos 3 (A f4, A f5, B f4), hoja 1 (B f1), probables 2 → quedan 3 para revisar
    # (A f2, A f3 y B f3); B f0 está confirmado y no cuenta como por decidir.
    assert (found.por_decidir, found.propuestos, found.esperan_hoja, found.probables) == (9, 3, 1, 2)
    assert found.para_revisar == 3
    assert contado.points == found.para_revisar + found.probables + found.esperan_hoja
    total = int(re.search(r"\((\d+)\)", texto).group(1))
    assert total == contado.pending
    partes = [int(n) for n in re.findall(r"(\d+) (?:punto|probable|informe|observaci)", texto)]
    assert sum(partes) == total
    assert "2 probables por verificar" in texto


def test_req249_la_medicion_informa_los_siete_estados_y_suman_el_total(caso):
    """REQ-249: `medir_consistencia` informa los siete estados de la cuenta única y los puntos suman el total."""
    puntos, _ = consistency.snapshot(caso.procedure)
    informe = consistency.build_report(puntos)
    assert informe["puntos_por_estado_de_pantalla"] == {
        "cumple": 3, "prob_cumple": 1, "no_cumple": 1, "prob_no_cumple": 1, "no_aplica": 1,
        "revisar": 4, "espera": 7}
    assert informe["puntos_para_revisar"] == 4 and len(puntos) == 18
    texto = " ".join(consistency.render(informe))
    assert ("puntos por estado de pantalla (los siete, suman 18): cumple 3, prob_cumple 1, no_cumple 1, "
            "prob_no_cumple 1, no_aplica 1, revisar 4, espera 7") in texto
    assert [p.inclination for p in puntos if p.screen == "prob_cumple"] == ["cumple"]


# --- T-492: pruebas que faltaban (hallazgos H-1 y H-2 de la verificación) ----------------------------------


def test_req252_una_fila_tecnica_sin_informe_espera_aunque_su_resultado_no_sea_pendiente(caso):
    """REQ-252: una fila técnica sin el ok del informe, con resultado «sin determinar» y una lectura «cumple»
    con cita (no «pendiente de informe»), sigue en «Espera un documento»; y su ficha tampoco la nombra probable."""
    tecnica = caso.tecnicas[0]
    # El resultado guardado no se puede modificar: se evalúa de nuevo ese punto con una duda y una lectura «cumple».
    resultado = _crear(caso.user, caso.procedure, caso.offers[0], {tecnica: (ND, DUDA, {})},
                       numero=2)[tecnica.pk]
    _paso(resultado)
    with memo.scope():
        propios = cuenta.of_procedure(caso.user, caso.procedure)
        estados = {p.key: p.estado for p in propios.puntos}
        assert estados[(caso.offers[0].pk, tecnica.pk)] == "espera"
        assert propios.totales["espera"] == 7 and cuenta.diferencias(propios) == []
        page = memo.matrix_page(caso.user, caso.procedure.pk, channel=am.Channel.SCREEN)
        hacer = por_hacer.de(page)
        vista = opinion.build([resultado], estados=hacer.estados_de_resultados,
                              sin_inclinar=hacer.sin_inclinar)[resultado.pk]
    assert vista.name == opinion.WAITING and "Probablemente" not in vista.name


def test_req249_diferencias_detecta_que_los_siete_no_suman_el_total(c):
    """REQ-249: `diferencias` avisa si los siete estados de una oferta no suman lo que se evalúa, o si un total
    no es la suma de las ofertas."""
    import dataclasses
    assert cuenta.diferencias(c) == []
    roto = dataclasses.replace(c, requisitos=dataclasses.replace(c.requisitos, se_evaluan=c.requisitos.se_evaluan + 1))
    assert any("suman 9" in d for d in cuenta.diferencias(roto))
    otros = dict(c.totales, cumple=c.totales["cumple"] + 1)
    assert any("Cumple" in d and "no es la suma" in d
               for d in cuenta.diferencias(dataclasses.replace(c, totales=otros)))


def test_req249_faltan_trae_verificar_solo_si_hay_probables(c, caso):
    """REQ-249: con probables, `faltan` trae «verificar» con su cantidad y sus ofertas; sin ellos, no."""
    faltas = {f.clave: f for f in c.faltan}
    assert faltas[cuenta.F_VERIFICAR].cantidad == 2 == c.probables
    assert faltas[cuenta.F_VERIFICAR].ofertas == (1,)
    for requisito in caso.formal[:2]:  # la Comisión decide los dos probables
        decide(caso.user, caso.ra[requisito.pk], am.Action.RECHAZAR, note="No corresponde.")
    with memo.scope():
        despues = cuenta.of_procedure(caso.user, caso.procedure)
    assert despues.probables == 0
    assert cuenta.F_VERIFICAR not in {f.clave for f in despues.faltan}
