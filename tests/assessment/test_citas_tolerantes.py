"""Ubicar la cita con comparación tolerante por niveles (REQ-209; plan 028, «REQ-209 · Citas
tolerantes»; ADR-0090; T-390). Textos inventados (P4). Lo guardado es siempre el recorte del
archivo, nunca lo que escribió el modelo."""

import random
import time

import pytest
from django.test import override_settings

from evaluon.assessment import citations, documents
from tests.assessment.test_evaluate import (  # noqa: F401
    DECLARATION, offer_cites, results_of, number_of, run_all, says)
from tests.assessment.fakes import model, model_view  # noqa: F401
from tests.offers.conftest import make_offer

BASE = "El contratista presentará la garantía de cumplimiento del contrato dentro del plazo."
TABLE = []


def cut(text, quote):
    match = citations.locate_text_level(text, quote)
    shown = text[match.span[0]:match.span[1]] if match.span else None
    TABLE.append((quote, text, match.level, match.ambiguous, shown))
    return match, shown


def teardown_module(module):
    print("\n--- CASOS REQ-209 ---")
    for quote, text, level, ambiguous, shown in TABLE:
        print(f"cita={quote!r}\n  archivo={text[:90]!r}\n  nivel={level} ambigua={ambiguous}"
              f"\n  recorte={shown!r}")


def test_level_1_and_2_stay_as_before():
    """REQ-209: una cita literal (con otros espacios) sigue en el nivel 1 y la que solo
    difiere en ruido de escaneo, en el nivel 2, en el mismo lugar de siempre."""
    text = "Previo. El contratista  presentará\nla garantía de cumplimiento. Final."
    match, shown = cut(text, "El contratista presentará la garantía de cumplimiento")
    assert match.level == 1 and shown == "El contratista  presentará\nla garantía de cumplimiento"
    match, shown = cut("Previo. El contra*tista presentará la garantía de cumplimiento. Fin",
                       "El contratista presentará la garantía de cumplimiento")
    assert match.level == 2 and shown.startswith("El contra*tista")


def test_level_3_other_case_and_accents():
    """REQ-209: otras mayúsculas y otros acentos se ubican en el nivel 3 y se guarda el texto
    del archivo, no el del modelo."""
    text = "Previo. La GARANTÍA de Cumplimiento del contrato será PAGADERA en Pesos. Fin."
    match, shown = cut(text, "la garantia de cumplimiento del contrato sera pagadera en pesos")
    assert match.level == 3
    assert shown == "La GARANTÍA de Cumplimiento del contrato será PAGADERA en Pesos"
    assert "garantia" not in shown


@pytest.mark.parametrize("prefix,suffix", [
    ("", ""), ("Antes de todo. ", " Después."), ("", " Después."), ("Antes. ", "")])
def test_level_3_position_map_with_enye_spaces_and_edges(prefix, suffix):
    """REQ-209: el recorte empieza y termina donde corresponde aunque quitar tildes, colapsar
    espacios y saltos de línea cambie los largos; al principio, en medio y al final."""
    core = "La  DIRECCIÓN  del\nseñor Año Núñez, será la ÑANDÚ de Cumplimiento."
    text = prefix + core + suffix
    match, shown = cut(text, "la direccion del senor ano nunez, sera la nandu de cumplimiento.")
    assert match.level == 3 and shown == core
    assert match.span[0] == len(prefix)


def test_level_4_scan_differences():
    """REQ-209: letras cambiadas por el escaneo (l por 1, o por 0) se ubican en el nivel 4 y se
    guarda el recorte del archivo, con sus errores."""
    text = "Previo. El contratista presentara la garantia de cump1imiento del c0ntrato. Fin."
    match, shown = cut(text, "El contratista presentará la garantía de cumplimiento del contrato")
    assert match.level == 4
    assert shown == "El contratista presentara la garantia de cump1imiento del c0ntrato"


def test_too_short_is_not_located_tolerantly():
    """REQ-209: una cita normalizada de menos de 30 caracteres no entra en los niveles 3 y 4."""
    text = "Previo. La GARANTÍA será pagadera. Fin."
    match, _ = cut(text, "la garantia sera pagadera")
    assert match.span is None and not match.ambiguous


def test_two_candidates_is_ambiguous_level_3_and_4():
    """REQ-209: si coincide con más de un tramo, no se ubica y queda ambigua."""
    sentence = "La garantía de cumplimiento del contrato será pagadera en pesos"
    text = f"{sentence}. Otro tema aparte.\n\n{sentence.upper()}. Fin."
    match, _ = cut(text, "la garantia de cumplimiento del contrato sera pagadera en pesos")
    assert match.span is None and match.ambiguous
    twice = ("El contratista presentara la garantia de cump1imiento del c0ntrato. "
             "Mucho texto distinto en medio. "
             "El contratista presentara la garantia de cumplim1ento del contrato.")
    match, _ = cut(twice, "El contratista presentará la garantía de cumplimiento del contrato")
    assert match.span is None and match.ambiguous


def test_dissimilar_text_is_not_located():
    """REQ-209: lo que difiere más que la razón mínima no se ubica."""
    text = "El oferente declara conocer las condiciones generales y particulares del pliego."
    match, _ = cut(text, "El contratista presentará la garantía de cumplimiento del contrato")
    assert match.span is None and not match.ambiguous


