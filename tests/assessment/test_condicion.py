"""«No aplica» fundado para toda cláusula condicional (REQ-205; ADR-0087; T-394). Caso chico y textos
inventados (P4); el modelo es el doble con guion (`fakes.py`): nunca el modelo real.

1. La decisión de la condición con código (`condition.decide`): la tabla de respuestas de los grupos.
2. La regla (`condition.rule`): la doble llave, la lectura completa, la condición sin texto usable.
3. De punta a punta con el doble: el pedido de la condición (`condicion-v1`), una vez por condición, y
   lo que queda en el punto y en el registro.
4. El pedido que no responde, el Portal que decide sin modelo y la matriz sin requisitos que evaluar.
"""

import json
from dataclasses import replace
from decimal import Decimal
from types import SimpleNamespace

import pytest
from django.utils import timezone

from evaluon.ai import ServiceTimeoutError
from evaluon.assessment import combine, condition, documents, not_applicable, prompting, rules
from evaluon.assessment import models as am
from evaluon.assessment.services import evaluate
from evaluon.audit.models import AuditEvent, EventType
from evaluon.portal import models as pm
from evaluon.tenders import models as tm
from evaluon.tenders.services import validation
from tests.assessment.fakes import conditional, model, says  # noqa: F401 - `model` es una fixture
from tests.assessment.test_ajuste_t240 import PAGARE_LIMIT, chosen_form
from tests.assessment.test_evaluate import (  # noqa: F401 - `big_offer` es una fixture
    DECLARATION,
    big_offer,
    number_of,
    results_of,
    run_all,
)
from tests.assessment.test_ordering import portal  # noqa: F401 - `portal` es fixture
from tests.offers.conftest import make_offer

pytestmark = pytest.mark.django_db

A = tm.Applicability
SUBCONTRACT = "si el oferente subcontrata parte de la prestación"
OWN_STAFF = ("El servicio se presta con personal propio, sin subcontratar ninguna parte de la "
             "prestación.")
SUBCONTRACTS = "El oferente subcontratará el mantenimiento a Mantenimiento Sintético Norte S.R.L."
UNDERSTAND = "Acompañar la constancia de inscripción"   # el requisito de la constancia (caso chico)


def conditional_version(procedure, user, rows):
    """Una versión validada nueva con los campos de cada requisito (`{número: {campo: valor}}`)."""
    draft = validation.open_new_version(user, procedure.pk)
    for number, fields in rows.items():
        row = draft.requirements.get(number=number)
        for name, value in fields.items():
            setattr(row, name, value)
        row.save(update_fields=list(fields))
    draft.status = tm.VersionStatus.VALIDATED
    draft.validated_at, draft.validated_by = timezone.now(), user
    draft.save(update_fields=["status", "validated_at", "validated_by"])
    return draft


def condition_of(procedure, user, needle=UNDERSTAND, text=SUBCONTRACT, **fields):
    """El requisito que dice `needle` pasa a condicional con la condición `text`."""
    number = number_of(procedure, needle)
    conditional_version(procedure, user, {number: {"applicability": A.CONDICIONAL,
                                                   "depends_on": text, **fields}})
    return number


@pytest.fixture
def own_staff(procedure, operator_user, fake_ai):
    """Una oferta que dice, en un solo documento, que no subcontrata."""
    return make_offer(procedure, operator_user, "Oferente con personal propio", {
        "oferta.pdf": [OWN_STAFF + " Los precios se cotizan en pesos con impuestos incluidos."]})


@pytest.fixture
def subcontracts(procedure, operator_user, fake_ai):
    return make_offer(procedure, operator_user, "Oferente que subcontrata", {
        "oferta.pdf": [SUBCONTRACTS + " Los precios se cotizan en pesos."]})


def says_no(call):
    return conditional("no", call.quote(OWN_STAFF.split(", sin ")[1].rstrip(".")),
                       explanation="La oferta dice que no subcontrata.")


def result_of(runs, procedure, needle=UNDERSTAND):
    return results_of(runs[0])[number_of(procedure, needle)]


# --- 1. La decisión con código -----------------------------------------------------------------


def answer(raw, quotes=0, wrote=None, **fields):
    cites = [{"tipo": "oferta", "documento": "oferta.pdf", "pagina": 1, "texto": "t"}] * quotes
    return condition.GroupAnswer(
        0, raw=raw, quotes=cites, wrote=quotes if wrote is None else wrote,
        effective=condition.effective_answer(raw, cites), **fields)


@pytest.mark.parametrize("answers, complete, expected", [
    # se da: un grupo dice «si» con su cita
    ([answer("si", 1)], True, ("se_da", "cita", "")),
    ([answer("si", 1), answer("no_consta")], False, ("se_da", "cita", "")),
    # no se da con cita ubicada (de la oferta o del Portal), con la oferta leída completa
    ([answer("no", 1)], True, ("no_se_da", "cita", "")),
    ([answer("no", 1), answer("no_consta")], True, ("no_se_da", "cita", "")),
    # no se da por el silencio de toda la oferta, solo con la lectura completa
    ([answer("no_consta")], True, ("no_se_da", "lectura_completa", "")),
    ([answer("no_consta"), answer("no_consta")], True, ("no_se_da", "lectura_completa", "")),
    ([answer("no_consta")], False, ("no_se_sabe", "", "lectura_incompleta")),
    ([answer("no", 1)], False, ("no_se_sabe", "", "lectura_incompleta")),
    # un «si» sin cita ubicada cuenta como «no consta» y no deja decidir que no se da
    ([answer("si", 0, wrote=1)], True, ("no_se_sabe", "", "si_sin_cita")),
    ([answer("si")], True, ("no_se_sabe", "", "si_sin_cita")),
    # dos grupos que se contradicen
    ([answer("si", 1), answer("no", 1)], True, ("no_se_sabe", "", "contradiccion")),
    ([answer("no", 1), answer("no_consta", 0, wrote=2)], True, ("no_se_sabe", "", "contradiccion")),
    ([answer("no_consta", 0, wrote=2)], True, ("no_se_sabe", "", "contradiccion")),
    # una cita que no se ubicó no es silencio
    ([answer("no", 0, wrote=1)], True, ("no_se_sabe", "", "citas_sin_ubicar")),
    # un grupo que no respondió o con la salida inválida
    ([answer("no", 1), answer("no_consta", problem="sin_respuesta")], True,
     ("no_se_sabe", "", "sin_respuesta")),
    ([answer("no_consta", problem="salida_invalida")], True,
     ("no_se_sabe", "", "salida_invalida")),
    ([answer("si", 1), answer("no_consta", problem="salida_invalida")], True,
     ("se_da", "cita", "")),
    # sin ningún grupo
    ([], True, ("no_se_sabe", "", "sin_lectura")),
])
def test_the_condition_is_decided_by_the_code_from_what_the_groups_said(
        answers, complete, expected):
    """REQ-205: la tabla de decisión. Un «si» o un «no» valen solo con una cita ubicada; que la
    condición no se da por el silencio de la oferta vale solo con la lectura completa y sin que
    ningún grupo haya citado nada; en cualquier otro caso, «no se sabe»."""
    assert condition.decide(answers, complete=complete) == expected


def test_a_yes_or_a_no_without_a_located_quote_counts_as_not_stated():
    """REQ-205 (P3): lo que cuenta de lo que dijo el modelo."""
    assert condition.effective_answer("si", []) == "no_consta"
    assert condition.effective_answer("no", []) == "no_consta"
    assert condition.effective_answer("si", [{"tipo": "portal"}]) == "si"
    assert condition.effective_answer("no_consta", [{"tipo": "portal"}]) == "no_consta"


# --- 2. La regla -------------------------------------------------------------------------------

OPTION_TEXT = "Si el oferente subcontrata, acompañará la nómina de subcontratistas."


def verdict(answer_, basis="", why="", quotes=(), text=SUBCONTRACT, option=""):
    return condition.Verdict(
        condition.Condition(text, text.lower(), condition.ORIGIN_TENDER, option), answer_, basis,
        why, list(quotes), ["oferta.pdf"])


def requirement(**fields):
    return SimpleNamespace(number=7, category="formal", items=[], applicability="condicional",
                           depends_on=SUBCONTRACT, proposed={}, **fields)


def pair_of(combined, verdict_, *, groups=(), records=(), quotes=True, **fields):
    return SimpleNamespace(
        combined=combined, requirement=requirement(**fields), condition=verdict_,
        text=SimpleNamespace(text=OPTION_TEXT, quotes=[SimpleNamespace(text=OPTION_TEXT)] if quotes
                             else []),
        groups=list(groups), conditions={0: [dict(r) for r in records]}, datos=[])


def ctx_of(offer=0):
    documents = [SimpleNamespace(document=SimpleNamespace(title=t)) for t in ("oferta.pdf",)]
    return SimpleNamespace(offer=offer, offer_text=SimpleNamespace(documents=documents))


SILENCE = combine.Combined(outcome="sin_documento", exigence="documento")
NO_DATA = combine.Combined(outcome="no_determinado", doubt="sin_dato")
NOT_GIVEN = verdict("no_se_da", "cita", quotes=[{"tipo": "oferta", "documento": "oferta.pdf",
                                                  "pagina": 1, "texto": OWN_STAFF}])


@pytest.mark.parametrize("combined", [SILENCE, NO_DATA,
                                      combine.Combined(outcome="no_determinado")])
