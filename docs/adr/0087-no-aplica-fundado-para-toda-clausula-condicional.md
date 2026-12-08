# ADR-0087 · «No aplica» fundado para toda cláusula condicional: un paso propio por condición y doble llave

Estado: aceptado · Fecha: 2026-12-06 · Decidió: Coordinador, dentro del plan de la feature 028, aprobado por adelantado por el responsable («ya te di todas las indicaciones, no me pidas mas autorizaciones para seguir adelante ni para desplegar»); desarrolla una decisión suya del ADR-0084 · Enmendado por el ADR-0098 (2026-12-08): con un dato del Portal, la cita sola no bloquea el «No aplica».

## Contexto

REQ-205 (feature 028) pide que, para todo requisito condicional, el sistema compruebe primero si la condición se da en la oferta y, si no se da, proponga «No aplica» citando la cláusula y el dato. Hoy existen dos casos sueltos:

- `guarantee_form.py`: regla con datos del Portal (la forma de garantía que informa el Portal contra la que nombra el requisito).
- `options.py`: la condición de una opción de una lista cerrada (`Requirement.proposed["opcion"]`: MiPyME, oferta alternativa, descuento, subcontratación, cotización parcial, otra). Decide con el campo `usa_opcion` que el modelo escribe dentro de la lectura de cada requisito (`prompting.evaluation_schema`) y con que ningún grupo haya citado nada. La marca del modelo sola nunca decide «No aplica» (T-285, H-285-1).

Restricciones: P3 (fundamento recuperable: cláusula del pliego más dato de la oferta o del Portal, o la lectura completa de los documentos que podían mostrarlo), P4 y P5 (todo local), ADR-0086 propuesto y no vigente (la lectura completa de la oferta sigue siendo la exigencia), umbral 3 de la spec (ningún «No aplica» donde la respuesta conocida es «cumple» o «no cumple») y tiempo de evaluación a lo sumo 50 % mayor.

## Alternativas

### A. Un paso propio por condición distinta, con doble llave (propuesta)
Un pedido nuevo (`condicion-v1`) por cada condición distinta de la oferta (no por requisito: varios requisitos comparten condición). Recibe el texto del pliego que pone la condición, los documentos de la oferta y el bloque del Portal; contesta `si`, `no` o `no_consta` y cita. El sistema ubica las citas. Se propone «No aplica» solo si (1) el paso da `no` con cita ubicada (oferta o Portal) o, sin cita, con la oferta leída completa y sin mención, y (2) la lectura del propio requisito tampoco muestra su tema (ninguna cita, ninguna conclusión). Se gana: una pregunta chica y de un solo tema; dos miradas independientes; el costo crece con las condiciones distintas (pocas por pliego), no con los requisitos; deja un paso por condición en el registro (P6). Se pierde: un pedido más por condición y oferta; la lectura incompleta sigue bloqueando el «No aplica» por ausencia hasta que el ADR-0086 se apruebe.

### B. Generalizar el campo `usa_opcion` dentro de la lectura existente
Se amplía la lista de opciones y se le pide al modelo la misma marca en cada lectura. Se gana: ningún pedido nuevo. Se pierde: la instrucción de evaluación (`evaluacion-v14`) está en su tope de largo (ADR-0070) y cambiarla mueve todos los requisitos, no solo los condicionales; el campo ya mostró ser poco fiable (T-285: la marca no distingue la condición de una opción de una fila general); un solo mirada por requisito, sin segunda llave.

### C. Solo reglas con datos del Portal
Ampliar el patrón de `guarantee_form.py` a más condiciones. Se gana: cero modelo, cero error de lectura. Se pierde: el Portal no trae la mayoría de las condiciones (MiPyME, subcontratación, alternativa); resolvería una parte chica.

## Decisión (propuesta)

A. Las reglas con datos del Portal que ya existen (`guarantee_form.py` y la cotización parcial de `options.py`) se conservan y deciden antes, sin modelo. El campo `usa_opcion` queda en el esquema de la lectura sin uso (no se edita `evaluacion-v14`). Si no se puede saber si la condición se da, el punto no sale «No aplica»: queda sin determinar y la pregunta nombra la condición.

## Consecuencias

- Más fácil: «No aplica» para cualquier condición que el pliego ponga, con su fundamento a la vista; medir la salvaguarda aparte.
- Más difícil: la doble llave deja pasar menos «No aplica» (a propósito); la medición puede mostrar que ahorra poco trabajo mientras la lectura incompleta frene la ausencia.
- Revertir: apagar el paso en `rules.py` y volver `options.rule` a `usa_opcion`; no hay migración de datos (el resultado guardado sigue siendo «cumple» con `facts.aplica = false`, `not_applicable.py`).
