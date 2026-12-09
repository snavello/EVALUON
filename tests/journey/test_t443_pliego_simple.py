"""«Pliego y matriz» en la vista simple (feature 031, T-443; REQ-229, REQ-231, REQ-232). Procedimiento
INVENTADO de las fixtures de `tests/assessment` y del Portal de `test_s2_t338` (P4)."""

import datetime
import re
from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.urls import reverse
from django.utils import timezone

from evaluon.journey import control_pliego, cuenta, memo, pliego_simple
from evaluon.tenders.models import Consequence, Procedure, Requirement
from evaluon.tenders.services import validation
from tests.journey.proceso.test_portada import entrar
from tests.journey.temas.test_s2_matriz import two_versions  # noqa: F401  (fixture)
from tests.journey.temas.test_s2_t338 import listed  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db

HIDDEN = ("quitado", "sugerido")


def pestana(client, procedure, query=""):
    respuesta = client.get(reverse("expedientes:pliego", args=[procedure.pk]) + query)
    assert respuesta.status_code == 200
    return respuesta.content.decode()


def portada(client, procedure):
    respuesta = client.get(reverse("expedientes:portada", args=[procedure.pk]))
    assert respuesta.status_code == 200
    return respuesta.content.decode()


def simple(html):
    """Lo que abre la pestaña: de «Qué hay cargado» a los accesos directos (sin los detalles)."""
    return html[html.index('id="pl-cargado"'):html.index('id="detalles"')]


def texto(fragmento):
    return " ".join(re.sub(r"<[^>]+>", " ", fragmento).split())


def numeros(html, ident):
    """Los números grandes (`rv-n`) del bloque `ident`, en orden."""
    inicio = html.index(f'id="{ident}"')
    return [int(n) for n in re.findall(r'class="rv-n[^"]*"[^>]*>(\d+)<', html[inicio:inicio + 6000])]


def filas_de_la_matriz(html):
    return len(re.findall(r'<tr class="fila-req" data-numero="(\d+)"', html))


def validada_con_clase_no_evaluada(two_versions, evaluador):
    """Pasa un requisito del borrador a «posterior a la adjudicación» (no se evalúa contra las ofertas) y
    lo valida: es la versión vigente (una versión validada no cambia). Devuelve la versión."""
    draft, _ = two_versions
    req = draft.requirements.exclude(state__in=HIDDEN).order_by("number").first()
    Requirement.objects.filter(pk=req.pk).update(applicability="posterior")
    for requisito in draft.requirements.exclude(state__in=HIDDEN):
        if not requisito.consequences.filter(chosen=True).exists():
            Consequence.objects.create(
                requirement=requisito, consequence_type="desestimacion", grounds=[],
                origin="persona", chosen=True, chosen_by=evaluador, chosen_at=timezone.now(),
                chosen_note="El pliego desestima sin subsanar.")
    return validation.validate(evaluador, draft.pk)


def test_req229_los_bloques_y_su_orden_sin_mosaicos(client, procedure, matrix, evaluator_user):
    """REQ-229: qué hay cargado, requisitos y accesos directos, en ese orden y sin el tablero de mosaicos."""
    entrar(client, evaluator_user)
    html = pestana(client, procedure)
    orden = [html.index(f'id="{i}"') for i in ("pl-cargado", "pl-requisitos", "rv-accesos", "detalles")]
    assert orden == sorted(orden)
    assert 'class="tile ' not in html and 'class="board"' not in html
    assert "Qué hay cargado" in html and ">Requisitos</h2>" in html and "Accesos directos" in html


def test_req229_los_numeros_son_los_de_la_cuenta_y_los_de_la_matriz(
        client, procedure, two_versions, evaluator_user):  # noqa: F811
    """REQ-229, REQ-225: total, «se evalúan» y «no se evalúan» salen de la cuenta y son los de la matriz."""
    draft = validada_con_clase_no_evaluada(two_versions, evaluator_user)
    entrar(client, evaluator_user)
    html = pestana(client, procedure)
    with memo.scope():
        cuenta_ = cuenta.of_procedure(evaluator_user, procedure)
    firmes = draft.requirements.exclude(state__in=HIDDEN).count()
    total, evalua, no_evalua = numeros(html, "pl-r-1")[0], numeros(html, "pl-r-2")[0], numeros(
        html, "pl-r-3")[0]
    assert (total, evalua, no_evalua) == (cuenta_.requisitos.total, cuenta_.requisitos.se_evaluan,
                                          cuenta_.requisitos.no_se_evaluan)
    assert total == firmes and no_evalua == 1 and evalua == firmes - 1
    assert "Versión 2 de la matriz · Validada el" in texto(simple(html))


