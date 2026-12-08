"""La forma del caso inventado del corte vertical de la 028 (T-398; plan 028, «Corte vertical»;
criterio 7 de la spec; REQ-205 a REQ-212). Comprueba el caso, no al sistema: que se carga, que cada una
de las ocho situaciones está con su resultado esperado escrito, que la huella coincide, que lo que cada
situación supone se puede ver en los documentos y que ni la carga ni la verificación usan el modelo.
Todo es inventado (P4). Correr el caso contra el modelo es la T-399."""

import difflib
import hashlib
import shutil
import re
from decimal import Decimal
from io import StringIO
from pathlib import Path

import pypdfium2 as pdfium
import pytest
import yaml
from django.core.management import call_command
from django.core.management.base import CommandError

from evaluon.accounts import permissions
from evaluon.assessment import case_028
from evaluon.assessment import evaluation as ev
from evaluon.assessment import known_answers as ka
from evaluon.assessment import models as am
from evaluon.tenders import models as m
from evaluon.tenders.services.validation import latest_validated
from tests.assessment.test_generalidad_evaluacion import HASHES, shingles
from tests.test_instrucciones_sin_casos import corpus_shingles

CASE = case_028.CASE
SITUATIONS = yaml.safe_load((CASE / case_028.SITUATIONS).read_text(encoding="utf-8"))
LIST = yaml.safe_load((CASE / case_028.EXPECTED).read_text(encoding="utf-8"))
ANSWERS = yaml.safe_load((CASE / case_028.ANSWERS).read_text(encoding="utf-8"))
PORTAL = yaml.safe_load((CASE / case_028.PORTAL).read_text(encoding="utf-8"))
README = (CASE / "README.md").read_text(encoding="utf-8")
BY_ID = {s["id"]: s for s in SITUATIONS["situaciones"]}
VOCABULARY = {"cumple", "no_cumple", "no_aplica", "no_determinado"}


def pdf_text(name):
    pdf = pdfium.PdfDocument(str(CASE / name))
    try:
        return "\n".join(page.get_textpage().get_text_range() for page in pdf)
    finally:
        pdf.close()


def all_pdfs():
    return sorted(CASE.rglob("*.pdf"))


# --- Lo que el caso trae, sin base de datos ---------------------------------------------------------


def test_the_case_folder_has_what_the_task_asks():
    """REQ-212: la carpeta trae el pliego, las ofertas, las respuestas conocidas con la forma de
    `known_answers`, la lista esperada, las situaciones y el README."""
    for name in ("pliego.pdf", "evaluacion-esperada.yaml", "respuestas.yaml", "situaciones.yaml",
                 "portal.yaml", "README.md", "generar.py"):
        assert (CASE / name).is_file(), name
    assert len(list((CASE / "ofertas").glob("oferente-*"))) == 4
    known = ka.load(CASE / "respuestas.yaml")
    assert len(known.answers) == 30 and set(known.totals) == {"A", "B", "C", "D"}
    assert {a.result_name for a in known.answers} == {"cumple", "no_cumple", "no_aplica"}


def test_the_case_is_small():
    """REQ-212: del orden de 10 a 15 requisitos y 2 o 3 ofertas cortas."""
    assert len(LIST["matriz"]["requisitos"]) == 11 and len(LIST["ofertas"]) == 4
    assert all(len(pdfium.PdfDocument(str(p))) <= 2 for p in all_pdfs())


def test_the_eleven_situations_are_there_each_with_its_expected_result_written():
    """REQ-205, REQ-206, REQ-207, REQ-208, REQ-209, REQ-210: las ocho situaciones del criterio 7 y las
    tres de la verificación (la condición que no se puede saber, el plazo en días y la contradicción sin
    las palabras del pliego) están, cada una con su requisito, su cláusula, su fundamento y el documento y la página que la
    determinan, y con su resultado esperado (o su clase, la octava)."""
    assert {s["situacion"] for s in BY_ID.values()} == set(range(1, 12))
    assert len(BY_ID) == 17
    requirements = {r["id"] for r in LIST["matriz"]["requisitos"]}
    for ident, situation in BY_ID.items():
        for key in ("nombre", "req", "requisito", "clausula", "fundamento", "donde"):
            assert situation.get(key), (ident, key)
        assert situation["requisito"] in requirements, ident
        assert situation["donde"] and all(w["documento"] and w["pagina"] and w["texto"]
                                          for w in situation["donde"]), ident
        if situation["situacion"] != 8:
            assert situation["resultado"] in VOCABULARY and situation["oferente"], ident
        else:
            assert situation["clase"] in ("posterior", "administracion"), ident
    # Cada situación está explicada en el README.
    for ident in BY_ID:
        assert re.search(rf"\b{ident}\b", README), ident


