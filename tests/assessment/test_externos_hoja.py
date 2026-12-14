"""Un punto externo con la hoja de compliance cargada se lee en un pedido propio, solo con la hoja y con
`hoja-v1` (spec 036: REQ-258, REQ-259, REQ-260, REQ-261; ADR-0111; T-507).

Caso chico inventado (P4) con la hoja armada como en `test_compliance_sheet.py`; el modelo es un guion
(`tests/assessment/fakes.py`). Sin la hoja el punto sigue por el camino de siempre (REQ-263).
"""

import re
from types import SimpleNamespace

import pytest

from evaluon.assessment import combine, documents, externals
from evaluon.assessment import models as am
from evaluon.assessment.services import compliance, evaluate
from evaluon.offers import models as om
from tests.assessment.fakes import model, says  # noqa: F401 - `model` es una fixture
from tests.assessment.test_compliance_sheet import (  # noqa: F401 - las fixtures del caso chico
    CHECKS, DEBT_BAD, DEBT_OK, HABILITY, POLICY_OK, REGISTRY, checks_in_catalog, current,
    evaluated, full_sheet, read_and_evaluate, sheet_pdf)
from tests.assessment.test_evaluate import DECLARATION

pytestmark = pytest.mark.django_db

PENDING = "Registro de Proveedores: PENDIENTE, la consulta todavía no se hizo."
UNLOCATED = "La hoja asienta que el control dio resultado favorable sin reservas."


def is_sheet_call(call):
    """El pedido es el de `hoja-v1`: la instrucción dice que lo que se lee es la hoja de compliance."""
    return "hoja de compliance de una oferta" in call.messages[0]["content"]


def script(lines_by_check, *, invented=()):
    """Guion: sin la hoja, el modelo marca externos los cuatro puntos del caso chico; con ella, el pedido
    es el de `hoja-v1` y el modelo asienta lo que dice la línea de su control (cumple, no cumple, o
    «no_consta» si la hoja no la trae o la deja pendiente). `invented`: los controles cuya cita el modelo
    escribe con una oración que no está en la hoja."""
    def reply(call):
        check = next((c for key, c in CHECKS.items() if key in call.requirement), None)
        if check is None:
            return None
        if not is_sheet_call(call):
            return says("cumple", call.quote(DECLARATION), external=True)
        alias = next(iter(call.documents))
        line = lines_by_check.get(check)
        if check in invented:
            return says("cumple", (alias, UNLOCATED), exigence="condicion")
        if line is None or "PENDIENTE" in line or call.quote(line) is None:
            return says("no_consta", exigence="condicion")
        verdict = "no_cumple" if "no cumple" in line else "cumple"
        return says(verdict, call.quote(line), exigence="condicion")
    return reply


def load_sheet(evaluator_user, offer, model, lines_by_check, sheet, **kwargs):
    """Sube la hoja y corre la cola: la lectura de la hoja y, encadenada, la nueva evaluación."""
    model.evaluates(script(lines_by_check, **kwargs))
    compliance.upload_sheet(evaluator_user, offer.pk, data=sheet, file_name="hoja.pdf")
    read_and_evaluate()


def sheet_calls(model):
    return [call for call in model.calls if is_sheet_call(call)]


def test_a_sheet_that_says_it_complies_resolves_the_point_with_its_sentence(
        evaluated, procedure, evaluator_user, model, full_sheet):
    """REQ-258: la hoja asienta «cumple» para el control del punto: queda «Cumple» y su cita es la oración
    de la hoja, ubicada en su texto."""
    load_sheet(evaluator_user, evaluated, model,
               {"registro": REGISTRY, "habilidad": HABILITY, "deuda": DEBT_OK, "poliza": POLICY_OK},
               full_sheet)
    result = current(evaluated, procedure, "registro de proveedores")
    assert (result.outcome, result.doubt) == ("cumple", "")
    cited = result.citations.get(kind="oferta")
    assert cited.document.kind == om.DocumentKind.COMPLIANCE and REGISTRY in cited.text
    assert sheet_calls(model), "el punto se leyó con la instrucción de la hoja"


