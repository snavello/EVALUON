"""La condición de un requisito: «no consta» con la oferta leída completa y manda la condición (REQ-234,
REQ-235, REQ-239; spec 032; ADR-0104, decisiones 2 y 3; T-465). Datos inventados mínimos (P4), sin base ni
modelo: solo campos cerrados, cantidad de citas y datos del Portal, nunca palabras del texto libre (ADR-0095)."""

from types import SimpleNamespace

import pytest

from evaluon.assessment import combine, condition, not_applicable, rules

TEXT = "si el oferente subcontrata parte de la prestación"
FOUND = {"tipo": "oferta", "documento": "oferta.pdf", "pagina": 2, "texto": "Párrafo inventado de la oferta."}
OFFER_QUOTE = {"tipo": "oferta", "documento": "oferta.pdf", "pagina": 1, "texto": "No se subcontrata nada."}
PORTAL_QUOTE = {"tipo": "portal", "texto": "El Portal informa la cotización de todos los renglones."}
CITE = SimpleNamespace(text="Texto suelto de la oferta", span=(1, 0, 5), page=2, document=None)


def answer(raw, quotes=0, wrote=None, **fields):
    cites = [dict(FOUND)] * quotes
    return condition.GroupAnswer(
        0, raw=raw, quotes=cites, wrote=quotes if wrote is None else wrote,
        effective=condition.effective_answer(raw, cites), **fields)


def verdict_of(answers, complete=True):
    return condition.verdict_of(condition.Condition(TEXT, TEXT.lower()), answers, complete=complete,
                                documents=["oferta.pdf"])


def pair_of(combined, verdict_, *, groups=(), records=(), **fields):
    return SimpleNamespace(
        combined=combined,
        requirement=SimpleNamespace(number=7, category="formal", items=[], applicability="condicional",
                                    depends_on=TEXT, proposed={}),
        condition=verdict_, text=SimpleNamespace(text="x", quotes=[SimpleNamespace(text="x")]),
        groups=list(groups), conditions={0: [dict(r) for r in records]}, datos=[], **fields)


def ctx_of():
    docs = [SimpleNamespace(document=SimpleNamespace(title="oferta.pdf"))]
    return SimpleNamespace(offer=0, offer_text=SimpleNamespace(documents=docs))


def not_given(quotes, *, basis="cita", option="", groups=(), requests=0):
    return condition.Verdict(condition.Condition(TEXT, TEXT.lower(), "pliego", option), "no_se_da", basis,
                             "", list(quotes), ["oferta.pdf"], list(groups), requests)


def portal_verdict():
    return not_given([PORTAL_QUOTE], option="cotizacion_parcial")


def own(outcome, **fields):
    return combine.Combined(outcome=outcome, doubt=fields.pop("doubt", ""),
                            citations=fields.pop("citations", [CITE]), **fields)


# --- REQ-234 ---------------------------------------------------------------------------------------


def test_req_234_no_consta_with_a_paragraph_or_without_it_is_the_same_condition():
    """REQ-234: dos ofertas leídas completas con `no_consta`, una con párrafo ubicado y otra sin él: la misma
    condición («no se da», `lectura_completa`). El estado del punto cambia con el párrafo (T-475)."""
    for found in (verdict_of([answer("no_consta", 1)]), verdict_of([answer("no_consta")])):
        assert (found.answer, found.basis, found.why) == ("no_se_da", "lectura_completa", "")


def test_req_234_without_a_paragraph_and_without_the_topic_the_point_is_not_applicable():
    """REQ-234: «no consta» sin párrafo, lectura completa y la lectura propia sin su tema: «No aplica»
    propuesto, como hasta T-465."""
    pair = pair_of(combine.Combined(outcome="no_determinado", doubt="sin_dato"),
                   verdict_of([answer("no_consta")]))
    assert rules.apply(pair, ctx_of()) == "condicion_no_se_da"
    assert (pair.combined.outcome, pair.combined.facts["aplica"], pair.combined.ask) == ("cumple", False, False)


