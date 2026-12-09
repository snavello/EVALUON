"""El cuadro de cumplimiento (REQ-143, REQ-152, REQ-156; T-352): requisitos en filas agrupados por
tipo, ofertas en columnas, estado de cada celda con su texto, y un pie con los mismos números que
el mosaico «Resultado por oferta». Material inventado (P4)."""

import re
import time
from collections import Counter
from types import SimpleNamespace

import pytest
from django.urls import reverse

from evaluon.assessment import models as am
from evaluon.assessment import not_applicable
from evaluon.journey import memo
from evaluon.journey.proceso import pasos
from evaluon.journey.temas import s4_propuesta
from evaluon.journey.temas import s4_propuesta_acciones as acciones
from evaluon.journey.views import cuadro as vista
from evaluon.tenders import models as m
from tests.accounts.test_session import TEST_PASSWORD
from tests.assessment.test_matrix import add_run, open_matrix
from tests.offers.conftest import make_offer

pytestmark = pytest.mark.django_db


def entrar(client, user):
    assert client.login(username=user.username, password=TEST_PASSWORD)


def url_de(procedure, query=""):
    return reverse("expedientes:cuadro", args=[procedure.pk]) + query


def texto_de(html, offer_id, requirement_id):
    """El texto de la celda (sin el rótulo para lector de pantalla), con «sin confirmar» al final."""
    found = re.search(rf'id="c-{offer_id}-{requirement_id}"[^>]*>(.*?)</(?:a|span)>\s*</td>', html, re.S)
    assert found, (offer_id, requirement_id)
    inner = re.sub(r'<span class="cu-sr">.*?</span>', "", found.group(1), flags=re.S)
    return " ".join(re.sub(r"<[^>]+>", " ", inner).split())


def sintetico(procedure, user, requisitos, ofertas, na=()):
    """Una matriz validada nueva con `requisitos` filas (60 % formales, 20 % económicas, 20 %
    técnicas) y `ofertas` ofertas con un resultado por par, salvo una de cada seis (sin resultado).
    Devuelve `(version, requisitos, ofertas)`."""
    base = procedure.matrix_versions.get(number=1)
    modelo = base.requirements.exclude(category="tecnico").first().quotes.first()
    version = m.MatrixVersion.objects.create(
        procedure=procedure, number=2, status=m.VersionStatus.DRAFT, created_by=user)
    filas = []
    for n in range(1, requisitos + 1):
        corte = n / requisitos
        categoria = "formal" if corte <= 0.6 else ("economico" if corte <= 0.8 else "tecnico")
        fila = m.Requirement.objects.create(
            version=version, number=n, category=categoria,
            items=[n] if categoria == "tecnico" else [],
            origin=m.RequirementOrigin.AGREGADO, state=m.RequirementState.CONFIRMADO)
        m.RequirementQuote.objects.create(
            requirement=fila, order=1, segment=modelo.segment, char_start=modelo.char_start,
            char_end=modelo.char_end, text=modelo.text)
        filas.append(fila)
    version.status = m.VersionStatus.VALIDATED
    version.validated_at = base.validated_at
    version.validated_by = user
    version.save(update_fields=["status", "validated_at", "validated_by"])
    open_matrix()
    nd = am.Outcome.NO_DETERMINADO
    ciclo = [am.Outcome.CUMPLE, am.Outcome.CUMPLE, am.Outcome.NO_CUMPLE, (nd, am.Doubt.DUDA),
             (nd, am.Doubt.PENDIENTE_INFORME_TECNICO), None]
    hechas = []
    for j in range(ofertas):
        oferta = make_offer(procedure, user, f"Oferente {j + 1} Sintético",
                            {"oferta.pdf": [f"Texto inventado de la oferta {j + 1}."]})
        resultados = {fila: ciclo[(i + j) % 6] for i, fila in enumerate(filas)
                      if ciclo[(i + j) % 6] is not None and (i, j) not in na}
        add_run(user, procedure, oferta, resultados, version=version)
        run = am.Run.objects.get(offer=oferta)
        for i, fila in enumerate(filas):
            if (i, j) in na:  # «cumple» con `facts.aplica = false`: así se guarda un «no aplica»
                assert ciclo[(i + j) % 6] == am.Outcome.CUMPLE
                am.Result.objects.create(
                    run=run, offer=oferta, requirement=fila, outcome=am.Outcome.CUMPLE,
                    exigence=am.Exigence.CONDICION, explanation="No aplica a la oferta.",
                    facts={"aplica": False, "regla": not_applicable.GUARANTEE_RULE})
        hechas.append(oferta)
    return version, filas, hechas


