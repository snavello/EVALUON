"""Preparar la segunda lectura y autorizar el envío (REQ-215, REQ-216, REQ-217, REQ-220; plan 030;
ADR-0100; T-427). Datos inventados (P4); sin red (`fake_external`)."""

from decimal import Decimal

import pytest
from django.conf import settings

from evaluon.accounts.permissions import RoleRejected
from evaluon.ai.external import ledger
from evaluon.audit.models import AuditEvent, EventType, Outcome
from evaluon.second_pass import authorize, classify, plan
from evaluon.second_pass import models as sp
from evaluon.second_pass.authorize import AuthorizationRefused
from evaluon.tenders import jobs
from evaluon.tenders import models as tm
from tests.second_pass.points_case import classified_case, classify_with, points_case  # noqa: F401

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def on(monkeypatch):
    """La función encendida (`EXTERNAL_ENABLED` y la etapa en `externo`); sin clave: `app` no la tiene."""
    monkeypatch.setattr(settings, "EXTERNAL_ENABLED", True)
    monkeypatch.setitem(settings.EXTERNAL_STAGES, "relectura", "externo")


def events(kind, outcome=None):
    queryset = AuditEvent.objects.filter(event_type=kind)
    return queryset.filter(outcome=outcome) if outcome else queryset


def external_requests():
    return AuditEvent.objects.filter(event_type=EventType.EXTERNAL_REQUEST).count()


def jobs_of(kind):
    return tm.Job.objects.filter(kind=kind)


def authorize_it(case, removed=(), **options):
    listing = plan.build(case.user, case.procedure, removed)
    return authorize.authorize(case.user, case.procedure, listing.list_sha256, removed, **options)


# --- Quién puede ---------------------------------------------------------------------------------


@pytest.mark.parametrize("who", ["operator", "no_commission"])
def test_only_an_evaluator_can_authorize_or_prepare(classified_case, who, no_commission_user):
    """REQ-216: operador y usuario sin rol de la Comisión no autorizan ni preparan: `RoleRejected`,
    el hecho `rejected`, nada guardado ni encolado, ningún pedido externo."""
    case = classified_case
    user = case.operator if who == "operator" else no_commission_user
    sha = plan.build(case.user, case.procedure).list_sha256
    before = events(EventType.REJECTED).count()
    with pytest.raises(RoleRejected):
        authorize.authorize(user, case.procedure, sha)
    with pytest.raises(RoleRejected):
        authorize.prepare(user, case.procedure)
    assert events(EventType.REJECTED).count() == before + 2
    assert sp.Authorization.objects.count() == 0
    assert not jobs_of("second_pass").exists() and not jobs_of("classify_documents").exists()
    assert not events(EventType.SECOND_PASS_AUTH).exists() and external_requests() == 0


def test_an_unauthenticated_user_cannot_authorize(classified_case):
    """REQ-216: sin usuario, rechazo y nada guardado."""
    case = classified_case
    with pytest.raises(RoleRejected):
        authorize.authorize(None, case.procedure, "0" * 64)
    assert sp.Authorization.objects.count() == 0


def test_the_function_off_rejects_both(classified_case, monkeypatch):
    """REQ-221: con la función apagada (el interruptor o la etapa en `local`), preparar y autorizar se
    rechazan con el motivo, queda el hecho de rechazo y no se guarda ni se encola nada."""
    case = classified_case
    sha = plan.build(case.user, case.procedure).list_sha256
    for turn_off in (lambda: monkeypatch.setattr(settings, "EXTERNAL_ENABLED", False),
                     lambda: (monkeypatch.setattr(settings, "EXTERNAL_ENABLED", True),
                              monkeypatch.setitem(settings.EXTERNAL_STAGES, "relectura", "local"))):
        turn_off()
        assert not authorize.enabled()
        for call in (lambda: authorize.authorize(case.user, case.procedure, sha),
                     lambda: authorize.prepare(case.user, case.procedure)):
            with pytest.raises(AuthorizationRefused) as refused:
                call()
            assert refused.value.reason == "funcion_apagada"
    assert events(EventType.SECOND_PASS_AUTH, Outcome.REJECTED).count() == 4
    assert sp.Authorization.objects.count() == 0
    assert not jobs_of("second_pass").exists() and not jobs_of("classify_documents").exists()


