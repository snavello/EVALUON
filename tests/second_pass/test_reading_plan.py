"""La lista de lo que saldría en la segunda lectura de los «Cumple» (`reading_plan`; T-482; REQ-240,
REQ-241, REQ-244; ADR-0107, ADR-0108; plan 033).

Datos inventados escritos acá (P4): cada documento trae un TEXTO CENTINELA propio, y los de clase
reservada no pueden aparecer en ningún mensaje armado ni en la lista. Sin red: el doble `fake_external`
registra todo lo que saldría y no sale nada.

Oferta A (9 requisitos): r0 cita `otro`; r1 cita `otro` y `otro2`; r2 la hoja de compliance; r3
identidad; r4 tributario; r5 previsional; r6 sanciones; r7 dudoso; r8 sin clasificar.
Oferta B: r0 cita el informe técnico; r1 con decisión de la Comisión; r2 ya tuvo segunda lectura; r3 sin
cita; r4 decidido por una regla; r5 con criterio de la Comisión; r6 cita `otro` (sale); r7 con la marca de
consulta externa; r8 cita `otro` e identidad.
Oferta C: un «No cumple» y un «No determinado» (no son candidatos).
"""

import hashlib
import json
from decimal import Decimal
from types import SimpleNamespace

import pytest
from django.conf import settings
from django.db import connection
from django.test.utils import CaptureQueriesContext

from evaluon.ai.external import ledger
from evaluon.assessment import models as am
from evaluon.assessment import verifier
from evaluon.audit import services as audit
from evaluon.audit.models import AuditEvent, Channel, EventType, Outcome
from evaluon.offers import models as om
from evaluon.offers.services import document_history, sheets
from evaluon.second_pass import classify as classifier
from evaluon.second_pass import models as sp
from evaluon.second_pass import reading_gate, reading_plan
from tests.offers.conftest import (  # noqa: F401 - fixtures de la 008 y la 003
    evaluator_user,
    expected,
    make_offer,
    matrix,
    operator_user,
    procedure,
)
from tests.second_pass.points_case import classify_with

pytestmark = pytest.mark.django_db

RESERVED = ("identidad", "tributario", "previsional", "sanciones", "dudoso")
NAMES = ("otro", "otro2", "hoja", "informe", "sinclase", *RESERVED)
SENTINEL = {name: f"CENTINELA-{name.upper()}-ZORVANTIQ" for name in (*NAMES, "b_otro")}
SENTENCE = "Texto inventado del documento."


def _pages(key):
    return [f"{SENTENCE} {SENTINEL[key]}."]


def cite(result, documents, text=SENTENCE):
    """Una cita de la oferta por cada documento, con el primer enunciado de su texto."""
    for order, document in enumerate(documents, start=1):
        reading = document.readings.get()
        om_text = reading.canonical_text
        end = om_text.index(text) + len(text)
        am.Citation.objects.create(
            result=result, order=order, kind=am.CitationKind.OFERTA, document=document,
            reading=reading, page=1, char_start=om_text.index(text), char_end=end,
            text=om_text[om_text.index(text):end])


