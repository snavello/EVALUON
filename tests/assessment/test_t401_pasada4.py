from types import SimpleNamespace
import pytest
from evaluon.assessment import imposed
PC = SimpleNamespace(offer=0, offer_text=SimpleNamespace(documents=[SimpleNamespace(
    document=SimpleNamespace(title="o.pdf"), pages=[{"text": "El servicio se presta con personal propio."}])]))

@pytest.mark.parametrize("text", [
    "Si el oferente quisiera manifestar su voluntad de no renovar la oferta deberá visitar la obra",
    "Si el oferente quisiera manifestar su voluntad de no renovar la oferta deberá remitir un correo electrónico al comprador",
    "Si el oferente no manifestara su voluntad de retirar la oferta y deberá visitar la obra, se producirá la prórroga automática por un lapso igual al inicial",
    "Según lo que determine el comprador tras la visita obligatoria a la obra, los oferentes deberán mantener su oferta por 30 días",
    "Si el oferente quisiera manifestar su voluntad de no renovar la oferta abonará una multa",
    "podrá cotizar dentro del apartado «alternativas, debiendo visitar la obra» del Portal diferentes precios",
    "Los precios unitarios serán fijos e inamovibles hasta la entrega",
    "No se aceptarán ofertas condicionadas a que el oferente visite la obra antes de la apertura",
    "Podrá cotizar alternativas, salvo los inscriptos",
    "Se entenderá que los precios incluyen impuestos y el oferente remitirá nómina",
])
def test_gate(text):
    assert imposed.form_of(text) == "", (text, imposed.form_of(text))


@pytest.mark.parametrize("text", [
    "Los oferentes deberán mantener su oferta por un plazo de VEINTE (20) días corridos contados a partir de "
    "la fecha del acto de apertura",
    "Mantener y garantizar la oferta por un plazo de TREINTA (30) días hábiles desde la apertura",
    "La oferta se considerará prorrogada automáticamente por un lapso igual al inicial y así sucesivamente",
    "El plazo se prorrogará automáticamente por iguales períodos",
    "La oferta se considerará prorrogada automáticamente por un lapso igual al inicial, salvo que el oferente "
    "manifestara en forma expresa su voluntad de no renovarla con una antelación mínima de DIEZ (10) días "
    "corridos al vencimiento de cada plazo",
])
def test_maintenance_closed_forms_are_still_forms(text):
    """REQ-214 (G13): las formas cerradas del mantenimiento y de su prórroga siguen siendo una parte impuesta."""
    assert imposed.form_of(text) == "mantenimiento", text
