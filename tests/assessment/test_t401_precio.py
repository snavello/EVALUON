"""T-401 (REQ-103): `criteria.price_talk` frena el criterio del IVA solo si la oferta dice lo contrario o
condiciona el precio (criterio de la Comisión del 2026-10-12). Textos inventados (P4)."""

from types import SimpleNamespace

import pytest

from evaluon.assessment import combine, criteria


@pytest.mark.parametrize("text", [
    "El precio final más IVA es de 100 pesos.",
    "Precio unitario + IVA 21 %.",
    "Los precios no incluyen el IVA.",
    "Cotización sin IVA.",
    "IVA no incluido en los importes.",
    "Importes netos de IVA.",
    "Total antes de impuestos: 1000.",
    "El monto excluye impuestos.",
    "Los valores se actualizarán según el índice mensual.",
    "El precio queda sujeto a la aprobación del tipo de cambio.",
    "Se aplicará un ajuste por redeterminación de precios.",
    "Impuesto a las ganancias: inscripto.",                     # toda mención del impuesto frena
    "Capital social de las sociedades sujetas a oferta pública.",  # «sujet- a» frena siempre
    "El importe total grava el IVA a cargo del comprador.",     # precio e IVA, forma dudosa: frena
])
def test_the_offer_says_the_opposite_or_conditions_the_price(text):
    """REQ-103: la lista cerrada (más IVA, sin IVA, no incluye, neto, ajuste, sujeto a…) y la forma dudosa
    que habla del precio y del impuesto frenan el criterio."""
    assert criteria._talks_about_price(text), text


@pytest.mark.parametrize("text", [
    "Precio final con IVA incluido.",
    "IVA incluido.",
    "Los precios incluyen impuestos.",
    "Condición frente al IVA: Responsable Inscripto.",
    "Responsable Inscripto en IVA. CUIT 30-00000000-0.",
    "Factura A. Alícuota IVA 21 %.",
    "El oferente declara conocer el pliego y firma la presente.",
    "Si el contrato prevé el ajuste de la garantía, la suma asegurada se reajustará.",
])
def test_neutral_or_confirming_mentions_do_not_stop_the_vat(text):
    """REQ-103: el IVA incluido, la condición frente al IVA, el CUIT, la alícuota de una factura o de una
    constancia no dicen lo contrario: no frenan."""
    assert not criteria._talks_about_price(text), text


@pytest.mark.parametrize("note, stops", [
    ("Los precios en el Portal se consideran finales e incluyen impuestos.", False),
    ("No consta mención a impuestos en los documentos.", False),
    ("La planilla dice precios netos de IVA.", True),
    ("La oferta indica precio más IVA.", True),
])
def test_a_note_of_the_model_that_repeats_the_criterion_or_says_nothing_does_not_stop_it(note, stops):
    """REQ-103: el dato del modelo que repite el criterio o solo cuenta que no encontró nada no frena;
    el que dice lo contrario, sí."""
    pair = SimpleNamespace(
        combined=combine.Combined(outcome="no_determinado", facts={"condiciones": []}), groups=[],
        conditions={}, rule=None)
    pair.groups = [SimpleNamespace(index=0, result="no_consta", citations=[])]
    pair.conditions = {0: [{"condicion": "Incluir el IVA", "dato": note, "cita": None,
                            "resultado": "no_determinado", "resultado_modelo": "no_determinado"}]}
    assert criteria.price_talk(pair, None) is stops


def test_the_pages_of_the_offer_are_read_with_the_same_criterion():
    """REQ-103: una oferta cuyas páginas solo traen el IVA de una factura y la condición del oferente no
    frena; con una página que dice «más IVA», sí."""
    def ctx(*pages):
        return SimpleNamespace(offer=0, offer_text=SimpleNamespace(documents=[SimpleNamespace(
            document=SimpleNamespace(title="o.pdf"), pages=[{"text": t} for t in pages])]))
    pair = SimpleNamespace(combined=combine.Combined(outcome="no_determinado"), groups=[], conditions={})
    assert not criteria.price_talk(pair, ctx("Factura A. IVA 21 %.", "Responsable Inscripto."))
    assert criteria.price_talk(pair, ctx("Factura A.", "Precio unitario más IVA."))


PAGES = SimpleNamespace(offer=0, offer_text=SimpleNamespace(documents=[SimpleNamespace(
    document=SimpleNamespace(title="o.pdf"), pages=[{"text": "Cotizamos en pesos."}])]))


@pytest.mark.parametrize("note, expected", [
    ("Los precios en el Portal se consideran finales e incluyen impuestos.", True),
    ("Los precios del Portal son finales con IVA incluido.", True),
    ("La planilla dice precios más IVA.", False),
    ("Los importes son netos de IVA.", False),
    ("Se cotiza en pesos argentinos.", False),        # no nombra el impuesto
    ("Cotizamos en pesos.", False),                   # está en los documentos y no nombra el impuesto
])
def test_a_datum_that_only_restates_the_criterion(note, expected):
    """REQ-103: el dato del modelo que repite el criterio no es un texto de la oferta; el que dice lo contrario
    o no nombra el impuesto, sí cuenta."""
    assert bool(criteria.restates_criterion(note, PAGES)) is expected, note


from tests.assessment.test_comite_t257 import VAT, apply, condition, pair_with  # noqa: E402
from tests.assessment.test_reverificacion_t257 import undetermined  # noqa: E402
from tests.assessment.test_ordering import portal  # noqa: E402,F401 - fixture
from tests.assessment.test_portal_facts import located, portal_data  # noqa: E402
from tests.assessment.test_verificacion_t257 import cited  # noqa: E402

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("note, covers", [
    ("Los precios en el Portal se consideran finales e incluyen impuestos.", True),
    ("La planilla dice que los precios son netos de IVA.", False),
])
def test_the_vat_condition_with_a_datum_that_restates_the_criterion_is_covered(offer, portal, note, covers):
    """REQ-103: el Portal con el total en pesos y la condición del IVA con un dato que repite el criterio:
    el criterio rige y el punto sale «Cumple»; con un dato que dice lo contrario, no."""
    portal_data(portal, offer)
    quote = "Cotizamos en pesos argentinos."
    records = [cited("Cotizar en pesos", "cumple", quote, "pesos"),
               condition("Incluir el IVA", "no_determinado", note)]
    from evaluon.assessment import rules
    from tests.assessment.test_comite_t257 import ctx_of
    ctx = ctx_of(offer)
    ctx.offer_text = PAGES.offer_text   # con las páginas a mano se puede saber que el dato no es de la oferta
    pair = pair_with(VAT, undetermined(citations=[located(quote)]), records)
    rules.apply(pair, ctx)
    assert (pair.combined.outcome == "cumple") is covers