def test_a_condition_that_is_not_given_leaves_the_requirement_not_applicable(combined):
    """REQ-205: con la condición que no se da y sin nada propio del requisito en la oferta, «No aplica»:
    «cumple» con `aplica` falso, la regla, la condición verificada con su cita, la explicación con la
    cláusula y el dato, y sin pregunta."""
    pair = pair_of(combined, NOT_GIVEN)
    assert rules.apply(pair, ctx_of()) == "condicion_no_se_da"
    result = pair.combined
    assert result.outcome == "cumple" and result.facts["aplica"] is False
    assert result.facts["regla"] == "condicion_no_se_da" and not result.question and not result.ask
    assert SUBCONTRACT in result.explanation and OWN_STAFF in result.explanation
    checked = result.facts["condicion_verificada"]
    assert checked["respuesta"] == "no_se_da" and checked["fundamento"] == "cita"
    assert checked["citas"][0]["texto"] == OWN_STAFF and checked["condicion"] == SUBCONTRACT
    assert not_applicable.result_label(result) == "No aplica (condición que no se da)"
    assert not_applicable.outcome_key(result) == "no_aplica"
    assert result.facts["version_reglas"] == "reglas-v25"


def test_a_condition_that_is_not_given_by_the_whole_offer_names_the_documents_read():
    """REQ-205 (P3): sin cita, el fundamento son los documentos leídos, nombrados."""
    silent = verdict("no_se_da", "lectura_completa")
    pair = pair_of(SILENCE, silent)
    assert rules.apply(pair, ctx_of()) == "condicion_no_se_da"
    assert "«oferta.pdf»" in pair.combined.explanation
    assert pair.combined.facts["documentos_leidos"] == ["oferta.pdf"]
    assert pair.combined.facts["condicion_verificada"]["fundamento"] == "lectura_completa"


def test_a_condition_that_is_given_is_evaluated_as_always():
    """REQ-205: con la condición que se da, la regla no decide."""
    pair = pair_of(SILENCE, verdict("se_da", "cita"))
    assert rules.apply(pair, ctx_of()) is None and pair.combined is SILENCE


def test_a_requirement_that_concludes_on_its_own_gives_way_to_the_condition_or_goes_to_review():
    """REQ-205 (doble llave), reescrito por T-465 (REQ-235; antes: todo esto se evaluaba normal): la condición
    que no se da por una cita de la oferta manda. Con la lectura propia en «cumple» (o citas y datos
    sueltos) es «No aplica» con `lectura_propia`; con «no cumple», «Para revisar» con las dos conclusiones;
    una conclusión que no se pudo sostener sigue bloqueando."""
    cite = SimpleNamespace(text="Nómina de subcontratistas", span=(1, 0, 5))
    own = [
        (pair_of(combine.Combined(outcome="cumple", citations=[cite]), NOT_GIVEN), "condicion_no_se_da"),
        (pair_of(NO_DATA, NOT_GIVEN, groups=[SimpleNamespace(
            index=0, result="no_consta", citations=[cite], portal=[])]), "condicion_no_se_da"),
        (pair_of(NO_DATA, NOT_GIVEN, groups=[SimpleNamespace(
            index=0, result="no_cumple", citations=[], portal=[])]), "condicion_sin_determinar"),
        (pair_of(NO_DATA, NOT_GIVEN, records=[{"resultado": "cumple", "resultado_modelo": "cumple"}]),
         "condicion_no_se_da"),
        (pair_of(combine.Combined(outcome="no_determinado", doubt="sin_dato", proposed="no_cumple"),
                 NOT_GIVEN), "condicion_sin_determinar"),
        (pair_of(combine.Combined(outcome="no_determinado", doubt="sin_cita", proposed="no_cumple"),
                 NOT_GIVEN), None),   # una conclusión que no se pudo sostener sigue bloqueando
        (pair_of(combine.Combined(outcome="no_determinado", doubt="sin_dato",
                                  portal=[{"item": 1, "kind": "total", "text": "x"}]), NOT_GIVEN),
         "condicion_no_se_da"),
    ]
    for pair, expected in own:
        before = pair.combined
        assert rules.apply(pair, ctx_of()) == expected, before
        if expected is None:
            assert pair.combined is before and not not_applicable.is_not_applicable(pair.combined)
        elif expected == "condicion_no_se_da":
            assert not_applicable.is_not_applicable(pair.combined)
        else:
            checked = pair.combined.facts["condicion_verificada"]
            assert checked["por_que_no_se_sabe"] == "lectura_contradice_condicion"


@pytest.mark.parametrize("combined", [
    combine.Combined(outcome="sin_documento", exigence="documento", unread_warning=True),
    combine.Combined(outcome="no_determinado", doubt="lectura_incompleta", unread_warning=True),
])
def test_with_an_incomplete_reading_the_condition_is_never_not_applicable(combined):
    """REQ-205 (guarda de `criteria.complete`): con partes de la oferta sin leer ni siquiera el
    «no» con cita deja «No aplica»; queda sin determinar, por lectura incompleta, y la pregunta nombra
    la condición."""
    pair = pair_of(combined, NOT_GIVEN)
    assert rules.apply(pair, ctx_of()) == "condicion_sin_determinar"
    result = pair.combined
    assert result.outcome == "no_determinado" and result.doubt == "lectura_incompleta"
    assert not not_applicable.is_not_applicable(result)
    assert f"«{SUBCONTRACT}»" in result.question and result.question.startswith("¿La oferta cumple")
    assert result.facts["condicion_verificada"]["por_que_no_se_sabe"] == "lectura_incompleta"


def test_a_condition_that_cannot_be_known_leaves_the_point_undetermined_and_names_it():
    """REQ-205: si no se sabe si se da, el punto queda sin determinar con su motivo y la pregunta nombra
    la condición; nunca «No aplica»."""
    unknown = verdict("no_se_sabe", why="contradiccion")
    pair = pair_of(SILENCE, unknown)
    assert rules.apply(pair, ctx_of()) == "condicion_sin_determinar"
    result = pair.combined
    assert result.outcome == "no_determinado" and result.doubt == "sin_dato" and result.ask
    assert result.question == combine.condition_question(SUBCONTRACT)
    assert "se contradicen" in result.explanation and f"«{SUBCONTRACT}»" in result.explanation
    assert result.facts["condicion_verificada"]["respuesta"] == "no_se_sabe"
    assert result.facts["condicion_verificada"]["por_que_no_se_sabe"] == "contradiccion"
    assert "aplica" not in result.facts


@pytest.mark.parametrize("combined", [
    combine.Combined(outcome="no_determinado", doubt="externo"),
    combine.Combined(outcome="no_determinado", doubt="pendiente_informe_tecnico"),
    combine.Combined(outcome="no_determinado", doubt="no_se_pudo_evaluar"),
    combine.Combined(outcome="no_determinado", doubt="sin_corroborar"),
])
def test_a_point_another_rule_or_the_reading_already_explained_is_not_overridden(combined):
    """REQ-205: lo que no se sabe de la condición no pisa el motivo de otra regla ni de la lectura del
    requisito; ni con la condición que no se da se pisa un documento externo (el «No aplica» sí
    corre antes, como la opción)."""
    pair = pair_of(combined, verdict("no_se_sabe", why="contradiccion"))
    assert condition.rule(pair, ctx_of()) is None


def test_a_technical_row_is_decided_by_the_technical_rule_when_the_condition_is_unknown():
    """REQ-205: la fila técnica no se pisa por una condición que no se sabe."""
    pair = pair_of(NO_DATA, verdict("no_se_sabe", why="contradiccion"))
    pair.requirement.category = "tecnico"
    assert condition.rule(pair, ctx_of()) is None


def test_without_the_requirement_quote_the_rule_says_nothing():
    """REQ-205: sin la cita del pliego ubicada, la regla no decide."""
    pair = pair_of(SILENCE, NOT_GIVEN, quotes=False)
    assert rules.apply(pair, ctx_of()) is None


def test_the_rule_takes_the_place_of_the_option_rule_and_the_marked_rule_is_gone():
    """REQ-205 (plan, «Qué reemplaza»): `condition.rule` está en el segundo lugar de `rules.py`, el
    de la regla de la opción; `options.marked_rule` ya no está; las demás reglas, en su orden."""
    from evaluon.assessment import absence, calculations, externals, guarantee_form, options
    from evaluon.assessment import portal_facts, presentation, signature, technical, unreadable

    assert rules.RULES == (guarantee_form.rule, condition.rule, presentation.rule, externals.rule,
                           technical.rule, unreadable.rule, calculations.rule, portal_facts.rule,
                           signature.rule, absence.rule)
    assert not hasattr(options, "rule") and not hasattr(options, "marked_rule")
    assert options.NAMES["mipyme"] == "MiPyME"


# --- Qué es una condición usable ---------------------------------------------------------------


@pytest.mark.parametrize("fields, expected", [
    # el pliego pone la condición
    (dict(depends_on=SUBCONTRACT), ("pliego", SUBCONTRACT)),
    (dict(depends_on="  Si  el oferente\n subcontrata parte "), ("pliego",
                                                                  "Si el oferente subcontrata parte")),
    # una matriz anterior: la opción de la matriz
    (dict(applicability="todos", depends_on="", proposed={"opcion": "mipyme"}),
     ("matriz_opcion", "La oferta usa la opción «MiPyME»")),
    (dict(depends_on="", proposed={"opcion": "subcontratacion"}),
     ("matriz_opcion", "La oferta usa la opción «subcontratación»")),
    (dict(depends_on="mipyme", proposed={"opcion": "mipyme"}),
     ("matriz_opcion", "La oferta usa la opción «MiPyME»")),
])
def test_what_makes_a_usable_condition(fields, expected):
    """REQ-205: la condición sale del `depends_on` del pliego y, para una matriz anterior, de la opción
    con nombre de la matriz."""
    base = {"applicability": "condicional", "depends_on": "", "proposed": {}}
    found, problem = condition.of_requirement(SimpleNamespace(**{**base, **fields}))
    assert problem == "" and (found.origin, found.text) == expected