@pytest.fixture
def case(matrix, operator_user, evaluator_user, fake_external):
    procedure = matrix.procedure
    version = matrix.version
    requirements = sheets.evaluable_requirements(version)
    assert len(requirements) == 9
    a = make_offer(procedure, operator_user, "Oferente A inventado",
                   {f"{key}.pdf": _pages(key) for key in NAMES},
                   kinds={"hoja.pdf": "compliance", "informe.pdf": "informe_tecnico"})
    b = make_offer(procedure, operator_user, "Oferente B inventado",
                   {"b_otro.pdf": _pages("b_otro"), "identidad_b.pdf": _pages("identidad"),
                    "informe_b.pdf": _pages("informe")},
                   kinds={"informe_b.pdf": "informe_tecnico"})
    c = make_offer(procedure, operator_user, "Oferente C inventado", {"c.pdf": _pages("otro")})
    docs = {key: a.documents.get(file_name=f"{key}.pdf") for key in NAMES}
    docs_b = {"otro": b.documents.get(file_name="b_otro.pdf"),
              "identidad": b.documents.get(file_name="identidad_b.pdf"),
              "informe": b.documents.get(file_name="informe_b.pdf")}
    for key in ("otro", "otro2", "hoja", "informe"):
        classify_with(docs[key], "otro")
    for key in RESERVED:
        classify_with(docs[key], key)
    for document in docs_b.values():
        classify_with(document, "otro")
    classify_with(docs_b["identidad"], "identidad")  # la clase vigente es la última fila

    def run_of(offer, number=1):
        request = am.Request.objects.create(
            procedure=procedure, matrix_version=version, offers=[offer.pk], requirements=None,
            cause=am.Cause.MATRIZ, requested_by=evaluator_user)
        return am.Run.objects.create(
            request=request, offer=offer, matrix_version=version, number=number,
            channel=am.Channel.SCREEN, documents=[], norms={}, models_used={}, parameters={},
            prompt_versions={})

    def result(run, requirement, cited, *, outcome=am.Outcome.CUMPLE, facts=None):
        saved = am.Result.objects.create(
            run=run, offer=run.offer, requirement=requirement, outcome=outcome,
            doubt=am.Doubt.DUDA if outcome == am.Outcome.NO_DETERMINADO else "",
            exigence=am.Exigence.CONDICION, explanation="Lo dice el texto inventado.",
            facts=facts or {})
        cite(saved, cited)
        return saved

    run_a, run_b, run_c = run_of(a), run_of(b), run_of(c)
    r = requirements
    ra = {
        0: result(run_a, r[0], [docs["otro"]]),
        1: result(run_a, r[1], [docs["otro"], docs["otro2"]]),
        2: result(run_a, r[2], [docs["hoja"]]),
        3: result(run_a, r[3], [docs["identidad"]]),
        4: result(run_a, r[4], [docs["tributario"]]),
        5: result(run_a, r[5], [docs["previsional"]]),
        6: result(run_a, r[6], [docs["sanciones"]]),
        7: result(run_a, r[7], [docs["dudoso"]]),
        8: result(run_a, r[8], [docs["sinclase"]]),
    }
    rb = {
        0: result(run_b, r[0], [docs_b["informe"]]),
        1: result(run_b, r[1], [docs_b["otro"]]),
        2: result(run_b, r[2], [docs_b["otro"]], facts={"verificador": {"respuesta": "si"}}),
        3: result(run_b, r[3], []),
        4: result(run_b, r[4], [docs_b["otro"]], facts={"regla": "regla_inventada"}),
        5: result(run_b, r[5], [docs_b["otro"]], facts={"criterios": [{"nombre": "x"}]}),
        6: result(run_b, r[6], [docs_b["otro"]]),
        7: result(run_b, r[7], [docs_b["otro"]], facts={"externo": {"consulta": "inventada"}}),
        8: result(run_b, r[8], [docs_b["otro"], docs_b["identidad"]]),
    }
    result(run_c, r[0], [], outcome=am.Outcome.NO_CUMPLE)
    result(run_c, r[1], [], outcome=am.Outcome.NO_DETERMINADO)
    event = audit.record(EventType.EVAL_DECISION, outcome=Outcome.OK, channel=Channel.SCREEN,
                         user=evaluator_user)
    am.Decision.objects.create(result=rb[1], action=am.Action.CONFIRMAR, user=evaluator_user,
                               event=event)
    return SimpleNamespace(
        procedure=procedure, version=version, a=a, b=b, c=c, docs=docs, docs_b=docs_b, r=r,
        ra=ra, rb=rb, run_a=run_a, run_b=run_b, user=evaluator_user, operator=operator_user,
        fake=fake_external, classify=classify_with)


def entry_of(listing, offer):
    return next((e for e in listing.plan["ofertas"] if e["oferta"] == offer.pk), None)


def not_sent_of(entry):
    return {item["requisito"]: item["motivo"] for item in entry["puntos_no_enviados"]}


# --- La lista por oferta --------------------------------------------------------------------------


