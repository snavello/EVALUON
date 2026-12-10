"""T-471 (spec 032, REQ-239; ADR-0104; ADR-0095): pruebas transversales de la barrera de la segunda lectura
y de que ninguna regla de la feature se apoya en palabras del texto libre que escribe el modelo.

1. Toda regla que puede dejar «Cumple» está clasificada: pasa por la segunda lectura (`CITED_RULES`), deja
   «No aplica» o decide por código con documentos nombrados (lista explícita y comentada abajo). Una regla nueva
   sin clasificar hace fallar el test.
2. De punta a punta, con un verificador simulado, el «Cumple» de `presentacion_portal_electronica`.
3. Ninguna regla tocada por la feature lee palabras de `explanation`, `razonamiento`, `falta` o `dato`.
4. Aviso A1 de T-466: lo que la puerta de la segunda lectura externa salta (comportamiento conocido).

Datos inventados (P4); sin red ni modelo real. La prueba de que el modelo no emite la clase `requisito` del
Portal ya está en `test_presentacion_portal.py::test_the_class_requisito_is_not_one_the_model_or_the_lists_can_write`
(T-464): no se repite acá."""

import ast
import inspect
import re
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import pytest

from evaluon.assessment import (
    absence,
    calculations,
    combine,
    condition,
    externals,
    grounds,
    guarantee_form,
    imposed,
    portal_facts,
    presentation,
    rules,
    signature,
    technical,
    unreadable,
    verifier,
)
from evaluon.assessment import models as am
from evaluon.assessment.services import evaluate
from evaluon.tenders.proposal import norm_citations
from tests.assessment.fakes import model, says  # noqa: F401 - `model` es una fixture
from tests.assessment.test_comite_t257 import MARKED, PHYSICAL, ctx_of, pair_with
from tests.assessment.test_evaluate import DECLARATION, number_of, requirement_of, results_of, run_all
from tests.assessment.test_ordering import portal  # noqa: F401 - `portal` es fixture
from tests.assessment.test_presentacion_portal import DESK, ELECTRONIC, item, save_requirements
from tests.assessment.test_verifier import (  # noqa: F401
    PRICES,
    answer,
    derived_of,
    local_script,
    numbers,
    second_reading,
)

pytestmark = pytest.mark.django_db

# --- 1. Toda regla de «Cumple» está clasificada ---------------------------------------------------------------

# Los módulos que dejan una regla (`facts.regla`); `imposed` no está en `rules.RULES`: lo corre `evaluate.py`.
RULE_MODULES = (guarantee_form, condition, presentation, externals, technical, unreadable, calculations,
                portal_facts, signature, absence, imposed)

# (a) Pasan por la segunda lectura cuando la etapa está activa: `verifier.CITED_RULES`.
CITED = {"portal_cumple", "portal_no_cumple", "portal_cita_agregada", "presentacion_portal_electronica"}

# (b) Dejan «No aplica» (`facts.aplica = false`): no proponen un «Cumple» de cumplimiento.
NOT_APPLICABLE = {"forma_garantia_no_elegida", "condicion_no_se_da"}

# (c) Nunca dejan «Cumple»: solo «No cumple» o «No determinado» (con su pregunta o su documento nombrado).
NEVER_CUMPLE = {
    "condicion_sin_determinar", "presentacion_fisica_no_consta", "presentacion_fisica_sin_marca",
    "presentacion_fisica_con_circular", "presentacion_portal_mesa", "externo_catalogo",
    "externo_hoja_sin_chequeo", "tecnico_hechos", "ilegible_informe", "portal_falta_coincidencia",
    "portal_cubre_parte"}

