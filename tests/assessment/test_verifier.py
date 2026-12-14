"""Verificador externo de citas (T-299; REQ-121, REQ-122, REQ-124; plan 016, «Paso 4 · Verificador
externo de citas»; ADR-0065 a ADR-0068).

Con el caso chico, el doble del motor local (`model`) y el doble del cliente externo
(`fake_external`): ninguna llamada real al proveedor. Comprueba qué celdas se mandan y cuáles no
(una por cada exclusión), que `si` deja la celda, que `no` y `parcial` la pasan a «no determinado»
`sin_corroborar` con las mismas citas y la pregunta en forma, que una pregunta al oferente se
reemplaza, que un «no determinado» nunca pasa a «cumple», que una respuesta inválida, un pedido
vencido o con error, un bloqueo y el tope dejan la celda con la anomalía, que con la hoja de
compliance inventada cargada ningún pedido lleva su texto, que con el uso apagado la evaluación es la
de siempre, la segunda lectura sobre una evaluación guardada con la autorización de un evaluador
(T-481, spec 033: solo modo directo, derivada parcial con solo los puntos enviados, todo o nada) y la
clave `externo` con la línea «Etapas fuera del equipo». Dentro de una evaluación completa la etapa no
envía nada (REQ-245). Textos inventados (P4).
"""

import json
import re
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

from evaluon.ai.external import guard
from evaluon.assessment import combine, externals, grounds
from evaluon.assessment import evaluation as ev
from evaluon.assessment import models as am
from evaluon.assessment import verifier
from evaluon.assessment.services import evaluate, external_stages
from evaluon.audit import services as audit
from evaluon.audit.models import AuditEvent, Channel, EventType, Outcome
from evaluon.offers import models as om
from evaluon.second_pass import classify, reading_gate
from evaluon.second_pass import models as sp
from tests.assessment.fakes import model, says  # noqa: F401 - fixture del motor local
from tests.assessment.test_evaluate import requirement_of, results_of, run_all
from tests.offers.conftest import make_offer

pytestmark = pytest.mark.django_db

SHEET = Path(__file__).resolve().parent.parent / "ai" / "data" / "compliance-inventada" / "hoja.txt"
KEYWORD = "ZORVANTIQ"

DECLARATION = "Declaro bajo juramento que me encuentro habilitado para contratar."
PRICES = "Los precios se cotizan en pesos con impuestos incluidos."
REGISTRY = "Constancia de inscripción en el registro de proveedores, número 000123."
LOCAL_REASONING = "Razonamiento sintético del doble local, que no debe salir."
LOCAL_EXPLANATION = "Explicación sintética del doble local, que no debe salir."

SI = json.dumps({"razonamiento": "La cita lo muestra.", "sostiene": "si", "falta": ""})


def sheet_paragraphs():
    text = SHEET.read_text(encoding="utf-8").replace("\r\n", "\n")
    return [part.strip() for part in text.split("\n\n") if part.strip()]


def cumple(call, text):
    """«cumple» con la cita `text` si está en el grupo; si no, «no consta» (la respuesta por
    omisión del doble)."""
    found = call.quote(text)
    if found is None:
        return None
    return says("cumple", found, reasoning=LOCAL_REASONING, explanation=LOCAL_EXPLANATION)


def local_script(call):
    """El motor local: «cumple» con cita en la declaración, el registro y la moneda; «no
    determinado» en la garantía; el resto «no consta»."""
    if "declaración jurada" in call.requirement:
        return cumple(call, DECLARATION)
    if "registro de proveedores" in call.requirement:
        return cumple(call, REGISTRY)
    if "Cotizar en pesos" in call.requirement:
        return cumple(call, PRICES)
    if "garantía de mantenimiento" in call.requirement:
        return says("no_determinado", explanation="El modelo duda.", reasoning=LOCAL_REASONING)
    return None


def answer(sostiene, missing="", reasoning="Lo que dice la cita."):
    return json.dumps({"razonamiento": reasoning, "sostiene": sostiene, "falta": missing})


# Lo que falta, como lo diría el verificador (T-302, D-301-4): una frase corta, sin repetir el
# requisito ni la cita.
MISSING_PRICE = "el precio unitario de cada renglón"
TO_OFFEROR = "que el oferente acompañe la constancia completa del registro"


def external_requests():
    return list(AuditEvent.objects.filter(event_type=EventType.EXTERNAL_REQUEST)
                .exclude(detail__resultado="en_vuelo").order_by("pk"))


def payload_text(payload):
    return payload.system + "\n" + "\n".join(text for _, text in payload.messages)


@pytest.fixture
def numbers(procedure):
    return {name: requirement_of(procedure, needle) for name, needle in (
        ("declaracion", "declaración jurada"), ("registro", "registro de proveedores"),
        ("moneda", "Cotizar en pesos"), ("garantia", "garantía de mantenimiento"))}


# --- La autorización y la evaluación guardada (T-481) -------------------------------------------


def classify_documents(offer, kind="otro", *, only=None):
    """La clase vigente de los documentos de la oferta (la que lee `classify.classes_of`): la decisión
    previa y la puerta solo dejan pasar `otro`."""
    version, sha = classify.instruction()
    for document in om.Document.objects.filter(offer=offer):
        if only is not None and document.file_name not in only:
            continue
        sp.DocumentClass.objects.create(
            document=document, reading=document.readings.order_by("-sequence").first(), kind=kind,
            reason=(sp.ClassReason.OTRO_CONFIRMADO if kind == "otro"
                    else sp.ClassReason.CLASE_EXCLUIDA),
            windows=[], instruction_version=version, instruction_sha256=sha,
            model="modelo-inventado")


def _entry(offer, points, *, not_sent=()):
    """La lista de una oferta: `points` es `[(requisito, [ids de los documentos que cita])]`."""
    ids = sorted({d for _, documents in points for d in documents})
    documents = {d.pk: d for d in om.Document.objects.filter(pk__in=ids)}
    return {"oferta": offer.pk, "numero": offer.number,
            "salen": [{"documento": pk, "titulo": documents[pk].title,
                       "archivo": documents[pk].file_name,
                       "sha256_archivo": documents[pk].file_sha256, "clase": "otro"}
                      for pk in ids],
            "no_salen": [], "quitados": [],
            "puntos": [{"requisito": requirement.pk, "resultado": "cumple",
                        "documentos": list(documents_of)} for requirement, documents_of in points],
            "puntos_no_enviados": [{"requisito": requirement.pk, "resultado": "cumple",
                                    "motivo": reason, "documentos": []}
                                   for requirement, reason in not_sent]}


def saved_points(offer, requirements=None):
    """`[(requisito, documentos que cita)]` de todos los «Cumple» vigentes de la oferta con cita de
    la oferta o del Portal: lo que un evaluador autorizaría si la lista trajera todo (a propósito sin pasar por la
    decisión previa: así se prueba que, aunque la lista lo traiga, lo reservado no sale)."""
    job = verifier.saved_job(offer, requirements=requirements)
    return [(cell.requirement, list(verifier.cited_documents(cell.combined)))
            for cell in job.cells if cell.combined.citations or cell.combined.portal]


def authorize(user, procedure, offers, *, points=None, stage="verificador", plan=None):
    """Una autorización de la etapa `verificador` con la lista de `offers` (lo que dice `points`:
    `{oferta: [(requisito, documentos)]}`; por omisión, todos los «Cumple» guardados con cita)."""
    if plan is None:
        plan = {"etapa": "verificador", "ofertas": [
            _entry(offer, (points or {}).get(offer.pk) or saved_points(offer)) for offer in offers]}
    event = audit.record(EventType.SECOND_PASS_AUTH, outcome=Outcome.OK, channel=Channel.SCREEN,
                         user=user)
    return sp.Authorization.objects.create(
        procedure=procedure, user=user, provider="anthropic", host="api.anthropic.com",
        model="claude-sonnet-5-5", mode=sp.Mode.DIRECTO, stage=stage,
        parameters={"effort": "low", "thinking": "between_tools", "max_tokens": 1500},
        estimate_usd=Decimal("0.5"), case_cap_usd=Decimal("5"), spent_before_usd=Decimal("0"),
        list_sha256="1" * 64, event=event, plan=plan)