def test_la_ruta_es_la_que_arma_cuadro_url(caso_varios_en_curso):
    """REQ-154: `expedientes:cuadro` y la dirección que usan las decisiones son la misma."""
    procedure = caso_varios_en_curso.procedure
    esperada = reverse("expedientes:cuadro", args=[procedure.pk])
    assert acciones.cuadro_url(procedure, 3, 4).split("?")[0] == esperada
    assert esperada == f"/expedientes/{procedure.pk}/cuadro/"


def test_el_cuadro_del_caso_en_curso(client, caso_varios_en_curso):
    """REQ-152: una fila por requisito en tres grupos, una columna por oferta, el estado de cada
    celda en texto; «sin confirmar» debajo de «Cumple» y «No cumple» que nadie confirmó y «por
    decidir» debajo de un sin determinar («Sin dato suficiente para decidir», la duda sin cita) que nadie
    decidió (feature 025, REQ-188, REQ-189; REQ-198)."""
    caso = caso_varios_en_curso
    entrar(client, caso.user)
    response = client.get(url_de(caso.procedure))
    assert response.status_code == 200
    html = response.content.decode()
    assert html.count('<th scope="row" class="cu-req">') == 10  # 9 requisitos y el pie
    assert [g["label"] for g in response.context["groups"]] == ["Formales", "Económicos", "Técnicos"]
    assert [len(g["rows"]) for g in response.context["groups"]] == [4, 2, 3]
    assert len(response.context["columns"]) == 2
    textos = {c["text"] for g in response.context["groups"] for r in g["rows"] for c in r["cells"]}
    assert textos == {"Cumple", "No cumple", "Sin dato suficiente para decidir",
                      "Espera el informe técnico"}
    for g in response.context["groups"]:
        for r in g["rows"]:
            for c in r["cells"]:
                assert c["unconfirmed"] == (c["key"] in ("ok", "no", "ne"))  # nadie confirmó nada
                assert c["nota"] == {"ok": "sin confirmar", "no": "sin confirmar",
                                     "ne": "por decidir"}.get(c["key"], "")
    a, b = caso.offers
    tecnico = caso.procedure.matrix_versions.get(number=1).requirements.get(category="tecnico", items=[1])
    assert texto_de(html, a.pk, tecnico.pk) == "Espera el informe técnico"
    assert "sin confirmar" in html


def _figuras(user, procedure):
    with memo.scope():
        return s4_propuesta.figures_of(memo.matrix_page(user, procedure.pk))


def test_sin_filas_tecnicas_en_espera_el_pie_es_igual_a_figures_of(client, caso_todo_hecho):
    """REQ-152: con las filas técnicas ya aprobadas (nada espera el informe) el pie de cada oferta es
    IGUAL a `figures_of`, el mosaico «Resultado por oferta»: ok, no, los tres sin determinar
    (REQ-198) y el resto."""
    caso = caso_todo_hecho
    entrar(client, caso.user)
    response = client.get(url_de(caso.procedure))
    figuras = _figuras(caso.user, caso.procedure)
    columnas = response.context["columns"]
    assert len(columnas) == len(figuras.offers) == 2
    for columna, oferta in zip(columnas, figuras.offers):
        assert (columna["ok"], columna["no"], columna["ne"], columna["ei"], columna["df"]) == (
            oferta.ok, oferta.no, oferta.ne, oferta.ei, oferta.df)
        assert columna["waiting"] + columna["without"] == oferta.pe
        assert columna["count"] == oferta.ok + oferta.no + oferta.ne + oferta.ei + oferta.df + oferta.pe
    assert columnas[0]["ok"] == 9 and columnas[0]["waiting"] == 0  # 9 requisitos, todos cumplen