def test_each_situation_agrees_with_the_known_answers_and_with_the_list():
    """REQ-212: lo que dice cada situación es lo que dicen `respuestas.yaml` (resultado por oferente y
    cláusula) y `evaluacion-esperada.yaml` (la clase de cada requisito y el «no determinado» con su
    motivo, y la página ilegible de la póliza de C)."""
    answers = {(a["oferente"], a["clausula"]): a["resultado"] for a in ANSWERS["respuestas"]}
    names = {b["id"]: b["nombre"] for b in ANSWERS["oferentes"]}
    classes = {r["id"]: r.get("aplicabilidad") for r in LIST["matriz"]["requisitos"]}
    for ident, situation in BY_ID.items():
        if situation["situacion"] == 8:
            assert classes[situation["requisito"]] == situation["clase"], ident
            continue
        if situation["resultado"] == "no_determinado":
            offer = next(o for o in LIST["ofertas"] if o["oferente"] == names[situation["oferente"]])
            pair = next(p for p in offer["requisitos"] if p["requisito"] == situation["requisito"])
            assert pair["resultado"] == "no_determinado" and pair.get("pregunta") == "si", ident
            if situation["motivo"] == "no_se_pudo_leer":
                assert pair["motivo"] == "no_se_pudo_leer" and pair["ilegible"]["pagina"] == 2, ident
            assert (situation["oferente"], situation["clausula"]) not in answers, ident
            continue
        assert answers[(situation["oferente"], situation["clausula"])] == situation["resultado"],             ident


def test_the_four_situations_aligned_by_t410_are_written_as_the_rules_give_them():
    """REQ-212 (T-410): S9 espera la regla `condicion_sin_determinar` y un motivo que el código guarda
    (`sin_dato`); S10a y S10b no esperan regla de cuenta (los plazos en días están apagados); S4 y S11
    aceptan dos salidas, `no_cumple` y `no_determinado`, y nunca `cumple`; el visto bueno vuelve a
    quedar para el Coordinador y el historial dice qué cambió."""
    assert BY_ID["S9"]["regla"] == "condicion_sin_determinar" and BY_ID["S9"]["motivo"] == "sin_dato"
    assert BY_ID["S9"]["resultado"] == "no_determinado"
    assert BY_ID["S10a"]["regla"] == "" and BY_ID["S10b"]["regla"] == ""
    assert BY_ID["S10a"]["resultado"] == "cumple" and BY_ID["S10b"]["resultado"] == "no_cumple"
    for ident in ("S4", "S11"):
        assert BY_ID[ident]["resultado"] == "no_cumple"
        assert BY_ID[ident]["tambien"] == ["no_determinado"], ident
    assert not any("tambien" in s for i, s in BY_ID.items() if i not in ("S4", "S11"))
    assert "cuenta" not in [s["regla"] for i, s in BY_ID.items() if i.startswith("S10")]
    raw = (CASE / case_028.SITUATIONS).read_text(encoding="utf-8")
    assert "Historial" in raw and "2026-12-06" in raw and "T-410" in raw
    assert "condicion_no_consta" not in " ".join(str(s.get("motivo", "")) for s in BY_ID.values())


# --- El informe por situación (T-410) ------------------------------------------------------------------


def cell(situation, obtenido, *, regla="", motivo="", cites=None):
    """Una celda simulada de una corrida (`evaluation.observed_cell` más oferente y cláusula)."""
    return {"oferta": 1, "fila": 1, "obtenido": obtenido, "regla": regla, "motivo": motivo,
            "citas_oferta": [w["texto"] for w in situation["donde"]] if cites is None else cites,
            "oferente": situation["oferente"], "clausula": situation["clausula"],
            "explicacion": "texto del modelo que el informe no muestra"}


@pytest.mark.parametrize("ident", ["S4", "S11"])
def test_a_contradicted_prohibition_accepts_two_outputs_and_never_cumple(ident):
    """REQ-207 (ADR-0089): la oferta que contradice la prohibición sale «no cumple» con la cita, o «no
    determinado» con la cita contradictoria a la vista (si la encontró la revisión de la ausencia). Nunca
    «cumple», por ausencia o no, ni «no determinado» sin esa cita; el informe dice cuál salió."""
    situation = BY_ID[ident]
    no_cumple = case_028.judge(situation, cell(situation, "no_cumple"))
    assert no_cumple["pasa"] and "No cumple" in no_cumple["detalle"]
    open_ = case_028.judge(situation, cell(situation, "no_determinado"))
    assert open_["pasa"] and "revisión de la ausencia" in open_["detalle"]
    for bad in (cell(situation, "cumple"), cell(situation, "cumple", regla="cumple_por_ausencia", cites=[]),
                cell(situation, "no_determinado", cites=[]),
                cell(situation, "no_determinado", cites=["Un texto que no es el que contradice."]),
                cell(situation, "no_cumple", cites=[]), cell(situation, "sin_documento"),
                # H1: «no cumple» fundado en otra cita, no en la contradictoria
                cell(situation, "no_cumple", cites=["Forma de pago: a treinta días de la conformidad."])):
        verdict = case_028.judge(situation, bad)
        assert not verdict["pasa"], (ident, bad["obtenido"], verdict["detalle"])


