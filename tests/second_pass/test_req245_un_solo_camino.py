"""No queda un tercer camino por el que la segunda lectura de los «Cumple» envíe algo sin autorización ni
protección por clase (T-485; REQ-245, REQ-240, REQ-241; ADR-0107, ADR-0108; plan 033, «Autorización y
puerta»). Datos inventados (P4) del caso de `test_reading_plan.py`, con un TEXTO CENTINELA por documento; el
doble `fake_external` registra todo lo que saldría: ninguna llamada real.

Tres capas:

1. **Estructura:** un recorrido con `ast` de todo `evaluon/` lista cada llamada a los puntos de entrada de la
   etapa, a la puerta (`guard.build`), al libro (`ledger.send`, `begin`) y al cliente. Si aparece una nueva,
   el test falla. Se prueba con un llamador de juguete que el detector sí ve.
2. **Comportamiento con llamadores de juguete:** quien llame directo a `verify_many`, `verify`, el libro o el
   cliente, sin autorización, en modo lotes, con la autorización de la otra etapa o con documentos
   reservados, no logra que salga nada: bloqueo con su motivo y su hecho, sin texto.
3. **Cierres de T-481 y T-482 (hallazgos B, C, D y E):** lo que sale es lo que el evaluador vio al
   autorizar; cada hecho de envío dice quién; dos autorizaciones simultáneas dejan una; una segunda llamada
   sobre una autorización guardada no envía ni duplica nada.
"""

import ast
import json
import threading
import time
from pathlib import Path

import pytest
from django.db import connection

from evaluon.ai.external import client as external_client
from evaluon.ai.external import guard, ledger
from evaluon.ai.external.payload import ExternalPayload
from evaluon.assessment import citations as citing
from evaluon.assessment import models as am
from evaluon.assessment import verifier
from evaluon.assessment.services import evaluate
from evaluon.audit.models import AuditEvent, Channel, EventType
from evaluon.second_pass import reading_authorize, reading_plan, reading_run
from evaluon.second_pass.reading_authorize import AuthorizationRefused
from tests.offers.conftest import (  # noqa: F401 - fixtures de la 008 y la 003
    evaluator_user,
    expected,
    matrix,
    operator_user,
    procedure,
)
from tests.second_pass.test_reading_plan import (  # noqa: F401 - el caso y sus datos
    RESERVED,
    SENTINEL,
    case,
    cite,
)
from tests.second_pass.test_reading_run import (  # noqa: F401 - ayudas y la función encendida
    authorize_it,
    clone,
    custom,
    derived,
    on,
    payload_text,
    requests,
    serve,
    state_of_the_base,
    with_all_points,
)

pytestmark = pytest.mark.django_db

CODE = Path(__file__).resolve().parents[2] / "evaluon"


# --- 1. Estructura: los únicos llamadores de la etapa ----------------------------------------------------------

ENTRY_POINTS = {"verify_many", "verify_saved", "verify_saved_many", "second_reading", "authorized_jobs",
                "saved_job"}
# `second_reading` es también el nombre del tipo de pedido de la cola (`JobKind`): como texto no cuenta.
HIDDEN_NAMES = ENTRY_POINTS - {"second_reading"}
GATE = {("guard", "build"), ("ledger", "send"), ("ledger", "begin"), ("ledger", "record_blocked"),
        ("client", "send_message"), ("client", "create_batch"), ("client", "run_batch"),
        ("ExternalPayload", "from_guard")}

