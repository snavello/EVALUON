"""«No aplica» cuando el Portal muestra que la condición no se da, aunque la lectura haya citado un texto
sin concluir (REQ-205; ADR-0087; ADR-0098; T-420). Textos inventados (P4); pruebas de la regla sin base.

Tres de estos tests no fallaban con el código anterior a T-420: son guardas (conclusión propia que bloquea,
doble llave con cita de la oferta, sin cita del requisito en el pliego), no discriminan el cambio."""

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


def test_portal_grounded_is_read_from_the_structure_not_from_words():
    """REQ-205: «fundado en el Portal» sale del tipo de la cita, no de su texto."""
    assert condition.portal_grounded(verdict([PORTAL_QUOTE]))
    assert not condition.portal_grounded(verdict([{**OFFER_QUOTE, "texto": "El Portal informa"}]))
    assert not condition.portal_grounded(verdict([PORTAL_QUOTE, OFFER_QUOTE]))
    assert not condition.portal_grounded(verdict([]))


# --- Verificación de T-420 (alteraciones propias del testeador; textos inventados) ---------------------

MODEL_TEXT = "La oferta incluye una garantía adicional"
# Así deja `_condition_quotes` (services/evaluate.py) la cita del Portal que ELIGIÓ el modelo: con `item` y `clase`.
MODEL_PORTAL_QUOTE = {"tipo": "portal", "texto": "El Portal informa un dato inventado.", "item": 1, "clase": "x"}


def model_verdict(quotes):
    """Un veredicto que salió de lo que LEYÓ el modelo (condición del pliego, con grupos), no de `portal_verdict`."""
    group = condition.GroupAnswer(0, raw="no", effective="no", quotes=list(quotes), wrote=len(quotes))
    return condition.Verdict(condition.Condition(MODEL_TEXT, MODEL_TEXT.lower(), "pliego", ""),
                             "no_se_da", "cita", "", list(quotes), ["oferta.pdf"], [group], 1)


def test_a_not_given_read_by_the_model_citing_the_portal_keeps_the_double_key():
    """REQ-205 (alcance: solo condiciones comprobadas con un dato del Portal): el «no se da» que sale de la
    lectura del modelo, aunque cite un bloque del Portal, conserva la doble llave."""
    pair = pair_of(cited(), model_verdict([MODEL_PORTAL_QUOTE]))
    assert not condition.portal_grounded(pair.condition)
    assert condition.rule(pair, ctx_of()) is None


@pytest.mark.parametrize("fields", [
    {"outcome": "cumple"}, {"outcome": "no_cumple"}, {"proposed": "cumple"}, {"proposed": "no_cumple"},
    {"doubt": "sin_cita"}, {"doubt": "sin_corroborar"}, {"doubt": "contradiccion"}, {"doubt": "duda"},
    {"doubt": "no_se_pudo_evaluar"}])
def test_own_conclusion_in_any_form_blocks_not_applicable(fields):
    """REQ-205: toda forma de conclusión propia (o que no se pudo sostener) bloquea el «No aplica»."""
    base = {"outcome": "no_determinado", "doubt": "sin_dato", "citations": [CITE]}
    pair = pair_of(combine.Combined(**{**base, **fields}), verdict([PORTAL_QUOTE]))
    assert condition.rule(pair, ctx_of()) is None


def test_option_use_si_blocks_not_applicable():
    """REQ-205: la marca `usa_opcion = si` bloquea aunque el Portal diga que no se da."""
    pair = pair_of(cited(), verdict([PORTAL_QUOTE]))
    pair.option_use = {"x": "si"}
    assert condition.rule(pair, ctx_of()) is None


def test_a_requirement_without_its_tender_quote_is_not_made_not_applicable():
    """REQ-205: sin la cita del requisito en el pliego no hay «No aplica»."""
    pair = pair_of(cited(), verdict([PORTAL_QUOTE]))
    pair.text = SimpleNamespace(text="x", quotes=[])
    assert condition.rule(pair, ctx_of()) is None


@pytest.mark.parametrize("doubt", ["externo", "pendiente_informe_tecnico", "no_se_pudo_leer", "falta_coincidencia",
                                   "en_portal"])
def test_rows_decided_by_other_rules_are_not_made_not_applicable_through_a_loose_citation(doubt):
    """REQ-205: un par que otra regla trata (externo, informe técnico, ilegible, Portal) con una cita suelta no
    sale «No aplica» por esta vía."""
    pair = pair_of(combine.Combined(outcome="no_determinado", doubt=doubt, citations=[CITE]),
                   verdict([PORTAL_QUOTE]))
    assert condition.rule(pair, ctx_of()) is None


def test_a_technical_row_or_a_result_already_decided_is_not_made_not_applicable():
    """REQ-205: fila técnica y resultado con `facts.regla` previa."""
    tech = pair_of(cited(), verdict([PORTAL_QUOTE]))
    tech.requirement.category = "tecnico"
    decided = pair_of(cited(facts={"regla": "otra_regla"}), verdict([PORTAL_QUOTE]))
    for pair in (tech, decided):
        assert condition.rule(pair, ctx_of()) is None


def test_a_loose_datum_without_conclusion_does_not_block_not_applicable_and_is_recorded():
    """REQ-205 (decisión del responsable): el dato de una condición que no concluyó no es una conclusión propia:
    con el veredicto del Portal sale «No aplica», con el registro de lo dejado de lado (la misma condición una vez)."""
    pair = pair_of(combine.Combined(outcome="no_determinado", doubt="sin_dato"), verdict([PORTAL_QUOTE]),
                   records=[{**LOOSE, "dato": "La oferta cotiza una parte inventada."}])
    assert rules.apply(pair, ctx_of()) == "condicion_no_se_da"
    aside = pair.combined.facts["condicion_verificada"]["lectura_propia_sin_conclusion"]
    assert aside == {"condiciones_con_dato_sin_conclusion": 1}


@pytest.mark.parametrize("conclusion", ["cumple", "no_cumple"])
def test_a_condition_with_a_conclusion_and_a_datum_still_blocks_not_applicable(conclusion):
    """REQ-205: la condición con resultado «cumple» o «no cumple» sí es una conclusión propia."""
    pair = pair_of(combine.Combined(outcome="no_determinado", doubt="sin_dato"), verdict([PORTAL_QUOTE]),
                   records=[{"resultado": conclusion, "resultado_modelo": conclusion, "dato": "Dato inventado."}])
    assert condition.rule(pair, ctx_of()) is None


def test_a_protected_row_with_only_a_loose_datum_is_not_made_not_applicable():
    """REQ-205 (H-420-3): una fila técnica con solo un dato sin conclusión tampoco sale «No aplica»."""
    pair = pair_of(combine.Combined(outcome="no_determinado", doubt="sin_dato"), verdict([PORTAL_QUOTE]),
                   records=[LOOSE])
    pair.requirement.category = "tecnico"
    assert condition.rule(pair, ctx_of()) is None


def test_incomplete_reading_with_a_loose_citation_stays_unchanged():
    """REQ-205 (H-420-4): lectura incompleta, Portal «no se da» y cita suelta: sin cambio (la regla no decide)."""
    pair = pair_of(combine.Combined(outcome="no_determinado", doubt="lectura_incompleta", unread_warning=True,
                                    citations=[CITE]), verdict([PORTAL_QUOTE]))
    assert condition.rule(pair, ctx_of()) is None