# La matriz de `sintetico`: cada oferta ve las seis filas técnicas con una de cada resultado del
# ciclo (cumple, cumple, no cumple, duda, espera informe, sin resultado). Las 4 propuestas del
# sistema (2 cumple, 1 no cumple y 1 duda) esperan el informe técnico y así las cuenta TODA pantalla,
# también el mosaico «Resultado por oferta» (feature 025, REQ-189); antes el mosaico las contaba como
# propuesta y el pie no.


@pytest.mark.parametrize("requisitos", [30, 27])
def test_con_filas_tecnicas_en_espera_el_pie_es_igual_a_figures_of(
        client, procedure, evaluator_user, fake_ai, requisitos):
    """REQ-152 (T-361, H-6), REQ-189: con 6 filas técnicas evaluadas y sin ok del informe, el pie de
    cada oferta es IGUAL a `figures_of`: las celdas técnicas con propuesta (2 «cumple», 1 «no cumple»
    y 1 sin determinar por oferta) esperan el informe técnico en las dos pantallas."""
    sintetico(procedure, evaluator_user, requisitos, 3)
    entrar(client, evaluator_user)
    response = client.get(url_de(procedure))
    figuras = _figuras(evaluator_user, procedure)
    html = response.content.decode()
    for columna, oferta in zip(response.context["columns"], figuras.offers):
        assert (columna["ok"], columna["no"], columna["ne"], columna["ei"], columna["df"]) == (
            oferta.ok, oferta.no, oferta.ne, oferta.ei, oferta.df)
        assert columna["waiting"] + columna["without"] == oferta.pe
        assert columna["count"] == oferta.ok + oferta.no + oferta.ne + oferta.ei + oferta.df + oferta.pe
        assert f"<b>{columna['ok']} de {columna['count']}</b>" in html
    grupos = response.context["groups"]
    tecnicas = [c for g in grupos if g["kind"] == "tecnico" for r in g["rows"] for c in r["cells"]]
    assert len(tecnicas) == 18 and Counter(c["key"] for c in tecnicas) == {"esp": 15, "pe": 3}
    for estado, clave in (("Cumple", "ok"), ("No cumple", "no"),
                          ("Sin dato suficiente para decidir", "ne")):
        por_oferta = [sum(1 for g in grupos if g["kind"] != "tecnico" for r in g["rows"]
                          if r["cells"][i]["key"] == clave) for i in range(3)]
        assert por_oferta == [c[clave] for c in response.context["columns"]], estado
    if requisitos == 27:
        assert [len(g["rows"]) for g in grupos] == [16, 5, 6]
        celdas = [c for g in grupos for r in g["rows"] for c in r["cells"]]
        assert len(celdas) == 81 and all(bool(c["url"]) == (c["key"] != "pe") for c in celdas)


