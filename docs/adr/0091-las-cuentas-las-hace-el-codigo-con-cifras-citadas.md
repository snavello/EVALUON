# ADR-0091 · Las cuentas entre cifras las hace el código, con las dos cifras citadas

Estado: aceptado · Fecha: 2026-12-06 · Decidió: Coordinador, dentro del plan de la feature 028, aprobado por adelantado por el responsable («ya te di todas las indicaciones, no me pidas mas autorizaciones para seguir adelante ni para desplegar»); desarrolla una decisión suya del ADR-0084

## Contexto

REQ-210 pide que, para los requisitos numéricos conocidos (porcentaje de la garantía sobre el total ofertado, tope en módulos del pagaré, plazos en días), el sistema tome las dos cifras con su cita, calcule y concluya, y que la opinión muestre la cuenta. Hoy `portal_facts.py` ya compara la garantía del Portal (`PortalGuarantee.amount`) con el porcentaje del pliego sobre `PortalOfferData.total` (`_guarantee_comparison`, con tolerancia de un centavo) y descarta montos rotulados como prima, premio o impuesto (`amounts(without_other_concepts=True)`); no hay cuenta para el tope en módulos ni para los plazos, y cuando el monto de la garantía solo está en el texto de la oferta lo lee el modelo, que comparó el premio de la póliza con el 5 %.

## Alternativas

### A. Un módulo de cuentas del código, con cifras leídas por código de textos ubicados (propuesta)
`calculations.py`: detecta qué cuenta pide el requisito (catálogo corto sobre el texto, como `portal_facts.kind_of`), toma cada cifra con su origen (pliego, Portal o texto ubicado de la oferta, leído por `portal_facts.amounts` y las reglas de módulo y de días), calcula con `Decimal`, concluye «cumple» o «no cumple» y escribe la cuenta. Si falta una cifra o su cita, no calcula y dice cuál falta. Se gana: reproducible y sin errores de aritmética; cada cifra queda citada. Se pierde: un catálogo que cubre solo los tres tipos; lo demás sigue como hoy.

### B. Dejar que el modelo calcule con un paso de «calculadora»
Se gana: cubre cualquier cuenta. Se pierde: es el defecto que se quiere corregir y no es reproducible.

### C. No hacer nada nuevo: el Portal ya compara el porcentaje de la garantía
Se gana: ningún código. Se pierde: el tope del pagaré y los plazos quedan sin cuenta; la garantía fuera del Portal sigue en manos del modelo.

## Decisión (propuesta)

A. Una cuenta que concluye «cumple» o «no cumple» solo sale con las dos cifras ubicadas; la explicación lleva «A es el P % de B» con las cifras tal como están en sus archivos, y `facts["cuenta"]` guarda el tipo, cada cifra con su fuente y cita, la operación y el resultado (P6). Las cuentas que `portal_facts.py` ya hace no se duplican: `calculations.py` cubre lo que ahí falta y usa sus lectores. El valor del módulo del pagaré y la unidad de los plazos (corridos o hábiles) salen del texto del pliego o de una unidad de norma cargada; `[A CONFIRMAR]` de dónde sale el módulo en el caso real. Una unidad distinta entre las dos cifras no se convierte: no se calcula.

## Consecuencias

- Más fácil: cuentas auditables a la vista de la Comisión.
- Más difícil: mantener un catálogo; cada tipo nuevo es una tarea.
- Revertir: sacar `calculations.rule` de `rules.py`.

## Enmienda del 2026-12-06 · Las cifras se identifican por su rótulo, no por descarte

Decidió: Coordinador, dentro del plan de la feature 028, al recibir la verificación de T-391. Queda a la vista para que el responsable la pueda objetar.

La verificación encontró que la regla tomaba como monto de la garantía cualquier número que no estuviera rotulado como prima o premio: un «Premio total», un número de póliza o de norma, una cantidad de unidades. Con esa cifra concluía «cumple» o «no cumple». Con los plazos tomaba «plazo de entrega» como señal de máximo y comparaba plazos de conceptos distintos (la validez de la oferta contra la entrega). Es una propuesta firme con un fundamento que no la sostiene (P3).

- Una cifra entra a una cuenta solo por identificación positiva: lleva, en su misma oración o renglón y pegado a ella, un rótulo de una lista cerrada que dice qué es («suma asegurada», «monto de la garantía» y las demás de `calculations.py`). Sin rótulo no hay cifra, no se calcula y el punto dice cuál falta.
- La dirección de un plazo (máximo o mínimo) sale solo de una expresión explícita pegada al número, y el plazo de la oferta cuenta solo si su oración nombra el mismo concepto que el requisito.
- El tope en módulos se compara solo contra un pagaré, y la señal de tope tiene que estar en la misma frase que la cifra de módulos.
- Cuando la lectura ya concluyó y el código no puede hacer la cuenta, el resultado de la lectura no cambia y queda registrado que la cuenta no la hizo el sistema (`facts.cuenta`, `resultado = no_se_calculo`, con el motivo). Excepción: si los únicos importes del texto son premio, cuota u otro concepto, el punto pasa a sin determinar.

Alternativa que se descartó para el último punto: pasar a sin determinar todo punto numérico que el código no pudo calcular. Se pierde con lo elegido: un «cumple» de la lectura sobre un requisito numérico puede quedar sin cuenta que lo respalde; el Coordinador lee el fundamento de cada uno en la medición del lote (criterio 4 de la spec) y, si alguno no se sostiene, se pasa a la alternativa en la ronda de ajuste. Se gana: no sube la cantidad de puntos sin determinar por formas de escribir que la lista de rótulos todavía no prevé.

## Segunda enmienda del 2026-12-06 · Los plazos en días quedan apagados en la feature 028

Decidió: Coordinador, con el ritmo acordado en los ADR-0024 y ADR-0025. Queda a la vista para que el responsable la pueda objetar, porque recorta parte del alcance inicial de REQ-210.

La cuenta de plazos se verificó tres veces. Después de achicarla a dos sujetos (entrega y mantenimiento de la oferta), seguía concluyendo con un «N días» de otra cosa: «entrega de muestras dentro de 5 días» frente al plazo de entrega de los bienes daba «cumple», y «pedido mínimo por lote, con entrega en 30 días» se leía como plazo mínimo. Es una propuesta firme con un fundamento que no la sostiene (P3).

- `calculations.ACTIVE_TYPES` deja activos el porcentaje de la garantía sobre el total y el tope en módulos del pagaré. Sobre un requisito de plazo la regla no actúa: no concluye, no cambia el resultado de la lectura y no deja `facts.cuenta`.
- El código de plazos y sus tests se conservan, y los casos que fallan están en `specs/028-el-sistema-resuelve-lo-que-puede-leer/verificacion/T-391.md`. Reactivarlo pide una verificación plena nueva.
- Para la garantía, el importe cuenta solo si el rótulo nombra la garantía que pide el requisito («de oferta», «de mantenimiento», «de cumplimiento») o no nombra ninguna; «contragarantía» y cualquier calificativo que la regla no reconoce no cuentan.

Se pierde: los plazos no tienen su cuenta a la vista; se evalúan con la lectura, como en la línea de base, que tuvo 0 propuestas erradas. Alternativa que se descartó: una ronda más, sin garantía de cerrar y con la medición del lote esperando.

