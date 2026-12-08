"""El texto de la subcláusula a la que remite un requisito (REQ-219; T-429).

Pliego inventado por tramos (P4): una cláusula 7.3 que pone la condición, un requisito que remite a
ella, uno que no remite a nada, referencias inexistentes, ambiguas y sin número, y una circular que
cambia el texto de un tramo.
"""

import hashlib
import itertools

import pytest

from evaluon.second_pass import subclauses
from evaluon.tenders import models as tm
from tests.tenders.conftest import operator_user  # noqa: F401 - fixture de la 003

pytestmark = pytest.mark.django_db

_n = itertools.count(1)
GARANTIA = "7.3. La garantía de cumplimiento será del diez por ciento del monto adjudicado."
VIGENCIA = "7.4. La oferta mantendrá su validez por sesenta días corridos."


def make_document(procedure, user, title, pieces, kind="pliego", issued_on=None):
    """Un documento con una lectura cuyos tramos son `pieces` ([(etiqueta, texto)])."""
    document = tm.Document.objects.create(
        procedure=procedure, kind=kind, title=title, file_name=f"{next(_n)}.pdf",
        file_format="pdf", file_size=10, file_sha256=f"{next(_n):064x}", issued_on=issued_on,
        loaded_by=user)
    canonical = "\n".join(text for _, text in pieces)
    reading = tm.Reading.objects.create(
        document=document, sequence=1, pages={"pages": []}, tables=[], canonical_text=canonical,
        canonical_sha256=hashlib.sha256(canonical.encode()).hexdigest(), items=[],
        tool_versions={}, report={})
    segments, start = [], 0
    for order, (label, text) in enumerate(pieces, start=1):
        segments.append(tm.Segment.objects.create(
            reading=reading, order=order, key=f"s{order}", label=label, path=label,
            segment_type="clausula", items=[], page_start=1, page_end=1, char_start=start,
            char_end=start + len(text), text=text, text_origin="pdf_text"))
        start += len(text) + 1
    return document, segments


@pytest.fixture
def tender(operator_user):
    """Un procedimiento con su pliego (cláusulas 7.3, 7.4, 7.3.1 y 7.30) y una versión de matriz."""
    procedure = tm.Procedure.objects.create(
        number="INV-1/2026", procedure_type="Licitación inventada", subject="Objeto inventado",
        authorization_date="2026-01-10", created_by=operator_user)
    document, segments = make_document(procedure, operator_user, "Pliego inventado", [
        ("7.2.", "7.2. Las ofertas se presentan por el Portal."),
        ("7.3.", GARANTIA),
        ("7.3.1.", "7.3.1. La garantía se constituye con póliza de caución."),
        ("7.30.", "7.30. Otra cláusula que no es la 7.3."),
        ("7.4.", VIGENCIA),
        ("9.1.", "9.1. El oferente presentará la documentación requerida.")])
    version = tm.MatrixVersion.objects.create(procedure=procedure, number=1, created_by=operator_user)
    return type("Tender", (), dict(procedure=procedure, document=document, version=version,
                                   segments={s.label: s for s in segments}, user=operator_user))


def requirement(tender, text, number=1, segment=None):
    segment = segment or tender.segments["9.1."]
    row = tm.Requirement.objects.create(
        version=tender.version, number=number, category="formal", items=[],
        origin=tm.RequirementOrigin.AGREGADO, state=tm.RequirementState.CONFIRMADO)
    tm.RequirementQuote.objects.create(
        requirement=row, order=1, segment=segment, char_start=0, char_end=len(text), text=text)
    return row


def test_un_requisito_que_nombra_otra_subclausula_trae_su_texto(tender):
    """REQ-219: «en los términos de la sub cláusula 7.3» trae el texto de ese tramo y su documento."""
    row = requirement(tender, "Constituir la garantía en los términos de la sub cláusula 7.3 del pliego.")
    result = subclauses.for_requirement(row)
    assert [f.label for f in result.found] == ["7.3."]
    assert result.found[0].text == GARANTIA
    assert result.found[0].document == tender.document
    assert result.notes == []
    assert GARANTIA in result.render() and "Pliego inventado" in result.render()


def test_no_confunde_7_3_con_7_3_1_ni_con_7_30(tender):
    """REQ-219: la etiqueta «7.3» es la del tramo 7.3, no la de 7.3.1 ni la de 7.30."""
    result = subclauses.for_requirement(requirement(tender, "Según la subcláusula 7.3."))
    assert [f.segment for f in result.found] == [tender.segments["7.3."]]


