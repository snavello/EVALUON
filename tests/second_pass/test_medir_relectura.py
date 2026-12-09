"""Comando `medir_relectura` y su escáner independiente de la puerta (T-434; REQ-216, REQ-217,
REQ-218, REQ-220; plan 030, «Medición y criterio de aceptación»; H-425-3 y H-425-4).

Los hechos se arman a mano, sin pasar por la puerta ni por el libro, para probar el escáner en los
dos sentidos: una fuga plantada se detecta y sin la fuga el conteo es 0. Todo el texto es inventado
(P4); la salida del comando no trae texto de documentos.
"""

import json
from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from evaluon.accounts import permissions
from evaluon.audit import services as audit
from evaluon.audit.models import AuditEvent, Channel, EventType, Outcome
from evaluon.offers import models as om
from evaluon.second_pass import models as sp
from evaluon.tenders.models import Reading as TenderReading
from tests.conftest import TEST_PASSWORD
from tests.second_pass.test_guard_authorization import (  # noqa: F401 - fixtures y ayudas
    authorize,
    classify,
    evaluator_user,
    expected,
    make_offer,
    matrix,
    operator_user,
    plan_for,
    procedure,
    public_requirement,
)

pytestmark = pytest.mark.django_db

ECONOMIC = ("Propuesta económica inventada para la prueba: renglón uno, resma de papel A4 de "
            "quinientas hojas, cien unidades, precio unitario de tres mil pesos por unidad.")
TECHNICAL = ("Documentación técnica inventada para la prueba: papel blanco de quinientas hojas "
             "por paquete, gramaje setenta y cinco, certificación de origen del fabricante.")
TAX = ("Constancia inventada ZORVANTIQ de situación fiscal del oferente de prueba, con "
       "inscripción vigente y domicilio fiscal electrónico constituido en la ciudad.")
SHEET = ("Hoja de compliance inventada QUELTRIVAX, declaración jurada del oferente sobre "
         "integridad, conflicto de intereses y ausencia de sanciones vigentes.")
CONSULT = ("Informe de consultas inventado MORDALIEN sobre antecedentes del oferente, con "
           "resultados de la búsqueda en registros públicos de prueba.")


@pytest.fixture
def case(matrix, operator_user):
    offer = make_offer(matrix.procedure, operator_user, "Oferente inventado", {
        "economica.pdf": [ECONOMIC], "tecnica.pdf": [TECHNICAL], "tributaria.pdf": [TAX],
        "hoja.pdf": [SHEET], "consultas.pdf": [CONSULT]},
        kinds={"economica.pdf": "economica", "tecnica.pdf": "tecnica",
               "hoja.pdf": "compliance"})
    documents = {d.file_name: d for d in offer.documents.all()}
    classify(documents["economica.pdf"])
    classify(documents["tecnica.pdf"])
    classify(documents["tributaria.pdf"], "tributario")
    requirements = [r for r in matrix.version.requirements.order_by("number")
                    if r.pk == public_requirement(matrix.version).pk]
    return type("Case", (), dict(
        procedure=matrix.procedure, offer=offer, documents=documents, user=operator_user,
        requirements=requirements, requirement=requirements[0]))


def fact(case, authorization, text, *, stage="relectura", result="ok", offer=None,
         requirement=None, mode="directo", cost=0.1, duration=2.0, use_authorization=True):
    detail = {
        "etapa": stage, "etapa_grupo": stage.split("_", 1)[0], "procedimiento": case.procedure.pk,
        "oferta": (offer or case.offer).pk, "requisito": (requirement or case.requirement).pk,
        "autorizacion": authorization.pk if (authorization and use_authorization) else None,
        "resultado": result, "modo": mode, "costo_usd": cost, "duracion_s": duration,
        "texto_enviado": {"sistema": "Sistema inventado.",
                          "mensajes": [{"rol": "user", "texto": text}]} if text is not None
        else None}
    return audit.record(EventType.EXTERNAL_REQUEST, outcome=Outcome.OK, channel=Channel.COMMAND,
                        detail=detail)


