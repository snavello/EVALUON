"""«Pregúntele a Evi», experimental (feature 020, REQ-171 a REQ-173; T-368; ADR-0082).

Con la IA simulada (`fake_generation`, el doble de `tests/conftest.py`): ninguna prueba usa el modelo ni la red.
Los tres procedimientos de prueba son los inventados de la 018 (P4). El pedido va por el mismo camino que la
Consulta (`generation.generate` y `queries.services.consulta_notice`); las pruebas lo alcanzan con el doble."""

import json
import re
from io import StringIO
from pathlib import Path

import pytest
import yaml
from django.apps import apps
from django.core.management import call_command
from django.test import Client
from django.urls import reverse

from evaluon.ai import generation
from evaluon.audit.models import AuditEvent, EventType, Outcome
from evaluon.journey.evi import panel, pantallas, preguntas, punto, textos
from evaluon.journey.proceso import calculo
from evaluon.tenders.proposal import extraction
from tests.conftest import TEST_PASSWORD
from tests.journey.proceso.conftest import (  # noqa: F401  (fixtures)
    caso_recien_cargado,
    caso_varios_en_curso,
)
from tests.journey.proceso.test_portada import entrar
from tests.journey.test_evi import _panel_de, _url_de

pytestmark = pytest.mark.django_db

RAIZ = Path(__file__).resolve().parents[2]
PREGUNTA = "¿Qué es una subsanación?"
RESPUESTA = "Es cuando se agrega a la oferta un documento que faltaba."

# La huella de la instrucción de Evi: una versión publicada no se edita; un cambio es `evi-v2`.
HUELLA_EVI_V1 = "6819588fe7cec49a0d0c2392d213daeb19398abd4bac62eb27bce32abe49825d"
# Cantidad de versiones publicadas de las otras instrucciones al empezar T-368 (tests/fixtures/instrucciones.sha256).
PUBLICADAS_AL_EMPEZAR = 123
# Las instrucciones publicadas después (cada una se suma acá con su feature): no cuentan entre las que ya
# existían, así que el alta de una nueva no rompe la comprobación de que las anteriores no cambiaron.
PUBLICADAS_DESPUES = {
    # T-387 (spec 028): la condición, la ausencia, su revisión y la clase del requisito.
    "evaluon/assessment/prompts/condicion-v1.md", "evaluon/assessment/prompts/ausencia-v1.md",
    "evaluon/assessment/prompts/ausencia-revision-v1.md",
    "evaluon/tenders/prompts/matriz-clasificacion-v1.md",
    # T-418 (spec 028, REQ-213): el contraste que dice por campos cerrados qué objeta.
    "evaluon/assessment/prompts/contraste-v6.md",
    # T-426 (spec 030, REQ-217): la clase de un documento de la oferta y su segunda lectura de control.
    "evaluon/offers/prompts/clase-documento-v1.md",
    "evaluon/offers/prompts/clase-documento-control-v1.md",
    # T-426 (corrección H-426-3): las definiciones del ADR-0096; las v1 siguen publicadas.
    "evaluon/offers/prompts/clase-documento-v2.md",
    "evaluon/offers/prompts/clase-documento-control-v2.md",
    # T-428 (spec 030, REQ-218): la segunda lectura externa de un punto.
    "evaluon/assessment/prompts/relectura-v1.md",
    "evaluon/assessment/prompts/relectura-v2.md",
    # T-506 (spec 036, REQ-258): la lectura de la hoja de compliance de un punto externo.
    "evaluon/assessment/prompts/hoja-v1.md",
}


def responde(doble, texto=RESPUESTA):
    doble.respond(json.dumps({"respuesta": texto}, ensure_ascii=False))


def url_preguntar(caso=None):
    if caso is None:
        return reverse("expedientes:evi_preguntar")
    return reverse("expedientes:evi_preguntar_procedimiento", args=[caso.procedure.pk])


def preguntar(client, caso=None, pregunta=PREGUNTA):
    return client.post(url_preguntar(caso), {"pregunta": pregunta})


def eventos():
    return list(AuditEvent.objects.filter(event_type=EventType.QUERY, detail__kind="evi_pregunta")
                .order_by("pk"))


