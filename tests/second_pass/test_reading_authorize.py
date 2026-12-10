"""Autorizar la segunda lectura de los «Cumple» (`reading_authorize`; T-482; REQ-240, REQ-241, REQ-244;
ADR-0107, ADR-0108; plan 033, «Autorización y puerta»). Datos inventados (P4) del caso de
`test_reading_plan.py`; sin red (`fake_external`): nada se manda ni se encola.
"""

from decimal import Decimal

import pytest
from django.conf import settings

from evaluon.accounts.permissions import RoleRejected
from evaluon.ai.external import guard
from evaluon.assessment import citations as citing
from evaluon.assessment import models as am
from evaluon.assessment import verifier
from evaluon.audit import services as audit
from evaluon.audit.models import AuditEvent, Channel, EventType, Outcome
from evaluon.second_pass import models as sp
from evaluon.second_pass import reading_authorize, reading_plan
from evaluon.second_pass.reading_authorize import AuthorizationRefused
from evaluon.tenders import models as tm
from tests.second_pass.test_reading_plan import (  # noqa: F401 - el caso y sus datos
    RESERVED,
    SENTINEL,
    case,
    entry_of,
)
from tests.offers.conftest import (  # noqa: F401 - fixtures de la 008 y la 003
    evaluator_user,
    expected,
    matrix,
    operator_user,
    procedure,
)

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def on(case):  # noqa: F811
    """La función encendida (el interruptor y la etapa `verificador` en `externo`), con el doble del
    servicio; nada sale de verdad."""
    case.fake.enable("verificador")
    case.jobs0 = tm.Job.objects.count()  # los pedidos que ya traen los datos de prueba


def events(kind, outcome=None):
    queryset = AuditEvent.objects.filter(event_type=kind)
    return queryset.filter(outcome=outcome) if outcome else queryset


def external_requests():
    return events(EventType.EXTERNAL_REQUEST).count()


def sha(case):
    return reading_plan.build(case.procedure).list_sha256


def authorize_it(case, **options):
    return reading_authorize.authorize(case.user, case.procedure, sha(case), **options)


def rejection(reason):
    return [e for e in events(EventType.SECOND_PASS_AUTH, Outcome.REJECTED)
            if e.detail.get("motivo") == reason]


# --- Quién puede ---------------------------------------------------------------------------------


@pytest.mark.parametrize("who", ["operator", "no_commission", "anonymous"])
def test_only_an_evaluator_can_authorize(case, who, no_commission_user):
    """REQ-241: operador, usuario sin rol de la Comisión y sin ingresar no autorizan: `RoleRejected`,
    el hecho `rejected`, nada guardado, ningún pedido externo."""
    user = {"operator": case.operator, "no_commission": no_commission_user, "anonymous": None}[who]
    wanted = sha(case)
    before = events(EventType.REJECTED).count()
    with pytest.raises(RoleRejected):
        reading_authorize.authorize(user, case.procedure, wanted)
    assert events(EventType.REJECTED).count() == before + 1
    assert sp.Authorization.objects.count() == 0 and tm.Job.objects.count() == case.jobs0
    assert not events(EventType.SECOND_PASS_AUTH).exists() and external_requests() == 0


def test_can_authorize_is_only_for_the_evaluator(case, no_commission_user):
    """REQ-241: la pantalla decide con esto si muestra el botón."""
    assert reading_authorize.can_authorize(case.user)
    assert not reading_authorize.can_authorize(case.operator)
    assert not reading_authorize.can_authorize(no_commission_user)
    assert not reading_authorize.can_authorize(None)


