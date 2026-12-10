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
       condition_why="cita_sin_respuesta", screen="revisar"),
    pt(1, 2, applies=False, rule="condicion_no_se_da", condition_answer="no_se_da"),
    pt(1, 3, applies=False, rule="condicion_no_se_da", condition_answer="no_se_da"),
    # R2: difiere solo porque las ofertas traen documentos distintos: no cuenta.
    pt(2, 1, "cumple", second="paso"),
    pt(2, 2, "sin_documento"),
    pt(2, 3, "cumple", second="paso"),
    # R3: una causa, pero el resultado es igual en las tres ofertas: no cuenta.
    pt(3, 1, "no_determinado", doubt="sin_corroborar", screen="revisar"),
    pt(3, 2, "no_determinado", doubt="sin_corroborar", screen="revisar"),
    pt(3, 3, "no_determinado", doubt="sin_corroborar", screen="revisar"),
    # R4: difiere y una oferta salió por la marca de presentación.
    pt(4, 1, "no_determinado", doubt="sin_dato", rule="presentacion_fisica_sin_marca",
       screen="revisar"),
    pt(4, 2, "cumple", second="paso"),
    pt(4, 3, "cumple", second="debia_y_no_paso"),
    # R5: cita un artículo y difiere.
    pt(5, 1, "cumple", second="paso"),
    pt(5, 2, "no_cumple"),
    pt(5, 3, "cumple", second="requisito_externo"),
    # R6: un punto que espera la hoja de compliance: no es «Para revisar» en la pantalla.
    pt(6, 1, "no_determinado", doubt="externo", screen="espera"),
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
    """REQ-239: «Para revisar» como la pantalla (lo que espera un documento no cuenta) y los «Cumple»
    que debían pasar por la segunda lectura y no pasaron, aparte de los exceptuados por la puerta."""
    report = c.build_report(POINTS)
    assert report["puntos_para_revisar"] == 5
    assert report["cumple_sin_segunda_lectura"] == [(4, 3)]
    assert report["cumple_exceptuados_por_la_puerta"] == {
        **{reason: [] for reason in c._GATE_REASONS}, "requisito_externo": [(5, 3)]}


def test_the_main_figure_is_the_one_without_the_cited_article_and_the_other_is_labelled():
    """REQ-238: la línea principal es la que se compara con los 8 de partida (sin el artículo citado);
    la que cuenta el artículo va aparte y rotulada."""
    lines = c.render(c.build_report(POINTS, article_requirements={5}), label="x")
    assert lines[1].startswith("[x] requisitos que difieren por la forma de decidir (sin contar el "
                               "artículo citado")
    assert lines[1].endswith("2 [1, 4]")
    assert lines[2].startswith("[x] aparte, contando también el artículo citado: 3 [1, 4, 5]")


def test_condition_blocked_needs_the_point_to_not_be_not_applicable_by_another_rule():
    """REQ-235: un punto «No aplica» (`facts.aplica` falso) por una regla distinta de
    `condicion_no_se_da` no es una condición frenada aunque la respuesta sea `no_se_da`."""
    point = pt(1, 1, applies=False, rule="otra_regla", condition_answer="no_se_da")
    assert c.cause_of(point) == c.NO_CAUSE
    assert c.cause_of(pt(1, 1, condition_answer="no_se_da")) == c.CONDICION_FRENADA


def test_a_single_point_requirement_never_differs():
    """REQ-239: con una sola oferta no hay diferencia entre ofertas."""
    report = c.build_report([pt(1, 1, "no_determinado", doubt="sin_corroborar", screen="revisar")])
    assert report["requisitos_difieren_por_forma"] == []
    assert report["puntos_para_revisar"] == 1


@pytest.mark.parametrize("reason", [
    "documento_identidad", "documento_tributario", "documento_previsional", "documento_sanciones",
    "documento_dudoso", "documento_sin_clasificar", "decidido_por_la_comision"])
