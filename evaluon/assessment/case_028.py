"""El caso inventado del corte vertical de la feature 028 (T-398; plan 028, «Corte vertical»).

La carpeta `tests/assessment/data/caso-028/` trae un pliego chico y cuatro ofertas, todo inventado y
público (P4), con el resultado esperado de cada situación escrito antes de correr nada:

- `evaluacion-esperada.yaml`: la lista con la forma del caso chico (matriz con la clase de cada
  requisito, documentos con su huella, y los pares que esa forma sabe expresar). La carga
  `evaluation.build_case`, la misma del caso chico.
- `portal.yaml`: los datos del Portal que ese caso supone (total, forma de garantía y cotización por
  renglón de cada oferta).
- `respuestas.yaml`: las respuestas conocidas con la forma que lee `known_answers`.
- `situaciones.yaml`: la lista esperada de las once situaciones, con su resultado, su fundamento y el
  documento y la página donde está, y la huella del caso.

Este módulo carga el caso en la base, comprueba la huella y dice si la lista tiene el visto bueno del
Coordinador. No usa el modelo ni la GPU.
"""

import hashlib
from decimal import Decimal
from pathlib import Path

import yaml
from django.conf import settings

from evaluon.assessment import evaluation as ev
from evaluon.portal import models as pm

CASE = Path(settings.BASE_DIR) / "tests" / "assessment" / "data" / "caso-028"
EXPECTED = "evaluacion-esperada.yaml"
PORTAL = "portal.yaml"
ANSWERS = "respuestas.yaml"
SITUATIONS = "situaciones.yaml"


def _read(path):
    try:
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError, UnicodeDecodeError) as error:
        raise ev.ExpectedError(f"no se puede leer {Path(path).name} ({error.__class__.__name__})")
    if not isinstance(data, dict):
        raise ev.ExpectedError(f"{Path(path).name} no tiene la forma esperada")
    return data


def fingerprint(folder=CASE):
    """La huella del caso: todo lo que el caso espera. De la lista esperada, la huella de cada documento,
    la clase y la condición de cada requisito de la matriz (con su cita) y el resultado de cada par; de
    las respuestas conocidas, el total de cada oferente y oferente, cláusula, ancla y resultado de cada
    una; de las situaciones, identificador, requisito, oferente, resultado, regla, clase y motivo.
    Cambia si cambia cualquiera de esas cosas."""
    folder = Path(folder)
    expected = _read(folder / EXPECTED)
    lines = []
    for requirement in (expected.get("matriz") or {}).get("requisitos") or []:
        lines.append("requisito|" + "|".join(str(requirement.get(k, "")) for k in (
            "id", "clase", "base", "aplicabilidad", "depende_de", "cita")))
    for offer in expected.get("ofertas") or []:
        for document in offer.get("documentos") or []:
            lines.append(f"documento|{document['archivo']}|{document['sha256']}")
        for pair in offer.get("requisitos") or []:
            lines.append("par|" + "|".join(str(pair.get(k, "")) for k in (
                "requisito", "resultado", "motivo")) + f"|{offer['oferente']}")
    answers = _read(folder / ANSWERS)
    for bidder in answers.get("oferentes") or []:
        lines.append(f"total|{bidder['id']}|{bidder['total_ofertado']}")
    for answer in answers.get("respuestas") or []:
        lines.append("respuesta|" + "|".join(str(answer[k]) for k in (
            "oferente", "clausula", "ancla", "resultado")))
    for situation in (_read(folder / SITUATIONS).get("situaciones") or []):
        lines.append("situacion|" + "|".join(str(situation.get(k, "")) for k in (
            "id", "requisito", "oferente", "resultado", "regla", "clase", "motivo")))
    return hashlib.sha256("\n".join(sorted(lines)).encode("utf-8")).hexdigest()


def declared_fingerprint(folder=CASE):
    return str(_read(Path(folder) / SITUATIONS).get("huella") or "")


def approval(folder=CASE):
    """El visto bueno del Coordinador escrito en `situaciones.yaml` (vacío si falta o es «pendiente»:
    un visto bueno pendiente no es un visto bueno)."""
    text = str(_read(Path(folder) / SITUATIONS).get("visto_bueno") or "").strip()
    return "" if text.lower().startswith("pendiente") else text


def load_portal(user, procedure, offers, folder=CASE):
    """Los datos del Portal del caso (`portal.yaml`) en la base; idempotente. Un dato por oferta: el
    total y el CUIT, la forma de la garantía (sin su monto, que está en la póliza) y la cotización
    de cada renglón."""
    if pm.PortalLink.objects.filter(procedure=procedure).exists():
        return False
    data = _read(Path(folder) / PORTAL)
    link = pm.PortalLink.objects.create(url="https://portal.invalid/proceso", procedure=procedure,
                                        created_by=user)
    page = pm.PortalPage.objects.create(link=link, exploration=1, kind="cuadro",
                                        url="https://portal.invalid/cuadro", sha256="a" * 64,
                                        content=b"caso-028")
    proposal = pm.PortalProposal.objects.create(link=link, exploration=1, origin="importacion")
    item = pm.PortalItem.objects.create(proposal=proposal, kind="oferta", key="caso-028",
                                        payload={}, content_sha256="b" * 64, page=page)
    lines = {}
    for entry in data.get("renglones") or []:
        lines[entry["numero"]] = pm.PortalLine.objects.create(
            procedure=procedure, number=entry["numero"], description=entry["descripcion"],
            quantity=Decimal(str(entry["cantidad"])), unit=entry.get("unidad") or "", item=item)
    for entry in data.get("ofertas") or []:
        offer = offers[entry["oferente"]]
        offer_data = pm.PortalOfferData.objects.create(
            offer=offer, cuit=entry["cuit"], total=Decimal(str(entry["total"])), item=item)
        for guarantee in entry.get("garantias") or []:
            pm.PortalGuarantee.objects.create(
                offer_data=offer_data, guarantee_type=guarantee.get("tipo") or "",
                guarantee_form=guarantee.get("forma") or "", amount=None, item=item)
        for number, price in (entry.get("cotizaciones") or {}).items():
            pm.PortalQuote.objects.create(
                offer=offer, line=lines[number], price=Decimal(str(price)),
                quantity=lines[number].quantity)
    return True


def build(user, folder=CASE):
    """Arma el caso en la base (procedimiento, pliego leído, matriz validada con la clase de cada
    requisito, ofertas leídas y Portal; lo que ya existe no se vuelve a crear) y devuelve
    `(lista esperada, procedimiento, {oferente: oferta})`. No usa el modelo."""
    expected = ev.load_expected(Path(folder) / EXPECTED, require_approval=False)
    procedure, offers = ev.build_case(user, expected, folder=folder)
    load_portal(user, procedure, offers, folder)
    return expected, procedure, offers


def check(folder=CASE):
    """Comprueba la huella declarada contra la del contenido. Devuelve `(ok, líneas)`."""
    declared, computed = declared_fingerprint(folder), fingerprint(folder)
    if declared != computed:
        return False, [f"FALLA: la huella del caso ({declared[:12] or 'sin huella'}) no es la del "
                       f"contenido ({computed[:12]})"]
    return True, [f"Huella del caso {computed[:12]}: coincide"]
