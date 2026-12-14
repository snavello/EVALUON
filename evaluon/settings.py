"""Configuración de EVALUON (plan 001).

Todo lo que cambia entre equipos o es secreto se lee de variables de entorno; los valores
por defecto y su explicación están en .env.example. Las aplicaciones propias (accounts,
audit, norms, queries) las agregan las tareas de la etapa 1.
"""

import os
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from django.utils.csp import CSP

BASE_DIR = Path(__file__).resolve().parent.parent


def env_required(name):
    value = os.environ.get(name, "")
    if not value:
        raise ImproperlyConfigured(
            f"Falta la variable de entorno {name} (copiar .env.example a .env y completarla)."
        )
    return value


def env_bool(name, default):
    value = os.environ.get(name)
    if value is None or value == "":
        return default
    if value.lower() in ("1", "true", "yes", "si", "sí"):
        return True
    if value.lower() in ("0", "false", "no"):
        return False
    raise ImproperlyConfigured(f"La variable de entorno {name} tiene que ser true o false.")


def env_str(name, default):
    """Valor de la variable de entorno, o `default` si falta o está vacía."""
    return os.environ.get(name) or default


def env_list(name, default):
    value = os.environ.get(name, default)
    return [item.strip() for item in value.split(",") if item.strip()]


SECRET_KEY = env_required("DJANGO_SECRET_KEY")

DEBUG = env_bool("DJANGO_DEBUG", False)

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")

# Sin panel de administración ni grupos (ADR-0005). `auth` y `contenttypes` dan el
# ingreso, las claves y el comando `changepassword`; el usuario es el propio de accounts.
INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "django.contrib.sessions",
    "django.contrib.staticfiles",
    "evaluon.accounts",
    "evaluon.assessment",
    "evaluon.audit",
    "evaluon.journey",
    "evaluon.norms",
    "evaluon.offers",
    "evaluon.portal",
    "evaluon.queries",
    "evaluon.second_pass",
    "evaluon.tenders",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # WhiteNoise va inmediatamente después de SecurityMiddleware (su documentación).
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.csp.ContentSecurityPolicyMiddleware",
    # Cookies de sesión y CSRF `Secure` en los pedidos cifrados (T-269, REQ-110). Antes de
    # SessionMiddleware, para actuar después de que se escriban las cookies.
    "evaluon.accounts.secure_cookies.SecureCookiesMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    # Toda página exige sesión salvo la de ingreso (REQ-016).
    "django.contrib.auth.middleware.LoginRequiredMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "evaluon.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "evaluon" / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.template.context_processors.csrf",
                "django.contrib.auth.context_processors.auth",
                "evaluon.journey.context.shell",
            ],
        },
    },
]

WSGI_APPLICATION = "evaluon.wsgi.application"

# Postgres del servicio `db`, por psycopg 3. Las pruebas usan una base aparte que
# pytest-django crea y borra (test_<nombre de la base>).
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("POSTGRES_DB", "evaluon"),
        "USER": os.environ.get("POSTGRES_USER", "evaluon"),
        "PASSWORD": env_required("POSTGRES_PASSWORD"),
        "HOST": os.environ.get("POSTGRES_HOST", "db"),
        "PORT": os.environ.get("POSTGRES_PORT", "5432"),
    }
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Usuarios, claves y sesiones (REQ-016; ADR-0005, "Acceso"; plan 001, "Decisiones tomadas").
AUTH_USER_MODEL = "accounts.User"

LOGIN_URL = "accounts:login"
# La raíz es la pantalla de consulta (T-016).
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "accounts:login"

# Argon2id primero, con los parámetros de Django (102.400 KiB, 2 iteraciones,
# 8 hilos), por encima del mínimo de OWASP. Los demás quedan solo para leer claves
# guardadas con otro algoritmo, que Django vuelve a guardar con Argon2id al ingresar.
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.ScryptPasswordHasher",
]

# 8 caracteres como mínimo, sin reglas de composición (decisión del responsable del
# 2026-10-03; ADR-0005 proponía 15).
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 8},
    },
]

# Sesiones en la base (valor por defecto de Django). Vencen 8 horas después del ingreso
# (no se renuevan con el uso) y al cerrar el navegador. La cookie lleva solo el
# identificador, es HttpOnly (por defecto) y SameSite estricto. En los pedidos que llegan
# cifrados sale además `Secure` (feature 007: accounts/secure_cookies.py).
SESSION_ENGINE = "django.contrib.sessions.backends.db"
SESSION_COOKIE_AGE = 8 * 60 * 60
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_SAVE_EVERY_REQUEST = False
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Strict"

# Acceso por red (plan 007, T-269; ADR-0061). Desde otra computadora se entra por Caddy, que
# corre en este mismo equipo, recibe la conexión cifrada y reenvía a 127.0.0.1 con
# `X-Forwarded-Proto: https` (pisa el que mande el navegador). La aplicación solo es
# alcanzable desde el propio equipo (docker-compose.yml la publica en 127.0.0.1), así que el
# encabezado se toma tal cual: con él, el pedido cuenta como cifrado (cookies seguras y
# control de origen del CSRF con https).
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# Política de contenido: solo recursos del propio servidor (ADR-0005, "Sin conexión").
SECURE_CSP = {
    "default-src": [CSP.SELF],
}

LANGUAGE_CODE = "es-ar"
TIME_ZONE = "America/Argentina/Buenos_Aires"
USE_I18N = True
USE_TZ = True

# Archivos estáticos: los sirve la propia aplicación con WhiteNoise (ADR-0005), desde
# lo que reúne collectstatic al construir la imagen. Nada externo.
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "evaluon" / "static"]
STATIC_ROOT = Path(os.environ.get("DJANGO_STATIC_ROOT", BASE_DIR / "staticfiles"))

# --- Servicios de IA (T-011; plan 001, "Servicios"; ADR-0002 y ADR-0003) --------------
# Los tres son `llama-server` en la red interna (docker-compose.yml), puerto 8080. Los
# clientes de evaluon/ai/ leen estos valores en cada llamada. Los modelos se registran
# con su nombre, su archivo y su huella (P6); las huellas son las de
# scripts/models.sha256, que verifica scripts/fetch_models.sh. Las variables de entorno
# de modelos son las mismas que usa docker-compose.yml para arrancar cada servidor, y
# docker-compose.yml se las pasa también a `app` y `migrate` (T-054): servidor y
# aplicación leen una sola fuente. Los valores por defecto de aquí son los del compose
# (tests/test_compose_env.py lo comprueba).