# --- Autorizar -----------------------------------------------------------------------------------


def test_authorizing_saves_the_list_the_fact_and_the_job(classified_case):
    """REQ-216, REQ-220: la autorización guarda quién, cuándo, el servicio, el modelo, los
    parámetros, el estimado, el tope, lo gastado, la huella y la lista; deja el hecho
    `second_pass_auth` y encola `second_pass` con su número; y no sale ningún pedido."""
    case = classified_case
    listing = plan.build(case.user, case.procedure, [case.documents["tecnica.pdf"].pk])
    authorization = authorize.authorize(case.user, case.procedure, listing.list_sha256,
                                        [case.documents["tecnica.pdf"].pk])
    assert authorization.user == case.user and authorization.procedure == case.procedure
    assert (authorization.provider, authorization.host) == ("anthropic", "api.anthropic.com")
    assert authorization.model == "claude-opus-5-5" and authorization.mode == "directo"
    assert authorization.parameters == {"effort": "medium", "thinking": "adaptive",
                                        "max_tokens": 6000}
    assert authorization.estimate_usd == listing.estimate_usd
    assert authorization.case_cap_usd == settings.EXTERNAL_CASE_CAP_USD == Decimal("5") and authorization.spent_before_usd == 0
    assert authorization.list_sha256 == listing.list_sha256
    assert authorization.plan == listing.plan
    saved = next(e for e in authorization.plan["ofertas"] if e["oferta"] == case.a.pk)
    assert saved["quitados"] == [case.documents["tecnica.pdf"].pk]
    event = authorization.event
    assert event.event_type == EventType.SECOND_PASS_AUTH and event.outcome == Outcome.OK
    assert event.user == case.user and event.detail["list_sha256"] == listing.list_sha256
    assert event.detail["quitados"] == [case.documents["tecnica.pdf"].pk]
    job = jobs_of("second_pass").get()
    assert job.target_id == authorization.pk and job.procedure == case.procedure
    assert job.status == tm.JobStatus.QUEUED and job.requested_by == case.user
    assert external_requests() == 0


def test_an_authorization_is_one_per_request(classified_case):
    """REQ-216: mientras el pedido de una autorización no terminó, no se autoriza otra
    (`pedido_en_curso`); terminado, sí, con su propio pedido."""
    case = classified_case
    first = authorize_it(case)
    with pytest.raises(AuthorizationRefused) as refused:
        authorize_it(case)
    assert refused.value.reason == "pedido_en_curso"
    job = jobs_of("second_pass").get()
    job.status = tm.JobStatus.DONE
    job.save(update_fields=["status"])
    second = authorize_it(case)
    assert second.pk != first.pk
    assert sorted(jobs_of("second_pass").values_list("target_id", flat=True)) == sorted(
        [first.pk, second.pk])


def test_a_list_that_changed_is_rejected_and_says_so(classified_case):
    """REQ-216: si entre que el evaluador vio la lista y autorizó cambió algo (un archivo cambió de
    clase), se rechaza (`lista_cambiada`), queda el hecho `rejected` con las dos huellas, y no se
    guarda nada."""
    case = classified_case
    seen = plan.build(case.user, case.procedure).list_sha256
    classify_with(case.documents["tecnica.pdf"], "identidad")
    with pytest.raises(AuthorizationRefused) as refused:
        authorize.authorize(case.user, case.procedure, seen)
    assert refused.value.reason == "lista_cambiada"
    assert refused.value.listing.list_sha256 != seen
    event = events(EventType.SECOND_PASS_AUTH, Outcome.REJECTED).get()
    assert event.detail["motivo"] == "lista_cambiada" and event.detail["visto"] == seen
    assert sp.Authorization.objects.count() == 0 and not jobs_of("second_pass").exists()
    assert external_requests() == 0