def test_the_list_by_offer_has_what_goes_out_and_each_reason_it_does_not(case):
    """REQ-240, REQ-241: por oferta salen solo los «Cumple» sin motivo, y cada punto que no sale lleva
    su motivo cerrado: compliance, cada clase reservada, dudoso, sin clasificar, tipo no permitido,
    decidido por la Comisión y ya tuvo segunda lectura."""
    listing = reading_plan.build(case.procedure)
    entry_a, entry_b = entry_of(listing, case.a), entry_of(listing, case.b)
    assert entry_of(listing, case.c) is None
    assert [p["requisito"] for p in entry_a["puntos"]] == [case.r[0].pk, case.r[1].pk]
    assert [p["resultado"] for p in entry_a["puntos"]] == [case.ra[0].pk, case.ra[1].pk]
    assert not_sent_of(entry_a) == {
        case.r[2].pk: "documento_compliance", case.r[3].pk: "documento_identidad",
        case.r[4].pk: "documento_tributario", case.r[5].pk: "documento_previsional",
        case.r[6].pk: "documento_sanciones", case.r[7].pk: "documento_dudoso",
        case.r[8].pk: "documento_sin_clasificar"}
    assert [p["requisito"] for p in entry_b["puntos"]] == [case.r[6].pk]
    assert not_sent_of(entry_b) == {
        case.r[0].pk: "documento_no_permitido", case.r[1].pk: "decidido_por_la_comision",
        case.r[2].pk: "ya_tuvo_segunda_lectura", case.r[8].pk: "documento_identidad"}
    assert listing.points == 3 and listing.files == 3 and listing.not_sent == 11
    assert listing.offers == [case.a.pk, case.b.pk]
    listed = {m for e in listing.plan["ofertas"] for p in e["puntos_no_enviados"]
              for m in (p["motivo"],)}
    assert listed <= set(reading_plan.LISTED_REASONS)
    assert (listed - {reading_plan.NOT_PERMITTED}) <= set(reading_gate.REASONS)


def test_the_points_decided_by_a_rule_are_counted_not_listed(case):
    """REQ-241: sin cita, decidido por una regla, con criterio de la Comisión y requisito externo (por
    la marca guardada) no se listan uno por uno: se cuentan por motivo, y no figuran en la lista."""
    listing = reading_plan.build(case.procedure)
    assert listing.by_rule == {"criterio_de_la_comision": 1, "decidida_por_regla": 1,
                               "requisito_externo": 1, "sin_cita": 1}
    assert listing.rule_count == 4
    listed = {p["requisito"] for e in listing.plan["ofertas"]
              for p in (*e["puntos"], *e["puntos_no_enviados"]) if e["oferta"] == case.b.pk}
    assert listed == {case.r[0].pk, case.r[1].pk, case.r[2].pk, case.r[6].pk, case.r[8].pk}
    assert (set(listing.by_rule) | set(listing.by_reason)) <= set(reading_gate.REASONS) | {
        reading_plan.NOT_PERMITTED}


def test_the_saved_form_is_the_one_the_guard_requires(case):
    """REQ-241: forma exacta de la lista guardada: `etapa`, por oferta `salen` (solo los citados por los
    puntos que salen, con título, archivo, huella y clase), `no_salen`, `quitados` vacío, `puntos` con
    `documentos`, `puntos_no_enviados` con motivo y documentos, y el estimado de la oferta."""
    listing = reading_plan.build(case.procedure)
    assert listing.plan["etapa"] == "verificador"
    entry = entry_of(listing, case.a)
    assert set(entry) == {"oferta", "numero", "salen", "no_salen", "quitados", "puntos",
                          "puntos_no_enviados", "estimado_usd"}
    assert entry["quitados"] == [] and entry["numero"] == case.a.number
    assert [item["documento"] for item in entry["salen"]] == sorted(
        [case.docs["otro"].pk, case.docs["otro2"].pk])
    salen = {item["documento"]: item for item in entry["salen"]}
    first = salen[case.docs["otro"].pk]
    assert set(first) == {"documento", "numero_en_pedido", "titulo", "archivo", "sha256_archivo",
                          "clase"}
    assert (first["titulo"], first["archivo"], first["sha256_archivo"]) == (
        case.docs["otro"].title, "otro.pdf", case.docs["otro"].file_sha256)
    assert [item["numero_en_pedido"] for item in entry["salen"]] == [1, 2]
    assert first["clase"] == classifier.classes_of([case.docs["otro"]])[case.docs["otro"].pk].pk
    assert entry["puntos"][1]["documentos"] == [case.docs["otro"].pk, case.docs["otro2"].pk]
    assert set(entry["puntos"][0]) == {"requisito", "resultado", "documentos"}
    assert set(entry["puntos_no_enviados"][0]) == {"requisito", "resultado", "motivo", "documentos"}
    blocked = {item["documento"]: item["motivo"] for item in entry["no_salen"]}
    assert blocked[case.docs["identidad"].pk] == "documento_identidad"
    assert blocked[case.docs["sinclase"].pk] == "documento_sin_clasificar"
    assert blocked[case.docs["hoja"].pk] == "documento_compliance"
    assert not set(blocked) & set(salen)
    json.dumps(listing.plan)  # se puede guardar tal cual