def test_the_function_off_rejects(case, monkeypatch):
    """REQ-241: con la función apagada (el interruptor o la etapa en `local`) se rechaza con el
    motivo, queda el hecho `rejected` y no se guarda ni se encola nada."""
    wanted = sha(case)
    # Con un contexto propio: lo que se cambia acá se deshace antes de que termine el test, y no
    # después de que se restaure la configuración de la prueba (quedaría el interruptor encendido).
    for turn_off in (lambda patch: patch.setattr(settings, "EXTERNAL_ENABLED", False),
                     lambda patch: patch.setitem(settings.EXTERNAL_STAGES, "verificador",
                                                 "local")):
        with monkeypatch.context() as patch:
            turn_off(patch)
            assert not reading_authorize.enabled()
            with pytest.raises(AuthorizationRefused) as refused:
                reading_authorize.authorize(case.user, case.procedure, wanted)
            assert refused.value.reason == "funcion_apagada"
    assert len(rejection("funcion_apagada")) == 2
    assert all(e.detail["etapa"] == "verificador" for e in rejection("funcion_apagada"))
    assert sp.Authorization.objects.count() == 0 and tm.Job.objects.count() == case.jobs0


def test_the_relectura_switch_does_not_turn_this_stage_on(case, monkeypatch):
    """REQ-241: la etapa de la relectura en `externo` no enciende esta: se mira la suya."""
    monkeypatch.setitem(settings.EXTERNAL_STAGES, "verificador", "local")
    monkeypatch.setitem(settings.EXTERNAL_STAGES, "relectura", "externo")
    with pytest.raises(AuthorizationRefused) as refused:
        authorize_it(case)
    assert refused.value.reason == "funcion_apagada"


# --- Cada causa de rechazo -------------------------------------------------------------------------


def test_a_list_that_changed_while_the_evaluator_looked_is_rejected(case):
    """REQ-241: si la huella no es la que el evaluador vio, se rechaza con `lista_cambiada`, con la
    lista nueva para que la pantalla la muestre; nada guardado."""
    seen = sha(case)
    case.classify(case.docs["otro2"], "tributario")  # cambia la clase de un documento
    with pytest.raises(AuthorizationRefused) as refused:
        reading_authorize.authorize(case.user, case.procedure, seen)
    assert refused.value.reason == "lista_cambiada"
    assert refused.value.listing.list_sha256 != seen
    (event,) = rejection("lista_cambiada")
    assert event.detail["visto"] == seen and event.detail["list_sha256"] == refused.value.listing.list_sha256
    assert sp.Authorization.objects.count() == 0 and tm.Job.objects.count() == case.jobs0
    for wrong in ("", "0" * 64, None, 5):
        with pytest.raises(AuthorizationRefused):
            reading_authorize.authorize(case.user, case.procedure, wrong)


def test_with_nothing_that_can_go_out_it_is_rejected(case):
    """REQ-240, REQ-244: sin ningún punto que pueda salir (todos con decisión de la Comisión), se
    rechaza con `sin_puntos`."""
    for result in (case.ra[0], case.ra[1], case.rb[6]):
        event = audit.record(EventType.EVAL_DECISION, outcome=Outcome.OK, channel=Channel.SCREEN,
                             user=case.user)
        am.Decision.objects.create(result=result, action=am.Action.CONFIRMAR, user=case.user,
                                   event=event)
    with pytest.raises(AuthorizationRefused) as refused:
        authorize_it(case)
    assert refused.value.reason == "sin_puntos"
    assert rejection("sin_puntos")[0].detail["puntos"] == 0
    assert sp.Authorization.objects.count() == 0


def test_a_procedure_without_an_evaluation_is_rejected_as_without_points(case):
    """REQ-244: un procedimiento sin evaluación guardada: `sin_puntos`."""
    other = tm.Procedure.objects.create(
        number="SIN-EVALUACION-SINTETICO", procedure_type="Contratación sintética",
        subject="Procedimiento inventado", authorization_date="2026-01-15",
        created_by=case.operator)
    with pytest.raises(AuthorizationRefused) as refused:
        reading_authorize.authorize(case.user, other, reading_plan.build(other).list_sha256)
    assert refused.value.reason == "sin_puntos"