def test_a_hash_that_is_not_the_list_is_rejected(classified_case):
    """REQ-216: una huella inventada, vacía o nula no autoriza."""
    case = classified_case
    for bad in ("", "0" * 64, None, 5):
        with pytest.raises(AuthorizationRefused):
            authorize.authorize(case.user, case.procedure, bad)
    assert sp.Authorization.objects.count() == 0


def test_an_estimate_over_the_cap_is_rejected_and_says_so(classified_case, monkeypatch):
    """REQ-220: si el estimado más lo ya gastado pasa el tope (aquí de 2 USD), no se puede autorizar
    (`tope_superado`), la excepción trae la lista con las cuentas y queda el hecho de rechazo."""
    case = classified_case
    monkeypatch.setattr(settings, "EXTERNAL_CASE_CAP_USD", Decimal("2"))  # el tope de estos pasos
    sha = plan.build(case.user, case.procedure).list_sha256
    monkeypatch.setattr(ledger, "spent_case", lambda procedure_id: Decimal("1.99999"))
    with pytest.raises(AuthorizationRefused) as refused:
        authorize.authorize(case.user, case.procedure, sha)
    assert refused.value.reason == "tope_superado" and refused.value.listing.exceeds_cap
    event = events(EventType.SECOND_PASS_AUTH, Outcome.REJECTED).get()
    assert event.detail["motivo"] == "tope_superado" and event.detail["gastado_usd"] == "1.99999"
    assert Decimal(event.detail["tope_usd"]) == 2
    assert sp.Authorization.objects.count() == 0 and not jobs_of("second_pass").exists()


def test_the_spent_before_is_kept_with_the_authorization(classified_case, monkeypatch):
    """REQ-220: lo gastado antes queda en la autorización."""
    case = classified_case
    monkeypatch.setattr(ledger, "spent_case", lambda procedure_id: Decimal("0.5"))
    assert authorize_it(case).spent_before_usd == Decimal("0.5")


def test_nothing_to_send_is_rejected(points_case):
    """REQ-217: sin ningún archivo que salga (nada clasificado) no se puede autorizar (`sin_archivos`)."""
    case = points_case
    listing = plan.build(case.user, case.procedure)
    with pytest.raises(AuthorizationRefused) as refused:
        authorize.authorize(case.user, case.procedure, listing.list_sha256)
    assert refused.value.reason == "sin_archivos"


def test_removing_every_file_leaves_nothing_to_send(classified_case):
    """REQ-217: si el evaluador quita todo lo que sale, no hay nada que autorizar."""
    case = classified_case
    everything = [item["documento"] for e in plan.build(case.user, case.procedure).entries
                  for item in e["salen"]]
    sha = plan.build(case.user, case.procedure).list_sha256
    with pytest.raises(AuthorizationRefused) as refused:
        authorize.authorize(case.user, case.procedure, sha, everything)
    assert refused.value.reason == "sin_archivos"


def test_the_evaluator_cannot_add_a_file_that_the_system_excluded(classified_case, fake_external):
    """REQ-217: pasar el id de la hoja de compliance, el tributario, el de identidad o el sin
    lectura en `removed` no los agrega; la lista guardada es la misma y la puerta los bloquea."""
    case = classified_case
    sha = plan.build(case.user, case.procedure).list_sha256
    excluded = [case.documents[n].pk for n in ("hoja.pdf", "tributaria.pdf", "identidad.pdf",
                                               "sin-lectura.pdf", "informe.pdf", "dudosa.pdf")]
    clean = authorize.authorize(case.user, case.procedure, sha)
    assert clean.plan == plan.build(case.user, case.procedure).plan
    tm.Job.objects.update(status=tm.JobStatus.DONE)
    noisy = authorize.authorize(case.user, case.procedure, sha, excluded)
    for authorization in (clean, noisy):
        entry = next(e for e in authorization.plan["ofertas"] if e["oferta"] == case.a.pk)
        assert not {i["documento"] for i in entry["salen"]} & set(excluded)
    assert noisy.plan == clean.plan
    assert noisy.event.detail["ignorados"] == sorted(excluded)