def test_a_sentinel_of_a_reserved_class_is_in_no_armed_message(case, monkeypatch):
    """REQ-240 (falla antes: nada impedía armarlo): el texto centinela de un documento de clase
    reservada, dudoso, sin clasificar, compliance o informe técnico no aparece en ningún mensaje
    armado, ni en la lista ni en lo que se guardaría; el de uno `otro` sí está en su mensaje."""
    armed = []
    real = reading_plan._message_text
    monkeypatch.setattr(reading_plan, "_message_text",
                        lambda cell, finder: armed.append(real(cell, finder)) or armed[-1])
    listing = reading_plan.build(case.procedure)
    assert len(armed) == listing.points == 3
    everything = "\n".join(armed)
    for key in (*RESERVED, "sinclase", "hoja", "informe"):
        assert SENTINEL[key] not in everything, key
        assert SENTINEL[key] not in json.dumps(listing.plan) + json.dumps(listing.entries), key
    assert SENTINEL["otro"] in everything and SENTINEL["b_otro"] in everything
    assert not case.fake.messages and not case.fake.batches


def test_the_message_is_the_one_the_verifier_arms_and_its_size_is_the_estimate_input(case):
    """REQ-244: `messages` trae por punto la huella y el largo del mensaje real de `verifier._message`
    (el mismo que arma el verificador), en el orden de oferta y requisito."""
    listing = reading_plan.build(case.procedure)
    cells = {(offer.pk, cell.requirement.pk): cell
             for offer, pairs in reading_plan._candidates(case.procedure) for _, cell in pairs}
    assert [(m["oferta"], m["requisito"]) for m in listing.messages] == [
        (case.a.pk, case.r[0].pk), (case.a.pk, case.r[1].pk), (case.b.pk, case.r[6].pk)]
    from evaluon.assessment import citations as citing
    for item in listing.messages:
        pieces = verifier._message(cells[(item["oferta"], item["requisito"])],
                                   citing.PageFinder())
        text = "".join(piece.text for piece in pieces)
        assert item["mensaje_sha256"] == hashlib.sha256(text.encode()).hexdigest()
        assert item["caracteres"] == len(text) and len(text) > 100


# --- El estimado y los topes ----------------------------------------------------------------------


def test_the_estimate_is_the_one_of_the_real_message_in_direct_mode(case):
    """REQ-244: el estimado es el de `ledger.estimate_sizes` en modo `directo` con el tamaño real del
    mensaje de cada punto y la instrucción como sistema con caché por oferta; por oferta y total."""
    listing = reading_plan.build(case.procedure)
    instruction = verifier.load_instruction()
    sizes = [ledger.Size(model=listing.model, group="verificador", max_tokens=verifier.MAX_TOKENS,
                         system_chars=len(instruction.text), message_chars=m["caracteres"],
                         system_key=m["oferta"], cached=True) for m in listing.messages]
    per_offer = {}
    for m, value in zip(listing.messages, ledger.estimate_sizes(sizes, "directo")):
        per_offer[m["oferta"]] = per_offer.get(m["oferta"], Decimal(0)) + value
    rounded = {key: reading_plan.round_up(value) for key, value in per_offer.items()}
    assert listing.estimate_usd == sum(rounded.values()) > 0
    assert Decimal(entry_of(listing, case.a)["estimado_usd"]) == rounded[case.a.pk]
    assert Decimal(entry_of(listing, case.b)["estimado_usd"]) == rounded[case.b.pk]
    assert listing.priced and listing.can_authorize and not listing.exceeds_cap
    # Conservador: no baja del que resultaría con la caché ya escrita en todas las ofertas (lectura).
    cheaper = ledger.estimate_sizes([ledger.Size(**{**s.__dict__, "system_key": "una"})
                                     for s in sizes], "directo")
    assert listing.estimate_usd >= sum(cheaper)


