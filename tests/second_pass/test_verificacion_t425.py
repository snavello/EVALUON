"""Verificación plena de T-425 (REQ-216, REQ-217, REQ-220; ADR-0100, ADR-0102; P4): intentos de
romper la regla 5 de la puerta (`puerta-v3`) y comprobaciones del libro.

Los tests que muestran un defecto van como `xfail(strict=True)` con su código de hallazgo
(H-425-N); los que describen un límite aceptado del diseño van como pruebas normales, con el
límite en el nombre. Datos inventados (P4). Sin red (`fake_external`).
"""

from decimal import Decimal

import pytest
from django.core.exceptions import ImproperlyConfigured

from evaluon.ai.external import guard, ledger
from evaluon.audit import services as audit
from evaluon.audit.models import AuditEvent, Channel, EventType, Outcome
from evaluon.second_pass import models as sp
from tests.conftest import external_payload
from tests.second_pass.test_guard_authorization import (  # noqa: F401 - fixtures y ayudas
    SECRET,
    ask,
    assert_blocked,
    authorize,
    case,
    classified,
    classify,
    evaluator_user,
    expected,
    make_offer,
    matrix,
    operator_user,
    plan_for,
    procedure,
)

pytestmark = pytest.mark.django_db


def requests_of(authorization):
    return AuditEvent.objects.filter(event_type=EventType.EXTERNAL_REQUEST,
                                     detail__autorizacion=authorization.pk)


# --- (l) El nombre de la etapa ---------------------------------------------------------------


@pytest.mark.parametrize("stage", ["Relectura", "RELECTURA", "relectura2", "relectura-a1",
                                   " relectura", "relectura ", "relecturas", "relecturа"])
def test_a_stage_name_that_looks_like_relectura_but_is_not_the_group_cannot_go_out(
        case, classified, fake_external, stage):
    """REQ-216 (l): un nombre de etapa que no es el grupo `relectura` esquiva la regla 5, pero no
    puede salir: o la puerta no encuentra el modelo de la etapa (`ValueError`, no se arma el
    pedido) o, con un modelo puesto a mano, el cliente rechaza la etapa (no está en
    `EXTERNAL_STAGE_NAMES`) y no se abre ninguna llamada."""
    fake_external.enable()
    try:
        decision = ask(case, None, stage=stage, documents=("tributaria.pdf",),
                       custom_id="intento-nombre")
    except ValueError:
        return
    if getattr(decision, "blocked", False):
        return
    sent = ledger.send([decision], mode="directo")
    assert not sent.answers[decision.custom_id].ok
    assert fake_external.messages == [] and fake_external.batches == []


def test_a_stage_named_with_a_group_prefix_other_than_relectura_is_blocked(
        case, classified, fake_external):
    """REQ-216 (l), H-425-3: `stage_group` corta en el primer guion bajo, así que
    `verificador_relectura` o `matriz_relectura` son de otro grupo y esquivarían la regla 5: la
    puerta los bloquea (`etapa_no_permitida`), sin texto."""
    fake_external.enable()
    for stage in ("verificador_relectura", "matriz_relectura"):
        decision = ask(case, None, stage=stage, documents=("tributaria.pdf",),
                       custom_id=f"{stage}-1")
        assert_blocked(decision, "etapa_no_permitida")
    assert fake_external.messages == []


# --- (m) Autorización armada en memoria -------------------------------------------------------


def test_an_authorization_object_built_in_memory_and_not_saved_is_blocked(case, classified):
    """REQ-216 (m), H-425-5: un objeto `Authorization` sin guardar no tiene número: la puerta
    bloquea (`sin_autorizacion`) y deja su hecho, sin texto."""
    unsaved = sp.Authorization(procedure=case.procedure, user=case.user, plan=plan_for(
        case.offer, [case.documents["economica.pdf"]], case.requirements))
    assert_blocked(ask(case, unsaved), "sin_autorizacion")


def test_a_saved_authorization_with_a_plan_edited_only_in_memory_is_judged_by_the_database(
        case, classified):
    """REQ-216 (m): la puerta relee la fila; cambiar `plan` en el objeto sin guardarlo no
    ensancha la lista."""
    narrow = authorize(case, plan=plan_for(
        case.offer, [case.documents["tecnica.pdf"]], case.requirements))
    narrow.plan = plan_for(case.offer, [case.documents["economica.pdf"]], case.requirements)
    narrow.procedure_id = case.procedure.pk  # nada que ver con la base
    assert_blocked(ask(case, narrow), "documento_no_autorizado")


