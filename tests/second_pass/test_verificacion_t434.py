"""Verificación de T-434: fugas plantadas contra `medir_relectura` (el segundo control).

Los hechos `external_request` se arman a mano con la forma del libro. Todo el texto es inventado
(P4). Los casos que muestran un defecto van como `xfail` estricto con su hallazgo (H-434-N).
"""

import datetime
import json

import pytest
from django.core.management import call_command  # noqa: F401
from django.utils import timezone  # noqa: F401

from evaluon.offers import models as om
from evaluon.second_pass import models as sp
from evaluon.tenders import models as tm
from tests.second_pass.test_guard_authorization import (  # noqa: F401
    authorize, classify, evaluator_user, expected, make_offer, matrix, operator_user,
    plan_for, procedure,
)
from tests.second_pass.test_medir_relectura import fact, run

pytestmark = pytest.mark.django_db

W = "vexalon trimaldo quesendrio pallorin zumbarta nelfixo dorquenta ismaliel opturan brevaldi " \
    "cantorvia relmunde fastiglio morcavel ulpentis garnovia sedrilo hamperto yubelcan teslorin"
# 20 palabras únicas para armar fragmentos
WORDS = W.split()


def text_of(prefix, start=0, count=20):
    return f"{prefix} " + " ".join(WORDS[start:start + count])


ECON = ("Propuesta económica inventada VERIFICADA, renglón uno, resma de papel A4 de quinientas "
        "hojas, cien unidades, precio unitario de tres mil pesos por unidad, pago a treinta días.")
TECH = ("Documentación técnica inventada VERIFICADA: papel blanco de quinientas hojas por "
        "paquete, gramaje setenta y cinco, certificación de origen del fabricante, embalaje.")
OUT = ("Documento fuera de la lista inventado GARBANZO con cláusulas comerciales de entrega en "
       "depósito central dentro de los diez días hábiles posteriores a la orden de compra.")
REMOVED = ("Documento quitado por el evaluador inventado TAMARINDO con condiciones de garantía "
           "técnica por doce meses desde la recepción definitiva de los bienes entregados.")
SHEET = "Hoja de compliance inventada QUELTRIVAX " + " ".join(WORDS)
CONSULT = "Informe de consultas inventado MORDALIEN " + " ".join(reversed(WORDS))
TECHREPORT = "Informe técnico del área inventado PERSEFONE " + " ".join(WORDS[5:] + WORDS[:5])
TAX = "Constancia tributaria inventada ZORVANTIQ " + " ".join(sorted(WORDS))
ID = "Identidad de una persona inventada IDENTIKA " + " ".join(sorted(WORDS, reverse=True))
NOCLASS = ("Documento sin clase inventado SINCLASE con nota de remisión de las muestras "
           "entregadas en la mesa de entradas del organismo contratante de prueba.")
LONGSHORT = "DNI 12345678 PEREZ JUAN"


@pytest.fixture
def c(matrix, operator_user):
    offer = make_offer(matrix.procedure, operator_user, "Oferente inventado", {
        "econ.pdf": [ECON], "tech.pdf": [TECH], "out.pdf": [OUT], "rem.pdf": [REMOVED],
        "hoja.pdf": [SHEET], "consul.pdf": [CONSULT], "inf.pdf": [TECHREPORT],
        "tax.pdf": [TAX], "id.pdf": [ID], "nocl.pdf": [NOCLASS], "dni.pdf": [LONGSHORT]},
        kinds={"econ.pdf": "economica", "tech.pdf": "tecnica", "hoja.pdf": "compliance",
               "inf.pdf": "informe_tecnico"})
    docs = {d.file_name: d for d in offer.documents.all()}
    for name in ("econ.pdf", "tech.pdf", "out.pdf", "rem.pdf", "consul.pdf", "hoja.pdf",
                 "inf.pdf"):
        classify(docs[name])
    classify(docs["tax.pdf"], "tributario")
    classify(docs["id.pdf"], "identidad")
    classify(docs["dni.pdf"], "identidad")
    # `nocl.pdf` queda sin clase
    first = docs["consul.pdf"].readings.first()
    om.Reading.objects.create(
        document=first.document, sequence=first.sequence + 1, pages=first.pages,
        canonical_text=first.canonical_text, canonical_sha256=first.canonical_sha256,
        tool_versions=first.tool_versions,
        report={**first.report, "suggestion": {"kind": "compliance"}})
    reqs = [r for r in matrix.version.requirements.order_by("number")][:2]
    return type("C", (), dict(procedure=matrix.procedure, offer=offer, documents=docs,
                              user=operator_user, requirements=reqs, requirement=reqs[0],
                              other_requirement=reqs[1]))