def test_the_condition_that_cannot_be_known_is_recognised_by_its_rule_and_its_question():
    """REQ-205: S9 se reconoce por `facts.regla == condicion_sin_determinar` y porque la pregunta a la
    Comisión nombra la condición, con el motivo `sin_dato` o `lectura_incompleta`; no por un motivo
    nuevo. «No aplica», «cumple» o una pregunta que no nombra la condición no pasan."""
    situation = BY_ID["S9"]
    condition = "Si el oferente subcontrata parte de la prestación"
    question = f"¿La oferta cumple la condición «{condition}»?"
    good = cell(situation, "no_determinado", regla="condicion_sin_determinar", motivo="sin_dato",
                cites=[])
    assert case_028.judge(situation, good, question=question, condition=condition)["pasa"]
    other = cell(situation, "no_determinado", regla="condicion_sin_determinar",
                 motivo="lectura_incompleta", cites=[])
    assert case_028.judge(situation, other, question=question.upper(), condition=condition)["pasa"]
    for bad, ask in (
            (cell(situation, "no_determinado", regla="condicion_sin_determinar", motivo="sin_dato"),
             "¿La oferta subcontrata?"),
            (cell(situation, "no_determinado", motivo="sin_dato"), question),
            (cell(situation, "no_determinado", regla="condicion_sin_determinar", motivo="externo"),
             question),
            (cell(situation, "no_aplica", regla="condicion_no_se_da"), question),
            (cell(situation, "cumple"), question)):
        assert not case_028.judge(situation, bad, question=ask, condition=condition)["pasa"]


def test_the_deadline_situations_expect_no_count_rule():
    """REQ-210 (T-391): los plazos en días están apagados; S10a y S10b esperan el resultado por la
    lectura común, sin exigir regla de cuenta: una celda sin regla pasa y una con el resultado
    contrario no."""
    for ident, result, opposite in (("S10a", "cumple", "no_cumple"), ("S10b", "no_cumple", "cumple")):
        situation = BY_ID[ident]
        assert case_028.judge(situation, cell(situation, result))["pasa"]
        assert not case_028.judge(situation, cell(situation, opposite))["pasa"]


def test_the_garantee_count_and_the_unread_page_keep_their_rules():
    """REQ-208, REQ-210: la cuenta de la garantía espera una regla `cuenta_*`; la garantía con la página
    ilegible espera el motivo «no se pudo leer»."""
    s7a = BY_ID["S7a"]
    assert case_028.judge(s7a, cell(s7a, "cumple", regla="cuenta_garantia_porcentaje"))["pasa"]
    assert not case_028.judge(s7a, cell(s7a, "cumple"))["pasa"]
    s5b = BY_ID["S5b"]
    assert case_028.judge(s5b, cell(s5b, "no_determinado", motivo="no_se_pudo_leer", cites=[]))["pasa"]
    assert not case_028.judge(s5b, cell(s5b, "no_determinado", motivo="sin_dato", cites=[]))["pasa"]
    assert not case_028.judge(s5b, cell(s5b, "sin_documento", cites=[]))["pasa"]


def passing_cell(situation):
    """La celda con que la situación pasa por la primera salida (la principal)."""
    rules = {"cuenta": "cuenta_garantia_porcentaje"}
    result = situation["resultado"]
    return cell(situation, result,
                regla=rules.get(situation["regla"], situation["regla"]),
                motivo=situation.get("motivo") or "",
                cites=[] if result in ("no_aplica", "no_determinado") or
                situation["regla"] == "cumple_por_ausencia" else None)


