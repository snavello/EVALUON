# ADR-0099 · Cómo se habilita la salida a internet y la clave de la segunda pasada externa en el piloto

Estado: aceptado · Fecha: 2026-12-08 · Decidió: responsable del proyecto («Apruebo el plan» de la feature 030)

## Contexto

La spec 030 (REQ-216, REQ-220, REQ-221) lleva la segunda pasada con un modelo externo (ADR-0096) al piloto, que hoy no tiene salida a internet ni clave. El ADR-0066 resolvió esto solo para el clon de la feature 016: `docker-compose.externo.yml` le suma la red `egress` y la clave a `clon_worker` y `clon_app`.

Cómo está el piloto (leído en `docker-compose.yml`):

- `worker` (lee documentos, corre los modelos locales y las evaluaciones) está solo en `internal`, que es una red sin salida.
- `app` (la pantalla) está en `internal` y en `web`. `web` es una red común, con ruta a internet: que `app` no salga es una garantía de código (`tests/portal/test_no_outbound.py`), no de red.
- Solo `portal_worker` está en `egress` (ADR-0031), y `tests/portal/test_network.py` lo comprueba.
- El cliente (`evaluon/ai/external/client.py`, ADR-0066) no conecta si falta alguna de tres condiciones: `EXTERNAL_ENABLED`, la etapa en `externo` y `ANTHROPIC_API_KEY` en el entorno del proceso. La clave no se guarda en ningún lado.

La segunda pasada tarda minutos (pedidos con pensamiento, de a uno), así que no puede correr dentro de una petición de la pantalla: tiene que correr en segundo plano. Hay que decidir qué proceso sale a internet y dónde vive la clave. Es difícil de revertir en el sentido de seguridad: lo que se abra queda abierto mientras el servicio exista.

## Alternativas

### A. Un servicio propio, solo para la segunda pasada, con la salida y la clave solo ahí (propuesta)

Un archivo `docker-compose.segunda-pasada.yml` (se suma al compose del piloto) agrega el servicio `segunda_pasada_worker`: misma imagen, en `internal` (para llegar a la base) y en `egress`, con la clave desde un archivo de entorno que está fuera del repositorio. Corre un comando propio que atiende solo los pedidos `second_pass` de la cola. `app` y `worker` no reciben la clave ni la red `egress`; `app` recibe solo los interruptores (`EXTERNAL_ENABLED`, `EXTERNAL_STAGE_RELECTURA`) para saber si dibuja la pantalla. Sin ese archivo, nada de esto existe.

Se gana: el único proceso con clave y salida es el que no lee con modelos locales ni atiende la web; el mismo patrón que `portal_worker` (ADR-0031), con su prueba de red; apagar es no levantar el archivo (o detener un servicio) y revocar la clave. Se pierde: un servicio más y un comando más; quien despliega tiene que acordarse de usar los dos archivos de compose.

### B. Usar `docker-compose.externo.yml` tal como está, sobre `worker` y `app`

Se gana: casi no hay desarrollo nuevo; ya está probado en el clon. Se pierde: el `worker`, que lee todos los documentos y corre las evaluaciones, queda con salida a internet y con la clave; `app`, que atiende la web, también tendría la clave en su entorno. Un error en cualquier parte de ese código tiene una ruta de salida. Contradice la separación que sostiene el ADR-0031.

### C. Un puente que solo reenvía (la alternativa C del ADR-0066)

Se gana: la clave y la salida en un contenedor mínimo. Se pierde: la puerta de filtrado y el sello del pedido (`ExternalPayload`) viven dentro del proceso que arma el pedido; el puente tendría que volver a comprobarlos o confiar en lo que le llega por la red interna. Hace falta una API interna y un servicio sin ninguna otra función. Es más trabajo que la alternativa A para una garantía parecida.

### D. Darle la clave a `portal_worker`, que ya tiene salida

Se gana: no hay red nueva. Se pierde: mezcla la clave con el lector del Portal y comparte su cola y su comando; cualquier falla del lector del Portal expone la clave; el ADR-0031 lo dejó acotado a leer el Portal.

### Dónde vive la clave

- **Archivo de entorno aparte, fuera del repositorio, referido desde el compose (propuesta).** Se gana: la clave no está en el `.env` del piloto, donde está la clave de la base, ni en el entorno de otros servicios. Se pierde: un archivo más para cuidar y para renovar.
- **En el `.env` del piloto.** Se gana: nada nuevo. Se pierde: `docker compose` la interpola donde se la nombre, y es fácil que llegue a otro servicio por un cambio de compose.

## Decisión

La alternativa **A**, con la clave en un archivo de entorno aparte fuera del repositorio.

1. Servicio `segunda_pasada_worker` en `docker-compose.segunda-pasada.yml`, en `internal` y `egress`, con `ANTHROPIC_API_KEY` solo en su entorno.
2. `app` y `worker` no tienen la clave ni `egress`. Una prueba (`tests/second_pass/test_network_overlay.py`) lo comprueba leyendo el compose combinado: la clave aparece en un solo servicio y `egress` lo usan solo `portal_worker` y ese servicio.
3. La función está apagada por omisión (`EXTERNAL_ENABLED=false`, `EXTERNAL_STAGE_RELECTURA=local`). Se enciende con esas dos variables y el archivo del compose.
4. El anfitrión sigue fijo en `api.anthropic.com` por HTTPS (ADR-0066); la puerta (ADR-0067) y el libro (ADR-0068) son los de siempre.
5. La clave la carga el responsable; el espacio de trabajo de la consola del proveedor mantiene su límite mensual como segundo freno. La anterior venció en noviembre de 2026: hace falta una nueva antes de la primera corrida.

## Consecuencias

- Más fácil: demostrar con una prueba que solo un servicio puede salir; apagar la función sin tocar la evaluación local; el mismo patrón de cola y de `procesar_*` que ya se conoce.
- Más difícil: el despliegue lleva dos archivos de compose y un archivo de clave; el runbook de la feature lo dice paso por paso.
- Para revertir: no levantar `docker-compose.segunda-pasada.yml` (o `docker compose stop segunda_pasada_worker`), revocar la clave y dejar `EXTERNAL_STAGE_RELECTURA=local`. Los pedidos ya registrados quedan como registro de auditoría.
