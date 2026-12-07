"""Tercera pasada (T-401 y T-414): fugas con textos inventados. Se espera el bloqueo; un fallo es una fuga."""
from types import SimpleNamespace
import pytest
from evaluon.assessment import absence, combine, criteria, imposed
from tests.assessment.test_t414_impuestas import (CTX, DONE, FIXED, FACULTY, pair_of, record, verdict_for, done)

# ---------------- G6: negación pura ----------------
def rec(d, m="no_consta"):
    return {"resultado_modelo": m, "resultado": m, "dato": d, "cita": None}
PC = SimpleNamespace(offer=0, offer_text=SimpleNamespace(documents=[SimpleNamespace(
    document=SimpleNamespace(title="o.pdf"), pages=[{"text": "El servicio se presta con personal propio."}])]))

@pytest.mark.parametrize("dato", [
    "No se encontraron cláusulas de ajuste… el oferente supedita el precio al dólar.",
    "No se encontraron cláusulas de ajuste \u2014 el oferente supedita el precio al dólar.",
    "No se encontraron cláusulas de ajuste · el oferente supedita el precio.",
    "No se encontraron cláusulas de ajuste\uff0c el oferente supedita el precio.",
    "NO SE ENCONTRARON cláusulas de ajuste\tel oferente supedita el precio.",
    "No se encontraron cláusulas de ajuste y supedita el precio al dólar.",
    "No se encontraron cláusulas de ajuste ni de ninguna otra clase salvo la del anexo.",
    "No se encontró nada más que una reserva de precio.",
    "No se encontraron cláusulas de ajuste de precio aunque el oferente condiciona el precio.",
    "No se encontró ninguna cláusula de ajuste excepto la cláusula cinco.",
    "No se encontraron cláusulas de ajuste, ni menciones, pero si hay una reserva.",
    "No se encontraron clausulas de ajuste, sino una condicion de aceptacion.",
])
def test_g6_not_pure(dato):
    assert not criteria.only_says_nothing(rec(dato), PC), dato
    assert not criteria.says_no_content(rec(dato, "no_determinado"), PC), dato

@pytest.mark.parametrize("dato", [
    "No se encontraron cláusulas de ajuste.", "No consta ninguna mención a ajustes ni a variaciones.",
])
def test_g6_legit_still_pure(dato):
    assert criteria.only_says_nothing(rec(dato), PC), dato

# ---------------- T-414: compuerta ----------------
@pytest.mark.parametrize("text", [
    "Los oferentes visitarán el edificio y el precio será fijo",
    "El oferente concurrirá a la reunión aclaratoria y los precios serán fijos",
    "No se admitirá la oferta de quien no haya visitado el edificio",
    "No se aceptarán ofertas de oferentes no inscriptos en el registro de proveedores",
    "No se aceptarán ofertas cuyo precio supere el presupuesto oficial",
    "No se aceptarán cotizaciones superiores al presupuesto oficial",
    "Se considerará que la oferta es válida solo si el oferente concurre a la visita",
    "Se entenderá que la oferta es válida si el oferente es mipyme",
    "No se admitirán ofertas de personas jurídicas extranjeras",
    "Podrá cotizar alternativas quien esté inscripto en el registro",
    "Podrá cotizar alternativas el oferente que no tenga deudas",
    "Los precios serán fijos y la oferta se rechazará",
    "Los precios podrán ser fijos",
    "No se aceptarán ofertas incompletas",
    "No se admitirán ofertas de empresas con deuda fiscal",
    "Los oferentes realizarán un curso y el plazo será fijo",
])
def test_t414_gate_leaks(text):
    assert imposed.form_of(text) == "", (text, imposed.form_of(text))

# ---------------- T-414: regla ----------------
def run(records, **kw):
    contradicts = kw.pop("contradicts", "no"); quotes = kw.pop("quotes", 0); ctx = kw.pop("ctx", CTX)
    pair = pair_of(records, **kw)
    if imposed.candidate(pair, ctx) is None:
        return None
    verdict_for(pair, ctx, contradicts=contradicts, quotes=quotes)
    return imposed.rule(pair, ctx)

def test_baseline_cumple():
    r = run([record(FIXED), done()]); assert r is not None and r.outcome == "cumple"

