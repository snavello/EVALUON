"""T-477 (feature 031, REQ-228, REQ-205): siete correcciones de texto vistas en el piloto. Datos INVENTADOS (P4)."""

from types import SimpleNamespace

import pytest
from django.template import Context, Template

from evaluon.assessment.models import Doubt, Outcome
from evaluon.assessment.presentation import RULE_PORTAL_ELECTRONIC
from evaluon.journey import cuenta, opinion, opinion_frases, por_hacer
from evaluon.journey.temas import s4_preguntas
from tests.journey.test_opinion_028 import caso, punto, requisito  # noqa: F401 (fixture y ayudas)
from tests.journey.test_opinion_frases_032 import _no_aplica
from tests.journey.test_opinion_028 import PERSONAL, de_oferta

# T-496 (REQ-250): el renglón de un probable dice lo que el sistema ve probable (anexo del plan 034).
DECISION = "Falta su decisión: confirme, corrija o rechace lo que el sistema ve probable."
SIN = "Falta su decisión: el sistema no propone un resultado para este punto."
CON = "Falta su decisión: confirmar, corregir o rechazar la propuesta."


def _pie(estado, causa, **extra):
    """El pie «Decisión de la Comisión» de la tarjeta de un punto por decidir, con la plantilla real."""
    ficha = s4_preguntas.Ficha(
        anchor="p-1", offer=SimpleNamespace(number=1, bidder="Oferente S. A."),
        requirement=SimpleNamespace(number=2), result=SimpleNamespace(outcome="no_determinado"),
        icon="nodet", name="Estado", por_decidir=True, estado=estado, causa=causa, **extra)
    ficha.opinion = None
    plantilla = Template("{% for f in fichas %}{% include 'journey/_ph_ficha.html' %}{% endfor %}")
    html = plantilla.render(Context({"fichas": [ficha], "t": {"pid": 1, "scopes": [], "default_scope": ""}}))
    return html.split("Decisión de la Comisión", 1)[1].split("</footer>")[0]


# --- 1 · «Probablemente cumple / no cumple»: lo que falta decidir ----------------------------------------


@pytest.mark.parametrize("causa", [por_hacer.PC, por_hacer.PN])
def test_req228_un_punto_probable_pide_confirmar_corregir_o_rechazar_la_conclusion(causa):
    """REQ-228: «Probablemente cumple / no cumple, a verificar» no dice que el sistema no propone nada."""
    pie = _pie(cuenta.REVISAR, causa)
    assert DECISION in pie and SIN not in pie and CON not in pie


def test_req228_las_demas_tarjetas_siguen_como_hoy():
    """REQ-228: sin propuesta, la frase de siempre; con propuesta, la de siempre."""
    assert SIN in _pie(cuenta.REVISAR, por_hacer.NE) and DECISION not in _pie(cuenta.REVISAR, por_hacer.NE)
    assert CON in _pie(cuenta.CUMPLE, "") and DECISION not in _pie(cuenta.CUMPLE, "")


# --- 2 · Requisitos condicionales ---------------------------------------------------------------------


def test_req205_la_condicion_va_siempre_entre_comillas_angulares():
    """REQ-205: un recorte del pliego que no forma oración no deja una frase rota."""
    recorte = "de aquellos oferentes que acrediten la condición MiPyME"
    assert opinion_frases._inline_condition(recorte) == f"se da la condición «{recorte}»"
    assert opinion_frases._inline_condition("el oferente subcontrata") == \
        "se da la condición «el oferente subcontrata»"


def test_req205_la_frase_de_no_aplica_incrusta_el_recorte_entre_comillas(caso):  # noqa: F811
    """REQ-205: «Este punto rige solo si se da la condición «…», y esta oferta dice que no.»"""
    recorte = "de aquellos oferentes que acrediten la condición MiPyME"
    result = _no_aplica(caso, recorte, [de_oferta("oferta.pdf", 1, PERSONAL)], None)
    frase = opinion.build([result])[result.pk].summary.sentence
    assert frase == (f"Este punto rige solo si se da la condición «{recorte}», y esta oferta "
                     "dice que no.")


# --- 3 · Evidencia del Portal del requisito de presentación -------------------------------------------


def test_req205_el_dato_del_portal_sale_sin_la_direccion_ni_la_segunda_fecha():
    """REQ-205: la cita guardada trae «(enlace …, consultado el …)»; en pantalla no, y el texto guardado no
    se toca. La fecha de la página y su enlace los dice el pie de la fuente."""
    guardado = ("Requisitos de participación del Portal: el requisito 1 de la sección «administrativos» "
                "(Constancia): documentación electrónica "
                "(enlace https://portal.example/ver?qs=abc123, consultado el 08/12/2026)")
    cita = SimpleNamespace(portal_item_id=1, label="Requisitos de participación", portal_item=None,
                           text=guardado)
    grupo = opinion.portal_groups([cita])[0]
    assert grupo.head == ["Requisitos de participación del Portal: el requisito 1 de la sección "
                          "«administrativos» (Constancia): documentación electrónica"]
    assert "qs=" not in grupo.head[0] and "consultado" not in grupo.head[0]
    assert "enlace https://portal.example" in cita.text