# (d) Deciden «Cumple» por código con documentos nombrados y NO pasan por la segunda lectura externa
# (`verifier.skip_reason` los salta por «decidida_por_regla»). Cada una con su motivo; es la lista que el
# responsable tiene que conocer: una regla nueva no puede sumarse acá sin que esta lista y su motivo cambien.
BY_CODE = {
    "ok_informe_tecnico": "lo da el informe técnico que la Comisión aprobó (apto): lo decide una persona, no el sistema",
    "cuenta_garantia_porcentaje": "cuenta del código sobre cifras citadas: la cifra sale de un texto ubicado de la OFERTA con rótulos "
                                  "cerrados (`calculations.py:6-12`), sin lectura del modelo",
    "cuenta_pagare_modulos": "cuenta del código sobre cifras citadas: la cifra sale de un texto ubicado de la OFERTA con rótulos "
                                  "cerrados (`calculations.py:6-12`), sin lectura del modelo",
    "cuenta_plazo_dias": "cuenta apagada (`calculations.ACTIVE_TYPES`): hoy no puede dejar «Cumple»",
    "cumple_firma_sin_comprobar": "documento hallado con sus citas; solo falta mirar la firma en el original, que "
                                  "la Comisión confirma de a uno (ADR-0093); lee frases cerradas del modelo",
    "cumple_firma_sin_comprobar_contraste": "igual que la anterior, tras el contraste local (T-418)",
    "cumple_por_ausencia": "requisito negativo: el modelo propone con cita literal del pliego y una segunda "
                           "revisión local, con todos los documentos leídos, no halla contradicción",
    "cumple_con_partes_impuestas": "partes que el pliego impone: propuesta con cita literal y revisión local "
                                   "dirigida con la oferta leída completa (REQ-214, ADR-0094); además exige "
                                   "que el `dato` del modelo sea «negación pura» por una lista de frases "
                                   "(`criteria.says_no_content`, `imposed.py:22,33`), una excepción al "
                                   "ADR-0095 pendiente de decisión del responsable",
}

# Las funciones de regla registradas en `rules.RULES` y las que corre `evaluate.py` aparte.
IN_RULES = {"guarantee_form.rule", "condition.rule", "presentation.rule", "externals.rule", "technical.rule",
            "unreadable.rule", "calculations.rule", "portal_facts.rule", "signature.rule", "absence.rule"}
FROM_EVALUATE = {"absence", "imposed"}


def declared_rule_names():
    """Los nombres de regla (`facts.regla`) que declaran los módulos de reglas."""
    names = set()
    for module in RULE_MODULES:
        for attr, value in vars(module).items():
            if isinstance(value, str) and (attr.startswith("RULE") or attr.endswith("_RULE")):
                names.add(value)
    return names


def classified():
    return CITED | NOT_APPLICABLE | NEVER_CUMPLE | set(BY_CODE)


def unclassified(names):
    return set(names) - classified()


def unregistered_functions(functions):
    return {f"{f.__module__.rsplit('.', 1)[-1]}.{f.__name__}" for f in functions} - IN_RULES


def test_every_rule_name_is_classified_and_the_classes_do_not_overlap():
    """REQ-239: cada nombre de regla de los módulos de reglas está en una de las cuatro listas y en una sola;
    una regla nueva sin clasificar hace fallar este test."""
    assert unclassified(declared_rule_names()) == set()
    groups = [CITED, NOT_APPLICABLE, NEVER_CUMPLE, set(BY_CODE)]
    assert sum(len(g) for g in groups) == len(classified())
    # No quedan nombres clasificados que ya no existen (la lista no se pudre).
    assert classified() <= declared_rule_names()


def test_the_registered_rule_functions_are_the_known_ones():
    """REQ-239: `rules.RULES` tiene exactamente las funciones conocidas y `evaluate.py` corre aparte solo
    `absence.rule` e `imposed.rule`; una función de regla nueva en cualquiera de los dos lugares falla."""
    assert unregistered_functions(rules.RULES) == set()
    assert {f"{f.__module__.rsplit('.', 1)[-1]}.{f.__name__}" for f in rules.RULES} == IN_RULES
    source = inspect.getsource(evaluate)
    assert set(re.findall(r"\b(\w+)\.rule\(pair, ctx\)", source)) == FROM_EVALUATE