def test_the_reasons_the_class_or_the_commission_impose_are_reported_apart_and_do_not_count(reason):
    """REQ-240, REQ-243, REQ-245 (T-481, umbral 3): un «Cumple» que la segunda lectura no revisa porque su
    documento citado es de clase reservada, dudoso o sin clasificar, o porque la Comisión ya decidió, se
    informa aparte con su motivo y NO cuenta como «debía pasar y no pasó»."""
    result = SimpleNamespace(outcome="cumple", facts={})
    assert c.second_reading_of(result, reason) == reason
    point = pt(1, 1, second=c.second_reading_of(result, reason))
    assert not c.is_unverified_cumple(point)
    report = c.build_report([point])
    assert report["cumple_sin_segunda_lectura"] == []
    assert report["cumple_exceptuados_por_la_puerta"][reason] == [(1, 1)]
    lines = chr(10).join(c.render(report, label="x"))
    assert f"motivo {reason}: 1" in lines


def test_a_cumple_already_read_counts_as_passed_and_one_that_the_gate_never_lets_through_does_not():
    """REQ-239, REQ-245 (T-481): con `facts.verificador` pasó aunque la decisión previa diga
    `ya_tuvo_segunda_lectura`; `sin_autorizacion` (que solo existe dentro de una evaluación) no es un
    motivo que informe esta medición."""
    done = SimpleNamespace(outcome="cumple", facts={"verificador": {"respuesta": "si"}})
    assert c.second_reading_of(done, "ya_tuvo_segunda_lectura") == "paso"
    assert c.second_reading_of(SimpleNamespace(outcome="cumple", facts={}), "sin_autorizacion") == ""


def test_cumple_by_a_rule_the_second_reading_skips_is_not_counted():
    """REQ-239: un «Cumple» de una regla que la segunda lectura no revisa no «correspondía»."""
    assert c.is_unverified_cumple(pt(1, 1, second="debia_y_no_paso"))
    assert not c.is_unverified_cumple(pt(1, 1, second="paso"))
    assert not c.is_unverified_cumple(pt(1, 1, second="documento_compliance"))
    assert not c.is_unverified_cumple(pt(1, 1))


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
    assert "la cifra que se compara con los 8 de partida): 1 [" in text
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


def test_unit_lengths_searches_body_and_annexes_and_labels_each_result(evaluator_user, db):
    """REQ-238: la norma se busca por tipo normalizado, número y año; se recorren el cuerpo y los anexos
    en uso. Resultados rotulados: existe (inciso si existe), artículo sin ese inciso, artículo no
    hallado, norma no cargada y ambigua (artículo en dos documentos)."""
    from tests.norms.test_schema import make_document, make_norm, make_reading, make_unit

    norm = make_norm(evaluator_user, norm_type="decreto", number="555", year=2016,
                     citation="Decreto 555/2016")
    body = make_document(norm, evaluator_user, in_use=True, version_number=1)
    annex = make_document(norm, evaluator_user, in_use=True, version_number=1, part="anexo",
                          file_sha256="b" * 64)
    old = make_document(norm, evaluator_user, in_use=False, file_sha256="c" * 64)
    body_reading = make_reading(body, evaluator_user)
    annex_reading = make_reading(annex, evaluator_user)
    make_unit(make_reading(old, evaluator_user), number="9", key="art-9", text="z" * 50)
    article = make_unit(annex_reading, number="7", key="art-7", text="x" * 300)
    make_unit(annex_reading, unit_type="inciso", number="m", key="art-7-m", parent=article,
              text="y" * 120, order=2)
    make_unit(body_reading, number="3", key="art-3", text="w" * 80)
    make_unit(body_reading, number="5", key="art-5", text="a" * 10)
    make_unit(annex_reading, number="5", key="art-5", text="b" * 20)

    def cite(article, inciso="", kind="Decreto", number="555", year=2016):
        return c.ArticleCitation(article, inciso, kind.lower(), number, year)

    cites = {1: [cite("7", "m"), cite("7", "z"), cite("7"), cite("3"), cite("99"),
                 cite("5"), cite("1", kind="ley", number="11", year=2000), cite("9")]}
    assert [row[5:] for row in c.unit_lengths(cites)] == [
        ("existe", 120), ("articulo_sin_ese_inciso", 300), ("existe", 300), ("existe", 80),
        ("articulo_no_hallado", None), ("ambigua", None), ("norma_no_cargada", None),
        ("articulo_no_hallado", None)]  # el art. 9 está solo en un documento que no está en uso


