"""Página ilegible: aviso por punto y alcance por tipo de documento (REQ-208, parte a; spec 028;
T-396). Textos inventados (P4); el modelo es el doble con guion (`fakes.py`): nunca el modelo real.

1. La tabla de `reach.py`: qué tipo de documento puede responder qué tipo de requisito.
2. `combine.combine`: el nombre del motivo de una duda y lo que NO cambia (parte b, bloqueada).
3. De punta a punta: el aviso por punto (`facts.lectura`), la conclusión citada, la regla de la
   página ilegible, lo que no cambia sin páginas ilegibles y lo que frena con una página ilegible
   de cualquier documento de la oferta.
"""

from types import SimpleNamespace

import pytest

from evaluon.assessment import combine, criteria, reach
from evaluon.assessment import models as am
from tests.assessment.fakes import model, says  # noqa: F401 - `model` es una fixture
from tests.assessment.test_ausencia import (
    ADJUSTMENT,
    FIXED,
    proposing,
    silent_reading,
    with_requirement_text,
)
from tests.assessment.test_condicion import SUBCONTRACT, condition_of
from tests.assessment.test_evaluate import (
    DECLARATION,
    cumple_declaration,
    number_of,
    results_of,
    run_all,
)
from tests.offers.conftest import make_offer

pytestmark = pytest.mark.django_db

GUARANTEE_TEXT = "garantía de mantenimiento de la oferta del cinco por ciento"
TECHNICAL_TEXT = "El equipo debe tener doce meses de servicio de reparación en el lugar"
ECONOMIC_TEXT = "Cotizar en pesos con impuestos incluidos"
FORMAL_TEXT = "Presentar la declaración jurada de habilidad para contratar"
POLICY = "poliza-caucion.pdf"
POLICY_TEXT = "Póliza de seguro de caución por la suma asegurada indicada en la página siguiente."
# Sin ilegibles las dos corridas dan lo mismo; con ilegibles de un documento que no podía responder,
# solo cambia el nombre de las dudas.
ALL_KINDS = ["economica", "tecnica", "garantia", "compliance", "informe_tecnico", "anexo_tecnico",
             "otro", ""]


# --- 1. La tabla de reach.py ---------------------------------------------------------------------


@pytest.mark.parametrize("category, text, answers", [
    ("formal", GUARANTEE_TEXT, {"garantia", "otro", ""}),
    ("economico", "Constituir una póliza de caución", {"garantia", "otro", ""}),
    ("tecnico", "Garantía de la oferta mediante pagaré", {"garantia", "otro", ""}),
    ("tecnico", TECHNICAL_TEXT, {"tecnica", "anexo_tecnico", "otro", ""}),
    ("economico", ECONOMIC_TEXT, {"economica", "otro", ""}),
    ("formal", FORMAL_TEXT, {"economica", "anexo_tecnico", "otro", ""}),
])
def test_each_row_of_the_table_says_which_documents_could_answer(category, text, answers):
    """REQ-208: la tabla de `reach.py`. Un requisito de garantía lo responden `garantia` y `otro`; un
    técnico, `tecnica`, `anexo_tecnico` y `otro`; un económico, `economica` y `otro`; un formal,
    todos menos `tecnica` y `garantia`. Sin tipo y los tipos que la tabla no nombra (hoja de
    compliance, informe técnico) pueden responder cualquiera: lo conservador."""
    conservative = {"compliance", "informe_tecnico", "otro", ""}
    for kind in ALL_KINDS:
        assert reach.can_answer(category, text, kind) == (kind in answers | conservative), kind


def test_a_technical_warranty_is_a_technical_requirement_not_a_guarantee_one():
    """REQ-208: «garantía técnica» o «de fábrica» no es una garantía de la oferta: sigue su clase y
    no la responde un documento de garantía."""
    text = "El equipo trae garantía técnica de fábrica por doce meses"
    assert reach.requirement_kind("tecnico", text) == reach.TECHNICAL
    assert not reach.can_answer("tecnico", text, "garantia")
    assert reach.can_answer("tecnico", text, "tecnica")


