"""El pedido externo de un punto (T-428; REQ-216, REQ-218, REQ-219, REQ-220; plan 030, «Segunda lectura
externa»; ADR-0100).

Lo que sale es lo que se autorizó y nada más: de cada documento, solo las páginas que la clasificación vio,
y solo si su clase vigente es `otro`; el texto de un documento entra solo como `guard.offer_document`. Sin
red (`fake_external`). Todos los textos son inventados (P4); cada documento lleva una marca propia
(ALFAECON…) para buscarla en lo que sale.
"""

import itertools
import json
from decimal import Decimal
from types import SimpleNamespace

import pytest

from evaluon.ai.external import guard
from evaluon.assessment import externals, grounds
from evaluon.assessment import models as am
from evaluon.audit import services as audit
from evaluon.audit.models import AuditEvent, Channel, EventType, Outcome
from evaluon.offers import models as om
from evaluon.portal import models as pm
from evaluon.second_pass import classify, request
from evaluon.second_pass import models as sp
from evaluon.tenders import models as tm
from tests.offers.conftest import (  # noqa: F401 - fixtures de la 008 y la 003
    evaluator_user,
    expected,
    make_offer,
    matrix,
    operator_user,
    procedure,
)
from tests.second_pass.test_subclauses import make_document, requirement as quoted_requirement

pytestmark = pytest.mark.django_db

ECON = ["Propuesta económica inventada ALFAECON. El oferente cotiza el renglón uno a tres mil pesos.",
        "La oferta mantiene su validez por sesenta días corridos desde la apertura."]
TECH = ["Documentación técnica inventada BETATEC. El papel es de quinientas hojas por paquete.",
        "El embalaje protege el papel de la humedad durante el transporte.",
        "Página tres inventada ZETAPAG3 que la clasificación no vio."]
TAX = ["Constancia fiscal inventada GAMMATRIB del oferente de prueba."]
REMOVED = ["Anexo inventado DELTAQUIT que el evaluador quitó de la lista."]
SHEET = ["Hoja de compliance inventada EPSHOJA, párrafo único."]
MARKS = {"economica": "ALFAECON", "tecnica": "BETATEC", "pagina3": "ZETAPAG3", "tributaria": "GAMMATRIB",
         "quitada": "DELTAQUIT", "hoja": "EPSHOJA"}

_serial = itertools.count(1)


def classify_document(document, kind="otro", pages=None):
    """La clase vigente del documento, con la instrucción vigente y las páginas que la clasificación vio
    (por omisión, todas)."""
    reading = document.readings.order_by("-sequence").first()
    last = pages or reading.passages.count()
    version, sha = classify.instruction()
    return sp.DocumentClass.objects.create(
        document=document, reading=reading, kind=kind,
        reason=(sp.ClassReason.OTRO_CONFIRMADO if kind == "otro" else sp.ClassReason.CLASE_EXCLUIDA),
        windows=[{"paginas": [1, last], "tokens": 10, "primera": {"campos": {"clase": kind}},
                  "control": None}],
        instruction_version=version, instruction_sha256=sha, model="modelo-local-inventado")


@pytest.fixture
def case(matrix, operator_user, evaluator_user):
    """Una oferta con cinco documentos (dos que salen, uno tributario, uno que se quita, una hoja de
    compliance) y dos puntos de la matriz."""
    offer = make_offer(matrix.procedure, operator_user, "Oferente inventado", {
        "economica.pdf": ECON, "tecnica.pdf": TECH, "tributaria.pdf": TAX, "quitada.pdf": REMOVED,
        "hoja.pdf": SHEET},
        kinds={"economica.pdf": "economica", "tecnica.pdf": "tecnica", "hoja.pdf": "compliance"})
    documents = {d.file_name: d for d in offer.documents.all()}
    classify_document(documents["economica.pdf"])
    classify_document(documents["tecnica.pdf"], pages=2)   # la página 3 no la vio la clasificación
    classify_document(documents["tributaria.pdf"], "tributario")
    classify_document(documents["quitada.pdf"])
    requirements = [r for r in matrix.version.requirements.order_by("number")
                    if not externals.match(grounds.requirement_text(r).context)][:2]
    return SimpleNamespace(procedure=matrix.procedure, version=matrix.version, offer=offer,
                           documents=documents, requirements=requirements, user=evaluator_user,
                           operator=operator_user, matrix=matrix)


