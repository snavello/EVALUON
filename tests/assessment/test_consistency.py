"""Guion de consistencia entre ofertas y línea de base (REQ-233 a REQ-235, REQ-237, REQ-238, REQ-239;
T-461). Datos inventados escritos en el propio test (P4). Solo lectura: la salida trae cifras y claves."""

import io
from types import SimpleNamespace

import pytest
from django.apps import apps
from django.core.management import call_command

from evaluon.assessment import consistency as c
from evaluon.assessment import models as am
from evaluon.assessment.consistency import Point
from tests.offers.conftest import make_offer


def pt(req, offer, outcome="cumple", **fields):
    return Point(requirement=req, offer=offer, outcome=outcome, **fields)


# --- La definición de cada causa, con datos cerrados ------------------------------------------


@pytest.mark.parametrize("fields,expected", [
    (dict(outcome="no_determinado", doubt="externo", rule="externo_modelo"), c.EXTERNO_MODELO),
    (dict(outcome="no_determinado", doubt="sin_dato", rule="presentacion_fisica_sin_marca"),
     c.PRESENTACION),
    (dict(outcome="no_determinado", doubt="sin_dato", rule="condicion_sin_determinar",
          condition_why="cita_sin_respuesta"), c.NO_CONSTA),
    (dict(outcome="no_determinado", doubt="sin_dato", rule="condicion_sin_determinar",
          condition_why="citas_sin_ubicar"), c.NO_CONSTA),
    (dict(outcome="cumple", condition_answer="no_se_da"), c.CONDICION_FRENADA),
    (dict(outcome="no_determinado", doubt="sin_corroborar"), c.SEGUNDA_LECTURA),
])
def test_each_cause_is_recognised_from_closed_data(fields, expected):
    """REQ-239: la causa sale de `regla`, `doubt` y los campos cerrados de la condición."""
    assert c.cause_of(pt(1, 1, **fields)) == expected


@pytest.mark.parametrize("fields", [
    dict(outcome="no_determinado", doubt="sin_dato", rule="condicion_sin_determinar",
         condition_why="contradiccion"),
    dict(outcome="cumple", rule="condicion_no_se_da", applies=False, condition_answer="no_se_da"),
    dict(outcome="no_determinado", doubt="lectura_incompleta", condition_answer="no_se_da"),
    dict(outcome="cumple"),
    dict(outcome="sin_documento", doubt=""),
])
def test_other_points_have_no_cause(fields):
    """REQ-234: la contradicción, un «No aplica» ya decidido, la lectura incompleta y la ausencia de
    documentos no son causas del ADR-0104."""
    assert c.cause_of(pt(1, 1, **fields)) == c.NO_CAUSE


def test_a_cited_article_is_a_cause_only_when_nothing_else_applies():
    """REQ-238: el artículo citado es la última causa; una anterior gana."""
    assert c.cause_of(pt(1, 1), cites_article=True) == c.ARTICULO
    other = pt(1, 1, "no_determinado", doubt="sin_corroborar")
    assert c.cause_of(other, cites_article=True) == c.SEGUNDA_LECTURA


# --- Qué requisitos cuentan --------------------------------------------------------------------


POINTS = [
    # R1: difiere por la causa «no consta».
    pt(1, 1, "no_determinado", doubt="sin_dato", rule="condicion_sin_determinar",
       condition_why="cita_sin_respuesta"),
    pt(1, 2, applies=False, rule="condicion_no_se_da", condition_answer="no_se_da"),
    pt(1, 3, applies=False, rule="condicion_no_se_da", condition_answer="no_se_da"),
    # R2: difiere solo porque las ofertas traen documentos distintos: no cuenta.
    pt(2, 1, "cumple", cited=True, verified=True),
    pt(2, 2, "sin_documento"),
    pt(2, 3, "cumple", cited=True, verified=True),
    # R3: una causa, pero el resultado es igual en las tres ofertas: no cuenta.
    pt(3, 1, "no_determinado", doubt="sin_corroborar"),
    pt(3, 2, "no_determinado", doubt="sin_corroborar"),
    pt(3, 3, "no_determinado", doubt="sin_corroborar"),
    # R4: difiere y una oferta salió por la marca de presentación.
    pt(4, 1, "no_determinado", doubt="sin_dato", rule="presentacion_fisica_sin_marca"),
    pt(4, 2, "cumple", cited=True, verified=True),
    pt(4, 3, "cumple", cited=True),
    # R5: cita un artículo y difiere.
    pt(5, 1, "cumple", cited=True, verified=True),
    pt(5, 2, "no_cumple", cited=True),
    pt(5, 3, "cumple", cited=True, verified=True),
]


