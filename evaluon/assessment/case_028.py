"""El caso inventado del corte vertical de la feature 028 (T-398; plan 028, «Corte vertical»).

La carpeta `tests/assessment/data/caso-028/` trae un pliego chico y cuatro ofertas, todo inventado y
público (P4), con el resultado esperado de cada situación escrito antes de correr nada:

- `evaluacion-esperada.yaml`: la lista con la forma del caso chico (matriz con la clase de cada
  requisito, documentos con su huella, y los pares que esa forma sabe expresar). La carga
  `evaluation.build_case`, la misma del caso chico.
- `portal.yaml`: los datos del Portal que ese caso supone (total, forma de garantía y cotización por
  renglón de cada oferta).
- `respuestas.yaml`: las respuestas conocidas con la forma que lee `known_answers`.
- `situaciones.yaml`: la lista esperada de las diecisiete situaciones, con su resultado, su fundamento y el
  documento y la página donde está, y la huella del caso.

Este módulo carga el caso en la base, comprueba la huella y dice si la lista tiene el visto bueno del
Coordinador. No usa el modelo ni la GPU. También juzga, situación por situación, lo que una corrida
observó contra lo esperado (`situation_report`, T-410): lo esperado, lo observado y si pasa.
"""

import hashlib
from decimal import Decimal
from pathlib import Path

import yaml
from django.conf import settings

from evaluon.assessment import evaluation as ev
from evaluon.assessment import models as am
from evaluon.assessment.known_answers import normalize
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
    una; de las situaciones, identificador, requisito, oferente, resultado, otra salida aceptada, regla, clase y motivo.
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
            "id", "requisito", "oferente", "resultado", "tambien", "regla", "clase", "motivo")))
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


# --- El informe por situación (T-410) -----------------------------------------------------------------

# Qué se acepta de cada situación, escrito contra el diseño aprobado (ADR-0087, ADR-0089, T-391):
# - `resultado` es la salida principal; `tambien` lista las otras salidas aceptadas. Cuando la revisión
#   de la ausencia encuentra el texto que contradice (ADR-0089), el punto queda «no determinado» con esa
#   cita a la vista y nunca «no cumple»: por eso S4 y S11 aceptan las dos. Lo que no se acepta nunca es
#   «cumple» ni un «no determinado» sin esa cita.
# - `regla`: el `facts.regla` esperado; `cuenta` es cualquier regla de cuenta (`cuenta_*`); vacía, no
#   se exige regla.
# - `motivo`: el motivo del «no determinado»; la condición que queda «no se sabe» guarda `sin_dato`, o
#   `lectura_incompleta` si esa es la causa.
MOTIVE_ALTERNATIVES = {"sin_dato": ("sin_dato", "lectura_incompleta")}
CONDITION_UNSURE = "condicion_sin_determinar"
LABELS = {"cumple": "Cumple", "no_cumple": "No cumple", "no_determinado": "No determinado",
          "sin_documento": "No se encontró el documento", "no_aplica": "No aplica"}
CLASS_LABELS = {"todos": "Obligatorio para todos", "condicional": "Condicional",
                "posterior": "Posterior a la oferta", "administracion": "De la Administración"}


def expected_text(situation):
    """Lo esperado de una situación, en palabras."""
    if situation.get("clase"):
        return (f"el requisito queda clasificado «{CLASS_LABELS[situation['clase']]}» en la matriz y "
                "no genera puntos por decidir")
    names = [LABELS[situation["resultado"]]] + [LABELS[x] for x in situation.get("tambien") or []]
    text = " o ".join(f"«{n}»" for n in names)
    if situation.get("tambien"):
        text += " con la cita contradictoria a la vista (nunca «Cumple»)"
    if situation.get("regla"):
        text += f"; regla {situation['regla']}"
    if situation.get("motivo"):
        text += f"; motivo {situation['motivo']}"
    return text


def _shows(text, cites):
    """Si alguna cita ubicada es (o contiene) el texto contradictorio del archivo inventado."""
    wanted = normalize(text)
    found = [normalize(c) for c in cites]
    return any(len(c) >= 20 and (c in wanted or wanted in c) for c in found)