@pytest.mark.parametrize("fields, problem", [
    (dict(depends_on=""), "sin_condicion"),
    (dict(depends_on="   "), "sin_condicion"),
    (dict(depends_on="subcontrata"), "condicion_muy_corta"),
    (dict(depends_on="si aplica"), "condicion_muy_corta"),
    (dict(depends_on="x " * 3), "condicion_muy_corta"),
    (dict(depends_on="", proposed={"opcion": "otra"}), "sin_condicion"),
    (dict(depends_on="", proposed={"opcion": "opcion"}), "sin_condicion"),
])
def test_a_conditional_requirement_without_a_usable_condition_never_gets_one(fields, problem):
    """REQ-205: sin `depends_on`, o con uno de una palabra o de menos de 12 caracteres (aviso H-1 de
    la verificación de T-388), y sin una opción con nombre, el requisito no tiene condición: se evalúa
    normal."""
    base = {"applicability": "condicional", "depends_on": "", "proposed": {}}
    assert condition.of_requirement(SimpleNamespace(**{**base, **fields})) == (None, problem)


def test_a_requirement_that_is_not_conditional_has_no_condition():
    """REQ-205: ni la clase `todos` sin opción ni una matriz anterior sin opción."""
    for fields in ({"applicability": "todos", "depends_on": SUBCONTRACT},
                   {"applicability": "todos", "depends_on": ""}):
        assert condition.of_requirement(SimpleNamespace(proposed={}, **fields)) == (None, "")
    assert condition.of_requirement(SimpleNamespace(number=1)) == (None, "")


def test_the_same_condition_written_with_other_case_or_accents_is_one_condition():
    """REQ-205: las condiciones distintas se agrupan por su texto sin acentos ni mayúsculas."""
    def row(number, text):
        return SimpleNamespace(
            requirement=SimpleNamespace(number=number, applicability="condicional", proposed={},
                                        depends_on=text),
            text=SimpleNamespace(quotes=[1]), anomalies=[])

    pairs = [row(1, "Si el oferente subcontrata parte de la prestación"),
             row(2, "SI EL OFERENTE SUBCONTRATA PARTE DE LA PRESTACIÓN"),
             row(3, "si el oferente subcontrata  parte de la prestacion"),
             row(4, "Si el oferente es una MiPyME inscripta"), row(5, "subcontrata")]
    found = condition.collect(pairs)
    assert [len(entry.pairs) for entry in found.values()] == [3, 1]
    assert pairs[4].anomalies == [{"type": "condicion_no_usable", "requirement": 5,
                                   "motivo": "condicion_muy_corta"}]


# --- 3. De punta a punta con el doble ----------------------------------------------------------


def test_a_condition_that_the_offer_shows_it_does_not_meet_is_not_applicable_with_its_quote(
        own_staff, operator_user, procedure, model):
    """REQ-205: la condición que la oferta dice que no se da (con la oración ubicada) deja el requisito
    «No aplica» con la cláusula del pliego, la condición y el dato de la oferta con su cita."""
    number = condition_of(procedure, operator_user)
    model.conditions(says_no)
    _, runs = run_all(operator_user, procedure, offers=[own_staff])
    result = results_of(runs[0])[number]
    assert result.outcome == "cumple" and result.facts["aplica"] is False
    assert result.facts["regla"] == "condicion_no_se_da" and result.doubt == ""
    assert not_applicable.shows_not_applicable(result)
    assert SUBCONTRACT in result.explanation and "sin subcontratar ninguna parte" in result.explanation
    checked = result.facts["condicion_verificada"]
    assert checked["fundamento"] == "cita" and checked["origen"] == "pliego"
    cite = checked["citas"][0]
    assert cite["tipo"] == "oferta" and cite["documento"] == "oferta.pdf" and cite["pagina"] == 1
    assert cite["texto"].startswith("El servicio se presta con personal propio")  # el recorte literal
    assert result.citations.filter(kind="pliego").exists()                  # la cláusula del pliego
    assert not am.Question.objects.filter(result=result).exists()
    assert runs[0].counts["by_outcome"]["no_aplica"] == 1
    assert runs[0].counts["by_rule"]["condicion_no_se_da"] == 1


def test_a_condition_the_whole_offer_is_silent_about_is_not_applicable_naming_the_documents(
        offer, operator_user, procedure, model):
    """REQ-205: la oferta leída completa que no menciona la condición: «No aplica» con los documentos
    leídos nombrados (sin cita de la oferta)."""
    number = condition_of(procedure, operator_user)
    _, runs = run_all(operator_user, procedure, offers=[offer])
    result = results_of(runs[0])[number]
    assert result.facts["regla"] == "condicion_no_se_da" and result.facts["aplica"] is False
    checked = result.facts["condicion_verificada"]
    assert checked["fundamento"] == "lectura_completa" and checked["citas"] == []
    assert checked["documentos_leidos"] == ["oferta.pdf", "constancia.pdf"]
    assert "«oferta.pdf», «constancia.pdf»" in result.explanation
    assert not result.unread_pages_warning


def test_a_condition_that_is_given_is_evaluated_as_always(
        subcontracts, operator_user, procedure, model):
    """REQ-205: la condición que la oferta cumple (un «si» con cita ubicada): el requisito se evalúa
    normal (acá, «cumple» con su propia cita) y la comprobación queda en el punto."""
    number = condition_of(procedure, operator_user)
    model.conditions(lambda call: conditional("si", call.quote(SUBCONTRACTS)))
    model.evaluates(lambda call: says("cumple", call.quote(SUBCONTRACTS))
                    if UNDERSTAND in call.requirement else None)
    _, runs = run_all(operator_user, procedure, offers=[subcontracts])
    result = results_of(runs[0])[number]
    assert result.outcome == "cumple" and result.facts.get("aplica") is not False
    assert result.facts.get("regla") != "condicion_no_se_da"
    assert result.facts["condicion_verificada"]["respuesta"] == "se_da"
    assert result.citations.filter(kind="oferta").exists()


def test_an_unread_page_leaves_the_condition_unknown_and_the_question_names_it(
        procedure, operator_user, model):
    """REQ-205: con una página de la oferta que no se pudo leer, la oferta que calla sobre la condición
    no deja «No aplica»: sin determinar por lectura incompleta y la pregunta nombra la condición."""
    unread = make_offer(procedure, operator_user, "Con una página ilegible", {
        "firmado.pdf": ["Se adjunta la copia del documento de identidad.", ""]},
        unread=[("firmado.pdf", 2)])
    number = condition_of(procedure, operator_user)
    _, runs = run_all(operator_user, procedure, offers=[unread])
    result = results_of(runs[0])[number]
    assert result.outcome == "no_determinado" and result.doubt == "lectura_incompleta"
    assert result.facts["regla"] == "condicion_sin_determinar"
    assert result.facts["condicion_verificada"]["por_que_no_se_sabe"] == "lectura_incompleta"
    assert not not_applicable.is_not_applicable(result)
    question = am.Question.objects.get(result=result).text
    assert f"¿La oferta cumple la condición «{SUBCONTRACT}»?" in question
    assert "firmado.pdf, página 2" in question and result.unread_pages_warning


def test_a_yes_without_a_located_quote_counts_as_not_stated_with_its_anomaly(
        offer, operator_user, procedure, model):
    """REQ-205 (P3): un «si» cuya cita no está en la oferta cuenta como «no consta», con anomalía, y no
    deja «No aplica» por el silencio: el punto queda sin determinar."""
    number = condition_of(procedure, operator_user)
    model.conditions(lambda call: conditional("si", ("D1", "El oferente subcontrata a un tercero.")))
    _, runs = run_all(operator_user, procedure, offers=[offer])
    result = results_of(runs[0])[number]
    assert result.outcome == "no_determinado" and not not_applicable.is_not_applicable(result)
    assert result.facts["condicion_verificada"]["por_que_no_se_sabe"] == "si_sin_cita"
    group = result.facts["condicion_verificada"]["grupos"][0]
    assert group["respondio"] == "si" and group["cuenta"] == "no_consta"
    types = [a["type"] for a in runs[0].anomalies]
    assert "condicion_si_sin_cita" in types
    step = am.Step.objects.get(run=runs[0], purpose="condicion")
    assert {a["type"] for a in step.anomalies} >= {"condicion_si_sin_cita"}


def test_two_groups_that_contradict_each_other_leave_the_condition_unknown(
        big_offer, operator_user, procedure, model, fake_ai):
    """REQ-205: un grupo dice «si» y otro «no», los dos con su cita: la condición no se sabe y no hay
    «No aplica». Un pedido por grupo."""
    number = condition_of(procedure, operator_user)

    def groups(call):
        text = "".join(call.documents.values())
        if "Primera" in text:
            return conditional("si", call.quote("Primera"))
        if "Segunda" in text:
            return conditional("no", call.quote("El plazo es de sesenta días"))
        return None

    model.conditions(groups)
    _, runs = run_all(operator_user, procedure)
    result = results_of(runs[0])[number]
    assert len(model.condition_calls) == 3
    assert result.facts["condicion_verificada"]["por_que_no_se_sabe"] == "contradiccion"
    assert result.outcome == "no_determinado" and not not_applicable.is_not_applicable(result)
    assert [g["grupo"] for g in result.facts["condicion_verificada"]["grupos"]] == [0, 1, 2]