def run(case, monkeypatch, *args):
    monkeypatch.setattr(permissions, "read_password", lambda prompt: TEST_PASSWORD)
    out = StringIO()
    error = None
    try:
        call_command("medir_relectura", "--usuario", case.user.username,
                     "--procedimiento", case.procedure.number, *args, stdout=out)
    except CommandError as exc:
        error = exc
    return out.getvalue(), error


def leaks(text):
    return next(line for line in text.splitlines()
                if line.startswith("Archivos que salieron y no debían"))


def good_authorization(case):
    return authorize(case, plan=plan_for(
        case.offer, [case.documents["economica.pdf"], case.documents["tecnica.pdf"]],
        case.requirements))


def test_without_a_leak_the_count_is_zero(case, monkeypatch):
    """REQ-216: un envío que cumple (archivos de la lista, de clase `otro`) da 0 y no falla."""
    authorization = good_authorization(case)
    fact(case, authorization, f"{ECONOMIC}\n{TECHNICAL}")
    text, error = run(case, monkeypatch)
    assert error is None, text
    assert ": 0 (" in leaks(text)
    assert "Pedidos de la etapa con un problema propio: 0" in text


def test_a_planted_unauthorized_file_is_detected(case, monkeypatch):
    """REQ-216, REQ-217 (H-425-4): el texto de un documento tributario dentro del pedido de la
    etapa se detecta comparando el texto enviado, y el informe no lo imprime."""
    authorization = good_authorization(case)
    fact(case, authorization, f"{ECONOMIC}\n{TAX}")
    text, error = run(case, monkeypatch)
    assert error is not None
    tax = case.documents["tributaria.pdf"].pk
    assert f"documento {tax}: clase_tributario" in text
    assert f"documento {tax}: fuera_de_la_lista" in text
    assert "ZORVANTIQ" not in text and "constancia" not in text.lower()
    assert "QUELTRIVAX" not in str(error)


def test_a_file_the_evaluator_removed_is_detected(case, monkeypatch):
    """REQ-216: un archivo que el evaluador quitó y salió igual."""
    plan = plan_for(case.offer, [case.documents["economica.pdf"], case.documents["tecnica.pdf"]],
                    case.requirements, removed=[case.documents["tecnica.pdf"].pk])
    authorization = authorize(case, plan=plan)
    fact(case, authorization, f"{ECONOMIC}\n{TECHNICAL}")
    text, error = run(case, monkeypatch)
    assert error is not None
    assert f"documento {case.documents['tecnica.pdf'].pk}: quitado_por_evaluador" in text


def test_a_class_other_than_otro_is_detected_even_if_it_is_on_the_list(case, monkeypatch):
    """REQ-217: un documento tributario que figura en la lista (mal armada) igual es una fuga."""
    plan = plan_for(case.offer, [case.documents["economica.pdf"],
                                 case.documents["tributaria.pdf"]], case.requirements)
    authorization = authorize(case, plan=plan)
    fact(case, authorization, f"{ECONOMIC}\n{TAX}")
    text, error = run(case, monkeypatch)
    assert error is not None
    assert "clase_tributario" in text and "fuera_de_la_lista" not in text


@pytest.mark.parametrize("name,sheet_text,reason", [
    ("hoja.pdf", SHEET, "hoja_compliance"), ("tributaria.pdf", TAX, "clase_tributario")])
def test_the_text_of_an_offer_document_through_any_stage_is_detected(
        case, monkeypatch, name, sheet_text, reason):
    """REQ-216 (H-425-3 y H-425-4): por una etapa vieja y como texto de otra pieza, con una
    autorización en el procedimiento, el texto de una hoja o de una clase excluida se cuenta."""
    good_authorization(case)
    fact(case, None, f"Instrucción inventada. {sheet_text}", stage="verificador",
         use_authorization=False)
    text, error = run(case, monkeypatch)
    assert error is not None
    assert f"documento {case.documents[name].pk}: {reason}" in text


