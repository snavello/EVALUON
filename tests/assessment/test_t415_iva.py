"""T-415, ajuste A3: el criterio de la Comisión sobre el IVA cuando la oferta nombra el impuesto (REQ-214, REQ-103;
decisión del 2026-10-12 «Precio del Portal = final con IVA»; ADR-0094; spec 028). Textos inventados (P4); sin modelo.

Dos capas: una forma FUERTE en la oferta (`criteria.strong_price_talk`) deja todo como antes; con una mención sin
ninguna forma fuerte, la parte que nombra el impuesto es una parte impuesta con forma propia (`iva_portal`) que la
revisión dirigida puede frenar; sin ninguna mención, el criterio rige como siempre.
"""

from decimal import Decimal
from types import SimpleNamespace

import pytest

from evaluon.assessment import absence, combine, criteria, imposed, rules
from tests.assessment.test_comite_t257 import VAT, condition, pair_with
from tests.assessment.test_ordering import portal  # noqa: F401 - `portal` es fixture
from tests.assessment.test_portal_facts import located, portal_data

pytestmark = pytest.mark.django_db

IVA_PART = "Las cotizaciones deberán incluir IVA"
PESOS = "Las cotizaciones se deberán realizar en pesos argentinos"
WEAK = "Condición frente al IVA: Responsable Inscripto. Las notas se emiten en pesos."


def ctx_with(offer, *pages):
    documents = [SimpleNamespace(document=SimpleNamespace(title=f"doc{n}.pdf"), pages=[{"text": text}])
                 for n, text in enumerate(pages or ("Cotizamos todos los renglones.",), start=1)]
    return SimpleNamespace(offer=offer, offer_text=SimpleNamespace(documents=documents))


def talk_pair(*texts):
    return SimpleNamespace(combined=combine.Combined(outcome="no_determinado", doubt="sin_dato"), groups=[],
                           conditions={})


# --- Las formas fuertes y las débiles ---------------------------------------------------------------------


@pytest.mark.parametrize("text", [
    "Los precios son más IVA.",
    "Los precios + IVA",
    "Precios sin IVA",
    "Los precios no incluyen IVA",
    "Los precios no incluyen impuestos",
    "El IVA no incluido en el precio",
    "Precios netos de IVA",
    "Valores netos",
    "Los precios excluyen el IVA",
    "Se adicionará el IVA correspondiente",
    "A los precios se les sumará el impuesto",
    "Los precios se ajustarán por inflación",
    "Precios sujetos a redeterminación",
    "IVA aparte",
    "I.V.A. no incluido",
    "Los precios no incluyen\nIVA",
    "Condición frente al IVA: Responsable Inscripto.\nPrecios sin cargo de entrega más impuestos",
])
def test_a3_a_strong_form_always_stops_the_criterion(text):
    """REQ-103 (A3, P3): una forma fuerte (impuesto aparte, precio neto, ajuste, cifra del impuesto) frena el
    criterio y la parte del IVA, como antes de T-415."""
    assert criteria.price_talk(talk_pair(), SimpleNamespace(offer_text=SimpleNamespace(documents=[
        SimpleNamespace(pages=[{"text": text}])])))
    assert criteria.strong_price_talk(talk_pair(), SimpleNamespace(offer_text=SimpleNamespace(documents=[
        SimpleNamespace(pages=[{"text": text}])]))), text


@pytest.mark.parametrize("text", [
    "Condición frente al IVA: Responsable Inscripto",
    "Responsable Inscripto en el Impuesto al Valor Agregado",
    "Inscripta en IVA desde el año de su constitución",
    "Constancia de inscripción: IVA Responsable Inscripto",
])
def test_a3_a_mention_without_a_strong_form_is_weak(text):
    """REQ-103 (A3): la mención del impuesto por otra cosa (la condición del oferente frente al IVA) es débil: la
    oferta nombra el impuesto (`price_talk`) y no hay forma fuerte."""
    ctx = SimpleNamespace(offer_text=SimpleNamespace(documents=[SimpleNamespace(pages=[{"text": text}])]))
    assert criteria.price_talk(talk_pair(), ctx) and not criteria.strong_price_talk(talk_pair(), ctx), text


def test_a3_no_mention_is_no_talk():
    """REQ-103 (A3): sin ninguna mención, ni mención ni forma fuerte."""
    ctx = SimpleNamespace(offer_text=SimpleNamespace(documents=[
        SimpleNamespace(pages=[{"text": "Cotizamos los renglones 1 a 6 en pesos."}])]))
    assert not criteria.price_talk(talk_pair(), ctx) and not criteria.strong_price_talk(talk_pair(), ctx)


# --- La regla del Portal marca la parte y las partes impuestas la resuelven ----------------------------------


def total_pair(*, iva_record=None, extra=None, text=VAT):
    records = [condition(PESOS, "cumple", "ARS"), iva_record or condition(IVA_PART, "no_consta")]
    if extra:
        records.append(extra)
    combined = combine.Combined(outcome="no_determinado", doubt="sin_dato", question="¿IVA?", exigence="condicion")
    return pair_with(text, combined, records, absence_verdict=None)