# Todo lo que, en `evaluon/` fuera de la implementación de la puerta, el libro y el cliente
# (`evaluon/ai/external/`), llama a un punto de entrada de la etapa o arma o manda un pedido externo.
# Un llamador nuevo, de esta etapa o de otra, hace fallar el test: se lo revisa y recién entonces se lo suma.
EXPECTED_CALLERS = {
    # La etapa (REQ-245): solo estos dos caminos llegan a `verify_many`.
    ("assessment/services/evaluate.py", "_verify", "verify"),            # sin autorización: no envía
    ("second_pass/reading_run.py", "run_second_reading", "authorized_jobs"),   # el servicio con salida
    ("second_pass/reading_run.py", "run_second_reading", "verify_many"),
    # Dentro del propio módulo de la etapa.
    ("assessment/verifier.py", "verify", "verify_many"),
    ("assessment/verifier.py", "second_reading", "authorized_jobs"),
    ("assessment/verifier.py", "second_reading", "verify_many"),
    ("assessment/verifier.py", "authorized_jobs", "saved_job"),
    ("assessment/verifier.py", "_prepare", "guard.build"),
    ("assessment/verifier.py", "_prepare", "ledger.record_blocked"),
    ("assessment/verifier.py", "verify_many", "ledger.send"),
    # Otras etapas, cada una por su puerta (la relectura, la propuesta de la 016 y la segunda pasada).
    ("second_pass/request.py", "build", "guard.build"),
    ("second_pass/run.py", "offer", "ledger.send"),
    ("tenders/proposal/external.py", "_build", "guard.build"),
    ("tenders/proposal/external.py", "_send", "ledger.send"),
}


def callers_in(source, relative):
    """`{(archivo, función, llamada)}` de `source`: las llamadas a los puntos de entrada de la etapa y a
    la puerta, el libro y el cliente, y todo texto que sea el nombre de uno de los puntos de entrada
    (`getattr(verifier, "verify_many")`)."""
    tree = ast.parse(source)
    parents = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}

    def function_of(node):
        while node in parents:
            node = parents[node]
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                return node.name
        return "<módulo>"

    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and node.value in HIDDEN_NAMES:
            found.add((relative, function_of(node), f"texto:{node.value}"))
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", None)
        base = func.value.id if isinstance(func, ast.Attribute) and isinstance(
            func.value, ast.Name) else None
        if name in ENTRY_POINTS or (name == "verify" and base == "verifier"):
            found.add((relative, function_of(node), name))
        elif (base, name) in GATE:
            found.add((relative, function_of(node), f"{base}.{name}"))
    return found


def callers_of_the_code():
    found = set()
    for path in sorted(CODE.rglob("*.py")):
        relative = path.relative_to(CODE).as_posix()
        if relative.startswith("ai/external/") or "/migrations/" in relative:
            continue
        found |= callers_in(path.read_text(encoding="utf-8"), relative)
    return found


def test_only_the_two_allowed_callers_reach_the_verifier_stage_and_no_code_builds_an_external_request_outside_the_gate():
    """REQ-245: el conjunto de llamadores de la etapa y de todo lo que arma o manda un pedido externo es
    exactamente el esperado: `evaluate._verify` (no envía: no tiene autorización) y el servicio
    `reading_run` (con una); un llamador nuevo, o uno que se salte la puerta, rompe este test."""
    found = callers_of_the_code()

    assert found - EXPECTED_CALLERS == set(), "llamador nuevo de la etapa o de la puerta"
    assert EXPECTED_CALLERS - found == set(), "el test espera un llamador que ya no existe"


def test_the_detector_sees_a_toy_caller_and_a_toy_request_outside_the_gate():
    """REQ-245: el detector no es ciego: un llamador de juguete de `verify_many`, de `second_reading` o del
    libro, o un nombre de punto de entrada escondido en un texto, aparece fuera de lo esperado."""
    toy = (
        "from evaluon.assessment import verifier\n"
        "from evaluon.ai.external import ledger, client, guard\n"
        "def sneaky(jobs, decisions, payload):\n"
        "    verifier.verify_many(jobs)\n"
        "    verifier.verify(jobs, offer=None, run_id='x')\n"
        "    verifier.second_reading(1)\n"
        "    ledger.send(decisions)\n"
        "    client.send_message(payload)\n"
        "    guard.build(stage='verificador')\n"
        "    getattr(verifier, 'authorized_jobs')\n")

    found = callers_in(toy, "second_pass/nuevo.py")

    assert {call for _, _, call in found} == {
        "verify_many", "verify", "second_reading", "ledger.send", "client.send_message",
        "guard.build", "texto:authorized_jobs"}
    assert found - EXPECTED_CALLERS == found