def evaluate_saved(operator_user, procedure, model, fake_external, replies=None, default=SI,
                   offers=None, script=local_script, prepare=None):
    """Una evaluación completa con la etapa del verificador encendida y el doble externo listo:
    dentro de una evaluación completa la etapa no envía nada (REQ-245). `prepare()` ajusta el doble
    (una falla, un vencimiento). Devuelve `(evaluaciones)`."""
    fake_external.enable(verifier.STAGE)
    fake_external.respond(default)
    for custom_id, text in (replies or {}).items():
        fake_external.respond(text, custom_id)
    if prepare is not None:
        prepare()
    model.evaluates(script)
    _, runs = run_all(operator_user, procedure, **({"offers": offers} if offers else {}))
    assert not fake_external.messages and not fake_external.batches
    assert not AuditEvent.objects.filter(event_type=EventType.EXTERNAL_REQUEST).exists()
    return runs


def second_reading(operator_user, procedure, model, fake_external, replies=None, default=SI,
                   offers=None, script=local_script, prepare=None):
    """La evaluación guardada, la clase `otro` de todos los documentos, la autorización de todos los
    «Cumple» con cita y la segunda lectura. Devuelve `(evaluaciones, autorización, [Saved])`."""
    runs = evaluate_saved(operator_user, procedure, model, fake_external, replies, default,
                          offers, script, prepare)
    for run in runs:
        classify_documents(run.offer)
    authorization = authorize(operator_user, procedure, [run.offer for run in runs])
    return runs, authorization, verifier.second_reading(authorization, user=operator_user)


def derived_of(saved):
    """La única evaluación derivada parcial de una oferta."""
    (run,) = saved.runs
    return run


# --- Qué celdas se mandan ----------------------------------------------------------------------


def _located(document_id, text="Texto citado."):
    return SimpleNamespace(document=SimpleNamespace(pk=document_id, title="doc.pdf"), page=1,
                           text=text, reading=None, char_start=0, char_end=len(text))


def _cell(outcome=combine.OUT_CUMPLE, *, facts=None, citations=None, portal=(), flagged=False,
          group=(1,), text="Presentar la nota firmada por el oferente."):
    citations = [_located(1)] if citations is None else citations
    combined = combine.Combined(outcome=outcome, doubt="duda" if outcome == "no_determinado"
                                else "", citations=citations, portal=list(portal),
                                facts=facts or {}, explanation="Explicación.")
    requirement = SimpleNamespace(pk=1, number=7)
    quotes = [SimpleNamespace(text=text)]
    return verifier.Cell(requirement=requirement,
                         text=SimpleNamespace(context=text, text=text, quotes=quotes),
                         combined=combined, external_flagged=flagged, group_documents=group)


PORTAL = [{"item": 1, "kind": "total", "text": "Total de la oferta: $ 535.000", "label": "x"}]


@pytest.mark.parametrize("cell, reason", [
    (_cell(), None),
    (_cell(combine.OUT_NO_CUMPLE), None),
    (_cell(facts={"regla": "portal_cumple"}, citations=[], portal=PORTAL), None),
    (_cell(combine.OUT_NO_CUMPLE, facts={"regla": "portal_no_cumple"}, citations=[],
           portal=PORTAL), None),
    (_cell(facts={"regla": "portal_cita_agregada"}, portal=PORTAL), None),
    (_cell(combine.OUT_NO_DETERMINADO), verifier.SKIP_OUTCOME),
    (_cell(combine.OUT_SIN_DOCUMENTO), verifier.SKIP_OUTCOME),
    (_cell(facts={"regla": "cumple_por_ausencia", "criterios": [{"nombre": "x"}]}),
     verifier.SKIP_RULE),
    (_cell(combine.OUT_NO_CUMPLE, facts={"regla": "presentacion_fisica_no_consta"}),
     verifier.SKIP_RULE),
    (_cell(facts={"regla": "forma_garantia_no_elegida", "aplica": False}), verifier.SKIP_RULE),
    (_cell(facts={"regla": "ok_informe_tecnico", "technical_ok": 1}), verifier.SKIP_RULE),
    (_cell(facts={"regla": "portal_cumple", "criterios": [{"nombre": "iva_precio_final_portal"}]},
           citations=[], portal=PORTAL), verifier.SKIP_CRITERION),
    (_cell(citations=[]), verifier.SKIP_NO_CITATION),
    (_cell(flagged=True), verifier.SKIP_EXTERNAL),
    (_cell(text="La Comisión verificará la habilidad para contratar del oferente."),
     verifier.SKIP_EXTERNAL),
    (_cell(group=(1, 9)), verifier.SKIP_COMPLIANCE),
    (_cell(group=(), citations=[_located(9)]), verifier.SKIP_COMPLIANCE),
], ids=["cumple", "no_cumple", "portal_cumple", "portal_no_cumple", "portal_cita_agregada",
        "no_determinado", "sin_documento", "ausencia", "presentacion_fisica", "forma_garantia",
        "informe_tecnico", "iva", "sin_cita", "marca_externo", "catalogo_externo",
        "compliance_en_el_grupo", "compliance_en_la_cita"])
def test_only_conclusions_backed_by_a_citation_are_sent(cell, reason):
    """REQ-124, REQ-121 (P9): van las «cumple» y «no cumple» que se apoyan en una oración citada o
    en un dato del Portal (sin regla, `portal_cumple`, `portal_no_cumple`, la cita del Portal
    agregada); no van las demás reglas (ausencia, presentación física, forma de garantía, informe
    técnico), el criterio del IVA, lo que no concluye, una conclusión sin cita, un requisito
    externo (marca del modelo o catálogo) ni una celda con un documento `compliance` (el 9)."""
    assert verifier.skip_reason(cell, reserved={9}) == reason


# --- Evaluación con el verificador -------------------------------------------------------------


def test_si_keeps_the_cell_and_no_or_parcial_turn_it_undetermined_with_its_question(
        offer, operator_user, procedure, model, fake_external, numbers):
    """REQ-124 (y REQ-105): un pedido por celda con cita, los de la oferta en un lote. `si` deja el
    «cumple»; `no` lo pasa a «no determinado» `sin_corroborar` con las mismas citas y la pregunta
    que arma el código con lo que falta según el verificador (tiene la forma de REQ-105);
    `parcial` con un faltante dirigido al oferente la pasa igual, con lo que razonó el
    verificador. El «no determinado» no se manda y queda."""
    moneda = numbers["moneda"]
    _, _, (saved,) = second_reading(operator_user, procedure, model, fake_external, {
        verifier.custom_id_of(offer, moneda): answer("no", MISSING_PRICE),
        verifier.custom_id_of(offer, numbers["registro"]): answer("parcial", TO_OFFEROR)})
    run = derived_of(saved)

    # Lo que salió: un pedido por cada «cumple» con cita, ninguna otra celda, y ningún lote.
    assert not fake_external.batches
    sent = {p.custom_id: p for p in fake_external.messages}
    assert set(sent) == {verifier.custom_id_of(offer, numbers[n])
                         for n in ("declaracion", "registro", "moneda")}
    # La evaluación derivada es parcial: solo los puntos enviados (REQ-243).
    results = results_of(run)
    assert set(results) == {numbers[n].number for n in ("declaracion", "registro", "moneda")}
    assert (run.parameters["parcial"], run.counts["pairs"]) == (True, 3)
    declaration = results[numbers["declaracion"].number]
    assert declaration.outcome == "cumple"
    assert declaration.facts["verificador"]["respuesta"] == "si"
    assert declaration.facts["verificador"]["despues"] == {"resultado": "cumple", "motivo": ""}

    changed = results[moneda.number]
    assert (changed.outcome, changed.doubt) == ("no_determinado", "sin_corroborar")
    mark = changed.facts["verificador"]
    assert mark["antes"] == {"resultado": "cumple", "motivo": ""}
    assert mark["despues"] == {"resultado": "no_determinado", "motivo": "sin_corroborar"}
    assert mark["respuesta"] == "no" and mark["falta_usada"] is True
    assert AuditEvent.objects.get(pk=mark["hecho"]).detail["resultado"] == "ok"
    # Las mismas citas: la de la oferta y la del pliego, ninguna nueva.
    cites = list(changed.citations.order_by("order").values_list("kind", "text"))
    assert [t for k, t in cites if k == "oferta"] == [PRICES]
    assert {k for k, _ in cites} == {"oferta", "pliego"}
    question = am.Question.objects.get(result=changed).text
    assert f"Lo que no consta en el texto citado: {MISSING_PRICE}." in question
    # O-299-1: la pregunta dice que quien no lo corroboró fue el verificador, no el contraste.
    assert "pero el verificador externo no lo corroboró" in question
    assert "el contraste no lo corroboró" not in question
    form = ev.question_records(run)
    assert all(q["conforme"] for q in form if q["fila"] in (moneda.number,
                                                             numbers["registro"].number))

    registry = results[numbers["registro"].number]
    assert (registry.outcome, registry.doubt) == ("no_determinado", "sin_corroborar")
    assert registry.facts["verificador"]["falta_usada"] is False
    question = am.Question.objects.get(result=registry).text
    assert TO_OFFEROR not in question and "¿La Comisión confirma, corrige o rechaza" in question
    assert "Lo que observó el verificador: Lo que dice la cita." in question

    # La garantía no se mandó: no tiene resultado nuevo y sigue vigente el de la evaluación de origen.
    assert numbers["garantia"].number not in results
    guarantee = evaluate.current_result(offer, numbers["garantia"])
    assert guarantee.outcome == "no_determinado" and "verificador" not in guarantee.facts
    assert guarantee.run.parameters.get("derivada_de") is None

    # O-302-1 (P6): el registro de la corrida cuenta las preguntas que cierran con la `falta` del
    # verificador: la de la moneda sí, la del registro (dirigida al oferente) no.
    assert run.counts["externo"]["verificador"]["faltas_del_verificador"] == 1