def test_the_caps_and_what_was_already_spent(case, monkeypatch):
    """REQ-244: el tope del procedimiento y el del mes vigentes, con lo ya gastado; pasa si el estimado
    más el gasto supera alguno de los dos."""
    listing = reading_plan.build(case.procedure)
    assert listing.cap_usd == Decimal(str(settings.EXTERNAL_CASE_CAP_USD))
    assert listing.month_cap_usd == Decimal(str(settings.EXTERNAL_MONTH_CAP_USD))
    assert listing.spent_usd == 0 and listing.month_spent_usd == 0
    audit.record(EventType.EXTERNAL_REQUEST, outcome=Outcome.OK, channel=Channel.COMMAND,
                 detail={"procedimiento": case.procedure.pk, "resultado": "ok", "costo_usd": 1.25})
    listing = reading_plan.build(case.procedure)
    assert listing.spent_usd == Decimal("1.25") == listing.month_spent_usd
    assert not listing.exceeds_cap
    monkeypatch.setattr(settings, "EXTERNAL_CASE_CAP_USD", Decimal("1.30"))
    over_case = reading_plan.build(case.procedure)
    assert over_case.exceeds_case_cap and over_case.exceeds_cap and not over_case.can_authorize
    monkeypatch.setattr(settings, "EXTERNAL_CASE_CAP_USD", Decimal("5"))
    monkeypatch.setattr(settings, "EXTERNAL_MONTH_CAP_USD", Decimal("1.30"))
    over_month = reading_plan.build(case.procedure)
    assert over_month.exceeds_month_cap and not over_month.exceeds_case_cap
    assert not over_month.can_authorize


def test_a_model_without_price_has_no_estimate(case, monkeypatch):
    """REQ-244: sin precio del modelo no hay estimado y no se puede autorizar."""
    monkeypatch.setitem(settings.EXTERNAL_MODELS, "verificador", "modelo-sin-precio")
    listing = reading_plan.build(case.procedure)
    assert listing.estimate_usd is None and not listing.priced and not listing.can_authorize
    assert entry_of(listing, case.a)["estimado_usd"] is None


def test_an_invalid_configuration_does_not_authorize(case, monkeypatch):
    """REQ-244: un tope mal configurado no se toma como cero ni como infinito: la lista queda
    `misconfigured` y no se puede autorizar."""
    monkeypatch.setattr(settings, "EXTERNAL_CASE_CAP_USD", "no-es-un-numero")
    listing = reading_plan.build(case.procedure)
    assert listing.misconfigured and listing.cap_usd is None and not listing.can_authorize


# --- La huella ------------------------------------------------------------------------------------


def test_the_fingerprint_is_stable_and_changes_with_a_point_a_document_a_class_or_the_destination(
        case, monkeypatch):
    """REQ-241: misma huella si nada cambió; cambia si cambia un punto, un documento, una clase, un
    punto que sale o no, o el destino (el modelo, la tabla de precios)."""
    base = reading_plan.build(case.procedure).list_sha256
    assert reading_plan.build(case.procedure).list_sha256 == base
    assert len(base) == 64
    # una clase: una fila nueva `otro` del documento (otro id de clase)
    case.classify(case.docs["otro2"], "otro")
    after_class = reading_plan.build(case.procedure).list_sha256
    assert after_class != base
    # un documento: el título (lo que sale) cambia
    om.Document.objects.filter(pk=case.docs["otro"].pk).update(title="otro-renombrado.pdf")
    after_document = reading_plan.build(case.procedure).list_sha256
    assert after_document not in (base, after_class)
    # un punto: una decisión de la Comisión lo saca de la lista
    event = audit.record(EventType.EVAL_DECISION, outcome=Outcome.OK, channel=Channel.SCREEN,
                         user=case.user)
    am.Decision.objects.create(result=case.ra[0], action=am.Action.CONFIRMAR, user=case.user,
                               event=event)
    after_point = reading_plan.build(case.procedure)
    assert after_point.list_sha256 not in (base, after_class, after_document)
    assert [p["requisito"] for p in entry_of(after_point, case.a)["puntos"]] == [case.r[1].pk]
    # el destino
    monkeypatch.setitem(settings.EXTERNAL_MODELS, "verificador", "otro-modelo")
    assert reading_plan.build(case.procedure).list_sha256 != after_point.list_sha256


def test_a_class_that_stops_being_otro_takes_the_point_out_and_changes_the_fingerprint(case):
    """REQ-240, REQ-241: si un documento citado pasa a una clase reservada, su punto deja de salir con
    ese motivo y la huella cambia."""
    before = reading_plan.build(case.procedure)
    case.classify(case.docs["otro2"], "tributario")
    after = reading_plan.build(case.procedure)
    assert after.list_sha256 != before.list_sha256
    assert not_sent_of(entry_of(after, case.a))[case.r[1].pk] == "documento_tributario"
    assert [p["requisito"] for p in entry_of(after, case.a)["puntos"]] == [case.r[0].pk]
    assert after.points == 2