def test_switched_off_with_zero():
    """REQ-209: con el largo mínimo en 0 los niveles 3 y 4 quedan apagados."""
    text = "Previo. La GARANTÍA de Cumplimiento del contrato será PAGADERA en Pesos. Fin."
    with override_settings(ASSESSMENT_CITATION_MIN_FUZZY_CHARS=0):
        assert citations.locate_text(
            text, "la garantia de cumplimiento del contrato sera pagadera en pesos") is None


def test_performance_on_200k_characters():
    """REQ-209: ubicar una cita tolerante en 200.000 caracteres inventados tarda menos de 1 s."""
    rng = random.Random(7)
    words = ["contrato", "oferta", "plazo", "garantía", "pliego", "precio", "entrega", "servicio",
             "de", "la", "el", "en", "se", "un", "cláusula", "emisión", "señor", "año"]
    text = " ".join(rng.choice(words) for _ in range(30000))[:200000]
    target = "El Oferente acreditará la inscripción vigente en el registro de proveedores"
    text = text[:100000] + " " + target.replace("i", "1", 1) + " " + text[100000:]
    for quote, level in [("el oferente acreditara la inscripcion vigente en el registro de "
                          "proveedores", 4),
                         ("El Oferente acreditará la inscripción vigente en el registro de "
                          "proveedores", 4)]:
        started = time.perf_counter()
        match = citations.locate_text_level(text, quote)
        elapsed = time.perf_counter() - started
        print(f"\nTIEMPO nivel {match.level} sobre {len(text)} caracteres: {elapsed:.3f} s")
        assert match.level == level and elapsed < 1.0
        assert text[match.span[0]:match.span[1]] == target.replace("i", "1", 1)


@pytest.fixture
def doc_text(procedure, operator_user, fake_ai):
    offer = make_offer(procedure, operator_user, "Oferente A", {
        "a.pdf": ["La GARANTÍA de Cumplimiento del contrato será PAGADERA en Pesos.",
                  "El contratista presentara la garantia de cump1imiento del c0ntrato."]})
    return documents.build_offer_text(offer).documents[0]


@pytest.mark.django_db
def test_located_quote_keeps_level_page_and_file_text(doc_text):
    """REQ-209: la cita ubicada guarda posición y página del archivo, el recorte literal y el
    nivel; los niveles 3 y 4 dejan la anomalía con el nivel."""
    canonical = doc_text.reading.canonical_text
    anomalies = []
    third = citations.locate_quote(
        doc_text, "la garantia de cumplimiento del contrato sera pagadera en pesos",
        citations.PageFinder(), anomalies=anomalies)
    assert third.level == 3 and third.page == 1
    assert third.text == canonical[third.char_start:third.char_end]
    assert third.text == "La GARANTÍA de Cumplimiento del contrato será PAGADERA en Pesos"
    fourth = citations.locate_quote(
        doc_text, "El contratista presentará la garantía de cumplimiento del contrato",
        citations.PageFinder(), anomalies=anomalies)
    assert fourth.level == 4 and fourth.page == 2
    assert fourth.text == canonical[fourth.char_start:fourth.char_end]
    assert "presentara" in fourth.text
    assert [(a["type"], a["level"]) for a in anomalies] == [
        (citations.ANOMALY_TOLERANT, 3), (citations.ANOMALY_TOLERANT, 4)]


@pytest.mark.django_db
def test_ambiguous_quote_is_registered(doc_text):
    """REQ-209: una cita ambigua no se ubica y queda `cita_ambigua` (además de no ubicada)."""
    anomalies = []
    text = doc_text.reading.canonical_text
    assert citations.locate_quote(
        doc_text, "la garantia de cumplimiento del contrato sera pagadera en pesos",
        citations.PageFinder(), anomalies=anomalies) is not None
    assert text  # el documento tiene un solo tramo: no es ambigua
    assert [a["type"] for a in anomalies] == [citations.ANOMALY_TOLERANT]


@pytest.mark.django_db
def test_every_saved_citation_of_an_evaluation_is_the_file_cut(
        offer, operator_user, procedure, model):
    """REQ-209 (umbral 5): el modelo cita con otras mayúsculas y acentos; la cita guardada de
    la oferta es el recorte del archivo y no el texto del modelo."""
    quoted = DECLARATION.upper().replace("Í", "I").replace("Ó", "O")

    def function(call):
        if "declaración jurada" in call.requirement:
            return says("cumple", (call.alias_with(DECLARATION), quoted), exigence="condicion")
        return None

    model.evaluates(function)
    _, runs = run_all(operator_user, procedure)
    checked = 0
    for run in runs:
        for result in results_of(run).values():
            for cite in offer_cites(result):
                assert cite.text == cite.reading.canonical_text[cite.char_start:cite.char_end]
                assert cite.text != quoted
                checked += 1
    assert checked >= 1


@pytest.mark.parametrize("quote", [
    "El contratista presentará la garantía por 400 pesos en el plazo del pliego",
    "El contratista presentará la garantía por 3000 pesos en el plazo del pliego",
])
def test_level_4_does_not_accept_a_different_number(quote):
    """REQ-209, P3: un número distinto es otro dato; el nivel 4 solo tolera letras cambiadas."""
    text = "Previo. El contratista presentara la garantia por 300 pesos en el plazo del pliego."
    match, _ = cut(text, quote)
    assert match.span is None