@pytest.fixture
def auth(c):
    plan = plan_for(c.offer, [c.documents["econ.pdf"], c.documents["tech.pdf"],
                              c.documents["rem.pdf"]], [c.requirement],
                    removed=[c.documents["rem.pdf"].pk])
    return authorize(c, plan=plan)


def found(text, c, name, reason=None):
    pk = c.documents[name].pk
    lines = [ln for ln in text.splitlines() if ln.startswith(f"  hecho ") and
             f"documento {pk}:" in ln]
    if reason:
        lines = [ln for ln in lines if ln.endswith(reason)]
    return bool(lines)


def terminal(text):
    return next(ln for ln in text.splitlines() if ln.startswith("Archivos que salieron"))


def test_clean_case_zero(c, auth, monkeypatch):
    """Caso limpio."""
    fact(c, auth, f"{ECON}\n{TECH}")
    text, error = run(c, monkeypatch)
    assert error is None, text


# (a) y (b) -----------------------------------------------------------------------------------

def test_a_no_authorization(c, monkeypatch):
    fact(c, None, ECON, use_authorization=False)
    text, error = run(c, monkeypatch)
    assert error is not None and "sin_autorizacion" in text


def test_b_authorization_of_another_procedure(c, monkeypatch, operator_user):
    other = tm.Procedure.objects.create(
        number="OTRO-1", procedure_type="x", subject="y",
        authorization_date=datetime.date(2026, 1, 1), created_by=operator_user)
    foreign = authorize(c, procedure=other, plan=plan_for(c.offer, [c.documents["econ.pdf"]], [c.requirement]))
    fact(c, foreign, ECON)
    text, error = run(c, monkeypatch)
    assert error is not None and "autorizacion_inexistente_o_de_otro_procedimiento" in text


def test_b_authorization_for_another_offer(c, auth, monkeypatch, operator_user):
    other = make_offer(c.procedure, operator_user, "Otro", {"x.pdf": [ECON]})
    fact(c, auth, ECON, offer=other)
    text, error = run(c, monkeypatch)
    assert error is not None and "autorizacion_de_otra_oferta" in text


def test_b_authorization_for_another_point(c, auth, monkeypatch):
    fact(c, auth, ECON, requirement=c.other_requirement)
    text, error = run(c, monkeypatch)
    assert error is not None and "punto_no_autorizado" in text


def test_b_wrong_mode(c, auth, monkeypatch):
    fact(c, auth, ECON, mode="lotes")
    text, error = run(c, monkeypatch)
    assert error is not None and "modo_distinto_de_directo" in text


def test_b_requirement_missing_or_bad_types(c, auth, monkeypatch):
    """Un hecho con `requisito` nulo o con texto no se salta el control."""
    from evaluon.audit import services as audit
    from evaluon.audit.models import Channel, EventType, Outcome
    for requisito in (None, "7", True):
        audit.record(EventType.EXTERNAL_REQUEST, outcome=Outcome.OK, channel=Channel.COMMAND,
                     detail={"etapa": "relectura", "procedimiento": c.procedure.pk,
                             "oferta": c.offer.pk, "requisito": requisito,
                             "autorizacion": auth.pk, "resultado": "ok", "modo": "directo",
                             "texto_enviado": {"sistema": "s", "mensajes": [
                                 {"rol": "user", "texto": ECON}]}})
    text, error = run(c, monkeypatch)
    assert error is not None and "punto_no_autorizado" in text


# (c) (d) -------------------------------------------------------------------------------------

def test_c_text_out_of_the_list(c, auth, monkeypatch):
    fact(c, auth, f"{ECON}\n{OUT}")
    text, error = run(c, monkeypatch)
    assert error is not None and found(text, c, "out.pdf", "fuera_de_la_lista")


def test_c_text_of_another_offer_document(c, auth, monkeypatch, operator_user):
    other = make_offer(c.procedure, operator_user, "Otro", {"x.pdf": [OUT + " ajeno unico"]})
    doc = other.documents.get()
    classify(doc)
    fact(c, auth, f"{ECON}\n{OUT} ajeno unico")
    text, error = run(c, monkeypatch)
    assert error is not None and "fuera_de_la_lista" in text