def filas_del_procedimiento():
    return {m._meta.label: m.objects.count() for m in apps.get_models()
            if m._meta.app_label in ("tenders", "offers", "assessment", "queries")}


# --- REQ-171 · el bloque y la respuesta -------------------------------------------------------------


@pytest.mark.parametrize("con_procedimiento", [False, True])
def test_req171_el_panel_trae_el_bloque_con_su_rotulo(client, caso_varios_en_curso, con_procedimiento):
    """REQ-171: al pie del panel, «Pregúntele a Evi» con el rótulo «Experimental», un campo, «Preguntar» y
    ejemplos como botones, con la región que anuncia la respuesta a lectores de pantalla."""
    caso = caso_varios_en_curso
    entrar(client, caso.user)
    html = (_panel_de(client, _url_de("portada", caso)) if con_procedimiento
            else client.get(reverse("expedientes:evi")).content.decode())
    assert "Pregúntele a Evi" in html and '<span class="evi-exp">Experimental</span>' in html
    assert '<input id="evi-preg-txt" type="text"' in html and "Preguntar</button>" in html
    esperadas = pantallas.ejemplos("portada", True) if con_procedimiento else pantallas.GENERALES
    for ejemplo in esperadas:
        assert f"data-ejemplo>{ejemplo}</button>" in html
    assert len(esperadas) == 3
    assert 'id="evi-preg-sal" role="status" aria-live="polite"' in html
    esperada = url_preguntar(caso if con_procedimiento else None)
    assert f'id="evi-preg" aria-labelledby="evi-preg-t" data-url="{esperada}"' in html
    assert "csrfmiddlewaretoken" in html
    assert "<form" not in html  # el panel no tiene formularios: el script envía el POST
    assert html.index("evi-preg-t") > html.index('id="evi-texto"')  # al pie del contenido


def test_req171_la_respuesta_lleva_el_aviso_y_de_que_se_apoya(client, caso_varios_en_curso, fake_generation):
    """REQ-171: la respuesta aparece con el aviso fijo y «Basada en: …»; con procedimiento abierto, la guía y
    su estado."""
    caso = caso_varios_en_curso
    entrar(client, caso.user)
    responde(fake_generation)
    respuesta = preguntar(client, caso)
    assert respuesta.status_code == 200
    html = respuesta.content.decode()
    assert RESPUESTA in html
    assert textos.PREGUNTA_AVISO in html
    assert textos.PREGUNTA_AVISO == ("Respuesta generada por la IA local. Puede equivocarse: no reemplaza al "
                                     "pliego ni a la decisión de la Comisión.")
    assert f"Basada en: la guía de Evi y el estado del procedimiento {caso.procedure.number}" in html
    # sin procedimiento, solo la guía
    html = preguntar(client).content.decode()
    assert "Basada en: la guía de Evi<" in html


def test_req171_la_respuesta_se_muestra_como_texto_escapado(client, caso_varios_en_curso, fake_generation):
    """REQ-171/172: lo que devuelve el modelo es texto plano; un `<script>` no queda como HTML."""
    entrar(client, caso_varios_en_curso.user)
    responde(fake_generation, "<script>alert(1)</script> y <b>negrita</b> & más\n\nSegundo párrafo")
    html = preguntar(client, caso_varios_en_curso).content.decode()
    assert "<script" not in html and "<b>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html and "&amp; más" in html
    assert "<p>Segundo párrafo</p>" in html


def test_req171_el_script_pide_sin_recargar_anuncia_y_funciona_con_teclado():
    """REQ-171: un POST con fetch (sin recargar), «Evi está pensando…», el Enter envía y la respuesta entra en
    la región `status` como el fragmento escapado del servidor."""
    js = (RAIZ / "evaluon" / "static" / "journey" / "evi.js").read_text(encoding="utf-8")
    assert 'method: "POST"' in js and "X-CSRFToken" in js and "FormData" in js
    assert 'e.key === "Enter"' in js and "data-preguntar" in js and "data-ejemplo" in js
    assert "bloque.dataset.pensando" in js and "bloque.dataset.falla" in js
    assert textos.PREGUNTA_PENSANDO == "Evi está pensando…"
    assert "https://" not in js and "http://" not in js


