"""Los puntos con una conclusión sin corroborar se muestran como «probablemente cumple» o «probablemente
no cumple» (T-440; REQ-224; ADR-0084, punto 1; decisión del responsable del 2026-12-08).

Datos INVENTADOS. Un punto `sin_corroborar` cuya primera lectura concluyó «cumple» (o «no cumple») en
`facts.condiciones[i].resultado_modelo` y cuya revisión no lo sostuvo se llama «Probablemente cumple, a
verificar» (o «Probablemente no cumple, a verificar»); sin esa conclusión guardada sigue siendo «Evidencia
insuficiente en la oferta». El resultado guardado no cambia: sigue siendo un punto por decidir.
"""

import re

import pytest
from django.urls import reverse

from evaluon.assessment.models import Doubt, Outcome, Step
from evaluon.journey import bloque, memo, opinion, por_hacer
from tests.journey._evidencia import evidencia
from tests.journey.test_opinion_028 import (  # noqa: F401  (fixture y ayudas del mismo caso)
    caso,
    punto,
    ver,
)

pytestmark = pytest.mark.django_db

PC, PN, EI = (por_hacer.RESULTADOS[k] for k in (por_hacer.PC, por_hacer.PN, por_hacer.EI))
CUMPLE = ("La oferta trae los anexos I y II y el pagaré. El contraste no corroboró la conclusión "
          "(parcial): Falta comprobar la firma y que estén todos los anexos.")
NO_CUMPLE = ("La oferta no trae la nómina de subcontratistas pedida. El contraste no corroboró la "
             "conclusión (no): La nómina podría estar en el anexo sin leer.")
TODO = "Qué hacer: abra el original y verifique lo que falta; después confirme o corrija."


def hechos(dijo):
    """`facts` con lo que dijo el modelo de la condición antes de la revisión."""
    return {"condiciones": [{"condicion": "Presentar los anexos", "dato": "", "resultado": "no_consta",
                             "resultado_modelo": dijo, "cita": None}]}


def uno(caso, needle, explicacion, dijo):
    """El punto sin corroborar. T-492: el nombre sale de la evidencia guardada (`inclination`), así que
    la primera lectura que «concluyó» se guarda como un paso de grupo con su cita ubicada."""
    result = punto(caso, needle, Outcome.NO_DETERMINADO, Doubt.SIN_CORROBORAR,
                   explanation=explicacion, facts=hechos(dijo) if dijo else {})
    if dijo:
        Step.objects.create(
            run=result.run, offer=result.offer, requirement=result.requirement, purpose="grupo",
            group_index=0, parsed={"resultado": dijo, "resultado_derivado": dijo,
                                   "citas_ubicadas": [{"documento": 1, "pagina": 1}],
                                   "citas_portal": []})
    return result


def test_req224_los_nombres_son_los_aprobados_y_cada_uno_tiene_su_cuenta():
    """REQ-224: nombres y cuentas propias; no son «Cumple» ni «No cumple»."""
    assert PC == "Probablemente cumple"
    assert PN == "Probablemente no cumple"
    assert {por_hacer.PC, por_hacer.PN} <= set(por_hacer.SIN_DETERMINAR)
    assert por_hacer.cuenta(por_hacer.PC, 3) == "3 probablemente cumplen"
    assert por_hacer.cuenta(por_hacer.PN, 1) == "1 probablemente no cumple"
    assert PC not in (por_hacer.RESULTADOS[por_hacer.OK], por_hacer.RESULTADOS[por_hacer.NO])