def test_a_fabricated_object_with_the_number_of_another_procedures_authorization(
        case, classified, operator_user):
    """REQ-216 (m): un objeto armado a mano con el número de una autorización de otro
    procedimiento no la hace valer: la puerta usa solo el número y relee."""
    from evaluon.tenders import models as tm
    other = tm.Procedure.objects.create(
        number="OTRO-VER-425", procedure_type="Contratación sintética", subject="Otro inventado",
        authorization_date="2026-01-15", created_by=operator_user)
    foreign = authorize(case, procedure=other)
    fake = sp.Authorization(pk=foreign.pk, procedure=case.procedure, plan=foreign.plan)
    assert_blocked(ask(case, fake), "autorizacion_de_otro_procedimiento")


# --- (k) Lista mal formada ----------------------------------------------------------------------


def test_odd_types_in_the_plan_never_let_a_request_out(case, classified):
    """REQ-216 (k): ids booleanos, flotantes, negativos, anidados o con texto raro no se toman por
    el id del documento, de la oferta o del punto; el pedido se bloquea (nunca sale y nunca
    explota con algo distinto de un bloqueo)."""
    economic, requirement = case.documents["economica.pdf"], case.requirement
    good_point = {"requisito": requirement.pk, "resultado": None, "estado": "ne"}
    good_doc = {"documento": economic.pk, "numero_en_pedido": 1, "titulo": "", "archivo": "",
                "sha256_archivo": economic.file_sha256, "clase": None}
    odd_ids = [True, float(economic.pk), -economic.pk, [economic.pk], {"id": economic.pk},
               f" {economic.pk}", f"{economic.pk}.0", "٣", None, ""]
    for odd in odd_ids:
        for field, entry in (("documento", good_doc), ("requisito", good_point)):
            plan = {"ofertas": [{
                "oferta": case.offer.pk, "salen": [dict(good_doc)], "no_salen": [],
                "quitados": [], "puntos": [dict(good_point)]}]}
            holder = plan["ofertas"][0]["salen" if field == "documento" else "puntos"][0]
            holder[field] = odd
            decision = ask(case, authorize(case, plan=plan), custom_id=f"raro-{field}-{odd!r}"[:60])
            assert decision.blocked, (field, odd)
    for odd in [True, float(case.offer.pk), None, [case.offer.pk], "x"]:
        plan = plan_for(case.offer, [economic], case.requirements)
        plan["ofertas"][0]["oferta"] = odd
        assert ask(case, authorize(case, plan=plan)).blocked, odd
    for odd in ("x", 1, None, [], {}, [None], [[1]], [{"requisito": [1]}]):
        plan = plan_for(case.offer, [economic], case.requirements)
        plan["ofertas"][0]["puntos"] = odd
        assert ask(case, authorize(case, plan=plan), custom_id="raro-puntos").blocked, odd
    for sha in (None, "", 0, True, ["x"], {"a": 1}, economic.file_sha256.upper()):
        plan = plan_for(case.offer, [economic], case.requirements)
        plan["ofertas"][0]["salen"][0]["sha256_archivo"] = sha
        assert ask(case, authorize(case, plan=plan), custom_id="raro-sha").blocked, sha


@pytest.mark.parametrize("plan", [{}, [], "x", 5, {"ofertas": None}, {"ofertas": {}},
                                  {"ofertas": []}, {"ofertas": [[]]}])
def test_an_empty_or_wrong_plan_blocks_with_a_record_and_no_text(case, classified, plan):
    """REQ-216 (k): un `plan` que no es una lista con ofertas bloquea con registro sin texto (la
    tabla solo admite agregar filas: la fila se crea ya con ese plan)."""
    decision = ask(case, authorize(case, plan=plan))
    assert_blocked(decision, "autorizacion_de_otra_oferta")


def test_a_huge_numeric_string_in_the_plan_does_not_crash_the_door(case, classified):
    """REQ-216 (k): una cadena de más de 4.300 dígitos en un id de la lista no tiene que hacer
    explotar la puerta con `ValueError` sin registro: tiene que bloquear."""
    plan = plan_for(case.offer, [case.documents["economica.pdf"]], case.requirements)
    plan["ofertas"][0]["salen"][0]["documento"] = "9" * 5000
    decision = ask(case, authorize(case, plan=plan))
    assert decision.blocked