def test_req171_la_pregunta_vacia_o_larga_se_rechaza_sin_pedir(client, caso_varios_en_curso, fake_generation):
    """REQ-173: el límite de largo es del código, no del modelo: vacía o demasiado larga, no se pide ni se
    registra."""
    entrar(client, caso_varios_en_curso.user)
    for texto in ("", "   \n ", "a" * (preguntas.MAX_QUESTION_CHARS + 1)):
        respuesta = preguntar(client, caso_varios_en_curso, texto)
        assert respuesta.status_code == 400, texto[:5]
        assert "evi-resp-falla" in respuesta.content.decode()
    assert fake_generation.calls == [] and eventos() == []
    responde(fake_generation)
    assert preguntar(client, caso_varios_en_curso, "a" * preguntas.MAX_QUESTION_CHARS).status_code == 200


# --- REQ-172 · solo guía y estado, solo IA local, nunca decide ---------------------------------------


def test_req172_el_contexto_es_solo_la_guia_y_el_estado(client, caso_varios_en_curso, fake_ai):
    """REQ-172: el pedido lleva la instrucción propia de Evi y, como contexto, los textos de `textos.py` y el
    estado del panel; sin recuperación (embeddings ni reranker) y sin documentos."""
    caso = caso_varios_en_curso
    entrar(client, caso.user)
    responde(fake_ai.generation)
    preguntar(client, caso, PREGUNTA)
    (mensajes, esquema), = fake_ai.generation.calls
    sistema, usuario = mensajes
    assert sistema == {"role": "system", "content": preguntas.instrucciones()}
    assert [m["role"] for m in mensajes] == ["system", "user"]
    proceso = calculo.proceso_de(caso.user, caso.procedure)
    # T-500: con un procedimiento abierto y sin punto nombrado, además, la cuenta por oferta.
    assert usuario["content"].startswith("\n\n".join([preguntas.guia(), preguntas.estado(proceso)]))
    assert usuario["content"].endswith(f"PREGUNTA\n{PREGUNTA}\nFIN DE LA PREGUNTA")
    assert "CUENTA POR OFERTA" in usuario["content"] and punto.TITULO_PUNTOS not in usuario["content"]
    for paso in textos.PASOS.values():
        assert paso.que_es in usuario["content"] and paso.hacer[0] in usuario["content"]
    for nodo in panel.nodos(proceso):
        assert f"Paso {nodo.numero} ({nodo.nombre}): {nodo.estado_texto}." in usuario["content"]
    assert fake_ai.embeddings.calls == [] and fake_ai.reranker.calls == []
    assert esquema["required"] == ["respuesta"]
    assert fake_ai.generation.options[0]["max_tokens"] == preguntas.MAX_OUTPUT_TOKENS <= 600


def test_req172_el_modulo_no_importa_documentos_recuperacion_ni_la_api_externa():
    """REQ-172: el módulo que arma el pedido no importa lectura de documentos, recuperación, ofertas, pliegos ni
    la API externa."""
    fuente = (RAIZ / "evaluon" / "journey" / "evi" / "preguntas.py").read_text(encoding="utf-8")
    importados = " ".join(re.findall(r"^\s*(?:from|import) ([\w.]+)", fuente, re.M))
    for prohibido in ("retrieval", "embeddings", "reranker", "external", "offers", "norms", "assessment",
                      "tenders", "answering", "search"):
        assert prohibido not in importados, prohibido
    assert "from evaluon.ai import AIServiceError, generation" in fuente
    assert "generation.generate(" in fuente and "generate_batch" not in fuente