def test_the_cumple_rules_that_the_second_reading_checks_are_exactly_the_cited_ones():
    """REQ-239: `verifier.CITED_RULES` es exactamente la lista (a): las reglas de «Cumple» con cita de la
    oferta o del Portal; ninguna de las otras tres está."""
    assert set(verifier.CITED_RULES) == CITED
    assert not (set(verifier.CITED_RULES) & (NOT_APPLICABLE | NEVER_CUMPLE | set(BY_CODE)))


def _cell(rule, *, citations=True, facts=None, outcome=combine.OUT_CUMPLE):
    doc = SimpleNamespace(pk=1, title="oferta.pdf")
    located = SimpleNamespace(document=doc, page=1, text="Texto citado.", reading=None, char_start=0, char_end=5)
    combined = combine.Combined(outcome=outcome, citations=[located] if citations else [],
                                portal=[{"item": 1, "kind": "total", "text": "x", "label": "x"}],
                                facts={"regla": rule, **(facts or {})}, explanation="Explicación.")
    text = "Presentar la nota firmada por el oferente."
    return SimpleNamespace(combined=combined, text=SimpleNamespace(context=text, text=text),
                           external_flagged=False, group_documents=(1,))


@pytest.mark.parametrize("rule", sorted(BY_CODE))
def test_the_code_rules_are_skipped_by_the_second_reading_and_so_listed_explicitly(rule):
    """REQ-239: las reglas de la lista (d) no llegan a la segunda lectura (`decidida_por_regla`); por eso
    están nombradas una por una, con su motivo."""
    assert verifier.skip_reason(_cell(rule)) == verifier.SKIP_RULE
    assert BY_CODE[rule]


@pytest.mark.parametrize("rule", sorted(NOT_APPLICABLE))
def test_the_not_applicable_rules_are_skipped_and_say_it(rule):
    """REQ-239: «No aplica» (`facts.aplica = false`) no pasa por la segunda lectura: no propone un cumplimiento."""
    assert verifier.skip_reason(_cell(rule, facts={"aplica": False})) == verifier.SKIP_RULE


@pytest.mark.parametrize("rule", sorted(CITED))
def test_the_cited_rules_with_their_citation_go_to_the_second_reading(rule):
    """REQ-239: las reglas de la lista (a), con su cita del oferta o del Portal, sí se mandan."""
    assert verifier.skip_reason(_cell(rule)) is None


def test_a_toy_cumple_rule_outside_the_lists_makes_the_check_fail(monkeypatch):
    """REQ-239 (prueba con una regla de juguete): un nombre de regla nuevo que no está en ninguna lista se
    detecta como sin clasificar; si se lo suma a `CITED_RULES` sin clasificarlo en este test, también falla
    el cruce con la lista (a); y una función nueva en `RULES` se detecta."""
    toy = "regla_de_juguete"

    def toy_rule(pair, ctx):
        return None

    toy_rule.__module__ = "evaluon.assessment.juguete"
    assert unclassified(declared_rule_names() | {toy}) == {toy}
    assert unregistered_functions((*rules.RULES, toy_rule)) == {"juguete.toy_rule"}
    monkeypatch.setattr(verifier, "CITED_RULES", (*verifier.CITED_RULES, toy))
    assert set(verifier.CITED_RULES) != CITED


# --- 2. Punta a punta con un verificador simulado -------------------------------------------------------------

MONEDA = "Cotizar en pesos"


@pytest.fixture
def portal_presentation(monkeypatch, procedure, portal):
    """El requisito de la moneda se toma como «presentación atada a la marca del Portal» y el Portal
    informa que todos sus requisitos de participación son electrónicos (REQ-233)."""
    monkeypatch.setattr(presentation, "is_physical", lambda text: MONEDA.lower() in text.lower())
    monkeypatch.setattr(presentation, "PORTAL_MARK", re.compile("cotizar en pesos"))
    save_requirements(procedure, portal, {"leida": True, "items": [item(1, ELECTRONIC)]})