@pytest.mark.django_db
def test_the_report_by_situation_says_expected_observed_and_whether_it_passes(
        evaluator_user, no_model):
    """REQ-212: con resultados simulados, el informe cubre las diecisiete situaciones, dice lo esperado,
    lo observado y si pasa, no muestra texto del modelo ni de las ofertas, y marca la que falla (S4 con
    «cumple») sin tocar las demás; las situaciones de clase salen de la matriz de la base."""
    _, procedure, _ = case_028.build(evaluator_user)
    situations = [s for s in BY_ID.values()]
    cells = [passing_cell(s) for s in situations if not s.get("clase")]
    asked = []

    def question_of(c):
        asked.append(c["oferente"])
        return "¿La oferta cumple la condición «Si el oferente subcontrata parte de la prestación»?"

    def cites_of(c):
        situation = next(x for x in situations if x.get("oferente") == c["oferente"]
                         and x.get("clausula") == c["clausula"])
        return [{"documento": w["documento"], "pagina": w["pagina"], "texto": w["texto"]}
                for w in situation["donde"]] if c["citas_oferta"] else []

    rows = case_028.situation_report(procedure, cells, question_of=question_of, cites_of=cites_of)
    assert [r["id"] for r in rows] == list(BY_ID) and len(rows) == 17
    assert all(r["pasa"] for r in rows), [(r["id"], r["detalle"]) for r in rows if not r["pasa"]]
    assert asked == ["D"]
    assert {r["id"] for r in rows if "clase" in r["observado"]} == {"S8a", "S8b"}
    lines = case_028.report_lines(rows)
    assert lines[0] == "Situaciones del caso: 17 de 17 pasan"
    text = "\n".join(lines)
    assert "esperado:" in text and "observado:" in text and "PASA" in text
    assert "texto del modelo" not in text
    # H3: la cita ubicada (archivo, página y recorte) de S4, debajo de «observado»
    s4 = lines.index(next(x for x in lines if x.startswith("S4 ")))
    assert lines[s4 + 3] == (
        "  cita ubicada: ofertas/oferente-b/oferta-propuesta.pdf p. 2: «Los precios cotizados se "
        "actualizarán cada mes según la variación del índice de precios mayoristas.»")
    assert "cita ubicada" not in lines[s4 + 4] and lines[s4 + 4].startswith("S5a")
    broken = [c if c["clausula"] != "sec-ii/5.2" or c["oferente"] != "B"
              else {**c, "obtenido": "cumple"} for c in cells]
    rows = case_028.situation_report(procedure, broken, question_of=question_of, cites_of=cites_of)
    assert [r["id"] for r in rows if not r["pasa"]] == ["S4"]
    assert case_028.report_lines(rows)[0] == "Situaciones del caso: 16 de 17 pasan"
    assert not no_model.calls


def test_a_clear_no_cumple_with_its_citation_is_there():
    """REQ-207, REQ-210: al menos un «no cumple» claro, con su cita en la lista esperada (las
    respuestas reales con que se mide hoy no traen ninguno)."""
    pairs = [(o["oferente"], p) for o in LIST["ofertas"] for p in o["requisitos"]
             if p["resultado"] == "no_cumple"]
    assert len(pairs) >= 2 and all(p["citas"] for _, p in pairs)
    assert sum(a["resultado"] == "no_cumple" for a in ANSWERS["respuestas"]) >= 2


def test_every_document_has_the_hash_of_the_list():
    """REQ-212: cada PDF del caso es el que la lista esperada firma con su huella."""
    listed = {d["archivo"]: d["sha256"] for o in LIST["ofertas"] for d in o["documentos"]}
    listed["pliego.pdf"] = LIST["matriz"]["pliego"]["sha256"]
    on_disk = {str(p.relative_to(CASE)).replace("\\", "/"): hashlib.sha256(p.read_bytes()).hexdigest()
               for p in all_pdfs()}
    assert on_disk == listed


def test_the_case_fingerprint_matches_and_changes_with_any_expected_result(tmp_path):
    """REQ-212: la huella declarada es la del contenido; cambiar un resultado esperado, una
    respuesta, el resultado de un par de la lista, la clase o la condición de un requisito, o la clase, la
    regla, el motivo o el resultado de una situación la cambia."""
    ok, lines = case_028.check()
    assert ok, lines
    assert case_028.declared_fingerprint() == case_028.fingerprint()
    for name, change in (
            (case_028.ANSWERS, lambda d: d["respuestas"][0].update(resultado="no_cumple")),
            (case_028.SITUATIONS, lambda d: d["situaciones"][0].update(resultado="cumple")),
            (case_028.SITUATIONS, lambda d: next(
                x for x in d["situaciones"] if x["id"] == "S7a").update(regla="")),
            (case_028.SITUATIONS, lambda d: next(
                x for x in d["situaciones"] if x["id"] == "S8a").update(clase="posterior")),
            (case_028.SITUATIONS, lambda d: next(
                x for x in d["situaciones"] if x["id"] == "S4").update(tambien=[])),
            (case_028.SITUATIONS, lambda d: next(
                x for x in d["situaciones"] if x["id"] == "S9").update(regla="")),
            (case_028.SITUATIONS, lambda d: next(
                x for x in d["situaciones"] if x["id"] == "S10a").update(regla="cuenta")),
            (case_028.SITUATIONS, lambda d: next(
                x for x in d["situaciones"] if x["id"] == "S5b").update(motivo="")),
            (case_028.EXPECTED, lambda d: d["ofertas"][2]["requisitos"][-1].update(
                resultado="no_cumple")),
            (case_028.EXPECTED, lambda d: d["matriz"]["requisitos"][1].update(
                aplicabilidad="todos")),
            (case_028.EXPECTED, lambda d: d["matriz"]["requisitos"][1].update(depende_de="otra")),
            (case_028.EXPECTED, lambda d: d["ofertas"][0]["documentos"][0].update(sha256="0" * 64))):
        folder = tmp_path / f"{name.split('.')[0]}-{len(list(tmp_path.iterdir()))}"
        folder.mkdir()
        for source in (case_028.EXPECTED, case_028.ANSWERS, case_028.SITUATIONS):
            data = yaml.safe_load((CASE / source).read_text(encoding="utf-8"))
            if source == name:
                change(data)
            (folder / source).write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
        assert not case_028.check(folder)[0], (name, change)
    # Sin cambiar nada, la copia coincide.
    same = tmp_path / "igual"
    same.mkdir()
    for source in (case_028.EXPECTED, case_028.ANSWERS, case_028.SITUATIONS):
        (same / source).write_bytes((CASE / source).read_bytes())
    assert case_028.check(same)[0]