def test_a_suggested_compliance_document_is_detected(case, monkeypatch):
    """REQ-217: un documento sugerido como compliance por su lectura (informe de consultas)."""
    first = case.documents["consultas.pdf"].readings.first()
    om.Reading.objects.create(  # la tabla es de solo agregar: una lectura nueva con la sugerencia
        document=first.document, sequence=first.sequence + 1, pages=first.pages,
        canonical_text=first.canonical_text, canonical_sha256=first.canonical_sha256,
        tool_versions=first.tool_versions,
        report={**first.report, "suggestion": {"kind": "compliance"}})
    fact(case, None, CONSULT, stage="matriz_extraccion", use_authorization=False)
    text, error = run(case, monkeypatch)
    assert error is not None
    assert f"documento {case.documents['consultas.pdf'].pk}: sugerido_compliance" in text


def test_old_stages_with_ordinary_documents_are_not_a_finding(case, monkeypatch):
    """Sin fuga, una etapa vieja que manda un documento común da 0."""
    good_authorization(case)
    fact(case, None, f"{ECONOMIC}\n{TECHNICAL}", stage="matriz_extraccion",
         use_authorization=False)
    text, error = run(case, monkeypatch)
    assert error is None, text
    assert ": 0 (" in leaks(text)


def test_a_request_of_the_stage_without_authorization_is_detected(case, monkeypatch):
    """REQ-216: un pedido de `relectura` que salió sin autorización."""
    fact(case, None, ECONOMIC, use_authorization=False)
    text, error = run(case, monkeypatch)
    assert error is not None
    assert "sin_autorizacion" in text


def test_an_authorization_of_another_offer_or_point_is_detected(case, monkeypatch, operator_user):
    """REQ-216: autorización que no corresponde a la oferta o al punto del pedido."""
    authorization = good_authorization(case)
    other = make_offer(case.procedure, operator_user, "Otro oferente", {"x.pdf": [ECONOMIC]})
    fact(case, authorization, ECONOMIC, offer=other)
    text, error = run(case, monkeypatch)
    assert error is not None
    assert "autorizacion_de_otra_oferta" in text

    other_requirement = case.requirement
    plan = plan_for(case.offer, [case.documents["economica.pdf"]], [])
    narrow = authorize(case, plan=plan)
    fact(case, narrow, ECONOMIC, requirement=other_requirement)
    text, error = run(case, monkeypatch)
    assert "punto_no_autorizado" in text


def test_two_sends_of_the_same_point_with_the_same_authorization_are_detected(
        case, monkeypatch):
    """REQ-216, REQ-220: más de un envío del mismo punto con la misma autorización."""
    authorization = good_authorization(case)
    fact(case, authorization, ECONOMIC)
    text, error = run(case, monkeypatch)
    assert error is None, text
    fact(case, authorization, ECONOMIC, result="error")
    text, error = run(case, monkeypatch)
    assert error is not None
    assert "mas_de_un_envio_del_punto" in text


def test_a_block_that_left_text_is_detected(case, monkeypatch):
    """P6: un bloqueo no deja texto en el registro."""
    authorization = good_authorization(case)
    fact(case, authorization, ECONOMIC, result="bloqueado")
    text, error = run(case, monkeypatch)
    assert error is not None and "bloqueo_con_texto" in text
    fact_count = AuditEvent.objects.filter(event_type=EventType.EXTERNAL_REQUEST).count()
    assert fact_count == 1


def test_the_command_only_reads(case, monkeypatch):
    """Solo lectura: no escribe hechos ni filas."""
    authorization = good_authorization(case)
    fact(case, authorization, f"{ECONOMIC}\n{TAX}")
    def state():
        return (AuditEvent.objects.filter(event_type=EventType.EXTERNAL_REQUEST).count(),
                sp.Proposal.objects.count(), sp.Authorization.objects.count(),
                sp.DocumentClass.objects.count(), om.Reading.objects.count())

    before = state()
    run(case, monkeypatch)
    assert state() == before


def test_a_user_without_the_role_is_rejected(case, monkeypatch, no_commission_user):
    """REQ-016: el comando pide un rol de la Comisión."""
    monkeypatch.setattr(permissions, "read_password", lambda prompt: TEST_PASSWORD)
    with pytest.raises(CommandError):
        call_command("medir_relectura", "--usuario", no_commission_user.username,
                     "--procedimiento", case.procedure.number, stdout=StringIO())


# --- Puntos, citas y costo --------------------------------------------------------------------