def plan_entry(offer, documents, requirements, *, removed=(), results=None):
    """La lista de una oferta con la forma de `Authorization.plan`."""
    return {
        "oferta": offer.pk, "numero": offer.number,
        "salen": [{"documento": d.pk, "numero_en_pedido": n, "titulo": d.title,
                   "archivo": d.file_name, "sha256_archivo": d.file_sha256, "clase": None}
                  for n, d in enumerate(documents, start=1)],
        "no_salen": [], "quitados": [d.pk for d in removed],
        "puntos": [{"requisito": r.pk, "resultado": (results or {}).get(r.pk), "estado": "ne"}
                   for r in requirements]}


def authorize(case, entries=None, *, procedure=None, parameters=None):
    """Una autorización armada a mano. Sin `entries`, la oferta del caso con sus dos archivos que salen,
    el que se quita y los dos puntos."""
    if entries is None:
        d = case.documents
        entries = [plan_entry(case.offer, [d["economica.pdf"], d["tecnica.pdf"], d["quitada.pdf"]],
                              case.requirements, removed=[d["quitada.pdf"]])]
    event = audit.record(EventType.SECOND_PASS_AUTH, outcome=Outcome.OK, channel=Channel.SCREEN,
                         user=case.user)
    return sp.Authorization.objects.create(
        procedure=procedure or case.procedure, user=case.user, provider="anthropic",
        host="api.anthropic.com", model="claude-opus-5-5", mode=sp.Mode.DIRECTO,
        parameters=parameters or {"effort": "medium", "thinking": "adaptive", "max_tokens": 6000},
        estimate_usd=Decimal("0.5"), case_cap_usd=Decimal("2"), spent_before_usd=Decimal("0"),
        list_sha256="1" * 64, event=event, plan={"ofertas": entries})


def pack_of(authorization, case, offer=None):
    entry = request.plan_entries(authorization)[0]
    return request.build_pack(authorization, offer or case.offer, entry, request.load_instruction())


def system_text(pack):
    return "".join(piece.text for piece in pack.system)


def ask(authorization, case, requirement=None, *, pack=None, subclauses=None):
    pack = pack or pack_of(authorization, case)
    return request.build(authorization, case.offer, requirement or case.requirements[0], pack,
                         request.load_instruction(), subclauses=subclauses, user=case.user,
                         channel=Channel.COMMAND)


def reply(resultado="cumple", fundamento="Lo dice el documento.", citas=(), falta=""):
    return json.dumps({"resultado": resultado, "fundamento": fundamento,
                       "citas": [{"documento": n, "texto": t} for n, t in citas], "falta": falta},
                      ensure_ascii=False)


# --- El sistema del pedido ------------------------------------------------------------------------


def test_the_system_has_the_instruction_and_the_authorized_documents_with_their_number(case):
    """REQ-216: el sistema lleva la instrucción `relectura-v1` y cada documento autorizado con su número
    del pedido, en el orden de la lista; el que el evaluador quitó no está."""
    pack = pack_of(authorize(case), case)
    text = system_text(pack)
    assert text.startswith(request.load_instruction().text)
    assert "[D1] economica.pdf (archivo: economica.pdf)" in text and MARKS["economica"] in text
    assert "[D2] tecnica.pdf (archivo: tecnica.pdf)" in text and MARKS["tecnica"] in text
    assert text.index("[D1]") < text.index("[D2]")
    assert sorted(pack.documents) == [1, 2] and pack.refused == {}
    assert MARKS["quitada"] not in text and "[D3]" not in text