def test_req_234_with_a_located_paragraph_and_without_the_topic_the_point_goes_to_review():
    """REQ-234 (T-475; ADR-0104, punto 9): «no consta» con un párrafo ubicado, lectura completa y la lectura
    propia sin su tema: nunca «No aplica»; «Para revisar» como «Falta saber si aplica», con el párrafo y la
    respuesta de la condición guardados y la pregunta nombrando la condición."""
    pair = pair_of(combine.Combined(outcome="no_determinado", doubt="sin_dato"),
                   verdict_of([answer("no_consta", 1)]))
    assert rules.apply(pair, ctx_of()) == "condicion_sin_determinar"
    got = pair.combined
    assert (got.outcome, got.ask, got.proposed) == ("no_determinado", True, "")
    assert "aplica" not in got.facts
    record = got.facts["condicion_verificada"]
    assert record["por_que_no_se_sabe"] == condition.WHY_LOOKED == "no_consta_con_texto_mirado"
    assert record["texto_mirado"] == [FOUND]
    assert (record["respuesta"], record["respuesta_del_paso"]) == ("no_se_sabe", "no_se_da")
    assert TEXT in got.question
    assert condition.WHY_LOOKED in condition.WHY_OWN


def test_req_234_with_the_paragraph_two_groups_one_located_also_goes_to_review():
    """REQ-234 (T-475): basta un párrafo ubicado entre los grupos."""
    pair = pair_of(combine.Combined(outcome="sin_documento", doubt="sin_dato"),
                   verdict_of([answer("no_consta", 1), answer("no_consta")]))
    assert rules.apply(pair, ctx_of()) == "condicion_sin_determinar"
    assert pair.combined.outcome == "no_determinado"


def test_req_234_a_paragraph_that_was_not_located_goes_to_review_without_looked_text():
    """REQ-234 (T-476; ADR-0104, punto 9): un párrafo escrito que el sistema no ubicó (`citas_escritas >
    citas_ubicadas`), lectura completa y sin tema: «Para revisar» por `no_consta_con_cita_sin_ubicar`, sin
    `texto_mirado` y con la pregunta que nombra la condición. Antes era «No aplica» propuesto."""
    pair = pair_of(combine.Combined(outcome="no_determinado", doubt="sin_dato"),
                   verdict_of([answer("no_consta", 0, wrote=1)]))
    assert rules.apply(pair, ctx_of()) == "condicion_sin_determinar"
    got = pair.combined
    assert (got.outcome, got.ask, got.proposed) == ("no_determinado", True, "")
    assert "aplica" not in got.facts
    record = got.facts["condicion_verificada"]
    assert record["por_que_no_se_sabe"] == condition.WHY_UNLOCATED == "no_consta_con_cita_sin_ubicar"
    assert "texto_mirado" not in record
    assert (record["respuesta"], record["respuesta_del_paso"]) == ("no_se_sabe", "no_se_da")
    assert (record["grupos"][0]["citas_escritas"], record["grupos"][0]["citas_ubicadas"]) == (1, 0)
    assert TEXT in got.question
    assert condition.WHY_UNLOCATED in condition.WHY_OWN


def test_req_234_no_consta_without_any_written_paragraph_stays_not_applicable():
    """REQ-234 (T-476): «no consta» sin ningún párrafo escrito sigue «No aplica» propuesto."""
    pair = pair_of(combine.Combined(outcome="no_determinado", doubt="sin_dato"),
                   verdict_of([answer("no_consta", 0, wrote=0)]))
    assert rules.apply(pair, ctx_of()) == "condicion_no_se_da"
    assert pair.combined.facts["aplica"] is False


def test_req_234_a_paragraph_not_located_with_another_cause_is_not_touched():
    """REQ-234 (T-476): con otra causa que ya decidió el punto no se pisa y tampoco queda «No aplica»."""
    pair = pair_of(combine.Combined(outcome="no_determinado", doubt="externo"),
                   verdict_of([answer("no_consta", 0, wrote=1)]))
    before = pair.combined
    assert condition.rule(pair, ctx_of()) is None and pair.combined is before


@pytest.mark.parametrize("quotes", [0, 1])
@pytest.mark.parametrize("outcome", ["cumple", "no_cumple"])
def test_req_234_when_the_own_reading_shows_the_topic_the_point_is_evaluated_normally(quotes, outcome):
    """REQ-234: si la lectura propia sí muestra el tema, el punto se evalúa normal, con o sin párrafo."""
    pair = pair_of(own(outcome), verdict_of([answer("no_consta", quotes)]))
    before = pair.combined
    assert condition.rule(pair, ctx_of()) is None and pair.combined is before


@pytest.mark.parametrize("category", ["formal", "tecnico"])
@pytest.mark.parametrize("outcome", ["no_determinado", "sin_documento", "no_cumple", "cumple"])
@pytest.mark.parametrize("doubt", ["", "sin_dato", "externo", "pendiente_informe_tecnico", "no_se_pudo_leer",
                                   "en_portal", "falta_coincidencia"])
