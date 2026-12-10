"""T-483 (spec 033 y 034; REQ-243, REQ-246): la evidencia de un resultado de una evaluación derivada (segunda
lectura externa) se lee de la evaluación de ORIGEN, que es donde están los pasos de lectura. Datos inventados."""

import pytest

from evaluon.assessment import inclination as inc
from evaluon.assessment import models as am
from tests.assessment.test_inclination import make_result, make_step, parsed, world  # noqa: F401

pytestmark = pytest.mark.django_db

VERIFICADOR = {"verificador": {"respuesta": "parcial", "falta": "falta comprobar la firma",
                               "antes": {"resultado": "cumple"}}}


def derive(world, source_run, requirement, source_result, *, facts=None, parameters=None, number=None):  # noqa: F811
    """Una evaluación derivada parcial de `source_run` con el punto `requirement` sin corroborar."""
    run = am.Run.objects.create(
        request=source_run.request, offer=world.offer, matrix_version=world.matrix.version,
        number=number or (source_run.number + 1), channel=am.Channel.SCREEN, documents=[], norms={},
        models_used={}, prompt_versions={},
        parameters=parameters if parameters is not None else {
            "derivada_de": {"evaluacion": source_run.pk, "numero": source_run.number}, "parcial": True})
    result = am.Result.objects.create(
        run=run, offer=world.offer, requirement=requirement, outcome="no_determinado",
        doubt="sin_corroborar", facts=facts if facts is not None else dict(VERIFICADOR), previous=source_result)
    return run, result


def test_a_derived_result_reads_the_evidence_of_its_origin_run(world):  # noqa: F811
    """REQ-243, REQ-246: el paso de lectura está en la evaluación de origen; el resultado derivado es
    «probablemente cumple» y `facts.verificador` no cuenta como evidencia ni a favor ni en contra."""
    req = world.requirements[0]
    origin = make_result(world, req, outcome="cumple")
    make_step(world, req, 0, parsed())
    _, derived = derive(world, world.run, req, origin)
    evidence = inc.of_results([derived])[derived.pk]
    assert inc.inclination(evidence) == "cumple"
    assert (evidence.cumple_document, evidence.cumple_page) == (7, 3)
    assert not evidence.for_no_cumple


def test_a_derived_of_a_derived_follows_the_chain(world):  # noqa: F811
    """REQ-243: una derivada de una derivada sigue la cadena hasta la evaluación con los pasos."""
    req = world.requirements[0]
    origin = make_result(world, req, outcome="cumple")
    make_step(world, req, 0, parsed())
    run2, middle = derive(world, world.run, req, origin)
    _, last = derive(world, run2, req, middle, number=3)
    assert inc.inclination(inc.of_results([last])[last.pk]) == "cumple"


def test_a_broken_chain_or_an_origin_without_steps_gives_no_inclination(world):  # noqa: F811
    """REQ-243: sin poder seguir la cadena, o sin pasos en el origen, no hay evidencia y no hay error."""
    first, second, third, fourth = world.requirements[:4]
    # Origen sin pasos de lectura.
    origin = make_result(world, first, outcome="cumple")
    _, no_steps = derive(world, world.run, first, origin)
    # Cadena rota: apunta a una evaluación que no existe.
    _, broken = derive(world, world.run, second, make_result(world, second, outcome="cumple"),
                       parameters={"derivada_de": {"evaluacion": 999999}, "parcial": True}, number=3)
    make_step(world, second, 0, parsed())
    # Una vuelta no se puede guardar (las evaluaciones no se modifican): se cubre con `origin_run_ids` abajo.
    loop = make_result(world, third, outcome="cumple")
    # Sin la clave `evaluacion` válida.
    _, nothing = derive(world, world.run, fourth, make_result(world, fourth, outcome="cumple"),
                        parameters={"derivada_de": "x"}, number=5)
    found = inc.of_results([no_steps, broken, loop, nothing])
    assert [inc.inclination(found[r.pk]) for r in (no_steps, broken, loop, nothing)] == ["", "", "", ""]


def test_a_contradiction_in_the_origin_steps_gives_no_inclination(world):  # noqa: F811
    """REQ-243, REQ-246: un grupo del origen que dice «no cumple» junto al que dice «cumple» son los dos
    sentidos; la derivada queda sin inclinación (y con una condición «no cumple» del resultado, igual)."""
    first, second = world.requirements[:2]
    origin = make_result(world, first, outcome="cumple")
    make_step(world, first, 0, parsed())
    make_step(world, first, 1, parsed("no_cumple"))
    _, both = derive(world, world.run, first, origin)
    other = make_result(world, second, outcome="cumple")
    make_step(world, second, 0, parsed())
    against = {**VERIFICADOR, "condiciones": [{"condicion": "x", "resultado_modelo": "no_cumple"}]}
    _, cond = derive(world, world.run, second, other, facts=against, number=3)
    found = inc.of_results([both, cond])
    assert [inc.inclination(found[r.pk]) for r in (both, cond)] == ["", ""]


def test_the_verifier_answer_is_neither_for_nor_against(world):  # noqa: F811
    """REQ-243: sin pasos de lectura en el origen, `facts.verificador` solo no arma un probable."""
    req = world.requirements[0]
    origin = make_result(world, req, outcome="cumple")
    _, derived = derive(world, world.run, req, origin)
    evidence = inc.of_results([derived])[derived.pk]
    assert not evidence.for_cumple and not evidence.for_no_cumple


def test_a_normal_run_is_read_as_before(world):  # noqa: F811
    """No cambia nada para resultados de evaluaciones que no son derivadas: sin consulta de más."""
    req = world.requirements[0]
    plain = make_result(world, req)
    make_step(world, req, 0, parsed())
    assert inc.inclination(inc.of_results([plain])[plain.pk]) == "cumple"


def test_the_queries_do_not_grow_with_the_number_of_derived_results(world, django_assert_num_queries):  # noqa: F811
    """REQ-252: las consultas son las mismas con uno o con todos los resultados derivados, aunque
    cuelguen de varias evaluaciones distintas."""
    reqs = world.requirements
    results = []
    for number, req in enumerate(reqs[:6], start=2):
        origin = make_result(world, req, outcome="cumple")
        make_step(world, req, 0, parsed())
        results.append(derive(world, world.run, req, origin, number=number)[1])
    # Una cadena de dos niveles más: la cantidad de consultas depende de la profundidad, no de los resultados.
    with django_assert_num_queries(3):  # corridas (un nivel), corridas (el origen) y pasos
        inc.of_results(results[:1])
    with django_assert_num_queries(3):
        found = inc.of_results(results)
    assert all(inc.inclination(found[r.pk]) == "cumple" for r in results)


def test_origin_run_ids_of_plain_missing_and_derived_runs(world):  # noqa: F811
    """REQ-243: una evaluación normal es su propio origen; una que no existe o una cadena rota, `None`."""
    req = world.requirements[0]
    run, _ = derive(world, world.run, req, make_result(world, req, outcome="cumple"))
    assert inc.origin_run_ids({world.run.pk, run.pk, 999999}) == {
        world.run.pk: world.run.pk, run.pk: world.run.pk, 999999: None}
