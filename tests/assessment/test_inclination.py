"""Hacia dónde se inclina un punto sin determinar (spec 034, T-490; ADR-0109). Todo el texto es inventado."""

import io

import pytest
from django.core.management import call_command

from evaluon.assessment import inclination as inc
from evaluon.assessment import models as am
from evaluon.assessment.inclination import GroupRead, evidence_of
from tests.offers.conftest import make_offer

CITE = {"documento": 7, "pagina": 3, "inicio": 0, "fin": 9}


def g(index=0, answer="cumple", derived=True, located=(CITE,), portal=0):
    return GroupRead(index, answer, derived, tuple(located), portal)


def kind(outcome="no_determinado", doubt="sin_corroborar", facts=None, groups=(), portal=None):
    return inc.inclination(evidence_of(outcome, doubt, facts or {}, groups, portal))


# --- La función pura: cada rama de la definición -------------------------------------------------


def test_cumple_group_with_located_cite_and_no_evidence_against_is_probably_cumple():
    """REQ-246: una lectura «cumple» con cita ubicada y nada en contra."""
    assert kind(groups=[g()]) == "cumple"


def test_cumple_group_with_a_portal_cite_counts_as_cite():
    """REQ-246: la cita del Portal del paso también vale."""
    assert kind(groups=[g(located=(), portal=1)]) == "cumple"


def test_cumple_without_any_cite_is_no_evidence():
    """REQ-246: el mismo punto sin cita ubicada ni del Portal no es probable."""
    assert kind(groups=[g(located=(), portal=0)]) == ""


def test_the_model_answer_counts_not_the_derived_result():
    """REQ-246: `parsed.resultado` «cumple» alcanza aunque el resultado derivado no lo sea (caso 6,1)."""
    group = GroupRead(0, "cumple", True, (CITE,), 0)  # el derivado puede ser cualquier cosa: no se lee
    assert kind(groups=[group], doubt="duda") == "cumple"


def test_portal_rule_with_its_cite_is_evidence_for_cumple():
    """REQ-246: evidencia solo por el dato del Portal (sin ningún grupo)."""
    for rule in ("portal_cumple", "portal_cita_agregada"):
        assert kind(facts={"regla": rule}, portal="total") == "cumple"
    assert kind(facts={"regla": "portal_cumple"}, portal=None) == ""


def test_portal_partial_needs_a_cumple_condition_with_a_cite():
    """REQ-246: `portal_cubre_parte` exige una condición final «cumple» con cita y la cita del Portal."""
    ok = {"regla": "portal_cubre_parte", "condiciones": [{"resultado": "cumple", "cita": {"tipo": "oferta"}}]}
    assert kind(facts=ok, portal="garantia") == "cumple"
    assert kind(facts={"regla": "portal_cubre_parte",
                       "condiciones": [{"resultado": "cumple", "cita": None}]}, portal="garantia") == ""


def test_no_cumple_by_group_condition_or_cause():
    """REQ-247: grupo «no cumple», condición «no cumple» (modelo o final), o motivo cerrado."""
    assert kind(groups=[g(answer="no_cumple", located=())]) == "no_cumple"
    for field in ("resultado_modelo", "resultado"):
        assert kind(facts={"condiciones": [{field: "no_cumple"}]}) == "no_cumple"
    assert kind(outcome="no_cumple", doubt="") == ""  # ya determinado: no se clasifica


def _why(why):
    return {"condicion_verificada": {"por_que_no_se_sabe": why}}


def test_a_contradiction_blocks_and_is_never_evidence_for_no_cumple():
    """REQ-247, REQ-248: una contradicción registrada es no saber: sin evidencia a favor no es «no cumple»;
    con evidencia a favor tampoco hay inclinación; con un «no cumple» real y contradicción, bloquea."""
    marks = [{"doubt": "contradiccion"}] + [
        {"doubt": "sin_dato", "facts": _why(w)} for w in ("contradiccion", "lectura_contradice_condicion")]
    for mark in marks:
        assert kind(**mark) == ""
        e = evidence_of("no_determinado", mark["doubt"], mark.get("facts", {}), [])
        assert (e.for_no_cumple, e.for_cumple, e.blocked) == (False, False, e.blocked) and e.blocked
        assert kind(groups=[g()], **mark) == ""
        assert evidence_of("no_determinado", mark["doubt"], mark.get("facts", {}), [g()]).for_cumple
        assert kind(groups=[g(answer="no_cumple", located=())], **mark) == ""
    assert evidence_of("no_determinado", "contradiccion", {}, []).blocked == "contradiccion"
    assert evidence_of("no_determinado", "sin_dato", _why("lectura_contradice_condicion"),
                       []).blocked == "lectura_contradice_condicion"
    assert evidence_of("no_determinado", "sin_corroborar", {}, [g()]).blocked == ""


