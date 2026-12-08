"""Verificación de T-429 (REQ-219): formas de remisión y bordes de la ubicación del tramo.

Pliego inventado (P4). Los casos que muestran un defecto van como xfail estricto con el código del
hallazgo.
"""

import pytest

from evaluon.second_pass import subclauses
from evaluon.tenders import models as tm
# Los fixtures y ayudas del test del desarrollador.
from tests.second_pass.test_subclauses import (  # noqa: F401
    GARANTIA, make_document, requirement, tender)
from tests.tenders.conftest import operator_user  # noqa: F401

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("text", [
    "Ver la sub cláusula 7.3 del pliego.",
    "Ver la sub-cláusula 7.3 del pliego.",
    "Ver la subcláusula 7.3 del pliego.",
    "Ver la Subcláusula 7.3 del pliego.",
    "Ver la sub cláusula N° 7.3 del pliego.",
    "Ver la subclausula 7.3 del pliego.",
])
def test_formas_de_subclausula_que_se_detectan(text):
    """REQ-219: las formas con la palabra «subcláusula» y un número se detectan."""
    assert subclauses.references(text)[0] == ["7.3"]


def test_subclausulas_en_plural_con_dos_numeros():
    """REQ-219: «Subcláusulas 7.3 y 7.4» detecta las dos."""
    assert subclauses.references("Subcláusulas 7.3 y 7.4")[0] == ["7.3", "7.4"]


@pytest.mark.parametrize("text", [
    "Según la cláusula 7.3 del pliego.",
    "Según el punto 7.3 del pliego.",
    "Según el numeral 7.3 del pliego.",
    "Según el apartado 7.3 del pliego.",
    "Según el inciso b) de la cláusula 12 del pliego.",
])
def test_otras_formas_de_remitir_a_una_parte_del_pliego(text):
    """REQ-219: «otra parte del pliego» incluye cláusula, punto, numeral y apartado."""
    assert subclauses.references(text)[0] != []


@pytest.mark.parametrize("text", [
    "Según el artículo 7.3 del Decreto 1023/01.",
    "Según el artículo 5 de la Disposición N° 2/2023.",
    "Según el punto 8 del Anexo I de la Disposición N° 2/2023.",
    "La presente subcláusula rige para todos.",
])
def test_no_confunde_una_norma_externa_ni_la_propia_subclausula(text):
    """REQ-219: una norma externa o «la presente subcláusula» no es una remisión a un tramo."""
    assert subclauses.references(text) == ([], [])


def test_sub_clausula_anterior_queda_sin_numero():
    """REQ-219: «sub-cláusula anterior» no trae número y queda anotada."""
    labels, relative = subclauses.references("Lo dispuesto en la sub-cláusula anterior.")
    assert labels == [] and len(relative) == 1


def test_etiqueta_sin_punto_final_o_con_espacios(tender):
    """REQ-219: una etiqueta «7.3» (sin punto) o « 7.3. » (con espacios) se encuentra igual."""
    d1, _ = make_document(tender.procedure, tender.user, "Anexo B",
                          [("  7.5  ", "7.5 Texto con espacios.")], kind="anexo")
    d2, _ = make_document(tender.procedure, tender.user, "Anexo C",
                          [("7.6", "7.6 Texto sin punto.")], kind="anexo")
    result = subclauses.for_requirement(requirement(tender, "Ver subcláusulas 7.5 y 7.6."))
    assert sorted(f.document.title for f in result.found) == ["Anexo B", "Anexo C"]
    assert result.notes == []


def test_un_requisito_sin_citas_no_trae_nada(tender):
    """REQ-219: un requisito sin ninguna cita no rompe y no trae nada."""
    row = tm.Requirement.objects.create(
        version=tender.version, number=7, category="tecnico", items=[],
        origin=tm.RequirementOrigin.AGREGADO, state=tm.RequirementState.CONFIRMADO)
    result = subclauses.for_requirement(row)
    assert not result and result.notes == [] and result.render() == ""


