"""T-464 (spec 032, REQ-233 y REQ-239): la presentación en la Mesa de Entrada atada a la marca «Requiere
presentar» del Portal se decide con el dato de los requisitos de participación que el Portal informa,
igual para todas las ofertas y antes de mirar la oferta. Datos y textos inventados (P4); sin red ni
modelo."""

from types import SimpleNamespace

import pytest

from evaluon.assessment import combine, presentation, rules, verifier
from evaluon.portal import models as pm
from tests.assessment.test_comite_t257 import MARKED, PHYSICAL, ctx_of, pair_with
from tests.assessment.test_ordering import portal  # noqa: F401 - `portal` es fixture
from tests.assessment.test_portal_facts import located

pytestmark = pytest.mark.django_db

ELECTRONIC = "documentacion_electronica"
DESK = "mesa_de_entrada"


def item(number, form, section="administrativos"):
    shown = {ELECTRONIC: "Documentación electrónica", DESK: "Mesa de Entrada"}.get(form, "Rótulo raro")
    return {"seccion": section, "numero": number, "descripcion": f"Requisito inventado {number}",
            "tipo_documento": shown, "forma": form}


def save_requirements(procedure, portal, value):
    pm.PortalProcedureData.objects.update_or_create(
        procedure=procedure, defaults={"item": portal, "requirements": value})


def run(offer, text, combined, **extra):
    pair = pair_with(text, combined, **extra)
    return rules.apply(pair, ctx_of(offer)), pair.combined


# Tres ofertas que hoy dan resultados distintos: sin nada, con una cita ubicada y con lectura incompleta.
def three_offers():
    return {
        "sin_citas": combine.Combined(outcome="sin_documento", exigence="documento"),
        "con_citas": combine.Combined(outcome="cumple", citations=[located("Recibido en Mesa de Entrada.")]),
        "lectura_incompleta": combine.Combined(outcome="no_determinado", doubt="lectura_incompleta",
                                               unread_warning=True),
    }


def same(results):
    first = results[0]
    return all(r[0] == first[0] and r[1].outcome == first[1].outcome and r[1].question == first[1].question
               and r[1].explanation == first[1].explanation and r[1].portal == first[1].portal
               for r in results)


def test_no_requirement_asks_for_the_desk_is_cumple_in_every_offer(offer, procedure, portal):
    """REQ-233: con requisitos del Portal que son todos electrónicos, la presentación atada a la marca
    es «Cumple» propuesto, con la regla `presentacion_portal_electronica`, igual con las tres ofertas."""
    save_requirements(procedure, portal, {"leida": True, "items": [item(1, ELECTRONIC),
                                                                   item(2, ELECTRONIC, "tecnicos")]})
    results = [run(offer, MARKED, combined) for combined in three_offers().values()]
    assert same(results)
    name, result = results[0]
    assert name == "presentacion_portal_electronica"
    assert result.outcome == "cumple" and result.doubt == "" and not result.ask
    assert result.facts["regla"] == "presentacion_portal_electronica"


def test_the_portal_citation_names_the_requirements_origin_link_and_date(offer, procedure, portal):
    """REQ-233: la cita del Portal lleva los requisitos con su forma, el ítem de origen y el enlace y la
    fecha de la página."""
    save_requirements(procedure, portal, {"leida": True, "items": [item(1, ELECTRONIC),
                                                                   item(2, ELECTRONIC, "tecnicos")]})
    _, result = run(offer, MARKED, combine.Combined(outcome="sin_documento"))
    assert len(result.portal) == 1
    cite = result.portal[0]
    assert cite["item"] == portal.pk and cite["kind"] == presentation.PORTAL_KIND
    assert "https://portal.invalid/cuadro" in cite["text"]
    assert f"{portal.page.fetched_at:%d/%m/%Y}" in cite["text"]
    assert "Requisito inventado 1" in cite["text"] and "Requisito inventado 2" in cite["text"]
    assert "documentación electrónica" in cite["text"]
    assert "administrativos" in cite["text"] and "tecnicos" in cite["text"]