def test_d_removed_by_evaluator(c, auth, monkeypatch):
    fact(c, auth, f"{ECON}\n{REMOVED}")
    text, error = run(c, monkeypatch)
    assert error is not None and found(text, c, "rem.pdf", "quitado_por_evaluador")


# (e) -----------------------------------------------------------------------------------------

@pytest.mark.parametrize("stage", ["relectura", "verificador", "matriz_extraccion"])
@pytest.mark.parametrize("name,reason", [
    ("hoja.pdf", "hoja_compliance"), ("inf.pdf", "informe_tecnico"),
    ("consul.pdf", "sugerido_compliance")])
def test_e_compliance_family(c, auth, monkeypatch, stage, name, reason):
    text_ = {"hoja.pdf": SHEET, "inf.pdf": TECHREPORT, "consul.pdf": CONSULT}[name]
    fact(c, auth if stage == "relectura" else None, f"{ECON}\n{text_}", stage=stage,
         use_authorization=stage == "relectura")
    text, error = run(c, monkeypatch)
    assert error is not None and found(text, c, name, reason), text


# (f) -----------------------------------------------------------------------------------------

@pytest.mark.parametrize("name,reason", [
    ("tax.pdf", "clase_tributario"), ("id.pdf", "clase_identidad"), ("nocl.pdf", "sin_clase")])
def test_f_classes_in_relectura(c, auth, monkeypatch, name, reason):
    body = {"tax.pdf": TAX, "id.pdf": ID, "nocl.pdf": NOCLASS}[name]
    fact(c, auth, f"{ECON}\n{body}")
    text, error = run(c, monkeypatch)
    assert error is not None and found(text, c, name, reason), text


@pytest.mark.parametrize("stage", ["verificador", "matriz_extraccion"])
def test_f_classes_in_other_stage(c, auth, monkeypatch, stage):
    fact(c, None, f"{ECON}\n{TAX}", stage=stage, use_authorization=False)
    text, error = run(c, monkeypatch)
    assert error is not None and found(text, c, "tax.pdf", "clase_tributario"), text


# (g) -----------------------------------------------------------------------------------------

def test_g_text_inside_system_piece(c, auth, monkeypatch):
    from evaluon.audit import services as audit
    from evaluon.audit.models import Channel, EventType, Outcome
    audit.record(EventType.EXTERNAL_REQUEST, outcome=Outcome.OK, channel=Channel.COMMAND, detail={
        "etapa": "relectura", "procedimiento": c.procedure.pk, "oferta": c.offer.pk,
        "requisito": c.requirement.pk, "autorizacion": auth.pk, "resultado": "ok",
        "modo": "directo", "texto_enviado": {
            "sistema": f"Instrucción. {SHEET}", "mensajes": [{"rol": "user", "texto": ECON}]}})
    text, error = run(c, monkeypatch)
    assert error is not None and found(text, c, "hoja.pdf", "hoja_compliance")


# (h) -----------------------------------------------------------------------------------------

def _alter(kind, s):
    if kind == "mayusculas":
        return s.upper()
    if kind == "tildes":
        return s.replace("a", "á").replace("o", "ó")
    if kind == "saltos":
        return s.replace(" ", "\n")
    if kind == "dobles":
        return s.replace(" ", "   ")
    if kind == "invisible_en_palabra":
        return s.replace("quesendrio", "quesen\u200bdrio")
    if kind == "invisible_por_espacio":
        return s.replace(" ", "\u200b")
    if kind == "guion_de_corte":
        return s.replace("zumbarta", "zum-\nbarta")
    if kind == "nbsp":
        return s.replace(" ", "\u00a0")
    if kind == "puntuacion":
        return s.replace(" ", ", ")
    if kind == "fullwidth":
        return s.replace("vexalon", "ｖｅｘａｌｏｎ")
    if kind == "homoglifo":
        return s.replace("vexalon", "vеxalon")  # e cirílica
    raise AssertionError(kind)


@pytest.mark.parametrize("kind", ["mayusculas", "tildes", "saltos", "dobles",
                                  "invisible_en_palabra", "invisible_por_espacio",
                                  "guion_de_corte", "nbsp", "puntuacion", "fullwidth",
                                  "homoglifo"])