def test_req229_un_borrador_mas_nuevo_se_avisa_y_no_cambia_los_numeros(
        client, procedure, two_versions, evaluator_user):  # noqa: F811
    """REQ-229: si hay una versión en revisión, los números siguen siendo los de la vigente (la validada)
    y la pantalla lo dice; «Validar la matriz» sigue siendo un acceso directo."""
    entrar(client, evaluator_user)
    arriba = texto(simple(pestana(client, procedure)))
    assert "Versión 1 de la matriz · Validada el" in arriba
    assert "Hay una versión 2 en revisión: todavía no se usa para evaluar" in arriba


def test_req229_una_matriz_validada_dice_quien_y_cuando(client, procedure, matrix, evaluator_user):
    """REQ-229: la versión vigente y que está validada, con la fecha."""
    entrar(client, evaluator_user)
    arriba = texto(simple(pestana(client, procedure)))
    assert "Versión 1 de la matriz · Validada el" in arriba

def test_req229_la_suma_por_tipo_es_el_total_que_tiene_al_lado(
        client, procedure, two_versions, evaluator_user):  # noqa: F811
    """REQ-229: el desglose por tipo suma el total de la matriz (no los que se evalúan) y lo dice."""
    draft = validada_con_clase_no_evaluada(two_versions, evaluator_user)
    entrar(client, evaluator_user)
    html = pestana(client, procedure)
    total = numeros(html, "pl-r-1")[0]
    por_tipo = numeros(html, "pl-tipos")[:3]
    assert sum(por_tipo) == total
    assert f"Por tipo, sobre los {total} de la matriz" in html
    with memo.scope():
        c = cuenta.of_procedure(evaluator_user, procedure).requisitos
    assert sum(c.por_tipo_total.values()) == c.total
    assert sum(c.por_tipo.values()) == c.se_evaluan == c.total - 1  # lo anterior de la cuenta no cambia


def test_req231_cada_numero_lleva_a_un_listado_con_esa_cantidad_de_filas(
        client, procedure, two_versions, evaluator_user):  # noqa: F811
    """REQ-231: tocar un número de requisitos abre la matriz filtrada, con tantas filas como el número."""
    draft = validada_con_clase_no_evaluada(two_versions, evaluator_user)
    entrar(client, evaluator_user)
    html = pestana(client, procedure)
    enlaces = re.findall(r'<a class="rv-n" href="([^"]*pliego/[^"]*\?[^"#]*)#s2-matriz"', html)
    assert len(enlaces) >= 5  # se evalúan, no se evalúan y los tipos
    for consulta in enlaces:
        esperado = int(re.search(rf'href="[^"]*{re.escape(consulta)}#s2-matriz"[^>]*>(\d+)<',
                                 html).group(1))
        filtrada = pestana(client, procedure, "?" + consulta.split("?", 1)[1])
        assert filas_de_la_matriz(filtrada) == esperado, consulta
        assert 'id="x-d-s2-matriz" open' in filtrada


def test_req229_el_portal_lista_mas_de_lo_cargado_y_portada_y_pestana_lo_dicen_igual(
        client, procedure, matrix, listed, evaluator_user):
    """REQ-229: «1 cargado; el Portal lista 3: faltan 2», con «Tomar del Portal», en los dos lugares."""
    entrar(client, evaluator_user)
    frase = "Pliego, 0 anexos, 0 circulares; el Portal lista 3: faltan 2"
    html = pestana(client, procedure)
    bloque = html[html.index('id="pl-documentos"'):html.index('id="pl-requisitos"')]
    assert frase in texto(bloque)
    assert ">Tomar del Portal</a>" in bloque and "1 documento del pliego" in texto(bloque)
    assert "1 de 3 documentos" not in html
    inicio = portada(client, procedure)
    assert frase in texto(inicio[inicio.index('id="rv-cargado"'):])
    assert numeros(inicio, "rv-cargado")[0] == numeros(html, "pl-documentos")[0] == 1
    # El paso 1 del proceso dice lo mismo del Portal.
    assert "el Portal lista 3: faltan 2" in texto(inicio[inicio.index("pr-dato"):])


def test_req229_sin_faltantes_no_hay_frase_del_portal_ni_boton(client, procedure, matrix,
                                                              evaluator_user):
    """REQ-229: si el Portal no lista más de lo cargado, la frase y su botón no aparecen."""
    entrar(client, evaluator_user)
    html = pestana(client, procedure)
    bloque = html[html.index('id="pl-documentos"'):html.index('id="pl-requisitos"')]
    assert "el Portal lista" not in bloque and "Tomar del Portal" not in bloque


def test_req232_nada_operativo_arriba(client, procedure, matrix, evaluator_user):
    """REQ-232: ni avisos de procesos terminados, ni pasadas, ni plazos vencidos en la vista simple."""
    entrar(client, evaluator_user)
    arriba = texto(simple(pestana(client, procedure))).lower()
    for operativo in ("terminó", "pasada", "etapa", "vencid", "venció", "en cola", "en curso"):
        assert operativo not in arriba, operativo