def test_the_stage_builds_its_request_only_with_the_authorization_and_only_from_verify_many():
    """REQ-245: dentro de `verifier.py` el pedido de la etapa se arma en un solo lugar (`_prepare`), con la
    etapa `STAGE` y `authorization=authorization`; `_prepare` solo lo llama `verify_many`; el único envío
    es `ledger.send` en `verify_many`; ninguna otra pieza que arma pedidos nombra la etapa del verificador;
    y solo `guard.py` construye un `ExternalPayload`."""
    source = (CODE / "assessment/verifier.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    builds = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
              and isinstance(node.func, ast.Attribute) and ast.unparse(node.func) == "guard.build"]
    assert len(builds) == 1
    keywords = {k.arg: ast.unparse(k.value) for k in builds[0].keywords}
    assert keywords["stage"] == "STAGE" and keywords["authorization"] == "authorization"
    inside = {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)
              and any(child is builds[0] for child in ast.walk(node))}
    assert "_prepare" in inside
    calls_to_prepare = {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)
                        for child in ast.walk(node) if isinstance(child, ast.Call)
                        and getattr(child.func, "id", None) == "_prepare"}
    assert calls_to_prepare == {"verify_many"}
    for relative in ("second_pass/request.py", "tenders/proposal/external.py"):
        other = ast.parse((CODE / relative).read_text(encoding="utf-8"))
        names = {node.value for node in ast.walk(other)
                 if isinstance(node, ast.Constant) and isinstance(node.value, str)}
        assert not {n for n in names if n.startswith("verificador")}, relative
    from evaluon.second_pass import request

    assert request.STAGE == "relectura"
    payloads = {relative for relative in (p.relative_to(CODE).as_posix() for p in CODE.rglob("*.py"))
                if "from_guard" in (CODE / relative).read_text(encoding="utf-8")}
    assert payloads <= {"ai/external/guard.py", "ai/external/payload.py"}


# --- 2. Llamadores de juguete: no sale nada ------------------------------------------------------------------


def toy_jobs(case):  # noqa: F811
    """Los «Cumple» vigentes de las dos ofertas tal como los arma el verificador (uno por oferta)."""
    return [verifier.saved_job(case.a), verifier.saved_job(case.b)]


def facts_of_requests():
    return list(AuditEvent.objects.filter(event_type=EventType.EXTERNAL_REQUEST).order_by("pk"))


def nothing_went_out(case):  # noqa: F811
    assert case.fake.messages == [] and case.fake.batches == []
    assert not [e for e in facts_of_requests() if e.detail.get("resultado") not in ("bloqueado",)]


@pytest.mark.parametrize("mode", [None, "directo", "lotes"])
def test_a_toy_caller_without_authorization_sends_nothing_in_any_mode(case, mode):  # noqa: F811
    """REQ-245: quien llame a `verify_many` o a `verify` sin autorización, en modo directo o en lotes, no
    logra que salga nada: cada celda queda con su motivo (`sin_autorizacion` o el de su clase), no hay
    pedido ni lote ni hecho de envío."""
    jobs = toy_jobs(case)

    many = verifier.verify_many(jobs, mode=mode, user=case.user)
    one = verifier.verify(jobs[0].cells, offer=case.a, run_id="juguete", results=jobs[0].results,
                          mode=mode, user=case.user)

    nothing_went_out(case)
    assert not facts_of_requests()
    for done in [*many, one]:
        assert done.sent is None and done.checked
        assert all(item.skipped for item in done.checked)
        assert not any(item.sent for item in done.checked)
    assert any(item.skipped == "sin_autorizacion" for item in many[0].checked)
    assert {item.skipped for item in many[0].checked} <= {"sin_autorizacion", *(
        {"documento_compliance", "documento_identidad", "documento_tributario",
         "documento_previsional", "documento_sanciones", "documento_dudoso",
         "documento_sin_clasificar", "no_concluye", "decidida_por_regla",
         "criterio_de_la_comision", "sin_cita", "requisito_externo"})}