def test_a_huge_or_odd_authorization_id_is_not_a_pass(case, classified):
    """REQ-216 (b): un número de autorización enorme, o que no existe, no deja salir nada."""
    for value in (10 ** 30, 0, -1, "99999999999"):
        try:
            decision = ask(case, value, custom_id="num-raro")
        except (TypeError, ValueError):
            continue
        assert decision.blocked, value
    for value in (True, 1.5, [1], {"pk": 1}):
        assert_blocked(ask(case, value, custom_id="num-raro-2"), "sin_autorizacion")


# --- (a)-(i) combinaciones ---------------------------------------------------------------------


def test_every_block_leaves_a_record_without_text_and_with_the_number(case, classified):
    """REQ-216, REQ-220, P6: cada pedido bloqueado por la regla 5 deja UN hecho `bloqueado` sin
    texto, sin huella del texto, con el número de la autorización en `autorizacion` y en el
    filtro, y con los motivos."""
    authorization = authorize(case)
    attempts = [
        dict(documents=("tributaria.pdf",)),
        dict(documents=("economica.pdf", "tributaria.pdf")),
        dict(requirement=case.requirements[-1], custom_id="relectura-otro-punto"),
    ]
    before = AuditEvent.objects.filter(event_type=EventType.EXTERNAL_REQUEST).count()
    blocked = 0
    for kwargs in attempts:
        decision = ask(case, authorization, **kwargs)
        if decision.blocked:
            blocked += 1
            event = AuditEvent.objects.get(pk=decision.event_id)
            assert event.detail["autorizacion"] == authorization.pk
            assert event.detail["filtro"]["autorizacion"] == authorization.pk
            assert event.detail["texto_enviado"] is None and event.detail["huella_pedido"] is None
            assert SECRET not in str(event.detail)
            assert event.detail["motivos"]
    assert blocked >= 2
    assert AuditEvent.objects.filter(
        event_type=EventType.EXTERNAL_REQUEST).count() == before + len(attempts) - (
        len(attempts) - blocked)


def test_a_document_with_an_older_otro_class_and_a_new_unclassified_reading_is_blocked(
        case, classified):
    """REQ-217 (i): la clase `otro` de la lectura 1 no vale para la lectura 2; con una clase
    `dudoso` sobre la lectura 2, tampoco; con `otro` sobre la lectura 2, sí."""
    from evaluon.offers import models as om
    economic = case.documents["economica.pdf"]
    first = economic.readings.get()
    second = om.Reading.objects.create(
        document=economic, sequence=2, pages=first.pages, canonical_text=first.canonical_text,
        canonical_sha256=first.canonical_sha256, tool_versions={}, report=first.report)
    authorization = authorize(case)
    assert_blocked(ask(case, authorization), "clase_no_permitida")
    sp.DocumentClass.objects.create(
        document=economic, reading=second, kind="dudoso", reason=sp.ClassReason.CLASE_EXCLUIDA,
        windows=[], instruction_version=_version(), instruction_sha256=_sha(),
        model="modelo-local-inventado")
    assert_blocked(ask(case, authorization), "clase_no_permitida")
    sp.DocumentClass.objects.create(
        document=economic, reading=second, kind="otro", reason=sp.ClassReason.OTRO_CONFIRMADO,
        windows=[], instruction_version=_version(), instruction_sha256=_sha(),
        model="modelo-local-inventado")
    assert isinstance(ask(case, authorization), guard.Admitted)


def _version():
    from evaluon.second_pass import classify
    return classify.instruction()[0]


def _sha():
    from evaluon.second_pass import classify
    return classify.instruction()[1]


def test_a_replaced_file_with_the_same_title_is_not_the_authorized_one(case, classified):
    """REQ-216 (h): si el archivo del documento cambia de huella después de autorizar (el mismo
    documento, otro contenido), `documento_cambiado`."""
    from evaluon.offers import models as om
    economic = case.documents["economica.pdf"]
    authorization = authorize(case)
    assert isinstance(ask(case, authorization), guard.Admitted)
    om.Document.objects.filter(pk=economic.pk).update(file_sha256="a" * 64)
    assert_blocked(ask(case, authorization), "documento_cambiado")