def test_a_requirement_at_the_desk_is_no_determinado_naming_it_in_every_offer(offer, procedure, portal):
    """REQ-233: si algún requisito del Portal se presenta en Mesa de Entrada, «No determinado» con la
    pregunta que lo nombra (sección y número), regla `presentacion_portal_mesa`, igual en las tres."""
    save_requirements(procedure, portal, {"leida": True, "items": [item(1, ELECTRONIC),
                                                                   item(3, DESK, "tecnicos")]})
    results = [run(offer, MARKED, combined) for combined in three_offers().values()]
    assert same(results)
    name, result = results[0]
    assert name == "presentacion_portal_mesa"
    assert result.outcome == "no_determinado" and result.ask
    assert "tecnicos" in result.question and "3" in result.question
    assert "Requisito inventado 3" in result.question
    assert "Requisito inventado 1" not in result.question
    assert result.facts["regla"] == "presentacion_portal_mesa"
    assert not combine.addresses_offeror(result.question)


@pytest.mark.parametrize("value", [
    {},                                                    # sin leer
    {"leida": False, "items": []},                         # la sección no estaba
    {"leida": False, "items": [item(1, ELECTRONIC)]},      # leída en falso con ítems: no se decide
    {"leida": True, "items": []},                          # lista vacía: nada respalda
    {"leida": True, "items": [item(1, ELECTRONIC), item(2, "otra")]},  # un rótulo desconocido
])
def test_without_data_the_current_question_stays(offer, procedure, portal, value):
    """REQ-233 (plan, duda 11, opción a): dato sin leer, lista vacía o algún requisito de forma `otra`:
    sigue como hoy (`presentacion_fisica_sin_marca`, la pregunta de la marca), no se decide sin dato."""
    save_requirements(procedure, portal, value)
    combined = combine.Combined(outcome="sin_documento", exigence="documento")
    name, result = run(offer, MARKED, combined)
    assert name == "presentacion_fisica_sin_marca"
    assert result.outcome == "no_determinado" and "Requiere presentar" in result.question


def test_without_a_saved_procedure_data_the_current_question_stays(offer):
    """REQ-233: un procedimiento sin datos del Portal sigue como hoy."""
    name, _ = run(offer, MARKED, combine.Combined(outcome="sin_documento", exigence="documento"))
    assert name == "presentacion_fisica_sin_marca"


def test_a_physical_presentation_not_tied_to_the_portal_mark_ignores_the_portal(offer, procedure, portal):
    """REQ-233: si el pliego no ata la presentación a la marca del Portal, sigue como hoy aunque el
    Portal tenga el dato (aquí, atada a la forma de garantía y sin dato de la forma: no se decide)."""
    save_requirements(procedure, portal, {"leida": True, "items": [item(1, ELECTRONIC)]})
    name, result = run(offer, PHYSICAL, combine.Combined(outcome="sin_documento", exigence="documento"))
    assert not (name or "").startswith("presentacion_portal")
    assert result.portal == []


def test_a_circular_that_touches_the_requirement_keeps_the_circular_question(offer, procedure, portal):
    """REQ-233: una circular que toca el requisito se mira antes que el Portal y sigue como hoy."""
    save_requirements(procedure, portal, {"leida": True, "items": [item(1, ELECTRONIC)]})
    pair = pair_with(MARKED, combine.Combined(outcome="sin_documento", exigence="documento"))
    pair.text.clarifications = [object()]
    name = rules.apply(pair, ctx_of(offer))
    result = pair.combined
    assert name == "presentacion_fisica_con_circular"
    assert result.question == presentation.CIRCULAR_QUESTION


def test_the_new_cumple_rule_goes_through_the_second_reading():
    """REQ-233, REQ-239: la regla nueva de «Cumple» está en `CITED_RULES` (la revisa la segunda lectura
    cuando la etapa está activa); la de «No determinado» no (no concluye)."""
    assert presentation.RULE_PORTAL_ELECTRONIC == "presentacion_portal_electronica"
    assert presentation.RULE_PORTAL_ELECTRONIC in verifier.CITED_RULES
    assert presentation.RULE_PORTAL_DESK == "presentacion_portal_mesa"
    assert presentation.RULE_PORTAL_DESK not in verifier.CITED_RULES


def test_the_cumple_of_the_portal_is_sent_to_the_second_reading(offer, procedure, portal):
    """REQ-239: con la cita del Portal en `portal`, la celda no se salta por «decidida por regla» ni por
    «sin cita»."""
    save_requirements(procedure, portal, {"leida": True, "items": [item(1, ELECTRONIC)]})
    _, result = run(offer, MARKED, combine.Combined(outcome="sin_documento"))
    assert result.portal
    cell = SimpleNamespace(combined=result, text=SimpleNamespace(text=MARKED), external_flagged=False,
                           group_documents=())
    assert verifier.skip_reason(cell) is None



# --- Guardado de punta a punta (el esquema de T-474: clase `requisito`) ------------------------------------