def _evaluate(operator_user, procedure, model, fake_external=None, reply=None, offer=None):
    """Con la etapa activa: la evaluación completa NO envía (T-481, REQ-245); el punto pasa por la segunda
    lectura cuando un evaluador la autoriza sobre la evaluación guardada, y el resultado es el de la
    evaluación derivada parcial. Sin `fake_external`, es el resultado de la evaluación."""
    from evaluon.assessment.verifier import custom_id_of

    if fake_external is not None:
        replies = ({custom_id_of(offer, requirement_of(procedure, MONEDA)): reply}
                   if reply is not None else None)
        _, _, (saved,) = second_reading(operator_user, procedure, model, fake_external, replies)
        return results_of(derived_of(saved))[number_of(procedure, MONEDA)]
    model.evaluates(local_script)
    _, runs = run_all(operator_user, procedure)
    return results_of(runs[0])[number_of(procedure, MONEDA)]


def test_the_portal_cumple_carries_the_second_reading_when_the_stage_is_active(
        offer, operator_user, procedure, model, fake_external, portal_presentation):
    """REQ-239: con la etapa activa y la autorización de un evaluador, el «Cumple» de
    `presentacion_portal_electronica` va a la segunda lectura y la respuesta `si` lo deja «Cumple» con
    `facts.verificador` (sin la cita de la oferta: la cita es del Portal)."""
    result = _evaluate(operator_user, procedure, model, fake_external, answer("si"), offer)
    assert result.facts["regla"] == "presentacion_portal_electronica"
    assert result.outcome == "cumple"
    assert result.facts["verificador"]["respuesta"] == "si"
    assert result.citations.get(kind=am.CitationKind.PORTAL).portal_kind == "requisito"


@pytest.mark.parametrize("reply", ["parcial", "no"])
def test_a_second_reading_that_does_not_hold_the_portal_cumple_is_not_a_cumple(
        reply, offer, operator_user, procedure, model, fake_external, portal_presentation):
    """REQ-239: si la segunda lectura responde `parcial` o `no`, el punto deja de ser «Cumple»: queda sin
    determinar por `sin_corroborar`, con lo que dijo el verificador guardado. La pantalla lo nombra
    «Probablemente cumple» porque la lectura de grupo guardada concluyó «cumple» con su cita ubicada y nada
    dice lo contrario (`assessment.inclination`, T-492): ya no por `facts.verificador.antes`."""
    from evaluon.assessment import inclination
    from evaluon.journey import por_hacer

    result = _evaluate(operator_user, procedure, model, fake_external, answer(reply, "el dato del Portal"),
                       offer)
    assert result.outcome == "no_determinado" and result.doubt == "sin_corroborar"
    assert result.outcome != "cumple"
    assert result.facts["verificador"]["respuesta"] == reply
    # Lo que cuenta es el campo cerrado: antes era «Cumple» y el verificador no lo sostuvo.
    assert result.facts["verificador"]["antes"]["resultado"] == "cumple"
    # La evidencia sale de lo guardado (REQ-246), no de lo que dijo el verificador.
    assert por_hacer.cause_of(result, True, inclination.of_results([result])[result.pk]) == por_hacer.PC


def test_with_the_stage_off_the_portal_cumple_stays_without_second_reading(
        offer, operator_user, procedure, model, portal_presentation):
    """REQ-239 (comportamiento conocido, no un error): con la etapa apagada, que es el estado actual del piloto
    (ADR-0104, decisión 10), el «Cumple» de la presentación por el Portal queda «Cumple» sin
    `facts.verificador`. La decisión 10 lo activa después de medir; este test cambia entonces."""
    result = _evaluate(operator_user, procedure, model)
    assert result.facts["regla"] == "presentacion_portal_electronica"
    assert result.outcome == "cumple"
    assert "verificador" not in result.facts


# --- 3. Ninguna regla de la feature decide con palabras del texto libre del modelo ---------------------------

FREE_TEXT = ("explanation", "razonamiento", "falta", "dato", "reasoning")
SOURCES = {
    "presentation": Path(presentation.__file__), "condition": Path(condition.__file__),
    "externals": Path(externals.__file__), "norm_citations": Path(norm_citations.__file__),
    "grounds": Path(grounds.__file__)}