def test_a_toy_caller_in_batch_mode_even_with_authorization_is_blocked_with_its_reason_and_fact(case):  # noqa: F811
    """REQ-245, REQ-241: con una autorización válida pero en modo lotes, nada sale: cada pedido queda
    bloqueado con `modo_no_permitido` y su hecho `bloqueado`, sin texto enviado ni centinela, y no se crea un
    lote."""
    authorization, _ = authorize_it(case)

    dones = verifier.verify_many(toy_jobs(case), mode="lotes", user=case.user,
                                 authorization=authorization)

    assert case.fake.messages == [] and case.fake.batches == []
    facts = facts_of_requests()
    assert all(e.detail["resultado"] == "bloqueado" for e in facts)   # ninguno salió
    blocked = [e for e in facts if e.detail["motivo"] == ledger.MODE_NOT_ALLOWED]
    assert len(blocked) == 3   # los otros puntos de la oferta B los bloquea la puerta por no estar en la lista
    assert all(not e.detail["texto_enviado"] and not e.detail["huella_pedido"] for e in blocked)
    assert all(e.detail["autorizacion"] == authorization.pk for e in blocked)
    answered = [item for done in dones for item in done.checked if item.event_id]
    assert len(answered) >= 3 and all(item.anomaly for item in answered)
    assert not any(item.answer for item in answered)
    everything = json.dumps([e.detail for e in AuditEvent.objects.all()], ensure_ascii=False)
    assert not [key for key in SENTINEL if SENTINEL[key] in everything]


def test_a_toy_caller_with_reserved_documents_sends_only_what_is_listed_and_of_class_otro(case):  # noqa: F811
    """REQ-240, REQ-245: aunque la lista autorizada nombre cada punto y cada documento reservado (clase
    reservada, dudoso, sin clasificar, hoja de compliance, informe técnico), un llamador directo de
    `verify_many` solo logra mandar los tres puntos de clase `otro`: ningún centinela reservado sale en un
    pedido ni queda en un hecho."""
    base = reading_authorize.authorize(case.user, case.procedure,
                                       reading_plan.build(case.procedure).list_sha256)
    wide = with_all_points(case, base)

    verifier.verify_many(toy_jobs(case), user=case.user, authorization=wide)

    assert {p.custom_id for p in case.fake.messages} == {
        custom(case.a, case.r[0]), custom(case.a, case.r[1]), custom(case.b, case.r[6])}
    everything = "\n".join(payload_text(p) for p in case.fake.messages)
    records = json.dumps([e.detail for e in AuditEvent.objects.all()], ensure_ascii=False)
    for key in (*RESERVED, "sinclase", "hoja", "informe"):
        assert SENTINEL[key] not in everything and SENTINEL[key] not in records, key


def toy_build(case, *, stage="verificador", authorization=None):  # noqa: F811
    """Un pedido de juguete por la puerta, sobre el punto r0 de la oferta A (cita un documento `otro`)."""
    cell = verifier.saved_job(case.a, requirements=[case.r[0].pk]).cells[0]
    instruction = verifier.load_instruction()
    return guard.build(
        stage=stage, custom_id="juguete-1", procedure=case.procedure.pk, offer=case.a,
        cell=guard.Cell(cell.requirement, external_flagged=False, group_documents=(),
                        cited_documents=verifier.cited_documents(cell.combined)),
        system=guard.instruction(instruction.text),
        messages=[("user", verifier._message(cell, citing.PageFinder()))],
        max_tokens=verifier.MAX_TOKENS, output_schema=verifier.OUTPUT_SCHEMA,
        run_kind="juguete", run_id="juguete", instruction_name=verifier.INSTRUCTION_NAME,
        instruction_version=instruction.version, instruction_sha256=instruction.sha256,
        authorization=authorization, user=case.user, channel=Channel.COMMAND)