GENERATION_URL = env_str("GENERATION_URL", "http://generation:8080")
EMBEDDINGS_URL = env_str("EMBEDDINGS_URL", "http://embeddings:8080")
RERANKER_URL = env_str("RERANKER_URL", "http://reranker:8080")

# Espera máxima de cada pedido; agotada, la consulta es una falla técnica con motivo
# `timeout` (plan 001, "Abstención").
AI_TIMEOUT_SECONDS = 60

# Compilación de llama.cpp de los tres servicios; tiene que coincidir con la etiqueta de
# la imagen en docker-compose.yml (entorno.md, T-002, sección 1); tests/test_compose_env.py
# compara las dos.
GENERATION_ENGINE_BUILD = "b11347"

GENERATION_MODEL = env_str("GENERATION_MODEL_ALIAS", "gemma-4-12b-it-qat-q4_0")
GENERATION_MODEL_FILE = env_str("GENERATION_MODEL_FILE", "gemma-4-12b-it-qat-q4_0.gguf")
GENERATION_MODEL_SHA256 = env_str(
    "GENERATION_MODEL_SHA256",
    "93567e57a8fe10b23569b9d9ec38cd005deedf71e29477c421a4b83f418a538b",
)

# Modelo propio del motor de lotes, `generation_batch` (plan 004, ADR-0041 y ADR-0042): por
# omisión, el mismo que `generation`. Las evaluaciones, las propuestas de la 003 y las
# fichas de la 008 registran estos valores, no los de `generation` (P6). El proyector de
# imagen es el de la lectura con visión.
GENERATION_BATCH_MODEL = env_str("GENERATION_BATCH_MODEL_ALIAS", GENERATION_MODEL)
GENERATION_BATCH_MODEL_FILE = env_str("GENERATION_BATCH_MODEL_FILE", GENERATION_MODEL_FILE)
GENERATION_BATCH_MODEL_SHA256 = env_str(
    "GENERATION_BATCH_MODEL_SHA256", GENERATION_MODEL_SHA256)
GENERATION_BATCH_MMPROJ_FILE = env_str(
    "GENERATION_BATCH_MMPROJ_FILE", "mmproj-gemma-4-12b-it-qat-q4_0.gguf")
GENERATION_BATCH_MMPROJ_SHA256 = env_str(
    "GENERATION_BATCH_MMPROJ_SHA256",
    "cb018338a7538a9814d994bfe54644c71eb7ed54e31eae2f721e45fd3c260da7",
)

EMBEDDINGS_MODEL = env_str("EMBEDDINGS_MODEL_ALIAS", "bge-m3")
EMBEDDINGS_MODEL_FILE = env_str("EMBEDDINGS_MODEL_FILE", "bge-m3-FP16.gguf")
EMBEDDINGS_MODEL_SHA256 = env_str(
    "EMBEDDINGS_MODEL_SHA256",
    "daec91ffb5dd0c27411bd71f29932917c49cf529a641d0168496c3a501e3062c",
)
# Dimensiones del vector de `bge-m3`. Única definición (T-054): la toman la columna
# `embedding` de `norms_passage` (norms.models.EMBEDDING_DIMENSIONS) y los dobles de
# prueba. Cambiarla cambia el esquema y exige una migración.
EMBEDDINGS_DIMENSIONS = 1024

RERANKER_MODEL = env_str("RERANKER_MODEL_ALIAS", "bge-reranker-v2-m3")
RERANKER_MODEL_FILE = env_str("RERANKER_MODEL_FILE", "bge-reranker-v2-m3-FP16.gguf")
RERANKER_MODEL_SHA256 = env_str(
    "RERANKER_MODEL_SHA256",
    "5df93be121c09c43432102ad2b9569d369ccb85c209ca7583e8ccd28f0e41b88",
)

# --- Parámetros de generación (plan 001, "Generación" y "Conteo de tokens") ----------
# Contexto del servidor `generation` (--ctx-size en docker-compose.yml).
GENERATION_CONTEXT_TOKENS = int(env_str("GENERATION_CTX_SIZE", "16384"))
GENERATION_TEMPERATURE = 0
# Semilla fija; 42 es la usada en las pruebas de la etapa 0 (entorno.md, T-002).
GENERATION_SEED = 42
# Pensamiento apagado. El servidor ya arranca con --reasoning off; además cada pedido lo
# pide a la plantilla de conversación. `enable_thinking` es la variable de la plantilla; la
# usan Gemma 4 y también Qwen3.x, así que sirve con los modelos candidatos sin cambios; hay que
# verificar `/props` con cada archivo nuevo (ADR-0002, "Consecuencias"; T-251).
GENERATION_THINKING = False
GENERATION_CHAT_TEMPLATE_KWARGS = {"enable_thinking": GENERATION_THINKING}
# Máximo de tokens de salida: el del pedido largo con que se midió el tiempo en la etapa
# 0 (entorno.md, T-002, sección 6). Se descuenta del espacio del contexto.
GENERATION_MAX_OUTPUT_TOKENS = 800
# Tope de afirmaciones del esquema de salida.
GENERATION_MAX_STATEMENTS = 6

# --- Parámetros de búsqueda (plan 001, "Recuperación", "Reordenamiento" y "Conteo de
# tokens"). Valores iniciales; se copian en el registro de cada consulta y cambiarlos
# exige correr las evals (P7).
RETRIEVAL_CANDIDATES_PER_PATH = 30
# Umbral de abstención sobre el puntaje del reranker, entre 0 y 1 (después de la
# sigmoide). Provisorio, fijado en T-062 el 2026-10-03 con la regla del hueco del
# ADR-0014, punto 2: punto medio, en la escala anterior a la sigmoide, entre la pregunta
# ajena a la normativa más alta (A, EV-025, 0,1195) y la pregunta con respuesta más baja
# (B, EV-020, 0,3680) del lote de ajuste, redondeado hacia abajo; margen 0,728 (mínimo
# 0,5). Sale de la recalificación
# `evals/corridas/2026-10-03T162823_1728ccc_gemma-4-12b-it-qat-q4_0_recalificada` de la
# corrida de T-045. Reemplaza al 0,368 de T-045. Se recalibra cuando cambie el lote de
# ajuste, el corpus, el reranker o el armado de pasajes.
RERANK_THRESHOLD = 0.219
SELECTION_UNITS_PER_CATEGORY = 3
SELECTION_CONSIDERANDOS = 2
# Largo máximo de un pasaje (encabezado más texto), contado con el cliente de embeddings.
PASSAGE_MAX_TOKENS = 800
# Solape entre pasajes seguidos de una misma unidad: tramos completos del pasaje anterior
# que suman hasta esto, contados con el cliente de embeddings. Valor inicial provisorio,
# se calibra con las evals (T-045).
PASSAGE_OVERLAP_TOKENS = 100
# Una unidad más larga que esto se le muestra al modelo solo por sus pasajes que
# superaron el umbral; contado con el cliente de generación.
UNIT_BY_PASSAGES_FROM_TOKENS = 1500
# Margen por lo que agrega la plantilla de conversación, que /tokenize no ve (medido: 18).
PROMPT_TEMPLATE_MARGIN_TOKENS = 512