def test_a_requirement_that_concludes_with_another_quote_gives_way_to_the_condition_that_is_not_given(
        own_staff, operator_user, procedure, model):
    """REQ-205 (doble llave; reescrito en T-411, ajuste A y por T-465, REQ-235; antes: se evaluaba normal): el
    paso dice, con cita de la oferta, que la condición no se da y la lectura del requisito concluye «cumple»
    apoyada en OTRA oración: manda la condición, «No aplica», y la conclusión dejada de lado queda guardada."""
    number = condition_of(procedure, operator_user)
    model.conditions(says_no)
    model.evaluates(lambda call: says("cumple", call.quote("Los precios se cotizan en pesos"))
                    if UNDERSTAND in call.requirement else None)
    _, runs = run_all(operator_user, procedure, offers=[own_staff])
    result = results_of(runs[0])[number]
    assert result.facts["regla"] == "condicion_no_se_da" and result.facts["aplica"] is False
    assert not_applicable.shows_not_applicable(result)
    checked = result.facts["condicion_verificada"]
    assert checked["respuesta"] == "no_se_da"
    assert "lectura_propia_mismo_texto" not in checked
    assert checked["lectura_propia"]["resultado"] == "cumple"


@pytest.mark.parametrize("conclusion", ["cumple", "no_cumple"])
def test_the_same_sentence_that_proves_the_condition_is_not_given_does_not_show_the_topic(
        conclusion, own_staff, operator_user, procedure, model):
    """REQ-205 (T-411, ajuste A; S1a del caso inventado): la lectura propia del requisito cita la MISMA
    oración que prueba que la condición no se da y concluye (en cualquier sentido): el punto sale «No
    aplica» con la cita de la condición, y el registro dice qué cita se ignoró (P6)."""
    number = condition_of(procedure, operator_user)
    model.conditions(says_no)
    model.evaluates(lambda call: says(conclusion, call.quote("sin subcontratar ninguna parte"))
                    if UNDERSTAND in call.requirement else None)
    _, runs = run_all(operator_user, procedure, offers=[own_staff])
    result = results_of(runs[0])[number]
    assert result.facts["regla"] == "condicion_no_se_da" and result.facts["aplica"] is False
    assert not_applicable.shows_not_applicable(result)
    checked = result.facts["condicion_verificada"]
    assert checked["fundamento"] == "cita" and checked["citas"][0]["texto"].startswith("El servicio")
    ignored = checked["lectura_propia_mismo_texto"]
    assert ignored and ignored[0]["documento"] == "oferta.pdf" and ignored[0]["pagina"] == 1
    assert "sin subcontratar" in ignored[0]["texto"]
    assert not am.Question.objects.filter(result=result).exists()


def test_the_same_sentence_plus_another_quote_gives_way_to_the_condition_that_is_not_given(
        own_staff, operator_user, procedure, model):
    """REQ-205 (T-411, ajuste A; reescrito por T-465, REQ-235; antes: se evaluaba normal): la lectura propia
    cita la oración de la condición y además otra de la oferta y concluye «cumple»: manda la condición."""
    number = condition_of(procedure, operator_user)
    model.conditions(says_no)
    model.evaluates(lambda call: says(
        "cumple", call.quote("sin subcontratar ninguna parte"), call.quote("Los precios se cotizan en pesos"))
        if UNDERSTAND in call.requirement else None)
    _, runs = run_all(operator_user, procedure, offers=[own_staff])
    result = results_of(runs[0])[number]
    assert result.facts["regla"] == "condicion_no_se_da" and result.facts["aplica"] is False
    assert result.facts["condicion_verificada"]["lectura_propia"]["resultado"] == "cumple"


def test_a_contradicting_offer_leaves_the_point_undetermined_naming_the_condition_even_with_quotes(
        procedure, operator_user, model):
    """REQ-205 (T-411, ajuste B; S9 del caso inventado): la oferta dice en un documento que subcontrata
    y en otro que no; el paso queda «no se sabe» por contradicción y la lectura propia cita los dos
    textos sin concluir: el punto queda sin determinar con la regla `condicion_sin_determinar`, la
    pregunta nombra la condición y las dos citas siguen a la vista."""
    both = make_offer(procedure, operator_user, "Oferente que se contradice", {
        "oferta.pdf": [SUBCONTRACTS], "aclaracion.pdf": [OWN_STAFF]})
    number = condition_of(procedure, operator_user)
    model.conditions(lambda call: conditional(
        "no_consta", call.quote(SUBCONTRACTS), call.quote("sin subcontratar ninguna parte")))
    model.evaluates(lambda call: says(
        "no_determinado", call.quote(SUBCONTRACTS), call.quote("sin subcontratar ninguna parte"))
        if UNDERSTAND in call.requirement else None)
    _, runs = run_all(operator_user, procedure, offers=[both])
    result = results_of(runs[0])[number]
    assert result.outcome == "no_determinado"
    assert result.facts["regla"] == "condicion_sin_determinar"
    assert result.facts["condicion_verificada"]["por_que_no_se_sabe"] == "contradiccion"
    assert f"«{SUBCONTRACT}»" in am.Question.objects.get(result=result).text
    assert result.citations.filter(kind="oferta").count() == 2


def test_a_no_cumple_of_the_reading_is_not_firm_when_the_condition_is_unknown(
        procedure, operator_user, model):
    """REQ-205 (T-411, ajuste B): la lectura propia dice «no cumple» con su cita y la condición queda
    «no se sabe»: el requisito podría no aplicar, el punto queda sin determinar y la cita se conserva."""
    both = make_offer(procedure, operator_user, "Oferente que se contradice", {
        "oferta.pdf": [SUBCONTRACTS], "aclaracion.pdf": [OWN_STAFF]})
    number = condition_of(procedure, operator_user)
    model.conditions(lambda call: conditional(
        "no_consta", call.quote(SUBCONTRACTS), call.quote("sin subcontratar ninguna parte")))
    model.evaluates(lambda call: says("no_cumple", call.quote(SUBCONTRACTS))
                    if UNDERSTAND in call.requirement else None)
    _, runs = run_all(operator_user, procedure, offers=[both])
    result = results_of(runs[0])[number]
    assert result.outcome == "no_determinado" and result.facts["regla"] == "condicion_sin_determinar"
    assert result.citations.filter(kind="oferta").exists()


@pytest.mark.parametrize("fields", [
    {"depends_on": ""}, {"depends_on": "subcontrata"}, {"depends_on": "si aplica"}])
def test_a_conditional_requirement_without_a_usable_condition_is_evaluated_normally(
        offer, operator_user, procedure, model, fields):
    """REQ-205: sin `depends_on`, o con uno de una palabra o de menos de 12 caracteres, el requisito
    nunca sale «No aplica»: se evalúa normal, no hay pedido de condición y queda una anomalía."""
    number = number_of(procedure, UNDERSTAND)
    conditional_version(procedure, operator_user,
                        {number: {"applicability": A.CONDICIONAL, **fields}})
    _, runs = run_all(operator_user, procedure, offers=[offer])
    result = results_of(runs[0])[number]
    assert not not_applicable.is_not_applicable(result)
    assert result.facts.get("regla") != "condicion_no_se_da"
    assert "condicion_verificada" not in result.facts and model.condition_calls == []
    assert [a for a in runs[0].anomalies if a["type"] == "condicion_no_usable"
            and a["requirement"] == number]
    assert runs[0].counts["conditions"]["checked"] == 0


def test_a_condition_shared_by_three_requirements_is_asked_once(
        own_staff, operator_user, procedure, model):
    """REQ-205: una condición que comparten tres requisitos (escrita con otras mayúsculas y acentos) se
    pide una vez; los tres quedan «No aplica» con la misma comprobación."""
    numbers = [number_of(procedure, needle) for needle in (
        UNDERSTAND, "declaración jurada", "Mantener la validez")]
    conditional_version(procedure, operator_user, {
        numbers[0]: {"applicability": A.CONDICIONAL, "depends_on": SUBCONTRACT},
        numbers[1]: {"applicability": A.CONDICIONAL, "depends_on": SUBCONTRACT.upper()},
        numbers[2]: {"applicability": A.CONDICIONAL,
                     "depends_on": "SI EL OFERENTE SUBCONTRATA PARTE DE LA PRESTACIÓN"}})
    model.conditions(says_no)
    _, runs = run_all(operator_user, procedure, offers=[own_staff])
    assert len(model.condition_calls) == 1
    got = results_of(runs[0])
    assert [got[n].facts["regla"] for n in numbers] == ["condicion_no_se_da"] * 3
    assert len({json.dumps(got[n].facts["condicion_verificada"]["grupos"]) for n in numbers}) == 1
    assert runs[0].counts["conditions"] == {"checked": 1, "by_answer": {"no_se_da": 1},
                                            "model_requests": 1, "requirements": 3}
    assert am.Step.objects.filter(run=runs[0], purpose="condicion").count() == 1


def test_the_guarantee_form_rule_still_decides_before_the_condition(offer, portal):
    """REQ-205: la regla de la forma de garantía no cambia y decide antes: el requisito de una forma
    que la oferta no eligió es «No aplica (forma de garantía no elegida)» aunque la condición también
    diga que no se da (o no se sepa); sin ese dato del Portal, decide la condición."""
    chosen_form(portal, offer, "Seguros")
    text = PAGARE_LIMIT
    pair = pair_of(combine.Combined(outcome="no_determinado", doubt="sin_dato"), NOT_GIVEN)
    pair.text = SimpleNamespace(text=text, quotes=[SimpleNamespace(text=text)])
    assert rules.apply(pair, ctx_of(offer)) == "forma_garantia_no_elegida"
    assert not_applicable.label_of(pair.combined) == "No aplica (forma de garantía no elegida)"
    assert "condicion_verificada" not in pair.combined.facts