def test_only_the_pages_the_classification_saw_leave(case):
    """REQ-216, REQ-217: de un documento sale solo lo que la clasificación vigente vio; la página que no vio
    va marcada «no se pudo leer» y su texto no sale."""
    pack = pack_of(authorize(case), case)
    text = system_text(pack)
    assert "--- página 3: no se pudo leer ---" in text
    assert MARKS["pagina3"] not in text
    assert pack.documents[2].pages == frozenset({1, 2})
    assert MARKS["tecnica"] in text and "embalaje protege" in text


def test_a_document_of_another_class_is_not_read_and_the_gate_blocks_the_request(case):
    """REQ-217: un documento tributario en la lista no se lee (su texto no está en el sistema) y la puerta
    bloquea el pedido entero, sin texto en el registro."""
    d = case.documents
    entry = plan_entry(case.offer, [d["economica.pdf"], d["tributaria.pdf"]], case.requirements)
    authorization = authorize(case, [entry])
    pack = pack_of(authorization, case)
    assert pack.refused == {d["tributaria.pdf"].pk: request.R_CLASS}
    assert MARKS["tributaria"] not in system_text(pack)
    blocked = ask(authorization, case, pack=pack)
    assert blocked.blocked and "clase_no_permitida" in blocked.reasons
    event = AuditEvent.objects.get(pk=blocked.event_id)
    assert event.detail["resultado"] == "bloqueado" and event.detail["texto_enviado"] is None
    assert MARKS["economica"] not in str(event.detail) and MARKS["tributaria"] not in str(event.detail)


@pytest.mark.parametrize("change,reason", [
    ("sha", request.R_CHANGED), ("dudoso", request.R_CLASS), ("sin_clase", request.R_CLASS),
    ("compliance", request.R_NEVER)])
def test_a_document_that_can_no_longer_leave_is_not_read_and_blocks_the_request(case, change, reason):
    """REQ-216, REQ-217: un archivo que cambió, que ya no es `otro`, que no tiene clase vigente o que es la
    hoja de compliance no se lee: su texto no entra a ninguna pieza y el pedido no sale."""
    document = case.documents["tecnica.pdf"]
    authorization = authorize(case)
    if change == "sha":
        entry = plan_entry(case.offer, [case.documents["economica.pdf"], document], case.requirements)
        entry["salen"][1]["sha256_archivo"] = "f" * 64
        authorization = authorize(case, [entry])
    elif change == "dudoso":
        classify_document(document, "dudoso")
    elif change == "sin_clase":
        first = document.readings.get()
        om.Reading.objects.create(
            document=document, sequence=2, pages=first.pages, canonical_text=first.canonical_text,
            canonical_sha256=first.canonical_sha256, tool_versions={}, report=first.report)
    else:
        om.Document.objects.filter(pk=document.pk).update(kind="compliance")
    pack = pack_of(authorization, case)
    assert pack.refused == {document.pk: reason}
    assert MARKS["tecnica"] not in system_text(pack)
    assert ask(authorization, case, pack=pack).blocked


def test_the_text_of_a_document_enters_only_as_an_offer_document_piece(case):
    """REQ-216 (H-425-4): lo que se arma son piezas con su origen: el texto de los documentos va solo como
    `offer_document`, nunca como instrucción ni como dato del Portal, y los documentos del filtro son los
    de la lista menos los quitados."""
    authorization = authorize(case)
    pack = pack_of(authorization, case)
    for piece in pack.system:
        if piece.source == guard.OFFER:
            assert piece.document_id in {case.documents["economica.pdf"].pk,
                                         case.documents["tecnica.pdf"].pk}
        else:
            assert piece.source == guard.INSTRUCTION
            assert not any(mark in piece.text for mark in MARKS.values())
    admitted = ask(authorization, case, pack=pack)
    assert isinstance(admitted, guard.Admitted), getattr(admitted, "reasons", None)
    assert admitted.filter["piezas"]["oferta"] == 2
    assert {item["documento"] for item in admitted.filter["documentos"] if item["origen"] == "oferta"} == {
        case.documents["economica.pdf"].pk, case.documents["tecnica.pdf"].pk}
    assert admitted.payload.authorization_id == authorization.pk and admitted.payload.sealed


