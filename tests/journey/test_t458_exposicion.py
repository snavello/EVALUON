"""T-458 (feature 031, REQ-226, REQ-228, REQ-229, REQ-231, REQ-232): seis ajustes de presentación que salieron de
revisar las pantallas como usuario. Procedimiento y textos INVENTADOS (P4)."""

import re
from pathlib import Path

import pytest
from django.urls import reverse

from evaluon.journey import opinion
from evaluon.journey.temas import s3_anexos
from tests.journey.proceso.test_portada import entrar
from tests.journey.test_por_hacer import caso  # noqa: F401 - procedimiento inventado

RAIZ = Path(__file__).resolve().parents[2] / "evaluon"


def texto(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


# --- 1 · Un solo nombre: «Confirmar en conjunto» ---------------------------------------------------------


def test_req226_la_accion_se_llama_igual_en_todo_lo_visible():
    """REQ-226: ninguna plantilla ni texto de pantalla dice «en bloque»; la acción es «Confirmar en conjunto»."""
    visibles = [p for p in (RAIZ / "templates").rglob("*.html")] + [RAIZ / "journey" / "opinion_frases.py"]
    for ruta in visibles:
        sin_comentarios = re.sub(r"\{% comment %\}.*?\{% endcomment %\}", "",
                                 ruta.read_text(encoding="utf-8"), flags=re.S)
        assert "en bloque" not in sin_comentarios.lower(), ruta.name
    assert "Confirmar en conjunto" in (RAIZ / "templates/journey/bloque.html").read_text(encoding="utf-8")
    assert "Confirmar en conjunto" in (RAIZ / "templates/journey/cuadro.html").read_text(encoding="utf-8")
    assert "Confirmar en conjunto" in (RAIZ / "templates/journey/_resumen_evaluador.html").read_text(encoding="utf-8")


# --- 2 · La hoja de compliance: los otros requisitos externos ----------------------------------------------


@pytest.mark.parametrize("total, split, esperado", [
    (3, (2, 1, 0), "Otros 3 requisitos externos no esperan la hoja: 2 ya tienen propuesta del sistema y 1 está para revisar."),
    (1, (1, 0, 0), "Otro requisito externo no espera la hoja: 1 ya tiene propuesta del sistema."),
    (1, (0, 1, 0), "Otro requisito externo no espera la hoja: 1 está para revisar."),
    (4, (0, 4, 0), "Otros 4 requisitos externos no esperan la hoja: 4 están para revisar."),
    (5, (2, 2, 1), "Otros 5 requisitos externos no esperan la hoja: 2 ya tienen propuesta del sistema, 2 están para revisar y 1 espera otro documento."),
    (2, (), "Otros 2 requisitos externos no esperan la hoja."),
    (0, (), ""),
])
def test_req231_la_frase_de_los_otros_dice_la_verdad(total, split, esperado):
    """REQ-231: omite la parte en cero, singular y plural correctos; nunca llama «propuesta» a un punto «Para revisar»."""
    assert s3_anexos.others_text(total, split) == esperado


def test_req231_el_detalle_de_la_oferta_muestra_la_frase_nueva():
    """REQ-231: el bloque de la oferta sin hoja usa la frase con el desglose y no la vieja."""
    from django.template.loader import render_to_string
    from types import SimpleNamespace

    oferta = SimpleNamespace(number=1, pk=1)
    bloque = s3_anexos.OfferBlock(offer=oferta, externals=(4, 5), externals_other=3, externals_split=(1, 2, 0))
    html = texto(render_to_string("journey/temas/_s3_anexos_oferta.html", {"b": bloque, "t": {"pid": 1}}))
    assert "2 puntos esperan esta hoja (requisito 4, requisito 5)" in html
    assert ("Otros 3 requisitos externos no esperan la hoja: 1 ya tiene propuesta del sistema y 2 están para "
            "revisar.") in html
    assert "ya tienen propuesta." not in html


# --- 3 · «Pliego y matriz»: cada opción dice lo que abre ----------------------------------------------------


def test_req229_cada_opcion_de_los_desplegables_abre_la_cantidad_que_dice(client, caso):  # noqa: F811
    """REQ-229: con el tipo elegido, «Todas» y cada opción de Clase y de Tipo dicen lo que abren con los demás filtros."""
    base = reverse("expedientes:pliego", args=[caso.procedure.pk])
    entrar(client, caso.user)
    html = client.get(base + "?tipo=tecnico").content.decode()

    def opciones(nombre):
        bloque = re.search(rf'<select id="f-{nombre}".*?</select>', html, re.S).group(0)
        return re.findall(r'<option value="([^"]*)"[^>]*>[^<]*\((\d+)\)</option>', bloque)

    clases, tipos = opciones("clase"), opciones("tipo")
    assert clases and tipos
    for param, valores in (("clase", clases), ("tipo", tipos)):
        for valor, cantidad in valores:
            query = {"tipo": "tecnico", param: valor}
            abierto = client.get(base, query).content.decode()
            mostradas = int(re.search(r"Se muestran (\d+) de", abierto).group(1))
            assert mostradas == int(cantidad), (param, valor)
    assert int(dict(clases)[""]) == len(caso.tecnicas)


# --- 4 · La ayuda de la lista de puntos ----------------------------------------------------------------------


def test_req228_la_ayuda_de_la_lista_describe_el_orden_real_de_la_tarjeta():
    """REQ-228: la tarjeta pone primero lo que pide el pliego y debajo la opinión del sistema."""
    lista = (RAIZ / "templates/journey/_lista_puntos.html").read_text(encoding="utf-8")
    assert "Primero, qué opina el sistema" not in lista
    assert "Primero, qué pide el pliego; debajo, qué opina el sistema" in lista
    ficha = (RAIZ / "templates/journey/_ph_ficha.html").read_text(encoding="utf-8")
    assert ficha.index('include "journey/_pliego_pide.html"') < ficha.index('include "journey/_opinion.html"')


# --- 5 · Formato local de los números sueltos ---------------------------------------------------------------


@pytest.mark.parametrize("original, esperado", [
    ("El Portal informa 5045030.00", "El Portal informa 5.045.030,00"),
    ("La oferta cotiza 7390.0000 por unidad.", "La oferta cotiza 7.390,00 por unidad."),
    ("Total de 1250000.50 pesos", "Total de 1.250.000,50 pesos"),
    ("Importe 120000.25 y 3500.75", "Importe $ 120.000,25 y 3.500,75"),
    ("Dice «5045030.00» y el Portal 8100.10", "Dice «5045030.00» y el Portal 8.100,10"),
])
def test_req205_un_numero_suelto_con_decimales_sale_en_formato_local(original, esperado):
    """REQ-205: un número con punto decimal y al menos 4 dígitos enteros, fuera de las citas, sale en formato local."""
    assert opinion.local_format(original) == esperado


@pytest.mark.parametrize("intacto", [
    "Dice «el monto es 5045030.00 pesos» textualmente.",
    "Según el punto 7.5.1 y el 11.7 del pliego.",
    "Artículo 12.3.4 y cláusula 9.10",
    "Venció el 09/12/2026 y abrió el 02/11/2026.",
    "Procedimiento 13-0004-LPU22 y expediente 2022-0045.",
    "CUIT 30-71234567-8 del oferente.",
    "Un descuento de 12,50% y otro de 12345.50%.",
    "Ya figura 5.045.030,00 pesos.",
    "Versión 1234.56.7 del anexo.",
    "Son 150 unidades y 99.5 de puntaje.",
])
def test_req205_los_numeros_que_no_son_montos_no_se_tocan(intacto):
    """REQ-205: citas, fechas, números de punto o de procedimiento, CUIT y porcentajes quedan como están."""
    assert opinion.local_format(intacto) == intacto


# --- 6 · La leyenda y la barra usan el mismo color por estado -----------------------------------------------


def test_req228_la_leyenda_y_la_barra_usan_el_mismo_color_de_cada_estado():
    """REQ-228: el cuadradito de la leyenda y el tramo de la barra toman la misma variable de color por estado."""
    css = (RAIZ / "static/journey/resumen_evaluador.css").read_text(encoding="utf-8")
    for estado in ("cumple", "no_cumple", "no_aplica", "revisar", "espera"):
        regla = re.search(rf"\.rv-b-{estado}, \.rv-ley \.rv-e-{estado}::before \{{ background: (var\(--[\w-]+\)); \}}", css)
        assert regla, estado
        assert re.search(rf"--rv-f-{estado}: var\(--[\w-]+\)", css), estado