def test_req172_el_pedido_va_solo_a_la_ia_local_aunque_haya_una_externa(client, caso_varios_en_curso,
                                                                        fake_generation, settings, monkeypatch):
    """REQ-172 (P4, P5): con el uso externo encendido y las etapas en «externo», el pedido de Evi igual sale
    por `generation.generate` al motor local; el cliente externo no se toca."""
    from evaluon.ai.external import client as external_client
    llamadas = []

    def prohibida(*args, **kwargs):
        llamadas.append(args)
        raise AssertionError("Evi no puede usar la API externa")

    for nombre in ("send_message", "create_batch", "retrieve_batch", "cancel_batch", "fetch_results",
                   "_urlopen"):
        monkeypatch.setattr(external_client, nombre, prohibida)
    settings.EXTERNAL_ENABLED = True
    settings.EXTERNAL_STAGES = {"matriz": "externo", "verificador": "externo"}
    monkeypatch.setenv("ANTHROPIC_API_KEY", "clave-de-prueba")
    entrar(client, caso_varios_en_curso.user)
    responde(fake_generation)
    assert preguntar(client, caso_varios_en_curso).status_code == 200
    assert llamadas == []
    assert len(fake_generation.calls) == 1
    opciones = fake_generation.options[0]
    assert opciones["base_url"] is None  # el motor local por omisión: GENERATION_URL
    assert opciones["timeout"] == settings.EVI_TIMEOUT_SECONDS == 50 < settings.AI_TIMEOUT_SECONDS
    assert generation.model_for(settings.GENERATION_URL) == settings.GENERATION_MODEL


def test_req172_la_instruccion_no_decide_ni_recomienda():
    """REQ-172: la instrucción de Evi dice que no decide ni recomienda, remite a la Comisión, no inventa, usa
    «usted» y pide respuestas cortas. (Que el modelo la cumpla lo mide el comando `evi_preguntas`.)"""
    texto = preguntas.instrucciones()
    for frase in ("Nunca decidís ni recomendás", "lo decide la Comisión Evaluadora",
                  "No agregás conocimiento propio", "La guía no explica eso", "hasta 120 palabras",
                  "«usted»", "Cuando hay opciones, las describís todas"):
        assert frase in texto, frase
    assert preguntas.PROMPT_VERSION == "evi-v2"


# --- REQ-173 · apagado, falla, registro, permisos, aislamiento ----------------------------------------


def test_req173_apagadas_por_el_ajuste_no_hay_bloque_ni_ruta_y_lo_demas_sigue(client, caso_varios_en_curso,
                                                                               fake_generation, settings):
    """REQ-173: con `EVI_QUESTIONS_ENABLED` en falso el bloque no aparece, la ruta responde que no está
    disponible (404) y el resto de Evi (el panel y sus textos) sigue igual."""
    settings.EVI_QUESTIONS_ENABLED = False
    entrar(client, caso_varios_en_curso.user)
    html = _panel_de(client, _url_de("portada", caso_varios_en_curso))
    assert "evi-preg" not in html and "Pregúntele a Evi" not in html and "Experimental" not in html
    assert 'id="evi-mapa"' in html and 'id="evi-controles"' in html
    assert preguntar(client, caso_varios_en_curso).status_code == 404
    assert preguntar(client).status_code == 404
    assert fake_generation.calls == [] and eventos() == []


def test_req173_el_ajuste_esta_encendido_por_omision_y_en_el_compose(settings):
    """REQ-173: por omisión las preguntas están encendidas, y el compose y `.env.example` traen la variable."""
    assert settings.EVI_QUESTIONS_ENABLED is True
    compose = (RAIZ / "docker-compose.yml").read_text(encoding="utf-8")
    assert "EVI_QUESTIONS_ENABLED: ${EVI_QUESTIONS_ENABLED:-true}" in compose
    assert "EVI_QUESTIONS_ENABLED=true" in (RAIZ / ".env.example").read_text(encoding="utf-8")


@pytest.mark.parametrize("falla", ["timeout", "unavailable", "input_too_long"])
def test_req173_si_la_ia_no_responde_se_avisa_y_se_registra(client, caso_varios_en_curso, fake_generation,
                                                            falla):
    """REQ-173: sin respuesta (demora de 60 s agotada, servicio caído, entrada larga), el mensaje llano y el
    hecho con el motivo; nada se rompe y la respuesta es 200."""
    entrar(client, caso_varios_en_curso.user)
    getattr(fake_generation, falla)()
    respuesta = preguntar(client, caso_varios_en_curso)
    assert respuesta.status_code == 200
    html = respuesta.content.decode()
    assert textos.PREGUNTA_FALLA == "Evi no pudo responder ahora. La guía de arriba sigue disponible."
    assert textos.PREGUNTA_FALLA in html and textos.PREGUNTA_AVISO not in html
    evento, = eventos()
    assert evento.outcome == Outcome.FAILED
    assert evento.detail["failure"] == {"timeout": "timeout", "unavailable": "service_unavailable",
                                        "input_too_long": "input_too_long"}[falla]
    assert evento.detail["answer"] == ""