# --- La corrida vigente, la cuenta de la pantalla y la segunda lectura (con base) ---------------


def _later_run(base, offer, number, **fields):
    """Una evaluación más reciente de la oferta, en un pedido nuevo, con un resultado del requisito."""
    request = am.Request.objects.create(
        procedure=base.procedure, matrix_version=base.request.matrix_version, offers=[offer.pk],
        requirements=None, cause=am.Cause.MATRIZ, requested_by=base.request.requested_by)
    run = am.Run.objects.create(
        request=request, offer=offer, matrix_version=base.request.matrix_version, number=number,
        channel=am.Channel.SCREEN, documents=[], norms={}, models_used={}, parameters={},
        prompt_versions={})
    result = am.Result.objects.create(run=run, offer=offer, requirement=base.first, **fields)
    return request, result


def test_snapshot_takes_the_latest_evaluation_of_each_pair_unless_a_request_is_given(evaluated):
    """REQ-239: la corrida vigente es la evaluación más reciente del par; con `request_id`, la de ese
    pedido. La comparación entre las dos ve el cambio."""
    offer = evaluated.first.assessment_results.first().offer
    request, _ = _later_run(evaluated, offer, 2, outcome="cumple")
    now, _texts = c.snapshot(evaluated.procedure)
    then, _texts = c.snapshot(evaluated.procedure, evaluated.request.pk)
    assert {(p.requirement, p.offer): p.outcome for p in now}[(1, offer.number)] == "cumple"
    assert {(p.requirement, p.offer): p.outcome for p in then}[(1, offer.number)] == "no_determinado"
    assert len(now) == len(then) == 4
    assert len(c.snapshot(evaluated.procedure, request.pk)[0]) == 1
    assert [x[1:] for x in c.compare(then, now)["cambiaron"]
            if x[0] == (1, offer.number)] == [("no_determinado/sin_dato", "cumple")]


def test_para_revisar_is_the_same_number_as_the_screen_count(evaluated, evaluator_user):
    """REQ-239 (umbral 2): «Para revisar» sale de la cuenta única de la pantalla: un punto que espera la
    hoja de compliance no cuenta y la decisión de la Comisión sí se aplica."""
    from evaluon.journey import cuenta

    offers = list(evaluated.procedure.offers.order_by("number"))
    _later_run(evaluated, offers[1], 2, outcome="no_determinado", doubt="externo")
    points, _texts = c.snapshot(evaluated.procedure)
    shown = cuenta.of_procedure(evaluator_user, evaluated.procedure)
    # La pantalla cuenta como «Para revisar» también los requisitos sin resultado (la matriz entera);
    # en una corrida completa no hay; acá se comparan los puntos que tienen resultado.
    with_result = [p for p in shown.puntos if p.celda.result is not None]
    assert (c.build_report(points)["puntos_para_revisar"]
            == sum(1 for p in with_result if p.estado == "revisar") == 1)
    assert sum(1 for p in with_result if p.estado == "espera") == 1


ON = {"externo": {"verificador": {"modo": "directo"}}}


def _classified(rows, kind="otro"):
    """El documento citado, con su clase vigente (la decisión previa solo deja pasar `otro`)."""
    from evaluon.second_pass import classify
    from evaluon.second_pass import models as sp

    version, sha = classify.instruction()
    return sp.DocumentClass.objects.create(
        document=rows.document, reading=rows.reading, kind=kind,
        reason=sp.ClassReason.OTRO_CONFIRMADO if kind == "otro" else sp.ClassReason.CLASE_EXCLUIDA,
        windows=[], instruction_version=version, instruction_sha256=sha, model="modelo-inventado")