def test_varias_subclausulas_y_la_misma_repetida_una_sola_vez(tender):
    """REQ-219: «subcláusulas 7.3 y 7.4» trae las dos; repetir una no la duplica."""
    row = requirement(tender, "Ver subcláusulas 7.3 y 7.4. Recordar la subcláusula 7.3.")
    assert [f.label for f in subclauses.for_requirement(row).found] == ["7.3.", "7.4."]


@pytest.mark.parametrize("text", [
    "Presentar la documentación requerida.",
    "Según el artículo 7.3 del Decreto 1030/2016.",   # una norma, no una subcláusula del pliego
    "La presente subcláusula rige para todos los oferentes."])
def test_un_requisito_que_no_remite_no_trae_nada(tender, text):
    """REQ-219: sin remisión, no se manda ninguna subcláusula ni se anota nada."""
    result = subclauses.for_requirement(requirement(tender, text))
    assert not result and result.found == [] and result.notes == [] and result.render() == ""


def test_una_referencia_inexistente_no_trae_texto_y_queda_anotada(tender):
    """REQ-219: no se inventa; la nota dice cuál no se encontró."""
    result = subclauses.for_requirement(requirement(tender, "Ver la sub-cláusula 8.8."))
    assert result.found == [] and result.render() == ""
    assert [(n.reference, n.reason) for n in result.notes] == [("8.8", subclauses.NOT_FOUND)]


def test_una_referencia_en_mas_de_un_tramo_no_se_elige_y_queda_anotada(tender):
    """REQ-219: dos documentos con un tramo «7.3.»: no se manda ninguno y se dice por qué."""
    make_document(tender.procedure, tender.user, "Anexo inventado",
                  [("7.3.", "7.3. Texto distinto en el anexo.")], kind="anexo")
    result = subclauses.for_requirement(requirement(tender, "Ver subcláusula 7.3."))
    assert result.found == []
    [note] = result.notes
    assert (note.reference, note.reason) == ("7.3", subclauses.AMBIGUOUS)
    assert "Anexo inventado" in note.detail and "Pliego inventado" in note.detail


def test_una_referencia_sin_numero_no_se_resuelve_y_queda_anotada(tender):
    """REQ-219: «la sub-cláusula anterior» no se adivina por el orden de los tramos."""
    row = requirement(tender, "Cumplir lo dispuesto en la sub-cláusula anterior.",
                      segment=tender.segments["7.4."])
    result = subclauses.for_requirement(row)
    assert result.found == []
    [note] = result.notes
    assert note.reason == subclauses.NO_NUMBER and "anterior" in note.reference


def test_el_texto_vigente_de_una_circular_reemplaza_al_original(tender):
    """REQ-219: si una circular cambió el tramo, va el texto vigente con el original al lado."""
    circular, [new] = make_document(
        tender.procedure, tender.user, "Circular inventada",
        [("1.", "La garantía de cumplimiento será del cinco por ciento.")],
        kind="circular_modificatoria", issued_on="2026-02-01")
    row = requirement(tender, "Ver subcláusula 7.3.")
    other = requirement(tender, "Otro requisito.", number=2)
    tm.RequirementSource.objects.create(
        requirement=other, quote=None, effect="modifica", segment=new, char_start=0,
        char_end=len(new.text), text=new.text, issued_on="2026-02-01",
        original_segment=tender.segments["7.3."], original_char_start=0,
        original_char_end=len(GARANTIA))
    [found] = subclauses.for_requirement(row).found
    assert found.text == new.text and found.original == GARANTIA
    assert "cinco por ciento" in subclauses.for_requirement(row).render()
    assert "Texto original, antes de la circular" in subclauses.for_requirement(row).render()


def test_un_tope_de_largo_recorta_el_texto_agregado(tender):
    """REQ-219: el texto agregado tiene tope; el recorte se marca y lo que no entra se anota."""
    row = requirement(tender, "Ver subcláusulas 7.3 y 7.4.")
    result = subclauses.for_requirement(row, max_chars=20)
    assert len(result.found) == 1 and result.found[0].truncated
    assert len(result.found[0].text) <= 20 and not result.found[0].text.endswith(" ")
    assert [n.reason for n in result.notes] == [subclauses.CAP]
    assert "recortado" in result.render()