def test_a_real_no_cumple_without_evidence_for_cumple_is_probably_no_cumple():
    """REQ-247: un «no cumple» de grupo o de condición, sin contradicción ni evidencia a favor."""
    assert kind(groups=[g(answer="no_cumple", located=())]) == "no_cumple"
    assert kind(doubt="sin_dato", facts={"condiciones": [{"resultado": "no_cumple"}]}) == "no_cumple"


def test_a_no_consta_group_with_a_cite_is_not_evidence_for_cumple():
    """REQ-246: solo un grupo que respondió «cumple» es evidencia a favor; «no consta» con cita, no."""
    assert kind(groups=[g(answer="no_consta")]) == ""
    assert kind(groups=[g(answer=None)]) == ""


def test_portal_partial_needs_the_final_condition_to_be_cumple():
    """REQ-246: con la cita pero con la condición final distinta de «cumple», no hay evidencia."""
    facts = {"regla": "portal_cubre_parte",
             "condiciones": [{"resultado": "no_determinado", "resultado_modelo": "cumple",
                              "cita": {"tipo": "oferta"}}]}
    assert kind(facts=facts, portal="garantia") == ""


def test_a_group_whose_own_conditions_say_no_cumple_is_evidence_against():
    """REQ-248: el grupo dijo «cumple» pero una de SUS condiciones dio «no cumple»: los dos sentidos."""
    for field in ("resultado", "resultado_modelo"):
        group = GroupRead(0, "cumple", True, (CITE,), 0, ({field: "cumple"}, {field: "no_cumple"}))
        e = evidence_of("no_determinado", "sin_corroborar", {}, [group])
        assert (e.for_cumple, e.for_no_cumple) == (True, True) and inc.inclination(e) == ""
    ok = GroupRead(0, "cumple", True, (CITE,), 0, ({"resultado": "cumple"},))
    assert kind(groups=[ok]) == "cumple"


def test_evidence_in_both_directions_or_none_gives_no_inclination():
    """REQ-248: las dos evidencias, o ninguna, dejan el punto sin inclinación."""
    both = evidence_of("no_determinado", "sin_dato", {"condiciones": [{"resultado": "no_cumple"}]}, [g()])
    assert (both.for_cumple, both.for_no_cumple) == (True, True) and inc.inclination(both) == ""
    assert kind(groups=[g(answer="no_consta", located=())]) == ""
    assert kind() == ""


@pytest.mark.parametrize("outcome,doubt", [
    ("cumple", ""), ("no_cumple", ""), ("sin_documento", ""),
    ("no_determinado", "externo"), ("no_determinado", "pendiente_informe_tecnico"),
    ("no_determinado", "no_se_pudo_evaluar")])
def test_only_undetermined_points_that_do_not_wait_are_classified(outcome, doubt):
    """REQ-252: los ya determinados y los que esperan un documento (o no se pudieron evaluar) no cambian."""
    assert kind(outcome=outcome, doubt=doubt, groups=[g()]) == ""


def test_missing_fields_never_make_a_probable():
    """REQ-252: corrida vieja sin forma actual, `parsed` nulo, claves o citas ausentes: sin evidencia."""
    old = evidence_of("no_determinado", "sin_corroborar", {}, [g(derived=False)])
    assert (old.for_cumple, old.old_format) == (False, True) and inc.inclination(old) == ""
    assert kind(groups=[GroupRead(0)]) == ""
    assert kind(groups=[GroupRead(0, "cumple", True, None, None)]) == ""
    assert kind(facts={"condiciones": "x", "condicion_verificada": None}, groups=[]) == ""
    assert inc.inclination(None) == ""


def test_evidence_says_where_it_comes_from():
    """REQ-251: la evidencia guarda el grupo, el documento y la página de la primera cita ubicada."""
    e = evidence_of("no_determinado", "sin_corroborar", {},
                    [g(0, answer="no_consta", located=()), g(2, located=(CITE, CITE))])
    assert (e.cumple_group, e.cumple_document, e.cumple_page, e.cumple_cites) == (2, 7, 3, 2)
    assert evidence_of("no_determinado", "sin_dato", {"regla": "portal_cumple"}, [], "total").portal == "total"