def test_a_question_out_of_form_is_replaced_by_one_that_says_what_is_missing(
        offer, operator_user, procedure, model, fake_external, numbers):
    """REQ-105, REQ-124 (T-302, D-301-3; T-301: O3 R62 y O1 R124): si lo que falta según el
    verificador no sirve para la pregunta (le pide algo al oferente o no hay), la que arma el código
    lleva lo que razonó el verificador, completo, y sigue en forma con el requisito, la conclusión
    y el texto."""
    missing = {
        "moneda": ("La cita muestra el total de la oferta en pesos, que es el dato de la cotización, "
                   "pero el requisito pide además el precio unitario de cada renglón y ese dato no "
                   "figura en el texto citado ni en su contexto de la página."),
        "registro": ("La constancia citada muestra el número de inscripción en el registro, pero "
                     "el requisito pide también que esté vigente y el texto citado no trae la fecha "
                     "de vigencia de la inscripción ni de su última renovación.")}
    _, _, (saved,) = second_reading(operator_user, procedure, model, fake_external, {
        verifier.custom_id_of(offer, numbers["moneda"]):
            answer("parcial", TO_OFFEROR, reasoning=missing["moneda"]),
        verifier.custom_id_of(offer, numbers["registro"]):
            answer("parcial", "", reasoning=missing["registro"])})
    run = derived_of(saved)
    forms = {q["fila"]: q for q in ev.question_records(run)}
    for name, text in missing.items():
        number = numbers[name].number
        result = results_of(run)[number]
        assert result.facts["verificador"]["falta_usada"] is False
        question = am.Question.objects.get(result=result).text
        assert text in question
        assert TO_OFFEROR not in question
        assert forms[number]["conforme"] is True


def test_the_question_has_the_requirement_the_conclusion_and_the_text_once_and_what_is_missing(
        offer, operator_user, procedure, model, fake_external, numbers):
    """REQ-105, REQ-124 (T-302, D-301-4; T-301: las 6 preguntas del verificador repetían lo que el
    código ya pone): el verificador devuelve solo qué falta y el código arma siempre la pregunta;
    la guardada tiene una sola vez el requisito, la conclusión y el texto de la oferta, y cierra con
    lo que falta, en forma y dirigida a la Comisión."""
    moneda = numbers["moneda"]
    _, _, (saved,) = second_reading(operator_user, procedure, model, fake_external, {
        verifier.custom_id_of(offer, moneda): answer("parcial", MISSING_PRICE)})
    run = derived_of(saved)
    result = results_of(run)[moneda.number]
    question = am.Question.objects.get(result=result).text
    assert question.count("Cotizar en pesos con impuestos incluidos") == 1
    assert question.count("Conclusión del sistema:") == 1
    assert question.count("el sistema propuso «cumple»") == 1
    assert question.count(PRICES) == 1
    assert question.endswith(f"Lo que no consta en el texto citado: {MISSING_PRICE}.")
    assert len(question.splitlines()) == 4
    (form,) = [q for q in ev.question_records(run) if q["fila"] == moneda.number]
    assert form["conforme"] is True and form["nombra_comision"] is True


def test_what_is_sent_is_what_the_contrast_sees_and_nothing_of_the_local_reasoning(
        offer, operator_user, procedure, model, fake_external, numbers):
    """REQ-121, REQ-124 (plan, «Qué se manda»): el pedido lleva el requisito con su punto, la
    conclusión, la oración citada con su documento y su página, con la instrucción
    `verificador-v3`, esfuerzo `low`, pensamiento `between_tools` y el esquema de la salida; no
    lleva el razonamiento ni la explicación del modelo local. Cada pieza entra con su origen."""
    _, authorization, _ = second_reading(operator_user, procedure, model, fake_external)
    payload = next(p for p in fake_external.messages
                   if p.custom_id == verifier.custom_id_of(offer, numbers["moneda"]))
    text = payload_text(payload)
    assert verifier.load_instruction().text == payload.system
    assert "Conclusión propuesta: cumple" in text
    assert f"oferta.pdf, página 2: «{PRICES}»" in text
    assert "Cotizar en pesos con impuestos incluidos" in text
    assert LOCAL_REASONING not in text and LOCAL_EXPLANATION not in text
    params = payload.to_params()
    assert params["output_config"]["effort"] == "low"
    assert params["thinking"] == {"type": "between_tools"}
    assert params["max_tokens"] == verifier.MAX_TOKENS
    assert params["output_config"]["format"]["schema"] == verifier.OUTPUT_SCHEMA
    event = next(e for e in external_requests() if e.detail["custom_id"] == payload.custom_id)
    assert event.detail["instruccion"]["version"] == "verificador-v3"
    assert event.detail["filtro"]["piezas"]["requisito"] == 1
    assert event.detail["filtro"]["piezas"]["oferta"] >= 1
    assert "respuesta_comision" not in event.detail["filtro"]["piezas"]
    # T-481: cada pedido sale directo, con la autorización y contado por autorización.
    assert event.detail["modo"] == "directo" and event.detail["autorizacion"] == authorization.pk
    assert event.detail["corrida"] == {"tipo": "segunda_lectura",
                                       "numero": f"autorizacion-{authorization.pk}"}


def test_the_run_records_the_external_key_and_the_screen_line(
        offer, operator_user, procedure, model, fake_external, numbers):
    """REQ-122 (P6; contrato de T-300): la corrida guarda la clave `externo` en `models_used`,
    `parameters`, `prompt_versions` y `counts`, con la entrada propia del verificador; la línea
    «Etapas fuera del equipo» la muestra sin cambios. T-481: la lleva la evaluación derivada parcial,
    en modo directo y sin lote."""
    _, _, (saved,) = second_reading(operator_user, procedure, model, fake_external, {
        verifier.custom_id_of(offer, numbers["moneda"]): answer("no")})
    run = derived_of(saved)
    externo = run.models_used["externo"]
    assert externo["etapas"] == {
        "matriz": "local", "verificador": "externo", "relectura": "local"}
    assert externo["verificador"] == {"proveedor": "anthropic", "modelo": "claude-sonnet-5-5"}
    own = run.parameters["externo"]["verificador"]
    assert own["modo"] == "directo" and own["effort"] == "low" and own["lote_id"] is None
    assert run.prompt_versions["externo"]["verificador"] == "verificador-v3"
    counts = run.counts["externo"]["verificador"]
    assert counts["pedidos"] == 3 and counts["enviadas"] == 3
    assert counts["sostiene"] == {"si": 2, "no": 1, "parcial": 0}
    assert counts["a_no_determinado"] == 1 and counts["celdas"] == 3
    assert external_stages.line([run]) == (
        "Etapas fuera del equipo: verificador de citas (anthropic, claude-sonnet-5-5, modo "
        "directo, 3 pedidos).")


# --- Solo resta ----------------------------------------------------------------------------------


@pytest.mark.parametrize("given", ["si", "no", "parcial", None])
def test_an_undetermined_cell_never_becomes_cumple(given):
    """REQ-124 (P3): `decide` nunca pasa un «no determinado» a «cumple», ni cambia su motivo, con
    ninguna respuesta. Si se permitiera, esta prueba falla."""
    cell = _cell(combine.OUT_NO_DETERMINADO)
    after, _ = verifier.decide(cell, given, missing="el dato del requisito")
    assert after.outcome == combine.OUT_NO_DETERMINADO and after.doubt == "duda"
    assert after.citations == cell.combined.citations