def test_no_trae_texto_de_otro_procedimiento_ni_de_circulares_ni_de_dictamenes(tender):
    """REQ-219: un tramo «7.3.» de otra licitación, de una circular o de una respuesta a consulta
    no cuenta: el tramo del pliego sigue siendo el único."""
    other = tm.Procedure.objects.create(
        number="INV-2/2026", procedure_type="Otra", subject="Otro",
        authorization_date="2026-01-10", created_by=tender.user)
    make_document(other, tender.user, "Pliego ajeno", [("7.3.", "7.3. TEXTO AJENO")])
    make_document(tender.procedure, tender.user, "Circular", [("7.3.", "7.3. TEXTO CIRCULAR")],
                  kind="circular_aclaratoria", issued_on="2026-02-01")
    make_document(tender.procedure, tender.user, "Respuesta", [("7.3.", "7.3. TEXTO RESPUESTA")],
                  kind="respuesta_consulta", issued_on="2026-02-01")
    result = subclauses.for_requirement(requirement(tender, "Ver subcláusula 7.3."))
    assert [f.text for f in result.found] == [GARANTIA] and result.notes == []
    assert "AJENO" not in result.render() and "CIRCULAR" not in result.render()


def test_usa_la_ultima_lectura_de_un_documento_no_cargado_en_las_citas(tender):
    """REQ-219: de un documento con dos lecturas, el tramo sale de la última."""
    document, _ = make_document(tender.procedure, tender.user, "Anexo D", [("8.1.", "8.1. Viejo")],
                                kind="anexo")
    reading = tm.Reading.objects.create(
        document=document, sequence=2, pages={"pages": []}, tables=[], canonical_text="8.1. Nuevo",
        canonical_sha256="0" * 64, items=[], tool_versions={}, report={})
    tm.Segment.objects.create(
        reading=reading, order=1, key="s1", label="8.1.", path="8.1.", segment_type="clausula",
        items=[], page_start=1, page_end=1, char_start=0, char_end=10, text="8.1. Nuevo",
        text_origin="pdf_text")
    result = subclauses.for_requirement(requirement(tender, "Ver subcláusula 8.1."))
    assert [f.text for f in result.found] == ["8.1. Nuevo"] and result.notes == []


def test_un_tramo_muy_largo_se_corta_en_el_tope_y_lo_dice(tender):
    """REQ-219: un tramo de 9000 caracteres se corta a 6000 (tope por omisión) y se marca."""
    big = "7.9. " + "palabra " * 1200
    make_document(tender.procedure, tender.user, "Anexo E", [("7.9.", big)], kind="anexo")
    [found] = subclauses.for_requirement(requirement(tender, "Ver subcláusula 7.9.")).found
    assert 5990 < len(found.text) <= 6000 and found.truncated
    assert found.text.endswith("palabra")  # no parte una palabra
    assert "[Texto recortado por largo]" in subclauses.for_requirement(
        requirement(tender, "Ver subcláusula 7.9.", number=2)).render()


def test_el_texto_original_tambien_respeta_el_tope(tender):
    """REQ-219: con una circular, el original que va al lado también cuenta para el tope."""
    big = "7.9. " + "y" * 20000
    _, [seg] = make_document(tender.procedure, tender.user, "Anexo F", [("7.9.", big)], kind="anexo")
    circular, [new] = make_document(tender.procedure, tender.user, "Circular", [("1.", "Texto corto.")],
                                    kind="circular_modificatoria", issued_on="2026-02-01")
    other = requirement(tender, "Otro.", number=3)
    tm.RequirementSource.objects.create(
        requirement=other, quote=None, effect="modifica", segment=new, char_start=0,
        char_end=len(new.text), text=new.text, issued_on="2026-02-01", original_segment=seg,
        original_char_start=0, original_char_end=len(big))
    row = requirement(tender, "Ver subcláusula 7.9.", number=4)
    rendered = subclauses.for_requirement(row).render()
    assert len(rendered) < 7000


