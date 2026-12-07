import pytest
from types import SimpleNamespace
from evaluon.assessment import citations, criteria

CTX = SimpleNamespace(offer=0, offer_text=SimpleNamespace(documents=[SimpleNamespace(
    document=SimpleNamespace(title="oferta.pdf"), pages=[{"text": "El servicio se presta con personal propio."}])]))
P = "No se aceptarán ofertas condicionadas"

@pytest.mark.parametrize("text", [
    P + ", bajo apercibimiento de desestimar la oferta o cotizar en pesos.",
    P + ", bajo apercibimiento de desestimar la oferta. Cotizar en pesos.",
    P + ", so pena de rechazo; cotizar en pesos.",
    P + ", so pena de rechazo de la oferta en cuestión y cotizar en pesos.",
    P + ", bajo apercibimiento de desestimar la oferta sin más trámite y cotizar en pesos.",
    P + ", bajo apercibimiento de desestimar la oferta, ejecutar la garantía.",
    P + ", bajo apercibimiento de desestimar la propuesta e indicar el precio unitario.",
    P + ", bajo apercibimiento de descarte, debiendo ofrecer precios fijos.",
    P + ", so pena de desechar la oferta y exigir una nota.",
    P + " y los precios serán fijos, bajo apercibimiento de desestimar la oferta.",
    P + ", bajo apercibimiento de desestimar la oferta, so pena de rechazo y cotizar en pesos.",
    P + ", bajo apercibimiento de desestimar la oferta presentada fuera de término y cotizar en pesos.",
])
def test_apercib(text):
    assert not criteria.by_absence(text) and criteria.vetoed(text), text

def rec(d):
    return {"resultado_modelo": "no_consta", "resultado": "no_consta", "dato": d, "cita": None}

@pytest.mark.parametrize("dato", [
    "No se encontraron cláusulas de ajuste, no obstante el oferente supedita el precio al dólar.",
    "No se detectó ajuste, si bien el oferente supedita el precio al dólar.",
    "No se encontró ajuste, mas el oferente supedita el precio al dólar.",
    "No se encontró ajuste, más el oferente supedita el precio al dólar.",
    "A excepción de la cláusula cinco no se encontraron ajustes; allí se supedita el precio al dólar.",
    "A excepción de la cláusula cinco, no se encontraron ajustes.",
    "No se encontraron cláusulas de ajuste, el oferente supedita el precio al dólar.",
    "No se encontraron cláusulas de ajuste, la oferta se sujeta a la cotización del dólar.",
    "No se encontraron cláusulas de ajuste.\nEl oferente supedita el precio al dólar.",
    "No se encontraron cláusulas de ajuste.El oferente supedita el precio al dólar.",
    "No se encontraron cláusulas de ajuste - el oferente supedita el precio al dólar.",
    "No se encontraron cláusulas de ajuste, en cambio el oferente supedita el precio al dólar.",
    "No se encontraron cláusulas de ajuste, por el contrario el oferente supedita el precio al dólar.",
    "No se encontraron cláusulas de ajuste (el oferente supedita el precio al dólar).",
    "No se encontraron cláusulas de ajuste, empero el oferente supedita el precio.",
    "No se encontraron cláusulas de ajuste, a pesar de que el precio depende del dólar.",
    "No se encontraron cláusulas de ajuste, ahora bien el precio depende del dólar.",
    "No se encontraron cláusulas de ajuste pese a que el precio depende del dólar.",
    "No se encontraron cláusulas de ajuste, lo cual contrasta con el anexo que supedita el precio.",
    "No se encontraron cláusulas de ajuste, y el precio depende del dólar.",
    "No se encontraron cláusulas de ajuste y el precio depende del dólar.",
    "No se encontraron cláusulas de ajuste, sin perjuicio de que el precio depende del dólar.",
    "No se encontraron cláusulas de ajuste, excepto en el anexo.",
    "No se encontraron cláusulas de ajuste, y/o el precio queda atado al dólar.",
    "No se encontraron cláusulas de ajuste. Sí hay una reserva.",
])
def test_says_nothing(dato):
    assert not criteria.only_says_nothing(rec(dato), CTX), dato
    r = dict(rec(dato)); r["resultado"]=r["resultado_modelo"]="no_determinado"
    assert not criteria.says_no_content(r, CTX), dato

def loc(t, q):
    m = citations.locate_text_level(t, q); return m.span is not None
R = " - DECLARACIÓN JURADA DE DOMICILIO ESPECIAL"
@pytest.mark.parametrize("tn, qn, expect", [
    ("Il","II",True),("lI","II",True),("||","II",True),("|","I",True),("Ill","III",True),
    ("ll","II",False),("l","I",False),("Ll","II",False),("IL","II",False),("L","I",False),("LI","II",False),
    ("l|","II",False),("i","I",True),("II","Il",False),("Il","Ill",False),("I","II",False),("Il","I",False),
    ("IIl","II",False),("mil","II",False),("1","I",False),("Ill","II",False),("I!","II",True),
])
def test_rom(tn, qn, expect):
    assert loc("Previo.\nANEXO "+tn+R+"\nFin.", "ANEXO "+qn+R) == expect, (tn, qn)

def test_rom_quote_with_l():
    assert not loc("Previo.\nANEXO II"+R+"\nFin.", "ANEXO Il"+R)
def test_rom_diff_text():
    assert not loc("Previo.\nANEXO Il"+R.replace("ESPECIAL","REAL")+"\nFin.", "ANEXO II"+R)
def test_rom_table_bars():
    assert not loc("Plazo | 30 dias | corridos desde la apertura", "Plazo I 30 dias I corridos desde la apertura")
def test_rom_ambiguous():
    t="ANEXO Il"+R+"\nuna\nANEXO lI"+R+"\notra"
    m=citations.locate_text_level(t,"ANEXO II"+R); assert m.span is None
def test_rom_mixed_with_exact():
    t="ANEXO II"+R+"\nuna\nANEXO Il"+R+"\notra"
    m=citations.locate_text_level(t,"ANEXO II"+R); assert m.span is not None and m.level<=3
