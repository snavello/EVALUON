# Dictamen de auditoría de fallas · Feature 031 (vista simple del evaluador)

- **Alcance:** `specs/031-vista-simple/`, rango `06401f82^..origin/main` (origin/main = 532bf26a; 74 commits, 158 archivos, +6980 −1088) más la rama `origin/031-T-459` (commit 6b09b949: una línea de leyenda en `cuadro.html` y su test). Nuevos en `evaluon/journey/`: `cuenta.py`, `resumen_evaluador.py`, `pliego_simple.py`, `ofertas_simple.py`, `detalle_evaluacion.py`, `control*.py`, comando `controlar_numeros`. Encuadre: auditoría de fallas (ADR-0036, ADR-0052), lectura estática del repositorio.
- **Resultado:** aprobado con observaciones

> El auditor entregó este dictamen como texto (su rol es de solo lectura); el Coordinador lo guardó sin cambios.

## Hallazgos

Sin hallazgos bloqueantes ni mayores. Sin hallazgos que impidan funcionar o expongan datos en lo que pude revisar.

- **Menor · P7 (verificación):** no pude correr tests en esta copia (ver «Lo que no pude verificar»); el resultado se apoya en lectura. Evidencia: `python -c "import django"` -> `ModuleNotFoundError`.

## Lo que se controló y está bien

- **REQ-225/226 (cuenta única):** `evaluon/journey/cuenta.py` es el único módulo que define los cinco estados; `_DE_CLAVE` cubre las claves de `por_hacer`; lo propuesto se informa aparte y no se suma a «Para revisar» (líneas 300-305 y 316). `diferencias()` (378-391) controla suma por oferta y totales. La decisión sigue siendo de la Comisión (P3): `propuesto` solo marca lo no confirmado; nada se da por confirmado.
- **REQ-231 (control):** `controlar_numeros.py` es de solo lectura, exige usuario activo, no imprime texto de documentos ni nombres de oferentes y sale con error si hay diferencias. Los tests T-450 lo corren sobre los casos inventados.
- **Entradas de usuario:** `resumen_evaluador.filtro_de` (96-106) ignora estados desconocidos y valida `oferta` con `int()` y contra las ofertas del procedimiento; no hay `|safe`, `mark_safe` ni `autoescape off` agregados en plantillas ni en `journey`.
- **Permisos:** `cuenta._compute` toma la matriz con `permissions.viewing(user)` y el usuario de la petición; las vistas de portada y cuadro usan la misma cuenta por usuario y procedimiento (`memo.once` con clave de usuario).
- **P4, datos:** en el rango no hay archivos `.env`, `.pem`, claves ni material de `corpus`; los tests nuevos (`test_t450_casos.py` y otros) usan los casos inventados de la feature 018 y fixtures. La búsqueda de `https?://`, `api_key`, `secret`, `password`, `requests`, `httpx`, `openai`, `anthropic` en las líneas agregadas de `evaluon/` y `tools/` no dio resultados. No hay llamadas nuevas a servicios externos.
- **Tests:** ningún `xfail` ni `skip` agregado en el rango. Los tests nuevos afirman contenido (conteos, textos, filtros).
- **Sintaxis:** todos los `.py` de `evaluon/` tocados en el rango compilan (`ast.parse`).
- **Rama T-459:** solo agrega un párrafo estático de leyenda en `cuadro.html` y un test que lee la plantilla; sin lógica ni riesgo funcional. Los textos coinciden con los nombres de estado de `cuenta.NOMBRES`.
- **Tablero:** `python tools/tablero.py --check` -> «docs/tablero.md está al día».

## Para la auditoría de cumplimiento (no bloquea)

- `specs/031-vista-simple/tasks.md` lista solo T-442 a T-449; los commits T-450 a T-459 (más de 40) no tienen fila de tarea y `verificacion/` solo tiene T-442 a T-449 (P2, ADR-0014).
- La spec cita REQ-225 a REQ-232, pero hay commits con REQ-205 (T-455, T-458) que no pertenecen a esta feature; revisar trazabilidad.
- La rama T-459 sigue sin integrar y sin fila en `tasks.md`.
- `cuenta.py` y `acciones.py` concentran mucha lógica nueva; conviene revisar su legibilidad y cobertura por requisito.

## Lo que no pude verificar

- **Tests, evals y métricas (P7):** esta copia no tiene Django instalado y el encargo excluía la suite completa; no corrí tests de área ni comparé métricas con la corrida anterior. Los informes de pruebas previos no se tomaron como dato.
- **Pantallas reales y temas claro y oscuro:** no abrí el piloto (8000) ni el navegador; no revisé el aspecto visual, los colores por estado ni la tarjeta numerada.
- **Historial completo de secretos:** busqué solo en el rango.
- **Cifras declaradas** (101 números, 0 diferencias; 12275 pruebas): no las pude reproducir.