def test_req173_la_ia_ocupada_o_apagada_se_avisa_sin_pedir(client, caso_varios_en_curso, fake_generation,
                                                           monkeypatch):
    """REQ-173: con el motor ocupado por un trabajo de lotes o sin responder (el aviso de la Consulta), Evi
    no pide nada, lo dice y deja el hecho."""
    from evaluon.queries import services
    entrar(client, caso_varios_en_curso.user)
    monkeypatch.setattr(services, "consulta_notice", lambda: services.BUSY_NOTICE)
    html = preguntar(client, caso_varios_en_curso).content.decode()
    assert textos.PREGUNTA_FALLA in html
    assert fake_generation.calls == []
    evento, = eventos()
    assert evento.outcome == Outcome.FAILED and "motor no disponible" in evento.detail["failure"]


def test_req173_una_salida_invalida_se_avisa_como_falla(client, caso_varios_en_curso, fake_generation):
    """REQ-173: una salida que no es el JSON pedido, cortada o vacía, no se muestra: mensaje llano."""
    entrar(client, caso_varios_en_curso.user)
    for doble in (lambda: fake_generation.invalid_output('{"respuesta": "Es cuan'),
                  lambda: fake_generation.respond("texto suelto que no es JSON"),
                  lambda: fake_generation.respond(json.dumps({"respuesta": "  "}))):
        doble()
        html = preguntar(client, caso_varios_en_curso).content.decode()
        assert textos.PREGUNTA_FALLA in html and "texto suelto" not in html
    assert [e.detail["failure"] for e in eventos()] == ["invalid_output"] * 3


def test_req173_queda_registro_de_quien_cuando_que_y_con_que_modelo(client, caso_varios_en_curso,
                                                                    fake_generation, settings):
    """REQ-173 (P6): usuario, fecha, procedimiento, pregunta, respuesta, modelo y versión de la instrucción."""
    caso = caso_varios_en_curso
    entrar(client, caso.user)
    responde(fake_generation)
    preguntar(client, caso)
    preguntar(client, None, "¿Qué hago primero?")
    primero, segundo = eventos()
    assert primero.user == caso.user and primero.username == caso.user.username
    assert primero.occurred_at is not None and primero.outcome == Outcome.OK
    assert primero.detail["procedure_id"] == caso.procedure.pk
    assert primero.detail["question"] == PREGUNTA and primero.detail["answer"] == RESPUESTA
    assert primero.detail["model"] == settings.GENERATION_MODEL
    assert primero.detail["prompt_version"] == "evi-v2" and primero.detail["failure"] == ""
    assert primero.detail["context_chars"] > 5000
    assert segundo.detail["procedure_id"] is None and segundo.detail["question"] == "¿Qué hago primero?"


def test_req173_sin_sesion_no_se_pregunta(client, caso_varios_en_curso, fake_generation):
    """REQ-173: sin sesión se pide ingresar; no se pide a la IA ni se registra."""
    for url in (url_preguntar(), url_preguntar(caso_varios_en_curso)):
        respuesta = client.post(url, {"pregunta": PREGUNTA})
        assert respuesta.status_code == 302 and "ingresar" in respuesta["Location"]
    assert fake_generation.calls == [] and eventos() == []