def test_req229_las_acciones_de_siempre_siguen_alcanzables(
        client, procedure, two_versions, evaluator_user):  # noqa: F811
    """REQ-229: subir, tomar del Portal, validar, historial y versiones siguen en sus detalles, y cada
    acceso directo apunta a algo que está en la pantalla."""
    entrar(client, evaluator_user)
    html = pestana(client, procedure)
    for ident in ("d-s2-documentos", "d-s2-matriz", "s2-subir", "validar", "s2-versiones",
                  "s2-documentos", "s2-matriz"):
        assert f'id="{ident}"' in html, ident
    accesos = html[html.index('id="rv-accesos"'):html.index('id="detalles"')]
    nombres = re.findall(r'<a class="btn secundario" href="([^"]*)">([^<]*)</a>', accesos)
    assert [n for _, n in nombres if n] == list(dict.fromkeys(n for _, n in nombres))  # sin repetir
    esperados = ("Ver el pliego", "Ver la matriz", "Documentos", "Subir archivo", "Tomar del Portal",
                 "Subir una circular", "Validar la matriz", "Cuadro de cumplimiento", "Más detalle")
    for nombre in esperados:
        assert nombre in [n for _, n in nombres], nombre
    for destino, nombre in nombres:
        if destino.startswith("#"):
            assert f'id="{destino[1:]}"' in html, (nombre, destino)
    assert 'id="mas-detalle"' in html and 'id="d-hay-falta"' in html


def test_req229_sin_matriz_lo_dice_y_ofrece_pedir_la_propuesta(client, evaluator_user):
    """REQ-229: sin pliego ni matriz no hay cifras inventadas: la pestaña lo dice, con el cero a la vista."""
    vacio = Procedure.objects.create(
        number="PLIEGO-VACIO-1", procedure_type="Licitación pública", subject="Inventado",
        authorization_date=datetime.date(2025, 3, 3), created_by=evaluator_user)
    entrar(client, evaluator_user)
    html = pestana(client, vacio)
    assert "Sin pliego cargado" in simple(html) and "0 documentos del pliego" in simple(html)
    assert "Todavía no hay una matriz de requisitos" in simple(html)
    assert "Todavía no hay una matriz de requisitos" in simple(html)
    assert 'id="pl-r-1"' not in html


def test_req229_se_lee_sin_javascript_ni_estilos_en_linea(client, procedure, matrix, evaluator_user):
    """La vista simple no lleva scripts ni estilos en línea; los accesos son enlaces."""
    entrar(client, evaluator_user)
    arriba = simple(pestana(client, procedure))
    assert "<script" not in arriba and "style=" not in arriba and "onclick" not in arriba


def correr(caso_pk, usuario):
    salida = StringIO()
    call_command("controlar_numeros", str(caso_pk), "--usuario", usuario.username, stdout=salida)
    return salida.getvalue()


def test_req231_el_comando_controla_la_pestana_y_no_encuentra_diferencias(
        procedure, two_versions, evaluator_user):  # noqa: F811
    """REQ-231: los controles de «Pliego y matriz» corren y coinciden."""
    validada_con_clase_no_evaluada(two_versions, evaluator_user)
    salida = correr(procedure.pk, evaluator_user)
    assert "0 diferencias" in salida and "DIFERENCIA" not in salida
    for linea in ("Documentos del pliego", "Requisitos en la matriz", "Requisitos que se evalúan",
                  "Requisitos que no se evalúan", "Suma por tipo contra el total",
                  "Documentos del pliego: número", "Documentos del pliego: frase distinta"):
        assert linea in salida, linea


def test_req231_el_comando_detecta_una_diferencia_sembrada(procedure, matrix, evaluator_user,
                                                           monkeypatch):
    """REQ-231: si el listado de «se evalúan» da otra cantidad, el comando termina con error."""
    original = control_pliego._contar

    def sembrada(modulo, filas, url):
        n = original(modulo, filas, url)
        return n + 1 if "clase=evalua" in url else n

    monkeypatch.setattr(control_pliego, "_contar", sembrada)
    salida = StringIO()
    with pytest.raises(CommandError):
        call_command("controlar_numeros", str(procedure.pk), "--usuario", evaluator_user.username,
                     stdout=salida)
    assert "Requisitos que se evalúan" in salida.getvalue() and "DIFERENCIA" in salida.getvalue()


def test_req229_la_frase_de_documentos_es_una_sola(procedure, matrix, listed, evaluator_user):
    """La frase de la portada, del paso 1 y de la pestaña sale de `pliego_simple.frase_documentos`."""
    with memo.scope():
        d = cuenta.of_procedure(evaluator_user, procedure).docs_pliego
    assert (d.listados, d.faltan) == (3, 2)
    assert pliego_simple.frase_documentos(d) == "Pliego, 0 anexos, 0 circulares; el Portal lista 3: faltan 2"