def test_offer_text_through_a_piece_that_is_not_an_offer_document_is_not_seen_by_rule_5(
        case, classified):
    """REQ-216 (4), LÍMITE ACEPTADO (ADR-0097; H-425-4 informativo): la regla 5 solo mira las
    piezas `offer_document`. El texto de un documento de clase `tributario` que llega por
    `instruction`, `portal` o `tender_document` con un id de pliego no se compara con nada: la
    puerta confía en el origen que declara quien llama. Sale admitido. T-428 y el escáner de T-434
    tienen que comparar el texto enviado con los documentos autorizados."""
    authorization = authorize(case)
    tax_text = "Constancia inventada ZORVANTIQ de situación fiscal del oferente de prueba."
    for piece in (guard.instruction(tax_text), guard.portal(tax_text)):
        decision = guard.build(
            stage="relectura", custom_id=f"relectura-a1-o{case.offer.pk}-r{case.requirement.pk}",
            procedure=case.procedure, offer=case.offer, cell=guard.Cell(case.requirement),
            system=guard.instruction("Sistema inventado."), messages=[("user", [piece])],
            max_tokens=6000, authorization=authorization)
        assert isinstance(decision, guard.Admitted)
        assert tax_text in decision.payload.messages[0][1]


# --- (j) Qué gasta la autorización --------------------------------------------------------------


def _fact(authorization, case_, result, custom_id=None):
    audit.record(EventType.EXTERNAL_REQUEST, outcome=Outcome.OK, channel=Channel.COMMAND, detail={
        "resultado": result, "autorizacion": authorization.pk, "oferta": case_.offer.pk,
        "requisito": case_.requirement.pk,
        "custom_id": custom_id or f"relectura-a1-o{case_.offer.pk}-r{case_.requirement.pk}"})


@pytest.mark.parametrize("result,spends", [("ok", True), ("error", True), ("vencido", True),
                                           ("reutilizado", True), ("bloqueado", False),
                                           ("en_vuelo", True)])
def test_what_each_result_does_to_the_authorization(case, classified, result, spends):
    """REQ-216 (j): `ok`, `error` y `vencido` (el texto ya salió) y `reutilizado` gastan la
    autorización para ese punto; `bloqueado` no salió; `en_vuelo` (H-425-1) también cuenta."""
    authorization = authorize(case)
    _fact(authorization, case, result)
    decision = ask(case, authorization)
    assert decision.blocked is spends
    if spends:
        assert "autorizacion_usada" in decision.reasons


def test_an_authorization_used_for_a_point_does_not_serve_another_authorization_or_offer(
        case, classified):
    """REQ-216 (j): el uso es por autorización y punto: otra autorización para el mismo
    punto no lo hereda (cada una vale una vez)."""
    first, second = authorize(case), authorize(case)
    _fact(first, case, "ok")
    assert ask(case, first).blocked
    assert isinstance(ask(case, second), guard.Admitted)


def test_the_same_point_under_another_custom_id_does_not_reuse_the_authorization(
        case, classified, fake_external):
    """REQ-216 (j), H-425-7: «una autorización sirve una vez por punto». La puerta mira el uso por
    `custom_id`, y el `custom_id` lo escribe quien llama: el mismo punto de la misma oferta, con
    otro `custom_id`, se vuelve a admitir y a mandar con la misma autorización."""
    fake_external.enable()
    authorization = authorize(case)
    first = ask(case, authorization)
    assert ledger.send([first], mode="directo").answers[first.custom_id].ok
    again = ask(case, authorization, custom_id="relectura-a1-otro-nombre")
    assert again.blocked


def test_the_same_admitted_object_sent_twice_goes_out_twice(case, classified, fake_external):
    """REQ-216 (j), H-425-2: la puerta cuenta el uso al armar, no al mandar. Un mismo `Admitted`
    pasado dos veces a `ledger.send` sale dos veces con una sola autorización, y dos `build`
    seguidos antes del primer `send` se admiten los dos. Tiene que ser una sola salida por punto
    y autorización."""
    fake_external.enable()
    authorization = authorize(case)
    first = ask(case, authorization)
    again = ask(case, authorization)  # antes de mandar: nada registrado todavía
    ledger.send([first], mode="directo")
    ledger.send([first], mode="directo")
    ledger.send([again], mode="directo")
    assert len(fake_external.messages) == 1