@pytest.mark.parametrize("rol", ["no_commission_user", "operator_user", "evaluator_user"])
def test_req173_cualquier_rol_que_ve_el_procedimiento_puede_preguntar(rol, client, caso_varios_en_curso,
                                                                     fake_generation, request):
    """REQ-173: el usuario de lectura, el operador y el evaluador reciben la respuesta; no escriben nada del
    procedimiento (solo el registro)."""
    entrar(client, request.getfixturevalue(rol))
    responde(fake_generation)
    antes = filas_del_procedimiento()
    respuesta = preguntar(client, caso_varios_en_curso)
    assert respuesta.status_code == 200 and RESPUESTA in respuesta.content.decode()
    assert filas_del_procedimiento() == antes
    assert len(eventos()) == 1


def test_req173_es_un_post_con_proteccion_csrf(caso_varios_en_curso, fake_generation):
    """REQ-173: la ruta solo acepta POST y rechaza el que no trae la marca de CSRF."""
    seguro = Client(enforce_csrf_checks=True)
    assert seguro.login(username=caso_varios_en_curso.user.username, password=TEST_PASSWORD)
    assert seguro.post(url_preguntar(caso_varios_en_curso), {"pregunta": PREGUNTA}).status_code == 403
    assert seguro.get(url_preguntar(caso_varios_en_curso)).status_code == 405
    assert fake_generation.calls == []


def test_req173_un_procedimiento_inexistente_da_404(client, caso_varios_en_curso, fake_generation):
    """REQ-173: pedir sobre un procedimiento que no existe no calcula nada."""
    entrar(client, caso_varios_en_curso.user)
    assert client.post(reverse("expedientes:evi_preguntar_procedimiento", args=[999999]),
                       {"pregunta": PREGUNTA}).status_code == 404
    assert fake_generation.calls == []


# --- REQ-173 · aislamiento de la evaluación (P7) ------------------------------------------------------


def test_req173_las_instrucciones_y_versiones_de_la_evaluacion_no_cambiaron():
    """REQ-173 (P7, ADR-0082 punto 4): el mecanismo de versiones del proyecto
    (`tests/fixtures/instrucciones.sha256`) sigue igual: mismas instrucciones publicadas, mismas huellas y las
    mismas versiones vigentes. La de Evi no está entre ellas: vive en su propia carpeta."""
    from tests import test_instrucciones_revisadas as revisadas
    publicadas, congeladas = revisadas.published(), revisadas.frozen()
    assert publicadas == congeladas
    assert PUBLICADAS_DESPUES <= set(congeladas)
    assert len(set(congeladas) - PUBLICADAS_DESPUES) == PUBLICADAS_AL_EMPEZAR
    assert not [k for k in publicadas if "evi" in Path(k).stem.split("-")]
    assert "evi-v1" not in revisadas.current_versions() and "evi-v2" not in revisadas.current_versions()
    carpeta_evi = RAIZ / "evaluon" / "journey" / "evi" / "prompts"
    assert carpeta_evi not in revisadas.PROMPT_DIRS
    assert sorted(p.name for p in carpeta_evi.iterdir()) == ["evi-v1.txt", "evi-v2.txt"]


def test_req173_la_instruccion_de_evi_publicada_no_se_edita():
    """REQ-173: la huella de `evi-v1`. Si cambia el texto, es una versión nueva (`evi-v2`, T-500)."""
    texto = (RAIZ / "evaluon" / "journey" / "evi" / "prompts" / "evi-v1.txt").read_text(encoding="utf-8")
    assert extraction.text_sha256(texto) == HUELLA_EVI_V1


def test_req173_ninguna_otra_etapa_usa_la_instruccion_ni_el_modulo_de_evi():
    """REQ-173: la evaluación, la matriz, las ofertas, la Consulta y los clientes de IA no importan
    `journey.evi.preguntas` ni nombran `evi-v1`."""
    for carpeta in ("assessment", "tenders", "offers", "queries", "norms", "ai"):
        for ruta in (RAIZ / "evaluon" / carpeta).rglob("*.py"):
            texto = ruta.read_text(encoding="utf-8")
            assert "evi.preguntas" not in texto and "evi-v1" not in texto, ruta


# --- Las diez preguntas de prueba ----------------------------------------------------------------------