def test_filas_tecnicas_sin_ok_esperan_informe_en_todas_las_cuentas(
        client, procedure, evaluator_user, fake_ai):
    r"""REQ-152, REQ-156 (T-361, H-6): 6 filas técnicas × 3 ofertas ya evaluadas por el sistema y sin ok
    del informe técnico se ven «Espera el informe técnico» (aunque tengan propuesta), entran en el
    filtro «Esperan el informe técnico» y en el pie, y no en los sin determinar ni en «sin confirmar»;
    el dato del paso 4, su nota de puntos y el pie cuentan lo mismo."""
    from evaluon.journey.proceso import calculo
    sintetico(procedure, evaluator_user, 30, 3)
    entrar(client, evaluator_user)
    response = client.get(url_de(procedure))
    grupos = response.context["groups"]
    tecnicas = [r for g in grupos if g["kind"] == "tecnico" for r in g["rows"]]
    assert len(tecnicas) == 6
    con_resultado = [c for r in tecnicas for c in r["cells"] if c["text"] != "Sin resultado"]
    assert con_resultado and all(c["key"] == "esp" and not c["unconfirmed"] for c in con_resultado)
    filtros = {f["clave"]: f["n"] for f in response.context["filtros"]}
    a_decidir = client.get(url_de(procedure, "?filtro=a-decidir")).context["groups"]
    assert not [g for g in a_decidir if g["kind"] == "tecnico"]
    espera = client.get(url_de(procedure, "?filtro=espera-informe")).context["groups"]
    # El número del filtro cuenta puntos: las celdas que esperan el informe, no las filas.
    assert filtros["espera-informe"] == sum(
        1 for g in espera for r in g["rows"] for c in r["cells"] if c["key"] == "esp")
    assert {r["number"] for r in tecnicas} <= {r["number"] for g in espera for r in g["rows"]}
    columnas = response.context["columns"]
    with memo.scope():
        vistos = s4_propuesta.visible_counts(memo.matrix_page(evaluator_user, procedure.pk))
        proceso = calculo.proceso_de(evaluator_user, procedure)
    for c in columnas:
        assert (c["ok"], c["no"], c["ne"], c["waiting"], c["without"]) == tuple(
            vistos[c["number"]][k] for k in ("ok", "no", "ne", "esp", "pe"))
    total = sum(vistos.values(), Counter())
    paso4 = next(p for p in proceso.pasos if p.numero == 4)
    assert paso4.dato == (f"{total['ok']} cumplen · {total['no']} no cumple · "
                          f"{total['ne']} sin dato suficiente para decidir · {total['esp']} esperan el informe "
                          f"técnico · {total['pe']} sin resultado")
    portada = client.get(reverse("expedientes:portada", args=[procedure.pk])).content.decode()
    nota = re.search(r'<p class="pr-nota">(De \d+ puntos[^<]*)</p>', portada).group(1)
    pie = Counter()
    for c in columnas:
        pie.update({"ok": c["ok"], "no": c["no"], "ne": c["ne"], "esp": c["waiting"],
                    "pe": c["without"]})
    assert nota == (f"De {sum(pie.values())} puntos (30 requisitos × 3 ofertas evaluadas): "
                    f"{pie['ok']} cumplen, {pie['no']} no cumplen, {pie['ne']} sin dato suficiente para decidir, "
                    f"{pie['esp']} esperan el informe técnico y {pie['pe']} sin resultado.")
    assert sum(pie.values()) == 30 * 3
    assert (pie["ok"], pie["no"], pie["ne"], pie["esp"], pie["pe"]) == (
        total["ok"], total["no"], total["ne"], total["esp"], total["pe"])


def test_los_nueve_textos_y_su_clave():
    """REQ-156, REQ-198, REQ-211: los nueve textos (el «no determinado», por su causa, y «No se pudo
    evaluar»), cada uno con su clase; los cuatro sin determinar, con la de siempre."""
    assert {k: v[0] for k, v in vista.TEXTO_CELDA.items()} == {
        "ok": "Cumple", "no": "No cumple", "ne": "Sin dato suficiente para decidir",
        "cs": "Falta saber si este punto aplica", "fd": "Falta el documento",
        "pc": "Probablemente cumple, a verificar", "pn": "Probablemente no cumple, a verificar",
        "ei": "Evidencia insuficiente en la oferta", "df": "Se resuelve con una consulta externa",
        "nse": "No se pudo evaluar",
        "esp": "Espera el informe técnico", "pe": "Sin resultado", "na": "No aplica"}
    # Cada sin determinar con el tono de su causa; sin el lila de lo externo (REQ-157).
    assert [vista.TEXTO_CELDA[k][1] for k in ("ne", "cs", "fd", "pc", "pn", "ei", "df", "nse")] == [
        "nd", "nd", "nd", "nd", "nd", "mute", "nd", "nd"]
    na = SimpleNamespace(result=object(), effective_outcome=am.Outcome.CUMPLE,
                         effective_key=not_applicable.KEY, reason="")
    assert vista.estado_de(na) == "na"
    sin = SimpleNamespace(result=None, effective_outcome=None, effective_key=None, reason="")
    assert vista.estado_de(sin) == "pe"
    espera = SimpleNamespace(result=object(), effective_outcome=am.Outcome.NO_DETERMINADO,
                             effective_key=am.Outcome.NO_DETERMINADO,
                             reason=am.Doubt.PENDIENTE_INFORME_TECNICO)
    assert vista.estado_de(espera) == "esp"