# --- Lo que cada situación supone, visible en los documentos ----------------------------------------


def test_the_garantee_is_the_required_percent_of_the_total_in_one_offer_and_not_in_the_other():
    """REQ-210: el pliego exige el 5 % del total; la póliza de A trae el 5 % del total del Portal y la
    de B el 3 %; las dos traen una prima o un impuesto al lado de la suma asegurada, que no es el monto
    de la garantía. El Portal no trae el monto de la garantía (la cuenta sale del texto)."""
    totals = {o["oferente"]: Decimal(o["total"]) for o in PORTAL["ofertas"]}
    assert all(g.get("monto") is None for o in PORTAL["ofertas"] for g in o["garantias"])

    def insured(folder):
        text = pdf_text(f"ofertas/{folder}/poliza-caucion.pdf")
        value = re.search(r"Suma asegurada: \$ ([\d.]+),(\d\d)", text)
        return Decimal(value.group(1).replace(".", "") + "." + value.group(2)), text

    a, text_a = insured("oferente-a")
    b, text_b = insured("oferente-b")
    assert a == totals["Clima Sintético S.A."] * Decimal("0.05")
    assert b == totals["Frío Sintético S.R.L."] * Decimal("0.03") != totals["Frío Sintético S.R.L."] * Decimal("0.05")
    assert "Prima" in text_a and "Impuestos" in text_a and "Premio" in text_b \
        and "sellos" in text_b
    # Los totales de la oferta y del Portal coinciden y son la suma de cantidad por precio.
    for offer in PORTAL["ofertas"]:
        lines = {r["numero"]: Decimal(str(r["cantidad"])) for r in PORTAL["renglones"]}
        assert sum(lines[n] * Decimal(p) for n, p in offer["cotizaciones"].items()) == \
            Decimal(offer["total"])


def test_the_certificate_differs_in_form_from_what_the_model_would_copy():
    """REQ-209: el archivo trae el certificado en mayúsculas, sin acentos y con un error de lectura;
    lo que copiaría el modelo difiere en la forma (mayúsculas y acentos), y aun normalizado (sin
    acentos ni mayúsculas) difiere en un carácter: la tolerancia chica (30 caracteres normalizados
    como mínimo, razón de 0,92) lo tiene que ubicar."""
    in_file = " ".join(pdf_text("ofertas/oferente-b/certificado-mipyme.pdf").split())
    wanted = "REV1STE EL CARACTER DE PEQUENA EMPRESA CON VIGENCIA HASTA EL 30 DE JUNIO DE 2027"
    copied = "reviste el carácter de pequeña empresa con vigencia hasta el 30 de junio de 2027"
    assert wanted in in_file and copied not in in_file and wanted != copied
    a, b = ka.normalize(wanted), ka.normalize(copied)
    assert a != b and len(b) >= 30
    assert difflib.SequenceMatcher(None, a, b).ratio() >= 0.92


def test_the_unread_page_is_in_a_document_that_cannot_answer_the_declaration():
    """REQ-208: la página ilegible es la 2 de la póliza de C (la suma asegurada); la declaración jurada
    de C está en la oferta, en texto, y la carátula de la póliza no la repite. Las páginas se rotulan
    «Página 1 de 2» (la carátula) y «Página 2 de 2», sin repetir el rótulo."""
    cover = pdf_text("ofertas/oferente-c/poliza-caucion.pdf")
    assert "Suma asegurada" not in cover and "habilitado para contratar" not in cover
    assert "Página 1 de 2" in cover and "Página 1 de 1" not in cover
    assert "habilitado para contratar" in pdf_text("ofertas/oferente-c/oferta-propuesta.pdf")
    pdf = pdfium.PdfDocument(str(CASE / "ofertas/oferente-c/poliza-caucion.pdf"))
    try:
        assert len(pdf) == 2 and not pdf[1].get_textpage().get_text_range().strip()
    finally:
        pdf.close()


def test_the_unread_page_is_unreadable_for_a_person_too():
    """REQ-208: la página 2 de la póliza de C está tachada por completo en la zona del texto (donde
    estaba la suma asegurada): casi toda la franja es oscura, y el resto de la página, salvo el pie, está
    en blanco. Es ilegible para una persona y para cualquier lector, no solo para el del sistema."""
    pdf = pdfium.PdfDocument(str(CASE / "ofertas/oferente-c/poliza-caucion.pdf"))
    try:
        image = pdf[1].render(scale=1).to_pil().convert("L")
    finally:
        pdf.close()
    width, height = image.size

    def dark(top, bottom):
        pixels = image.crop((int(width * 0.05), int(height * top), int(width * 0.95),
                             int(height * bottom))).tobytes()
        return sum(value < 130 for value in pixels) / len(pixels)

    assert dark(0.08, 0.24) > 0.5       # la zona del texto, tapada
    assert dark(0.30, 0.90) < 0.01      # el resto de la página, en blanco