def test_a_sheet_that_says_it_does_not_comply_resolves_the_point_as_not_complying(
        evaluated, procedure, evaluator_user, model):
    """REQ-258: la misma hoja con «no cumple» deja el punto «No cumple» con la oración de la hoja."""
    sheet = sheet_pdf(REGISTRY, HABILITY, DEBT_BAD, POLICY_OK)
    load_sheet(evaluator_user, evaluated, model,
               {"registro": REGISTRY, "habilidad": HABILITY, "deuda": DEBT_BAD, "poliza": POLICY_OK},
               sheet)
    result = current(evaluated, procedure, "libre deuda")
    assert (result.outcome, result.doubt) == ("no_cumple", "")
    assert DEBT_BAD in result.citations.get(kind="oferta").text
    assert current(evaluated, procedure, "registro de proveedores").outcome == "cumple"


@pytest.mark.parametrize("lines, sheet_lines", [
    ({"habilidad": HABILITY, "deuda": DEBT_OK, "poliza": POLICY_OK},
     (HABILITY, DEBT_OK, POLICY_OK)),                       # la hoja no nombra el control
    ({"registro": PENDING, "habilidad": HABILITY, "deuda": DEBT_OK, "poliza": POLICY_OK},
     (PENDING, HABILITY, DEBT_OK, POLICY_OK))])             # la hoja lo deja pendiente
def test_a_sheet_that_does_not_treat_the_check_or_leaves_it_pending_is_not_determined(
        evaluated, procedure, evaluator_user, model, lines, sheet_lines):
    """REQ-260: la hoja que no nombra el control, o que lo deja «PENDIENTE», deja el punto «no determinado»
    con la explicación de que la hoja no lo trata (`externo_hoja_sin_chequeo`); nunca «Cumple»."""
    load_sheet(evaluator_user, evaluated, model, lines, sheet_pdf(*sheet_lines))
    result = current(evaluated, procedure, "registro de proveedores")
    assert result.outcome == "no_determinado" and result.outcome != "cumple"
    assert result.facts["regla"] == externals.RULE_SHEET_GAP
    assert "no trata este chequeo" in result.explanation
    assert not result.citations.filter(kind="oferta").exists()
    # El control que la hoja sí trata se resuelve.
    assert current(evaluated, procedure, "libre deuda").outcome == "cumple"


def test_a_quote_that_is_not_in_the_sheet_leaves_the_point_not_determined(
        evaluated, procedure, evaluator_user, model, full_sheet):
    """REQ-261: la respuesta que concluye con una cita que no está en el texto de la hoja no da el punto
    por resuelto: queda «no determinado» con el motivo `sin_cita`."""
    load_sheet(evaluator_user, evaluated, model,
               {"registro": REGISTRY, "habilidad": HABILITY, "deuda": DEBT_OK, "poliza": POLICY_OK},
               full_sheet, invented=("registro",))
    result = current(evaluated, procedure, "registro de proveedores")
    assert (result.outcome, result.doubt) == ("no_determinado", combine.NO_CITATION)
    assert not result.citations.filter(kind="oferta").exists()
    assert current(evaluated, procedure, "libre deuda").outcome == "cumple"


def test_the_request_has_only_the_sheet_and_the_step_records_hoja_v1(
        evaluated, procedure, evaluator_user, model, full_sheet):
    """REQ-259, P6: el pedido de la hoja no lleva documentos de la oferta, ni datos del Portal, ni
    respuestas ni normas; cada paso registra la instrucción `hoja-v1` con su huella y la corrida guarda su
    versión y la de las reglas."""
    load_sheet(evaluator_user, evaluated, model,
               {"registro": REGISTRY, "habilidad": HABILITY, "deuda": DEBT_OK, "poliza": POLICY_OK},
               full_sheet)
    calls = sheet_calls(model)
    assert len(calls) == 4
    for call in calls:
        assert len(call.documents) == 1 and "HOJA DE COMPLIANCE" in next(iter(call.documents.values()))
        text = call.messages[1]["content"]
        assert DECLARATION not in text
        assert not re.search(r"\[(?:P|R|N)\d+\]", text)
        assert call.schema["properties"]["fundamentos"]["maxItems"] == 0
    run = am.Run.objects.filter(offer=evaluated).order_by("-pk").first()
    assert run.prompt_versions["hoja"] == "hoja-v1"
    steps = [s for s in run.steps.filter(purpose="grupo")
             if s.parsed and s.parsed["instruccion"]["nombre"] == "hoja"]
    assert len(steps) == 4
    assert all(s.parsed["instruccion"]["version"] == "hoja-v1"
               and len(s.parsed["instruccion"]["sha256"]) == 64 for s in steps)
    result = current(evaluated, procedure, "registro de proveedores")
    sheet = om.Document.objects.get(offer=evaluated, kind=om.DocumentKind.COMPLIANCE)
    assert result.facts["hoja_compliance"] == {"documentos": [sheet.pk], "instruccion": "hoja-v1"}