def test_a_document_without_type_or_other_could_answer_any_requirement():
    """REQ-208: un documento `otro` o sin tipo cuenta como que podía responder cualquier requisito."""
    for category, text in (("formal", FORMAL_TEXT), ("tecnico", TECHNICAL_TEXT),
                           ("economico", ECONOMIC_TEXT), ("formal", GUARANTEE_TEXT)):
        assert reach.can_answer(category, text, "")
        assert reach.can_answer(category, text, "otro")


# --- 2. combine ----------------------------------------------------------------------------------

UNREAD = [{"document": 1, "title": "doc.pdf", "page": 2}]


def a_doubt():
    return [combine.GroupResult(0, "no_determinado", doubt="duda")]


def test_a_doubt_is_an_incomplete_reading_only_if_what_is_unreadable_could_answer():
    """REQ-208: una duda pasa a `lectura_incompleta` solo si lo ilegible podía responder el requisito;
    si no, conserva su motivo propio. Sin el dato (`relevant_unread=None`), todo cuenta: como hoy."""
    could = combine.combine(a_doubt(), unread=UNREAD, relevant_unread=UNREAD)
    could_not = combine.combine(a_doubt(), unread=UNREAD, relevant_unread=[])
    unknown = combine.combine(a_doubt(), unread=UNREAD)
    assert could.doubt == "lectura_incompleta" and unknown.doubt == "lectura_incompleta"
    assert could_not.doubt == "duda"
    assert could.relevant_unread == UNREAD and could_not.relevant_unread == []


def test_a_document_without_reading_or_a_group_not_read_still_names_the_doubt_incomplete():
    """REQ-208: lo que no es una página ilegible (un documento sin lectura, un grupo salteado) sigue
    nombrando la duda como hoy, aunque lo ilegible no pudiera responder."""
    assert combine.combine(a_doubt(), unread=UNREAD, relevant_unread=[],
                           without_reading=[9]).doubt == "lectura_incompleta"
    assert combine.combine(a_doubt(), unread=UNREAD, relevant_unread=[],
                           unread_groups=1).doubt == "lectura_incompleta"


def test_a_page_unreadable_in_a_document_that_could_not_answer_still_stops_what_it_stopped():
    """REQ-208 (lo que NO cambia, parte b): con una página sin leer en cualquier documento, aunque no
    pudiera responder el requisito, el documento faltante no se da por verificado
    (`SIN_DOCUMENTO`), la lectura no es completa (`criteria.complete`) ni `unverified`."""
    groups = [combine.GroupResult(0, "no_consta", exigence="documento")]
    for relevant in ([], UNREAD):
        combined = combine.combine(groups, unread=UNREAD, relevant_unread=relevant)
        assert combined.outcome == combine.OUT_NO_DETERMINADO
        assert combined.doubt == combine.INCOMPLETE and combined.unread_warning
        assert not criteria.complete(combined)
    clean = combine.combine(groups, unread=[])
    assert clean.outcome == combine.OUT_SIN_DOCUMENTO and criteria.complete(clean)


def test_a_conclusion_with_a_located_citation_stands_whatever_the_unreadable_pages():
    """REQ-208: un punto con conclusión citada se evalúa normal (sigue «cumple»)."""
    cite = SimpleNamespace(span=(0, 5), text="texto")
    groups = [combine.GroupResult(0, "cumple", citations=[cite], exigence="condicion")]
    for relevant in ([], UNREAD):
        combined = combine.combine(groups, unread=UNREAD, relevant_unread=relevant)
        assert combined.outcome == combine.OUT_CUMPLE and combined.citations == [cite]


# --- 3. De punta a punta -------------------------------------------------------------------------


def policy_offer(procedure, user, *, kind="garantia", name="Con una póliza ilegible"):
    """Una oferta con la declaración jurada legible y una póliza cuya página 2 no se pudo leer."""
    return make_offer(procedure, user, name, {
        "oferta.pdf": [DECLARATION + " Los precios se cotizan en pesos con impuestos incluidos."],
        POLICY: [POLICY_TEXT, ""]},
        unread=[(POLICY, 2)], kinds={POLICY: kind})


def doubting(call):
    return says("no_determinado")


def requirement(procedure, needle):
    return procedure.matrix_versions.get(number=1).requirements.get(
        number=number_of(procedure, needle))


def technical_number(procedure):
    version = procedure.matrix_versions.get(number=1)
    return version.requirements.filter(category="tecnico").order_by("number").first().number