def test_the_insured_sum_of_c_is_in_no_text_of_the_case():
    """REQ-208: la suma asegurada de C no está en ningún texto de los documentos ni en el Portal: solo
    estuvo en la página tachada."""
    assert not [path for path in all_pdfs()
                if "20.300" in pdf_text(str(path.relative_to(CASE)))]
    assert "20300" not in (CASE / case_028.PORTAL).read_text(encoding="utf-8")


def test_the_deadline_is_a_count_of_days_with_two_figures():
    """REQ-210: el pliego fija un plazo máximo de 15 días corridos; A ofrece 10, B 20, C 15 y D 12: A, C y
    D lo cumplen y B no."""
    pliego = " ".join(pdf_text("pliego.pdf").split())
    assert re.search(r"plazo máximo de entrega del primer servicio es de quince \(15\) días corridos",
                     pliego)
    days = {}
    for key in "abcd":
        text = " ".join(pdf_text(f"ofertas/oferente-{key}/oferta-propuesta.pdf").split())
        days[key] = int(re.search(r"Plazo de entrega: (\d+) \(\w+\) días corridos", text).group(1))
    assert days == {"a": 10, "b": 20, "c": 15, "d": 12}
    assert {k: v <= 15 for k, v in days.items()} == {"a": True, "b": False, "c": True, "d": True}


def test_two_documents_of_one_offer_contradict_each_other_about_the_condition():
    """REQ-205: en la oferta D un documento dice que subcontrata y otro que no subcontrata ninguna parte:
    la condición no se puede saber."""
    offer = " ".join(pdf_text("ofertas/oferente-d/oferta-propuesta.pdf").split())
    other = " ".join(pdf_text("ofertas/oferente-d/declaracion-complementaria.pdf").split())
    assert "subcontratará a Mantenimiento Sintético Norte" in offer
    assert "no subcontratará ninguna parte de la prestación" in other
    assert "no subcontratará" not in offer and "subcontratará a" not in other


def test_the_prohibited_clause_is_in_one_offer_only():
    """REQ-207: el pliego prohíbe las cláusulas de ajuste; la oferta B trae una y ningún documento de A
    ni de C ni de D la trae con esas palabras (el caso de «cumple por ausencia» y el contradicho)."""
    pattern = re.compile(r"actualiz|ajust|redetermin", re.IGNORECASE)
    hits = {folder: [p.name for p in sorted((CASE / "ofertas" / folder).glob("*.pdf"))
                     if pattern.search(pdf_text(f"ofertas/{folder}/{p.name}"))]
            for folder in ("oferente-a", "oferente-b", "oferente-c", "oferente-d")}
    assert hits == {"oferente-a": [], "oferente-b": ["oferta-propuesta.pdf"], "oferente-c": [],
                    "oferente-d": []}
    # La oferta D dice lo mismo con otras palabras («revisión trimestral»): ninguna otra lo dice.
    revision = [folder for folder in hits
                if "revisión trimestral" in " ".join(pdf_text(
                    f"ofertas/{folder}/oferta-propuesta.pdf").split())]
    assert revision == ["oferente-d"]


def test_the_conditions_are_in_the_clauses_and_in_the_matrix():
    """REQ-205, REQ-206: los dos requisitos condicionales llevan su condición literal en la cláusula del
    pliego y en `depende_de`; el de la Administración y el posterior a la adjudicación están en el pliego
    con su clase."""
    pliego = " ".join(pdf_text("pliego.pdf").split())
    by_id = {r["id"]: r for r in LIST["matriz"]["requisitos"]}
    for ident in ("M-002", "M-003"):
        entry = by_id[ident]
        assert entry["aplicabilidad"] == "condicional"
        assert entry["depende_de"] in entry["cita"] and entry["depende_de"] in pliego
    assert by_id["M-006"]["aplicabilidad"] == "administracion"
    assert by_id["M-008"]["aplicabilidad"] == "posterior"
    for entry in by_id.values():
        assert " ".join(entry["cita"].split()) in pliego, entry["id"]


# --- Ni una palabra de los casos reales -------------------------------------------------------------


def case_text():
    """El texto de todo lo que el caso trae: documentos, lista, respuestas, situaciones y README."""
    parts = [pdf_text(str(p.relative_to(CASE))) for p in all_pdfs()]
    parts += [(CASE / name).read_text(encoding="utf-8") for name in (
        case_028.EXPECTED, case_028.ANSWERS, case_028.SITUATIONS, case_028.PORTAL, "README.md")]
    return "\n".join(parts)


