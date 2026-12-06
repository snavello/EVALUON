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


@pytest.fixture
def twice_text(procedure, operator_user, fake_ai):
    offer = make_offer(procedure, operator_user, "Oferente B", {
        "b.pdf": ["La garantía de cumplimiento del contrato será pagadera en pesos.",
                  "LA GARANTÍA DE CUMPLIMIENTO DEL CONTRATO SERÁ PAGADERA EN PESOS."]})
    return documents.build_offer_text(offer).documents[0]


@pytest.mark.django_db
def test_ambiguous_quote_is_registered(twice_text):
    """REQ-209: una cita que coincide con dos lugares no se ubica y `locate_quote` deja
    `cita_ambigua` (antes de `cita_no_ubicada`); sin el registro este test falla."""
    anomalies = []
    found = citations.locate_quote(
        twice_text, "la garantia de cumplimiento del contrato sera pagadera en pesos",
        citations.PageFinder(), anomalies=anomalies)
    assert found is None
    assert [a["type"] for a in anomalies] == [citations.ANOMALY_AMBIGUOUS,
                                               citations.ANOMALY_NOT_FOUND]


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


PAD = "El oferente declara conocer las condiciones generales y particulares del pliego. "
OPPOSITES = [
    ("el contratista deberá presentar la garantía de cumplimiento del contrato",
     "el contratista no deberá presentar la garantía de cumplimiento del contrato"),
    ("el contratista no deberá presentar la garantía de cumplimiento del contrato",
     "el contratista deberá presentar la garantía de cumplimiento del contrato"),
    ("el contratista podrá presentar la garantía de cumplimiento del contrato",
     "el contratista no podrá presentar la garantía de cumplimiento del contrato"),
    ("el servicio incluye el mantenimiento preventivo de todos los equipos entregados",
     "el servicio excluye el mantenimiento preventivo de todos los equipos entregados"),
    ("la oferta se presenta con el certificado de inscripción vigente de proveedores",
     "la oferta se presenta sin el certificado de inscripción vigente de proveedores"),
    ("la oferta debe tener un plazo mayor a treinta días corridos desde la apertura",
     "la oferta debe tener un plazo menor a treinta días corridos desde la apertura"),
    ("se fija un plazo mínimo de entrega de treinta días desde la orden de compra",
     "se fija un plazo máximo de entrega de treinta días desde la orden de compra"),
    ("el precio unitario cotizado incluye todos los impuestos vigentes al momento",
     "el precio total cotizado incluye todos los impuestos vigentes al momento"),
    ("el firmante es el señor Rodríguez, representante legal de la firma oferente",
     "el firmante es el señor Rodrigues, representante legal de la firma oferente"),
    ("el firmante es el señor Gómez, representante legal de la firma oferente indicada",
     "el firmante es el señor González, representante legal de la firma oferente indicada"),
    ("la firma Servicios Sintéticos S.A. presenta la oferta para el renglón indicado",
     "la firma Servicios Sintéticos S.R.L. presenta la oferta para el renglón indicado"),
    ("el plazo de entrega es de diez días hábiles contados desde la orden de compra",
     "el plazo de entrega es de diez días corridos contados desde la orden de compra"),
    ("el plazo de entrega es de 15 días contados desde la orden de compra del pliego",
     "el plazo de entrega es de 51 días contados desde la orden de compra del pliego"),
    ("el plazo de entrega es de 15 días contados desde la orden de compra del pliego",
     "el plazo de entrega es de 150 días contados desde la orden de compra del pliego"),
    ("el monto total ofertado asciende a 1.234.567,89 pesos con impuestos incluidos",
     "el monto total ofertado asciende a 1.234.567,98 pesos con impuestos incluidos"),
    ("el monto total ofertado asciende a 1.234.567,89 pesos con impuestos incluidos",
     "el monto total ofertado asciende a 1234567,89 pesos con impuestos incluidos"),
    ("la garantía será del 5 % del monto total de la oferta presentada por la firma",
     "la garantía será del 15 % del monto total de la oferta presentada por la firma"),
    ("el acto de apertura será el 15/03/2026 en la sede indicada por el organismo",
     "el acto de apertura será el 15/03/2025 en la sede indicada por el organismo"),
    ("conforme a la cláusula 12.3 del pliego el oferente deberá acreditar su registro",
     "conforme a la cláusula 12.8 del pliego el oferente deberá acreditar su registro"),
    ("la oferta del renglón 1 cotiza el servicio mensual de mantenimiento completo",
     "la oferta del renglón 7 cotiza el servicio mensual de mantenimiento completo"),
]