def test_classes_are_read_with_classes_of_and_a_document_without_a_class_never_goes(
        classified_case):
    """REQ-217: lo que sale es lo que `classify.classes_of` da como `otro`; nada sin clase."""
    case = classified_case
    authorization = authorize_it(case)
    for entry in authorization.plan["ofertas"]:
        for item in entry["salen"]:
            row = classify.classes_of([item["documento"]])[item["documento"]]
            assert row is not None and row.kind == "otro" and row.pk == item["clase"]


def test_a_user_can_go_through_the_whole_screen_without_authorizing_and_nothing_goes_out(
        classified_case, fake_external):
    """REQ-216, REQ-220: ver la cuenta, preparar, armar la lista y quitar archivos, sin autorizar,
    deja 0 hechos `external_request` y 0 pedidos al doble de la API."""
    from evaluon.second_pass import eligibility
    case = classified_case
    fake_external.enable()
    assert eligibility.count(case.operator, case.procedure) == 6
    authorize.prepare(case.user, case.procedure)
    plan.build(case.user, case.procedure, [case.documents["economica.pdf"].pk])
    plan.build(case.user, case.procedure)
    assert external_requests() == 0 and fake_external.messages == []
    assert sp.Authorization.objects.count() == 0 and not jobs_of("second_pass").exists()


# --- Preparar ------------------------------------------------------------------------------------


def test_prepare_queues_the_classification_once(points_case):
    """REQ-217: «Ver qué saldría» encola `classify_documents` del procedimiento; otra vez, mientras
    no terminó, devuelve el mismo pedido."""
    case = points_case
    first = authorize.prepare(case.user, case.procedure)
    again = authorize.prepare(case.user, case.procedure)
    assert first.pk == again.pk and first.kind == "classify_documents"
    assert first.target_id == case.procedure.pk and first.status == tm.JobStatus.QUEUED
    first.status = tm.JobStatus.DONE
    first.save(update_fields=["status"])
    assert authorize.prepare(case.user, case.procedure).pk != first.pk


def test_prepare_without_consultable_points_says_so(matrix, evaluator_user):
    """REQ-215: un procedimiento sin puntos consultables no encola nada (`sin_puntos`)."""
    with pytest.raises(AuthorizationRefused) as refused:
        authorize.prepare(evaluator_user, matrix.procedure)
    assert refused.value.reason == "sin_puntos" and not jobs_of("classify_documents").exists()


def test_the_classification_only_covers_the_offers_with_consultable_points(
        points_case, monkeypatch):
    """REQ-215, REQ-217: el pedido `classify_documents` clasifica solo las ofertas con puntos
    consultables: una oferta sin puntos consultables no gasta motor local."""
    from tests.offers.conftest import make_offer
    case = points_case
    quiet = make_offer(case.procedure, case.user, "Oferente sin puntos", {
        "propuesta.pdf": ["Propuesta inventada de otro oferente."]})
    asked = []

    def stub(document, count=None):
        asked.append(document.offer_id)
        return classify_with(document, "otro")

    monkeypatch.setattr(classify, "classify_document", stub)
    job = authorize.prepare(case.user, case.procedure)
    job.status = tm.JobStatus.RUNNING
    job.save(update_fields=["status"])
    jobs.run(job)
    job.refresh_from_db()
    assert job.status == tm.JobStatus.DONE, job.error
    assert set(asked) == {case.a.pk, case.b.pk} and quiet.pk not in asked