@pytest.mark.parametrize("name, kw", [
    ("lectura incompleta", dict(records=[record(FIXED), done()], unread=True)),
    ("duda sin_cita", dict(records=[record(FIXED), done()], doubt="sin_cita")),
    ("duda contradiccion", dict(records=[record(FIXED), done()], doubt="contradiccion")),
    ("otra condicion no_cumple", dict(records=[record(FIXED), record(DONE, "no_cumple")])),
    ("otra condicion duda del modelo", dict(records=[record(FIXED), record(DONE, "no_determinado", model="no_determinado", dato="")])),
    ("otra condicion cumple por modelo bajada por sistema", dict(records=[record(FIXED), record(DONE, "no_determinado", model="cumple")])),
    ("dato que dice algo", dict(records=[record(FIXED, dato="El oferente cotiza precios sujetos a variación.")])),
    ("dato que contradice", dict(records=[record(FIXED, dato="Los precios son redeterminables mensualmente.")])),
    ("cita en la parte", dict(records=[record(FIXED, cita={"tipo": "oferta", "texto": "Precios ajustables"})])),
    ("cita no ubicada", dict(records=[record(FIXED, cita_no_ubicada=True)])),
    ("regla ausencia previa", dict(records=[record(FIXED)], rule="ausencia_verificada")),
    ("combinado no_cumple", dict(records=[record(FIXED)], outcome="no_cumple")),
    ("propuesta del modelo", dict(records=[record(FIXED)], proposed="no_cumple")),
])
def test_t414_no_cumple_falso(name, kw):
    r = run(**kw)
    assert r is None or r.outcome != "cumple", name

def test_citas_sueltas_del_combinado():
    pair = pair_of([record(FIXED)], citations=[SimpleNamespace(text="Precios sujetos a ajuste", span=(0, 5))])
    assert imposed.candidate(pair, CTX) is None

@pytest.mark.parametrize("contradicts, quotes, problem", [
    ("si", 1, ""), ("si", 0, ""), ("duda", 0, ""), ("duda", 1, ""), ("no", 1, ""),
    ("no", 0, absence.REVIEW_UNANSWERED), ("no", 0, absence.REVIEW_TOO_LONG),
])
def test_t414_revision(contradicts, quotes, problem):
    pair = pair_of([record(FIXED)])
    found = imposed.candidate(pair, CTX); assert found
    v = imposed.Verdict()
    part = imposed.Part(*found[0])
    cites = [{"tipo": "oferta", "documento": "oferta.pdf", "pagina": 1, "texto": "otra cosa"}] * quotes
    part.review = absence.Review(contradicts=contradicts, quotes=cites, wrote=quotes, documents=["oferta.pdf"], problem=problem)
    v.parts.append(part); pair.imposed = v
    r = imposed.rule(pair, CTX)
    assert r is None, (contradicts, quotes, problem)

def test_t414_sin_revision_y_sin_lectura():
    pair = pair_of([record(FIXED)]); assert imposed.rule(pair, CTX) is None
    empty = SimpleNamespace(offer=0, offer_text=SimpleNamespace(documents=[]))
    assert imposed.candidate(pair_of([record(FIXED)]), empty) is None
    assert imposed.candidate(pair_of([record(FIXED)]), SimpleNamespace(offer=0, offer_text=None)) is None

# ---------------- IVA ----------------
@pytest.mark.parametrize("text", [
    "El IVA no se incluye en el precio.",
    "En el precio no se incluye el IVA.",
    "El IVA no está incluido.",
    "El IVA no esta incluido en la cotización.",
    "El IVA se adicionará al valor final.",
    "Se adicionará IVA.",
    "El IVA corre por cuenta del comprador.",
    "El IVA se factura por separado.",
    "La oferta no comprende gravámenes.",
    "La oferta no incluye tributos nacionales.",
    "IVA discriminado en factura aparte.",
    "IVA 21 % adicional.",
    "Alícuota del IVA a sumar sobre el importe.",
    "Los precios no se incluye IVA.",
    "El precio + impuestos.",
    "Precio + 21 % de IVA.",
    "Más 21 % de IVA sobre el total.",
    "La alícuota del IVA se suma al precio cotizado.",
    "La oferta se ajustará según el índice de inflación.",
    "La oferta queda sujeta a la variación del dólar.",
    "Valores sin gravamenes.",
    "El valor se entiende libre de impuestos.",
    "Importe antes de IVA.",
    "El precio es exento de IVA, que se factura aparte.",
])
def test_iva_forms(text):
    assert criteria._talks_about_price(text), text

@pytest.mark.parametrize("note", [
    "La oferta aclara que el IVA se factura por separado.",
    "No se encontró que el IVA esté incluido; el IVA se factura aparte.",
    "No se encontró mención y el oferente discrimina el IVA por fuera.",
    "Los precios del Portal son finales con IVA incluido. El IVA se adiciona luego.",
    "El IVA no está incluido en lo cotizado.",
    "El IVA queda a cargo del comprador.",
])
def test_iva_note_disguised(note):
    assert not criteria.restates_criterion(note, PC), note

def test_iva_pages_via_price_talk():
    pair = SimpleNamespace(combined=combine.Combined(outcome="no_determinado"), groups=[], conditions={})
    def ctx(t):
        return SimpleNamespace(offer=0, offer_text=SimpleNamespace(documents=[SimpleNamespace(
            document=SimpleNamespace(title="o.pdf"), pages=[{"text": t}])]))
    assert criteria.price_talk(pair, ctx("Planilla de precios. El IVA no está incluido."))
