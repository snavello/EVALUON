"""T-469 (spec 032, REQ-238; ADR-0104 decisión 6, ADR-0105): las unidades de norma que el texto
del requisito cita van primero al modelo, enteras hasta su tope propio, sin desalojar a las
asociadas por la matriz; el resultado registra cuáles recibió y de dónde salió cada una (P6).
Normas y requisitos inventados escritos para el test (P4)."""

import pytest
from django.conf import settings
from django.db import connection

from evaluon.assessment import grounds
from evaluon.assessment.services import evaluate
from evaluon.tenders import models as m
from tests.assessment.fakes import model, says  # noqa: F401
from tests.assessment.test_evaluate import requirement_of, results_of, run_all

pytestmark = pytest.mark.django_db

NEEDLE = "sesenta días"


def entry(unit, state="resuelta", **extra):
    return {"texto_citado": f"artículo X de la Ley 9/2099", "norma": "Ley 9/2099",
            "articulo": "1", "inciso": "", "estado": state, "unit_id": unit.pk,
            "corpus_version": "c-1", "quitada": False, **extra}


def set_citations(requirement, entries):
    with connection.cursor() as cursor:  # la matriz validada no se edita; se deshace con la prueba
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
        cursor.execute("ALTER TABLE tenders_requirement DISABLE TRIGGER USER")
    m.Requirement.objects.filter(pk=requirement.pk).update(norm_citations=entries)
    requirement.refresh_from_db()


def add_support(requirement, unit, label):
    run = m.MatrixRun.objects.create(
        procedure=requirement.version.procedure, level="media", channel="screen",
        authorization_date=requirement.version.procedure.authorization_date)
    step = m.RunStep.objects.create(run=run, pass_name="respaldo_normativo",
                                    batch=requirement.number, request={"messages": []})
    return m.NormSupport.objects.create(
        requirement=requirement, unit=unit, unit_label=label, char_start=0, char_end=11,
        text="Texto de la matriz.", score=0.5, regime="Régimen sintético", corpus_version=1,
        step=step)


@pytest.fixture
def law(make_norm, make_document, make_reading):
    """Una norma inventada con cinco artículos de largos distintos."""
    norm = make_norm(citation="Ley 9/2099")
    reading = make_reading(make_document(norm), [
        ("art-1", "Artículo 1. " + "Uno. " * 10),
        ("art-2", "Artículo 2. " + "d" * 2500),
        ("art-3", "Artículo 3. " + "t" * 5000),
        ("art-4", "Artículo 4. Cuatro."),
        ("art-5", "Artículo 5. Cinco."),
        ("art-6", "Artículo 6. Seis."),
        ("art-7", "Artículo 7. Siete."),
    ])
    return reading.units_by_key


@pytest.fixture
def req(procedure, matrix):
    return requirement_of(procedure, NEEDLE)


def keys(result):
    return [g.unit.pk for g in result]


def test_without_citations_the_grounds_are_what_they_were(req, law):
    """REQ-238: un requisito sin `norm_citations` recibe lo de hoy (matriz, en su orden) y no
    registra `normas_citadas`."""
    assert req.norm_citations == []
    add_support(req, law["art-4"], "Ley 9/2099, art. 4")
    add_support(req, law["art-5"], "Ley 9/2099, art. 5")
    got = grounds.norm_grounds(req)
    assert keys(got) == [law["art-4"].pk, law["art-5"].pk]
    assert [g.origin for g in got] == ["matriz", "matriz"]
    assert got.cited_left_out == 0 and got.has_citations is False


def test_cited_units_go_first_in_the_order_of_the_text(req, law):
    """REQ-238: las citadas primero, en el orden del texto; después las de la matriz."""
    add_support(req, law["art-4"], "Ley 9/2099, art. 4")
    set_citations(req, [entry(law["art-3"]), entry(law["art-1"], "inciso_no_hallado")])
    got = grounds.norm_grounds(req)
    assert keys(got) == [law["art-3"].pk, law["art-1"].pk, law["art-4"].pk]
    assert [g.origin for g in got] == ["citada", "citada", "matriz"]