# --- Matriz de cumplimiento (plan 003, "Parámetros"; ADR-0018 y ADR-0019) -------------
# Valores iniciales. Se copian en cada propuesta de matriz (`tenders_matrix_run`);
# cambiarlos exige volver a medir (P7).

# Tokens de entrada de los tramos de un lote de extracción: de 1.500 a 3.500, dentro de los 3.000
# a 4.000 del ADR-0054 (regla 8) y del ADR-0055 (regla 5); la matriz usaba de 4.000 a 5.000
# tokens de un contexto de 32.768. Se mide en T-239.
MATRIX_BATCH_INPUT_TOKENS = 3500
# Máximo de tokens de salida de cada pedido de la matriz.
MATRIX_MAX_OUTPUT_TOKENS = 4096
# Largo de un tramo, en caracteres, a partir del cual se parte en límites de oración.
SEGMENT_MAX_CHARS = 4000
# Requisitos por pedido de consecuencias: de 25 a 10, dentro de los 8 a 10 de la revisión de las
# instrucciones (T-248): con 25 requisitos contra una sola lista de fundamentos el modelo no
# distinguía el alcance de cada cláusula. Se mide en T-249.
MATRIX_CONSEQUENCES_PER_REQUEST = 10
# Citas candidatas que el reranker suma para cada tramo de una circular o respuesta.
MATRIX_CIRCULAR_CANDIDATES = 8
# Spec 028 (T-386; REQ-206): filas por pedido de la pasada de clasificación y tope de salida.
MATRIX_CLASSIFICATION_BATCH_ROWS = 10
MATRIX_CLASSIFICATION_MAX_OUTPUT_TOKENS = 2048
# Versión de cada instrucción de la matriz: archivo `evaluon/tenders/prompts/<versión>.md`.
# `definiciones` es el bloque común de las definiciones del responsable (T-236, ADR-0054): el
# código lo incluye en las instrucciones que llevan su marca y registra su versión y su huella.
MATRIX_PROMPT_VERSIONS = {
    # T-279 y T-280 (spec 016, REQ-119; ADR-0070): instrucciones cortas, solo con las definiciones
    # y las decisiones vigentes, sin ejemplos de casos (tabla en specs/016-calidad-medible/
    # revision-instrucciones.md). El bloque de definiciones lo incluyen la extracción, la
    # completitud, la unión y el filtro; las circulares, las consecuencias y el respaldo no.
    # T-285 (ajuste único del paso 2): el bloque v10, la extracción v14 y el filtro v11 corrigen, como
    # definiciones generales, los hallazgos D-283-1 a D-283-4 de la medición T-283.
    "definiciones": "matriz-definiciones-v10",
    "extraccion": "matriz-extraccion-v14",
    "completitud": "matriz-completitud-v7",
    "union": "matriz-union-v2",
    "consecuencias": "matriz-consecuencias-v3",
    "circulares": "matriz-circulares-v8",
    "circulares_cambios": "matriz-circulares-cambios-v7",
    "unificacion": "matriz-unificacion-v1",
    "filtro": "matriz-filtro-v11",
    "respaldo": "matriz-respaldo-v3",
    # T-387 (spec 028, REQ-206; ADR-0088): la clase de cada requisito (todos, condicional,
    # posterior, administración). Instrucción corta, sin el bloque de definiciones.
    "clasificacion": "matriz-clasificacion-v1",
}

# Proceso único de la propuesta (REQ-030 enmendado): el más completo, sin niveles. Se
# registra en cada propuesta y en su versión de matriz.
MATRIX_PROCESS = "completo"

# Extracción de cambios de circulares con el modelo (ADR-0023, REQ-031): enciende o
# apaga la entrega 2 y fija cuántas veces se repite cada unidad (1; 3 en la medición de
# estabilidad).
CIRCULAR_EXTRACTION_ENABLED = True
CIRCULAR_EXTRACTION_REPEATS = 1

# --- Filtro de sobrantes, unificación y descartadas (ADR-0021, REQ-033) ----------------
FILTER_ENABLED = True
# Filas formales o económicas por pedido del filtro: de 15 a 6, dentro de las 5 a 8 del ADR-0054
# (regla 8): con 15 el modelo contestaba lo mismo a todas. Se mide en T-239.
FILTER_BATCH_ROWS = 6
# Motivos de descarte: lista cerrada (los del ADR-0019, dos del ADR-0021 y cuatro del
# ADR-0054: condición opcional, pago o factura, forma de presentar por el Portal y compromiso
# al presentarse). Coincide con `FilterMotive.values`; lo comprueba tests/tenders/test_models.py.
FILTER_MOTIVES = [
    "titulo", "dato_procedimiento", "norma_aplicable", "obligacion_organismo",
    "ejecucion_contrato", "formulario", "indice_caratula", "consecuencia_sancion",
    "derecho_posterior", "condicion_opcional", "pago_factura", "forma_presentacion_portal",
    "compromiso_presentacion",
]
# Similitud de palabras desde la que dos filas se unifican como repetidas.
DEDUP_MIN_SIMILARITY = 0.9
# Muestra de descartadas que se revisa en la medición: una de cada tres, mínimo 20.
MATRIX_SAMPLE_DISCARDED = {"every": 3, "minimum": 20}
# Tope de sobrantes sobre las filas firmes (REQ-024).
MATRIX_SOBRANTES_LIMIT = 0.20