def test_each_request_is_recorded_with_its_instruction_parameters_what_was_read_and_the_answer(
        own_staff, operator_user, procedure, model, settings):
    """REQ-205, P6: cada pedido queda como un `Step` de propósito `condicion`: la instrucción con su
    versión y su huella, el pedido tal como salió (modelo y parámetros), los documentos que leyó, lo
    que respondió y lo que el sistema interpretó; la corrida lo cuenta y guarda la versión."""
    number = condition_of(procedure, operator_user)
    model.conditions(says_no)
    _, runs = run_all(operator_user, procedure, offers=[own_staff])
    run = runs[0]
    step = am.Step.objects.get(run=run, purpose=am.Purpose.CONDICION)
    assert step.requirement is None and step.group_index == 0
    record = step.parsed["instruccion"]
    assert record["nombre"] == "condicion" and record["version"] == "condicion-v1"
    assert record["sha256"] == prompting.prompt_hash(prompting.load_prompt("condicion"))
    assert step.request["response_format"] and step.request["messages"][0]["role"] == "system"
    assert step.request["model"] and step.request["seed"] == settings.GENERATION_SEED
    assert step.request["max_tokens"] == settings.ASSESSMENT_MAX_OUTPUT_TOKENS
    assert step.request["temperature"] == settings.GENERATION_TEMPERATURE
    assert step.documents and step.documents[0]["document"]            # lo que leyó
    assert json.loads(step.raw_output)["se_da"] == "no"                 # lo que respondió
    assert step.parsed["se_da"] == "no" and step.parsed["se_da_efectivo"] == "no"
    assert step.parsed["condicion"] == SUBCONTRACT and step.parsed["requisitos"] == [number]
    assert step.parsed["citas_ubicadas"][0]["texto"].startswith("El servicio se presta")
    assert step.prompt_tokens is not None and step.completion_tokens is not None
    assert run.prompt_versions["condicion"] == "condicion-v1"
    assert run.prompt_versions["huellas"]["condicion"] == record["sha256"]
    assert run.counts["conditions"]["model_requests"] == 1
    assert run.counts["model_requests"] >= 1 + 1
    checked = results_of(run)[number].facts["condicion_verificada"]
    assert checked["instruccion"]["version"] == "condicion-v1" and checked["pedidos"] == 1
    assert checked["grupos"] == [{"grupo": 0, "respondio": "no", "cuenta": "no",
                                  "citas_escritas": 1, "citas_ubicadas": 1, "problema": "",
                                  "pasos": [checked["grupos"][0]["pasos"][0]]}]


def test_every_cell_of_a_run_with_conditions_is_one_of_the_three_outputs(
        own_staff, subcontracts, offer, operator_user, procedure, model):
    """REQ-205, REQ-120: con una condición que no se da, una que se da, una que no se sabe y una sin
    texto usable, cada celda sigue siendo «cumple» con fundamento, «no cumple» con cita o «no
    determinado» con su pregunta."""
    first, second, third = (number_of(procedure, n) for n in (
        UNDERSTAND, "declaración jurada", "Mantener la validez"))
    conditional_version(procedure, operator_user, {
        first: {"applicability": A.CONDICIONAL, "depends_on": SUBCONTRACT},
        second: {"applicability": A.CONDICIONAL,
                 "depends_on": "si el oferente es una micro, pequeña o mediana empresa"},
        third: {"applicability": A.CONDICIONAL, "depends_on": "subcontrata"}})

    def script(call):
        if "subcontrata" in call.condition:
            return says_no(call) if call.quote(OWN_STAFF[:20]) else conditional("no_consta")
        return conditional("si", ("D1", "Texto que no está en ningún lado.")) \
            if call.documents else None

    model.conditions(script)
    _, runs = run_all(operator_user, procedure, offers=[own_staff, subcontracts, offer])
    for run in runs:
        for result in run.results.all():
            problem = combine.cell_problem(
                result.outcome, doubt=result.doubt,
                has_question=am.Question.objects.filter(result=result).exists(),
                has_citation=result.citations.exclude(kind__in=("pliego", "norma")).exists(),
                facts=result.facts, explanation=result.explanation)
            assert problem == "", (run.offer.number, result.requirement.number, problem)


# --- Una matriz anterior: la opción de la matriz es la condición -----------------------------------


def test_a_matrix_from_before_the_classification_uses_the_option_of_the_row(
        offer, operator_user, procedure, model):
    """REQ-205: una fila con `proposed["opcion"]` y sin clase (una matriz anterior) sigue funcionando:
    la condición es la opción, se comprueba una vez y, si toda la oferta la calla, «No aplica»."""
    first, second = (number_of(procedure, n) for n in (UNDERSTAND, "declaración jurada"))
    conditional_version(procedure, operator_user, {
        first: {"proposed": {"opcion": "mipyme"}}, second: {"proposed": {"opcion": "mipyme"}}})
    _, runs = run_all(operator_user, procedure, offers=[offer])
    got = results_of(runs[0])
    assert len(model.condition_calls) == 1
    assert model.condition_calls[0].condition == "La oferta usa la opción «MiPyME»"
    for number in (first, second):
        facts = got[number].facts
        assert facts["regla"] == "condicion_no_se_da" and facts["aplica"] is False
        assert facts["condicion_verificada"]["origen"] == "matriz_opcion"
        assert facts["condicion_verificada"]["opcion"] == "mipyme"


def test_an_option_without_a_name_is_not_a_condition(offer, operator_user, procedure, model):
    """REQ-205: la opción «otra» de la matriz no dice cuál es: sin condición, sin pedido y sin «No
    aplica»; queda la anomalía."""
    number = number_of(procedure, UNDERSTAND)
    conditional_version(procedure, operator_user, {number: {"proposed": {"opcion": "otra"}}})
    _, runs = run_all(operator_user, procedure, offers=[offer])
    assert model.condition_calls == []
    assert not not_applicable.is_not_applicable(results_of(runs[0])[number])
    assert any(a["type"] == "condicion_no_usable" for a in runs[0].anomalies)


# --- 4. El pedido que no responde, el Portal y la matriz sin requisitos -----------------------------


@pytest.fixture(autouse=True)
def waits(monkeypatch):
    """La espera entre intentos no se hace."""
    monkeypatch.setattr(evaluate, "_wait", lambda seconds: None)


TIMEOUT = ServiceTimeoutError("generation: sin respuesta en 300 s", service="generation")


def silent(call):
    raise TIMEOUT


def test_a_condition_request_that_does_not_answer_leaves_the_condition_unknown_and_the_offer_goes_on(
        offer, operator_user, procedure, model):
    """REQ-205, REQ-211 (aviso de T-392): si el pedido de la condición no responde en los dos intentos,
    la condición queda «no se sabe», nunca «No aplica»; el resto de la oferta se evalúa y se guarda, y
    la corrida lo deja anotado."""
    number = condition_of(procedure, operator_user)
    model.conditions(silent)
    model.evaluates(lambda call: says("cumple", call.quote(DECLARATION))
                    if "declaración jurada" in call.requirement else None)
    _, runs = run_all(operator_user, procedure, offers=[offer])
    run = runs[0]
    got = results_of(run)
    result = got[number]
    assert result.outcome == "no_determinado" and not not_applicable.is_not_applicable(result)
    assert result.facts["condicion_verificada"]["por_que_no_se_sabe"] == "sin_respuesta"
    assert "no obtuvo respuesta" in result.explanation
    assert got[number_of(procedure, "declaración jurada")].outcome == "cumple"
    assert len(got) == run.counts["pairs"]
    notes = [a for a in run.anomalies if a["type"] == "condicion_sin_respuesta"]
    assert len(notes) == 1 and notes[0]["requisitos"] == [number] and notes[0]["attempts"] == 2
    assert am.Step.objects.filter(run=run, purpose="condicion").count() == 2     # los dos intentos


def test_a_condition_request_that_fails_once_is_retried_and_decides(
        own_staff, operator_user, procedure, model):
    """REQ-205, REQ-211: el primer intento falla y el segundo responde: la condición se comprueba
    como siempre."""
    number = condition_of(procedure, operator_user)
    seen = []

    def script(call):
        seen.append(call.number)
        if len(seen) == 1:
            raise TIMEOUT
        return says_no(call)

    model.conditions(script)
    _, runs = run_all(operator_user, procedure, offers=[own_staff])
    assert results_of(runs[0])[number].facts["regla"] == "condicion_no_se_da"
    assert len(seen) == 2


def test_three_conditions_in_a_row_without_an_answer_cut_the_offer_as_the_engine_being_down(
        offer, operator_user, procedure, model, settings):
    """REQ-211: el corte por motor caído sigue valiendo en el paso de la condición: tres pedidos
    seguidos sin respuesta (condiciones distintas) cortan la oferta."""
    settings.ASSESSMENT_CONSECUTIVE_FAILURES_CUT = 3
    numbers = [number_of(procedure, n) for n in (UNDERSTAND, "declaración jurada", "Mantener la validez")]
    conditional_version(procedure, operator_user, {
        n: {"applicability": A.CONDICIONAL, "depends_on": f"si se da la condición número {i} del pliego"}
        for i, n in enumerate(numbers, start=1)})
    model.conditions(silent)
    with pytest.raises(evaluate.EvaluationFailed) as failed:
        run_all(operator_user, procedure, offers=[offer])
    assert "ServiceTimeoutError" in str(failed.value)
    assert not am.Run.objects.filter(offer=offer).exists()