@pytest.mark.parametrize("given", ["no", "parcial"])
def test_a_conclusion_only_goes_to_undetermined_with_the_same_citations(given):
    """REQ-124: `no` y `parcial` pasan un «cumple» o «no cumple» a «no determinado»
    `sin_corroborar`: las mismas citas y datos del Portal (el verificador no agrega nada) y lo que
    se concluyó queda en `proposed`."""
    for outcome in (combine.OUT_CUMPLE, combine.OUT_NO_CUMPLE):
        cell = _cell(outcome, portal=PORTAL)
        after, _ = verifier.decide(cell, given, reasoning="No alcanza.")
        assert (after.outcome, after.doubt) == (combine.OUT_NO_DETERMINADO,
                                                combine.UNCORROBORATED)
        assert after.citations == cell.combined.citations and after.portal == PORTAL
        assert after.proposed == outcome and "No alcanza." in after.explanation


def test_an_undetermined_cell_is_not_sent_and_stays(offer, operator_user, procedure, model,
                                                    fake_external, numbers):
    """REQ-124: aunque el verificador contestara `si` a todo, el «no determinado» de la garantía no
    se manda y queda como estaba (alteración: mandarlo y aplicar `si` haría fallar esto). Ni siquiera
    es candidato: la lista de la segunda lectura son los «Cumple»."""
    runs, _, _ = second_reading(operator_user, procedure, model, fake_external)
    guarantee = results_of(runs[0])[numbers["garantia"].number]
    assert guarantee.outcome == "no_determinado"
    assert fake_external.messages
    assert all(p.custom_id != verifier.custom_id_of(offer, numbers["garantia"])
               for p in fake_external.messages)
    assert evaluate.current_result(offer, numbers["garantia"]).pk == guarantee.pk


# --- Sin respuesta: la celda queda ---------------------------------------------------------------


@pytest.mark.parametrize("failure", ["invalida", "vencido", "error", "tope"])
def test_no_valid_answer_leaves_the_cell_with_the_anomaly(offer, operator_user, procedure, model,
                                                          fake_external, numbers, settings,
                                                          failure):
    """REQ-124, REQ-244 (T-481): una respuesta que no es el JSON pedido, un pedido vencido, uno con
    error o el tope agotado dejan cada punto sin cambios (el «cumple» vigente es el de siempre, sin
    resultado nuevo) con la anomalía `verificador_sin_respuesta`; la etapa vuelve a lo local y no se
    guarda ninguna evaluación derivada."""
    if failure == "invalida":
        default = "Esto no es el objeto JSON pedido."
    else:
        default = answer("no")

    def prepare():
        if failure == "vencido":
            fake_external.expire()
        elif failure == "error":
            fake_external.fail()
        elif failure == "tope":
            settings.EXTERNAL_CASE_CAP_USD = Decimal("0.0000001")

    runs, authorization, (saved,) = second_reading(
        operator_user, procedure, model, fake_external, default=default, prepare=prepare)
    assert saved.runs == [] and saved.applied == [] and len(saved.without_answer) == 3
    for item in saved.without_answer:
        mark = item.combined.facts["verificador"]
        assert item.combined.outcome == "cumple", (failure, item.cell.requirement.number)
        assert mark["respuesta"] is None and mark["anomalia"]["type"] == verifier.ANOMALY
        assert mark["despues"] == mark["antes"]
        # Sin cambios: el resultado vigente del par es el de la evaluación de origen.
        current = evaluate.current_result(offer, item.cell.requirement)
        assert current.run_id == runs[0].pk and "verificador" not in current.facts
    assert not am.Run.objects.filter(parameters__autorizacion=authorization.pk).exists()
    record = saved.verification.record()
    assert record["models"]["etapas"]["verificador"] == "local"
    assert record["counts"]["verificador"]["sin_respuesta"] == 3


def test_a_sentence_repeated_from_a_compliance_sheet_is_not_blocked(
        procedure, operator_user, model, fake_external, fake_ai, numbers):
    """REQ-121 (ADR-0097): una oración citada que repite un párrafo de una hoja de compliance (de
    otra oferta del procedimiento) ya no bloquea su pedido: la comparación por huellas se retiró.
    La hoja misma sigue sin salir (la comprueba `tests/ai/test_external_guard.py`)."""
    sheet = sheet_paragraphs()
    make_offer(procedure, operator_user, "Oferente con la hoja", {"hoja.pdf": sheet},
               kinds={"hoja.pdf": "compliance"})
    copied = sheet[1]
    offer = make_offer(procedure, operator_user, "Oferente que copió", {
        "oferta.pdf": [DECLARATION + " " + PRICES], "nota.pdf": [copied]})

    def script(call):
        if "registro de proveedores" in call.requirement:
            return cumple(call, copied)
        if "declaración jurada" in call.requirement:
            return cumple(call, DECLARATION)
        return None

    _, _, (saved,) = second_reading(operator_user, procedure, model, fake_external,
                                    offers=[offer], script=script)
    results = results_of(derived_of(saved))
    registry = results[numbers["registro"].number]
    assert registry.outcome == "cumple"
    assert registry.facts["verificador"]["respuesta"] == "si"
    assert not registry.facts["verificador"].get("anomalia")
    assert not AuditEvent.objects.filter(detail__resultado="bloqueado").exists()
    assert results[numbers["declaracion"].number].facts["verificador"]["respuesta"] == "si"


def test_a_block_of_the_guard_leaves_the_cell_with_the_anomaly(
        procedure, operator_user, model, fake_external, fake_ai, numbers, monkeypatch):
    """REQ-121, REQ-124 (T-419): cuando la puerta bloquea el pedido de una celda (acá, con la lista
    permitida de la oferta vacía, regla 1), el pedido no sale, queda `bloqueado` sin texto y la
    celda queda «cumple» con la anomalía `externo_bloqueado`."""
    monkeypatch.setattr(guard, "OFFER_KINDS_ALLOWED", frozenset())
    offer = make_offer(procedure, operator_user, "Oferente con documentos sin salida", {
        "oferta.pdf": [DECLARATION + " " + PRICES], "nota.pdf": [sheet_paragraphs()[1]]})
    copied = sheet_paragraphs()[1]

    def script(call):
        if "registro de proveedores" in call.requirement:
            return cumple(call, copied)
        if "declaración jurada" in call.requirement:
            return cumple(call, DECLARATION)
        return None

    _, _, (saved,) = second_reading(operator_user, procedure, model, fake_external,
                                    offers=[offer], script=script)
    # Nada salió, nada se guardó: cada punto queda sin cambios con la anomalía de la puerta.
    assert saved.runs == [] and len(saved.without_answer) == 2
    marks = {item.cell.requirement.number: item.combined.facts["verificador"]
             for item in saved.without_answer}
    registry = marks[numbers["registro"].number]
    assert registry["anomalia"]["motivo"] == guard.ANOMALY
    event = AuditEvent.objects.get(pk=registry["hecho"])
    assert event.detail["resultado"] == "bloqueado" and event.detail["texto_enviado"] is None
    assert marks[numbers["declaracion"].number]["anomalia"]["motivo"] == guard.ANOMALY
    assert fake_external.batches == [] and fake_external.messages == []


# --- Lo reservado no sale (REQ-121) --------------------------------------------------------------


@pytest.fixture
def debt_in_catalog(monkeypatch):
    """El libre deuda del caso chico entra al catálogo de los externos (como en
    `tests/ai/test_external_guard.py`)."""
    extra = externals.ExternalCheck("libre_deuda", "constancia fiscal de deuda",
                                    re.compile("libre deuda"))
    monkeypatch.setattr(externals, "CATALOG", (*externals.CATALOG, extra))