def test_the_sheet_pieces_are_only_the_sheets_and_only_when_the_text_names_a_catalog_query(
        evaluated, procedure, evaluator_user, model, full_sheet):
    """REQ-263: `sheet_pieces` devuelve las piezas de la hoja si el texto del pliego casa con el catálogo y
    hay una hoja leída; sin hoja, o con un texto que el catálogo no conoce, devuelve `None` y el punto sigue
    su camino de siempre."""
    pair = SimpleNamespace(text=SimpleNamespace(
        text="Estar inscripto en el Registro de Proveedores.", context=None))
    other = SimpleNamespace(text=SimpleNamespace(
        text="Acompañar la planilla de cotización firmada.", context=None))
    assert externals.sheet_pieces(documents.build_offer_text(evaluated), pair) is None

    load_sheet(evaluator_user, evaluated, model, {}, full_sheet)
    offer_text = documents.build_offer_text(evaluated)
    pieces = externals.sheet_pieces(offer_text, pair)
    assert pieces and {p.doc.document.kind for p in pieces} == {om.DocumentKind.COMPLIANCE}
    assert externals.sheet_pieces(offer_text, other) is None
    assert len(offer_text.pieces) > len(pieces)


@pytest.mark.parametrize("outcome, doubt, sheet_read, converted", [
    (combine.OUT_NO_DETERMINADO, combine.NO_DATA, True, True),       # la hoja no trata el control
    (combine.OUT_NO_DETERMINADO, combine.NO_DATA, False, False),     # no es un punto leído de la hoja
    (combine.OUT_NO_DETERMINADO, combine.NO_CITATION, True, False),  # REQ-261: sin_cita no se toca
    (combine.OUT_NO_DETERMINADO, combine.INCOMPLETE, True, False),   # la hoja a medio leer
    (combine.OUT_NO_DETERMINADO, combine.CONTRADICTION, True, False),
    (combine.OUT_NO_DETERMINADO, combine.UNCORROBORATED, True, False),
    (combine.OUT_CUMPLE, "", True, False),
    (combine.OUT_NO_CUMPLE, "", True, False),
    (combine.OUT_SIN_DOCUMENTO, "", False, True)])                   # el caso de siempre
def test_the_gap_rule_only_turns_the_results_without_a_conclusion(
        evaluated, evaluator_user, full_sheet, outcome, doubt, sheet_read, converted):
    """REQ-260, REQ-261: `_sheet_gap` convierte `sin_documento` y, en un punto leído de la hoja,
    `no_determinado` con `sin_dato`; no toca «Cumple», «No cumple», la contradicción, la lectura incompleta,
    `sin_cita` ni `sin_corroborar`."""
    compliance.upload_sheet(evaluator_user, evaluated.pk, data=full_sheet, file_name="hoja.pdf")
    pair = SimpleNamespace(
        combined=combine.Combined(outcome=outcome, doubt=doubt), sheet_read=sheet_read,
        text=SimpleNamespace(text="Estar inscripto en el Registro de Proveedores.", context=None))
    found = externals.match(pair.text.text)
    changed = externals._sheet_gap(pair, SimpleNamespace(offer=evaluated), found)
    assert (changed is not None) == converted
    if converted:
        assert changed.outcome == combine.OUT_NO_DETERMINADO and changed.doubt == combine.DOUBT
        assert changed.facts["regla"] == externals.RULE_SHEET_GAP