def _cumple_run(rows, number, *, parameters, facts):
    """Una evaluación más del mismo par con un «Cumple» y su cita de la oferta."""
    request = am.Request.objects.create(
        procedure=rows.request.procedure, matrix_version=rows.version, offers=[rows.run.offer_id],
        requirements=None, cause=am.Cause.MATRIZ, requested_by=rows.request.requested_by)
    run = am.Run.objects.create(
        request=request, offer=rows.run.offer, matrix_version=rows.version, number=number,
        channel=am.Channel.SCREEN, documents=[], norms={}, models_used={}, parameters=parameters,
        prompt_versions={})
    result = am.Result.objects.create(
        run=run, offer=rows.run.offer, requirement=rows.requirement, outcome="cumple", facts=facts)
    am.Citation.objects.create(
        result=result, order=1, kind=am.CitationKind.OFERTA, document=rows.document,
        reading=rows.reading, page=1, char_start=0, char_end=10, text=rows.citation.text)


def test_second_reading_counts_only_what_the_verifier_would_review_when_the_stage_ran(rows):
    """REQ-239 (umbral 3): con la etapa activa, un «Cumple» con cita de la oferta sin
    `facts.verificador` debía pasar y no pasó; con el hecho del verificador, pasó."""
    procedure = rows.request.procedure
    _classified(rows)
    _cumple_run(rows, 2, parameters=ON, facts={})
    [point], _texts = c.snapshot(procedure)
    assert (point.second, point.stage) == ("debia_y_no_paso", "activa")
    report = c.build_report([point])
    assert report["cumple_sin_segunda_lectura"] == [(point.requirement, point.offer)]
    assert report["cumple_candidatos_etapa_apagada"] == []
    _cumple_run(rows, 3, parameters=ON, facts={"verificador": {"respuesta": "si"}})
    assert c.snapshot(procedure)[0][0].second == "paso"


def test_second_reading_with_the_stage_off_is_a_candidate_not_a_threshold_failure(rows):
    """REQ-239: con la etapa apagada en esa evaluación, el mismo «Cumple» es un candidato a segunda
    lectura y no cuenta contra el umbral; el informe lo rotula y dice la etapa de cada oferta."""
    _classified(rows)
    _cumple_run(rows, 2, parameters={}, facts={})  # sin la decisión que trae el resultado de `rows`
    [point], _texts = c.snapshot(rows.request.procedure)
    assert (point.second, point.stage) == ("candidato_etapa_apagada", "apagada")
    report = c.build_report([point])
    assert report["cumple_sin_segunda_lectura"] == []
    assert report["cumple_candidatos_etapa_apagada"] == [(point.requirement, point.offer)]
    text = chr(10).join(c.render(report))
    assert "candidatos a segunda lectura; la etapa estaba apagada en esta corrida" in text
    assert f"apagada en [{point.offer}]" in text and "activa en []" in text


def test_command_rejects_unknown_procedure_and_starting_run_without_results(evaluated):
    """REQ-239: un procedimiento o una corrida de partida que no existen se rechazan con un mensaje fijo."""
    from django.core.management.base import CommandError

    with pytest.raises(CommandError):
        call_command("medir_consistencia", procedimiento="NO-EXISTE", stdout=io.StringIO())
    with pytest.raises(CommandError):
        call_command("medir_consistencia", procedimiento=evaluated.procedure.number,
                     partida=999999, stdout=io.StringIO())


# --- T-476: los puntos que la feature 032 manda a revisión, aparte de las causas de la línea de base ---


def _unsure(req, offer, why, *, groups=()):
    return pt(req, offer, "no_determinado", doubt="sin_dato", rule="condicion_sin_determinar",
              condition_why=why, unlocated=any(w > u for w, u in groups))