# Las expresiones regulares permitidas por módulo (clave: constante del módulo a la que se asigna, o función:método) y
# sobre qué texto corren. Una expresión nueva falla: hay que mirarla y sumarla acá diciendo sobre qué texto corre.
#  - presentation: el texto del REQUISITO del pliego (`pair.text.text`, plegado), nunca la lectura del modelo.
#  - condition: solo cuenta palabras de la condición que escribió la matriz para ver si se puede comprobar.
#  - externals: los patrones del catálogo corren sobre el texto del requisito del pliego (`externals.match`).
#  - norm_citations: el texto del requisito del pliego, para hallar «artículo N de la norma X» (REQ-238).
#  - grounds: cortan el texto del pliego en oraciones y rótulos de título.
ALLOWED_REGEX = {
    "presentation": Counter({"PHYSICAL": 1, "_PRESENT": 1, "PORTAL_MARK": 1, "_OBLIGATION": 1, "_OFFEROR_DUTY": 1,
                             "_LATER_STAGE": 1, "_PERMISSION": 1, "_CLAUSES": 1}),
    "condition": Counter({"_usable:findall": 1}),
    "externals": Counter({"_check:compile": 1}),
    "norm_citations": Counter({"_ELEM": 1, "_ART": 1, "_INC_BEFORE": 1, "_INC_ANY": 1, "_NORM": 1,
                               "_SENTENCE_END": 1, "_ORPHAN_START": 1, "_OTHER_DOC": 1, "_BRIDGE": 1, "_PAREN": 1,
                               "_is_bridge:sub": 1, "parse:sub": 2, "_issuer_words:findall": 2,
                               "_items:split": 1, "_norms:search": 1}),
    "grounds": Counter({"_SENTENCE_END": 1, "_UNTITLED_PART": 1}),
}
REGEX_FUNCTIONS = {"compile", "search", "match", "sub", "findall", "split", "fullmatch", "finditer"}

# Lecturas permitidas de un campo de texto libre: solo si está vacío, nunca sus palabras.
ALLOWED_READS = {"condition": Counter({("_says_something", "dato"): 1, ("_set_aside", "dato"): 1})}


def _tree(name):
    return ast.parse(SOURCES[name].read_text(encoding="utf-8"))


def _parents(tree):
    return {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}


def _function_of(node, parents):
    while node in parents:
        node = parents[node]
        if isinstance(node, ast.FunctionDef):
            return node.name
    return "<module>"


def regex_calls(name):
    tree = _tree(name)
    parents = _parents(tree)
    found = Counter()
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name) and node.func.value.id == "re"
                and node.func.attr in REGEX_FUNCTIONS):
            parent = parents.get(node)
            if (isinstance(parent, ast.Assign) and isinstance(parent.targets[0], ast.Name)
                    and _function_of(node, parents) == "<module>"):
                found[parent.targets[0].id] += 1
            else:
                found[f"{_function_of(node, parents)}:{node.func.attr}"] += 1
    return found


def free_text_reads(name):
    tree = _tree(name)
    parents = _parents(tree)
    found = Counter()
    for node in ast.walk(tree):
        key = None
        if isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Load) and node.attr in FREE_TEXT:
            key = node.attr
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "get"
              and node.args and isinstance(node.args[0], ast.Constant) and node.args[0].value in FREE_TEXT):
            key = node.args[0].value
        elif (isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Load)
              and isinstance(node.slice, ast.Constant) and node.slice.value in FREE_TEXT):
            key = node.slice.value
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "getattr"
              and len(node.args) > 1 and isinstance(node.args[1], ast.Constant) and node.args[1].value in FREE_TEXT):
            key = node.args[1].value
        if key:
            found[(_function_of(node, parents), key)] += 1
    return found


@pytest.mark.parametrize("name", sorted(SOURCES))
def test_the_regular_expressions_of_the_touched_rules_are_the_allowed_ones(name):
    """REQ-239 (ADR-0095): las expresiones regulares de los módulos que toca la feature son las de la lista
    permitida, cada una sobre el texto del pliego (ver `ALLOWED_REGEX`); una nueva hay que revisarla antes."""
    assert regex_calls(name) == ALLOWED_REGEX[name]