@pytest.mark.parametrize("citations", [[], [CITE]])
@pytest.mark.parametrize("located", [True, False])
def test_req_234_a_point_with_looked_text_and_without_topic_never_ends_not_applicable(
        located, citations, doubt, outcome, category):
    """REQ-234, invariante (T-475, T-476): con un párrafo escrito (ubicado o no) y la lectura propia sin su tema (sin cita y sin
    conclusión), la regla nunca devuelve «No aplica»: o lo manda a revisar o no lo toca. Con tema mostrado, la
    regla tampoco lo suelta (no es «No aplica»: se evalúa normal)."""
    pair = pair_of(combine.Combined(outcome=outcome, doubt=doubt, citations=list(citations)),
                   verdict_of([answer("no_consta", 1 if located else 0, wrote=1)]))
    pair.requirement.category = category
    got = condition.rule(pair, ctx_of())
    if got is None:
        return
    assert got.facts.get("aplica") is not False and got.facts["regla"] == "condicion_sin_determinar"
    assert got.outcome == "no_determinado" and got.ask


def test_req_234_a_point_decided_by_another_cause_with_looked_text_is_not_touched():
    """REQ-234 (T-475): con otra causa que ya decidió el punto (aquí, una fila técnica) y `texto_mirado` no se
    pisa y tampoco queda «No aplica»."""
    pair = pair_of(combine.Combined(outcome="no_determinado", doubt="externo"),
                   verdict_of([answer("no_consta", 1)]))
    before = pair.combined
    assert condition.rule(pair, ctx_of()) is None and pair.combined is before


def test_req_234_the_looked_text_with_a_condition_founded_on_a_quote_is_not_changed():
    """REQ-235 sigue igual: la condición fundada en cita del Portal o de la oferta con la lectura sin tema es
    «No aplica» propuesto."""
    for verdict_ in (portal_verdict(), not_given([OFFER_QUOTE])):
        pair = pair_of(combine.Combined(outcome="no_determinado", doubt="sin_dato"), verdict_)
        assert rules.apply(pair, ctx_of()) == "condicion_no_se_da"


def test_req_234_the_located_paragraph_is_kept_as_what_the_system_looked_at():
    """REQ-234: el párrafo ubicado en los archivos se guarda como `texto_mirado`; no decide."""
    record = verdict_of([answer("no_consta", 1), answer("no_consta")]).record()
    assert record["texto_mirado"] == [FOUND]
    assert record["respuesta"] == "no_se_da" and record["fundamento"] == "lectura_completa"
    assert record["citas"] == []   # no es la cita de una prueba: la condición no se funda en él


def test_req_234_a_paragraph_that_was_not_located_is_counted_and_not_shown():
    """REQ-234: un párrafo que no se ubicó solo se cuenta (`citas_escritas`), no se muestra."""
    found = verdict_of([answer("no_consta", 0, wrote=1)])
    assert (found.answer, found.basis) == ("no_se_da", "lectura_completa")
    record = found.record()
    assert "texto_mirado" not in record
    assert record["grupos"][0]["citas_escritas"] == 1 and record["grupos"][0]["citas_ubicadas"] == 0


def test_req_234_no_consta_with_two_quotes_stays_a_contradiction():
    """REQ-234 (plan, duda 5, opción a): dos o más citas con `no_consta` se siguen leyendo como textos que
    se contradicen; se cuentan las citas del campo `citas`."""
    for answers in ([answer("no_consta", 2)], [answer("no_consta", 1), answer("no_consta", 1)],
                    [answer("no_consta", 0, wrote=2)]):
        assert condition.decide(answers, complete=True) == ("no_se_sabe", "", "contradiccion")