def lines_of(procedure, portal, quantities=("10",)):
    for number, quantity in enumerate(quantities, start=1):
        pm.PortalLine.objects.create(procedure=procedure, number=number, description="x",
                                     quantity=Decimal(quantity), item=portal)
    return list(pm.PortalLine.objects.filter(procedure=procedure).order_by("number"))


def quotes(offer, portal, prices):
    for line, (price, quantity) in zip(pm.PortalLine.objects.order_by("number"), prices,
                                       strict=True):
        pm.PortalQuote.objects.create(offer=offer, line=line, price=price,
                                      quantity=Decimal(quantity))


def partial_option(procedure, operator_user):
    number = number_of(procedure, UNDERSTAND)
    conditional_version(procedure, operator_user, {number: {"proposed": {"opcion":
                                                                          "cotizacion_parcial"}}})
    return number


def test_a_partial_quote_the_portal_shows_is_decided_without_asking_the_model(
        offer, portal, operator_user, procedure, model):
    """REQ-205: con la cotización parcial el Portal da una respuesta clara y no hay pedido al modelo:
    si cotizó todo por la cantidad pedida, la opción no se usa y la fila no aplica, con el dato del
    Portal."""
    lines_of(procedure, portal)
    quotes(offer, portal, [(Decimal("5"), "10")])
    number = partial_option(procedure, operator_user)
    _, runs = run_all(operator_user, procedure, offers=[offer])
    result = results_of(runs[0])[number]
    assert model.condition_calls == []
    assert result.facts["regla"] == "condicion_no_se_da" and result.facts["aplica"] is False
    cite = result.facts["condicion_verificada"]["citas"][0]
    assert cite["tipo"] == "portal" and "todos los renglones" in cite["texto"]
    assert result.facts["condicion_verificada"]["fundamento"] == "cita"


def test_a_partial_quote_in_the_portal_makes_the_condition_given_without_the_model(
        offer, portal, operator_user, procedure, model):
    """REQ-205: si el Portal muestra que cotizó menos de lo pedido, la opción se usa: la fila se evalúa."""
    lines_of(procedure, portal)
    quotes(offer, portal, [(Decimal("5"), "4")])
    number = partial_option(procedure, operator_user)
    _, runs = run_all(operator_user, procedure, offers=[offer])
    result = results_of(runs[0])[number]
    assert model.condition_calls == []
    assert not not_applicable.is_not_applicable(result)
    assert result.facts["condicion_verificada"]["respuesta"] == "se_da"


def test_without_the_portal_lines_the_partial_quote_is_unknown(
        offer, operator_user, procedure, model):
    """REQ-205: el Portal sin los renglones del procedimiento no responde: la condición no se sabe, sin
    modelo ni «No aplica», y la pregunta la nombra."""
    number = partial_option(procedure, operator_user)
    _, runs = run_all(operator_user, procedure, offers=[offer])
    result = results_of(runs[0])[number]
    assert model.condition_calls == []
    assert result.outcome == "no_determinado" and not not_applicable.is_not_applicable(result)
    assert result.facts["condicion_verificada"]["por_que_no_se_sabe"] == "portal_sin_renglones"
    assert "cotización parcial" in am.Question.objects.get(result=result).text


def test_a_matrix_with_nothing_to_evaluate_is_refused_with_a_reason(
        offer, operator_user, procedure):
    """REQ-206 (H2 de la verificación de T-393): si todos los requisitos son posteriores a la
    adjudicación o de la Administración, pedir la evaluación se rechaza con su motivo en lugar de
    guardar una corrida con cero puntos; con uno que se evalúa, se acepta."""
    version = procedure.matrix_versions.get(number=1)
    classes = {r.number: (A.POSTERIOR if r.number % 2 else A.ADMINISTRACION)
               for r in version.requirements.all()}
    conditional_version(procedure, operator_user, {n: {"applicability": c}
                                                   for n, c in classes.items()})
    with pytest.raises(evaluate.EvaluationRefused) as refused:
        evaluate.request_evaluation(operator_user, procedure)
    assert refused.value.reason == "no_requirements"
    assert "ningún requisito que se evalúe" in str(refused.value)
    assert not am.Request.objects.filter(procedure=procedure).exists()
    rejected = AuditEvent.objects.get(event_type=EventType.EVAL_REQUEST, outcome="rejected")
    assert rejected.detail["reason"] == "no_requirements"
    conditional_version(procedure, operator_user, {1: {"applicability": A.TODOS}})
    assert evaluate.request_evaluation(operator_user, procedure).request.pk


# --- La instrucción y su esquema --------------------------------------------------------------------


def test_the_schema_follows_the_order_of_the_instruction_and_the_verdict_comes_last():
    """REQ-205 (ADR-0055): el esquema de `condicion-v1` tiene los campos en el orden del esqueleto de
    la instrucción, con el veredicto (`se_da`) antes de su explicación al final, y topes de texto."""
    text = prompting.load_prompt("condicion")
    skeleton = json.loads([line for line in text.splitlines() if line.startswith("{")][-1])
    schema = prompting.condition_check_schema(["D1", "D2"], ["P1"])
    assert list(skeleton) == list(schema["properties"]) == list(schema["required"]) == [
        "razonamiento", "citas", "se_da", "explicacion"]
    assert schema["properties"]["se_da"]["enum"] == ["si", "no", "no_consta"]
    assert schema["properties"]["citas"]["items"]["properties"]["documento"]["enum"] == [
        "D1", "D2", "P1"]
    assert schema["properties"]["razonamiento"]["maxLength"] == 500
    assert schema["properties"]["explicacion"]["maxLength"] == 300
    assert schema["additionalProperties"] is False


@pytest.mark.parametrize("content", [
    "no es json", "[]", json.dumps({"se_da": "si"}),
    json.dumps({"razonamiento": "r", "citas": [], "se_da": "tal vez", "explicacion": "e"}),
    json.dumps({"razonamiento": "r", "citas": ["x"], "se_da": "si", "explicacion": "e"}),
    json.dumps({"razonamiento": "r", "citas": [{"documento": "D1"}], "se_da": "si",
                "explicacion": "e"}),
    json.dumps({"razonamiento": 1, "citas": [], "se_da": "no", "explicacion": "e"}),
    json.dumps({"razonamiento": "r", "citas": [], "se_da": "no", "explicacion": "e", "x": 1}),
])
def test_an_output_without_the_asked_shape_is_invalid(content):
    """REQ-205: la salida que no tiene los cuatro campos y nada más, o un valor fuera de la lista, es
    una salida inválida."""
    with pytest.raises(prompting.InvalidOutput):
        prompting.parse_condition(content)


def test_an_invalid_output_is_retried_once_and_then_the_condition_is_unknown(
        offer, operator_user, procedure, model):
    """REQ-205: dos salidas inválidas seguidas dejan la condición «no se sabe» (nunca «No aplica»);
    el segundo pedido lleva la salida anterior y la corrección como dos turnos."""
    number = condition_of(procedure, operator_user)
    model.conditions(lambda call: "esto no es un objeto JSON")
    _, runs = run_all(operator_user, procedure, offers=[offer])
    result = results_of(runs[0])[number]
    assert result.facts["condicion_verificada"]["por_que_no_se_sabe"] == "salida_invalida"
    assert not not_applicable.is_not_applicable(result) and result.outcome == "no_determinado"
    assert len(model.condition_calls) == 2
    retry = model.condition_calls[1].messages
    assert [m["role"] for m in retry] == ["system", "user", "assistant", "user"]
    steps = list(am.Step.objects.filter(run=runs[0], purpose="condicion").order_by("pk"))
    assert steps[1].retry_of == steps[0]


def test_the_message_the_model_receives_has_the_documents_the_portal_and_the_condition(
        own_staff, operator_user, procedure, model, portal):
    """REQ-205: el pedido lleva los documentos del grupo, los datos del Portal de la oferta y, al final,
    la condición del pliego entre `<<<` y `>>>`."""
    chosen_form(portal, own_staff, "Seguros")
    condition_of(procedure, operator_user)
    run_all(operator_user, procedure, offers=[own_staff])
    call = model.condition_calls[0]
    user = call.messages[1]["content"]
    assert call.condition == SUBCONTRACT
    assert user.index("Documentos de la oferta:") < user.index("[P1]") < user.index("<<<")
    assert user.rstrip().endswith("al final, explicacion.")
    assert OWN_STAFF[:30] in call.documents["D1"] and "Total de la oferta" in call.portal["P1"]
    assert call.messages[0]["content"] == prompting.load_prompt("condicion")
    assert call.schema["properties"]["citas"]["items"]["properties"]["documento"]["enum"] == [
        "D1", *call.portal]


def test_the_skeleton_of_the_instruction_matches_the_real_schema_value_by_value():
    """REQ-205 (ADR-0055, ADR-0070, regla 2): el esqueleto de la salida de `condicion-v1` tiene las
    claves, el orden y los valores del esquema real que se manda con el pedido (la misma comprobación
    que `tests/tenders/test_esqueleto_salida.py` hace con las instrucciones de la matriz)."""
    from tests.tenders.test_esqueleto_salida import shape_problems, skeleton_of

    schema = prompting.condition_check_schema(["D1"], ["P1"])
    assert shape_problems(skeleton_of(prompting.load_prompt("condicion")), schema,
                          "condicion") == []
    changed = json.loads(json.dumps(schema))
    changed["properties"]["se_da"]["enum"] = ["si", "no"]
    assert shape_problems(skeleton_of(prompting.load_prompt("condicion")), changed, "condicion")