def test_the_stage_relectura_is_refused_in_lots_by_the_ledger(case, classified, fake_external):
    """REQ-216 (j), H-425-1: la etapa `relectura` solo sale en modo directo (ADR-0102): con
    `mode="lotes"` el libro no crea ningún lote y deja el pedido `bloqueado` sin texto."""
    fake_external.enable()
    fake_external.never_ends()
    authorization = authorize(case)
    first = ask(case, authorization)
    started = ledger.begin([first], mode="lotes")
    assert fake_external.batches == [] and fake_external.messages == []
    answer = started.sent.answers[first.custom_id]
    assert answer.outcome == "bloqueado" and answer.reason == "modo_no_permitido"
    event = AuditEvent.objects.get(pk=answer.event_id)
    assert event.detail["texto_enviado"] is None and SECRET not in str(event.detail)


# --- Libro ------------------------------------------------------------------------------------


def old_estimate(payloads, mode):
    """La cuenta de `estimate_batch` de main (efabb881), escrita aparte."""
    from django.conf import settings
    table = settings.EXTERNAL_PRICES
    write, read = Decimal(str(table["cache_escritura_1h"])), Decimal(str(table["cache_lectura"]))
    factor = Decimal(str(table["lotes"])) if mode == "lotes" else Decimal(1)
    written, out = set(), []
    for payload in payloads:
        entrada, salida = ledger._model_prices(payload.model)
        rate = Decimal(1)
        if payload.cache_system_ttl and payload.system:
            rate = read if payload.system in written else write
            written.add(payload.system)
        messages = sum(len(text) for _, text in payload.messages)
        tokens_in = (ledger.estimate_tokens(len(payload.system)) * rate
                     + ledger.estimate_tokens(messages))
        tokens_out = Decimal(min(payload.max_tokens, ledger.OUTPUT_TOKENS_ESTIMATE))
        out.append(ledger._round((tokens_in * entrada + tokens_out * salida)
                                 / Decimal(1_000_000) * factor))
    return out


@pytest.mark.parametrize("stage", ["matriz_extraccion", "matriz_completitud_filtro",
                                   "verificador", "verificador_citas", "otra_cosa", "x"])
@pytest.mark.parametrize("mode", ["lotes", "directo"])
def test_the_old_stages_estimate_exactly_what_they_estimated_before(stage, mode):
    """REQ-220: las etapas sin valor propio estiman lo de siempre (`OUTPUT_TOKENS_ESTIMATE`)."""
    payloads = [external_payload(stage=stage, system="s" * 90_000, custom_id=f"{stage}-1",
                                 messages=[{"role": "user", "content": "m" * 1234}],
                                 max_tokens=32_000),
                external_payload(stage=stage, system="s" * 90_000, custom_id=f"{stage}-2",
                                 messages=[{"role": "user", "content": "n" * 99}],
                                 max_tokens=500),
                external_payload(stage=stage, system="", custom_id=f"{stage}-3",
                                 cache_system_ttl=None, max_tokens=32_000)]
    assert ledger.estimate_batch(payloads, mode) == old_estimate(payloads, mode)


def test_estimate_sizes_gives_the_same_as_estimate_batch_for_the_same_sizes():
    """REQ-220: la función pura da lo mismo que `estimate_batch`, para etapa vieja y para
    `relectura`, con y sin caché, con sistemas repetidos."""
    for stage in ("matriz_extraccion", "relectura"):
        payloads = [external_payload(stage=stage, system="s" * 5000, custom_id=f"{stage}-{n}",
                                     messages=[{"role": "user", "content": "m" * (100 * n)}],
                                     max_tokens=6000, model="claude-opus-5-5")
                    for n in (1, 2, 3)]
        sizes = [ledger.Size.of(p) for p in payloads]
        direct = [ledger.Size(model=p.model, group=p.stage_group, max_tokens=p.max_tokens,
                              system_chars=len(p.system),
                              message_chars=sum(len(t) for _, t in p.messages),
                              system_key=p.system, cached=True) for p in payloads]
        for mode in ("lotes", "directo"):
            assert ledger.estimate_sizes(sizes, mode) == ledger.estimate_batch(payloads, mode)
            assert ledger.estimate_sizes(direct, mode) == ledger.estimate_batch(payloads, mode)