@pytest.mark.parametrize("answers, complete, expected", [
    # la lectura incompleta no suelta nada
    ([answer("no_consta", 1)], False, ("no_se_sabe", "", "cita_sin_respuesta")),
    ([answer("no_consta", 0, wrote=1)], False, ("no_se_sabe", "", "citas_sin_ubicar")),
    # un `si` sin cita ubicada, un grupo sin respuesta o con la salida inválida
    ([answer("si", 0, wrote=1), answer("no_consta", 1)], True, ("no_se_sabe", "", "si_sin_cita")),
    ([answer("no_consta", 1), answer("no_consta", problem="sin_respuesta")], True,
     ("no_se_sabe", "", "sin_respuesta")),
    ([answer("no_consta", 1), answer("no_consta", problem="salida_invalida")], True,
     ("no_se_sabe", "", "salida_invalida")),
    # un `no` con cita ubicada junto a un párrafo de `no_consta` sigue como hoy
    ([answer("no", 1), answer("no_consta", 1)], True, ("no_se_sabe", "", "cita_sin_respuesta")),
    # un `no` cuya cita no se ubicó no es silencio
    ([answer("no", 0, wrote=1), answer("no_consta", 1)], True, ("no_se_sabe", "", "citas_sin_ubicar")),
    # un `si` con cita ubicada sigue dando «se da»
    ([answer("si", 1), answer("no_consta", 1)], True, ("se_da", "cita", "")),
])
def test_req_234_what_does_not_change(answers, complete, expected):
    """REQ-234: lectura incompleta, `si` sin cita ubicada, grupo sin respuesta, `no` con o sin cita ubicada:
    siguen como hoy."""
    assert condition.decide(answers, complete=complete) == expected


# --- REQ-235 ---------------------------------------------------------------------------------------


@pytest.mark.parametrize("make", [
    lambda: (portal_verdict(), own("cumple")),
    lambda: (not_given([OFFER_QUOTE]), own("cumple")),
])
def test_req_235_condition_not_given_with_a_quote_or_the_portal_and_a_cumple_reading_is_not_applicable(make):
    """REQ-235: la condición no se da (cita de la oferta o dato del Portal) y la lectura concluyó «cumple»:
    «No aplica» propuesto; la conclusión dejada de lado queda en `lectura_propia` (P6)."""
    verdict_, combined = make()
    pair = pair_of(combined, verdict_)
    assert rules.apply(pair, ctx_of()) == "condicion_no_se_da"
    result = pair.combined
    assert not_applicable.is_not_applicable(result) and result.outcome == "cumple" and not result.ask
    assert result.facts["condicion_verificada"]["lectura_propia"] == {"resultado": "cumple", "citas": 1}


def test_req_235_a_group_or_condition_that_concluded_cumple_is_set_aside_too():
    """REQ-235: la conclusión «cumple» de un grupo o de una condición suya tampoco frena el «No aplica»."""
    group = SimpleNamespace(index=0, result="cumple", citations=[CITE], portal=[])
    for pair in (pair_of(combine.Combined(outcome="no_determinado", doubt="sin_dato"), portal_verdict(),
                         groups=[group]),
                 pair_of(combine.Combined(outcome="no_determinado", doubt="sin_dato"), portal_verdict(),
                         records=[{"resultado": "cumple", "resultado_modelo": "cumple"}])):
        assert rules.apply(pair, ctx_of()) == "condicion_no_se_da"
        assert "lectura_propia" in pair.combined.facts["condicion_verificada"]


@pytest.mark.parametrize("make_pair", [
    lambda v: pair_of(own("no_cumple"), v),
    lambda v: pair_of(combine.Combined(outcome="no_determinado", doubt="sin_dato", proposed="no_cumple"), v),
    lambda v: pair_of(own("cumple"), v, groups=[SimpleNamespace(index=0, result="no_cumple", citations=[],
                                                                portal=[])]),
    lambda v: pair_of(own("cumple"), v, records=[{"resultado": "no_cumple", "resultado_modelo": "no_cumple"}]),
    lambda v: pair_of(own("cumple"), v, option_use={"x": "si"}),
])
@pytest.mark.parametrize("make_verdict", [portal_verdict, lambda: not_given([OFFER_QUOTE])])
def test_req_235_a_no_cumple_reading_or_usa_opcion_si_goes_to_review_with_both_conclusions(make_verdict,
                                                                                         make_pair):
    """REQ-235: lectura «no cumple» (resultado, propuesto, grupo o condición) o `usa_opcion = si`: «Para
    revisar» como «Falta saber si este punto aplica», con `lectura_contradice_condicion` y las dos
    conclusiones guardadas."""
    pair = make_pair(make_verdict())
    assert rules.apply(pair, ctx_of()) == "condicion_sin_determinar"
    result = pair.combined
    assert result.outcome == "no_determinado" and result.ask and not result.proposed
    assert not not_applicable.is_not_applicable(result)
    assert f"«{TEXT}»" in result.question
    checked = result.facts["condicion_verificada"]
    assert checked["por_que_no_se_sabe"] == "lectura_contradice_condicion"
    assert checked["respuesta_del_paso"] == "no_se_da" and "lectura_propia" in checked
    assert checked["lectura_propia"]["resultado"] in ("no_cumple", "cumple", "no_determinado")