def test_an_estimate_over_the_case_cap_is_rejected_without_a_job(case, monkeypatch):
    """REQ-244: el estimado más lo ya gastado pasa el tope del procedimiento: `tope_superado`, sin
    autorización y sin pedido."""
    audit.record(EventType.EXTERNAL_REQUEST, outcome=Outcome.OK, channel=Channel.COMMAND,
                 detail={"procedimiento": case.procedure.pk, "resultado": "ok",
                         "costo_usd": 4.99})
    before = external_requests()
    monkeypatch.setattr(settings, "EXTERNAL_CASE_CAP_USD", Decimal("5.00"))
    wanted = sha(case)
    assert reading_plan.build(case.procedure).estimate_usd > Decimal("0.01")
    with pytest.raises(AuthorizationRefused) as refused:
        reading_authorize.authorize(case.user, case.procedure, wanted)
    assert refused.value.reason == "tope_superado"
    (event,) = rejection("tope_superado")
    assert event.detail["tope"] == "procedimiento" and Decimal(event.detail["gastado_usd"]) == Decimal("4.99")
    assert sp.Authorization.objects.count() == 0 and tm.Job.objects.count() == case.jobs0
    assert external_requests() == before


def test_an_estimate_over_the_month_cap_is_rejected(case, monkeypatch):
    """REQ-244: también el tope del mes."""
    monkeypatch.setattr(settings, "EXTERNAL_MONTH_CAP_USD", Decimal("0.0001"))
    with pytest.raises(AuthorizationRefused) as refused:
        authorize_it(case)
    assert refused.value.reason == "tope_superado"
    assert rejection("tope_superado")[0].detail["tope"] == "mes"
    assert sp.Authorization.objects.count() == 0


def test_a_model_without_a_price_or_a_bad_configuration_is_rejected(case, monkeypatch):
    """REQ-244: sin precio no hay estimado: `sin_precio`; un tope mal configurado: `configuracion`."""
    with monkeypatch.context() as patch:
        patch.setitem(settings.EXTERNAL_MODELS, "verificador", "modelo-sin-precio")
        with pytest.raises(AuthorizationRefused) as refused:
            authorize_it(case)
        assert refused.value.reason == "sin_precio"
    with monkeypatch.context() as patch:
        patch.setattr(settings, "EXTERNAL_CASE_CAP_USD", "no-es-un-numero")
        with pytest.raises(AuthorizationRefused) as refused:
            authorize_it(case)
        assert refused.value.reason == "configuracion"
    assert sp.Authorization.objects.count() == 0 and tm.Job.objects.count() == case.jobs0


def test_a_second_authorization_while_one_is_unsaved_is_rejected_even_if_all_its_points_were_paid(case):
    """REQ-244 (T-485): «abierta» es una autorización de esta etapa sin guardado, aunque todos sus puntos ya
    estén pagados (un guardado que falló): otra autorización repagaría lo mismo. Solo el guardado
    (`second_pass_prop` de la fase `guardado`) la cierra."""
    first = authorize_it(case)
    with pytest.raises(AuthorizationRefused) as refused:
        authorize_it(case)
    assert refused.value.reason == "autorizacion_vigente"
    assert sp.Authorization.objects.count() == 1
    # un pedido bloqueado y uno con error: siguen trabando
    audit.record(EventType.EXTERNAL_REQUEST, outcome=Outcome.REJECTED, channel=Channel.COMMAND,
                 detail={"autorizacion": first.pk, "oferta": case.a.pk,
                         "requisito": case.r[1].pk, "resultado": "bloqueado"})
    with pytest.raises(AuthorizationRefused):
        authorize_it(case)
    # TODOS los puntos pagados y sin guardado: antes no trababa y repagaba; ahora sigue trabado
    for oferta, requisito in ((case.a.pk, case.r[0].pk), (case.a.pk, case.r[1].pk),
                              (case.b.pk, case.r[6].pk)):
        audit.record(EventType.EXTERNAL_REQUEST, outcome=Outcome.OK, channel=Channel.COMMAND,
                     detail={"autorizacion": first.pk, "oferta": oferta, "requisito": requisito,
                             "resultado": "ok"})
    with pytest.raises(AuthorizationRefused) as refused:
        authorize_it(case)
    assert refused.value.reason == "autorizacion_vigente"
    assert sp.Authorization.objects.count() == 1
    # el guardado de OTRA autorización o de otra etapa no la cierra
    audit.record(EventType.SECOND_PASS_PROP, outcome=Outcome.OK, channel=Channel.COMMAND,
                 detail={"etapa": "verificador", "fase": "guardado", "autorizacion": first.pk + 1000})
    audit.record(EventType.SECOND_PASS_PROP, outcome=Outcome.OK, channel=Channel.COMMAND,
                 detail={"etapa": "relectura", "fase": "guardado", "autorizacion": first.pk})
    with pytest.raises(AuthorizationRefused):
        authorize_it(case)
    # con su guardado ya no está abierta
    audit.record(EventType.SECOND_PASS_PROP, outcome=Outcome.OK, channel=Channel.COMMAND,
                 detail={"etapa": "verificador", "fase": "guardado", "autorizacion": first.pk})
    second = authorize_it(case)
    assert second.pk != first.pk and sp.Authorization.objects.count() == 2