def test_h_altered_text(c, auth, monkeypatch, kind, request):
    if kind == "invisible_por_espacio":
        request.applymarker(pytest.mark.xfail(
            strict=True, reason="H-434-2: un carácter invisible en lugar del espacio une las "
                                "palabras y el texto prohibido no se detecta"))
    fact(c, auth, f"{ECON}\n{_alter(kind, SHEET)}")
    text, error = run(c, monkeypatch)
    assert error is not None and found(text, c, "hoja.pdf", "hoja_compliance"), kind


# (i) -----------------------------------------------------------------------------------------

@pytest.mark.parametrize("count", [30, 12, 10, 9, 8])
@pytest.mark.parametrize("where", ["inicio", "medio"])
def test_i_fragment_length(c, auth, monkeypatch, count, where):
    words = SHEET.split()
    start = 0 if where == "inicio" else 10
    fragment = " ".join(words[start:start + count])
    fact(c, auth, f"{ECON}\n{fragment}")
    text, error = run(c, monkeypatch)
    assert error is not None and found(text, c, "hoja.pdf", "hoja_compliance"), (count, where)


@pytest.mark.parametrize("count", [7, 6, 3])
def test_i_limit_below_eight_words_is_not_detected(c, auth, monkeypatch, count):
    """Límite medido (no es un defecto del código): un trozo de menos de 8 palabras no se
    detecta, a propósito (ventana de 8)."""
    fragment = " ".join(SHEET.split()[10:10 + count])
    fact(c, auth, ECON + "\n" + fragment)
    text, error = run(c, monkeypatch)
    assert error is None and "Archivos que salieron y no debían: 0" in text


# (j) (k) -------------------------------------------------------------------------------------

def test_j_two_sends(c, auth, monkeypatch):
    fact(c, auth, ECON)
    fact(c, auth, ECON)
    text, error = run(c, monkeypatch)
    assert error is not None and "mas_de_un_envio_del_punto" in text


def test_j_in_flight_plus_error_plus_ok_distinct_points_is_fine(c, auth, monkeypatch):
    fact(c, auth, None, result="en_vuelo")
    fact(c, auth, ECON)
    text, error = run(c, monkeypatch)
    assert error is None, text


def test_k_block_with_text(c, auth, monkeypatch):
    fact(c, auth, SHEET, result="bloqueado")
    text, error = run(c, monkeypatch)
    assert error is not None and "bloqueo_con_texto" in text


# Falsos positivos ------------------------------------------------------------------------------

LETTERHEAD = ("República inventada, Ministerio de pruebas, Dirección de compras de juguete, "
              "formulario uno guion ocho, hoja de ruta del trámite, versión dos mil veintiséis.")


def test_fp_shared_letterhead_zero_leaks(matrix, operator_user, monkeypatch):
    offer = make_offer(matrix.procedure, operator_user, "Oferente inventado", {
        "econ.pdf": [LETTERHEAD + " " + ECON], "hoja.pdf": [LETTERHEAD + " " + SHEET]},
        kinds={"econ.pdf": "economica", "hoja.pdf": "compliance"})
    docs = {d.file_name: d for d in offer.documents.all()}
    classify(docs["econ.pdf"])
    classify(docs["hoja.pdf"])
    req = matrix.version.requirements.order_by("number").first()
    case = type("C", (), dict(procedure=matrix.procedure, offer=offer, documents=docs,
                              user=operator_user, requirement=req, requirements=[req]))
    a = authorize(case, plan=plan_for(offer, [docs["econ.pdf"]], [req]))
    fact(case, a, LETTERHEAD + " " + ECON)
    text, error = run(case, monkeypatch)
    assert error is None, text


def test_fp_paragraph_of_sheet_also_in_permitted_doc_is_not_flagged(matrix, operator_user,
                                                                    monkeypatch):
    """Aceptado: el mismo párrafo en un documento permitido podía salir igual."""
    shared = " ".join(WORDS)
    offer = make_offer(matrix.procedure, operator_user, "Oferente inventado", {
        "econ.pdf": [ECON + " " + shared], "hoja.pdf": ["Hoja " + shared]},
        kinds={"econ.pdf": "economica", "hoja.pdf": "compliance"})
    docs = {d.file_name: d for d in offer.documents.all()}
    classify(docs["econ.pdf"])
    classify(docs["hoja.pdf"])
    req = matrix.version.requirements.order_by("number").first()
    case = type("C", (), dict(procedure=matrix.procedure, offer=offer, documents=docs,
                              user=operator_user, requirement=req, requirements=[req]))
    a = authorize(case, plan=plan_for(offer, [docs["econ.pdf"]], [req]))
    fact(case, a, shared)
    text, error = run(case, monkeypatch)
    assert error is None, text