def test_the_notice_of_a_guarantee_requirement_names_the_file_the_page_and_that_it_could_answer(
        procedure, operator_user, model):
    """REQ-208: una página ilegible de una póliza (documento `garantia`): el aviso del requisito de
    garantía dice el archivo, la página y que podía responderlo."""
    model.evaluates(doubting)
    _, runs = run_all(operator_user, procedure, offers=[policy_offer(procedure, operator_user)])
    result = results_of(runs[0])[number_of(procedure, GUARANTEE_TEXT)]
    assert result.facts["lectura"] == {
        "paginas_sin_leer": 1, "podia_responder": True,
        "archivos": [{"documento_id": result.facts["lectura"]["archivos"][0]["documento_id"],
                      "archivo": POLICY, "tipo": "garantia", "paginas": [2],
                      "podia_responder": True}]}
    assert result.unread_pages_warning


def test_the_notice_of_a_technical_requirement_names_the_file_and_that_it_could_not_answer(
        procedure, operator_user, model):
    """REQ-208: el aviso de un requisito técnico dice el archivo y que no podía responderlo."""
    model.evaluates(doubting)
    _, runs = run_all(operator_user, procedure, offers=[policy_offer(procedure, operator_user)])
    result = results_of(runs[0])[technical_number(procedure)]
    note = result.facts["lectura"]
    assert note["paginas_sin_leer"] == 1 and note["podia_responder"] is False
    assert [(f["archivo"], f["paginas"], f["podia_responder"]) for f in note["archivos"]] == [
        (POLICY, [2], False)]


def test_a_doubt_of_a_requirement_the_document_could_not_answer_is_not_an_incomplete_reading(
        procedure, operator_user, model):
    """REQ-208: la duda de un requisito que la póliza no podía responder (económico, formal) conserva su
    motivo (`duda`) y lleva su pregunta; la de uno de garantía sigue siendo `lectura_incompleta`.
    (Las filas técnicas por renglón las decide `technical.py`: no pasan por este nombre.)"""
    model.evaluates(doubting)
    clean = make_offer(procedure, operator_user, "Sin ilegibles", {
        "oferta.pdf": [DECLARATION], POLICY: [POLICY_TEXT]}, kinds={POLICY: "garantia"})
    _, clean_runs = run_all(operator_user, procedure, offers=[clean])
    _, runs = run_all(operator_user, procedure, offers=[policy_offer(procedure, operator_user)])
    results, as_clean = results_of(runs[0]), results_of(clean_runs[0])
    guarantee = results[number_of(procedure, GUARANTEE_TEXT)]
    assert (guarantee.outcome, guarantee.doubt) == ("no_determinado", "lectura_incompleta")
    for needle in (ECONOMIC_TEXT, FORMAL_TEXT):
        number = number_of(procedure, needle)
        point = results[number]
        assert point.outcome == "no_determinado" and point.doubt != "lectura_incompleta", needle
        assert point.doubt == as_clean[number].doubt, needle   # el motivo propio, como sin ilegibles
        assert am.Question.objects.filter(result=point).exists()
        assert point.unread_pages_warning   # el aviso de toda la oferta no cambia


def test_a_document_without_type_or_other_makes_every_doubt_an_incomplete_reading(
        procedure, operator_user, model):
    """REQ-208: la póliza sin tipo, o `otro`, podía responder cualquier requisito: todas las dudas
    siguen siendo `lectura_incompleta` y todo aviso dice que podía."""
    model.evaluates(doubting)
    for kind in ("", "otro"):
        offer = policy_offer(procedure, operator_user, kind=kind, name=f"Póliza «{kind}»")
        _, runs = run_all(operator_user, procedure, offers=[offer])
        for result in results_of(runs[0]).values():
            if result.requirement.category == "tecnico":
                continue   # las filas técnicas por renglón las decide `technical.py`
            assert result.doubt == "lectura_incompleta", (kind, result.requirement.number)
            assert result.facts["lectura"]["podia_responder"] is True