# --- Sugerencias y respaldo normativo (ADR-0022, REQ-035 y REQ-036) --------------------
SUGGESTIONS_ENABLED = True
DOUBT_MOTIVES = [
    "no_coinciden", "duda", "descarte_sin_sustento", "opinion_incompleta",
]
NORM_SUPPORT_ENABLED = True
# Valor inicial: el umbral del reranker de la 001; se revisa con lo medido (T-106).
NORM_SUPPORT_MIN_SCORE = RERANK_THRESHOLD
# Unidades de norma que se le muestran al modelo por sugerencia.
NORM_SUPPORT_MAX_UNITS = 4
# Largo máximo del fragmento del pliego en la pregunta, en caracteres.
NORM_SUPPORT_QUERY_MAX_CHARS = 800

# Motor de generación de los pedidos del `worker` (ADR-0018). Apuntarlo a
# `GENERATION_URL` vuelve a un solo motor sin cambiar código.
GENERATION_BATCH_URL = env_str("GENERATION_BATCH_URL", "http://generation_batch:8080")
# Contexto del servidor `generation_batch` (--ctx-size en docker-compose.yml). Es propio del
# motor de lotes y mayor que el de `generation` (16.384) para la lectura completa de la
# evaluación (plan 004, ADR-0037). Se registra con cada propuesta y evaluación (P6).
GENERATION_BATCH_CONTEXT_TOKENS = int(env_str("GENERATION_BATCH_CTX_SIZE", "32768"))
# Espera máxima de cada pedido del `worker` al modelo.
GENERATION_BATCH_TIMEOUT_SECONDS = 180

# --- Razonamiento propio del modelo, por paso (T-253, REQ-107; ADR-0056, enmienda del 2026-10-11) ---
# Los pasos del motor de lotes donde se puede encender el razonamiento propio del modelo (el que
# trae entrenado: `enable_thinking` en la plantilla de conversación). Encendido, el pedido pide
# pensar con un nivel y un tope de tokens de razonamiento, suma ese tope al máximo de salida y
# suma tiempo de espera; la salida sigue obligada por el esquema (la gramática vale para el
# contenido, no para el razonamiento, que `llama-server` devuelve aparte en `reasoning_content`).
# Cada pedido guarda el texto del razonamiento y sus tokens en su `parsed`, y la corrida registra
# qué pasos lo tenían encendido (P6). Cambiarlo exige volver a medir (P7). El servidor tiene que
# arrancar con el razonamiento permitido (docker-compose.razonamiento.yml, entorno.md de la 015).
GENERATION_BATCH_REASONING_STEPS = (
    "extraction", "completeness", "filter", "evaluation", "contrast")
GENERATION_BATCH_REASONING_LEVELS = ("low", "medium", "high")


def reasoning_levels(environ):
    """El nivel de razonamiento de cada paso según `environ`: una variable por paso,
    `GENERATION_BATCH_REASONING_<PASO>` (por ejemplo `GENERATION_BATCH_REASONING_FILTER`), con
    `low`, `medium` o `high`; sin la variable o con `off`, el paso queda apagado."""
    levels = {}
    for step in GENERATION_BATCH_REASONING_STEPS:
        name = f"GENERATION_BATCH_REASONING_{step.upper()}"
        value = (environ.get(name) or "off").strip().lower()
        if value not in ("off", *GENERATION_BATCH_REASONING_LEVELS):
            raise ImproperlyConfigured(
                f"La variable de entorno {name} tiene que ser off, low, medium o high.")
        levels[step] = value
    return levels


# Apagado por omisión: con todo apagado, el pedido es el de siempre.
GENERATION_BATCH_REASONING = reasoning_levels(os.environ)
# Tope de tokens de razonamiento por nivel (`thinking_budget_tokens` del pedido); se suma al
# máximo de salida del paso. Valores iniciales; T-253 midió que 1.024 corta el razonamiento de
# un lote de filtro de 11 filas y 2.048 el de una lectura de oferta (specs/015…/entorno.md).
GENERATION_BATCH_REASONING_BUDGET_TOKENS = {
    level: int(env_str(f"GENERATION_BATCH_REASONING_BUDGET_{level.upper()}", default))
    for level, default in (("low", "1024"), ("medium", "2048"), ("high", "4096"))}
# Segundos que se suman a la espera de un pedido cuyo paso piensa.
GENERATION_BATCH_REASONING_EXTRA_TIMEOUT_SECONDS = int(
    env_str("GENERATION_BATCH_REASONING_EXTRA_TIMEOUT_SECONDS", "900"))
# Segundos entre consultas a la cola de pedidos cuando está vacía.
WORKER_POLL_SECONDS = 5

# --- Importación desde el Portal de Compras (plan 012, "Parámetros"; ADR-0031) -----------
# Hosts a los que puede conectar el servicio `portal_worker` (solo HTTPS, puerto 443). El
# valor por omisión es el del Portal; la lista se repite en docker-compose.yml.
PORTAL_ALLOWED_HOSTS = env_list("PORTAL_ALLOWED_HOSTS", "afipcompras.afip.gob.ar")
# Espera máxima de cada solicitud, en segundos.
PORTAL_TIMEOUT_SECONDS = int(env_str("PORTAL_TIMEOUT_SECONDS", "30"))
# Tamaño máximo de cada respuesta, en bytes (50 MiB).
PORTAL_MAX_BYTES = int(env_str("PORTAL_MAX_BYTES", str(50 * 1024 * 1024)))
# Pausa entre solicitudes al Portal, en segundos.
PORTAL_PAUSE_SECONDS = float(env_str("PORTAL_PAUSE_SECONDS", "2"))
# Hora local (Buenos Aires) desde la que se encola la revisión diaria (ADR-0033).
PORTAL_REVIEW_HOUR = int(env_str("PORTAL_REVIEW_HOUR", "7"))
# Identificación que el cliente declara en cada solicitud.
PORTAL_USER_AGENT = env_str("PORTAL_USER_AGENT", "EVALUON/1.0 (lectura de procesos publicos)")

# --- Ofertas y ficha por oferta (plan 008, "Parámetros"; ADR-0026 y ADR-0027) ----------
# Valores iniciales. Se copian en cada ficha (`offers_sheet.parameters`); cambiarlos exige
# volver a medir (P7).