def test_with_the_invented_sheet_loaded_nothing_of_it_is_sent(
        procedure, operator_user, model, fake_external, fake_ai, numbers, debt_in_catalog):
    """REQ-121 (umbral 19): con la hoja inventada cargada en una oferta y el uso externo
    encendido, las celdas de esa oferta (su grupo de lectura tiene la hoja) no se mandan, el
    requisito externo del catálogo tampoco, y ningún pedido que llega al cliente ni ningún hecho del
    registro tiene un párrafo de la hoja ni la palabra clave; las celdas de la otra oferta salen.
    T-481: aunque la lista autorizada traiga todos los «Cumple» de las dos ofertas, la decisión previa
    deja a los de la oferta con la hoja sin mandar."""
    sheet = sheet_paragraphs()
    with_sheet = make_offer(procedure, operator_user, "Oferente con hoja", {
        "oferta.pdf": [DECLARATION, PRICES], "hoja.pdf": sheet,
        "deuda.pdf": ["Certificado fiscal de libre deuda vigente al día de la apertura."]},
        kinds={"hoja.pdf": "compliance"})
    plain = make_offer(procedure, operator_user, "Oferente sin hoja", {
        "oferta.pdf": [DECLARATION, PRICES]})

    def script(call):
        if "libre deuda" in call.requirement and call.alias_with("libre deuda vigente"):
            return cumple(call, "Certificado fiscal de libre deuda vigente al día de la apertura.")
        if "libre deuda" in call.requirement and "hoja de compliance de una oferta" in (
                call.messages[0]["content"]):
            # T-507 (spec 036, REQ-259): el punto externo con la hoja se lee solo con la hoja; el
            # certificado de la oferta ya no lo resuelve y la hoja inventada asienta el control.
            return cumple(call, sheet[0])
        return local_script(call)

    _, _, saved = second_reading(operator_user, procedure, model, fake_external, script=script)
    by_offer = {entry.offer.pk: entry for entry in saved}

    assert not fake_external.batches
    reached = list(fake_external.messages)
    assert reached and all(p.offer_id == plain.pk for p in reached)
    for payload in reached:
        text = payload_text(payload)
        assert KEYWORD not in text and not any(paragraph[:60] in text for paragraph in sheet)
    for event in AuditEvent.objects.filter(event_type=EventType.EXTERNAL_REQUEST):
        assert KEYWORD not in json.dumps(event.detail, ensure_ascii=False)
    entry = by_offer[with_sheet.pk]
    counts = entry.verification.record()["counts"]["verificador"]
    assert counts["pedidos"] == 0 and counts["enviadas"] == 0 and entry.runs == []
    assert counts["no_enviadas"]["documento_compliance"] >= 2
    assert counts["no_enviadas"]["requisito_externo"] == 1
    assert by_offer[plain.pk].runs and by_offer[plain.pk].applied
    debt = next(r for r in evaluate.current_results([with_sheet]).values()
                if r.requirement.quotes.filter(text__contains="libre deuda").exists())
    assert debt.outcome == "cumple" and "verificador" not in debt.facts


# --- Apagado: la evaluación de siempre (REQ-122) -------------------------------------------------


def _fingerprint(run):
    results = [(r.requirement.number, r.outcome, r.doubt, r.explanation, r.facts,
                list(r.citations.order_by("order").values_list("kind", "text")),
                list(am.Question.objects.filter(result=r).values_list("text", flat=True)))
               for r in run.results.select_related("requirement").order_by("requirement__number")]
    # Lo que cambia de una corrida a otra sin que cambie la evaluación: el reuso de las
    # reescrituras y el tiempo de la visión.
    counts = {k: v for k, v in run.counts.items() if k != "rewrites_reused"}
    counts["vision"] = {k: v for k, v in counts.get("vision", {}).items() if k != "seconds"}
    return (run.models_used, run.parameters, run.prompt_versions, counts, run.anomalies,
            run.documents, results)


@pytest.mark.parametrize("enabled, stage", [(False, "local"), (True, "local"),
                                            (False, "externo")])
def test_with_the_external_use_off_the_evaluation_is_the_same(
        offer, operator_user, procedure, model, fake_external, settings, monkeypatch,
        enabled, stage):
    """REQ-122 (umbral 20): con el uso externo apagado o la etapa en `local`, el verificador no
    corre: ningún pedido, ningún hecho `external_request`, ninguna clave `externo` ni
    `facts["verificador"]`, y la evaluación es igual a la de la configuración por omisión."""
    model.evaluates(local_script)
    _, (baseline,) = run_all(operator_user, procedure)
    settings.EXTERNAL_ENABLED = enabled
    settings.EXTERNAL_STAGES = {**settings.EXTERNAL_STAGES, "verificador": stage}

    def forbidden(*args, **kwargs):
        raise AssertionError("el verificador no debe correr")

    monkeypatch.setattr(verifier, "verify", forbidden)
    _, (again,) = run_all(operator_user, procedure)
    assert not fake_external.batches and not AuditEvent.objects.filter(
        event_type=EventType.EXTERNAL_REQUEST).exists()
    for column in (again.models_used, again.parameters, again.prompt_versions, again.counts):
        assert "externo" not in column
    assert all("verificador" not in r.facts for r in again.results.all())
    first, second = _fingerprint(baseline), _fingerprint(again)
    assert first[:6] == second[:6]
    # Los resultados son los mismos; las preguntas abiertas de la primera no se repiten encima.
    assert [r[:6] for r in first[6]] == [r[:6] for r in second[6]]


# --- Segunda lectura sobre una evaluación guardada (T-481) --------------------------------------


def test_the_second_reading_over_a_saved_evaluation_saves_a_partial_derived_run(
        offer, operator_user, procedure, model, fake_external, numbers):
    """REQ-124, REQ-242, REQ-243 (T-481; antes lo medía `--verificador-sobre`): sobre la evaluación
    guardada, sin la GPU (ningún pedido local nuevo), se guarda una evaluación derivada PARCIAL con solo
    los puntos enviados; la de origen no cambia; el punto que no se corrobora apunta al resultado de
    origen como anterior y trae el «antes» y el «después»."""
    declaration = numbers["declaracion"]
    runs = evaluate_saved(operator_user, procedure, model, fake_external, {
        verifier.custom_id_of(offer, declaration): answer("no", reasoning="La cita no alcanza.")})
    (origin,) = runs
    local_calls = len(model.calls) + len(model.contrast_calls)
    classify_documents(offer)
    authorization = authorize(operator_user, procedure, [offer])
    before = set(am.Run.objects.values_list("pk", flat=True))
    origin_results = {r.requirement.number: (r.pk, r.outcome) for r in origin.results.all()}

    (saved,) = verifier.second_reading(authorization, user=operator_user)

    assert len(model.calls) + len(model.contrast_calls) == local_calls
    (derived,) = am.Run.objects.exclude(pk__in=before)
    assert derived.pk == saved.runs[0].pk
    assert derived.parameters["derivada_de"] == {"evaluacion": origin.pk, "numero": origin.number}
    assert derived.parameters["autorizacion"] == authorization.pk
    assert derived.models_used["externo"]["etapas"]["verificador"] == "externo"
    # Solo los tres «Cumple» con cita, no los 32 puntos de la oferta.
    assert derived.results.count() == 3 < origin.results.count()
    changed = derived.results.get(requirement=declaration)
    assert (changed.outcome, changed.doubt) == ("no_determinado", "sin_corroborar")
    assert changed.previous_id == origin.results.get(requirement=declaration).pk
    mark = changed.facts["verificador"]
    assert mark["antes"]["resultado"] == "cumple" and mark["despues"]["resultado"] == "no_determinado"
    # La evaluación de origen y sus resultados no cambian (la base es de solo inserción).
    assert {r.requirement.number: (r.pk, r.outcome) for r in origin.results.all()} == origin_results
    assert (saved.confirmed, saved.not_confirmed) == (2, 1)


def test_the_stage_off_does_not_run_and_saves_nothing(
        offer, operator_user, procedure, model, fake_external, settings):
    """REQ-122, REQ-241 (T-481; antes `--verificador-sobre` sin la etapa encendida): con el uso externo
    apagado o la etapa en `local`, la segunda lectura no corre, no manda nada y no guarda nada."""
    runs = evaluate_saved(operator_user, procedure, model, fake_external)
    classify_documents(offer)
    authorization = authorize(operator_user, procedure, [offer])
    before = am.Run.objects.count()
    for enabled, stage in ((False, "externo"), (True, "local")):
        settings.EXTERNAL_ENABLED = enabled
        settings.EXTERNAL_STAGES = {**settings.EXTERNAL_STAGES, "verificador": stage}
        with pytest.raises(verifier.StageOff):
            verifier.second_reading(authorization, user=operator_user)
    assert am.Run.objects.count() == before and not fake_external.messages
    assert not AuditEvent.objects.filter(event_type=EventType.EXTERNAL_REQUEST).exists()
    assert runs