@pytest.mark.parametrize("name", sorted(SOURCES))
def test_no_touched_rule_reads_the_free_text_of_the_model(name):
    """REQ-239 (ADR-0095): ningún módulo lee `explanation`, `razonamiento`, `falta` ni `dato` salvo las dos
    lecturas de `condition.py` que solo miran si el dato está vacío (se comprueba abajo)."""
    assert free_text_reads(name) == ALLOWED_READS.get(name, Counter())


def test_the_two_allowed_reads_of_dato_only_ask_whether_it_is_empty():
    """REQ-239 (ADR-0095): las dos lecturas permitidas de `dato` en `condition.py` son `.strip()` de un valor que
    puede faltar: miran si hay texto, no qué palabras tiene."""
    code = ast.unparse(_tree("condition"))
    assert code.count("(item.get('dato') or '').strip()") == 2


def test_the_presentation_expressions_run_on_the_text_of_the_tender_only():
    """REQ-239: en `presentation.py` las expresiones se aplican al texto plegado del requisito (`fold(text)`,
    `folded` o una de sus cláusulas), y `rule` toma ese texto de `pair.text`, no de la lectura del modelo."""
    tree = _tree("presentation")
    applied = set()
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr in ("search", "match", "split") and node.args):
            applied.add(ast.unparse(node.args[0]))
    assert applied == {"folded", "clause", "fold(text)"}
    rule_source = ast.unparse(next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "rule"))
    assert "pair.text.text" in rule_source and "opening" in rule_source


def _decisions(pair, ctx):
    name = rules.apply(pair, ctx)
    combined = pair.combined
    return (name, combined.outcome, combined.doubt, combined.ask, combined.facts.get("regla"),
            combined.facts.get("aplica"))


# Cualquier texto: incluye frases que dicen lo contrario de lo decidido y las de las listas cerradas.
OTHER_TEXTS = ("", "x", "No se puede comprobar la firma del documento.", "Cumple porque sí.",
               "No se encontró nada sobre el tema; no se acompaña el documento.", "Mesa de Entrada: electrónica",
               "La oferta no cumple: falta el original en la Mesa de Entrada.")


@pytest.mark.parametrize("text", [PHYSICAL, MARKED])
def test_the_presentation_decisions_do_not_change_with_the_free_text_of_the_model(offer, procedure, portal, text):
    """REQ-239 (ADR-0095): `presentation.rule` decide igual con cualquier `explanation` del modelo, con y sin
    dato del Portal, con el dato electrónico o con uno en la Mesa de Entrada."""
    for value in (None, {"leida": True, "items": [item(1, ELECTRONIC)]},
                  {"leida": True, "items": [item(1, DESK)]}):
        if value is not None:
            save_requirements(procedure, portal, value)
        seen = set()
        for words in OTHER_TEXTS:
            combined = combine.Combined(outcome="sin_documento", exigence="documento", explanation=words,
                                        facts={"razonamiento": words, "falta": words})
            seen.add(_decisions(pair_with(text, combined), ctx_of(offer)))
        assert len(seen) == 1, (value, seen)


def test_the_external_decisions_do_not_change_with_the_free_text_of_the_model():
    """REQ-239 (ADR-0095): `externals.rule` y `externals.note` deciden por el texto del pliego y la marca
    cerrada del modelo (`external_flagged`), no por lo que el modelo escribió."""
    for requirement in ("El oferente deberá estar inscripto en el Registro de Proveedores del organismo.",
                        "Acompañar la declaración jurada de domicilio constituido del oferente."):
        for flagged in (True, False):
            seen = set()
            for words in OTHER_TEXTS:
                pair = SimpleNamespace(combined=combine.Combined(outcome="cumple", explanation=words,
                                                                 facts={"razonamiento": words}),
                                       text=SimpleNamespace(text=requirement), requirement=0, groups=[],
                                       external_flagged=flagged)
                seen.add((_decisions(pair, SimpleNamespace(offer=0)), tuple(sorted(externals.note(pair)))))
            assert len(seen) == 1