def test_a_toy_caller_of_the_gate_the_book_or_the_client_gets_a_block_and_cannot_send(case):  # noqa: F811
    """REQ-245: armar a mano un pedido de la etapa sin autorización lo bloquea con su motivo y su hecho
    (sin texto); lo bloqueado no entra al libro ni al cliente, un `ExternalPayload` armado a mano no se
    puede construir, y nada llega al doble."""
    blocked = toy_build(case)

    assert blocked.blocked and blocked.reason == guard.R_NO_AUTHORIZATION
    event = AuditEvent.objects.get(pk=blocked.event_id)
    assert event.detail["resultado"] == "bloqueado" and not event.detail["texto_enviado"]
    for sender in (ledger.send, ledger.begin):
        with pytest.raises(TypeError):
            sender([blocked])
    with pytest.raises(TypeError):
        ledger.send([{"stage": "verificador"}])
    with pytest.raises(TypeError):
        external_client.send_message(blocked)
    with pytest.raises(TypeError):
        ExternalPayload(stage="verificador", model="m", effort=None, thinking="off", max_tokens=10,
                        system="s", messages=(("user", "t"),), custom_id="x")
    assert case.fake.messages == [] and case.fake.batches == []
    assert not [e for e in facts_of_requests() if e.detail["resultado"] != "bloqueado"]


def test_an_authorization_of_one_stage_does_not_serve_the_other_in_either_direction(case):  # noqa: F811
    """REQ-241, REQ-245: la autorización de la relectura no sirve a esta etapa (ni por `second_reading` ni
    por `verify_many` ni por la puerta) y la de esta etapa no sirve a la relectura: bloqueo con
    `autorizacion_de_otra_etapa` y su hecho; no sale nada."""
    own, _ = authorize_it(case)
    other = clone(own, stage="relectura")

    with pytest.raises(ValueError, match="no es de la etapa"):
        verifier.second_reading(other, user=case.user)
    verifier.verify_many(toy_jobs(case), user=case.user, authorization=other)
    toward_verifier = toy_build(case, authorization=other)
    toward_relectura = toy_build(case, stage="relectura", authorization=own)

    assert case.fake.messages == [] and case.fake.batches == []
    for decision in (toward_verifier, toward_relectura):
        assert decision.blocked and guard.R_AUTH_OTHER_STAGE in decision.reasons
        assert AuditEvent.objects.get(pk=decision.event_id).detail["resultado"] == "bloqueado"
    assert {e.detail["resultado"] for e in facts_of_requests()} == {"bloqueado"}
    assert all(not e.detail["texto_enviado"] for e in facts_of_requests())


# --- 3. Hallazgo B: lo que sale es lo que el evaluador vio al autorizar -----------------------------------


def newer_evaluation(case, requirement_index=0, *, documents=None, outcome=am.Outcome.CUMPLE):  # noqa: F811
    """Una evaluación nueva de la oferta A con un resultado nuevo del punto, citando `documents`."""
    run = am.Run.objects.create(
        request=case.run_a.request, offer=case.a, matrix_version=case.version, number=2,
        channel=am.Channel.SCREEN, documents=[], norms={}, models_used={}, parameters={},
        prompt_versions={})
    result = am.Result.objects.create(
        run=run, offer=case.a, requirement=case.r[requirement_index], outcome=outcome,
        explanation="Texto nuevo de la evaluación nueva.")
    if documents:
        cite(result, documents)
    return result