# Largo máximo de un pasaje de una oferta, en caracteres; un bloque más largo se parte en
# límite de oración. Un bloque de menos de OFFERS_PASSAGE_MIN_CHARS se une al siguiente de
# su página.
OFFERS_PASSAGE_MAX_CHARS = 1200
OFFERS_PASSAGE_MIN_CHARS = 200
# Pasajes por pedido de vectores al servicio de embeddings.
OFFERS_EMBED_BATCH = 16
# Candidatos por significado y por palabras, y los que pasan al modelo tras el reranker.
OFFERS_CANDIDATES_EMBEDDINGS = 20
OFFERS_CANDIDATES_WORDS = 20
OFFERS_CANDIDATES_TO_MODEL = 8
# Las filas por renglón conservan más candidatos (T-135): las tablas de la oferta parten el
# renglón en varios pasajes.
OFFERS_ITEM_CANDIDATES_TO_MODEL = 12
# Puntaje mínimo del reranker (entre 0 y 1) que un pasaje tiene que alcanzar para pasar al
# modelo en las filas que no son de renglón (T-136): por debajo, la fila queda "no se
# encontró" sin preguntarle al modelo. Las filas por renglón no lo usan. Calibrado con el
# reranker real (T-146) sobre textos inventados con la forma de lo que responden las ofertas
# (pólizas de caución, notas, formularios del Portal, declaraciones juradas, constancias): el
# puntaje de un pasaje es el mayor entre el de la cita del pliego y el de su reescritura como la
# diría una oferta. Los que responden puntuaron 0,47 o más; los del mismo tema que no responden,
# 0,33 o menos, salvo uno que ningún corte separa (0,58). 0,35 queda en el hueco. Se recalibra
# con la medición.
OFFERS_MIN_RERANK_SCORE = 0.35
# Fila por renglón (T-135): pasajes vecinos de la misma página (zona de tabla) que se suman a
# los candidatos de los `OFFERS_ITEM_NEIGHBOR_SEEDS` mejores, hasta `OFFERS_ITEM_NEIGHBORS`.
OFFERS_ITEM_NEIGHBOR_SEEDS = 3
OFFERS_ITEM_NEIGHBORS = 4
# Máximo de tokens de salida de cada pedido de la ficha y espera máxima de cada pedido.
OFFERS_MAX_OUTPUT_TOKENS = 400
OFFERS_REQUEST_TIMEOUT_SECONDS = GENERATION_BATCH_TIMEOUT_SECONDS
# Largo máximo de la consulta (cita del requisito) enviada a la recuperación.
OFFERS_QUERY_MAX_CHARS = 800
# Versión de cada instrucción: archivo `evaluon/offers/prompts/<versión>.md`.
OFFERS_PROMPT_VERSIONS = {
    # T-282 (spec 016, REQ-119; ADR-0070): la ficha y la ficha por renglón cortas, sin ejemplos
    # (tabla en specs/016-calidad-medible/revision-instrucciones.md).
    "ficha": "ficha-v4",
    "ficha_renglon": "ficha-renglon-v6",
    # Reescritura del requisito como lo diría una oferta, para buscar (T-146). T-281 (spec 016,
    # REQ-119; ADR-0070): versión corta, sin ejemplos.
    "reescritura": "reescritura-v3",
    # T-426 (spec 030, REQ-217; ADR-0101): la clase de un documento de la oferta y su segunda
    # lectura de control, v2 con las definiciones del ADR-0096 (H-426-3; tabla en specs/030-segunda-pasada-externa/revision-instrucciones.md).
    "clase_documento": "clase-documento-v2",
    "clase_documento_control": "clase-documento-control-v2",
}