@pytest.mark.parametrize("quote,file_text", OPPOSITES)
def test_level_4_never_places_a_quote_on_a_text_that_says_something_else(quote, file_text):
    """REQ-209, P3: el nivel 4 no es aproximado: ni una palabra de sentido contrario, ni un
    nombre u otra forma societaria, ni una cifra distinta se ubican."""
    match, _ = cut(PAD + file_text + ". Fin.", quote)
    assert match.span is None


@pytest.mark.parametrize("quote,file_text,expected", [
    ("el contratista presentará la garantía de cumplimiento",
     "El contratista presentara la garantia de cump1imiento", "cump1imiento"),
    ("el contrato se firmará con el adjudicatario dentro del plazo indicado",
     "El c0ntrato se firmara con el adjudicatario dentro del plazo indicado", "c0ntrato"),
    ("el oferente acreditará la inscripción vigente en el registro de proveedores",
     "EL OFERENTE ACREDITARA LA 1NSCRIPCION VIGENTE EN EL REGISTRO DE PROVEEDORES",
     "1NSCRIPCION"),
    ("la declaración de contratista sintético vigente del oferente firmante",
     "la declaración de con-\ntratista sintético vigente del oferente firmante",
     "con-\ntratista"),
])
def test_level_4_places_the_closed_list_of_scan_confusions(quote, file_text, expected):
    """REQ-209: `1` por `l`, `0` por `o`, mayúsculas sin acentos con `1` por `I` y el guion de
    corte de línea se ubican en el nivel 4 (o antes) con el recorte exacto del archivo."""
    text = "Previo. " + file_text + ". Fin."
    match, shown = cut(text, quote)
    assert match.span is not None and match.level in (2, 4)
    assert expected in shown
    if "trat1sta" in file_text:
        assert match.level == 4


def test_level_4_rn_read_as_m():
    """REQ-209: una palabra con `rn` leída como `m` se ubica en el nivel 4."""
    text = "Previo. El sisterna debe ser rnodular y permitir la ampliación de rnódulos. Fin."
    match, shown = cut(text, "el sistema debe ser modular y permitir la ampliación de módulos")
    assert match.level == 4
    assert shown == "El sisterna debe ser rnodular y permitir la ampliación de rnódulos"


def test_level_4_does_not_accept_a_missing_or_added_letter_or_word():
    """REQ-209: si el escaneo se comió o agregó una letra o una palabra, no se ubica."""
    base = "el contratista presentará la garantía de cumplimiento del contrato"
    for changed in ("el contratista presentará la garantía de cumplimento del contrato",
                    "el contratista presentará la garantía de cumplimiiento del contrato",
                    "el contratista presentará la garantía cumplimiento del contrato",
                    "el contratista presentará la garantía de mero cumplimiento del contrato"):
        match, _ = cut("Previo. " + changed + ". Fin.", base)
        assert match.span is None


def test_a_cut_in_the_middle_of_a_number_is_not_placed():
    """REQ-209: la cita no puede arrancar ni terminar en medio de una cifra del archivo."""
    text = "Previo. La garantía cotizada es de 1500 pesos por cada uno de los renglones. Fin."
    match, _ = cut(text, "la garantia cotizada es de 500 pesos por cada uno de los renglones")
    assert match.span is None


def test_time_of_a_long_quote_that_is_not_in_a_long_repetitive_text():
    """REQ-209: una cita de 1.000 caracteres que no está en 300.000 caracteres con frases
    repetidas se descarta en menos de 1 segundo (la primera vez, con el plegado del texto)."""
    sentences_ = [f"La cláusula {n} del pliego exige presentar la garantía de cumplimiento. "
                  for n in range(1, 40)]
    text = "".join(sentences_[i % 39] for i in range(4600))[:300000]
    quote = ("La cláusula 7 del pliego exige presentar la garantía de cumplimiento. " * 14)[:1000]
    quote = quote.replace("exige", "no exige", 3)
    started = time.perf_counter()
    match = citations.locate_text_level(text, quote)
    elapsed = time.perf_counter() - started
    print(f"\nTIEMPO cita de {len(quote)} que no está en {len(text)}: {elapsed:.3f} s")
    assert match.span is None and elapsed < 1.0