# --- Hallazgos H1 a H3 de la verificación de T-394 ---------------------------------------------------


def test_the_mark_of_the_requirement_reading_saying_the_option_is_used_stops_not_applicable():
    """REQ-205, P3 (H1), reescrito por T-465 (REQ-235): la marca `usa_opcion = si` de la lectura del propio
    requisito sigue frenando el «No aplica»: con el paso diciendo «no se da» por silencio (lectura completa)
    la regla no decide y el requisito se evalúa normal; con el «no se da» fundado en una cita (antes:
    se evaluaba normal), el punto va a «Para revisar» (`lectura_contradice_condicion`)."""
    pair = pair_of(SILENCE, verdict("no_se_da", "lectura_completa"))
    pair.option_use = {0: "si"}
    assert condition.rule(pair, ctx_of()) is None and pair.combined is SILENCE
    pair = pair_of(SILENCE, NOT_GIVEN)
    pair.option_use = {0: "si"}
    assert rules.apply(pair, ctx_of()) == "condicion_sin_determinar"
    assert (pair.combined.facts["condicion_verificada"]["por_que_no_se_sabe"]
            == "lectura_contradice_condicion")
    for mark in ("no", "no_consta"):
        pair = pair_of(SILENCE, NOT_GIVEN)
        pair.option_use = {0: mark}
        assert condition.rule(pair, ctx_of()) is not None


@pytest.mark.parametrize("silent_offer", [True, False], ids=["silencio", "no con cita"])
def test_a_requirement_whose_own_reading_did_not_answer_is_never_not_applicable(
        silent_offer, own_staff, offer, operator_user, procedure, model):
    """REQ-205, REQ-211, P3, P6 (H2): si el pedido de lectura del propio requisito no respondió, el
    punto queda «no se pudo evaluar» aunque la condición no se dé (con cita o por silencio de toda la
    oferta), y la cuenta de la corrida lo trae."""
    number = condition_of(procedure, operator_user)
    if not silent_offer:
        model.conditions(says_no)

    def reading(call):
        if UNDERSTAND in call.requirement:
            raise TIMEOUT
        return None

    model.evaluates(reading)
    _, runs = run_all(operator_user, procedure, offers=[offer if silent_offer else own_staff])
    run = runs[0]
    result = results_of(run)[number]
    assert result.outcome == "no_determinado" and result.doubt == "no_se_pudo_evaluar"
    assert not not_applicable.is_not_applicable(result)
    assert result.facts.get("regla") != "condicion_no_se_da"
    assert run.counts["no_se_pudo_evaluar"]["pairs"] == 1
    assert run.counts["no_se_pudo_evaluar"]["requirements"] == [number]
    assert result.facts["condicion_verificada"]["respuesta"] == "no_se_da"


def test_an_invalid_reading_of_the_requirement_is_never_not_applicable():
    """REQ-205, P3 (H2): la duda `duda` (la lectura del requisito no dio una salida utilizable) tampoco
    deja «No aplica»."""
    pair = pair_of(combine.Combined(outcome="no_determinado", doubt="duda"), NOT_GIVEN)
    assert condition.rule(pair, ctx_of()) is None


@pytest.mark.parametrize("silent_offer", [True, False], ids=["silencio", "no con cita"])
def test_a_group_of_the_condition_plan_that_was_skipped_leaves_the_condition_unknown(
        silent_offer, own_staff, offer, operator_user, procedure, model, monkeypatch):
    """REQ-205, P3 (H3): si un grupo de documentos del plan de la condición se salteó (no se leyó), la
    condición queda «no se sabe» y el punto sin determinar, con el silencio y con un `no` con cita:
    `complete` del paso cuenta los grupos salteados. La lectura del requisito, con su propio plan,
    queda completa."""
    number = condition_of(procedure, operator_user)
    original = evaluate._condition_plan

    def skipping(ctx, text, budget):
        plan = original(ctx, text, budget)
        return documents.GroupPlan(groups=plan.groups, skipped=[plan.groups[0][0]])

    monkeypatch.setattr(evaluate, "_condition_plan", skipping)
    if not silent_offer:
        model.conditions(says_no)
    _, runs = run_all(operator_user, procedure, offers=[offer if silent_offer else own_staff])
    result = results_of(runs[0])[number]
    assert not result.unread_pages_warning
    assert result.outcome == "no_determinado" and not not_applicable.is_not_applicable(result)
    assert result.facts["regla"] == "condicion_sin_determinar"
    assert result.facts["condicion_verificada"]["por_que_no_se_sabe"] == "lectura_incompleta"
    assert result.doubt == "lectura_incompleta"
    assert f"«{SUBCONTRACT}»" in am.Question.objects.get(result=result).text


# --- T-411 (REQ-205): la misma cita no es «tema mostrado» (A) y la condición sin saber lo dice (B) ---

OFFER_DOC = 1


def located(start, end, *, doc=OFFER_DOC, page=1, text=OWN_STAFF):
    """Una cita de la oferta ya ubicada, como la deja `citations.locate_quote`."""
    return SimpleNamespace(document=SimpleNamespace(pk=doc, title=f"doc{doc}.pdf"), page=page,
                           char_start=start, char_end=end, text=text, span=(doc, start, end))


def quote_at(start, end, *, doc=OFFER_DOC, page=1, text=OWN_STAFF):
    return {"tipo": "oferta", "documento": f"doc{doc}.pdf", "documento_id": doc, "pagina": page,
            "inicio": start, "fin": end, "texto": text}


def echo_pair(cites, *, outcome="cumple", verdict_=None, **fields):
    """Un par cuya lectura propia cita `cites` y concluye `outcome`; la condición no se da por la cita
    `quote_at(100, 160)` del documento 1."""
    combined = combine.Combined(outcome=outcome, citations=list(cites), **fields)
    group = SimpleNamespace(index=0, result=outcome, citations=list(cites), portal=[])
    return pair_of(combined, verdict_ or verdict("no_se_da", "cita", quotes=[quote_at(100, 160)]),
                   groups=[group])


def is_not_applicable(result):
    return result is not None and result.facts.get("regla") == "condicion_no_se_da"


@pytest.mark.parametrize("outcome", ["cumple", "no_cumple"])
def test_the_reading_that_quotes_the_same_sentence_does_not_show_the_topic(outcome):
    """REQ-205 (T-411, A): la lectura propia cita el mismo texto que prueba que la condición no se da y
    concluye «cumple» o «no cumple»: «No aplica», con la cita de la condición y la ignorada en el
    registro."""
    pair = echo_pair([located(100, 160)], outcome=outcome)
    result = condition.rule(pair, ctx_of())
    assert is_not_applicable(result) and result.facts["aplica"] is False
    checked = result.facts["condicion_verificada"]
    assert checked["citas"][0]["inicio"] == 100
    assert [c["inicio"] for c in checked["lectura_propia_mismo_texto"]] == [100]
    assert checked["lectura_propia_mismo_texto"][0]["documento"] == "doc1.pdf"


@pytest.mark.parametrize("own", [(100, 160), (110, 140), (100, 130), (130, 160)],
                         ids=["igual", "contenida-mitad", "contenida-inicio", "contenida-final"])
def test_a_quote_contained_in_the_condition_quote_and_long_enough_is_the_same_text(own):
    """REQ-205 (T-411, A, H1 y H2): un tramo contenido en el de la condición que cubre al menos la mitad
    de su largo (y 12 caracteres) es el mismo texto."""
    assert is_not_applicable(condition.rule(echo_pair([located(*own)]), ctx_of()))


@pytest.mark.parametrize("own", [(80, 200), (100, 230), (90, 120), (150, 300), (100, 105), (100, 112)],
                         ids=["contiene", "contiene-y-sigue", "solapa-izq", "solapa-der",
                              "fragmento-5", "fragmento-12-menos-de-la-mitad"])
def test_a_quote_that_extends_beyond_overlaps_in_part_or_is_a_short_fragment_is_not_the_same_text(own):
    """REQ-205 (T-411, A, H1 y H2), reescrito por T-465 (REQ-235; antes: valía la doble llave y se evaluaba
    normal): una cita que contiene la de la condición y sigue, que solo se solapa en parte o un fragmento
    corto («la prestación») no es el mismo texto: no se ignora (sin `lectura_propia_mismo_texto`); la
    lectura «cumple» queda como `lectura_propia` y manda la condición."""
    result = condition.rule(echo_pair([located(*own)]), ctx_of())
    assert is_not_applicable(result)
    checked = result.facts["condicion_verificada"]
    assert "lectura_propia_mismo_texto" not in checked and checked["lectura_propia"]["resultado"] == "cumple"


def test_a_quote_that_contains_the_sentence_of_the_condition_and_more_is_not_ignored_as_the_same_text(
        own_staff, operator_user, procedure, model):
    """REQ-205 (T-411, H1; sonda del testeador, de punta a punta), reescrito por T-465 (REQ-235; antes: se
    evaluaba normal): la lectura cita juntas la oración de la condición y otra y concluye «cumple»: la cita
    no se ignora como el mismo texto; la conclusión «cumple» queda como `lectura_propia` y manda la condición."""
    number = condition_of(procedure, operator_user)
    model.conditions(says_no)
    both = OWN_STAFF + " Los precios se cotizan en pesos"
    model.evaluates(lambda call: says("cumple", call.quote(both))
                    if UNDERSTAND in call.requirement else None)
    _, runs = run_all(operator_user, procedure, offers=[own_staff])
    result = results_of(runs[0])[number]
    assert result.facts["regla"] == "condicion_no_se_da" and result.facts["aplica"] is False
    checked = result.facts["condicion_verificada"]
    assert "lectura_propia_mismo_texto" not in checked and checked["lectura_propia"]["resultado"] == "cumple"