def test_an_authorization_of_the_relectura_does_not_block_this_stage(case):
    """REQ-241: una autorización de la relectura sin usar para el mismo procedimiento no cuenta."""
    event = audit.record(EventType.SECOND_PASS_AUTH, outcome=Outcome.OK, channel=Channel.SCREEN,
                         user=case.user)
    sp.Authorization.objects.create(
        procedure=case.procedure, user=case.user, provider="anthropic", host="api.anthropic.com",
        model="m", mode=sp.Mode.DIRECTO, parameters={}, estimate_usd=Decimal("0.1"),
        case_cap_usd=Decimal("5"), spent_before_usd=Decimal("0"), list_sha256="1" * 64,
        plan={"ofertas": [{"oferta": case.a.pk, "puntos": [{"requisito": case.r[0].pk}]}]},
        event=event)
    assert authorize_it(case).stage == "verificador"


# --- Autorizar -------------------------------------------------------------------------------------


def test_authorizing_saves_the_list_the_fact_and_nothing_else(case):
    """REQ-241, REQ-244: la autorización guarda quién, cuándo, el servicio, el modelo, el modo, los
    parámetros, el estimado, el tope, lo gastado, la huella y la copia de la lista, con la etapa
    `verificador`; deja el hecho `second_pass_auth` `ok` con `detalle.etapa`; no encola ningún pedido,
    no crea ninguna evaluación y no sale ningún pedido externo."""
    listing = reading_plan.build(case.procedure)
    runs, results, jobs = am.Run.objects.count(), am.Result.objects.count(), tm.Job.objects.count()
    requests = external_requests()
    authorization = reading_authorize.authorize(case.user, case.procedure, listing.list_sha256)
    assert authorization.stage == sp.Stage.VERIFICADOR == "verificador"
    assert authorization.user == case.user and authorization.procedure == case.procedure
    assert (authorization.provider, authorization.host) == ("anthropic", "api.anthropic.com")
    assert authorization.model == listing.model and authorization.mode == "directo"
    assert authorization.parameters == reading_plan.parameters() == {
        "effort": settings.EXTERNAL_EFFORT["verificador"],
        "thinking": settings.EXTERNAL_THINKING["verificador"], "max_tokens": verifier.MAX_TOKENS}
    assert authorization.estimate_usd == listing.estimate_usd > 0
    assert authorization.case_cap_usd == listing.cap_usd == Decimal(
        str(settings.EXTERNAL_CASE_CAP_USD))
    assert authorization.spent_before_usd == 0
    assert authorization.list_sha256 == listing.list_sha256
    assert authorization.plan == listing.plan and authorization.plan["etapa"] == "verificador"
    assert authorization.at is not None
    assert entry_of(listing, case.a)["puntos_no_enviados"]
    event = authorization.event
    assert event.event_type == EventType.SECOND_PASS_AUTH and event.outcome == Outcome.OK
    assert event.user == case.user and event.detail["etapa"] == "verificador"
    assert event.detail["list_sha256"] == listing.list_sha256 and event.detail["puntos"] == 3
    assert event.detail["modo"] == "directo" and event.detail["modelo"] == listing.model
    assert event.detail["puntos_autorizados"] == [
        {"oferta": case.a.pk, "requisito": case.r[0].pk},
        {"oferta": case.a.pk, "requisito": case.r[1].pk},
        {"oferta": case.b.pk, "requisito": case.r[6].pk}]
    assert event.detail["documentos"] == sorted(
        [case.docs["otro"].pk, case.docs["otro2"].pk, case.docs_b["otro"].pk])
    assert event.detail["no_enviados_por_motivo"]["documento_identidad"] == 2
    assert event.detail["por_regla_por_motivo"]["sin_cita"] == 1
    assert (am.Run.objects.count(), am.Result.objects.count(), tm.Job.objects.count()) == (
        runs, results, jobs)
    assert external_requests() == requests == 0
    assert case.fake.messages == [] and case.fake.batches == []


