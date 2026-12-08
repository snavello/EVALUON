"""Un procedimiento inventado con puntos de todas las causas, para las pruebas de T-427
(elegibilidad, lista y autorización). Datos inventados (P4).

Oferta A (documentos: economica, tecnica, tributaria, identidad, hoja de compliance, informe técnico,
sin lectura, dudosa, una copia de la económica):
  f0 `ne` (duda sin cita) · f1 `fd` (sin documento) · f2 `df` (consulta externa: no entra) ·
  f3 «cumple» (no entra) · f4 `nse` (entra) · f5 `ei` (sin corroborar) · filas técnicas que esperan
  el informe.
Oferta B: f0 sin determinar con un criterio de la Comisión (no entra) · f1 `ne` · f2 `cs` ·
  f3 sin determinar pero ya decidido por la Comisión (no entra) · f4 sin determinar con la marca
  guardada de consulta externa (no entra).
"""

import hashlib
from types import SimpleNamespace

import pytest

from evaluon.assessment import externals, grounds
from evaluon.assessment import models as am
from evaluon.second_pass import classify
from evaluon.second_pass import models as sp
from tests.assessment.test_matrix import decide
from tests.offers.conftest import make_offer

ND = am.Outcome.NO_DETERMINADO


def save_results(user, procedure, offer, results):
    """Guarda una evaluación de `offer`: `{requisito: (resultado, duda, facts)}`."""
    version = procedure.matrix_versions.get(number=1)
    request = am.Request.objects.create(
        procedure=procedure, matrix_version=version, offers=[offer.pk], requirements=None,
        cause=am.Cause.MATRIZ, requested_by=user)
    run = am.Run.objects.create(
        request=request, offer=offer, matrix_version=version, number=1, channel=am.Channel.SCREEN,
        documents=[], norms={}, models_used={}, parameters={}, prompt_versions={})
    saved = {}
    for requirement, (outcome, doubt, facts) in results.items():
        saved[requirement.pk] = am.Result.objects.create(
            run=run, offer=offer, requirement=requirement, outcome=outcome, doubt=doubt,
            exigence=am.Exigence.CONDICION, explanation="Lo dice el texto.", facts=facts)
    return saved


def classify_with(document, kind, reason=None):
    """Una fila de clase con las instrucciones vigentes, sobre la lectura vigente."""
    version, sha = classify.instruction()
    reason = reason or (sp.ClassReason.OTRO_CONFIRMADO if kind == "otro"
                        else sp.ClassReason.CLASE_EXCLUIDA)
    return sp.DocumentClass.objects.create(
        document=document, reading=document.readings.order_by("-sequence").first(), kind=kind,
        reason=reason, windows=[], instruction_version=version, instruction_sha256=sha,
        model="modelo-local-inventado")


@pytest.fixture
def points_case(matrix, evaluator_user, operator_user, fake_ai):
    procedure = matrix.procedure
    rows = list(procedure.matrix_versions.get(number=1).requirements.order_by("number"))
    technical = [r for r in rows if r.category == "tecnico"]
    formal = [r for r in rows if r.category != "tecnico"]
    f = formal[:6]
    assert len(f) == 6 and not any(
        externals.match(grounds.requirement_text(r).context) for r in f)
    a = make_offer(procedure, evaluator_user, "Oferente A inventado", {
        "economica.pdf": ["Propuesta económica inventada: renglón 1, cien resmas."],
        "tecnica.pdf": ["Documentación técnica inventada: papel de 500 hojas."],
        "tributaria.pdf": ["Constancia inventada de situación fiscal del oferente."],
        "identidad.pdf": ["Documento de identidad inventado del representante."],
        "hoja.pdf": ["Hoja de compliance inventada, párrafo único."],
        "informe.pdf": ["Informe técnico del área inventado: renglón 1 apto."],
        "dudosa.pdf": ["Nota inventada de contenido ambiguo."],
        "copia.pdf": ["Propuesta económica inventada: renglón 1, cien resmas."],
    }, kinds={"economica.pdf": "economica", "tecnica.pdf": "tecnica", "hoja.pdf": "compliance",
              "informe.pdf": "informe_tecnico"})
    documents = {d.file_name: d for d in a.documents.all()}
    # Un archivo sin lectura: se agrega a mano, sin lectura.
    from evaluon.offers import models as om
    documents["sin-lectura.pdf"] = om.Document.objects.create(
        offer=a, title="sin-lectura.pdf", file_name="sin-lectura.pdf", file_format="pdf",
        file_size=1, file_sha256=hashlib.sha256(b"sin-lectura").hexdigest(),
        loaded_by=evaluator_user)
    b = make_offer(procedure, evaluator_user, "Oferente B inventado", {
        "propuesta.pdf": ["Propuesta inventada de B, renglón 1."]},
        kinds={"propuesta.pdf": "economica"})
    ra = save_results(evaluator_user, procedure, a, {
        f[0]: (ND, am.Doubt.DUDA, {}),
        f[1]: (am.Outcome.SIN_DOCUMENTO, "", {}),
        f[2]: (ND, am.Doubt.EXTERNO, {}),
        f[3]: (am.Outcome.CUMPLE, "", {}),
        f[4]: (ND, am.Doubt.NO_SE_PUDO_EVALUAR, {}),
        f[5]: (ND, am.Doubt.SIN_CORROBORAR, {}),
        **{r: (ND, am.Doubt.PENDIENTE_INFORME_TECNICO, {}) for r in technical}})
    from evaluon.assessment import condition as condition_rule
    rb = save_results(evaluator_user, procedure, b, {
        f[0]: (ND, am.Doubt.DUDA, {"criterios": [{"nombre": "ausencia"}]}),
        f[1]: (ND, am.Doubt.SIN_DATO, {}),
        f[2]: (ND, am.Doubt.DUDA, {"regla": condition_rule.RULE_UNSURE}),
        f[3]: (ND, am.Doubt.DUDA, {}),
        f[4]: (ND, am.Doubt.DUDA, {"externo": {"consulta": "inventada"}})})
    decide(evaluator_user, rb[f[3].pk], am.Action.CONFIRMAR)
    return SimpleNamespace(
        procedure=procedure, a=a, b=b, f=f, technical=technical,
        documents=documents, ra=ra, rb=rb, user=evaluator_user, operator=operator_user,
        # los que entran, por oferta: (requisito, estado)
        expected={a.pk: {f[0].pk: "ne", f[1].pk: "fd", f[4].pk: "nse", f[5].pk: "ei"},
                  b.pk: {f[1].pk: "ne", f[2].pk: "cs"}})


@pytest.fixture
def classified_case(points_case):
    """Las clases de los archivos de la oferta A y de B: lo que sale es la económica, la técnica y
    la propuesta de B."""
    d = points_case.documents
    for name in ("economica.pdf", "tecnica.pdf"):
        classify_with(d[name], "otro")
    classify_with(d["copia.pdf"], "otro")  # la copia de la económica: el mismo texto, la misma clase
    classify_with(d["tributaria.pdf"], "tributario")
    classify_with(d["identidad.pdf"], "identidad")
    classify_with(d["dudosa.pdf"], "dudoso", sp.ClassReason.CONTROL_DUDOSO)
    classify_with(points_case.b.documents.get(), "otro")
    return points_case