def test_req224_la_causa_sale_del_dato_estructurado_no_del_texto(caso):
    """REQ-224, REQ-246: la clasificación sale de la evidencia guardada (`inclination`), no del texto; sin
    ella, aunque el texto diga «cumple», el punto sigue siendo «Evidencia insuficiente»."""
    a = uno(caso, "constancia de inscripción", CUMPLE, "cumple")
    b = uno(caso, "declaración jurada", NO_CUMPLE, "no_cumple")
    c = uno(caso, "garantía de mantenimiento", CUMPLE, "")  # sin conclusión guardada
    d = punto(caso, "validez de la oferta", Outcome.NO_DETERMINADO, Doubt.SIN_CORROBORAR, explanation=CUMPLE,
              facts={"condiciones": [{"condicion": "x", "resultado_modelo": "no_determinado"}]})
    ev = {x.pk: evidencia(x) for x in (a, b, c, d)}
    claves = [por_hacer.cause_of(x, False, ev[x.pk]) for x in (a, b, c, d)]
    assert claves == [por_hacer.PC, por_hacer.PN, por_hacer.EI, por_hacer.EI]
    assert [opinion.name_of(x, evidence=ev[x.pk]) for x in (a, b, c, d)] == [PC, PN, EI, EI]
    assert opinion.first_conclusion(a.facts) == "cumple"


def test_req224_la_frase_del_punto_con_conclusion_cumple(caso):
    """REQ-224: «Probablemente cumple, a verificar.» + lo que encontró la primera lectura + lo que falta
    según la revisión; «Qué hacer: abra el original y verifique lo que falta…». Panel y página."""
    result = uno(caso, "constancia de inscripción", CUMPLE, "cumple")
    bloque_html = ver(
        caso, 20, result,
        f"{PC}. Primera lectura: La oferta trae los anexos I y II y el pagaré. Al revisarla contra el "
        "texto citado: Falta comprobar la firma y que estén todos los anexos.", TODO)
    assert EI not in bloque_html.split('<details class="op-detalle">')[0]


def test_req224_la_frase_del_punto_con_conclusion_no_cumple(caso):
    """REQ-224: lo mismo con «no cumple»."""
    result = uno(caso, "declaración jurada", NO_CUMPLE, "no_cumple")
    ver(caso, 20, result,
        f"{PN}. Primera lectura: La oferta no trae la nómina de subcontratistas pedida. Al revisarla "
        "contra el texto citado: La nómina podría estar en el anexo sin leer.", TODO)


def test_req224_lo_largo_se_corta_con_puntos_suspensivos_y_queda_entero_en_el_detalle(caso):
    """REQ-224: cada parte se recorta a dos oraciones o al límite, con «…»; el texto entero sigue en el
    detalle."""
    largo = ("La oferta menciona el anexo en una cláusula que habla de otra cosa distinta. " * 6).strip()
    result = uno(caso, "constancia de inscripción",
                 f"{largo} El contraste no corroboró la conclusión (no): {largo}", "cumple")
    resumen = opinion.build([result])[result.pk].summary
    assert resumen.situation == 20 and resumen.sentence.count("…") == 2
    assert len(resumen.sentence) < 520


def test_req224_sin_conclusion_guardada_el_punto_sigue_como_evidencia_insuficiente(caso):
    """REQ-224: el camino sin `resultado_modelo` conserva el nombre y la frase de hoy."""
    result = uno(caso, "constancia de inscripción", CUMPLE, "")
    resumen = opinion.build([result])[result.pk].summary
    assert resumen.name == EI and resumen.situation == 11


def _pantallas(caso):
    cuadro = caso.client.get(reverse("expedientes:cuadro", args=[caso.procedure.pk])).content.decode()
    evaluacion = caso.client.get(
        reverse("expedientes:evaluacion", args=[caso.procedure.pk])).content.decode()
    return cuadro, evaluacion