def judge(situation, cell, *, question="", condition="", classes=None, located=()):
    """Juzga una situación con la celda observada (`evaluation.observed_cell` más `oferente` y
    `clausula`), la pregunta a la Comisión del punto y la condición del requisito, o con las clases de
    la matriz (`{M-NNN: clase}`) para las situaciones de clase, y las citas ubicadas del punto
    (`located`: `{documento, pagina, texto}` de cada cita de la oferta; el informe imprime las que
    coinciden con el texto de `donde`). Devuelve
    `{id, esperado, observado, pasa, detalle}`. No usa el modelo: solo compara."""
    row = {"id": situation["id"], "requisito": situation["requisito"],
           "oferente": situation.get("oferente") or "", "esperado": expected_text(situation)}
    if situation.get("clase"):
        seen = (classes or {}).get(situation["requisito"])
        row.update(observado=f"clase «{CLASS_LABELS.get(seen, seen)}»",
                   pasa=seen == situation["clase"], detalle="")
        return row
    if cell is None:
        row.update(observado="no hay celda para este punto", pasa=False, detalle="sin celda")
        return row
    got, rule, motive = cell["obtenido"], cell.get("regla") or "", cell.get("motivo") or ""
    cites = cell.get("citas_oferta") or []
    row["observado"] = (f"«{LABELS.get(got, got)}»" + (f"; regla {rule}" if rule else "")
                        + (f"; motivo {motive}" if motive else ""))
    allowed = [situation["resultado"], *(situation.get("tambien") or [])]
    problems = []
    if got == "cumple" and "cumple" not in allowed:
        problems.append("salió «Cumple» y no se acepta")
    elif got not in allowed:
        problems.append("el resultado no es ninguno de los aceptados")
    if got in allowed and situation.get("tambien"):
        contradicting = " ".join(w["texto"] for w in situation["donde"])
        if got == "no_cumple" and not cites:
            problems.append("«No cumple» sin cita de la oferta")
        elif got == "no_cumple" and not _shows(contradicting, cites):
            problems.append("«No cumple» fundado en otra cita, no en la contradictoria")
        if got == "no_determinado" and not _shows(contradicting, cites):
            problems.append("«No determinado» sin la cita contradictoria a la vista")
        row["detalle"] = ("salió «No cumple» (lectura común del requisito)" if got == "no_cumple"
                          else "salió «No determinado» por la revisión de la ausencia (ADR-0089)"
                          if got == "no_determinado" else "")
    elif got == "no_cumple" and situation["resultado"] == "no_cumple" and not cites             and not rule.startswith("cuenta_"):
        problems.append("«No cumple» sin cita de la oferta")
    shown = " ".join(w["texto"] for w in situation["donde"])
    row["citas"] = [f"{c['documento']} p. {c['pagina']}: «{c['texto']}»" for c in located
                    if _shows(shown, [c["texto"]])]
    wanted_rule = situation.get("regla") or ""
    if got in allowed and wanted_rule and not (
            rule.startswith("cuenta_") if wanted_rule == "cuenta" else rule == wanted_rule):
        problems.append(f"la regla no es {wanted_rule}")
    if got == "no_determinado" and situation.get("motivo"):
        if motive not in MOTIVE_ALTERNATIVES.get(situation["motivo"], (situation["motivo"],)):
            problems.append(f"el motivo no es {situation['motivo']}")
    if wanted_rule == CONDITION_UNSURE and got == "no_determinado":
        if not condition or normalize(condition) not in normalize(question):
            problems.append("la pregunta a la Comisión no nombra la condición")
    row.setdefault("detalle", "")
    if problems:
        row["detalle"] = "; ".join(problems)
    row["pasa"] = not problems
    return row


def situation_report(procedure, cells, folder=CASE, question_of=None, cites_of=None):
    """El informe de una corrida por situación: para cada una de las situaciones de `situaciones.yaml`,
    lo esperado, lo observado y si pasa. `cells` son las celdas de la corrida
    (`known_answers.KnownReport.cells`); la pregunta a la Comisión y las clases salen de la base (`question_of(celda)` y `cites_of(celda)` las reemplazan en las pruebas). `cites_of` devuelve
    `{documento, pagina, texto}` por cada cita de la oferta del punto."""
    from evaluon.tenders.services.validation import latest_validated
    version = latest_validated(procedure)
    requirements = {f"M-{r.number:03d}": r for r in version.requirements.all()}
    classes = {key: r.applicability for key, r in requirements.items()}
    rows = []
    for situation in _read(Path(folder) / SITUATIONS)["situaciones"]:
        cell = next((c for c in cells if c.get("oferente") == situation.get("oferente")
                     and c.get("clausula") == situation.get("clausula")), None)
        question, condition = "", ""
        if cell is not None and situation.get("regla") == CONDITION_UNSURE:
            if question_of is not None:
                question = question_of(cell)
            else:
                found = am.Question.objects.filter(
                    procedure=procedure, offer__number=cell["oferta"],
                    requirement__number=cell["fila"]).order_by("-pk").first()
                question = found.text if found else ""
            condition = requirements[situation["requisito"]].depends_on
        located = []
        if cell is not None:
            if cites_of is not None:
                located = cites_of(cell)
            else:
                found = am.Result.objects.filter(
                    offer__number=cell["oferta"], requirement__number=cell["fila"],
                    run__offer__procedure=procedure).order_by("-run__number", "-pk").first()
                if found is not None:
                    located = [{"documento": c.document.file_name, "pagina": c.page, "texto": c.text}
                               for c in found.citations.filter(kind=am.CitationKind.OFERTA)
                               .select_related("document").order_by("order")]
        rows.append(judge(situation, cell, question=question, condition=condition,
                          classes=classes, located=located))
    return rows


def report_lines(rows):
    """Las líneas del informe por situación. Solo valores de la celda, textos fijos y la cita ubicada
    (archivo, página y recorte del documento inventado); nunca explicaciones ni respuestas del modelo."""
    passed = sum(r["pasa"] for r in rows)
    lines = [f"Situaciones del caso: {passed} de {len(rows)} pasan"]
    for r in rows:
        who = f" · oferente {r['oferente']}" if r["oferente"] else ""
        lines.append(f"{r['id']} · {r['requisito']}{who} · {'PASA' if r['pasa'] else 'NO PASA'}")
        lines.append(f"  esperado: {r['esperado']}")
        lines.append(f"  observado: {r['observado']}" + (f" ({r['detalle']})" if r["detalle"] else ""))
        lines += [f"  cita ubicada: {c}" for c in r.get("citas") or []]
    return lines