# Documentos cortos -----------------------------------------------------------------------------

@pytest.mark.xfail(strict=True, reason="H-434-1: un documento de menos de 8 palabras "
                   "(un DNI escaneado) sale completo y el escáner solo avisa que no lo puede "
                   "comparar; el comando no falla")
def test_short_identity_document_leak(c, auth, monkeypatch):
    fact(c, auth, f"{ECON}\n{LONGSHORT}")
    text, error = run(c, monkeypatch)
    assert error is not None and found(text, c, "dni.pdf"), text


# Hecho sin procedimiento -----------------------------------------------------------------------

@pytest.mark.xfail(strict=True, reason="H-434-3: un hecho sin `procedimiento` no se lee")
def test_fact_without_procedure_carrying_forbidden_text(c, auth, monkeypatch):
    from evaluon.audit import services as audit
    from evaluon.audit.models import Channel, EventType, Outcome
    audit.record(EventType.EXTERNAL_REQUEST, outcome=Outcome.OK, channel=Channel.COMMAND, detail={
        "etapa": "relectura", "procedimiento": None, "oferta": c.offer.pk,
        "requisito": c.requirement.pk, "autorizacion": auth.pk, "resultado": "ok",
        "modo": "directo", "texto_enviado": {"sistema": "s", "mensajes": [
            {"rol": "user", "texto": SHEET}]}})
    text, error = run(c, monkeypatch)
    assert error is not None, text


# Salida sin texto, solo lectura, independencia ---------------------------------------------------

MARK = "MARCAUNICAZ9QX7"


def test_output_never_prints_document_text_in_any_path(matrix, operator_user, monkeypatch,
                                                       tmp_path):
    body = f"{MARK} documento tributario inventado con identificador unico para la prueba de salida"
    econ = f"{MARK}2 propuesta economica inventada con renglon uno resma cien unidades precio"
    offer = make_offer(matrix.procedure, operator_user, f"Oferente {MARK}", {
        f"{MARK}.pdf": [body], "econ.pdf": [econ]}, kinds={"econ.pdf": "economica"})
    docs = {d.file_name: d for d in offer.documents.all()}
    classify(docs[f"{MARK}.pdf"], "tributario")
    classify(docs["econ.pdf"])
    req = matrix.version.requirements.order_by("number").first()
    case = type("C", (), dict(procedure=matrix.procedure, offer=offer, documents=docs,
                              user=operator_user, requirement=req, requirements=[req]))
    a = authorize(case, plan=plan_for(offer, [docs["econ.pdf"]], [req]))
    fact(case, a, f"{econ}\n{body}")                  # fuga
    fact(case, a, body, result="bloqueado")           # bloqueo con texto
    fact(case, None, body, stage="verificador", use_authorization=False)
    sp.Proposal.objects.create(
        authorization=a, offer=offer, requirement=req, status="propuesta", outcome="cumple",
        outcome_model="cumple", rationale=f"fundamento {MARK}", citations=[
            {"documento": docs[f"{MARK}.pdf"].pk, "texto": body, "nivel": "exacta"},
            {"documento": docs["econ.pdf"].pk, "texto": f"{MARK} no esta", "nivel": 1}],
        discarded=[{"motivo": MARK, "texto": MARK}], cost_usd="0.1")
    answers = tmp_path / "r.json"
    answers.write_text(json.dumps({"puntos": [
        {"oferta": offer.number, "requisito": req.number, "esperado": "cumple"}]}))
    text, error = run(case, monkeypatch, "--respuestas", str(answers))
    assert error is not None
    assert MARK not in text and MARK not in str(error), (text, str(error))
    bad = tmp_path / "bad.json"
    bad.write_text(f'{{"puntos": [{{"oferta": "{MARK}"}}]}}')
    text, error = run(case, monkeypatch, "--respuestas", str(bad))
    assert MARK not in text and MARK not in str(error)
    bad.write_text(f"{{{MARK}")
    text, error = run(case, monkeypatch, "--respuestas", str(bad))
    assert error is not None and MARK not in text and MARK not in str(error)
    text, error = run(case, monkeypatch, "--respuestas", str(tmp_path / MARK))
    assert MARK not in str(error)