def test_el_original_cortado_se_marca_y_no_parte_una_palabra(tender):
    """REQ-219: el tope cuenta el original; lo que se corta termina en una palabra entera."""
    big = "7.9. " + "texto " * 5000
    _, [seg] = make_document(tender.procedure, tender.user, "Anexo G", [("7.9.", big)], kind="anexo")
    _, [new] = make_document(tender.procedure, tender.user, "Circular 2", [("1.", "Texto corto.")],
                             kind="circular_modificatoria", issued_on="2026-02-01")
    tm.RequirementSource.objects.create(
        requirement=requirement(tender, "Otro.", number=5), quote=None, effect="modifica",
        segment=new, char_start=0, char_end=12, text=new.text, issued_on="2026-02-01",
        original_segment=seg, original_char_start=0, original_char_end=len(big))
    [found] = subclauses.for_requirement(requirement(tender, "Ver subcláusula 7.9.", number=6)).found
    assert found.truncated and found.original.endswith("texto") and len(found.original) <= 6000
    assert "[Texto recortado por largo]" in subclauses.for_requirement(
        requirement(tender, "Ver subcláusula 7.9.", number=7)).render()


@pytest.mark.parametrize("text", [
    "Según la cláusula 7.3 del Decreto 1030/2016.",
    "Según el punto 7.3 de la Disposición N° 2/2023.",
    "Según el apartado 7.3 del Anexo I de la Resolución 5/2020.",
    "Según el numeral 7.3, de la Ley 13.064.",
])
def test_una_norma_externa_no_es_una_remision_al_pliego(text):
    """REQ-219: «punto 7.3 de la Disposición…» no es una parte del pliego."""
    assert subclauses.references(text) == ([], [])


def test_un_requisito_no_se_trae_a_si_mismo_y_un_numero_inexistente_se_anota(tender):
    """REQ-219: «el presente punto 7.2» en un requisito citado en 7.2 no trae nada; «punto 8.8»
    deja la nota `no_encontrada`."""
    own = subclauses.for_requirement(requirement(
        tender, "Lo exigido en el presente punto 7.2.", segment=tender.segments["7.2."]))
    assert not own and own.notes == []
    missing = subclauses.for_requirement(requirement(tender, "Ver el punto 8.8.", number=2))
    assert missing.found == [] and [n.reason for n in missing.notes] == [subclauses.NOT_FOUND]


@pytest.mark.parametrize("text, esperado", [
    ("Según el punto 8 del Anexo I de la Disposición N° 2/2023.", []),
    ("Según la cláusula 5 de la Resolución 11/2017.", []),
    ("Según el punto 3, de la Ley 27.437.", []),
    ("Según el artículo 7.3 del pliego.", []),
    ("Según el punto 7.3 del presente pliego.", ["7.3"]),
    ("Según la cláusula 12 del Anexo I del pliego.", ["12"]),
    ("Según el apartado 7.3 de la Disposición N° 2/2023 y la subcláusula 7.4.", ["7.4"]),
])
def test_segunda_ronda_normas_externas_y_pliego(text, esperado):
    """REQ-219 (segunda ronda): norma externa descartada, pliego detectado, «artículo» no."""
    assert subclauses.references(text)[0] == esperado


def test_autorremision_no_esconde_una_remision_real(tender):
    """REQ-219: el requisito citado en 7.2 que dice «punto 7.2» y «subcláusula 7.3» trae solo 7.3."""
    row = requirement(tender, "Lo exigido en el punto 7.2 y en la subcláusula 7.3.",
                      segment=tender.segments["7.2."])
    result = subclauses.for_requirement(row)
    assert [f.label for f in result.found] == ["7.3."] and result.notes == []


def test_una_subclausula_que_no_entra_se_anota_con_tope(tender):
    """REQ-219: con poco lugar tras la primera, la segunda no se manda en pedazo y queda `tope`."""
    big = "7.9. " + "palabra " * 100
    make_document(tender.procedure, tender.user, "Anexo H", [("7.9.", big), ("7.8.", "7.8. " + "z " * 200)],
                  kind="anexo")
    result = subclauses.for_requirement(requirement(tender, "Ver subcláusulas 7.9 y 7.8."), max_chars=len(big) + 10)
    assert [f.label for f in result.found] == ["7.9."]
    assert [(n.reference, n.reason) for n in result.notes] == [("7.8", subclauses.CAP)]