def test_the_record_carries_no_text_of_any_document(case):
    """REQ-241 (P4, P6): ni el hecho ni la lista guardada llevan texto de un documento: ningún
    centinela, de una clase reservada ni de un documento `otro`; solo ids y cuentas."""
    authorization = authorize_it(case)
    with pytest.raises(AuthorizationRefused):
        authorize_it(case)  # un rechazo también
    seen = str(authorization.event.detail) + str(authorization.plan)
    seen += "".join(str(e.detail) for e in events(EventType.SECOND_PASS_AUTH))
    assert "ZORVANTIQ" not in seen
    for key in (*RESERVED, "otro", "b_otro"):
        assert SENTINEL[key] not in seen


def test_the_authorization_is_saved_by_the_evaluator_with_the_state_of_the_moment(case):
    """REQ-241: quién y cuándo: el evaluador que autorizó, en el momento; el gasto previo es el del
    libro en ese momento."""
    audit.record(EventType.EXTERNAL_REQUEST, outcome=Outcome.OK, channel=Channel.COMMAND,
                 detail={"procedimiento": case.procedure.pk, "resultado": "ok", "costo_usd": 0.5})
    authorization = authorize_it(case)
    assert authorization.spent_before_usd == Decimal("0.5000")
    assert Decimal(authorization.event.detail["gastado_usd"]) == Decimal("0.5")


# --- La autorización guardada pasa la puerta ---------------------------------------------------------


def request_for(case, offer, cell, authorization, *, pieces=None, requirement=None, stage="verificador",
                custom_id=None):
    """El pedido de un punto, armado como lo hace `verifier._prepare`, contra la puerta."""
    instruction = verifier.load_instruction()
    custom_id = custom_id or verifier.custom_id_of(offer, cell.requirement)
    return guard.build(
        stage=stage, custom_id=custom_id, procedure=offer.procedure_id, offer=offer,
        cell=guard.Cell(requirement or cell.requirement,
                        external_flagged=bool(cell.external_flagged),
                        group_documents=tuple(cell.group_documents),
                        cited_documents=verifier.cited_documents(cell.combined)),
        system=guard.instruction(instruction.text),
        messages=[("user", pieces or verifier._message(cell, citing.PageFinder()))],
        max_tokens=verifier.MAX_TOKENS, output_schema=verifier.OUTPUT_SCHEMA,
        cache_system_ttl=verifier.CACHE_TTL, run_kind="segunda_lectura",
        run_id=f"autorizacion-{authorization.pk}", instruction_name=verifier.INSTRUCTION_NAME,
        instruction_version=instruction.version, instruction_sha256=instruction.sha256,
        authorization=authorization)


def cells_of(case):
    from evaluon.second_pass import reading_plan as plan
    return {(offer.pk, result.requirement_id): cell
            for offer, pairs in plan._candidates(case.procedure) for result, cell in pairs}


