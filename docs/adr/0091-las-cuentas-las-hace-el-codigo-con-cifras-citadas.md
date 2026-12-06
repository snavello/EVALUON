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