def test_the_condition_decisions_do_not_change_with_the_free_text_of_the_model():
    """REQ-239 (ADR-0095): `condition.decide` y `condition.rule` deciden por el campo cerrado de la respuesta,
    la cantidad de citas y el dato del Portal; cambiar `explanation` del grupo, la explicación del punto y el
    `dato` de una condición con conclusión no cambia ninguna decisión. (La lectura de `dato` solo mira si hay
    texto: ver el test de las lecturas permitidas.)"""
    from tests.assessment.test_condicion_consistencia import answer as group_answer
    from tests.assessment.test_condicion_consistencia import ctx_of as condition_ctx
    from tests.assessment.test_condicion_consistencia import own, pair_of, portal_verdict

    seen = set()
    for words in OTHER_TEXTS:
        group = group_answer("no_consta", 1, explanation=words)
        pair = pair_of(own("cumple", explanation=words), portal_verdict(),
                       records=[{"resultado": "cumple", "resultado_modelo": "cumple", "dato": words or "a"}])
        seen.add((condition.decide([group], complete=True), _decisions(pair, condition_ctx())))
    assert len(seen) == 1
    assert next(iter(seen))[1][0] == "condicion_no_se_da"


def test_the_norm_citation_parser_reads_only_the_text_it_is_given():
    """REQ-239 (ADR-0095): `norm_citations.parse(text)` recibe solo el texto del requisito del pliego."""
    assert list(inspect.signature(norm_citations.parse).parameters) == ["text"]


# --- 4. Aviso A1 de T-466: el punto marcado por el modelo que el catálogo no conoce -----------------------------

FLAGGED = ("libre deuda", MONEDA)


def test_a_point_marked_external_by_the_model_is_contrasted_but_skips_the_second_reading(
        offer, operator_user, procedure, model, fake_external):
    """REQ-237, REQ-239 (aviso A1 de T-466; comportamiento conocido): el punto que el modelo marcó como «se
    verifica afuera» y el catálogo no conoce sigue su lectura y pasa por el contraste local; la puerta de la
    segunda lectura externa lo salta (`requisito_externo`). Se cuentan los puntos que caen ahí en un caso
    inventado: si se decide cambiar la puerta, este número y este test se actualizan. T-481: la segunda
    lectura es la autorizada sobre la evaluación guardada, y la evaluación completa no envía nada."""

    def script(call):
        if "libre deuda" in call.requirement:
            return says("cumple", call.quote(DECLARATION), external=True)
        if MONEDA in call.requirement:
            return says("cumple", call.quote(PRICES), external=True)
        return local_script(call)

    runs, _, (saved,) = second_reading(operator_user, procedure, model, fake_external, script=script)
    results = results_of(runs[0])
    marked = [r for r in results.values() if r.facts.get("externo_nota")]
    fell_in_the_gap = [r for r in marked if r.outcome == "cumple" and "verificador" not in r.facts]
    assert len(marked) == len(fell_in_the_gap) == len(FLAGGED) == 2
    assert {r.requirement.number for r in marked} == {number_of(procedure, n) for n in FLAGGED}
    assert all(r.doubt == "" for r in marked)
    # El contraste local corrió para esos puntos, y la API externa no recibió ninguno.
    assert model.contrast_calls
    sent = {p.custom_id for p in fake_external.messages}
    assert sent
    assert not {verifier.custom_id_of(offer, r.requirement) for r in marked} & sent
    assert saved.verification.record()["counts"]["verificador"]["no_enviadas"]["requisito_externo"] == 2
    # Los demás «Cumple» con cita sí fueron: la puerta salta solo a los marcados.
    derived = results_of(derived_of(saved))
    others = [r for r in results.values() if r.outcome == "cumple" and r not in marked and r.citations.exists()]
    assert others and all("verificador" in derived[r.requirement.number].facts for r in others)