# --- Evaluación asistida de ofertas (plan 004, "Parámetros"; ADR-0037 a ADR-0040) ---------
# Techo del texto de oferta por pedido al modelo, en tokens. El tope real de cada requisito lo
# calcula `assessment/sizing.py` (T-261): el contexto del motor de lotes menos la instrucción, el
# Portal, el requisito, las respuestas y normas, la salida (y el razonamiento si el paso piensa) y
# un margen; este valor solo lo limita desde arriba.
ASSESSMENT_GROUP_TOKENS = 20000
# Máximo de grupos de documentos que se leen por oferta; más allá, el par queda con
# lectura incompleta.
ASSESSMENT_MAX_GROUPS = 4
# Máximo de tokens de salida de cada pedido de lectura y de contraste.
ASSESSMENT_MAX_OUTPUT_TOKENS = 1400
# Citas de la oferta por resultado y largo máximo de cada una, en caracteres.
ASSESSMENT_MAX_CITATIONS = 4
ASSESSMENT_CITATION_MAX_CHARS = 1000
# Contraste por cláusula (T-164): cláusulas por pedido, caracteres por pedido, tokens de salida
# y tokens del documento de la oferta que se muestra junto con la cita.
ASSESSMENT_CLAUSES_PER_REQUEST = 6
ASSESSMENT_CLAUSES_REQUEST_CHARS = 3500
ASSESSMENT_CLAUSES_MAX_OUTPUT_TOKENS = 2500
ASSESSMENT_CLAUSES_DOCUMENT_TOKENS = 6000
# Espera máxima de cada pedido al modelo.
ASSESSMENT_REQUEST_TIMEOUT_SECONDS = 300
# Unidades de norma que respaldan un requisito y respuestas de la Comisión que se le dan al
# modelo por par.
ASSESSMENT_NORM_UNITS_MAX = 4
# Spec 032 (T-469, REQ-238): los artículos que el requisito cita van primero, con su propio tope
# de cantidad y de largo; no desalojan a las unidades de la matriz.
ASSESSMENT_CITED_UNITS_MAX = int(os.environ.get("ASSESSMENT_CITED_UNITS_MAX") or 4)
ASSESSMENT_CITED_UNIT_MAX_CHARS = int(os.environ.get("ASSESSMENT_CITED_UNIT_MAX_CHARS") or 4000)
ASSESSMENT_ANSWERS_MAX = 20
# Filas técnicas (REQ-061, T-167): el contraste por cláusula alimenta la opinión informativa
# del sistema; apagarlo la deja solo con la lectura por grupos (el resultado no cambia).
ASSESSMENT_TECHNICAL_OPINION = True
# Spec 028 (T-386). Pedido que no responde (REQ-211; ADR-0092): segundos de espera entre un
# intento y el siguiente, intentos por pedido (el primero y una repetición) y cantidad de puntos
# seguidos sin respuesta que cortan la oferta (el motor está caído).
ASSESSMENT_RETRY_WAIT_SECONDS = 5
ASSESSMENT_RETRY_ATTEMPTS = 2
ASSESSMENT_CONSECUTIVE_FAILURES_CUT = 3
# Citas tolerantes (REQ-209; ADR-0090), valores iniciales que se escriben como umbral antes de
# medir: largo mínimo de una cita en los niveles 3 y 4 (caracteres normalizados, sin espacios).
# Largo mínimo en 0 apaga los dos niveles. El nivel 4 no tiene razón: es un pliegue de confusiones
# de escaneo de una lista cerrada y una coincidencia exacta (T-390).
ASSESSMENT_CITATION_MIN_FUZZY_CHARS = 30
# Topes de salida de los pasos nuevos, en tokens: la condición (REQ-205), la ausencia propuesta y
# su revisión (REQ-207).
ASSESSMENT_CONDITION_MAX_OUTPUT_TOKENS = 1200
ASSESSMENT_ABSENCE_MAX_OUTPUT_TOKENS = 800
ASSESSMENT_ABSENCE_REVIEW_MAX_OUTPUT_TOKENS = 1200
# Versión de las reglas que deciden sin el modelo (externos, técnico, ilegible, Portal); se
# copia al registro de cada evaluación (ADR-0043; T-165). Cambia cuando cambia una regla.
# T-285 (D-283-5 y D-283-6): `reglas-v14`, la opción sin `opcion` en la matriz con la marca del
# modelo, la ausencia con el «cumple» del modelo sin nada encontrado y el Portal (umbral de monto,
# motivo de la lectura cuando no compara, montos rotulados como otro concepto).
# T-285, verificación (H-285-1 a H-285-3): `reglas-v15`, «no aplica» solo por la `opcion` de la fila (la
# marca del modelo deja «no determinado»), la cita repetida y el guion de corte, y la ausencia solo con
# una frase de ausencia de una condición «no consta».
# T-370 (spec 022): `reglas-v16`, el catálogo de verificaciones externas suma las condenas por
# delitos dolosos y separa las sanciones de ARCA de REPSAL.
# T-374 (spec 022, enmienda): `reglas-v17`, la entrada de condenas deja de reconocer el nombre del
# sistema de consulta (Atenea es interno de ARCA y no figura en pliegos).
# T-386 (spec 028): `reglas-v18`, la condición que no se da, la ausencia fundada, las cuentas
# hechas por el código y el punto que no se pudo evaluar cambian lo que deciden las reglas.
# T-414 (spec 028, REQ-214): `reglas-v19`, la parte que el pliego impone y la oferta, leída completa, no
# contradice se da por cumplida (`imposed.py`).
# T-415 (spec 028, REQ-214, REQ-062): `reglas-v20`, segunda vuelta de la medición: el comentario del modelo que
# niega la parte misma, el nombre entrecomillado con su porcentaje, el IVA del Portal cuando la oferta nombra el
# impuesto sin una frase que lo deje aparte, la coincidencia con el Portal rescatada de dos formas cerradas y la
# garantía individualizada que el Portal ya trae.
# T-416 (spec 028, REQ-214, REQ-062): `reglas-v21`, el comentario libre del modelo deja de ser filtro de las partes
# impuestas (decide la revisión dirigida; solo lo frena un veto cerrado), la marca del IVA del Portal con un texto
# citado suelto y la garantía individualizada que el Portal ya trae.
# T-418 (spec 028, REQ-213, ADR-0093): `reglas-v23`, el contraste (`contraste-v6`) dice por campos cerrados si el
# documento está y qué le impide corroborar; si solo falta ver la firma, el punto queda «Cumple» con aviso.
# T-420 (spec 028, REQ-205, ADR-0098): `reglas-v24`, con el Portal mostrando que la condición no se da, una cita
# suelta de la lectura propia sin conclusión ya no impide el «No aplica».
# T-462 (spec 032, REQ-233, REQ-238; ADR-0104, ADR-0105): `reglas-v25`, deciden las reglas nuevas de
# presentación con el dato del Portal, la condición y los artículos citados por el requisito.
# T-506 (spec 036, REQ-258; ADR-0111): `reglas-v26`, la lectura de la hoja de compliance cambia el camino de un
# punto externo: con hoja leída se lee en un pedido propio, solo con la hoja, con `hoja-v1`.
ASSESSMENT_RULES_VERSION = "reglas-v26"
# Versión de cada instrucción: archivo `evaluon/assessment/prompts/<versión>.md` (T-150). T-281
# (spec 016, REQ-119; ADR-0070): instrucciones cortas, solo con las definiciones y las decisiones
# vigentes y el esqueleto de la salida, sin ejemplos (tabla en specs/016-calidad-medible/
# revision-instrucciones.md).
ASSESSMENT_PROMPT_VERSIONS = {
    # T-285 (ajuste único del paso 2): la evaluación v14 corrige, como definiciones generales, lo que
    # mostró la medición T-283 (D-283-5 a D-283-7).
    "evaluacion": "evaluacion-v14",
    "contraste": "contraste-v6",
    "clausulas": "clausulas-v6",
    # T-387 (spec 028; ADR-0087, ADR-0089): la condición de un requisito condicional (REQ-205), la
    # propuesta de cumplimiento por ausencia de un requisito (REQ-207) y su revisión por oferta
    # (REQ-207). Tabla de decisiones en specs/028-el-sistema-resuelve-lo-que-puede-leer/
    # revision-instrucciones.md.
    "condicion": "condicion-v1",
    "ausencia": "ausencia-v1",
    "ausencia_revision": "ausencia-revision-v1",
    # T-506 (spec 036; ADR-0111): la lectura de un punto externo con la hoja de compliance cargada, en un
    # pedido propio con las hojas como únicos documentos (REQ-258, REQ-259). Tabla de decisiones en
    # specs/036-externos-con-la-hoja-cargada/revision-instrucciones.md.
    "hoja": "hoja-v1",
}

