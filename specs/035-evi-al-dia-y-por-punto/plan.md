# Plan 035 · Evi al día, con preguntas de la pantalla y respuesta por punto

Estado: aprobado por el responsable el 2026-12-11 (delegación del 2026-12-10) · Fecha: 2026-12-11

Todo vive en `evaluon/journey/evi/`, su vista, su plantilla y su script. Sin esquema ni migraciones.

1. **Guía (REQ-253).** `textos.py` se pone al día contra los nombres que usan hoy las pantallas (`journey/por_hacer.py`, `journey/opinion*.py`, `second_pass/views_reading.py`). Un test compara los nombres de la guía con los de esos módulos para que no vuelvan a separarse.
2. **Preguntas por pantalla (REQ-254).** `pantallas.py` suma, por nombre de ruta, sus tres preguntas. El botón ya dice de qué pantalla viene; se agrega el nombre de la ruta y, en la ficha de un punto, el requisito y la oferta. La vista del panel devuelve las preguntas de esa pantalla.
3. **Punto en el contexto (REQ-255, REQ-257).** Módulo nuevo `evi/punto.py`: identifica el punto (números de la pregunta contra la matriz validada y las ofertas, o el de la pantalla) y arma su texto con las mismas funciones que la ficha (`opinion.build` y la cuenta de `por_hacer`), sin nombres de oferentes. Tope de tamaño del contexto.
4. **Instrucción (REQ-256).** `prompts/evi-v2.txt` (la v1 no se toca): suma que puede recibir un punto y cómo hablar de él sin decidir. `PROMPT_VERSION = "evi-v2"`.
5. **Registro (REQ-257).** El hecho de auditoría de la pregunta suma los puntos pasados.
6. **Medición.** `evi_preguntas` acepta preguntas con punto; el archivo de preguntas del repositorio usa solo datos inventados; las del caso real van fuera del repositorio.