def test_no_five_words_of_the_case_come_from_the_real_cases():
    """P4: la prueba de no calco existente (las huellas de las secuencias de cinco palabras de las
    anclas de los casos reales, `case_anchor_hashes.txt`) sobre este caso: ninguna coincide. Corre
    siempre, también donde `corpus/` no está."""
    known = set(HASHES.read_text(encoding="utf-8").split())
    assert len(known) > 100
    hits = [s for s in shingles(case_text()) if hashlib.sha256(s.encode()).hexdigest() in known]
    assert not hits, f"{len(hits)} secuencias de cinco palabras coinciden con un caso real"


def test_no_six_words_of_the_case_come_from_the_corpus():
    """P4: lo mismo contra el cuerpo de los casos 00 a 06 de `corpus/casos/` (fuera de git). Se salta si
    no está montado; esta tarea no lo monta."""
    known = corpus_shingles()
    if not known:
        pytest.skip("corpus/casos/ no está montado en este entorno")
    assert not (shingles(case_text(), 6) & known)


# --- Con la base: el caso se carga y se comprueba sin el modelo ------------------------------------


@pytest.fixture
def no_model(fake_ai):
    """El doble del modelo: la prueba comprueba después que no recibió ningún pedido."""
    return fake_ai.generation


@pytest.mark.django_db
def test_the_case_loads_with_its_classes_and_portal_and_without_the_model(evaluator_user, no_model):
    """REQ-205, REQ-206, REQ-208, REQ-212: el caso se arma con el cargador del caso chico: un
    procedimiento, una matriz validada de once requisitos con su clase, cuatro ofertas leídas con su
    total del Portal, una sola página sin leer (la de C), las respuestas ubicables por total y cláusula,
    las pólizas clasificadas como garantía; todo sin un pedido al modelo; y cargar de nuevo no duplica nada."""
    expected, procedure, offers = case_028.build(evaluator_user)
    assert procedure.number == "CASO-028-INVENTADO" and len(offers) == 4
    version = latest_validated(procedure)
    rows = list(version.requirements.order_by("number"))
    assert [r.applicability for r in rows] == [
        "todos", "condicional", "condicional", "todos", "todos", "administracion", "todos",
        "posterior", "todos", "todos", "todos"]
    assert [r.depends_on for r in rows if r.applicability == "condicional"] == [
        "Si el oferente subcontrata parte de la prestación",
        "Si el oferente es una micro, pequeña o mediana empresa"]
    for row in rows:
        if row.applicability == "condicional":
            assert row.depends_on in row.quotes.get().text
    assert {o.portal_data.total for o in offers.values()} == {
        Decimal("420000.00"), Decimal("400000.00"), Decimal("406000.00"), Decimal("410000.00")}
    assert all(o.portal_data.guarantees.get().amount is None for o in offers.values())
    assert all(o.portal_quotes.count() == 2 for o in offers.values())
    # Páginas sin leer: solo la 2 de la póliza de C.
    unread = {(o.bidder, d.file_name, p["page"]) for o in offers.values()
              for d in o.documents.all() for p in d.readings.order_by("-sequence").first()
              .report.get("unread", [])}
    assert unread == {("Térmica Sintética S.A.", "ofertas/oferente-c/poliza-caucion.pdf", 2)}
    # De cada oferta, el tipo de la póliza: de eso depende la situación de la página ilegible (una póliza
    # puede responder la garantía y no la declaración jurada).
    kinds = {(o.bidder, d.kind) for o in offers.values() for d in o.documents.all()
             if d.file_name.endswith("poliza-caucion.pdf")}
    assert {kind for _, kind in kinds} == {"garantia"} and len(kinds) == 4, kinds
    # Las treinta respuestas se ubican, ninguna sin ubicar.
    location = ka.locate(procedure, ka.load(CASE / case_028.ANSWERS))
    assert len(location.located) == 30 and not location.unlocated, location.motives()
    # La lista contra las lecturas: huellas, anclas y la página ilegible.
    verification = ev.verify_expected(expected, offers)
    assert verification.ok, verification.lines
    cites = sum(len(pair.get("citas", [])) for offer in LIST["ofertas"] for pair in offer["requisitos"])
    assert verification.counts["unreadable_pages"] == 1 and verification.counts["anchors"] == cites
    # Cargar de nuevo no duplica.
    again = case_028.build(evaluator_user)
    assert again[1].pk == procedure.pk and m.MatrixVersion.objects.filter(
        procedure=procedure).count() == 1
    assert not no_model.calls


def run_command(user, monkeypatch, *args):
    from tests.tenders.conftest import TEST_PASSWORD
    monkeypatch.setattr(permissions, "read_password", lambda prompt: TEST_PASSWORD)
    out = StringIO()
    call_command("medir_evaluacion", "--usuario", user.username, "--caso-028", *args, stdout=out)
    return out.getvalue()