def test_time_of_fifty_quotes_against_the_levels_off():
    """REQ-209: 50 citas de una evaluación inventada sobre 300.000 caracteres no tardan más del
    doble que con los niveles 3 y 4 apagados."""
    rng = random.Random(3)
    words = ["contrato", "oferta", "plazo", "garantía", "pliego", "precio", "entrega",
             "servicio", "de", "la", "el", "en", "se", "un", "cláusula", "emisión"]
    pieces = [" ".join(rng.choice(words) for _ in range(14)) + "." for _ in range(2400)]
    text = " ".join(pieces)[:300000]
    quotes_ = []
    for index in range(50):
        piece = pieces[100 + index * 40]
        quotes_.append([piece, piece.upper(), piece.replace("o", "0", 1), "no está " + piece][
            index % 4])

    def run():
        started = time.perf_counter()
        for quote in quotes_:
            citations.locate_text_level(text, quote)
        return time.perf_counter() - started

    with override_settings(ASSESSMENT_CITATION_MIN_FUZZY_CHARS=0):
        off = run()
    citations._fold_cached.cache_clear()
    citations._normalized_cached.cache_clear()
    citations._scanned_cached.cache_clear()
    on = run()
    located = sum(citations.locate_text_level(text, q).span is not None for q in quotes_)
    print(f"\nTIEMPO 50 citas: con niveles {on:.3f} s, apagados {off:.3f} s; ubicadas {located}")
    assert on <= 2 * off + 0.05


def test_the_closed_list_of_confusions_is_fixed():
    """REQ-209: la lista cerrada de confusiones del nivel 4 no cambia sin querer; agregar o
    sacar una equivalencia hace fallar este test."""
    singles, pairs, doubtful = citations.LIST_OF_CONFUSIONS
    assert singles == {"0": "o", "o": "o", "5": "s", "s": "s", "8": "b", "b": "b"}
    assert pairs == {("r", "n"): "m", ("v", "v"): "w", ("c", "l"): "d"}
    assert doubtful == "1|!"


@pytest.mark.parametrize("quote,file_text", [
    ("el oferente había presentado la garantía de cumplimiento del contrato",
     "el oferente habla presentado la garantía de cumplimiento del contrato"),
    ("el oferente habla presentado la garantía de cumplimiento del contrato",
     "el oferente había presentado la garantía de cumplimiento del contrato"),
    ("la regla de cumplimiento del contrato será pagadera en pesos argentinos",
     "la regia de cumplimiento del contrato será pagadera en pesos argentinos"),
    ("el oferente vería la garantía de cumplimiento del contrato presentada",
     "el oferente verla la garantía de cumplimiento del contrato presentada"),
    ("el oferente presentará la garantía de cumplimiento del contrato en pesos",
     "el oferehte presentará la garantía de cumplimiento del contrato en pesos"),
])
def test_level_4_does_not_equate_a_real_l_with_a_real_i_nor_any_other_letters(quote, file_text):
    """REQ-209: una `l` y una `i` que son letras en los dos lados no se igualan (había/habla,
    regla/regia, vería/verla); tampoco una `n` con una `h` ni ninguna letra fuera de la lista."""
    match, _ = cut("Previo. " + file_text + ". Fin.", quote)
    assert match.span is None


def test_a_doubtful_scan_character_is_tried_as_l_and_as_i():
    """REQ-209: un `1` junto a una letra vale como `l` o como `i`; la cita se ubica con
    cualquiera de las dos lecturas si hay un solo candidato, y si hay dos (la forma dudosa y la
    otra) no se ubica y queda ambigua."""
    base = "el oferente hab1a presentado la garantía de cumplimiento del contrato"
    for quote in ("el oferente había presentado la garantía de cumplimiento del contrato",
                  "el oferente habla presentado la garantía de cumplimiento del contrato"):
        match, shown = cut("Previo. " + base + ". Fin.", quote)
        assert match.level == 4 and shown == base
    twice = ("Previo. " + base + ". Otro. el oferente hab|a presentado la garantía de "
             "cumplimiento del contrato. Fin.")
    match, _ = cut(twice, "el oferente habla presentado la garantía de cumplimiento del contrato")
    assert match.span is None and match.ambiguous


def test_level_4_needs_the_minimum_length():
    """REQ-209: una cita de menos de 30 caracteres con una confusión de escaneo no se ubica en
    el nivel 4 (sin el largo mínimo se ubicaría)."""
    text = "Previo. El c0ntrato se firmara. Fin."
    match, _ = cut(text, "el contrato se firmará")
    assert match.span is None
    with override_settings(ASSESSMENT_CITATION_MIN_FUZZY_CHARS=10):
        assert citations.locate_text_level(text, "el contrato se firmará").level == 4


def test_level_4_hyphen_at_the_end_of_a_line_with_a_confusion_and_a_soft_hyphen():
    """REQ-209: el guion de corte de línea y el guion blando se quitan en el nivel 4 aunque haya
    otra confusión de escaneo en la cita."""
    for file_text in ("la garantía de cump1i-\nmiento del contrato presentada por la firma",
                      "la garantía de cump1i\u00admiento del contrato presentada por la firma"):
        match, shown = cut("Previo. " + file_text + ". Fin.",
                           "la garantía de cumplimiento del contrato presentada por la firma")
        assert match.level == 4 and shown == file_text