def test_a_cited_text_goes_whole_above_the_generic_limit(req, law):
    """REQ-238: la unidad citada de más de 1.500 caracteres entra entera."""
    set_citations(req, [entry(law["art-2"])])
    [ground] = grounds.norm_grounds(req)
    assert len(law["art-2"].text) > grounds.NORM_UNIT_MAX_CHARS
    assert ground.text == law["art-2"].text and ground.truncated is False


def test_a_cited_text_above_its_own_limit_is_cut_and_marked(req, law):
    """REQ-238: por encima de 4.000 caracteres se corta en el límite, con el aviso, y queda
    registrado."""
    set_citations(req, [entry(law["art-3"])])
    got = grounds.norm_grounds(req)
    [ground] = got
    cap = settings.ASSESSMENT_CITED_UNIT_MAX_CHARS
    assert cap == 4000
    assert ground.text == law["art-3"].text[:cap] + grounds.TRUNCATION_NOTICE
    assert ground.truncated is True
    assert got.record()["recortadas"] == 1


@pytest.mark.parametrize("size, cut", [(4000, False), (4001, True)])
def test_the_exact_limit_goes_whole_and_one_more_is_cut(make_norm, make_document, make_reading,
                                                        req, size, cut):
    """REQ-238: una unidad de exactamente 4.000 caracteres va entera; de 4.001 se recorta."""
    reading = make_reading(make_document(make_norm(citation="Ley 8/2099")),
                           [("art-1", "x" * size)])
    unit = reading.units_by_key["art-1"]
    assert len(unit.text) == size
    set_citations(req, [entry(unit)])
    [ground] = grounds.norm_grounds(req)
    assert ground.truncated is cut
    assert (len(ground.text) > size) is cut
    assert ground.text.startswith(unit.text[:4000])


def test_a_unit_cited_and_associated_goes_once_as_cited(req, law):
    """REQ-238: la misma unidad citada y asociada (matriz o consecuencia) va una sola vez."""
    add_support(req, law["art-4"], "Ley 9/2099, art. 4")
    with connection.cursor() as cursor:
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
        cursor.execute("ALTER TABLE tenders_consequence DISABLE TRIGGER USER")
    m.Consequence.objects.create(
        requirement=req, consequence_type="desestimacion", origin="sistema",
        grounds=[{"source": "norma", "unit": law["art-4"].pk},
                 {"source": "norma", "unit": law["art-5"].pk}])
    set_citations(req, [entry(law["art-4"]), entry(law["art-4"])])
    got = grounds.norm_grounds(req)
    assert keys(got) == [law["art-4"].pk, law["art-5"].pk]
    assert [g.origin for g in got] == ["citada", "consecuencia"]


def test_more_than_four_cited_enter_four_and_the_rest_is_recorded(req, law):
    """REQ-238: con cinco citadas entran las primeras 4 y queda registrado cuántas quedaron
    afuera."""
    set_citations(req, [entry(law[f"art-{n}"]) for n in (1, 2, 3, 4, 5)])
    got = grounds.norm_grounds(req)
    assert keys(got) == [law[f"art-{n}"].pk for n in (1, 2, 3, 4)]
    assert got.cited_left_out == 1 and got.record()["citadas_afuera"] == 1


def test_cited_units_do_not_displace_the_matrix_ones(req, law):
    """REQ-238: el tope de 4 de la matriz sigue rigiendo aparte; las citadas no lo consumen."""
    for n in (4, 5, 6, 7):
        add_support(req, law[f"art-{n}"], f"Ley 9/2099, art. {n}")
    set_citations(req, [entry(law["art-1"]), entry(law["art-2"])])
    got = grounds.norm_grounds(req)
    assert [g.origin for g in got] == ["citada"] * 2 + ["matriz"] * 4
    assert len(got) == 6


@pytest.mark.parametrize("state", ["con_cambios", "ambigua", "norma_no_cargada",
                                   "articulo_no_hallado"])
def test_the_other_states_do_not_reach_the_model(req, law, state):
    """REQ-238: solo `resuelta` e `inciso_no_hallado` se dan al modelo."""
    set_citations(req, [entry(law["art-1"], state), entry(law["art-2"])])
    assert keys(grounds.norm_grounds(req)) == [law["art-2"].pk]


def test_a_removed_citation_does_not_reach_the_model(req, law):
    """REQ-238: la cita que la Comisión quitó no se da."""
    set_citations(req, [entry(law["art-1"], quitada=True), entry(law["art-2"])])
    assert keys(grounds.norm_grounds(req)) == [law["art-2"].pk]