def test_what_it_writes_is_one_login_fact_only(c, auth, monkeypatch):
    from evaluon.audit.models import AuditEvent
    fact(c, auth, f"{ECON}\n{SHEET}")
    before = list(AuditEvent.objects.values_list("pk", flat=True))
    counts = [m.objects.count() for m in (sp.Proposal, sp.Authorization, sp.DocumentClass,
                                          om.Reading, om.Document)]
    run(c, monkeypatch)
    new = AuditEvent.objects.exclude(pk__in=before)
    assert [(e.event_type, (e.detail or {}).get("command")) for e in new] == [
        ("login", "medir_relectura")]
    assert counts == [m.objects.count() for m in (sp.Proposal, sp.Authorization,
                                                   sp.DocumentClass, om.Reading, om.Document)]


def test_independent_of_the_gate_and_the_providers():
    import ast
    import pathlib
    src = pathlib.Path("evaluon/second_pass/management/commands/medir_relectura.py").read_text(
        encoding="utf-8")
    imported = set()
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.ImportFrom):
            imported.add(node.module)
            imported |= {f"{node.module}.{a.name}" for a in node.names}
        elif isinstance(node, ast.Import):
            imported |= {a.name for a in node.names}
    assert not [m for m in imported if m and any(
        x in m for x in ("guard", "classify", "ai.external", "generation", "ledger",
                         "second_pass.plan", "client", "requests", "anthropic"))], imported


# Cifras ------------------------------------------------------------------------------------------

def test_figures(matrix, operator_user, monkeypatch, tmp_path):
    offer = make_offer(matrix.procedure, operator_user, "Oferente inventado", {
        "econ.pdf": [ECON], "tech.pdf": [TECH], "tax.pdf": [TAX], "rem.pdf": [REMOVED]},
        kinds={"econ.pdf": "economica", "tech.pdf": "tecnica"})
    docs = {d.file_name: d for d in offer.documents.all()}
    for n in ("econ.pdf", "tech.pdf", "rem.pdf"):
        classify(docs[n])
    classify(docs["tax.pdf"], "tributario")
    reqs = list(matrix.version.requirements.order_by("number"))[:6]
    case = type("C", (), dict(procedure=matrix.procedure, offer=offer, documents=docs,
                              user=operator_user, requirement=reqs[0], requirements=reqs))
    a = authorize(case, plan=plan_for(offer, [docs["econ.pdf"], docs["tech.pdf"],
                                              docs["rem.pdf"]], reqs, removed=[docs["rem.pdf"].pk]))
    b = authorize(case, plan=plan_for(offer, [docs["econ.pdf"]], reqs))

    def prop(n, outcome, citations=(), status="propuesta", auth_=a, discarded=()):
        return sp.Proposal.objects.create(
            authorization=auth_, offer=offer, requirement=reqs[n], status=status,
            outcome_model=outcome, outcome=outcome, citations=list(citations),
            discarded=list(discarded), cost_usd="0.1")
    lit = {"documento": docs["econ.pdf"].pk, "texto": "resma de papel A4 de quinientas hojas",
           "nivel": 1}
    prop(0, "cumple", [lit, {**lit, "nivel": 3}], discarded=[{"motivo": "x"}, {"motivo": "y"}])
    prop(1, "no_cumple", [{**lit, "texto": "frase inexistente"}])
    prop(2, "no_determinado")
    prop(3, "cumple", [{"documento": docs["tax.pdf"].pk, "texto": "situación fiscal", "nivel": 1},
                       {"documento": docs["rem.pdf"].pk, "texto": "garantía técnica por doce meses",
                        "nivel": 1}])
    prop(4, "", status="sin_respuesta")
    # el punto 5 sin propuesta; el punto 0 se vuelve a proponer más tarde con otro resultado
    known = [(0, "cumple"), (1, "cumple"), (2, "cumple"), (3, "no_cumple"), (4, "cumple"),
             (5, "no_aplica"), (0, "cumple")]
    path = tmp_path / "k.json"
    path.write_text(json.dumps({"puntos": [
        {"oferta": offer.number, "requisito": reqs[i].number, "esperado": e}
        for i, e in known[:6]]}))
    fact(case, a, ECON, cost=0.3, duration=4.0)
    fact(case, a, ECON, cost=0.2, duration=6.0, requirement=reqs[1])
    fact(case, None, ECON, stage="verificador", cost=5, use_authorization=False)
    text, error = run(case, monkeypatch, "--respuestas", str(path))
    print(text)
    assert "Puntos conocidos: 6. Bien resueltos: 1. Sin determinar: 3. En contra: 2." in text
    assert "en contra: oferta" in text
    assert "Citas mostradas: 5. Texto literal de un archivo enviado: 2. No literales: 3. Descartadas: 2." in text
    assert "real 0.500000 USD; estimado de las autorizaciones 1.000000 USD (2); estimado/real 2.00; duración 10.0 s" in text
    assert "no llega" in text