def test_a_pair_is_not_read_from_the_sheet_by_default():
    """REQ-263: `PairData.sheet_read` empieza en falso: solo la rama de la hoja lo enciende."""
    pair = evaluate.PairData(requirement=None, text=None)
    assert pair.sheet_read is False


def test_the_contrast_of_a_point_read_from_the_sheet_says_where_the_quote_comes_from(
        evaluated, procedure, evaluator_user, model, full_sheet):
    """REQ-258 (T-509): el contraste de un punto leído de la hoja recibe, como dato, que la cita viene de la
    hoja de compliance (constancia de la verificación de la Comisión) y no es una declaración del oferente;
    el de un punto que no se leyó de la hoja no lo lleva. La barrera sigue: el contraste corre."""
    load_sheet(evaluator_user, evaluated, model,
               {"registro": REGISTRY, "habilidad": HABILITY, "deuda": DEBT_OK, "poliza": POLICY_OK},
               full_sheet)
    from evaluon.assessment import prompting
    sheet_contrasts = [c for c in model.contrast_calls if prompting.SHEET_SOURCE_NOTE in c.user]
    assert sheet_contrasts, "el contraste corre sobre el «cumple» de la hoja y lleva su origen"
    assert all(REGISTRY in c.user or DEBT_OK in c.user or HABILITY in c.user or POLICY_OK in c.user
               for c in sheet_contrasts)
    assert "no es una declaración del oferente" in prompting.SHEET_SOURCE_NOTE


def test_the_contrast_request_without_the_sheet_is_byte_for_byte_the_same():
    """REQ-258 (T-509): sin `sheet_source` (los puntos que no se leyeron de la hoja) el pedido del contraste
    es exactamente el de antes."""
    from evaluon.assessment import prompting
    args = ("sistema", "Requisito 1", "cumple", [("Oferta.pdf", 2, "Texto citado.", "antes: «x»")])
    plain = prompting.build_contrast_messages(*args)
    # Huella del pedido que armaba el código de main antes de la 036 (c6c1e5a1), fijada como literal:
    # la prueba no se compara contra sí misma (verificación de T-509, H-1).
    import hashlib
    import json
    assert hashlib.sha256(json.dumps(plain, ensure_ascii=False, sort_keys=True).encode()).hexdigest() == (
        "47cff1b05f241616bc213c0d9fc4251368caefcd31896d12807a0abe167a6d1f")
    assert prompting.build_contrast_messages(*args, sheet_source=False) == plain
    sheet = prompting.build_contrast_messages(*args, sheet_source=True)
    assert sheet != plain and prompting.SHEET_SOURCE_NOTE in sheet[1]["content"]
    assert sheet[1]["content"].replace("\n" + prompting.SHEET_SOURCE_NOTE, "") == plain[1]["content"]
    assert sheet[0] == plain[0]


@pytest.mark.parametrize("records, converted", [
    ({}, True),                                                              # sin condiciones registradas
    ({0: [{"resultado_modelo": "no_consta", "cita": None}]}, True),          # la hoja no lo trata
    ({0: [{"resultado_modelo": "cumple", "cita": None, "cita_no_ubicada": True}]}, False),
    ({0: [{"resultado_modelo": "no_consta"}, {"resultado_modelo": "no_determinado"}]}, False)])
def test_the_label_only_says_the_sheet_ignores_the_check_when_every_condition_is_no_consta(
        evaluated, evaluator_user, full_sheet, records, converted):
    """REQ-260, REQ-261 (T-509, H-1): por campos cerrados, no por palabras del texto libre."""
    compliance.upload_sheet(evaluator_user, evaluated.pk, data=full_sheet, file_name="hoja.pdf")
    pair = SimpleNamespace(
        combined=combine.Combined(outcome=combine.OUT_NO_DETERMINADO, doubt=combine.NO_DATA),
        sheet_read=True, conditions=records,
        text=SimpleNamespace(text="Estar inscripto en el Registro de Proveedores.", context=None))
    found = externals.match(pair.text.text)
    assert (externals._sheet_gap(pair, SimpleNamespace(offer=evaluated), found) is not None) == converted