def test_a_point_marked_external_in_the_origin_is_not_sent_and_the_steps_survive_a_second_derived_run(
        offer, operator_user, procedure, model, fake_external, numbers):
    """REQ-121, REQ-243 (T-481; antes `--verificador-sobre` leía la marca de los pasos del origen): la
    marca `externo` y los documentos del grupo de lectura están en los pasos de la evaluación de origen;
    la derivada no los copia. `_saved_cells` los resuelve por `derivada_de`, también cuando se parte de
    una derivada de una derivada."""
    runs = evaluate_saved(operator_user, procedure, model, fake_external)
    (origin,) = runs
    declaration, registry = numbers["declaracion"], numbers["registro"]
    am.Step.objects.create(run=origin, offer=offer, requirement=declaration,
                           purpose=am.Purpose.GRUPO, group_index=99, parsed={"externo": True})
    classify_documents(offer)
    authorization = authorize(operator_user, procedure, [offer])

    (saved,) = verifier.second_reading(authorization, user=operator_user)

    first = derived_of(saved)
    assert declaration.number not in results_of(first)
    assert registry.number in results_of(first)
    counts = first.counts["externo"]["verificador"]
    assert counts["no_enviadas"]["requisito_externo"] == 1

    # Una derivada de la derivada: `_saved_cells` sobre los resultados de `first` lee los pasos del
    # origen (la marca del punto «declaración» y los documentos de grupo de los demás).
    derived_results = list(first.results.select_related("requirement", "run"))
    citations = {r.pk: list(r.citations.select_related("document", "reading").order_by("order"))
                 for r in derived_results}
    assert first.steps.count() == 0 and first.parameters["derivada_de"]["evaluacion"] == origin.pk
    cells = verifier._saved_cells(first, derived_results, citations)
    assert cells and all(cell.group_documents for cell in cells)
    # Y una derivada de la derivada de verdad: el origen se sigue por toda la cadena.
    second = am.Run.objects.create(
        request=first.request, offer=offer, matrix_version=first.matrix_version,
        number=first.number + 1, channel=first.channel, documents=[], norms={}, models_used={},
        parameters={"derivada_de": {"evaluacion": first.pk, "numero": first.number}},
        prompt_versions={})
    assert verifier.origin_run(second) == (origin, False)
    moved = [am.Result.objects.create(run=second, offer=offer, requirement=r.requirement,
                                      outcome=r.outcome, previous=r) for r in derived_results]
    cells = verifier._saved_cells(second, moved, {r.pk: [] for r in moved})
    assert all(cell.group_documents for cell in cells)
    # La cadena rota (el origen no existe): la celda se trata como requisito externo.
    broken = am.Run.objects.create(
        request=first.request, offer=offer, matrix_version=first.matrix_version,
        number=second.number + 1, channel=first.channel, documents=[], norms={}, models_used={},
        parameters={"derivada_de": {"evaluacion": 0}}, prompt_versions={})
    assert verifier.origin_run(broken)[1] is True


def test_the_changed_cell_has_its_own_question_even_if_an_older_one_is_still_open(
        offer, operator_user, procedure, model, fake_external, numbers):
    """REQ-124 (H-299-1, T-481): la celda que el verificador cambió tiene su propia pregunta aunque siga
    abierta la de una evaluación anterior del mismo par; la anterior no se toca."""
    moneda = numbers["moneda"]
    runs = evaluate_saved(operator_user, procedure, model, fake_external, {
        verifier.custom_id_of(offer, moneda): answer("no", MISSING_PRICE)})
    origin_result = runs[0].results.get(requirement=moneda)
    older = am.Question.objects.create(
        procedure=procedure, requirement=moneda, offer=offer, result=origin_result,
        text="¿Una pregunta anterior todavía abierta?", reason="duda")
    classify_documents(offer)
    authorization = authorize(operator_user, procedure, [offer])

    (saved,) = verifier.second_reading(authorization, user=operator_user)

    changed = derived_of(saved).results.get(requirement=moneda)
    assert am.Question.objects.filter(result=changed).count() == 1
    assert am.Question.objects.get(pk=older.pk).text == "¿Una pregunta anterior todavía abierta?"


def test_the_instruction_is_registered_and_within_its_limit():
    """REQ-119, REQ-122: `verificador-v3` es la instrucción de la etapa (la v1 y la v2 siguen
    publicadas, sin editar), existe y cumple el tope de las instrucciones no decisoras (50 líneas,
    5.000 caracteres)."""
    from django.conf import settings

    instruction = verifier.load_instruction()
    assert settings.EXTERNAL_PROMPT_VERSIONS["verificador"] == instruction.version == "verificador-v3"
    assert len(instruction.text.splitlines()) <= 50 and len(instruction.text) <= 5000
    assert '"sostiene"' in instruction.text and '"falta"' in instruction.text
    assert '"pregunta"' not in instruction.text
    assert (verifier.PROMPTS_DIR / "verificador-v1.md").is_file()
    assert (verifier.PROMPTS_DIR / "verificador-v2.md").is_file()


def test_the_instruction_judges_only_what_the_requirement_asks_in_400_characters():
    """REQ-124 (T-302, D-301-2 y D-68 confirmada por el responsable el 2026-10-17): la instrucción
    manda juzgar solo la condición que el requisito nombra, sin agregar condiciones ni pedir datos
    que no exige, y deja `no` y `parcial` para cuando la cita no dice lo que la conclusión afirma;
    una condición que se mide contra un dato del procedimiento ausente de lo citado no se da por
    cumplida: «parcial» y el dato que falta (O-302-4: la cláusula «un dato del proceso que no está
    en la cita no es una falta» ya no está); el razonamiento, de hasta 400 caracteres en total."""
    text = " ".join(verifier.load_instruction().text.split())
    assert "un dato del proceso que no está en la cita" not in text
    assert "dato del proceso" not in text
    for rule in ("Juzgá solo contra lo que el requisito pide, sin agregarle condiciones ni pedir "
                 "datos que no nombra",
                 "Lo que exige otro requisito del pliego, o un dato que el requisito no pide, no "
                 "es una falta de la oferta",
                 "Si la condición se mide contra un dato del procedimiento (una fecha o un "
                 "importe) que no está en lo citado, no la des por cumplida: respondé "
                 '"parcial" y decí en "falta" qué dato falta',
                 '"no" o "parcial" solo cuando el texto no dice lo que la conclusión afirma para '
                 "una condición que el requisito nombra",
                 "de hasta 400 caracteres en total",
                 '"falta": vacía si "sostiene" es "si". Si no, en una frase corta para la Comisión, '
                 "el dato que el requisito pide y el texto citado no trae, sin repetir el "
                 "requisito ni la cita"):
        assert rule in text, rule


def test_a_reasoning_over_400_characters_is_cut_with_a_mark_and_the_answer_stays_valid(
        offer, operator_user, procedure, model, fake_external, numbers):
    """REQ-124 (T-302, D-301-2; T-301: razonamientos de hasta 497 caracteres): el código recorta el
    razonamiento a 400 caracteres con la marca «…» y la respuesta sigue valiendo: la celda pasa a
    «no determinado» igual y el hecho del registro conserva la respuesta completa."""
    long = ("La cita muestra el precio total pero no dice nada del dato que pide el requisito. " * 7
            )[:497]
    assert len(long) == 497
    sostiene, reasoning, _ = verifier.parse(answer("parcial", reasoning=long))
    assert sostiene == "parcial" and len(reasoning) <= 400 and reasoning.endswith("…")
    moneda = numbers["moneda"]
    _, _, (saved,) = second_reading(operator_user, procedure, model, fake_external, {
        verifier.custom_id_of(offer, moneda): answer("parcial", reasoning=long)})
    changed = results_of(derived_of(saved))[moneda.number]
    assert (changed.outcome, changed.doubt) == ("no_determinado", "sin_corroborar")
    mark = changed.facts["verificador"]
    assert mark["respuesta"] == "parcial" and 300 < len(mark["razonamiento"]) <= 400
    assert mark["razonamiento"].endswith("…") and "anomalia" not in mark
    event = AuditEvent.objects.get(pk=mark["hecho"])
    assert long in json.dumps(event.detail["respuesta"], ensure_ascii=False)