def applied(offer, pair, *pages):
    ctx = ctx_with(offer, *pages)
    pair.rule = rules.apply(pair, ctx)
    pair.imposed = None
    return ctx


def reviewed(pair, ctx, contradicts="no"):
    verdict = imposed.Verdict()
    for text, form in imposed.candidate(pair, ctx):
        part = imposed.Part(text, form)
        part.review = absence.Review(contradicts=contradicts, quotes=[], wrote=0, documents=["doc1.pdf"])
        verdict.parts.append(part)
    pair.imposed = verdict
    return verdict


def test_a3_with_a_weak_mention_the_tax_part_becomes_an_imposed_part_and_the_point_is_met(offer, portal):
    """REQ-214, REQ-103 (A3): el Portal informa el total; la oferta nombra el IVA por la condición del oferente;
    el criterio no cubre la parte directo (`portal_cubre_parte`), la parte pasa a la revisión dirigida y, sin
    hallazgos, el punto sale «Cumple» con los dos criterios y la explicación diciendo las dos cosas."""
    portal_data(portal, offer)
    pair = total_pair()
    ctx = applied(offer, pair, WEAK)
    assert pair.rule == "portal_cubre_parte" and pair.combined.outcome == "no_determinado"
    assert pair.combined.facts["condiciones"][1]["forma_impuesta"] == "iva_portal"
    assert "cubierta_por" not in pair.combined.facts["condiciones"][1]
    assert imposed.candidate(pair, ctx) == [(IVA_PART, "iva_portal")]
    reviewed(pair, ctx)
    result = imposed.rule(pair, ctx)
    assert result.outcome == "cumple" and result.facts["regla"] == imposed.RULE
    assert [c["nombre"] for c in result.facts["criterios"]] == ["iva_precio_final_portal",
                                                                "parte_impuesta_verificada"]
    assert "precio final con IVA incluido" in result.explanation and "no dice otra cosa" in result.explanation
    assert result.facts["impuestas"][0]["forma"] == "iva_portal"
    assert combine.cell_problem("cumple", facts=result.facts, explanation=result.explanation) == ""
    assert result.portal  # la cita del Portal sigue


@pytest.mark.parametrize("page", [
    "Los precios no incluyen IVA.",
    "Precios más IVA.",
    "Los precios se ajustarán por inflación. Condición frente al IVA: Responsable Inscripto.",
    "Los precios son netos. Responsable Inscripto en IVA.",
    "Condición frente al IVA: Responsable Inscripto. Precios sujetos a redeterminación.",
])
def test_a3_a_strong_form_leaves_everything_as_before(offer, portal, page):
    """REQ-214, REQ-103 (A3, P3): con una forma fuerte en los documentos la parte no se marca, no es candidata y el
    punto sigue en `portal_cubre_parte` (como antes de T-415)."""
    portal_data(portal, offer)
    pair = total_pair()
    ctx = applied(offer, pair, page)
    assert pair.rule == "portal_cubre_parte" and pair.combined.outcome == "no_determinado"
    assert "forma_impuesta" not in pair.combined.facts["condiciones"][1]
    assert imposed.candidate(pair, ctx) is None


def test_a3_a_strong_form_in_a_text_the_model_cited_also_stops_it(offer, portal):
    """REQ-103 (A3, P3): la forma fuerte en el texto que el modelo citó (no solo en los documentos) frena."""
    portal_data(portal, offer)
    cite = located("Precios más IVA.")
    combined = combine.Combined(outcome="no_determinado", doubt="sin_dato", question="¿IVA?",
                                citations=[cite])
    records = [condition(PESOS, "cumple", "ARS"), condition(IVA_PART, "no_consta")]
    pair = pair_with(VAT, combined, records, absence_verdict=None)
    ctx = applied(offer, pair, WEAK)
    assert imposed.candidate(pair, ctx) is None


def test_a3_without_any_mention_the_criterion_rules_as_today(offer, portal):
    """REQ-103 (A3): sin ninguna mención del impuesto, el criterio de la Comisión rige como siempre
    (`portal_cumple` con `cubierta_por` y el criterio)."""
    portal_data(portal, offer)
    pair = total_pair()
    applied(offer, pair, "Cotizamos todos los renglones en pesos argentinos.")
    assert pair.rule == "portal_cumple" and pair.combined.outcome == "cumple"
    assert pair.combined.facts["criterios"][0]["nombre"] == "iva_precio_final_portal"


def test_a3_a_review_that_finds_a_contradiction_stops_the_tax_part(offer, portal):
    """REQ-214 (A3): si la revisión dirigida halla un texto que la contradice, no sale «Cumple»."""
    portal_data(portal, offer)
    pair = total_pair()
    ctx = applied(offer, pair, WEAK)
    reviewed(pair, ctx, contradicts="si")
    assert imposed.rule(pair, ctx) is None


