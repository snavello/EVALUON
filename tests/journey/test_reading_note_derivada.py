"""T-483 (spec 033; REQ-243): lo leído de un resultado de una evaluación derivada (segunda lectura externa) se
lee de los pedidos de la evaluación de ORIGEN; no dice que «no quedó registrado cuáles se leyeron». Datos
inventados."""

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from evaluon.assessment import models as am
from evaluon.journey import reading_note
from tests.assessment.test_inclination import make_result, parsed, world  # noqa: F401

pytestmark = pytest.mark.django_db

DOCUMENTS = [{"document": 7, "title": "oferta.pdf", "pages": 6, "unread_pages": []}]


def _derived(world, req, origin):  # noqa: F811
    run = am.Run.objects.create(
        request=world.run.request, offer=world.offer, matrix_version=world.matrix.version, number=2,
        channel=am.Channel.SCREEN, documents=DOCUMENTS, norms={}, models_used={}, prompt_versions={},
        parameters={"derivada_de": {"evaluacion": world.run.pk, "numero": 1}, "parcial": True})
    return am.Result.objects.create(run=run, offer=world.offer, requirement=req, outcome="no_determinado",
                                    doubt="sin_corroborar", previous=origin)


def _origin(world, req):  # noqa: F811
    origin = make_result(world, req, outcome="cumple")
    am.Step.objects.create(run=world.run, offer=world.offer, requirement=req, purpose="grupo", group_index=0,
                           parsed=parsed(), documents=[{"document": 7, "tokens": 5, "pages": [1, 2]}])
    return origin


def test_a_derived_result_reads_the_documents_of_its_origin_run(world):  # noqa: F811
    """REQ-243: las páginas leídas salen de la evaluación de origen."""
    req = world.requirements[0]
    derived = _derived(world, req, _origin(world, req))
    note = reading_note.notes_for([derived])[derived.pk]
    assert "no quedó registrado cuáles" not in note
    assert "«oferta.pdf» (páginas 1 a 2)" in note
    assert reading_note.steps_for([derived])[(derived.run_id, req.pk)]


def test_a_normal_result_costs_one_query_for_the_reading_requests(world):  # noqa: F811
    """REQ-243: sin evaluación derivada no se agrega ninguna consulta."""
    req = world.requirements[0]
    result = _origin(world, req)
    result = am.Result.objects.select_related("run").get(pk=result.pk)
    with CaptureQueriesContext(connection) as queries:
        reading_note.steps_for([result])
    assert len(queries) == 1