@pytest.mark.parametrize("quote,file_text", [
    # nivel 1: la cita arranca o termina en medio de una cifra del archivo
    ("500 pesos por cada uno de los renglones cotizados por la firma oferente",
     "la garantía es de 1500 pesos por cada uno de los renglones cotizados por la firma oferente"),
    ("la garantía cotizada por la firma oferente en cada uno de los renglones es de 150",
     "la garantía cotizada por la firma oferente en cada uno de los renglones es de 1500 pesos"),
    ("500 pesos por cada uno de los renglones cotizados por la firma oferente",
     "la garantía es de 1.500 pesos por cada uno de los renglones cotizados por la firma oferente"),
    # nivel 3 (otras mayúsculas) y nivel 4 (una confusión en otra palabra)
    ("500 PESOS POR CADA UNO DE LOS RENGLONES COTIZADOS POR LA FIRMA OFERENTE",
     "la garantía es de 1500 pesos por cada uno de los renglones cotizados por la firma oferente"),
    ("500 pesos por cada uno de los renglones cotizados por la firma oferente",
     "la garantía es de 1500 pesos por cada uno de los renglones c0tizados por la firma oferente"),
])
def test_a_quote_that_cuts_a_number_of_the_file_is_not_placed_at_any_level(quote, file_text):
    """REQ-209: una coincidencia que arranca o termina en medio de una cifra del archivo no vale
    como ubicación en ningún nivel; con otro candidato se sigue con ese."""
    match, _ = cut("Previo. " + file_text + ". Fin.", quote)
    assert match.span is None


def test_the_whole_number_is_placed_and_the_next_candidate_is_used():
    """REQ-209: el número entero se ubica; y si la primera aparición corta una cifra, se sigue
    con la siguiente que no la corta."""
    tail = " pesos por cada uno de los renglones cotizados por la firma oferente"
    match, shown = cut("Previo. La garantía es de 500" + tail + ". Fin.", "500" + tail)
    assert match.level == 1 and shown == "500" + tail
    both = "Previo. Es de 1500" + tail + ". Y también es de 500" + tail + ". Fin."
    match, shown = cut(both, "500" + tail)
    assert match.level == 1 and shown == "500" + tail
    assert match.span[0] == both.rindex("500")


def test_the_fold_memories_do_not_grow_without_limit():
    """REQ-209: las memorias del plegado guardan solo las últimas pocas lecturas."""
    for cache in (citations._fold_cached, citations._normalized_cached,
                  citations._scanned_cached):
        assert cache.cache_info().maxsize == citations.FOLD_CACHE_ENTRIES <= 4
    for number in range(12):
        citations.locate_text_level(f"Texto {number} " + "palabra sintética " * 20,
                                    "otra cita distinta que no esta en el texto del archivo")
    for cache in (citations._fold_cached, citations._normalized_cached,
                  citations._scanned_cached):
        assert cache.cache_info().currsize <= citations.FOLD_CACHE_ENTRIES


def test_level_4_keeps_its_own_minimum_after_the_fold():
    """REQ-209: la cita «cl» repetida 15 veces tiene 30 caracteres normalizados pero 15 al
    plegarse (`cl` pasa a `d`): el nivel 4 se abstiene aunque el archivo tenga 15 «d»; sin el
    mínimo propio del nivel 4 la ubicaría."""
    match, _ = cut("Previo. " + "d" * 15 + ". Fin.", "cl" * 15)
    assert match.span is None and not match.ambiguous


def test_a_doubtful_one_is_tried_as_an_i_and_as_an_l():
    """REQ-209: el `1` de la cita vale como `i` del archivo (no solo como `l`) y se ubica con el
    recorte exacto del archivo; y si las dos lecturas tienen candidato, queda ambigua."""
    quote = "el oferente presentará la garantía de cump1imiento del contrato firmado"
    as_i = "el oferente presentara la garantia de cumpiimiento del contrato firmado"
    as_l = "el oferente presentara la garantia de cumplimiento del contrato firmado"
    match, shown = cut("Previo. " + as_i + ". Fin.", quote)
    assert match.level == 4 and shown == as_i
    match, shown = cut("Previo. " + as_l + ". Fin.", quote)
    assert match.level == 4 and shown == as_l
    match, _ = cut("Previo. " + as_i + ". Otro tema. " + as_l + ". Fin.", quote)
    assert match.span is None and match.ambiguous