def test_free_text_never_changes_the_classification():
    """REQ-252: cambiar cualquier texto libre no cambia la clasificación."""
    base = {"condiciones": [{"resultado": "cumple", "dato": "a", "condicion": "x"}], "razonamiento": "a",
            "falta": "uno"}
    other = {"condiciones": [{"resultado": "cumple", "dato": "NO CUMPLE", "condicion": "no cumple"}],
             "razonamiento": "contradicción, no cumple", "falta": "no cumple"}
    assert kind(facts=base, groups=[g()]) == kind(facts=other, groups=[g()]) == "cumple"
    assert kind(facts=base) == kind(facts=other) == ""


# --- El cargador en bloque y el informe, con la base --------------------------------------------


@pytest.fixture
def world(matrix, operator_user, evaluator_user, db):
    docs = {"o.pdf": ["Texto de la oferta inventado."]}
    offer = make_offer(matrix.procedure, operator_user, "Oferente", docs)
    request = am.Request.objects.create(
        procedure=matrix.procedure, matrix_version=matrix.version, offers=[offer.pk], requirements=None,
        cause=am.Cause.MATRIZ, requested_by=evaluator_user)
    run = am.Run.objects.create(
        request=request, offer=offer, matrix_version=matrix.version, number=1, channel=am.Channel.SCREEN,
        documents=[], norms={}, models_used={}, parameters={}, prompt_versions={})
    return type("World", (), {"matrix": matrix, "offer": offer, "run": run,
                              "requirements": list(matrix.version.requirements.order_by("number"))})


def make_result(world, requirement, outcome="no_determinado", doubt="sin_corroborar", facts=None):
    return am.Result.objects.create(run=world.run, offer=world.offer, requirement=requirement,
                                    outcome=outcome, doubt=doubt if outcome == "no_determinado" else "",
                                    facts=facts or {})


def make_step(world, requirement, index, parsed, *, purpose="grupo"):
    return am.Step.objects.create(run=world.run, offer=world.offer, requirement=requirement,
                                  purpose=purpose, group_index=index, parsed=parsed)


def parsed(answer="cumple", located=(CITE,), portal=(), derived="cumple"):
    out = {"resultado": answer, "citas_ubicadas": list(located), "citas_portal": list(portal)}
    if derived is not None:
        out["resultado_derivado"] = derived
    return out


def test_loader_uses_the_last_step_of_each_group_and_the_stored_fields(world):
    """REQ-246: el último intento de cada grupo manda; `resultado` y no el derivado."""
    first, second, third = world.requirements[:3]
    a = make_result(world, first)
    make_step(world, first, 0, parsed("no_cumple", located=()))          # intento viejo
    make_step(world, first, 0, parsed("cumple", derived="no_determinado"))  # el último: cumple (caso 6,1)
    b = make_result(world, second)
    make_step(world, second, 0, parsed("cumple"), purpose="contraste")  # no es un grupo
    c = make_result(world, third)
    make_step(world, third, 0, None)                                      # `parsed` nulo
    found = inc.of_results([a, b, c])
    assert [inc.inclination(found[r.pk]) for r in (a, b, c)] == ["cumple", "", ""]


def test_loader_marks_old_format_and_portal_evidence(world):
    """REQ-246: un grupo sin `resultado_derivado` no vale; el dato del Portal vale con su cita."""
    first, second = world.requirements[:2]
    a = make_result(world, first)
    make_step(world, first, 0, parsed(derived=None))
    b = make_result(world, second, facts={"regla": "portal_cumple"})
    am.Citation.objects.create(result=b, order=1, kind=am.CitationKind.PORTAL, text="dato inventado",
                               portal_item=_portal_item(world), portal_kind="total")
    found = inc.of_results([a, b])
    assert found[a.pk].old_format and inc.inclination(found[a.pk]) == ""
    assert inc.inclination(found[b.pk]) == "cumple" and found[b.pk].portal == "total"


def _portal_item(world, user=None):
    from evaluon.portal import models as pm

    link = pm.PortalLink.objects.create(url="https://portal.invalid/proceso",
                                        procedure=world.matrix.procedure, created_by=world.run.request.requested_by)
    page = pm.PortalPage.objects.create(link=link, exploration=1, kind="cuadro",
                                        url="https://portal.invalid/cuadro", sha256="a" * 64, content=b"x")
    proposal = pm.PortalProposal.objects.create(link=link, exploration=1, origin="importacion")
    return pm.PortalItem.objects.create(proposal=proposal, kind="oferta", key="o", payload={},
                                        content_sha256="b" * 64, page=page)