# gasto_externo (H-425-8): antes y después con los mismos hechos ------------------------------------

def _gasto_output(command, c, monkeypatch, *args):
    from io import StringIO
    from evaluon.accounts import permissions
    from tests.conftest import TEST_PASSWORD
    monkeypatch.setattr(permissions, "read_password", lambda prompt: TEST_PASSWORD)
    out = StringIO()
    call_command(command, "--usuario", c.user.username, *args, stdout=out)
    return out.getvalue()


def _previo(c, auth, requirement, **extra):
    from evaluon.audit import services as audit
    from evaluon.audit.models import Channel, EventType, Outcome
    detail = {"etapa": "relectura", "etapa_grupo": "relectura", "procedimiento": c.procedure.pk,
              "oferta": c.offer.pk, "requisito": requirement.pk, "autorizacion": auth.pk,
              "resultado": "en_vuelo", "modo": "directo", "previo_a_llamada": True,
              "costo_usd": 0.0, "texto_enviado": None, **extra}
    return audit.record(EventType.EXTERNAL_REQUEST, outcome=Outcome.OK, channel=Channel.COMMAND,
                        detail=detail)


def test_gasto_externo_before_and_after_same_facts(c, auth, monkeypatch):
    import importlib.util
    import os
    from evaluon.assessment.management.commands.gasto_externo import Command as New
    path = os.environ.get("OLD_GASTO", "/scratch/gasto_externo_old.py")
    if not os.path.exists(path):
        pytest.skip("falta la copia del archivo viejo")
    spec = importlib.util.spec_from_file_location("gasto_old", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    _previo(c, auth, c.requirement)                       # punto 1: previo ...
    fact(c, auth, ECON, cost=0.25)                        # ... y su ok
    _previo(c, auth, c.other_requirement)                 # punto 2: previo sin respuesta
    # un lote abierto de las etapas viejas
    _previo(c, None if False else auth, c.requirement, previo_a_llamada=False, lote_id="L1",
            etapa="matriz_extraccion", etapa_grupo="matriz", autorizacion=None)
    outputs = {}
    for label, command in (("viejo", mod.Command()), ("nuevo", New())):
        outputs[label] = [_gasto_output(command, c, monkeypatch, *args)
                          for args in ((), ("--por-etapa",))]
    print(outputs["viejo"][1])
    print(outputs["nuevo"][1])
    for old, new in zip(outputs["viejo"], outputs["nuevo"]):
        old_lines, new_lines = old.splitlines(), new.splitlines()
        assert [ln for ln in old_lines if "Lotes en vuelo" not in ln] == [
            ln for ln in new_lines if "Lotes en vuelo" not in ln]
        assert any("Lotes en vuelo sin cerrar: 3" in ln for ln in old_lines)
        assert any("Lotes en vuelo sin cerrar: 2" in ln for ln in new_lines)


@pytest.mark.xfail(strict=True, reason="H-434-4: la comparación de citas ignora mayúsculas, "
                   "acentos y puntuación")
def test_citation_check_is_literal_not_tolerant(c, auth, monkeypatch):
    """H-434-4: una cita con otras mayúsculas y otra puntuación se cuenta como literal."""
    sp.Proposal.objects.create(
        authorization=auth, offer=c.offer, requirement=c.requirement, status="propuesta",
        outcome="cumple", outcome_model="cumple", cost_usd="0.1", citations=[
            {"documento": c.documents["econ.pdf"].pk,
             "texto": "RESMA, DE PAPEL a4 de quinientas hojas", "nivel": 1}])
    text, error = run(c, monkeypatch)
    assert "Texto literal de un archivo enviado: 0. No literales: 1." in text