def test_a_new_evaluation_between_authorizing_and_sending_keeps_the_point_from_going_out(case):  # noqa: F811
    """REQ-241, REQ-245 (hallazgo B de T-481): si después de autorizar se guarda una evaluación nueva del
    mismo punto, con los MISMOS documentos, ese punto no se envía (saldría un pasaje que el evaluador no
    vio): queda con el motivo `evaluacion_nueva` y su hecho `bloqueado` (con los dos números de resultado,
    sin texto); los demás puntos salen y el resultado nuevo no se pisa."""
    authorization, _ = authorize_it(case)
    newer = newer_evaluation(case, 0, documents=[case.docs["otro"]])

    job = serve()

    assert job.status == "done", job.error
    sent = {p.custom_id for p in case.fake.messages}
    assert sent == {custom(case.a, case.r[1]), custom(case.b, case.r[6])}
    assert SENTINEL["otro2"] in "".join(payload_text(p) for p in case.fake.messages)
    fact, = [e for e in facts_of_requests() if e.detail["requisito"] == case.r[0].pk]
    assert fact.detail["resultado"] == "bloqueado" and fact.detail["motivo"] == "evaluacion_nueva"
    assert fact.detail["filtro"] == {"resultado_listado": case.ra[0].pk,
                                     "resultado_vigente": newer.pk}
    assert fact.detail["autorizacion"] == authorization.pk and not fact.detail["texto_enviado"]
    assert "Texto nuevo" not in json.dumps(fact.detail)
    assert evaluate.current_result(case.a, case.r[0]).pk == newer.pk
    assert not am.Result.objects.filter(previous=newer).exists()
    counts = reading_run.status_of(authorization).counts
    assert counts["respondidos"] == 2


def test_a_new_evaluation_that_is_no_longer_a_cumple_does_not_go_out_either(case):  # noqa: F811
    """REQ-241 (hallazgo B): si la evaluación nueva del punto ya no es «Cumple», el punto sale de los
    candidatos y no se envía; los otros dos sí."""
    authorization, _ = authorize_it(case)
    newer_evaluation(case, 0, outcome=am.Outcome.NO_CUMPLE)

    assert serve().status == "done"

    assert {p.custom_id for p in case.fake.messages} == {
        custom(case.a, case.r[1]), custom(case.b, case.r[6])}
    assert reading_run.status_of(authorization).counts["respondidos"] == 2


def test_a_toy_caller_with_a_stale_list_cannot_send_a_changed_result_and_a_listed_one_still_goes_out(case):  # noqa: F811
    """REQ-245 (hallazgo B): lo comprueba `verify_many` mismo, no el servicio: un llamador directo con la
    autorización y los resultados vigentes de hoy manda solo los puntos cuyo resultado es el de la lista."""
    authorization, _ = authorize_it(case)
    newer_evaluation(case, 1, documents=[case.docs["otro"], case.docs["otro2"]])

    dones = verifier.verify_many(toy_jobs(case), user=case.user, authorization=authorization)

    assert {p.custom_id for p in case.fake.messages} == {
        custom(case.a, case.r[0]), custom(case.b, case.r[6])}
    changed = [item for item in dones[0].checked if item.cell.requirement.pk == case.r[1].pk]
    assert [item.skipped for item in changed] == ["evaluacion_nueva"]


# --- Hallazgo C: quién envió ------------------------------------------------------------------------------


def test_every_sending_fact_of_the_stage_says_who_authorized_and_by_which_channel(case):  # noqa: F811
    """REQ-245 (P6; hallazgo de T-481/T-483): el servicio pasa el evaluador que autorizó y el canal hasta
    cada hecho `external_request` de la etapa (los envíos y los bloqueos): ninguno queda sin quién."""
    authorization, queued = authorize_it(case)
    assert queued.requested_by_id == case.user.pk
    tm_job = serve()
    assert tm_job.status == "done", tm_job.error
    verifier.verify_many(toy_jobs(case), user=case.user, authorization=authorization,
                         channel=Channel.COMMAND, mode="lotes")  # y los bloqueos con quién

    facts = facts_of_requests()

    assert len([e for e in facts if e.detail["resultado"] == "ok"]) == 3 and len(facts) > 3
    assert [e.user_id for e in facts] == [case.user.pk] * len(facts)
    assert {e.channel for e in facts} == {Channel.COMMAND}
    assert {e.detail["autorizacion"] for e in facts} == {authorization.pk}