def test_loader_makes_a_fixed_number_of_queries(world, django_assert_num_queries):
    """REQ-252: las consultas no dependen de cuántos puntos haya."""
    reqs = world.requirements
    one = [make_result(world, reqs[0])]
    make_step(world, reqs[0], 0, parsed())
    with django_assert_num_queries(1):
        inc.of_results(one)
    more = []
    for r in reqs[1:]:
        more.append(make_result(world, r, doubt="duda"))
        make_step(world, r, 0, parsed())
        make_step(world, r, 1, parsed("no_consta", located=()))
    with django_assert_num_queries(1):
        inc.of_results(one + more)
    with django_assert_num_queries(0):
        inc.of_results([make_unsaved("cumple")])


def make_unsaved(outcome):
    return am.Result(pk=1, run_id=1, requirement_id=1, outcome=outcome, doubt="", facts={})


def test_loader_reads_without_writing(world):
    """REQ-252: es una lectura; la cuenta de filas no cambia."""
    r = make_result(world, world.requirements[0])
    make_step(world, world.requirements[0], 0, parsed())
    before = (am.Result.objects.count(), am.Step.objects.count())
    inc.of_results([r])
    assert (am.Result.objects.count(), am.Step.objects.count()) == before


def _portal_cite(world, result, order, kind_, item):
    am.Citation.objects.create(result=result, order=order, kind=am.CitationKind.PORTAL, text="dato inventado",
                               portal_item=item, portal_kind=kind_)


def test_loader_filters_portal_cites_by_class_and_takes_the_first(world):
    """REQ-246: la cita del Portal es la primera de clase Portal; una cita de la oferta no cuenta."""
    first, second = world.requirements[:2]
    item = _portal_item(world)
    a = make_result(world, first, facts={"regla": "portal_cumple"})
    _portal_cite(world, a, 2, "total", item)
    _portal_cite(world, a, 3, "cuit", item)
    b = make_result(world, second, facts={"regla": "portal_cumple"})  # sin cita del Portal
    found = inc.of_results([a, b])
    assert found[a.pk].portal == "total" and inc.inclination(found[a.pk]) == "cumple"
    assert inc.inclination(found[b.pk]) == ""


def test_loader_reads_the_conditions_of_the_group_without_more_queries(world, django_assert_num_queries):
    """REQ-248: la condición «no cumple» del propio grupo llega por la misma consulta."""
    r = world.requirements[0]
    a = make_result(world, r)
    step = parsed()
    step["condiciones"] = [{"resultado": "cumple"}, {"resultado": "no_cumple"}]
    make_step(world, r, 0, step)
    with django_assert_num_queries(1):
        found = inc.of_results([a])
    assert found[a.pk].for_cumple and found[a.pk].for_no_cumple and inc.inclination(found[a.pk]) == ""


def _report_lines(world):
    out = io.StringIO()
    call_command("medir_consistencia", procedimiento=world.matrix.procedure.number, stdout=out)
    return out.getvalue().splitlines()


def test_the_measurement_report_counts_probables_and_unclassified_without_text(world):
    """REQ-246 a REQ-248: el informe da las cifras y las listas de cada renglón y la suma cierra."""
    r = world.requirements
    n = [x.number for x in r]
    make_result(world, r[0]); make_step(world, r[0], 0, parsed())                         # probablemente cumple
    make_result(world, r[1], facts={"condiciones": [{"resultado": "no_cumple"}]})         # probablemente no cumple
    make_result(world, r[2], doubt="contradiccion")                                       # contradicción sin evidencia
    make_result(world, r[3], doubt="contradiccion"); make_step(world, r[3], 0, parsed())  # dos sentidos
    make_result(world, r[4]); make_step(world, r[4], 0, parsed(derived=None))             # formato anterior
    text = chr(10).join(_report_lines(world))
    offer = world.offer.number
    expected = [
        f"puntos Probablemente cumple: 1 (requisito, oferta) [({n[0]}, {offer})] (regla probables-v1)",
        f"puntos Probablemente no cumple: 1 (requisito, oferta) [({n[1]}, {offer})]",
        "puntos Para revisar sin inclinación: 3",
        f"  sin evidencia: 0 (requisito, oferta) []",
        f"  evidencia en los dos sentidos: 1 (requisito, oferta) [({n[3]}, {offer})]",
        f"  de formato anterior (corrida sin la forma actual): 1 (requisito, oferta) [({n[4]}, {offer})]",
        f"  contradicción registrada, sin evidencia: 1 (requisito, oferta) [({n[2]}, {offer})]",
    ]
    for line in expected:
        assert f"] {line}" in text, line
    # Con siete estados, «Para revisar» de la pantalla son solo los puntos sin inclinación (3); los probables van aparte.
    assert "puntos «Para revisar» (la cuenta de la pantalla): 3" in text