def test_req205_la_fecha_guardada_difiere_por_la_zona_horaria():
    """REQ-205: causa de las dos fechas: el texto guardado da la fecha en UTC y el pie la da en hora local."""
    from datetime import datetime, timezone

    from django.template.defaultfilters import date
    from django.utils import timezone as tz

    consultada = datetime(2026, 12, 8, 2, 20, tzinfo=timezone.utc)
    assert f"{consultada:%d/%m/%Y}" == "08/12/2026"
    assert date(tz.localtime(consultada), "d/m/Y H:i") == "07/12/2026 23:20"


# --- 4 · Cumple por el dato del Portal ----------------------------------------------------------------


def test_req205_cumple_por_el_portal_no_dice_que_no_se_encontro_en_los_archivos(caso):  # noqa: F811
    """REQ-205: la línea de «De la oferta» de una tarjeta «Cumple» por la regla del Portal."""
    result = punto(caso, "garantía de mantenimiento", Outcome.CUMPLE, explanation="Inventado.",
                   facts={"regla": RULE_PORTAL_ELECTRONIC, "requisitos_portal": [
                       {"seccion": "tecnicos", "numero": 1, "forma": "documentacion_electronica"}]})
    vista = opinion.build([result])[result.pk]
    assert vista.portal_decided
    assert vista.read_line == ("Este punto se decide con el dato del Portal; no depende de los archivos "
                               "de la oferta.")
    assert not vista.read_exact


def test_req205_otro_cumple_conserva_su_linea(caso):  # noqa: F811
    """REQ-205: un «Cumple» que no es de la regla del Portal no cambia."""
    result = punto(caso, "garantía de mantenimiento", Outcome.CUMPLE, explanation="Inventado.")
    assert not opinion.build([result])[result.pk].portal_decided


# --- 6 · Montos sueltos --------------------------------------------------------------------------------


def test_req205_un_monto_suelto_de_la_pregunta_sale_con_formato_local(caso):  # noqa: F811
    """REQ-205: el título de la pregunta a la Comisión no pasa por `say`: el resumen lo formatea."""
    result = punto(caso, "garantía de mantenimiento", Outcome.NO_DETERMINADO, Doubt.SIN_DATO,
                   explanation="La oferta informa 100900600.00 ARS como total y no consta el resto.")
    vista = opinion.build([result])[result.pk]
    vista.questions = [SimpleNamespace(title="¿Es 100900600.00 ARS el total ofertado?", done=False)]
    resumen = vista.summary
    visible = " ".join([resumen.sentence, resumen.note, resumen.todo])
    assert "100.900.600,00 ARS" in visible and "100900600.00" not in visible


def test_req205_un_monto_entre_comillas_no_se_toca():
    """REQ-205: lo que va entre «» es literal."""
    assert opinion.local_format("La oferta dice «100900600.00 ARS» y pide 100900600.00 ARS") == \
        "La oferta dice «100900600.00 ARS» y pide 100.900.600,00 ARS"


# --- 7 · Alias de documento suelto -------------------------------------------------------------------


def test_req205_un_alias_suelto_se_dice_con_el_nombre_del_archivo():
    """REQ-205: «el texto del D1» sale «el texto del archivo «oferta.pdf»»; una cita no se toca."""
    titulos = {1: "oferta.pdf", 2: "poliza.pdf"}
    assert opinion.name_files("No consta en el texto del D1.", titulos) == \
        "No consta en el texto del archivo «oferta.pdf»."
    assert opinion.name_files("Lo dicen los D1 y D2.", titulos) == \
        "Lo dicen los archivos «oferta.pdf» y «poliza.pdf»."
    assert opinion.name_files("La oferta dice «el texto del D1» y la sigla DN3 y D12 mg.", titulos) == \
        "La oferta dice «el texto del D1» y la sigla DN3 y D12 mg."


# --- La cuenta única no cambia ----------------------------------------------------------------------


def test_req231_los_siete_estados_de_la_cuenta_no_cambian():
    """REQ-231, REQ-249: claves y nombres fijos de la cuenta única."""
    assert cuenta.ESTADOS == (cuenta.CUMPLE, cuenta.PROB_CUMPLE, cuenta.NO_CUMPLE, cuenta.PROB_NO_CUMPLE,
                              cuenta.NO_APLICA, cuenta.REVISAR, cuenta.ESPERA)
    assert [cuenta.NOMBRES[e] for e in cuenta.ESTADOS] == [
        "Cumple", "Probablemente cumple", "No cumple", "Probablemente no cumple", "No aplica",
        "Para revisar", "Espera un documento"]