def test_requirement_that_differs_by_a_cause_counts_and_one_by_other_documents_does_not():
    """REQ-233 a REQ-235: cuenta el que difiere con un punto por una causa; no el que difiere solo por
    documentos distintos ni el que tiene causa pero da lo mismo en todas."""
    report = c.build_report(POINTS, article_requirements={5})
    assert report["requisitos_difieren_por_forma"] == [1, 4, 5]
    assert report["requisitos_difieren_sin_articulo"] == [1, 4]
    assert report["requisitos_que_citan_articulo"] == [5]


def test_counts_by_cause_add_up_to_the_points():
    """REQ-239: el conteo por causa (más «sin causa») suma lo mismo que los puntos de esos requisitos."""
    report = c.build_report(POINTS, article_requirements={5})
    by_cause = report["puntos_por_causa"]
    assert sum(by_cause.values()) == report["puntos_en_esos_requisitos"] == 9
    assert by_cause[c.NO_CONSTA] == 1 and by_cause[c.PRESENTACION] == 1
    assert by_cause[c.ARTICULO] == 3  # el requisito 5 no tiene otra causa: sus tres puntos
    assert report["requisitos_por_causa"][c.NO_CONSTA] == [1]


def test_para_revisar_and_cumple_without_second_reading_are_counted():
    """REQ-239: «Para revisar» y «Cumple» con cita sin segunda lectura (un «No aplica» no cuenta)."""
    report = c.build_report(POINTS)
    assert report["puntos_para_revisar"] == 5
    assert report["cumple_sin_segunda_lectura"] == [(4, 3), (5, 2 + 0)] or \
        report["cumple_sin_segunda_lectura"] == [(4, 3)]
    assert (1, 2) not in report["cumple_sin_segunda_lectura"]


def test_cumple_by_a_rule_the_second_reading_skips_is_not_counted():
    """REQ-239: un «Cumple» de una regla que la segunda lectura no revisa no «correspondía»."""
    assert c.is_unverified_cumple(pt(1, 1, cited=True))
    assert not c.is_unverified_cumple(pt(1, 1, cited=True, rule="firma_presente"))
    assert not c.is_unverified_cumple(pt(1, 1, cited=True, verified=True))
    assert not c.is_unverified_cumple(pt(1, 1, cited=False))


# --- Artículos citados -------------------------------------------------------------------------


def test_article_with_a_norm_of_number_and_year_is_recognised():
    """REQ-238: «artículo 7, inciso m» de una norma con número y año; el año de dos cifras se
    completa. Un artículo del pliego o una norma sin número no es una cita con norma."""
    found, unnamed = c.article_citations(
        "Según el artículo 7, inciso m, del Decreto N.º 1030/2016 deberá presentar el certificado. "
        "Ver art. 12 de la Disposición 297/03. Conforme al artículo 4 del presente pliego. "
        "Lo dispuesto en el artículo 9 del Reglamento del Régimen de Contrataciones.")
    assert [(f.article, f.inciso, f.norm_type, f.norm_number, f.norm_year) for f in found] == [
        ("7", "m", "decreto", "1030", 2016), ("12", "", "disposicion", "297", 2003)]
    assert unnamed == 1


def test_a_cited_article_in_another_sentence_is_not_attached_to_the_norm():
    """REQ-238: la norma tiene que estar en la misma oración que el artículo."""
    found, _ = c.article_citations("Ver artículo 5 de este pliego. Decreto 1030/2016 rige el resto.")
    assert found == []


# --- Comparación entre corridas ---------------------------------------------------------------


def test_comparison_goes_by_requirement_and_offer_number_not_by_id():
    """REQ-239: los puntos se emparejan por número de requisito y de oferta; se informan los que
    cambian, los que están en una sola corrida y los requisitos con otro texto citado."""
    base = [pt(1, 1, "no_determinado", doubt="sin_dato", quote_key="a"),
            pt(1, 2, quote_key="a"), pt(2, 1, quote_key="b"), pt(3, 1, quote_key="c")]
    new = [pt(1, 1, applies=False, quote_key="a"), pt(1, 2, quote_key="a"),
           pt(2, 1, quote_key="otra"), pt(4, 1, quote_key="d")]
    result = c.compare(base, new)
    assert result["puntos_comparados"] == 3
    assert result["cambiaron"] == [((1, 1), "no_determinado/sin_dato", "no_aplica")]
    assert result["solo_en_la_partida"] == [(3, 1)] and result["solo_en_la_nueva"] == [(4, 1)]
    assert result["requisitos_con_otro_texto_citado"] == [2]


# --- El comando: solo lectura y sin texto de documentos -----------------------------------------

SECRET = "Texto inventado que no debe salir del comando."