def test_req_235_the_reading_conclusion_is_stored_next_to_the_condition_one():
    """REQ-235: las dos conclusiones quedan a la vista: la de la condición (`respuesta_del_paso`) y la de la
    lectura propia («no cumple», con sus citas)."""
    pair = pair_of(own("no_cumple"), portal_verdict())
    rules.apply(pair, ctx_of())
    checked = pair.combined.facts["condicion_verificada"]
    assert checked["respuesta_del_paso"] == "no_se_da"
    assert checked["lectura_propia"] == {"resultado": "no_cumple", "citas": 1}


@pytest.mark.parametrize("doubt", ["sin_cita", "sin_corroborar", "contradiccion", "no_se_pudo_evaluar", "duda"])
@pytest.mark.parametrize("make_verdict", [portal_verdict, lambda: not_given([OFFER_QUOTE])])
def test_req_235_a_conclusion_that_could_not_be_sustained_still_blocks(make_verdict, doubt):
    """REQ-235: una conclusión que no se pudo sostener (`NO_CITATION`, `UNCORROBORATED`, `CONTRADICTION`,
    `NOT_EVALUATED`, `DOUBT`) sigue bloqueando el «No aplica» y no pasa a revisión por esta vía."""
    for outcome in ("cumple", "no_cumple", "no_determinado"):
        pair = pair_of(own(outcome, doubt=doubt), make_verdict())
        before = pair.combined
        assert condition.rule(pair, ctx_of()) is None and pair.combined is before


@pytest.mark.parametrize("doubt", ["externo", "pendiente_informe_tecnico", "no_se_pudo_leer",
                                   "falta_coincidencia", "en_portal"])
def test_req_235_rows_decided_by_other_causes_are_not_released(doubt):
    """REQ-235: lo que ya decidió otra causa, otra regla o una fila técnica no se pisa."""
    pairs = [pair_of(own("no_cumple", doubt=doubt), portal_verdict()),
             pair_of(own("cumple", facts={"regla": "otra_regla"}), portal_verdict())]
    tech = pair_of(own("cumple"), portal_verdict())
    tech.requirement.category = "tecnico"
    for pair in pairs + [tech]:
        assert condition.rule(pair, ctx_of()) is None


@pytest.mark.parametrize("outcome", ["cumple", "no_cumple"])
def test_req_235_with_an_incomplete_reading_nothing_is_released(outcome):
    """REQ-235: con la lectura incompleta no se suelta la doble llave (sigue como hoy: se evalúa normal)."""
    pair = pair_of(own(outcome, unread_warning=True), portal_verdict())
    before = pair.combined
    assert condition.rule(pair, ctx_of()) is None and pair.combined is before


@pytest.mark.parametrize("outcome", ["cumple", "no_cumple"])
def test_req_235_a_condition_founded_on_no_consta_keeps_the_double_key(outcome):
    """REQ-235 (plan, duda 6, opción a): con la condición fundada en «no consta» y lectura completa, la doble
    llave no cambia: con una conclusión propia se evalúa normal."""
    pair = pair_of(own(outcome), verdict_of([answer("no_consta")]))
    before = pair.combined
    assert condition.rule(pair, ctx_of()) is None and pair.combined is before


def test_req_235_without_the_requirement_quote_in_the_tender_nothing_is_released():
    """REQ-235: sin la cita del requisito ubicada en el pliego, la regla no decide."""
    pair = pair_of(own("cumple"), portal_verdict())
    pair.text = SimpleNamespace(text="x", quotes=[])
    assert condition.rule(pair, ctx_of()) is None


def test_req_239_the_rules_do_not_read_the_free_text_the_model_writes():
    """REQ-239 (ADR-0095): cambiar el texto libre (explicación, dato) no cambia ninguna decisión: la regla
    se apoya en el campo cerrado de la respuesta, la cantidad de citas y los datos del Portal."""
    for words in ("No aplica porque no se subcontrata", "Sí, subcontrata"):
        group = answer("no_consta", 1, explanation=words)
        assert condition.decide([group], complete=True) == ("no_se_da", "lectura_completa", "")
        pair = pair_of(own("cumple", explanation=words), portal_verdict(),
                       records=[{"resultado": "cumple", "resultado_modelo": "cumple", "dato": words}])
        assert rules.apply(pair, ctx_of()) == "condicion_no_se_da"