# Lectura con visión de las páginas dudosas (T-160; ADR-0041). Páginas por oferta que se mandan
# al motor de lotes con su imagen (0 la apaga: la evaluación sigue con la lectura que haya);
# resolución a la que se dibuja la página y lado mayor máximo de la imagen, en puntos; tokens
# por imagen con que se estima (lo fija el motor: se registra); máximo de tokens de la
# transcripción de una página; proporción de `[ilegible]` por encima de la cual la página no
# cuenta como leída; versión de la instrucción (`evaluon/assessment/prompts/<versión>.md`).
# Decisión del responsable, 2026-10-13 (literal): «Mantengo la visión, siempre es preferible a no
# leída. Obviamente aclarando que proviene de un documento con dificultades de lectura y que
# conviene re chequear por la comisión, ofreciendo ver la imagen». El valor no cambia (T-264): cada
# pantalla y la exportación avisan que la cita sale de una página leída por visión.
ASSESSMENT_VISION_MAX_PAGES = 40
ASSESSMENT_VISION_DPI = 150
ASSESSMENT_VISION_MAX_SIDE = 1800
ASSESSMENT_VISION_IMAGE_TOKENS = 280
ASSESSMENT_VISION_MAX_OUTPUT_TOKENS = 3000
ASSESSMENT_VISION_MAX_ILLEGIBLE_SHARE = 0.30
# T-282 (spec 016, REQ-119; ADR-0070): `vision-v5`, corta y sin ejemplos. T-285 (D-283-9): `vision-v6`,
# cada dato visible de un documento de identidad, una credencial o una constancia es texto.
ASSESSMENT_VISION_PROMPT_VERSION = "vision-v6"
# T-259 (REQ-104), decisión del Coordinador del 2026-10-12: la visión por pasaje queda APAGADA
# por omisión. Con un valor mayor que 0, una página legible que tiene un pasaje reconocido con
# confianza mínima menor que ese valor va a visión (`offers/vision.py`, motivo
# `low_confidence_passage`). Se apagó porque en el pagaré del caso-00 el 27B inventó el año, el
# concepto y el proceso, y P3 no admite datos inventados.
ASSESSMENT_VISION_PASSAGE_CONFIDENCE = 0
# T-259 (REQ-104): con un valor mayor que 0, una línea reconocida con confianza menor (una firma,
# una fecha o un número escritos a mano en un formulario) no entra en el texto de la oferta: la
# lectura la reemplaza por la marca «no se pudo leer · manuscrito: revisar el original»
# (`offers/reading.py`, `mark_handwritten`) y la evaluación trata su página como «no se pudo
# leer» para ese dato. APAGADA por omisión (0), decisión del Coordinador del 2026-10-12: la
# confianza baja del reconocimiento no distingue un manuscrito de una línea impresa mal
# escaneada (el caso chico de las pruebas lo muestra) y marcar de más esconde datos válidos.
# Detectar manuscritos de verdad queda para la lista de revisión con el primer producto.
OFFERS_HANDWRITTEN_CONFIDENCE = 0
# T-177 (REQ-064): cómo se le pide al modelo. Salida en texto plano que termina con un
# marcador de fin (sin él, la salida se descarta: no se aceptan transcripciones parciales);
# penalización de repetición del motor; orientación (confianza mínima de OSD de Tesseract para
# fiarse de él y lado mayor de la copia reducida con que se detecta); franjas horizontales
# solapadas a 300 puntos por pulgada para páginas apaisadas o de lectura dudosa (cantidad,
# solape como proporción del alto de la franja y lado mayor de cada franja).
ASSESSMENT_VISION_END_MARKER = "<<FIN>>"
# La penalización de 1,15 con temperatura 0 puede cambiar dígitos repetidos (CUIT, montos con
# «000»): la revisión de las instrucciones pidió medirla contra 1,05 o ninguna (T-248). El valor no
# cambia sin esa medición (T-249): se compara con la variable de entorno, sin tocar el código.
ASSESSMENT_VISION_REPEAT_PENALTY = float(env_str("ASSESSMENT_VISION_REPEAT_PENALTY", "1.15"))
ASSESSMENT_VISION_OSD_MIN_CONFIDENCE = 5.0
ASSESSMENT_VISION_ORIENTATION_MAX_SIDE = 1400
ASSESSMENT_VISION_TILE_DPI = 300
ASSESSMENT_VISION_TILES = 2
ASSESSMENT_VISION_TILE_OVERLAP = 0.05
ASSESSMENT_VISION_TILE_MAX_SIDE = 1600

# --- «Pregúntele a Evi» (feature 020, T-368; ADR-0082) -------------------------------------------
# Encendido por omisión. Apagado, el bloque de preguntas no aparece en el panel de Evi y su ruta responde
# que no está disponible; el resto de Evi sigue igual. Lo mismo en docker-compose.yml y .env.example.
EVI_QUESTIONS_ENABLED = env_bool("EVI_QUESTIONS_ENABLED", True)
# Espera propia de Evi por la IA local, en segundos: menor que `AI_TIMEOUT_SECONDS` (60) para que el aviso de «no
# pudo responder» llegue en menos de 60 s contando lo que tarda la página (verificación del lote, C-1).
EVI_TIMEOUT_SECONDS = int(env_str("EVI_TIMEOUT_SECONDS", "50"))

# --- Uso externo de la feature 016 (plan 016, "Plataforma externa" y "Costo y tope"; ADR-0066 y
# ADR-0068; constitución 1.6) -------------------------------------------------------------------
# Todo apagado por omisión: con estos valores el sistema funciona como hoy y no abre ningún
# socket hacia afuera. Los mismos valores por omisión están en docker-compose.yml y .env.example
# (tests/test_compose_env.py comprueba que coincidan). La clave del proveedor (ANTHROPIC_API_KEY)
# NO se lee aquí: la lee el cliente de evaluon/ai/external del entorno, y solo la pone
# docker-compose.externo.yml para el clon (P4).
# `relectura` (feature 030, ADR-0100): la segunda lectura de los puntos pendientes, autorizada por el
# evaluador. Una sola palabra: `stage_group` corta el nombre de la etapa en el primer guion bajo.
EXTERNAL_STAGE_NAMES = ("matriz", "verificador", "relectura")


def env_choice(name, default, allowed):
    """Valor de la variable de entorno, que tiene que ser uno de `allowed`."""
    value = env_str(name, default).strip().lower()
    if value not in allowed:
        raise ImproperlyConfigured(
            f"La variable de entorno {name} tiene que ser una de: {', '.join(allowed)}.")
    return value