@pytest.fixture
def evaluated(matrix, operator_user, evaluator_user, db):
    """Dos ofertas evaluadas sobre dos requisitos de la matriz del caso chico, con una explicación y
    un oferente con texto reconocible, y una decisión de la Comisión."""
    docs = {"o.pdf": ["Texto de la oferta inventado."]}
    offers = [make_offer(matrix.procedure, operator_user, f"Oferente reservado {i}", docs)
              for i in (1, 2)]
    first, second = list(matrix.version.requirements.order_by("number"))[:2]
    request = am.Request.objects.create(
        procedure=matrix.procedure, matrix_version=matrix.version, offers=[o.pk for o in offers],
        requirements=None, cause=am.Cause.MATRIZ, requested_by=evaluator_user)
    results = []
    for number, offer in enumerate(offers, start=1):
        run = am.Run.objects.create(
            request=request, offer=offer, matrix_version=matrix.version, number=1,
            channel=am.Channel.SCREEN, documents=[], norms={}, models_used={}, parameters={},
            prompt_versions={})
        results.append(am.Result.objects.create(
            run=run, offer=offer, requirement=first, explanation=SECRET,
            outcome="no_determinado" if number == 1 else "cumple",
            doubt="sin_dato" if number == 1 else "",
            facts={"regla": "presentacion_fisica_sin_marca"} if number == 1 else {}))
        # El segundo requisito da lo mismo en las dos ofertas.
        am.Result.objects.create(run=run, offer=offer, requirement=second, outcome="cumple",
                                 explanation=SECRET)
    am.Decision.objects.create(result=results[0], action=am.Action.CONFIRMAR, user=evaluator_user,
                               event=_event(evaluator_user))
    return SimpleNamespace(procedure=matrix.procedure, request=request, first=first)


def _event(user):
    from evaluon.audit import services as audit
    from evaluon.audit.models import Channel, EventType, Outcome

    return audit.record(EventType.EVAL_DECISION, outcome=Outcome.OK, channel=Channel.SCREEN,
                        user=user)


def _rows():
    return {model._meta.label: model.objects.count() for model in apps.get_models()}


def run_command(procedure):
    out = io.StringIO()
    call_command("medir_consistencia", procedimiento=procedure.number, stdout=out)
    return out.getvalue()


def test_command_counts_the_causes_and_the_commission_decisions(evaluated):
    """REQ-233: el comando informa el requisito que difiere y su causa, las decisiones de la Comisión
    y que el procedimiento no tiene página del Portal."""
    text = run_command(evaluated.procedure)
    assert "requisitos que difieren por la forma de decidir: 1 [" in text
    assert "causa presentacion_sin_marca: 1 puntos" in text
    assert "decisiones de la Comisión sobre el procedimiento: 1" in text
    assert "página del Portal guardada: no" in text


def test_command_writes_nothing(evaluated):
    """REQ-239: el comando no escribe nada: la cuenta de filas de todas las tablas es la misma."""
    before = _rows()
    run_command(evaluated.procedure)
    assert _rows() == before


def test_command_output_has_no_document_text_nor_bidder_names(evaluated):
    """P4: la salida lleva cifras y claves, nunca la explicación del modelo ni el oferente."""
    text = run_command(evaluated.procedure)
    assert SECRET not in text and "Oferente reservado" not in text
    assert "oferta inventado" not in text


def test_command_compares_against_a_starting_run_by_number(evaluated):
    """REQ-239: con `--partida`, compara por número de requisito y de oferta."""
    out = io.StringIO()
    call_command("medir_consistencia", procedimiento=evaluated.procedure.number,
                 pedido=evaluated.request.pk, partida=evaluated.request.pk, stdout=out)
    text = out.getvalue()
    assert "[comparación] puntos comparados 4, cambiaron 0" in text


def test_command_refuses_a_procedure_without_results(matrix):
    """REQ-239: sin resultados guardados no inventa una cifra."""
    from django.core.management.base import CommandError

    with pytest.raises(CommandError):
        run_command(matrix.procedure)


def test_unit_lengths_finds_the_article_and_its_inciso_in_the_norm_base(evaluator_user, db):
    """REQ-238: el largo de la unidad más profunda citada (inciso si lo hay), o `None` si la norma no
    está en la base; sirve para confirmar el tope de `NORM_UNIT_MAX_CHARS`."""
    from tests.norms.test_schema import make_document, make_norm, make_reading, make_unit

    norm = make_norm(evaluator_user, norm_type="decreto", number="555", year=2016,
                     citation="Decreto 555/2016")
    document = make_document(norm, evaluator_user, in_use=True, version_number=1)
    reading = make_reading(document, evaluator_user)
    article = make_unit(reading, number="7", key="art-7", text="x" * 300)
    make_unit(reading, unit_type="inciso", number="m", key="art-7-m", parent=article,
              text="y" * 120, order=2)
    cites = {3: [c.ArticleCitation("7", "m", "decreto", "555", 2016),
                 c.ArticleCitation("7", "", "decreto", "555", 2016),
                 c.ArticleCitation("2", "", "decreto", "555", 2016),
                 c.ArticleCitation("1", "", "ley", "11", 2000)]}
    assert [row[-1] for row in c.unit_lengths(cites)] == [120, 300, None, None]