def test_the_points_the_feature_sends_to_review_are_counted_apart_by_reason():
    """REQ-234, REQ-235, REQ-239 (T-476): las tres causas nuevas no son causas de la línea de base: se cuentan
    aparte, por motivo, rotuladas, y no cambian el conteo por causa."""
    points = [_unsure(1, 1, "lectura_contradice_condicion"), _unsure(1, 2, "no_consta_con_texto_mirado"),
              _unsure(2, 1, "no_consta_con_texto_mirado"), _unsure(2, 2, "no_consta_con_cita_sin_ubicar"),
              _unsure(3, 1, "cita_sin_respuesta"), pt(3, 2)]
    report = c.build_report(points)
    assert report["puntos_que_la_feature_manda_a_revision"] == {
        "lectura_contradice_condicion": 1, "no_consta_con_texto_mirado": 2,
        "no_consta_con_cita_sin_ubicar": 1}
    assert report["puntos_que_la_feature_manda_a_revision_claves"]["no_consta_con_texto_mirado"] == [
        (1, 2), (2, 1)]
    assert report["puntos_por_causa"][c.NO_CONSTA] == 1  # solo la causa de la línea de base
    lines = c.render(report, label="x")
    assert any(line.startswith("[x] puntos que la feature manda a revisión, por motivo") and
               line.endswith(": 4") for line in lines)
    assert any("motivo no_consta_con_cita_sin_ubicar: 1 puntos" in line for line in lines)


def test_the_report_counts_the_points_whose_condition_wrote_more_citations_than_were_located():
    """REQ-234 (T-476): cuántos puntos tienen `citas_escritas > citas_ubicadas` en la condición, por
    (requisito, oferta); del registro guardado, sin leer texto."""
    result = SimpleNamespace(outcome="no_determinado", doubt="sin_dato", facts={
        "regla": "condicion_sin_determinar",
        "condicion_verificada": {"por_que_no_se_sabe": "no_consta_con_cita_sin_ubicar", "grupos": [
            {"citas_escritas": 1, "citas_ubicadas": 0}, {"citas_escritas": 0, "citas_ubicadas": 0}]}})
    equal = SimpleNamespace(outcome="no_determinado", doubt="", facts={
        "condicion_verificada": {"grupos": [{"citas_escritas": 1, "citas_ubicadas": 1}]}})
    points = [c.point_of(result, 4, 1), c.point_of(equal, 4, 2), c.point_of(
        SimpleNamespace(outcome="cumple", doubt="", facts=None), 5, 1)]
    report = c.build_report(points)
    assert report["puntos_con_cita_escrita_sin_ubicar"] == [(4, 1)]
    assert any("citas escritas > citas ubicadas en la condición: 1" in line
               for line in c.render(report, label="x"))


@pytest.mark.parametrize("kind, reason", [
    (None, "documento_sin_clasificar"), ("identidad", "documento_identidad"),
    ("tributario", "documento_tributario"), ("previsional", "documento_previsional"),
    ("sanciones", "documento_sanciones"), ("dudoso", "documento_dudoso")])
def test_a_cumple_that_cites_a_document_of_another_class_is_reported_apart_with_the_stage_on(
        rows, kind, reason):
    """REQ-240, REQ-245 (T-481, umbral 3): con la etapa activa, un «Cumple» que cita un documento sin
    clasificar, dudoso o de clase reservada no cuenta como «debía pasar y no pasó»: se informa aparte
    con su motivo."""
    if kind:
        _classified(rows, kind)
    _cumple_run(rows, 2, parameters=ON, facts={})
    [point], _texts = c.snapshot(rows.request.procedure)
    assert (point.second, point.stage) == (reason, "activa")
    report = c.build_report([point])
    assert report["cumple_sin_segunda_lectura"] == []
    assert report["cumple_exceptuados_por_la_puerta"][reason] == [(point.requirement, point.offer)]


def test_a_cumple_with_a_commission_decision_is_reported_apart(rows, evaluator_user):
    """REQ-243, REQ-245 (T-481, umbral 3): un «Cumple» vigente con una decisión de la Comisión no se
    envía a la segunda lectura y no cuenta contra el umbral: se informa como `decidido_por_la_comision`."""
    _classified(rows)
    _cumple_run(rows, 2, parameters=ON, facts={})
    vigente = am.Result.objects.filter(run__number=2).get()
    am.Decision.objects.create(result=vigente, action=am.Action.CONFIRMAR, user=evaluator_user,
                               event=_event(evaluator_user))
    [point], _texts = c.snapshot(rows.request.procedure)
    assert point.second == "decidido_por_la_comision"
    assert c.build_report([point])["cumple_sin_segunda_lectura"] == []