def save(rows, offer, text, combined):
    """Aplica las reglas a un par y lo guarda como lo hace la evaluación (`_save_pair`), en una corrida
    nueva; devuelve el resultado vuelto a leer de la base."""
    from evaluon.assessment import models as am
    from evaluon.assessment.services import evaluate

    pair = evaluate.PairData(requirement=rows.requirement,
                             text=SimpleNamespace(text=text, quotes=[], clarifications=[]),
                             combined=combined)
    pair.groups = [SimpleNamespace(index=0, result="no_consta", citations=[], portal=[],
                                   unreadable=None, external=False)]
    pair.rule = rules.apply(pair, ctx_of(offer))
    run = am.Run.objects.create(
        request=rows.request, offer=offer, matrix_version=rows.version, number=2,
        channel=am.Channel.SCREEN, documents=[], norms={}, models_used={}, parameters={},
        prompt_versions={})
    result, question = evaluate._save_pair(run, offer, pair, offer.procedure)
    return am.Result.objects.get(pk=result.pk), question


def test_the_cumple_with_its_portal_citation_is_saved_and_read_back(rows, offer, procedure, portal):
    """REQ-233: el «Cumple» de «todos electrónicos» se guarda con la regla y la cita de clase `requisito`
    (con ítem y texto, y el resto de campos en nulo), y se vuelve a leer igual."""
    from evaluon.assessment import models as am

    save_requirements(procedure, portal, {"leida": True, "items": [item(1, ELECTRONIC)]})
    result, question = save(rows, offer, MARKED, combine.Combined(outcome="sin_documento"))
    assert result.outcome == "cumple" and result.facts["regla"] == "presentacion_portal_electronica"
    assert question is None
    cite = result.citations.get(kind=am.CitationKind.PORTAL)
    assert cite.portal_kind == am.PortalKind.REQUISITO == "requisito"
    assert cite.portal_item_id == portal.pk and cite.text
    assert "https://portal.invalid/cuadro" in cite.text
    for empty in ("document", "reading", "page", "char_start", "char_end", "requirement_quote",
                  "norm_unit", "answer"):
        assert getattr(cite, empty) is None, empty


def test_the_desk_branch_is_saved_with_its_question(rows, offer, procedure, portal):
    """REQ-233: la rama «Mesa de Entrada» se guarda como «No determinado», con la pregunta que nombra el
    requisito y la cita del Portal."""
    from evaluon.assessment import models as am

    save_requirements(procedure, portal, {"leida": True, "items": [item(4, DESK)]})
    result, question = save(rows, offer, MARKED, combine.Combined(outcome="sin_documento"))
    assert result.outcome == "no_determinado" and result.facts["regla"] == "presentacion_portal_mesa"
    assert question is not None and "Requisito inventado 4" in question.text
    assert result.citations.get(kind=am.CitationKind.PORTAL).portal_kind == "requisito"


# --- El modelo no escribe la clase `requisito` ---------------------------------------------------------------


def test_the_class_requisito_is_not_one_the_model_or_the_lists_can_write(offer, tmp_path):
    """REQ-233: los validadores del dato del Portal aceptan las cuatro clases de siempre y rechazan
    `requisito`; los mensajes de error no la nombran."""
    from evaluon.assessment import evaluation as ev
    from tests.assessment.test_evaluation import _list_with

    assert ev.MODEL_PORTAL_KINDS == ("garantia", "cotizacion", "total", "cuit")

    def bad(raw):
        raw["ofertas"][0]["requisitos"][5]["portal"] = {"tipo": "requisito", "valor": "1"}
    with pytest.raises(ev.ExpectedError, match="portal") as error:
        ev.load_expected(_list_with(tmp_path, bad))
    assert "garantia, cotizacion, total, cuit" in str(error.value)
    assert "requisito)" not in str(error.value) and ", requisito" not in str(error.value)

    problem = ev._truth_portal_problem(offer, {"portal": "requisito", "valor": "1"})
    assert problem and "requisito" not in problem and "garantia, cotizacion, total, cuit" in problem

    cells = tmp_path / "celdas.yaml"
    cells.write_text("visto_bueno: ok\nceldas:\n- {oferta: 1, fila: 1, tipo: requisito, valor: '1',"
                     " coincide: true}\n", encoding="utf-8")
    with pytest.raises(ev.ExpectedError) as error:
        ev.load_portal_cells(cells)
    assert "requisito" not in str(error.value).split("lleva")[-1]
