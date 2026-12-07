"""T-401 (REQ-209): el número romano que el reconocimiento de un escaneo lee mal se ubica (la `I` sale
como `l` o como una barra suelta). Textos inventados (P4); lo guardado es el recorte del archivo."""

import pytest

from evaluon.assessment import citations

HEADER = "ANEXO IV - DECLARACIÓN JURADA DE DOMICILIO ESPECIAL"


def cut(text, quote):
    match = citations.locate_text_level(text, quote)
    return match, (text[match.span[0]:match.span[1]] if match.span else None)


@pytest.mark.parametrize("scanned", [
    "Previo.\nANEXO Il - DECLARACIÓN JURADA DE DOMICILIO ESPECIAL\nEl que suscribe declara.",
    "Previo.\nANEXO lI - DECLARACIÓN JURADA DE DOMICILIO ESPECIAL\nEl que suscribe declara.",
    "Previo.\nANEXO || - DECLARACIÓN JURADA DE DOMICILIO ESPECIAL\nEl que suscribe declara.",
])
def test_a_roman_numeral_misread_by_the_scan_is_located(scanned):
    """REQ-209: «ANEXO II» se ubica en «ANEXO Il», «ANEXO lI» y «ANEXO ||»; se guarda el recorte del
    archivo, no lo que escribió el modelo."""
    match, shown = cut(scanned, "ANEXO II - DECLARACIÓN JURADA DE DOMICILIO ESPECIAL")
    assert match.level == 4 and not match.ambiguous
    assert shown == scanned[len("Previo.\n"):-len("\nEl que suscribe declara.")]


def test_a_lone_bar_read_for_the_numeral_one_is_located():
    """REQ-209: «ANEXO I DECLARACIÓN …» se ubica en «ANEXO | DECLARACIÓN …» (la barra suelta es la `I`)."""
    text = "Previo.\nANEXO |\nDECLARACIÓN JURADA DE INTERESES - NORMA\nTipo de declarante."
    match, shown = cut(text, "ANEXO I DECLARACIÓN JURADA DE INTERESES - NORMA")
    assert match.level == 4 and shown.startswith("ANEXO |") and shown.endswith("NORMA")


def test_different_roman_numerals_are_never_equated():
    """REQ-209 (P1): «ANEXO I» no se ubica en «ANEXO II» ni al revés; el largo del número cuenta."""
    one = "Previo.\nANEXO I - DECLARACIÓN JURADA DE DOMICILIO ESPECIAL\nFin."
    two = "Previo.\nANEXO Il - DECLARACIÓN JURADA DE DOMICILIO ESPECIAL\nFin."
    assert cut(one, "ANEXO II - DECLARACIÓN JURADA DE DOMICILIO ESPECIAL")[0].span is None
    assert cut(two, "ANEXO I - DECLARACIÓN JURADA DE DOMICILIO ESPECIAL")[0].span is None
    assert cut(HEADER, "ANEXO V - DECLARACIÓN JURADA DE DOMICILIO ESPECIAL")[0].span is None


def test_a_numeral_that_matches_two_places_is_ambiguous_and_not_located():
    """REQ-209: si el mismo encabezado con número leído de escaneo está dos veces, no se ubica."""
    text = ("ANEXO Il - DECLARACIÓN JURADA DE DOMICILIO ESPECIAL\nuna\n"
            "ANEXO || - DECLARACIÓN JURADA DE DOMICILIO ESPECIAL\notra")
    match, _ = cut(text, "ANEXO II - DECLARACIÓN JURADA DE DOMICILIO ESPECIAL")
    assert match.span is None and match.ambiguous


def test_ordinary_words_with_an_l_or_an_i_are_not_touched():
    """REQ-209: «había» y «habla» siguen siendo palabras distintas (la lista cerrada no cambia)."""
    match, _ = cut("el oferente habla presentado la garantía de cumplimiento del contrato",
                   "el oferente había presentado la garantía de cumplimiento del contrato")
    assert match.span is None