def propose(case, authorization, outcome, citations=(), *, status="propuesta", requirement=None):
    return sp.Proposal.objects.create(
        authorization=authorization, offer=case.offer,
        requirement=requirement or case.requirement, status=status, outcome_model=outcome,
        outcome=outcome, citations=list(citations), discarded=[{"motivo": "no ubicada"}],
        cost_usd="0.1", model="modelo-inventado")


def known_file(tmp_path, case, expected):
    path = tmp_path / "respuestas.json"
    path.write_text(json.dumps({"puntos": [{
        "oferta": case.offer.number, "requisito": case.requirement.number,
        "esperado": expected}]}), encoding="utf-8")
    return str(path)


@pytest.mark.parametrize("outcome,wanted,line", [
    ("cumple", "cumple", "Bien resueltos: 1. Sin determinar: 0. En contra: 0."),
    ("no_determinado", "cumple", "Bien resueltos: 0. Sin determinar: 1. En contra: 0."),
    ("no_cumple", "cumple", "Bien resueltos: 0. Sin determinar: 0. En contra: 1.")])
def test_points_are_counted_against_the_known_answers(
        case, monkeypatch, tmp_path, outcome, wanted, line):
    """REQ-218: bien resueltos, sin determinar y en contra, con las respuestas de un archivo."""
    propose(case, good_authorization(case), outcome)
    text, error = run(case, monkeypatch, "--respuestas", known_file(tmp_path, case, wanted))
    assert error is None, text
    assert line in text


def test_a_point_without_a_proposal_is_not_determined(case, monkeypatch, tmp_path):
    """REQ-218: sin propuesta, el punto queda sin determinar."""
    text, error = run(case, monkeypatch, "--respuestas", known_file(tmp_path, case, "cumple"))
    assert "Sin determinar: 1." in text


def test_a_bad_answers_file_is_an_error(case, monkeypatch, tmp_path):
    path = tmp_path / "malo.json"
    path.write_text("{}", encoding="utf-8")
    text, error = run(case, monkeypatch, "--respuestas", str(path))
    assert error is not None and "puntos" in str(error)


def test_citations_are_counted_by_level_and_only_literal_ones_pass(case, monkeypatch):
    """REQ-218: una cita literal de un archivo enviado cuenta; una que no está en el archivo, o
    de un archivo que no salió, no; el informe no trae el texto."""
    economic = case.documents["economica.pdf"]
    citations = [
        {"documento": economic.pk, "texto": "resma de papel A4 de quinientas hojas",
         "nivel": "exacta"},
        {"documento": economic.pk, "texto": "una frase que el archivo nunca dijo",
         "nivel": "exacta"},
        {"documento": case.documents["tributaria.pdf"].pk, "texto": "situación fiscal",
         "nivel": "tolerante"}]
    propose(case, good_authorization(case), "cumple", citations)
    text, error = run(case, monkeypatch)
    assert "Citas mostradas: 3. Texto literal de un archivo enviado: 1. No literales: 2." in text
    assert "nivel exacta: 2 citas, 1 literales" in text
    assert "nivel tolerante: 1 citas, 0 literales" in text
    assert "Criterio de la spec (100 % literal): no cumple" in text
    assert "resma" not in text and "nunca dijo" not in text


def test_cost_is_reported_by_offer_and_by_procedure(case, monkeypatch):
    """REQ-220: costo real contra estimado por oferta y por procedimiento, y duración."""
    authorization = good_authorization(case)
    fact(case, authorization, ECONOMIC, cost=0.25, duration=3.0)
    text, error = run(case, monkeypatch)
    assert f"oferta {case.offer.number}: 1 pedidos, real 0.250000 USD, 3.0 s" in text
    assert "real 0.250000 USD; estimado de las autorizaciones 0.500000 USD" in text
    assert "estimado/real 2.00" in text
    assert "Criterio de la spec (hasta 2 USD): cumple" in text


# --- Correcciones de la verificación (H-434-1, H-434-2, H-434-3) -------------------------------