# --- El mensaje del punto -------------------------------------------------------------------------


def test_the_message_has_the_requirement_and_the_portal_data_of_the_offer(case):
    """REQ-216, REQ-218: el mensaje lleva el requisito con su punto del pliego y los datos del Portal de esa
    oferta (total y garantías); el texto de los documentos no va en el mensaje."""
    portal_data(case, total="96000.50")
    authorization = authorize(case)
    admitted = ask(authorization, case)
    [(role, message)] = admitted.payload.messages
    assert role == "user"
    assert grounds.requirement_text(case.requirements[0]).render() in message
    assert "Total de la oferta: 96000.50 ARS" in message
    assert "Garantía: tipo Garantía de mantenimiento" in message and "monto 4800.03" in message
    assert not any(mark in message for mark in MARKS.values())
    assert admitted.filter["piezas"]["portal"] >= 1 and admitted.filter["piezas"]["requisito"] == 1


def test_a_requirement_that_names_another_subclause_carries_its_text(case):
    """REQ-219: un requisito que remite a otra subcláusula lleva su texto en el pedido, como una pieza del
    pliego; uno que no remite no lleva nada."""
    clause = "88.3. La garantía de cumplimiento será del diez por ciento del monto adjudicado QUILOTEXTO."
    _, segments = make_document(case.procedure, case.operator, "Pliego inventado de la remisión", [
        ("88.3.", clause), ("90.1.", "90.1. El oferente presentará la documentación requerida.")])
    draft = tm.MatrixVersion.objects.create(procedure=case.procedure, number=99,
                                            created_by=case.operator)
    tender = SimpleNamespace(version=draft, segments={s.label: s for s in segments})
    remitting = quoted_requirement(tender, "Constituir la garantía en los términos de la subcláusula 88.3.",
                                   number=900, segment=tender.segments["90.1."])
    plain = quoted_requirement(tender, "Presentar la documentación requerida por el pliego.",
                               number=901, segment=tender.segments["90.1."])
    authorization = authorize(case, [plan_entry(
        case.offer, [case.documents["economica.pdf"]], [remitting, plain])])
    pack = pack_of(authorization, case)
    from evaluon.second_pass import subclauses

    with_clause = ask(authorization, case, remitting, pack=pack,
                      subclauses=subclauses.for_requirement(remitting))
    without_clause = ask(authorization, case, plain, pack=pack,
                         subclauses=subclauses.for_requirement(plain))
    assert isinstance(with_clause, guard.Admitted), getattr(with_clause, "reasons", None)
    assert isinstance(without_clause, guard.Admitted), getattr(without_clause, "reasons", None)
    assert clause in with_clause.payload.messages[0][1]
    assert with_clause.filter["piezas"]["pliego"] == 1
    assert "QUILOTEXTO" not in without_clause.payload.messages[0][1]
    assert "pliego" not in without_clause.filter["piezas"]


def test_the_request_is_sent_with_the_parameters_the_evaluator_authorized(case):
    """REQ-220: el modelo, el esfuerzo, el pensamiento y los tokens son los de la autorización, con la
    respuesta de esquema cerrado, la caché del sistema por una hora y el `custom_id` único del punto."""
    authorization = authorize(case, parameters={"effort": "low", "thinking": "off", "max_tokens": 4000})
    admitted = ask(authorization, case)
    payload = admitted.payload
    assert (payload.model, payload.effort, payload.thinking, payload.max_tokens) == (
        "claude-opus-5-5", "low", "off", 4000)
    assert payload.cache_system_ttl == "1h"
    assert json.loads(payload.output_schema) == request.OUTPUT_SCHEMA
    assert payload.custom_id == (f"relectura-a{authorization.pk}-o{case.offer.pk}"
                                 f"-r{case.requirements[0].pk}")
    other = ask(authorization, case, case.requirements[1])
    assert other.custom_id != payload.custom_id
    assert payload.instruction_version == "relectura-v1" and len(payload.instruction_sha256) == 64
    assert payload.stage == "relectura" and payload.run_id == authorization.pk