def test_a_conclusion_with_a_citation_is_kept_and_carries_the_notice(
        procedure, operator_user, model):
    """REQ-208 (S5a del caso 028): la declaración jurada se cumple con su cita y la póliza ilegible no
    podía responderla: sigue «cumple» y lleva el aviso de la página que no se pudo leer."""
    model.evaluates(cumple_declaration)
    _, runs = run_all(operator_user, procedure, offers=[policy_offer(procedure, operator_user)])
    result = results_of(runs[0])[number_of(procedure, "declaración jurada")]
    assert result.outcome == "cumple" and result.doubt == ""
    assert result.citations.count() >= 1
    assert result.facts["lectura"]["paginas_sin_leer"] == 1
    assert result.facts["lectura"]["podia_responder"] is False
    assert result.facts["lectura"]["archivos"][0]["archivo"] == POLICY


def test_the_page_flagged_by_the_model_still_decides_not_readable_for_the_guarantee(
        procedure, operator_user, model):
    """REQ-208 (S5b del caso 028): el requisito de garantía que el modelo señala contra la póliza
    ilegible sigue «no se pudo leer» (la regla de `unreadable.py` no cambia) y lleva el aviso."""
    model.evaluates(lambda call: says("no_determinado", ilegible=call.alias_with(POLICY))
                    if GUARANTEE_TEXT in call.requirement else None)
    _, runs = run_all(operator_user, procedure, offers=[policy_offer(procedure, operator_user)])
    result = results_of(runs[0])[number_of(procedure, GUARANTEE_TEXT)]
    assert (result.outcome, result.doubt) == ("no_determinado", "no_se_pudo_leer")
    assert result.facts["ilegible"]["pagina"] == 2
    assert result.facts["lectura"]["podia_responder"] is True


def test_the_notice_is_a_fact_of_the_system_without_text_of_the_model(
        procedure, operator_user, model):
    """REQ-208, P6: `facts.lectura` solo tiene nombres de archivo, números de página, el tipo y si
    podía responder: ninguna explicación del modelo."""
    model.evaluates(lambda call: says("no_determinado", explanation="TEXTO-DEL-MODELO"))
    _, runs = run_all(operator_user, procedure, offers=[policy_offer(procedure, operator_user)])
    for result in results_of(runs[0]).values():
        assert "TEXTO-DEL-MODELO" not in str(result.facts["lectura"])
        assert set(result.facts["lectura"]) == {"paginas_sin_leer", "archivos", "podia_responder"}
        assert set(result.facts["lectura"]["archivos"][0]) == {
            "documento_id", "archivo", "tipo", "paginas", "podia_responder"}


# Identificadores que cambian de una corrida a otra (de pasos, de ofertas, de documentos).
PER_RUN_IDS = {"paso_de_origen", "pasos", "paso", "oferta", "documento_id", "documentos_revisados"}


def scrub(value):
    if isinstance(value, dict):
        return {k: scrub(v) for k, v in value.items() if k not in PER_RUN_IDS}
    if isinstance(value, list):
        return [scrub(v) for v in value]
    return value


def comparable(run):
    """Todo lo que guarda cada punto de una corrida, salvo la clave nueva `lectura` y los
    identificadores propios de cada corrida."""
    out = {}
    for number, result in results_of(run).items():
        question = am.Question.objects.filter(result=result).first()
        out[number] = {
            "resultado": result.outcome, "motivo": result.doubt,
            "explicacion": result.explanation, "pregunta": question.text if question else "",
            "citas": [(c.kind, c.page, c.char_start, c.char_end, c.text)
                      for c in result.citations.order_by("order")],
            "facts": scrub({k: v for k, v in result.facts.items() if k != "lectura"})}
    return out


def test_without_unreadable_pages_nothing_changes_and_no_notice_is_written(
        procedure, operator_user, model, monkeypatch):
    """REQ-208 (regla 1): una oferta sin páginas ilegibles da el mismo conjunto de resultados
    (resultado, motivo, explicación, pregunta, citas y hechos) que antes de la tarea, sobre la matriz
    anterior (sin clases de aplicación), y no lleva `facts.lectura`."""
    def offer(name):
        return make_offer(procedure, operator_user, name, {
            "oferta.pdf": [DECLARATION + " Los precios se cotizan en pesos con impuestos incluidos."],
            POLICY: [POLICY_TEXT]}, kinds={POLICY: "garantia"})

    model.evaluates(lambda call: cumple_declaration(call) or says("no_determinado"))
    _, now = run_all(operator_user, procedure, offers=[offer("Sin ilegibles, ahora")])
    monkeypatch.setattr(reach, "can_answer", lambda category, text, kind: True)
    _, before = run_all(operator_user, procedure, offers=[offer("Sin ilegibles, antes")])
    after, old = comparable(now[0]), comparable(before[0])
    assert after.keys() == old.keys()
    for number in after:
        for key in after[number]:
            assert after[number][key] == old[number][key], (number, key)
    assert all("lectura" not in r.facts for r in results_of(now[0]).values())


