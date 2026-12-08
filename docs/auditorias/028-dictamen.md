# Dictamen de auditoría de fallas · Feature 028 (el sistema resuelve lo que puede leer)

- **Alcance:** `specs/028-el-sistema-resuelve-lo-que-puede-leer/`, rango `origin/main..HEAD` (HEAD = b7896c01), 200 archivos (+28180 −691): 74 de código en `evaluon/` (nuevos `assessment/signature.py`, `condition.py`, `imposed.py`, `calculations.py`, `reach.py`, `case_028.py`, `tenders/proposal/classification.py`, `journey/opinion_frases.py`, `journey/reevaluar.py`, `journey/views/reevaluar.py`), 2 migraciones (`tenders/0012`, `assessment/0006`), 4 instrucciones nuevas y `contraste-v6`, y tests. Encuadre: auditoría de fallas (ADR-0036, ADR-0052), lectura estática del repositorio.
- **Resultado:** aprobado con observaciones

> El auditor entregó este dictamen como texto (su rol es de solo lectura); el Coordinador lo guardó sin cambios.

## Hallazgos

Sin hallazgos bloqueantes, mayores ni menores sobre funcionamiento o exposición de datos en lo que pude revisar. La corrida de tests no fue posible en esta copia (ver «Lo que no pude verificar»), por lo que el resultado se apoya en lectura y búsquedas.

## Lo que se controló y está bien

- **P4, datos:** `tests/assessment/data/caso-028/` (pliego, 4 ofertas, portal, situaciones) se declara inventado; los CUIT son `30-00000001-0` a `30-00000005-0` y los correos `*.example`. No hay archivos de `corpus/casos` ni de credenciales (`.env`, claves, `.pem`) en el rango.
- **P4, servicios externos:** búsqueda de URL, claves y clientes (`requests`, `httpx`, `openai`, `anthropic`) en las líneas agregadas fuera de specs y docs. Solo aparecen `portal.invalid` y contraseñas de prueba en tests. No hay llamadas nuevas a servicios externos.
- **Esquema:** las dos migraciones agregan columnas con valor por omisión y valores permitidos en restricciones. Están escritas para no tocar filas ni disparar los triggers de versiones validadas, y se pueden deshacer. Dependencias encadenadas (`assessment/0006` depende de `tenders/0012`).
- **Reevaluar (REQ-211):** `journey/views/reevaluar.py` es solo POST (CSRF), exige rol de la Comisión antes de cualquier búsqueda, valida que la oferta sea del procedimiento (404 si no), recalcula los puntos en el servidor y rechaza si ya hay un pedido en curso, con el mensaje de la causa.
- **Pedido sin respuesta (REQ-211):** reintento acotado por `ASSESSMENT_RETRY_ATTEMPTS`, con un paso y una anomalía por intento fallido. Corte de la oferta tras `ASSESSMENT_CONSECUTIVE_FAILURES_CUT` puntos seguidos sin respuesta, y solo ese punto queda sin determinar. Hay parámetros en `settings.py` y excepción dedicada `RequestUnanswered`.
- **P3 / P6 / P8:** `ASSESSMENT_RULES_VERSION = "reglas-v23"` y las versiones de instrucciones (`condicion-v1`, `ausencia-v1`, `ausencia-revision-v1`, `contraste-v6`, `matriz-clasificacion-v1`) quedan en settings y en el registro de pasos. Existe el resultado «No se pudo evaluar» (`doubt=no_se_pudo_evaluar`) además de «No determinado».
- **Tests debilitados:** en el diff de tests no hay `xfail`. Los `pytest.skip` agregados son dos condicionales (corpus no montado; caso sin visto bueno) en `test_caso_028_forma.py`, y no desactivan cobertura general.
- **Sintaxis:** todos los `.py` de `evaluon/` compilan (`ast.parse`) sin error.

## Para la auditoría de cumplimiento (no bloquea)

- `python tools/tablero.py --check` responde «docs/tablero.md está desactualizado»: hay que regenerarlo antes de cerrar.
- No revisé estados de `tasks.md`, trazabilidad por requisito ni redacción.
- Hay mucho código nuevo en `evaluate.py` (+718 líneas) y `opinion.py` (+507): conviene revisar su legibilidad en cumplimiento.

## Lo que no pude verificar

- **Tests y migraciones:** esta copia no tiene Django instalado, y el encargo excluía la suite completa y el uso de Docker, el modelo y la GPU. No corrí `makemigrations --check`, ni los tests de área, ni las evals. Confío en que la corrida aparte del Coordinador cubre esa parte.
- **Métricas (P7):** no las comparé con la corrida anterior.
- **Historial completo de secretos:** busqué solo en el rango, no en todo el historial.
- **Comportamiento con el modelo y pantallas:** no revisé evaluación real, ni los temas claro y oscuro.