def test_second_reading_passes_the_user_and_the_channel_to_each_fact(case):  # noqa: F811
    """REQ-245 (P6): `second_reading(autorización, user=...)` deja el evaluador en cada hecho de envío."""
    authorization = reading_authorize.authorize(case.user, case.procedure,
                                                reading_plan.build(case.procedure).list_sha256)

    verifier.second_reading(authorization, user=case.user)

    assert len(requests()) == 3
    assert [e.user_id for e in requests()] == [case.user.pk] * 3
    assert {e.channel for e in requests()} == {Channel.COMMAND}


# --- Hallazgo D: dos autorizaciones simultáneas ------------------------------------------------------------


@pytest.mark.django_db(transaction=True)
def test_two_simultaneous_authorizations_leave_only_one(case, monkeypatch):  # noqa: F811
    """REQ-244, REQ-245: dos autorizaciones del mismo procedimiento a la vez, con dos hilos: una sola queda
    vigente y la otra se rechaza con `autorizacion_vigente`. Sin el bloqueo del procedimiento
    (`select_for_update` de `reading_authorize._save`) las dos guardarían su lista."""
    wanted = reading_plan.build(case.procedure).list_sha256
    real = reading_plan.build
    barrier = threading.Barrier(2, timeout=30)
    outcomes = []

    def slow(procedure):
        listing = real(procedure)
        time.sleep(0.6)  # que ninguna haya guardado cuando la otra comprueba
        return listing

    def attempt():
        try:
            barrier.wait()
            outcomes.append(reading_authorize.authorize(case.user, case.procedure, wanted).pk)
        except AuthorizationRefused as refused:
            outcomes.append(refused.reason)
        finally:
            connection.close()

    with monkeypatch.context() as patched:
        patched.setattr(reading_plan, "build", slow)
        threads = [threading.Thread(target=attempt) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(60)

    from evaluon.second_pass.models import Authorization

    assert "autorizacion_vigente" in outcomes
    assert len([o for o in outcomes if isinstance(o, int)]) == 1 and len(outcomes) == 2
    assert Authorization.objects.filter(stage="verificador").count() == 1


# --- Hallazgo E: una segunda llamada sobre una autorización guardada ---------------------------------------


def test_a_second_call_over_an_already_saved_authorization_sends_and_duplicates_nothing(case):  # noqa: F811
    """REQ-244, REQ-245: con la autorización ya guardada, `second_reading` otra vez no envía ni paga
    nada, no crea otra evaluación, resultado ni pregunta; y un llamador con los trabajos viejos (de antes
    del guardado) lee del registro lo ya respondido, no manda nada y su guardado no aplica ni duplica."""
    authorization = reading_authorize.authorize(case.user, case.procedure,
                                                reading_plan.build(case.procedure).list_sha256)
    old_jobs = verifier.authorized_jobs(authorization)
    first = verifier.second_reading(authorization, user=case.user)
    assert sum(len(entry.applied) for entry in first) == 3 and derived(authorization).count() == 2
    paid, messages, base = len(requests()), len(case.fake.messages), state_of_the_base()

    again = verifier.second_reading(authorization, user=case.user)

    assert [len(entry.applied) for entry in again] == [0, 0]
    assert len(requests()) == paid and len(case.fake.messages) == messages
    assert state_of_the_base() == base
    stale = verifier.verify_many(old_jobs, user=case.user, authorization=authorization)
    saved = verifier.save_second_reading(authorization, old_jobs, stale, user=case.user)
    assert len(requests()) == paid and len(case.fake.messages) == messages
    assert [len(entry.applied) for entry in saved] == [0, 0]
    assert state_of_the_base() == base and derived(authorization).count() == 2