def test_cada_estado_lleva_el_texto_y_el_nombre_de_los_siete_pasos(client, caso_varios_en_curso):
    """REQ-143, REQ-156: los siete nombres de `pasos.py`, en su orden, y ninguna celda sin texto."""
    caso = caso_varios_en_curso
    entrar(client, caso.user)
    html = client.get(url_de(caso.procedure)).content.decode()
    posiciones = [html.index(f"Paso {p.numero} · {p.nombre}") for p in pasos.PASOS]
    assert posiciones == sorted(posiciones)
    celdas = re.findall(r'<(?:a|span) class="cu-cel [^"]*"[^>]*>(.*?)</(?:a|span)>\s*</td>', html, re.S)
    assert len(celdas) == 18
    for celda in celdas:
        limpio = " ".join(re.sub(r"<[^>]+>", " ", re.sub(r'<span class="cu-sr">.*?</span>', "", celda)).split())
        assert limpio.split(" sin confirmar")[0].split(" por decidir")[0] in {
            "Cumple", "No cumple", "Sin dato suficiente para decidir", "Espera el informe técnico",
            "Sin resultado", "No aplica"}


def test_el_cuadro_tarda_menos_de_dos_segundos_con_60_requisitos_y_10_ofertas(
        client, procedure, evaluator_user, fake_ai):
    """Criterio numérico del plan: ≤ 2 s con un procedimiento sintético de 60 × 10."""
    sintetico(procedure, evaluator_user, 60, 10)
    entrar(client, evaluator_user)
    client.get(url_de(procedure))  # calienta las importaciones y el caché de plantillas
    medidas = []
    for _ in range(3):
        inicio = time.perf_counter()
        response = client.get(url_de(procedure))
        medidas.append(time.perf_counter() - inicio)
        assert response.status_code == 200
    assert len(response.context["columns"]) == 10 and response.context["total_rows"] == 60
    assert min(medidas) <= 2.0, medidas


def test_sin_sesion_el_cuadro_manda_a_ingresar(client, caso_varios_en_curso):
    """REQ-075: sin sesión no se abre."""
    response = client.get(url_de(caso_varios_en_curso.procedure))
    assert response.status_code == 302 and response["Location"].startswith("/ingresar/")


def test_un_procedimiento_inexistente_da_404(client, evaluator_user):
    entrar(client, evaluator_user)
    assert client.get(reverse("expedientes:cuadro", args=[999999])).status_code == 404


def test_sin_ofertas_dice_que_falta(client, procedure, evaluator_user):
    """El cuadro de un procedimiento sin ofertas no se rompe: dice qué falta."""
    entrar(client, evaluator_user)
    response = client.get(url_de(procedure))
    assert response.status_code == 200
    assert "ofertas cargadas" in response.content.decode()


def test_la_hoja_y_la_plantilla_no_traen_colores_sueltos_ni_estilos_en_linea():
    """REQ-156, ADR-0076: `cuadro.css` usa solo tokens, la plantilla no lleva `style=` y cada
    estado de celda tiene su símbolo además del color."""
    from pathlib import Path

    raiz = Path(vista.__file__).resolve().parents[2]
    css = re.sub(r"/\*.*?\*/", "", (raiz / "static/journey/cuadro.css").read_text(encoding="utf-8"), flags=re.S)
    plantilla = (raiz / "templates/journey/cuadro.html").read_text(encoding="utf-8")
    assert re.findall(r"#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?)\(", css) == []
    assert not re.search(r"\sstyle=", plantilla) and "<script" not in plantilla
    for clase in ("ok", "no", "nd", "esp", "sin"):
        assert f".cu-cel.{clase}::before" in css, clase