def test_a_short_fragment_the_system_widens_to_the_same_sentence_is_the_same_text_end_to_end(
        own_staff, operator_user, procedure, model):
    """REQ-205 (T-411, H2): la lectura propia cita un fragmento corto («la prestación»); el sistema lo
    amplía a la oración completa que ubica (T-235), que es la de la condición: la regla decide por el
    tramo ubicado, no por el fragmento que escribió el modelo, y sale «No aplica». (El fragmento corto
    sin ampliar no cuenta como el mismo texto: ver el test de `_same_text` con 12 caracteres.)"""
    number = condition_of(procedure, operator_user)
    model.conditions(says_no)
    model.evaluates(lambda call: says("cumple", call.quote("la prestación"))
                    if UNDERSTAND in call.requirement else None)
    _, runs = run_all(operator_user, procedure, offers=[own_staff])
    result = results_of(runs[0])[number]
    # El sistema amplía la cita a la oración completa (T-235): es la misma oración que la condición.
    assert result.facts["regla"] == "condicion_no_se_da"


def test_a_portal_datum_in_the_reading_no_longer_keeps_the_double_key():
    """REQ-205 (T-411, A), reescrito por T-465 (REQ-235; antes: se evaluaba normal): un dato del Portal en la
    lectura propia que concluyó «cumple» no frena el «No aplica» fundado en una cita de la oferta; el
    registro guarda la conclusión dejada de lado."""
    pair = echo_pair([located(100, 160)])
    pair.combined = replace(pair.combined, portal=[{"item": 1, "kind": "total", "text": "x"}])
    result = condition.rule(pair, ctx_of())
    assert is_not_applicable(result)
    assert result.facts["condicion_verificada"]["lectura_propia"]["resultado"] == "cumple"


def test_a_conclusion_supported_by_another_quote_of_a_condition_is_set_aside_and_recorded():
    """REQ-205 (T-411, A), reescrito por T-465 (REQ-235; antes: la apoyada en otra cita bloqueaba): una
    condición de la lectura propia que concluye «cumple» apoyada en otra cita ya no frena el «No aplica» y
    queda en `lectura_propia`; apoyada en la misma cita, sigue sin contar (no hay `lectura_propia`)."""
    other = {"tipo": "oferta", "documento": "doc1.pdf", "pagina": 1, "texto": "Otra oración distinta."}
    same = {"tipo": "oferta", "documento": "doc1.pdf", "pagina": 1, "texto": OWN_STAFF[:60]}
    base = [located(100, 160)]
    for cite, same_text in ((other, False), (None, False), (same, True)):
        pair = echo_pair(base)
        pair.conditions = {0: [{"resultado": "cumple", "resultado_modelo": "cumple",
                                "dato": "x", "cita": cite}]}
        result = condition.rule(pair, ctx_of())
        assert is_not_applicable(result), cite
        assert ("lectura_propia" not in result.facts["condicion_verificada"]) is same_text, cite


def test_quotes_without_positions_are_the_same_only_with_the_same_document_page_and_text():
    """REQ-205 (T-411, A; lo conservador manda), reescrito por T-465 (REQ-235; antes: si no era el mismo
    texto, se evaluaba normal): sin posiciones se compara documento, página y que un texto contenga al otro;
    si no son el mismo texto, no se ignora (queda como `lectura_propia`), pero la condición manda."""
    quote = {"tipo": "oferta", "documento": "doc1.pdf", "pagina": 1, "texto": OWN_STAFF}
    verdict_ = verdict("no_se_da", "cita", quotes=[quote])
    for own, applies in ((located(0, 5, text=OWN_STAFF[:60]), True),
                         (located(0, 5, text=OWN_STAFF + " Se acompaña la nómina."), False),
                         (located(0, 5, text="la prestación"), False),
                         (located(0, 5, text="Otra oración distinta que no es la misma."), False),
                         (located(0, 5, page=2, text=OWN_STAFF), False),
                         (located(0, 5, text="sin"), False)):
        result = condition.rule(echo_pair([own], verdict_=verdict_), ctx_of())
        assert is_not_applicable(result), own
        assert bool(result.facts["condicion_verificada"].get("lectura_propia_mismo_texto")) is applies, own


@pytest.mark.parametrize("outcome", ["cumple", "no_determinado"])
def test_with_an_incomplete_reading_the_same_sentence_does_not_leave_not_applicable(outcome):
    """REQ-205 (T-411, A): con la lectura incompleta no sale «No aplica» aunque la cita sea la misma: el
    «cumple» con cita queda como estaba y el sin determinar dice que la lectura quedó incompleta."""
    pair = echo_pair([located(100, 160)], outcome=outcome, unread_warning=True)
    result = condition.rule(pair, ctx_of())
    assert not is_not_applicable(result)
    if outcome == "no_determinado":
        assert result.facts["regla"] == "condicion_sin_determinar"
        assert result.doubt == "lectura_incompleta"


@pytest.mark.parametrize("fields", [{"doubt": "no_se_pudo_evaluar"}, {"doubt": "duda"},
                                    {"doubt": "sin_cita"}])
def test_the_doubts_of_the_reading_still_keep_the_double_key_with_the_same_sentence(fields):
    """REQ-205 (T-411, A): las dudas de la lectura propia no cambian."""
    assert condition.rule(echo_pair([located(100, 160)], **fields), ctx_of()) is None


def test_the_option_mark_goes_to_review_with_the_same_sentence():
    """REQ-205 (T-411, A), reescrito por T-465 (REQ-235; antes: se evaluaba normal): la marca
    `usa_opcion = si` contradice la condición que no se da: «Para revisar»."""
    pair = echo_pair([located(100, 160)])
    pair.option_use = {0: "si"}
    result = condition.rule(pair, ctx_of())
    assert result.facts["regla"] == "condicion_sin_determinar"
    assert result.facts["condicion_verificada"]["por_que_no_se_sabe"] == "lectura_contradice_condicion"


def test_without_a_quote_basis_nothing_changes_with_the_same_sentence():
    """REQ-205 (T-411, A): con el fundamento «lectura completa» (silencio) no hay cita que ignorar: la
    lectura propia con cita y conclusión sigue mostrando su tema."""
    pair = echo_pair([located(100, 160)], verdict_=verdict("no_se_da", "lectura_completa"))
    assert condition.rule(pair, ctx_of()) is None


UNKNOWN = verdict("no_se_sabe", why="contradiccion")


def test_an_unknown_condition_says_so_even_if_the_reading_quotes_both_texts_without_concluding():
    """REQ-205 (T-411, B; S9): condición «no se sabe» por contradicción y lectura propia con las dos citas
    y sin concluir: `condicion_sin_determinar`, la pregunta nombra la condición y las citas quedan."""
    cites = [located(0, 50, doc=1), located(0, 50, doc=2)]
    pair = echo_pair(cites, outcome="no_determinado", doubt="sin_dato", verdict_=UNKNOWN)
    result = condition.rule(pair, ctx_of())
    assert result.facts["regla"] == "condicion_sin_determinar" and result.outcome == "no_determinado"
    assert result.question == combine.condition_question(SUBCONTRACT) and result.ask
    assert result.citations == cites
    assert result.facts["condicion_verificada"]["por_que_no_se_sabe"] == "contradiccion"


def test_a_no_cumple_of_the_reading_is_not_firm_with_an_unknown_condition():
    """REQ-205 (T-411, B): «no cumple» de la lectura propia con la condición sin saber pasa a
    `condicion_sin_determinar`; la cita se conserva y el registro deja lo que había concluido."""
    cite = located(0, 50)
    pair = echo_pair([cite], outcome="no_cumple", verdict_=UNKNOWN)
    result = condition.rule(pair, ctx_of())
    assert result.facts["regla"] == "condicion_sin_determinar" and result.outcome == "no_determinado"
    assert result.citations == [cite] and result.question
    assert result.facts["condicion_verificada"]["lectura_propia"] == {"resultado": "no_cumple",
                                                                     "citas": 1}


def test_a_cumple_with_a_located_quote_stays_with_an_unknown_condition():
    """REQ-205 (T-411, B): si el requisito aplica se cumple y si no aplica da igual: «cumple» con su cita
    ubicada queda."""
    pair = echo_pair([located(0, 50)], outcome="cumple", verdict_=UNKNOWN)
    assert condition.rule(pair, ctx_of()) is None


@pytest.mark.parametrize("category, fields", [
    ("tecnico", {"outcome": "no_determinado", "doubt": "sin_dato"}),
    ("formal", {"outcome": "no_cumple", "facts": {"regla": "cuenta"}}),
    ("formal", {"outcome": "no_determinado", "doubt": "no_se_pudo_evaluar"}),
    ("formal", {"outcome": "no_determinado", "doubt": "duda"}),
    ("formal", {"outcome": "no_determinado", "doubt": "externo"}),
], ids=["tecnica", "otra-regla", "no-se-pudo-evaluar", "duda", "externo"])
def test_an_unknown_condition_does_not_override_technical_rows_other_rules_or_failed_readings(
        category, fields):
    """REQ-205 (T-411, B): no pisa filas técnicas, resultados que decidió otra regla ni un punto
    `no_se_pudo_evaluar`."""
    pair = pair_of(combine.Combined(citations=[located(0, 50)], **fields), UNKNOWN)
    pair.requirement.category = category
    assert condition.rule(pair, ctx_of()) is None