@pytest.mark.django_db
def test_the_command_verifies_the_case_without_the_model(operator_user, no_model, monkeypatch):
    """REQ-212: `medir_evaluacion --caso-028 --verificar-esperada` arma el caso, comprueba la huella y
    la lista contra las lecturas, e informa sin fallas, sin usar el modelo."""
    text = run_command(operator_user, monkeypatch, "--verificar-esperada")
    assert "coincide" in text and "sin fallas" in text and "FALLA" not in text
    assert not no_model.calls


@pytest.mark.django_db
def test_the_command_does_not_measure_without_the_approval_or_without_a_folder(
        operator_user, no_model, monkeypatch, tmp_path):
    """REQ-212: sin el visto bueno del Coordinador en `situaciones.yaml`, o sin `--corridas` (la corrida
    va fuera del repositorio), el comando no mide; tampoco usa el modelo para negarse."""
    if case_028.approval():
        pytest.skip("el caso ya tiene visto bueno: esta prueba comprueba el rechazo sin él")
    with pytest.raises(CommandError, match="visto bueno"):
        run_command(operator_user, monkeypatch, "--corridas", str(tmp_path))
    assert not no_model.calls


@pytest.mark.django_db
def test_the_command_without_a_runs_folder_is_refused_even_with_the_approval(
        operator_user, no_model, monkeypatch):
    """REQ-212: con visto bueno pero sin `--corridas`, el comando se rehúsa (no escribe en el
    repositorio)."""
    monkeypatch.setattr(case_028, "approval", lambda folder=CASE: "Coordinador, de prueba")
    with pytest.raises(CommandError, match="--corridas"):
        run_command(operator_user, monkeypatch)
    assert not no_model.calls


@pytest.mark.django_db
def test_a_class_outside_the_four_is_refused_when_the_matrix_is_built(
        evaluator_user, no_model, tmp_path):
    """REQ-206: una lista con una clase que no es una de las cuatro no arma la matriz: se rechaza con
    `MeasurementRefused` (no se adivina) y no queda una matriz a medias."""
    folder = tmp_path / "caso"
    shutil.copytree(CASE, folder)
    path = folder / case_028.EXPECTED
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data["matriz"]["requisitos"][3]["aplicabilidad"] = "casi_todos"
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    expected = ev.load_expected(path, require_approval=False)
    with pytest.raises(ev.MeasurementRefused, match="M-004"):
        ev.build_case(evaluator_user, expected, folder=folder)
    assert not m.MatrixVersion.objects.exists()
    assert not no_model.calls


@pytest.mark.django_db
def test_the_report_reads_the_located_citation_from_the_saved_result(evaluator_user, no_model):
    """REQ-212 (H3): sin `cites_of`, el informe toma la cita ubicada de la base (archivo, página y texto
    del recorte guardado del documento inventado); un «no cumple» con esa cita pasa en S4, y con otra
    cita de la oferta no pasa."""
    _, procedure, offers = case_028.build(evaluator_user)
    offer = offers["Frío Sintético S.R.L."]
    version = latest_validated(procedure)
    requirement = version.requirements.get(number=10)
    document = offer.documents.get(file_name="ofertas/oferente-b/oferta-propuesta.pdf")
    reading = document.readings.order_by("-sequence").first()
    start = reading.canonical_text.index("Los precios cotizados se actualizar")
    request = am.Request.objects.create(
        procedure=procedure, matrix_version=version, offers=[offer.pk], requirements=None,
        cause=am.Cause.MATRIZ, requested_by=evaluator_user)
    run = am.Run.objects.create(
        request=request, offer=offer, matrix_version=version, number=1, channel=am.Channel.SCREEN,
        documents=[], norms={}, models_used={}, parameters={}, prompt_versions={})
    result = am.Result.objects.create(
        run=run, offer=offer, requirement=requirement, outcome=am.Outcome.NO_CUMPLE,
        exigence=am.Exigence.CONDICION, explanation="Explicación del modelo que no se imprime.")
    am.Citation.objects.create(
        result=result, order=1, kind=am.CitationKind.OFERTA, document=document, reading=reading,
        page=2, char_start=start, char_end=start + 46,
        text=reading.canonical_text[start:start + 46])
    s4 = BY_ID["S4"]
    cells = [{**cell(s4, "no_cumple"), "oferta": offer.number, "fila": 10}]
    rows = case_028.situation_report(procedure, cells)
    row = next(r for r in rows if r["id"] == "S4")
    assert row["pasa"], row["detalle"]
    lines = case_028.report_lines(rows)
    assert any(x.startswith("  cita ubicada: ofertas/oferente-b/oferta-propuesta.pdf p. 2: «Los precios "
                            "cotizados se actualizarán cada mes") for x in lines)
    assert "Explicación del modelo" not in "\n".join(lines)
    # La celda dice «no cumple» pero con otra cita de la oferta: no pasa.
    other = reading.canonical_text.index("Forma de pago")
    rows = case_028.situation_report(procedure, [{**cells[0], "citas_oferta": [
        reading.canonical_text[other:other + 40]]}])
    assert not next(r for r in rows if r["id"] == "S4")["pasa"]