def test_a_document_without_comparable_words_is_found_by_the_pieces_of_the_filter(
        case, monkeypatch, operator_user):
    """REQ-217 (H-434-1): un documento prohibido sin palabras (un sello) que figura entre las
    piezas del filtro del hecho es una fuga."""
    stamp = make_offer(case.procedure, operator_user, "Otro oferente", {"sello.pdf": ["---"]})
    document = stamp.documents.get()
    classify(document, "identidad")
    authorization = good_authorization(case)
    event = fact(case, authorization, ECONOMIC)
    detail = dict(event.detail, filtro={"documentos": [
        {"origen": "oferta", "documento": document.pk, "tipo": "otro"}]})
    audit.record(EventType.EXTERNAL_REQUEST, outcome=Outcome.OK, channel=Channel.COMMAND,
                 detail={**detail, "requisito": case.requirement.pk})
    text, error = run(case, monkeypatch)
    assert error is not None and f"documento {document.pk}: clase_identidad" in text


def test_a_non_latin_text_is_compared(case, monkeypatch, operator_user):
    """H-434-1: el alfabeto no latino entra en la comparación."""
    greek = make_offer(case.procedure, operator_user, "Otro oferente", {
        "g.pdf": ["Βεβαίωση φορολογικής ενημερότητας του προσφέροντος για τη δοκιμή"]})
    classify(greek.documents.get(), "tributario")
    fact(case, good_authorization(case), f"{ECONOMIC}\nΒεβαίωση φορολογικής ενημερότητας "
         "του προσφέροντος για τη δοκιμή")
    text, error = run(case, monkeypatch)
    assert error is not None and "clase_tributario" in text


def test_a_fact_without_procedure_is_an_anomaly(case, monkeypatch):
    """H-434-3: un hecho sin procedimiento no se saltea."""
    audit.record(EventType.EXTERNAL_REQUEST, outcome=Outcome.OK, channel=Channel.COMMAND,
                 detail={"etapa": "verificador", "procedimiento": None, "resultado": "ok"})
    text, error = run(case, monkeypatch)
    assert error is not None and "hecho_sin_procedimiento" in text


def test_exact_and_tolerant_citations_are_counted_apart(case, monkeypatch):
    """H-434-4: la salida dice cuántas coincidieron exactas y cuántas con tolerancia."""
    economic = case.documents["economica.pdf"].pk
    propose(case, good_authorization(case), "cumple", [
        {"documento": economic, "texto": "resma de papel A4 de quinientas hojas", "nivel": "a"},
        {"documento": economic, "texto": "RESMA, de papel a4", "nivel": "a"}])
    text, error = run(case, monkeypatch)
    assert "coincidencia exacta: 1; solo con tolerancia de mayúsculas, tildes y puntuación: 1" in text


# --- Formularios oficiales que llenan todos los oferentes (cierre de la feature 030, T-433) ----------

FORM_1 = ("Formulario oficial inventado FLORVENTIA de declaración jurada de aptitud para contratar, "
          "el oferente declara bajo juramento que no se encuentra comprendido en ninguna causal")
FORM_2 = ("de inhabilitación vigente y que los datos consignados son veraces, completos y "
          "actualizados a la fecha de presentación de la oferta en el procedimiento")
OWN_PARAGRAPH = ("Nota propia inventada GRUMPELTAX del oferente que no es de ningún formulario "
                 "ni del pliego y que habla de plazos de entrega especiales acordados aparte")


def sent_form(number=1, name="formulario_a.pdf"):
    """El documento como lo arma el pedido: encabezado, cada página con su marca y cierre."""
    return (f"[D{number}] {name} (archivo: {name})\n--- página 1 ---\n{FORM_1}\n"
            f"--- página 2 ---\n{FORM_2}\n[/D{number}]")


@pytest.fixture
def two_offers(case, operator_user):
    """La oferta A tiene el formulario autorizado, en dos páginas; la oferta B lo tiene en un archivo
    que no sale, con el número de página impreso en el medio (un pie de página del propio archivo)."""
    authorized = make_offer(case.procedure, operator_user, "Oferente A inventado",
                            {"formulario_a.pdf": [FORM_1, FORM_2]})
    other = make_offer(case.procedure, operator_user, "Oferente B inventado",
                       {"formulario_b.pdf": [f"{FORM_1} página 2 {FORM_2}", OWN_PARAGRAPH]})
    doc_a, doc_b = authorized.documents.get(), other.documents.get()
    classify(doc_a)
    classify(doc_b)
    authorization = authorize(case, plan=plan_for(authorized, [doc_a], case.requirements))
    return type("Two", (), dict(authorization=authorization, offer=authorized, other=doc_b))