def env_decimal(name, default):
    """Importe o factor decimal de la variable de entorno (exacto, sin coma flotante)."""
    try:
        return Decimal(env_str(name, default).strip())
    except InvalidOperation:
        raise ImproperlyConfigured(f"La variable de entorno {name} tiene que ser un número.")


# Interruptor general: apagado, toda llamada externa falla con `ExternalDisabled` antes de abrir
# un socket.
EXTERNAL_ENABLED = env_bool("EXTERNAL_ENABLED", False)
# Por etapa: `local` (el camino de hoy) o `externo`. Solo cuenta si EXTERNAL_ENABLED es true.
EXTERNAL_STAGES = {
    stage: env_choice(f"EXTERNAL_STAGE_{stage.upper()}", "local", ("local", "externo"))
    for stage in EXTERNAL_STAGE_NAMES}
# Modelo, esfuerzo y pensamiento fijados por etapa y registrados en cada pedido (ADR-0066,
# punto 4): el esfuerzo por omisión del proveedor en Sonnet 5.5 es `high`, que dispara la salida.
EXTERNAL_MODELS = {
    stage: env_str(f"EXTERNAL_MODEL_{stage.upper()}", default)
    for stage, default in (("matriz", "claude-sonnet-5-5"), ("verificador", "claude-sonnet-5-5"),
                           ("relectura", "claude-opus-5-5"))}
EXTERNAL_EFFORT = {
    stage: env_choice(f"EXTERNAL_EFFORT_{stage.upper()}", default, ("low", "medium", "high"))
    for stage, default in (("matriz", "medium"), ("verificador", "low"), ("relectura", "medium"))}
# `between_tools` solo lo acepta el proveedor con esfuerzo `high` o menor (ADR-0066).
# [A confirmar con la medición] el de la matriz no lo fija el plan: `adaptive` es el del proveedor.
EXTERNAL_THINKING = {
    stage: env_choice(f"EXTERNAL_THINKING_{stage.upper()}", default,
                      ("off", "adaptive", "between_tools"))
    for stage, default in (("matriz", "adaptive"), ("verificador", "between_tools"),
                           ("relectura", "adaptive"))}
# Versión de la instrucción propia de cada etapa externa: archivo
# `evaluon/tenders/prompts/<versión>.md` (T-291; plan 016, «Paso 3»). La de la matriz incluye el
# mismo bloque de definiciones que la local (`MATRIX_PROMPT_VERSIONS["definiciones"]`).
EXTERNAL_PROMPT_VERSIONS = {
    "matriz": "matriz-externa-v2",
    # T-299 (plan 016, «Paso 4»): el verificador de citas, en `evaluon/assessment/prompts/`.
    # T-302: la v2 (ajuste único del paso 4) reemplaza a la v1, que sigue publicada; la v3 aplica
    # D-68 tal como la confirmó el responsable (2026-10-17). La v1 y la v2 siguen publicadas.
    "verificador": "verificador-v3",
    # T-428 (plan 030, ADR-0100): la segunda lectura de los puntos pendientes, en `evaluon/assessment/prompts/`.
    "relectura": "relectura-v2",
    # La v2 dice que el texto de los documentos es material para leer y no instrucciones (T-428); la v1
    # sigue publicada.
}
# `lotes` (la mitad del precio) o `directo` (la prueba de humo).
EXTERNAL_MODE = env_choice("EXTERNAL_MODE", "lotes", ("lotes", "directo"))
# Segundos entre consultas a un lote y espera máxima antes de darlo por vencido.
EXTERNAL_BATCH_POLL_SECONDS = int(env_str("EXTERNAL_BATCH_POLL_SECONDS", "30"))
EXTERNAL_BATCH_MAX_WAIT_SECONDS = int(env_str("EXTERNAL_BATCH_MAX_WAIT_SECONDS", "7200"))
# Topes de gasto del responsable, en USD: por caso completo y por mes calendario. El del caso era de 2 USD
# (2026-10-15); el 2026-12-08 el responsable lo subió: «pasa el tope a 5 dolares». El del mes no cambió.
# El libro (ADR-0068) no deja salir un lote que los haría pasar.
EXTERNAL_CASE_CAP_USD = env_decimal("EXTERNAL_CASE_CAP_USD", "5.00")
EXTERNAL_MONTH_CAP_USD = env_decimal("EXTERNAL_MONTH_CAP_USD", "10.00")
# Estimado por etapa en lotes (USD) y factor a partir del cual se frena la etapa (el doble).
EXTERNAL_STAGE_ESTIMATE_USD = {
    stage: env_decimal(f"EXTERNAL_STAGE_ESTIMATE_{stage.upper()}_USD", default)
    for stage, default in (("matriz", "0.30"), ("verificador", "0.30"), ("relectura", "1.00"))}
# Tokens de salida que supone el estimador del libro por pedido, por etapa (ADR-0102). Una etapa
# sin valor acá conserva el de `ledger.OUTPUT_TOKENS_ESTIMATE`. `relectura` vale 1.200: la medición real
# del 2026-12-08 (26 puntos) costó 0,96 USD contra 2,27 estimados (razón 2,36 con 3.000); el criterio
# es un estimado de entre 1,0 y 1,5 veces el real.
EXTERNAL_OUTPUT_TOKENS_ESTIMATE = {
    "relectura": int(env_str("EXTERNAL_OUTPUT_TOKENS_ESTIMATE_RELECTURA", "1200"))}
EXTERNAL_STAGE_STOP_FACTOR = env_decimal("EXTERNAL_STAGE_STOP_FACTOR", "2")
# Tabla de precios versionada (ADR-0068, punto 3). USD por millón de tokens; `lotes` es el
# factor del precio en la API de lotes; `cache_lectura` y `cache_escritura_1h` son factores del
# precio de entrada. Es un dato de código y no de entorno: cambiarla es cambiar `version`.
EXTERNAL_PRICES = {
    "version": "2026-10-15",
    "fecha": "2026-10-15",
    "fuente": "https://platform.claude.com/docs/en/about-claude/pricing",
    "modelos": {
        "claude-sonnet-5-5": {"entrada": Decimal("2"), "salida": Decimal("10")},
        "claude-opus-5-5": {"entrada": Decimal("4"), "salida": Decimal("20")},
    },
    "lotes": Decimal("0.5"),
    "cache_lectura": Decimal("0.05"),
    "cache_escritura_1h": Decimal("2"),
}