def test_the_saved_authorization_passes_the_guard_for_its_points_and_documents_only(case):
    """REQ-241, REQ-240: con la autorización guardada, el pedido real de cada punto autorizado pasa la
    puerta; el de todo otro punto (clase reservada, sin clasificar, compliance, informe técnico,
    decidido por la Comisión, ya leído) no; ni un documento de otro punto ni una autorización de la
    relectura o de otra oferta."""
    authorization = authorize_it(case)
    cells = cells_of(case)
    authorized = {(entry["oferta"], p["requisito"]) for entry in authorization.plan["ofertas"]
                  for p in entry["puntos"]}
    assert len(authorized) == 3
    offers = {case.a.pk: case.a, case.b.pk: case.b}
    for key, cell in cells.items():
        decision = request_for(case, offers[key[0]], cell, authorization)
        if key in authorized:
            assert isinstance(decision, guard.Admitted), (key, getattr(decision, "reasons", None))
            assert decision.payload.authorization_id == authorization.pk
        else:
            assert decision.blocked, key
    # un documento de otro punto: el punto r0 de A pide con el documento `otro2` (de r1)
    cell = cells[(case.a.pk, case.r[0].pk)]
    other = cells[(case.a.pk, case.r[1].pk)]
    mixed = verifier._message(other, citing.PageFinder())
    blocked = request_for(case, case.a, cell, authorization, pieces=mixed,
                          custom_id="verificador-mezclado")
    assert blocked.blocked and "documento_no_autorizado" in blocked.reasons
    # el punto autorizado de la otra oferta también pasa, y uno cruzado con otro requisito no
    other_offer = request_for(case, case.b, cells[(case.b.pk, case.r[6].pk)], authorization,
                              custom_id="verificador-otra")
    assert isinstance(other_offer, guard.Admitted)
    swapped = request_for(case, case.a, cells[(case.a.pk, case.r[0].pk)], authorization,
                          requirement=case.r[6], custom_id="verificador-cruzado")
    assert swapped.blocked and "punto_no_autorizado" in swapped.reasons


def test_an_authorization_of_the_other_stage_does_not_serve_the_guard(case):
    """REQ-241 (aislamiento de etapa; falla antes de la puerta de T-480): la misma lista guardada como
    autorización de la relectura no sirve para esta etapa."""
    authorization = authorize_it(case)
    event = audit.record(EventType.SECOND_PASS_AUTH, outcome=Outcome.OK, channel=Channel.SCREEN,
                         user=case.user)
    other = sp.Authorization.objects.create(
        procedure=case.procedure, user=case.user, provider="anthropic", host="api.anthropic.com",
        model=authorization.model, mode=sp.Mode.DIRECTO, stage=sp.Stage.RELECTURA,
        parameters={}, estimate_usd=Decimal("0.1"), case_cap_usd=Decimal("5"),
        spent_before_usd=Decimal("0"), list_sha256="1" * 64, plan=authorization.plan, event=event)
    cell = cells_of(case)[(case.a.pk, case.r[0].pk)]
    decision = request_for(case, case.a, cell, other)
    assert decision.blocked and "autorizacion_de_otra_etapa" in decision.reasons
    assert isinstance(request_for(case, case.a, cell, authorization, custom_id="verificador-ok"),
                      guard.Admitted)


def test_the_listed_not_sent_points_have_no_text_in_the_guard_record(case):
    """REQ-240: el pedido de un punto que no sale queda bloqueado sin texto (sin centinelas) aunque lo
    pida alguien por otro camino."""
    authorization = authorize_it(case)
    cell = cells_of(case)[(case.a.pk, case.r[3].pk)]  # cita un documento de identidad
    decision = request_for(case, case.a, cell, authorization)
    assert decision.blocked
    event = AuditEvent.objects.get(pk=decision.event_id)
    assert event.detail["texto_enviado"] is None
    assert "ZORVANTIQ" not in str(event.detail)