def test_with_unreadable_pages_only_the_notice_and_the_name_of_some_doubts_change(
        procedure, operator_user, model, monkeypatch):
    """REQ-208 (regla 2): con una página ilegible de una póliza, lo único que cambia respecto de antes
    es la clave `lectura` y el motivo de las dudas de los requisitos que la póliza no podía
    responder (de `lectura_incompleta` a su motivo propio: `duda` o `sin_dato`)."""
    model.evaluates(lambda call: cumple_declaration(call) or says("no_determinado"))
    _, now = run_all(operator_user, procedure, offers=[
        policy_offer(procedure, operator_user, name="Póliza ilegible, ahora")])
    monkeypatch.setattr(reach, "can_answer", lambda category, text, kind: True)
    _, before = run_all(operator_user, procedure, offers=[
        policy_offer(procedure, operator_user, name="Póliza ilegible, antes")])
    after, old = comparable(now[0]), comparable(before[0])
    renamed = {n for n in after if after[n]["motivo"] != old[n]["motivo"]}
    assert renamed, "alguna duda de un requisito que la póliza no podía responder cambia de motivo"
    for number in after:
        if number in renamed:
            assert old[number]["motivo"] == "lectura_incompleta"
            assert after[number]["motivo"] in ("duda", "sin_dato")
            assert results_of(now[0])[number].facts["lectura"]["podia_responder"] is False
        for key in ("resultado", "explicacion", "citas", "facts"):
            assert after[number][key] == old[number][key], (number, key)
    assert number_of(procedure, GUARANTEE_TEXT) not in renamed
    assert number_of(procedure, ECONOMIC_TEXT) in renamed


def test_an_unreadable_page_of_a_document_that_could_not_answer_still_stops_the_absence(
        procedure, operator_user, fake_ai, model):
    """REQ-208 (lo que NO cambia, parte b): una póliza con una página ilegible no podía responder un
    requisito sobre precios, pero con ella no hay «Cumple» por ausencia: ni se propone ni se revisa."""
    offer = make_offer(procedure, operator_user, "Oferente con una póliza ilegible", {
        "oferta.pdf": [FIXED], POLICY: [POLICY_TEXT, ""]},
        unread=[(POLICY, 2)], kinds={POLICY: "garantia"})
    number = with_requirement_text(procedure, operator_user, ADJUSTMENT)
    assert not reach.can_answer("economico", ADJUSTMENT, "garantia")
    model.evaluates(silent_reading("ajuste"))
    model.absences(proposing())
    _, runs = run_all(operator_user, procedure, offers=[offer])
    result = results_of(runs[0])[number]
    assert result.outcome != "cumple" and result.facts.get("regla") != "cumple_por_ausencia"
    assert model.absence_calls == [] and model.review_calls == []
    assert result.facts["lectura"]["podia_responder"] is False


def test_an_unreadable_page_of_a_document_that_could_not_answer_still_stops_the_not_applicable(
        procedure, operator_user, model):
    """REQ-208 (lo que NO cambia, parte b): una póliza con una página ilegible no podía responder la
    condición de un requisito formal, pero con ella la condición queda sin saberse: no hay «No
    aplica»."""
    offer = make_offer(procedure, operator_user, "Con una póliza ilegible", {
        "firmado.pdf": ["Se adjunta la copia del documento de identidad."],
        POLICY: [POLICY_TEXT, ""]}, unread=[(POLICY, 2)], kinds={POLICY: "garantia"})
    number = condition_of(procedure, operator_user)
    _, runs = run_all(operator_user, procedure, offers=[offer])
    result = results_of(runs[0])[number]
    assert result.outcome == "no_determinado" and result.doubt == "lectura_incompleta"
    assert result.facts["regla"] == "condicion_sin_determinar"
    assert f"¿La oferta cumple la condición «{SUBCONTRACT}»?" in am.Question.objects.get(
        result=result).text
    assert result.facts["lectura"]["podia_responder"] is False