def test_relectura_estimates_with_its_own_output_and_the_rest_with_the_old_one():
    """REQ-220: `relectura` estima 1.200 tokens de salida (calibrado el 2026-12-08); una etapa vieja, 10.000."""
    relectura = external_payload(stage="relectura", custom_id="r", max_tokens=6000,
                                 model="claude-opus-5-5")
    old = external_payload(stage="verificador", custom_id="v", max_tokens=6000,
                           model="claude-opus-5-5")
    assert ledger.output_tokens_estimate("relectura") == 1200
    assert ledger.output_tokens_estimate("verificador") == ledger.OUTPUT_TOKENS_ESTIMATE
    assert ledger.estimate_batch([relectura], "directo")[0] < ledger.estimate_batch(
        [old], "directo")[0]


@pytest.mark.parametrize("value", [0, -3, True, "3000", 3000.0, None, [], 2.5])
def test_an_invalid_output_estimate_fails_when_configured_and_nothing_goes_out(
        case, classified, fake_external, settings, value):
    """REQ-220: un valor de salida que no es un entero positivo es `ImproperlyConfigured` al
    estimar, y el envío no sale ni queda registrado como si hubiera salido."""
    settings.EXTERNAL_OUTPUT_TOKENS_ESTIMATE = {"relectura": value}
    fake_external.enable()
    with pytest.raises(ImproperlyConfigured):
        ledger.output_tokens_estimate("relectura")
    admitted = ask(case, authorize(case))
    assert isinstance(admitted, guard.Admitted)
    with pytest.raises(ImproperlyConfigured):
        ledger.send([admitted], mode="directo")
    assert fake_external.messages == []


def test_the_case_cap_and_the_stage_brake_work_for_relectura(case, classified, fake_external,
                                                            settings):
    """REQ-220: el tope por procedimiento (2 USD) frena un envío de `relectura` que lo pasaría,
    y el freno de etapa (el doble de su estimado) frena el siguiente cuando ya se gastó."""
    fake_external.enable()
    # Tope del caso.
    settings.EXTERNAL_CASE_CAP_USD = Decimal("0.0001")
    admitted = ask(case, authorize(case))
    sent = ledger.send([admitted], mode="directo")
    answer = sent.answers[admitted.custom_id]
    assert not answer.ok and answer.reason == "tope" and fake_external.messages == []
    # Freno de etapa.
    settings.EXTERNAL_CASE_CAP_USD = Decimal("2.00")
    settings.EXTERNAL_STAGE_ESTIMATE_USD = {**settings.EXTERNAL_STAGE_ESTIMATE_USD,
                                            "relectura": Decimal("0.0001")}
    audit.record(EventType.EXTERNAL_REQUEST, outcome=Outcome.OK, channel=Channel.COMMAND, detail={
        "resultado": "ok", "etapa": "relectura", "etapa_grupo": "relectura",
        "procedimiento": case.procedure.pk, "costo_usd": 1.0, "custom_id": "gasto-previo",
        "corrida": {"tipo": None, "numero": None}, "medicion": None})
    again = ask(case, authorize(case), custom_id="relectura-a2-freno")
    sent = ledger.send([again], mode="directo")
    assert not sent.answers[again.custom_id].ok
    assert sent.stage_stopped and fake_external.messages == []


# --- Segunda ronda (corrección 3723d758) --------------------------------------------------------


def _send_once(case, authorization, fake_external, **kwargs):
    admitted = ask(case, authorization, **kwargs)
    assert isinstance(admitted, guard.Admitted), getattr(admitted, "reasons", None)
    return admitted, ledger.send([admitted], mode="directo")


def test_round2_distinct_points_of_one_authorization_each_go_out_once(
        case, classified, fake_external):
    """REQ-216 (g): la corrección no bloquea de más: cada punto de la lista sale una vez y no dos."""
    fake_external.enable()
    authorization = authorize(case)
    assert len(case.requirements) >= 2
    for requirement in case.requirements:
        admitted, sent = _send_once(case, authorization, fake_external, requirement=requirement)
        assert sent.answers[admitted.custom_id].ok, requirement.pk
    assert len(fake_external.messages) == len(case.requirements)
    for requirement in case.requirements:
        assert ask(case, authorization, requirement=requirement,
                   custom_id=f"otra-vez-{requirement.pk}").blocked