def test_the_model_receives_the_cited_unit_first_and_the_result_records_it(
        offer, operator_user, procedure, model, law):  # noqa: F811
    """REQ-238 y P6: el modelo (doble) recibe la unidad citada como primera; `facts.normas_citadas`
    dice cuáles recibió y de dónde salió cada una; los topes quedan en `Run.parameters`; la que
    usa queda como cita de clase norma."""
    req = requirement_of(procedure, NEEDLE)
    add_support(req, law["art-4"], "Ley 9/2099, art. 4")
    set_citations(req, [entry(law["art-3"]), entry(law["art-7"], "ambigua")])
    model.evaluates(lambda call: says("cumple", call.quote("sesenta días corridos"),
                                      supports=["N1"])
                    if NEEDLE in call.requirement else None)
    _, runs = run_all(operator_user, procedure, offers=[offer])
    call = next(c for c in model.calls if NEEDLE in c.requirement)
    assert "Artículo 3." in call.norms["N1"] and "Artículo 4." not in call.norms["N1"]
    assert "Artículo 7." not in " ".join(call.norms.values())
    result = results_of(runs[0])[req.number]
    record = result.facts["normas_citadas"]
    assert [u["origen"] for u in record["unidades"]] == ["citada", "matriz"]
    assert [u["unit_id"] for u in record["unidades"]] == [law["art-3"].pk, law["art-4"].pk]
    assert record["unidades"][0]["recortada"] is True
    assert record["citadas_afuera"] == 0 and record["recortadas"] == 1
    assert runs[0].parameters["cited_units_max"] == 4
    assert runs[0].parameters["cited_unit_max_chars"] == 4000
    assert result.citations.get(kind="norma").norm_unit == law["art-3"]


def test_a_requirement_without_citations_saves_no_record(
        offer, operator_user, procedure, model, law):  # noqa: F811
    """REQ-238: sin citas, `facts` no trae `normas_citadas` (queda como hoy)."""
    req = requirement_of(procedure, NEEDLE)
    add_support(req, law["art-4"], "Ley 9/2099, art. 4")
    model.evaluates(lambda call: None)
    _, runs = run_all(operator_user, procedure, offers=[offer])
    assert "normas_citadas" not in results_of(runs[0])[req.number].facts


def test_a_rule_that_decides_after_the_reading_keeps_the_record(
        offer, operator_user, procedure, model, law, monkeypatch):  # noqa: F811
    """REQ-238 y P6: las reglas corren después de la lectura y el modelo sí recibió la
    normativa: el registro está aunque decida una regla por código."""
    from dataclasses import replace
    req = requirement_of(procedure, NEEDLE)
    set_citations(req, [entry(law["art-3"])])

    def decide(pair, ctx):
        if pair.requirement.pk != req.pk:
            return None
        pair.combined = replace(pair.combined, facts={**pair.combined.facts, "regla": "de_prueba"})
        return "de_prueba"

    monkeypatch.setattr(evaluate.rules, "apply", decide)
    model.evaluates(lambda call: None)
    _, runs = run_all(operator_user, procedure, offers=[offer])
    result = results_of(runs[0])[req.number]
    assert result.facts["regla"] == "de_prueba"
    assert [u["unit_id"] for u in result.facts["normas_citadas"]["unidades"]] == [law["art-3"].pk]


def test_a_point_that_was_not_read_has_no_record(
        offer, operator_user, procedure, model, law, monkeypatch):  # noqa: F811
    """REQ-238 y P6: si el pedido no entra en el contexto y no se le mandó nada al modelo, el
    registro no dice que se dio la normativa."""
    req = requirement_of(procedure, NEEDLE)
    set_citations(req, [entry(law["art-3"])])
    original = evaluate._pair_budget
    monkeypatch.setattr(evaluate, "_pair_budget",
                        lambda ctx, pair: 0 if pair.requirement.pk == req.pk
                        else original(ctx, pair))
    model.evaluates(lambda call: None)
    _, runs = run_all(operator_user, procedure, offers=[offer])
    assert not any(NEEDLE in c.requirement for c in model.calls)
    assert "normas_citadas" not in results_of(runs[0])[req.number].facts