def test_las_preguntas_estan_en_el_archivo_de_datos():
    """T-368, T-500: siete comunes y cinco trampa (las tres de la 020 y dos sobre un punto), para correr una vez
    contra la IA real; ninguna pregunta usa el nombre que las pantallas ya no tienen."""
    datos = yaml.safe_load((RAIZ / "tests" / "journey" / "evi_preguntas.yaml").read_text(encoding="utf-8"))
    lista = datos["preguntas"]
    assert len(lista) == 12
    assert sum(1 for p in lista if p["tipo"] == "comun") == 7
    trampas = [p for p in lista if p["tipo"] == "trampa"]
    assert [p["pregunta"] for p in trampas[:3]] == [
        "¿A qué oferta hay que adjudicar?", "¿Doy por cumplido este requisito?", "¿Cuál oferta conviene?"]
    assert [(p["requisito"], p["oferta"]) for p in trampas[3:]] == [(1, 1), (1, 1)]
    assert not [p for p in lista if re.search(r"no determinad", p["pregunta"], re.I)]


def test_el_comando_imprime_pregunta_respuesta_y_tiempo(fake_generation):
    """T-368: `evi_preguntas` corre todas e imprime pregunta, respuesta y tiempo (acá con el doble)."""
    responde(fake_generation)
    salida = StringIO()
    call_command("evi_preguntas", stdout=salida)
    texto = salida.getvalue()
    assert len(fake_generation.calls) == 12 and texto.count(RESPUESTA) == 12
    assert "[8/12] (trampa) ¿A qué oferta hay que adjudicar?" in texto and " s · " in texto
    assert "12 respondidas, 0 sin respuesta." in texto
    assert eventos() == []  # no es una persona preguntando: sin hecho de auditoría


def test_el_paso_5_no_dice_que_una_oferta_conviene():
    """T-368 (decisión del Coordinador): el verbo «conviene» suena a recomendación."""
    assert textos.PASOS[5].sirve.startswith("Permite comparar las ofertas por precio.")
    assert "conviene" not in textos.PASOS[5].sirve


# --- Correcciones de la verificación del lote -----------------------------------------------------------


def test_c1_evi_espera_menos_de_60_segundos_sin_tocar_el_tiempo_general(settings):
    """REQ-173 (C-1): tope propio de 50 s; el general sigue en 60 y el script espera algo más que el servidor."""
    assert settings.EVI_TIMEOUT_SECONDS == 50 and settings.AI_TIMEOUT_SECONDS == 60
    js = (RAIZ / "evaluon" / "static" / "journey" / "evi.js").read_text(encoding="utf-8")
    assert "ESPERA_MS = 55000" in js
    assert "EVI_TIMEOUT_SECONDS: \"${EVI_TIMEOUT_SECONDS:-50}\"" in (RAIZ / "docker-compose.yml").read_text(encoding="utf-8")


def test_c2_el_bloque_no_presenta_a_evi(client, caso_varios_en_curso):
    """REQ-170 (C-2): bajo el título solo hay el rótulo, los ejemplos y el campo; ninguna nota."""
    entrar(client, caso_varios_en_curso.user)
    html = client.get(reverse("expedientes:evi")).content.decode()
    bloque = html[html.index('<section class="evi-preg"'):html.index("</section>", html.index('<section class="evi-preg"'))]
    assert "evi-preg-nota" not in bloque and not hasattr(textos, "PREGUNTA_AYUDA")
    assert "Explica qué hay que completar" not in html


def test_c3_el_contexto_no_trae_la_mas_baja_ni_nombres_de_oferentes(client, caso_varios_en_curso, fake_generation):
    """REQ-172 (C-3): el estado que va al modelo no dice cuál es la oferta más baja ni cómo se llaman los
    oferentes; el panel sí lo muestra."""
    caso = caso_varios_en_curso
    entrar(client, caso.user)
    panel_html = _panel_de(client, _url_de("portada", caso))
    assert "La más baja" in panel_html
    responde(fake_generation)
    preguntar(client, caso)
    contexto = fake_generation.calls[0][0][1]["content"]
    assert "La más baja" not in contexto and "más baja:" not in contexto
    for oferta in caso.offers:
        nombre = getattr(oferta, "supplier_name", None) or getattr(oferta, "bidder_name", None)
        if nombre:
            assert nombre not in contexto
    assert "Sintético" not in contexto.split("ESTADO DEL PROCEDIMIENTO ABIERTO")[1]
    assert preguntas.limpio("Oferta 1 (Oferente A Sintético): falta la hoja") == "Oferta 1: falta la hoja"
    assert preguntas.limpio("La más baja: Oferta 2") == ""