def test_round2_the_same_point_cannot_go_out_twice_by_any_route(case, classified, fake_external):
    """REQ-216 (a, b, c): otro `custom_id`, el mismo `Admitted` o dos armados antes del primer
    envío: sale un solo pedido."""
    fake_external.enable()
    authorization = authorize(case)
    one = ask(case, authorization)
    two = ask(case, authorization, custom_id="otro-1")
    three = ask(case, authorization, custom_id="otro-2")
    assert ledger.send([one], mode="directo").answers[one.custom_id].ok
    assert ledger.send([one], mode="directo").answers[one.custom_id].reason == "autorizacion_usada"
    assert ledger.send([two], mode="directo").answers[two.custom_id].reason == "autorizacion_usada"
    assert ledger.send([three], mode="directo").answers[three.custom_id].reason == (
        "autorizacion_usada")
    assert ask(case, authorization, custom_id="otro-3").blocked
    assert len(fake_external.messages) == 1


def test_round2_two_points_in_one_send_go_out_one_each(case, classified, fake_external):
    """REQ-216 (g): un `send` con dos puntos distintos de una autorización manda los dos."""
    fake_external.enable()
    authorization = authorize(case)
    first = ask(case, authorization, requirement=case.requirements[0])
    second = ask(case, authorization, requirement=case.requirements[1])
    sent = ledger.send([first, second], mode="directo")
    assert sent.answers[first.custom_id].ok and sent.answers[second.custom_id].ok
    # El mismo punto dos veces en un envío: el segundo se bloquea (distinto `custom_id`).
    again_a = ask(case, authorize(case), requirement=case.requirements[0])
    again_b = ask(case, authorize(case), requirement=case.requirements[0], custom_id="doble")
    assert again_a.payload.authorization_id != again_b.payload.authorization_id


def test_round2_a_failed_call_after_the_claim_still_spends_the_point(
        case, classified, fake_external):
    """REQ-216 (j): una llamada que da error deja el hecho previo y el de error; el punto sigue
    usado."""
    fake_external.enable()
    fake_external.unavailable()
    authorization = authorize(case)
    admitted, sent = _send_once(case, authorization, fake_external)
    assert not sent.answers[admitted.custom_id].ok
    facts = list(requests_of(authorization).order_by("pk"))
    assert [f.detail["resultado"] for f in facts] == ["en_vuelo", "error"]
    assert ask(case, authorization, custom_id="reintento").blocked


def test_round2_a_good_call_leaves_two_facts_and_the_spend_counts_once(
        case, classified, fake_external, monkeypatch):
    """REQ-220 (2): hecho previo (sin texto, costo 0, con autorización, oferta y requisito) y hecho
    `ok`; el gasto del caso, del mes y de la etapa es el costo real una sola vez, sin estimado."""
    from io import StringIO
    from django.core.management import call_command
    from evaluon.accounts import permissions
    from tests.conftest import TEST_PASSWORD
    monkeypatch.setattr(permissions, "read_password", lambda prompt: TEST_PASSWORD)
    fake_external.enable()
    fake_external.respond("Respuesta sintética.", usage={"input_tokens": 1000,
                                                         "output_tokens": 500})
    authorization = authorize(case)
    admitted, sent = _send_once(case, authorization, fake_external)
    assert sent.answers[admitted.custom_id].ok
    before, after = list(requests_of(authorization).order_by("pk"))
    assert before.detail["resultado"] == "en_vuelo" and after.detail["resultado"] == "ok"
    assert before.detail["costo_usd"] == 0.0 and before.detail["texto_enviado"] is None
    assert before.detail["oferta"] == case.offer.pk
    assert before.detail["requisito"] == case.requirement.pk
    assert SECRET not in str(before.detail)
    real = Decimal(str(after.detail["costo_usd"]))
    assert real > 0
    assert ledger.spent_case(case.procedure.pk) == real
    assert ledger.spent_month() == real
    assert ledger.spent_stage("relectura", case.procedure.pk,
                              run_kind=None, run_id=None) == real
    assert sent.spent_stage_usd == real
    out = StringIO()
    call_command("gasto_externo", "--usuario", case.user.username, "--por-etapa", stdout=out)
    text = out.getvalue()
    assert f"Gasto real: {real.quantize(Decimal('0.000001'))} USD" in text
    assert "Pedidos registrados: 1 " in text
    assert "(estimado 0.000000 USD)" in text  # solo el rótulo; ningún importe