def test_req224_las_pantallas_lo_nombran_y_lo_cuentan_aparte(caso):
    """REQ-224: el Cuadro (celda, filtros, leyenda), el resumen «Resultado por oferta» y la lista
    «Por hacer» muestran los dos nombres y su cuenta propia; la «Evidencia insuficiente» queda con el
    que no tiene conclusión; ningún nombre ni cuenta cae en «Cumple» o «No cumple»."""
    uno(caso, "constancia de inscripción", CUMPLE, "cumple")
    uno(caso, "declaración jurada", NO_CUMPLE, "no_cumple")
    uno(caso, "garantía de mantenimiento", CUMPLE, "")
    cuadro, evaluacion = _pantallas(caso)
    for nombre in (PC, PN, EI):
        assert nombre in cuadro, nombre
    revisar = caso.client.get(reverse("expedientes:cuadro", args=[caso.procedure.pk]) + "?estado=revisar")
    # T-494 (REQ-249): ya no son causas de «Para revisar»; cada uno es un filtro de estado del Cuadro.
    assert "causa=probablemente-cumple" not in revisar.content.decode()
    assert "?estado=prob_cumple" in cuadro and "?estado=prob_no_cumple" in cuadro
    from tests.journey._lista_t442 import mosaicos_de_la_propuesta, texto_de
    # T-442: los mosaicos ya no se dibujan; su texto sale de sus declaraciones, junto con la pantalla.
    texto = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", evaluacion)) + " " + " ".join(
        texto_de(t) for t in mosaicos_de_la_propuesta(caso.user, caso.procedure).values())
    # T-492: son dos estados propios de la cuenta (columna y mosaico), ya no una causa de «Para revisar».
    assert "Probablemente cumple 1 punto" in texto and "Probablemente no cumple 1 punto" in texto, texto
    assert re.search(r"1 con evidencia insuficiente", texto)
    assert re.search(r"Puntos en .*la lectura concluyó que cumple y la revisión no pudo corroborarlo "
                     r"entero; cada uno dice qué falta verificar; los resuelve la Comisión", texto)
    assert re.search(r"Puntos en .*la lectura concluyó que no cumple y la revisión no pudo "
                     r"corroborarlo entero; cada uno dice qué falta verificar; los resuelve la "
                     r"Comisión", texto)
    lista = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", _lista(evaluacion)))
    assert PC in lista and PN in lista


def _lista(html):
    from tests.journey._lista_t442 import seccion_lista
    from tests.journey.test_por_hacer import _detalle
    # T-442: las fichas de los puntos están en la lista de puntos; el desglose, en el detalle «Por hacer».
    return seccion_lista(html) + _detalle(html, "d-pendientes")


def test_req224_no_cuenta_como_cumple_ni_como_no_cumple_y_sigue_por_decidir(caso):
    """REQ-224 (decisión): los totales de «Cumple» y «No cumple» no cambian, y el punto sigue por decidir."""
    page = memo.matrix_page(caso.user, caso.procedure.pk)
    antes = por_hacer.de(page)
    base = (antes.cuantos(por_hacer.OK), antes.cuantos(por_hacer.NO), antes.por_decidir)
    uno(caso, "constancia de inscripción", CUMPLE, "cumple")
    uno(caso, "declaración jurada", NO_CUMPLE, "no_cumple")
    despues = por_hacer.de(memo.matrix_page(caso.user, caso.procedure.pk))
    assert (despues.cuantos(por_hacer.OK), despues.cuantos(por_hacer.NO)) == base[:2]
    assert despues.cuantos(por_hacer.PC) == 1 and despues.cuantos(por_hacer.PN) == 1
    assert despues.cuantos(por_hacer.PC, sin_decidir=True) == 1
    assert despues.cuantos(por_hacer.PN, sin_decidir=True) == 1


def test_req224_no_entra_en_la_confirmacion_en_bloque(caso):
    """REQ-224 (decisión): ningún «probablemente» es confirmable en bloque."""
    uno(caso, "constancia de inscripción", CUMPLE, "cumple")
    uno(caso, "declaración jurada", NO_CUMPLE, "no_cumple")
    page = memo.matrix_page(caso.user, caso.procedure.pk)
    estados = {i.result.pk for items in bloque.confirmables(page).values() for i in items}
    probables = {p.cell.result.pk for p in por_hacer.de(page).puntos
                 if p.estado in (por_hacer.PC, por_hacer.PN)}
    assert len(probables) == 2 and not (estados & probables)