def test_a_malformed_list_fails_closed(case):
    """REQ-216: una lista de la oferta sin la forma esperada (número repetido, archivo sin documento,
    lista que no es una lista) no arma ningún pedido."""
    d = case.documents
    entry = plan_entry(case.offer, [d["economica.pdf"], d["tecnica.pdf"]], case.requirements)
    entry["salen"][1]["numero_en_pedido"] = 1
    with pytest.raises(request.PlanError):
        pack_of(authorize(case, [entry]), case)
    entry = plan_entry(case.offer, [d["economica.pdf"]], case.requirements)
    entry["salen"][0].pop("documento")
    with pytest.raises(request.PlanError):
        pack_of(authorize(case, [entry]), case)
    with pytest.raises(request.PlanError):
        request.plan_entries(authorize(case, "no es una lista"))


def test_the_points_of_a_list_keep_their_current_result(case):
    """REQ-218: de cada punto de la lista se lee el requisito y el resultado vigente al autorizar; lo que
    no es un entero se ignora."""
    entry = plan_entry(case.offer, [case.documents["economica.pdf"]], case.requirements,
                       results={case.requirements[0].pk: 7})
    entry["puntos"].append({"requisito": "x", "resultado": None})
    assert request.points_of(entry) == [(case.requirements[0].pk, 7), (case.requirements[1].pk, None)]


def portal_data(case, total="96000.50", guarantee="4800.03"):
    """Los datos del Portal de la oferta: el total y una garantía (datos inventados)."""
    link = pm.PortalLink.objects.create(url="https://portal.invalid/proceso",
                                        procedure=case.procedure, created_by=case.operator)
    page = pm.PortalPage.objects.create(link=link, exploration=1, kind="cuadro",
                                        url="https://portal.invalid/cuadro", sha256="a" * 64,
                                        content=b"x")
    proposal = pm.PortalProposal.objects.create(link=link, exploration=1, origin="importacion")
    item = pm.PortalItem.objects.create(proposal=proposal, kind="oferta", key="o", payload={},
                                        content_sha256="b" * 64, page=page)
    data = pm.PortalOfferData.objects.create(offer=case.offer, cuit="30-00000000-0", currency="ARS",
                                             total=Decimal(total), item=item)
    pm.PortalGuarantee.objects.create(offer_data=data, guarantee_type="Garantía de mantenimiento",
                                      amount=Decimal(guarantee), item=item)
    return data


def make_result(case, requirement, outcome=am.Outcome.NO_DETERMINADO):
    """Un resultado vigente del punto (como el que dejó una evaluación)."""
    sent = am.Request.objects.create(
        procedure=case.procedure, matrix_version=case.version, offers=[case.offer.pk],
        requirements=None, cause=am.Cause.MATRIZ, requested_by=case.user)
    run = am.Run.objects.create(
        request=sent, offer=case.offer, matrix_version=case.version, number=next(_serial),
        channel=am.Channel.SCREEN, documents=[], norms={}, models_used={}, parameters={},
        prompt_versions={})
    return am.Result.objects.create(run=run, offer=case.offer, requirement=requirement,
                                    outcome=outcome, exigence=am.Exigence.CONDICION,
                                    doubt=(am.Doubt.SIN_CITA if outcome == am.Outcome.NO_DETERMINADO
                                           else ""),
                                    explanation="El sistema local no lo pudo determinar.")


def test_a_run_of_the_requests_does_not_create_a_result(case):
    """REQ-218: armar un pedido no crea ni cambia ningún resultado."""
    make_result(case, case.requirements[0])
    before = list(am.Result.objects.values())
    ask(authorize(case), case)
    assert list(am.Result.objects.values()) == before


def test_the_stage_of_the_request_is_the_one_of_the_gates_rule_5():
    """REQ-216: la etapa del pedido es siempre `relectura`, el grupo al que la puerta le exige la
    autorización."""
    assert request.STAGE == guard.AUTHORIZED_STAGE == "relectura"
    assert request.RUN_KIND == "segunda_pasada"