def test_a3_an_incomplete_reading_stops_the_tax_part(offer, portal):
    """REQ-214 (A3, P3): con la lectura incompleta no hay candidato."""
    portal_data(portal, offer)
    combined = combine.Combined(outcome="no_determinado", doubt="sin_dato", question="¿IVA?",
                                exigence="condicion", unread_warning=True)
    pair = pair_with(VAT, combined, [condition(PESOS, "cumple", "ARS"), condition(IVA_PART, "no_consta")],
                     absence_verdict=None)
    ctx = applied(offer, pair, WEAK)
    assert imposed.candidate(pair, ctx) is None


@pytest.mark.parametrize("record", [
    condition(IVA_PART, "no_consta", "La oferta indica precios con IVA incluido"),
    condition(IVA_PART, "no_consta", "Precios más IVA"),
    {**condition(IVA_PART, "no_determinado"), "cita": {"tipo": "oferta", "texto": "x"}},
    {**condition(IVA_PART, "no_determinado"), "cita_no_ubicada": True},
    condition(IVA_PART, "no_cumple", "precios sin IVA"),
])
def test_a3_a_tax_part_with_a_datum_a_citation_or_a_no_cumple_is_not_a_candidate(offer, portal, record):
    """REQ-214 (A3, P3): la parte con un dato que dice algo, una cita, una cita no ubicada o un «no cumple» del
    modelo no es candidata."""
    portal_data(portal, offer)
    pair = total_pair(iva_record=record)
    ctx = applied(offer, pair, WEAK)
    assert imposed.candidate(pair, ctx) is None


def test_a3_another_pending_condition_that_is_not_imposed_stops_the_point(offer, portal):
    """REQ-214 (A3, P3): si además queda sin dato otra condición que no es impuesta, no hay candidato."""
    portal_data(portal, offer)
    pair = total_pair(extra=condition("Adjuntar la planilla de cotización", "no_consta"))
    ctx = applied(offer, pair, WEAK)
    assert imposed.candidate(pair, ctx) is None


def test_a3_only_the_closed_form_of_the_tax_part_is_a_candidate(offer, portal):
    """REQ-214 (A3, P3): una condición del impuesto de otra forma («…incluir IVA y presentar una nota») queda
    vetada (`incluir`, `presentar`)."""
    portal_data(portal, offer)
    pair = total_pair(iva_record=condition("Deberán incluir IVA y presentar una nota", "no_consta"))
    ctx = applied(offer, pair, WEAK)
    assert imposed.candidate(pair, ctx) is None


def test_a3_the_tax_form_exists_only_with_the_portal_data_of_the_point(offer):
    """REQ-214 (A3, P3): `iva_portal` solo existe cuando el criterio del Portal sería aplicable: sin el dato del
    Portal del punto (sin regla del Portal), «incluir impuestos» sigue vetado."""
    pair = total_pair(iva_record={**condition(IVA_PART, "no_consta"), "forma_impuesta": "iva_portal"})
    pair.combined = combine.Combined(
        outcome="no_determinado", doubt="sin_dato", exigence="condicion",
        facts={"condiciones": [condition(PESOS, "cumple", "ARS"),
                               {**condition(IVA_PART, "no_consta"), "forma_impuesta": "iva_portal"}]})
    pair.rule = None
    assert imposed.form_of(IVA_PART) == ""
    assert imposed.candidate(pair, ctx_with(offer, WEAK)) is None


def test_a3_the_total_is_the_only_data_of_the_portal_for_the_tax_form(offer, portal):
    """REQ-214 (A3): el Portal informa el total (`Decimal` en `portal_offer_data`) y la comparación coincide: es la
    base de la forma."""
    data = portal_data(portal, offer, total="535000.00")
    assert data.total == Decimal("535000.00")
    pair = total_pair()
    applied(offer, pair, WEAK)
    assert pair.combined.facts["comparacion"]["estado"] == "coincide"


@pytest.mark.parametrize("page", [
    "IVA 21%. Responsable Inscripto.",
    "El IVA se factura por separado.",
    "Importe del IVA: $ 1.000,00. Responsable Inscripto.",
    "El IVA será abonado por la Administración.",
    "Libre de IVA por exención. Responsable Inscripto.",
    "Los precios no contemplan el IVA.",
])
def test_a3_a_form_outside_the_closed_list_goes_to_the_directed_review_never_straight_to_cumple(offer, portal, page):
    """REQ-214, REQ-103 (A3, decisión del Coordinador): una forma que no está en la lista corta no frena: la parte del
    IVA queda marcada `iva_portal` y es candidata a la revisión dirigida (nunca «Cumple» directo: la regla del Portal
    deja `portal_cubre_parte`); si la revisión halla un texto, no sale «Cumple»."""
    portal_data(portal, offer)
    pair = total_pair()
    ctx = applied(offer, pair, page)
    assert pair.rule == "portal_cubre_parte" and pair.combined.outcome == "no_determinado"
    assert pair.combined.facts["condiciones"][1]["forma_impuesta"] == "iva_portal"
    assert imposed.candidate(pair, ctx) == [(IVA_PART, "iva_portal")]
    reviewed(pair, ctx, contradicts="si")
    assert imposed.rule(pair, ctx) is None