def test_la_linea_secundaria_del_pie_dice_cada_cifra_en_su_lugar(client, caso_varios_en_curso):
    """REQ-152, REQ-198: «No cumple N · Sin dato suficiente para decidir N · Evidencia insuficiente en la
    oferta N · Se resuelve con una consulta externa N · No se pudo evaluar N · Espera el informe técnico N» de cada
    oferta, con cada cifra en su lugar (Oferta 1: 1, 2, 0, 0, 3; Oferta 2: 0, 4, 0, 0, 3); si se
    cruzan dos, falla."""
    caso = caso_varios_en_curso
    entrar(client, caso.user)
    html = client.get(url_de(caso.procedure)).content.decode()
    assert ("No cumple 1 · Sin dato suficiente para decidir 2 · Falta saber si este punto aplica 0 · "
            "Falta el documento 0 · Probablemente cumple, a verificar 0 · "
            "Probablemente no cumple, a verificar 0 · Evidencia insuficiente en la oferta 0 · "
            "Se resuelve con una consulta externa 0 · No se pudo evaluar 0 · "
            "Espera el informe técnico 3") in html
    assert ("No cumple 0 · Sin dato suficiente para decidir 4 · Falta saber si este punto aplica 0 · "
            "Falta el documento 0 · Probablemente cumple, a verificar 0 · "
            "Probablemente no cumple, a verificar 0 · Evidencia insuficiente en la oferta 0 · "
            "Se resuelve con una consulta externa 0 · No se pudo evaluar 0 · "
            "Espera el informe técnico 3") in html
    assert "Sin resultado" not in html[html.index("<tfoot>"):]  # ninguna oferta tiene puntos sin resultado


def test_las_celdas_no_aplica_se_muestran_y_no_entran_en_los_totales(
        client, procedure, evaluator_user, fake_ai):
    """REQ-152, decisión P5: «No aplica» está escrito en la celda y no suma ni en «N de M» ni en el
    resto del pie; el pie sigue siendo el de `figures_of`."""
    na = {(0, 0), (1, 0), (6, 0)}  # filas 0, 1 y 6 de la oferta 1 (todas «cumple» en el ciclo)
    sintetico(procedure, evaluator_user, 12, 1, na=na)
    entrar(client, evaluator_user)
    response = client.get(url_de(procedure))
    html = response.content.decode()
    celdas = [c for g in response.context["groups"] for r in g["rows"] for c in r["cells"]]
    assert sorted(c["key"] for c in celdas).count("na") == 3
    assert all(c["text"] == "No aplica" for c in celdas if c["key"] == "na")
    with memo.scope():
        figuras = s4_propuesta.figures_of(memo.matrix_page(evaluator_user, procedure.pk))
    oferta = figuras.offers[0]
    assert oferta.na == 3
    assert f"<b>{oferta.ok} de {oferta.ok + oferta.no + oferta.ne + oferta.ei + oferta.df + oferta.pe}</b>" in html
    assert oferta.ok + oferta.no + oferta.ne + oferta.ei + oferta.df + oferta.pe == 12 - 3
    assert response.context["columns"][0]["count"] == 9
    assert "No aplica" in html[html.index("<tbody>"):html.index("<tfoot>")]
    assert "No aplica" not in html[html.index("<tfoot>"):html.index("</tfoot>")]


def test_un_tecnico_con_cita_no_repite_el_renglon(client, caso_varios_en_curso):
    """La fila técnica lee su renglón una sola vez: lo que dice la cita del pliego."""
    caso = caso_varios_en_curso
    entrar(client, caso.user)
    html = client.get(url_de(caso.procedure)).content.decode()
    assert "Renglón 1 · 1." not in html
    # La oración del pliego (T-379): la primera línea es el renglón, sin repetir «1. RENGLÓN N° 1 -».
    assert re.search(r"<span class=\"cu-num\">6\.</span> <span class=\"rq\"><span class=\"rq-o\">"
                     r"<span class=\"rq-texto\">Renglón 1 · RESMA DE PAPEL A4", html)
    assert "RENGLÓN N° 1 - RESMA" not in html.split('<span class="cu-num">6.</span>')[1][:400]