def test_a_missing_over_300_characters_is_cut_with_a_mark():
    """REQ-124 (T-302, O-302-1): lo que falta según el verificador se recorta a 300 caracteres,
    contada la marca «…» del recorte, y la respuesta sigue valiendo; una `falta` corta queda
    entera."""
    long = ("el número de inscripción vigente en el registro de proveedores del organismo " * 6
            )[:380].strip()
    assert len(long) > verifier.MISSING_MAX_CHARS
    sostiene, _, missing = verifier.parse(answer("parcial", long))
    assert sostiene == "parcial"
    assert len(missing) <= verifier.MISSING_MAX_CHARS == 300 and missing.endswith("…")
    assert missing.rstrip("…").strip() in long
    assert verifier.parse(answer("parcial", MISSING_PRICE))[2] == MISSING_PRICE


# --- Una oferta tras otra, un pedido por punto (T-481; antes, los lotes juntos de T-302) -----------


def docs_of(offer):
    return {d.title: d for d in om.Document.objects.filter(offer=offer)}


def real_cell(requirement, document, text, *, outcome=combine.OUT_CUMPLE, flagged=False,
              group=(), portal=(), question=""):
    """Una celda con un requisito real de la matriz y una cita de `document` (sin lectura: sin
    contexto)."""
    found = SimpleNamespace(document=document, page=1, text=text, reading=None, char_start=0,
                            char_end=len(text))
    combined = combine.Combined(outcome=outcome, doubt="", citations=[found],
                                portal=list(portal), explanation="Explicación.",
                                question=question)
    return verifier.Cell(requirement=requirement, text=grounds.requirement_text(requirement),
                         combined=combined, external_flagged=flagged,
                         group_documents=tuple(group) or (document.pk,))


def _three_offers_with_a_cell(procedure, operator_user, numbers):
    jobs = []
    for name in ("Oferente Uno", "Oferente Dos", "Oferente Tres"):
        offer = make_offer(procedure, operator_user, name, {"oferta.pdf": [DECLARATION, PRICES]})
        classify_documents(offer)
        cell = real_cell(numbers["moneda"], docs_of(offer)["oferta.pdf"], PRICES)
        jobs.append(verifier.Job([cell], offer, f"prueba-{name}"))
    return jobs


def authorize_jobs(user, procedure, jobs):
    """Una autorización con lo que citan las celdas de `jobs` (sin pasar por una evaluación guardada)."""
    points = {job.offer.pk: [(cell.requirement, list(verifier.cited_documents(cell.combined)))
                             for cell in job.cells] for job in jobs}
    return authorize(user, procedure, [job.offer for job in jobs], points=points)


def test_the_offers_are_sent_one_request_per_point_in_direct_mode_and_never_in_batches(
        procedure, operator_user, fake_external, fake_ai, numbers):
    """REQ-124, REQ-244 (T-481, ADR-0108; antes, los lotes de todas las ofertas se creaban juntos): la
    etapa sale solo en modo directo, un pedido por punto, uno tras otro y sin crear ningún lote; cada
    oferta conserva su envío del libro, sus pedidos y su gasto, y cada pedido lleva la autorización."""
    jobs = _three_offers_with_a_cell(procedure, operator_user, numbers)
    authorization = authorize_jobs(operator_user, procedure, jobs)
    fake_external.enable(verifier.STAGE)
    fake_external.respond(answer("parcial", MISSING_PRICE))

    done = verifier.verify_many(jobs, authorization=authorization)

    assert not fake_external.batches and len(fake_external.messages) == 3
    assert fake_external.clock == 0 and all(d.sent.mode == "directo" for d in done)
    assert all(d.sent.batch_id is None for d in done)
    for item, job in zip(done, jobs):
        assert [c.cell for c in item.checked] == job.cells
        (checked,) = item.checked
        assert checked.answer == "parcial" and checked.changed
        assert item.sent.summary()["pedidos"] == 1
        assert item.record()["counts"]["verificador"]["pedidos"] == 1
        assert item.run_kind == "segunda_lectura" and item.run_id == f"autorizacion-{authorization.pk}"
    total = sum(d.sent.cost_usd for d in done)
    assert verifier.spent(done) == total and total > 0
    events = external_requests()
    assert len(events) == 3
    assert {e.detail["modo"] for e in events} == {"directo"}
    assert {e.detail["autorizacion"] for e in events} == {authorization.pk}


def test_one_offer_alone_sends_one_direct_request(procedure, operator_user, fake_external,
                                                  fake_ai, numbers):
    """REQ-124 (T-481): `verify` de una oferta es el caso de una sola: un pedido directo, sin lote."""
    (job, *_) = _three_offers_with_a_cell(procedure, operator_user, numbers)
    authorization = authorize_jobs(operator_user, procedure, [job])
    fake_external.enable(verifier.STAGE)
    fake_external.respond(SI)
    done = verifier.verify(job.cells, offer=job.offer, run_id=job.run_id,
                          authorization=authorization)
    assert not fake_external.batches and len(fake_external.messages) == 1
    assert done.sent.summary()["pedidos"] == 1 and not done.anomalies


def test_a_cap_stops_the_next_offer_but_not_the_ones_already_sent(
        procedure, operator_user, fake_external, fake_ai, numbers, settings):
    """REQ-122, REQ-124, REQ-244 (T-481): las ofertas salen una tras otra y el tope del caso cuenta lo
    que las anteriores ya gastaron de verdad: con lugar para una sola, la primera sale y se aplica y
    la segunda y la tercera no salen (`externo_bloqueado`, motivo `tope`)."""
    jobs = _three_offers_with_a_cell(procedure, operator_user, numbers)
    authorization = authorize_jobs(operator_user, procedure, jobs)
    fake_external.enable(verifier.STAGE)
    fake_external.respond(SI)
    # El estimado de una oferta sale del bloqueo de una pasada con un tope mínimo.
    settings.EXTERNAL_CASE_CAP_USD = Decimal("0.0000001")
    (probe,) = verifier.verify_many(jobs[:1], authorization=authorization)
    estimate = Decimal(str(probe.anomalies[0]["estimado_usd"]))
    assert not fake_external.messages
    settings.EXTERNAL_CASE_CAP_USD = estimate + Decimal("0.00000001")

    done = verifier.verify_many(jobs, authorization=authorization)

    assert len(fake_external.messages) == 1
    assert done[0].sent.answers and done[0].anomalies == []
    for blocked in done[1:]:
        assert [a["motivo"] for a in blocked.anomalies] == ["tope"]
        assert blocked.checked[0].answer is None and not blocked.checked[0].changed


# --- Controles de la verificación de T-299 (H-299-1 y H-299-2) -----------------------------------


def force_send(monkeypatch):
    """Anula el filtro previo para las conclusiones (`skip_reason` y la decisión previa): lo que queda
    es la puerta sola."""
    original = verifier.skip_reason

    def forced(cell, reserved=frozenset()):
        if cell.combined.outcome in verifier.CONCLUSIONS:
            return None
        return original(cell, reserved)

    monkeypatch.setattr(verifier, "skip_reason", forced)
    monkeypatch.setattr(reading_gate, "reason", lambda cell, **kwargs: None)


def test_each_piece_enters_with_its_origin_and_the_request_has_the_plan_parameters(
        procedure, operator_user, fake_external, fake_ai, numbers):
    """REQ-121 (O-290-3), REQ-124: la oración citada entra como texto de su documento de la oferta
    (no como instrucción), el requisito como requisito y el dato del Portal como Portal, una pieza
    de cada una; el dato del Portal está en el pedido; `max_tokens` 1.500 y caché de 1 hora."""
    offer = make_offer(procedure, operator_user, "Oferente", {"oferta.pdf": [DECLARATION, PRICES]})
    document = docs_of(offer)["oferta.pdf"]
    cell = real_cell(numbers["moneda"], document, PRICES, portal=PORTAL)
    classify_documents(offer)
    authorization = authorize_jobs(operator_user, procedure, [verifier.Job([cell], offer, "p")])
    fake_external.enable(verifier.STAGE)
    fake_external.respond(SI)
    verifier.verify([cell], offer=offer, run_id="prueba", authorization=authorization)
    (payload,) = fake_external.messages
    assert "Total de la oferta: $ 535.000" in payload_text(payload)
    event = next(e for e in external_requests() if e.detail["custom_id"] == payload.custom_id)
    pieces = event.detail["filtro"]["piezas"]
    assert (pieces.get("oferta"), pieces.get("portal"), pieces.get("requisito")) == (1, 1, 1)
    params = payload.to_params()
    assert params["max_tokens"] == 1500
    assert params["system"][0]["cache_control"] == {"type": "ephemeral", "ttl": "1h"}