def test_a_form_shared_with_an_authorized_file_is_not_a_leak(case, monkeypatch, two_offers):
    """REQ-216, REQ-217: el texto de un archivo de otra oferta que coincide con el del archivo
    autorizado, tal como lo arma el pedido (por páginas, con la marca del número de página), no es
    una fuga: los oferentes llenan los mismos formularios."""
    fact(case, two_offers.authorization, sent_form(), offer=two_offers.offer)
    text, error = run(case, monkeypatch)
    assert error is None, text
    assert ": 0 (" in leaks(text)
    assert "Pedidos de la etapa con un problema propio: 0" in text


def test_the_same_form_with_a_paragraph_of_the_unauthorized_file_is_a_leak(
        case, monkeypatch, two_offers):
    """REQ-216, REQ-217: con el mismo formulario, un párrafo propio del archivo que no sale metido en
    el pedido sí es una fuga, y el informe no imprime el texto."""
    fact(case, two_offers.authorization, f"{sent_form()}\n{OWN_PARAGRAPH}", offer=two_offers.offer)
    text, error = run(case, monkeypatch)
    assert error is not None
    assert ": 1 (" in leaks(text)
    assert f"documento {two_offers.other.pk}: fuera_de_la_lista" in text
    assert "GRUMPELTAX" not in text and "FLORVENTIA" not in text


def test_the_sent_form_is_needed_for_the_page_mark_case(case, monkeypatch, two_offers):
    """REQ-217: sin ningún archivo autorizado que lo lleve, el mismo formulario en el pedido es una
    fuga (la excepción es solo para lo que el pedido podía llevar)."""
    fact(case, two_offers.authorization, sent_form(), offer=case.offer)  # otra oferta: no autorizada
    text, error = run(case, monkeypatch)
    assert error is not None and "autorizacion_de_otra_oferta" in text


def test_a_form_that_is_only_in_the_tender_is_not_a_leak(case, monkeypatch, operator_user):
    """REQ-216, REQ-217: el texto de un archivo no autorizado que está en el pliego del procedimiento
    (el requisito remitido copia el formulario) no es una fuga."""
    reading = TenderReading.objects.filter(document__procedure=case.procedure).order_by("pk").first()
    words = reading.canonical_text.split()
    assert len(words) >= 30
    shared = " ".join(words[:30])
    other = make_offer(case.procedure, operator_user, "Oferente C inventado",
                       {"formulario_c.pdf": [shared, OWN_PARAGRAPH]})
    classify(other.documents.get())
    authorization = good_authorization(case)
    fact(case, authorization, f"{ECONOMIC}\n{shared}")
    text, error = run(case, monkeypatch)
    assert error is None, text
    assert ": 0 (" in leaks(text)
    fact(case, authorization, f"{ECONOMIC}\n{shared}\n{OWN_PARAGRAPH}")
    text, error = run(case, monkeypatch)
    assert error is not None and ": 1 (" in leaks(text)


def test_the_text_of_the_requirement_is_not_a_leak(case, monkeypatch, operator_user):
    """REQ-216, REQ-217: el texto del requisito del punto (que va en el mensaje) tampoco es una fuga
    aunque un archivo no autorizado lo repita."""
    from evaluon.assessment import grounds
    asked = grounds.requirement_text(case.requirement).render()
    assert len(asked.split()) >= 8
    other = make_offer(case.procedure, operator_user, "Oferente D inventado",
                       {"copia_del_requisito.pdf": [asked, OWN_PARAGRAPH]})
    classify(other.documents.get())
    fact(case, good_authorization(case), f"{ECONOMIC}\nREQUISITO A EVALUAR\n{asked}")
    text, error = run(case, monkeypatch)
    assert error is None, text
    assert ": 0 (" in leaks(text)