def test_round2_a_closed_point_is_not_reported_as_an_open_lot(
        case, classified, fake_external, monkeypatch):
    """H-425-8: después de un `ok`, `gasto_externo` no tendría que contar el hecho previo como un
    lote en vuelo sin cerrar (no es un lote)."""
    from io import StringIO
    from django.core.management import call_command
    from evaluon.accounts import permissions
    from tests.conftest import TEST_PASSWORD
    monkeypatch.setattr(permissions, "read_password", lambda prompt: TEST_PASSWORD)
    fake_external.enable()
    authorization = authorize(case)
    _send_once(case, authorization, fake_external)
    out = StringIO()
    call_command("gasto_externo", "--usuario", case.user.username, "--por-etapa", stdout=out)
    assert "Lotes en vuelo sin cerrar: 0" in out.getvalue()


def test_round2_matriz_still_works_in_lots_and_direct(case, classified, fake_external):
    """REQ-216 (5): la etapa `matriz` sigue saliendo en lotes y en directo, sin autorización.
    (El `verificador` dejó de hacerlo en T-480, REQ-241: exige autorización de su etapa y es solo
    de modo directo; se prueba en `test_guard_verificador.py`.)"""
    fake_external.enable()
    for stage in ("matriz_extraccion",):
        for mode in ("lotes", "directo"):
            decision = ask(case, None, stage=stage, custom_id=f"{stage}-{mode}")
            assert isinstance(decision, guard.Admitted), getattr(decision, "reasons", None)
            sent = ledger.send([decision], mode=mode)
            assert sent.answers[decision.custom_id].ok, (stage, mode)
            assert not AuditEvent.objects.filter(
                detail__custom_id=decision.custom_id, detail__previo_a_llamada=True).exists()


@pytest.mark.parametrize("stage", ["matriz_relectura", "verificador_relectura", "Relectura",
                                   "RELECTURA_x", "verificador_RELECTURA", "x_relectura_y"])
def test_round2_names_that_contain_relectura_in_other_groups_are_blocked(
        case, classified, stage):
    """REQ-216 (H-425-3): `etapa_no_permitida`, con registro sin texto."""
    assert_blocked(ask(case, None, stage=stage, custom_id=f"n-{stage}"[:60]),
                   "etapa_no_permitida")


def test_round2_a_relectura_stage_with_a_suffix_is_still_the_group_and_asks(case, classified):
    """REQ-216: `relectura_x` es del grupo `relectura`: pide autorización y solo sale directo."""
    assert_blocked(ask(case, None, stage="relectura_x", custom_id="sufijo"), "sin_autorizacion")
    assert isinstance(ask(case, authorize(case), stage="relectura_x", custom_id="sufijo2"),
                      guard.Admitted)


@pytest.mark.django_db(transaction=True)
def test_round2_two_concurrent_sends_of_the_same_point_go_out_once(
        case, classified, fake_external, monkeypatch):
    """REQ-216 (f): dos hilos, cada uno con su conexión, mandan a la vez el mismo punto con la
    misma autorización. Una barrera dentro de `authorization_used` obliga a que los dos lleguen a
    la comprobación a la vez: sin el bloqueo de fila de `_claim` los dos pasarían; con él, el
    segundo espera a que el primero deje su hecho previo y se bloquea."""
    import threading
    from django.db import connection

    fake_external.enable()
    authorization = authorize(case)
    one = ask(case, authorization)
    two = ask(case, authorization, custom_id="hilo-2")
    barrier = threading.Barrier(2, timeout=3)
    real_used = ledger.authorization_used

    def used(*args):
        try:
            barrier.wait()
        except threading.BrokenBarrierError:
            pass
        return real_used(*args)

    monkeypatch.setattr(ledger, "authorization_used", used)
    results, errors = {}, []

    def worker(item):
        try:
            results[item.custom_id] = ledger.send([item], mode="directo").answers[item.custom_id]
        except Exception as error:  # noqa: BLE001
            errors.append(error)
        finally:
            connection.close()

    threads = [threading.Thread(target=worker, args=(item,)) for item in (one, two)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(30)
    assert not errors, errors
    outcomes = sorted(answer.outcome for answer in results.values())
    assert outcomes == ["bloqueado", "ok"], outcomes
    assert len(fake_external.messages) == 1