def test_the_model_mark_reaches_the_cell_with_the_sheet_loaded(
        procedure, operator_user, model, fake_external, fake_ai, numbers):
    """REQ-121 (P9): con la hoja cargada, la regla de los externos deja «cumple» una celda que el
    modelo marcó externa (la hoja se lee); la marca llega al verificador y la celda no se manda
    como requisito externo."""
    offer = make_offer(procedure, operator_user, "Con hoja", {
        "oferta.pdf": [DECLARATION, PRICES], "hoja.pdf": sheet_paragraphs()},
        kinds={"hoja.pdf": "compliance"})
    fake_external.enable(verifier.STAGE)
    fake_external.respond(SI)

    def script(call):
        if "Cotizar en pesos" in call.requirement:
            return says("cumple", call.quote(PRICES), external=True)
        return local_script(call)

    model.evaluates(script)
    _, runs = run_all(operator_user, procedure, offers=[offer])
    assert results_of(runs[0])[numbers["moneda"].number].outcome == "cumple"
    assert runs[0].counts["externo"]["verificador"]["no_enviadas"]["requisito_externo"] == 1


def test_the_guard_gets_the_group_and_the_cited_documents_of_the_cell(
        procedure, operator_user, fake_external, fake_ai, numbers, monkeypatch):
    """REQ-121 (defensa en profundidad): sin el filtro previo (ni `skip_reason` ni la decisión previa) y
    aun con una autorización que lista las celdas, la puerta bloquea igual la celda con la hoja en su
    grupo de lectura y la que cita la hoja, porque recibe los documentos de los dos
    (`celda_con_compliance`)."""
    offer = make_offer(procedure, operator_user, "Con hoja", {
        "oferta.pdf": [DECLARATION, PRICES], "hoja.pdf": sheet_paragraphs()},
        kinds={"hoja.pdf": "compliance"})
    docs = docs_of(offer)
    plain, sheet = docs["oferta.pdf"], docs["hoja.pdf"]
    force_send(monkeypatch)
    fake_external.enable(verifier.STAGE)
    fake_external.respond(SI)
    in_group = real_cell(numbers["moneda"], plain, PRICES, group=(plain.pk, sheet.pk))
    cited = real_cell(numbers["declaracion"], sheet, "Texto cualquiera sin relación alguna aquí.",
                      group=(plain.pk,))
    classify_documents(offer)
    authorization = authorize_jobs(operator_user, procedure,
                                   [verifier.Job([in_group, cited], offer, "p")])
    done = verifier.verify([in_group, cited], offer=offer, run_id="prueba",
                           authorization=authorization)
    assert not fake_external.batches and not fake_external.messages
    for item in done.checked:
        assert "celda_con_compliance" in item.anomaly["motivos"]
        assert item.combined.outcome == "cumple"


def test_what_is_missing_goes_into_a_question_to_the_commission_never_to_the_offeror():
    """REQ-105 (T-302, D-301-4): lo que falta, dicho por el verificador, entra en el cierre de la
    pregunta con la conclusión que se discute; si dicho así se dirigiría al oferente, o no hay nada
    que decir, no hay cierre y la pregunta sigue con la que arma el código."""
    closing = verifier.missing_closing("el plazo de vigencia de la garantía.", combine.OUT_CUMPLE)
    assert closing == ("¿La Comisión confirma, corrige o rechaza la conclusión «cumple»? Lo que no "
                       "consta en el texto citado: el plazo de vigencia de la garantía.")
    assert not combine.asks_the_offeror(closing)
    assert verifier.missing_closing("el monto en letras", combine.OUT_NO_CUMPLE).count(
        "«no cumple»") == 1
    assert verifier.missing_closing(TO_OFFEROR, combine.OUT_CUMPLE) == ""
    assert verifier.missing_closing("¿Puede el oferente aclararlo?", combine.OUT_CUMPLE) == ""
    assert verifier.missing_closing("   ", combine.OUT_CUMPLE) == ""
    assert verifier.missing_closing("algo", combine.OUT_NO_DETERMINADO) == ""


def test_the_specific_question_of_the_cell_is_kept_when_the_verifier_one_is_not_used():
    """REQ-105, O-285-7: si lo que falta según el verificador no sirve (o no lo hay), queda la
    pregunta específica que ya traía la celda."""
    cell = _cell()
    specific = "¿La Comisión puede confirmar el dato específico que falta del requisito 7?"
    cell.combined = combine.Combined(**{**cell.combined.__dict__, "question": specific})
    after, used = verifier.decide(cell, "no", missing="¿Puede el oferente aclararlo?")
    assert used is False and after.question == specific
    after, used = verifier.decide(cell, "parcial", missing="")
    assert used is False and after.question == specific and after.outcome == "no_determinado"


@pytest.mark.parametrize("failure", ["configuracion", "sostiene"])
def test_a_bad_configuration_or_a_bad_verdict_leaves_the_cell(
        offer, operator_user, procedure, model, fake_external, numbers, settings, failure):
    """REQ-124: un tope mal configurado (`ImproperlyConfigured`) no hace caer la segunda lectura y un
    valor de `sostiene` fuera de `si`, `no` y `parcial` no es una respuesta: en los dos casos cada
    punto queda «cumple» sin cambios, sin evaluación derivada, con `verificador_sin_respuesta` y su
    motivo."""
    if failure == "configuracion":
        default = SI
        settings.EXTERNAL_CASE_CAP_USD = Decimal("-1")
    else:
        default = json.dumps({"razonamiento": "x", "sostiene": "quizá", "falta": ""})
    _, _, (saved,) = second_reading(operator_user, procedure, model, fake_external,
                                    default=default)
    expected = "configuracion" if failure == "configuracion" else "respuesta_invalida"
    assert saved.runs == [] and len(saved.without_answer) == 3
    for item in saved.without_answer:
        mark = item.combined.facts["verificador"]
        assert item.combined.outcome == "cumple" and mark["respuesta"] is None
        assert mark["anomalia"]["type"] == verifier.ANOMALY
        assert mark["anomalia"]["motivo"] == expected
    counts = saved.verification.record()["counts"]["verificador"]
    assert counts["sostiene"] == {"si": 0, "no": 0, "parcial": 0}


def test_the_schema_the_reasoning_and_the_record(offer, operator_user, procedure, model,
                                                 fake_external, numbers, settings):
    """REQ-122 (P6), ADR-0055: el esquema pide primero el razonamiento y lo exige; el razonamiento
    guardado no pasa de 400 caracteres; `facts["verificador"]` lo guarda; `prompt_versions` lleva
    la huella de la instrucción; y una anomalía de la etapa (el tope) llega al registro."""
    assert list(verifier.OUTPUT_SCHEMA["properties"]) == ["razonamiento", "sostiene", "falta"]
    assert verifier.OUTPUT_SCHEMA["required"] == ["razonamiento", "sostiene", "falta"]
    _, reasoning, _ = verifier.parse(json.dumps({"razonamiento": "palabra " * 120,
                                                 "sostiene": "si", "falta": ""}))
    assert 300 < len(reasoning) <= 400
    _, _, (saved,) = second_reading(operator_user, procedure, model, fake_external, {
        verifier.custom_id_of(offer, numbers["moneda"]):
            answer("no", reasoning="El precio unitario no está.")})
    run = derived_of(saved)
    mark = results_of(run)[numbers["moneda"].number].facts["verificador"]
    assert set(mark) == {"antes", "despues", "respuesta", "razonamiento", "falta", "falta_usada",
                         "hecho", "instruccion"}
    assert mark["razonamiento"] == "El precio unitario no está."
    assert run.prompt_versions["externo"]["huellas"]["verificador"] ==         verifier.load_instruction().sha256
    # Otra evaluación completa deja «Cumple» nuevos; con el tope agotado la etapa deja su anomalía.
    settings.EXTERNAL_CASE_CAP_USD = Decimal("0.0000001")
    _, (again,) = run_all(operator_user, procedure)
    authorization = authorize(operator_user, procedure, [offer])
    (capped,) = verifier.second_reading(authorization, user=operator_user)
    stage = [a for a in capped.verification.anomalies if a.get("type") == "externo_bloqueado"]
    assert again.pk != run.pk and capped.runs == []
    assert stage and stage[0]["motivo"] == "tope" and stage[0]["etapa"] == verifier.STAGE
