"""«No aplica» cuando el Portal muestra que la condición no se da, aunque la lectura haya citado un texto
sin concluir (REQ-205; ADR-0087; ADR-0098; T-420). Textos inventados (P4); pruebas de la regla sin base."""

from types import SimpleNamespace

import pytest

from evaluon.assessment import combine, condition, not_applicable, rules

TEXT = "La oferta usa la opción «cotización parcial»"
PORTAL_QUOTE = {"tipo": "portal", "texto": "El Portal informa la cotización de todos los renglones."}
OFFER_QUOTE = {"tipo": "oferta", "documento": "oferta.pdf", "pagina": 1, "texto": "No se ofrecen alternativas."}


def verdict(quotes):
    return condition.Verdict(condition.Condition(TEXT, TEXT.lower(), "matriz_opcion", "cotizacion_parcial"),
                             "no_se_da", "cita", "", list(quotes), ["oferta.pdf"])


def pair_of(combined, verdict_, *, groups=(), records=()):
    return SimpleNamespace(
        combined=combined, requirement=SimpleNamespace(number=7, category="formal", items=[],
                                                       applicability="condicional", depends_on=TEXT, proposed={}),
        condition=verdict_, text=SimpleNamespace(text="x", quotes=[SimpleNamespace(text="x")]),
        groups=list(groups), conditions={0: [dict(r) for r in records]}, datos=[])


def ctx_of():
    docs = [SimpleNamespace(document=SimpleNamespace(title="oferta.pdf"))]
    return SimpleNamespace(offer=0, offer_text=SimpleNamespace(documents=docs))


CITE = SimpleNamespace(text="Texto suelto de la oferta", span=(1, 0, 5), page=2, document=None)
LOOSE = {"resultado": "no_determinado", "resultado_modelo": "no_determinado", "dato": "Un dato suelto inventado."}


def cited(**fields):
    return combine.Combined(outcome="no_determinado", doubt="sin_dato", citations=[CITE], **fields)


def test_portal_says_not_given_and_the_reading_only_cited_without_concluding_is_not_applicable():
    """REQ-205: con el Portal, una cita suelta de la lectura sin conclusión no impide «No aplica»; el
    registro dice qué se dejó de lado (P6)."""
    group = SimpleNamespace(index=0, result="no_determinado", citations=[CITE], portal=[])
    pair = pair_of(cited(), verdict([PORTAL_QUOTE]), groups=[group], records=[LOOSE])
    assert rules.apply(pair, ctx_of()) == "condicion_no_se_da"
    assert not_applicable.is_not_applicable(pair.combined) and pair.combined.facts["aplica"] is False
    aside = pair.combined.facts["condicion_verificada"]["lectura_propia_sin_conclusion"]
    assert aside == {"citas_oferta": 1, "condiciones_con_dato_sin_conclusion": 1}


@pytest.mark.parametrize("conclusion", ["cumple", "no_cumple"])
def test_a_group_or_condition_that_concluded_still_blocks_not_applicable(conclusion):
    """REQ-205: la conclusión propia («cumple» o «no cumple») se evalúa normal aunque el Portal diga que no se da."""
    group = SimpleNamespace(index=0, result=conclusion, citations=[CITE], portal=[])
    pairs = [pair_of(cited(), verdict([PORTAL_QUOTE]), groups=[group]),
             pair_of(cited(), verdict([PORTAL_QUOTE]),
                     records=[{"resultado": conclusion, "resultado_modelo": conclusion}])]
    for pair in pairs:
        before = pair.combined
        assert condition.rule(pair, ctx_of()) is None and pair.combined is before


def test_a_not_given_founded_on_an_offer_quote_keeps_the_double_key():
    """REQ-205: si el «no se da» sale de lo que leyó el modelo, otra cita sin conclusión sigue bloqueando."""
    other = SimpleNamespace(text="Otra frase distinta de la oferta", span=(9, 500, 540), page=3, document=None)
    pair = pair_of(combine.Combined(outcome="no_determinado", doubt="sin_dato", citations=[other]),
                   verdict([OFFER_QUOTE]))
    assert condition.rule(pair, ctx_of()) is None
    assert not not_applicable.is_not_applicable(pair.combined)


def test_with_an_incomplete_reading_the_portal_does_not_make_it_not_applicable():
    """REQ-205: con la lectura incompleta no hay «No aplica» aunque el Portal diga que no se da."""
    pair = pair_of(combine.Combined(outcome="no_determinado", doubt="lectura_incompleta",
                                    unread_warning=True, citations=[CITE]), verdict([PORTAL_QUOTE]))
    assert rules.apply(pair, ctx_of()) == "condicion_sin_determinar"
    assert not not_applicable.is_not_applicable(pair.combined)


def test_portal_grounded_is_read_from_the_quote_type_not_from_words():
    """REQ-205: «fundado en el Portal» sale del tipo de la cita, no de su texto."""
    assert condition.portal_grounded(verdict([PORTAL_QUOTE]))
    assert not condition.portal_grounded(verdict([{**OFFER_QUOTE, "texto": "El Portal informa"}]))
    assert not condition.portal_grounded(verdict([PORTAL_QUOTE, OFFER_QUOTE]))
    assert not condition.portal_grounded(verdict([]))