def test_a_withdrawn_document_takes_the_point_out(case, operator_user):
    """REQ-240: un documento retirado no es vigente: `documento_sin_clasificar`."""
    document_history.withdraw(operator_user, case.docs["otro2"], note="retirado")
    listing = reading_plan.build(case.procedure)
    assert not_sent_of(entry_of(listing, case.a))[case.r[1].pk] == "documento_sin_clasificar"


# --- Qué cuenta como candidato --------------------------------------------------------------------


def test_the_vigente_result_is_the_one_listed_and_the_derived_resolves_its_origin(case, monkeypatch):
    """REQ-243: el candidato es el resultado vigente del par (el de la evaluación más reciente), también
    si es de una derivada; los pasos de lectura se piden a la evaluación de origen."""
    derived = am.Run.objects.create(
        request=case.run_a.request, offer=case.a, matrix_version=case.version, number=2,
        channel=am.Channel.SCREEN, documents=[], norms={}, models_used={},
        parameters={"derivada_de": {"evaluacion": case.run_a.pk, "numero": 1}},
        prompt_versions={})
    new = am.Result.objects.create(
        run=derived, offer=case.a, requirement=case.r[0], outcome=am.Outcome.CUMPLE,
        exigence=am.Exigence.CONDICION, explanation="Derivada.", previous=case.ra[0])
    cite(new, [case.docs["otro"]])
    seen = []
    real = verifier._saved_cells
    monkeypatch.setattr(verifier, "_saved_cells",
                        lambda run, results, citations: seen.append(run.pk) or real(
                            run, results, citations))
    listing = reading_plan.build(case.procedure)
    assert entry_of(listing, case.a)["puntos"][0]["resultado"] == new.pk
    assert set(seen) == {case.run_a.pk, case.run_b.pk}  # nunca la derivada
    # un resultado vigente que ya no es «Cumple» deja de ser candidato
    am.Result.objects.create(run=derived, offer=case.a, requirement=case.r[1],
                             outcome=am.Outcome.NO_DETERMINADO, doubt=am.Doubt.DUDA,
                             exigence=am.Exigence.CONDICION,
                             explanation="Ya no cumple.", previous=case.ra[1])
    listing = reading_plan.build(case.procedure)
    assert [p["requisito"] for p in entry_of(listing, case.a)["puntos"]] == [case.r[0].pk]
    assert case.r[1].pk not in not_sent_of(entry_of(listing, case.a))


def test_a_procedure_without_an_evaluation_has_an_empty_list(case):
    """REQ-241: sin evaluación guardada la lista está vacía y no se puede autorizar."""
    other = type(case.procedure).objects.create(
        number="SIN-EVALUACION-SINTETICO", procedure_type="Contratación sintética",
        subject="Procedimiento inventado", authorization_date="2026-01-15",
        created_by=case.operator)
    listing = reading_plan.build(other)
    assert listing.points == 0 and listing.plan["ofertas"] == [] and not listing.can_authorize


# --- Solo lectura, sin salida ---------------------------------------------------------------------


def test_building_the_list_writes_nothing_and_sends_nothing(case):
    """REQ-241: armar la lista no escribe en la base (ni hecho, ni pedido, ni fila: ningún INSERT, UPDATE
    ni DELETE), no pasa por la puerta (ningún hecho `external_request`) y no llama al servicio."""
    counts = (AuditEvent.objects.count(), am.Run.objects.count(), am.Result.objects.count(),
              sp.Authorization.objects.count(), sp.DocumentClass.objects.count())
    with CaptureQueriesContext(connection) as queries:
        reading_plan.build(case.procedure)
    writes = [q["sql"][:60] for q in queries if q["sql"].lstrip().upper().startswith(
        ("INSERT", "UPDATE", "DELETE", "SAVEPOINT")) or "FOR UPDATE" in q["sql"].upper()]
    assert writes == []
    assert counts == (AuditEvent.objects.count(), am.Run.objects.count(), am.Result.objects.count(),
                      sp.Authorization.objects.count(), sp.DocumentClass.objects.count())
    assert not AuditEvent.objects.filter(event_type=EventType.EXTERNAL_REQUEST).exists()
    assert case.fake.messages == [] and case.fake.batches == []