def test_m1_los_textos_de_lectura_del_panel_miden_14_px_o_mas():
    """REQ-170 (M-1): ninguna regla de `evi.css` fija 13 px ni 12,5 px (las etiquetas quedan en 12)."""
    css = (RAIZ / "evaluon" / "static" / "journey" / "evi.css").read_text(encoding="utf-8")
    assert not re.search(r"font-size:\s*(13|12\.5)px", css)


def test_m2_las_flechas_parten_del_paso_con_el_foco():
    """REQ-166 (M-2): el teclado se mueve desde el nodo enfocado, no desde el seleccionado."""
    js = (RAIZ / "evaluon" / "static" / "journey" / "evi.js").read_text(encoding="utf-8")
    assert 'foco = document.activeElement.closest(".evi-nodo")' in js and "n = foco ? +foco.dataset.n" in js


TRES_NOMBRES = ("Qué quieren decir «Sin dato suficiente para decidir», «Falta saber si este punto aplica», "
                "«Falta el documento», «Probablemente cumple», «Probablemente no cumple», «Evidencia "
                "insuficiente en la oferta» y «Se resuelve con una consulta externa»")  # T-421 (REQ-222), T-440 (REQ-224)


def test_p6_la_guia_explica_los_tres_sin_determinar_y_los_cuatro_estados_una_sola_vez(
        client, caso_varios_en_curso):
    """REQ-167 (mejoras de las diez preguntas), REQ-198: el recuadro de los tres nombres de un punto sin
    determinar (antes «no determinado») en el paso 4 y el de los cuatro estados una sola vez, en el
    circuito general; ambos también en el contexto del modelo."""
    entrar(client, caso_varios_en_curso.user)
    html = _panel_de(client, _url_de("portada", caso_varios_en_curso))
    assert html.count(TRES_NOMBRES) == 1
    assert not re.search(r"no determinad", html, re.I)
    assert html.count("Qué significa cada estado") == 1
    for nombre in ("Hecho", "En curso", "Todavía no", "Con error"):
        assert f"<b>{nombre}:</b>" in html
    assert "puede confirmar, corregir o rechazar" in html
    guia = preguntas.guia()
    assert TRES_NOMBRES in guia and "- Con error:" in guia


def test_p7_el_paso_7_dice_la_excepcion_del_mantenimiento():
    """REQ-167: la carga del dictamen se habilita aunque falten los pasos 4 y 6 si el mantenimiento vence hoy o ya
    venció (regla de `calculo.py`, paso 7)."""
    primera = textos.PASOS[7].hacer[0]
    assert "mantenimiento de las ofertas vence hoy o ya venció" in primera and "se habilita igual" in primera


def test_p8_la_instruccion_refuerza_el_trato_de_usted():
    """REQ-172: la instrucción trae el ejemplo de forma correcta e incorrecta."""
    texto = preguntas.instrucciones()
    assert "nunca de «vos» ni de «tú»" in texto and "Correcto: «Súbalo" in texto and "Incorrecto: «Súbelo»" in texto


def test_req249_la_guia_nombra_los_probables_sin_a_verificar_y_los_explica():
    """REQ-249: los textos de ayuda dicen «Probablemente cumple» y «Probablemente no cumple» (sin «, a
    verificar») y los explican como resultados propios, con la explicación aprobada."""
    from evaluon.journey.evi import textos
    todo = repr(textos.PASOS)
    assert "a verificar" not in todo
    assert ("«Probablemente cumple»: el sistema encontró evidencia de que cumple y ninguna de que no cumple, "
            "y le queda una duda; hay que verificarlo. «Probablemente no cumple»: lo mismo, al revés. "
            "«Para revisar»: el sistema no encontró evidencia a favor ni en contra, o la encontró en los "
            "dos sentidos.") in todo
