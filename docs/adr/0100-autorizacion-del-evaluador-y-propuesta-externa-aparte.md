# ADR-0100 · La autorización del evaluador es un dato que la puerta comprueba, y la propuesta externa vive aparte del resultado

Estado: aceptado · Fecha: 2026-12-08 · Decidió: responsable del proyecto («Apruebo el plan» de la feature 030)

Extiende el ADR-0067 (la puerta pasa a `puerta-v3`, después de la `puerta-v2` del ADR-0097).

## Contexto

La condición del responsable (ADR-0096, punto 3) es que nada salga del equipo sin la autorización expresa de un evaluador, dada en pantalla, para ese procedimiento y esa vez, viendo qué puntos y qué archivos salen. La spec 030 lo traduce en REQ-216 (autorización), REQ-217 (qué nunca sale), REQ-218 (la respuesta es una propuesta, no el resultado) y REQ-220 (registro y tope).

Lo que ya existe y condiciona el diseño:

- `guard.py` es el único lugar que arma un pedido externo y el cliente rechaza todo lo que no salga de ahí (ADR-0067, `payload.py`). Una regla que solo viva en la pantalla o en un servicio de la feature se puede saltear con un camino nuevo.
- Los resultados (`assessment.Result`) son de solo inserción y «el vigente de un par es el de la evaluación más reciente». Las decisiones de la Comisión (`assessment.Decision`: confirmar, corregir, rechazar) cuelgan de un `Result`. Un «No aplica» no es un resultado aparte: se guarda como `cumple` con `facts.aplica = false`.
- `review.decide` ya comprueba el rol de evaluador, guarda la decisión y el hecho de auditoría.

## Alternativas

### A. Tablas propias para la autorización y la propuesta; la puerta exige la autorización; aceptar una propuesta es una «corrección» de la Comisión (propuesta)

- La autorización (`second_pass_authorization`) guarda quién, cuándo, el modelo, el servicio, el costo estimado y una copia de lo que el evaluador vio: por oferta, los archivos que salen, los que no salen con su motivo y los puntos. Lleva una huella de esa lista.
- La puerta, en toda etapa del grupo `relectura`, bloquea el pedido si no trae una autorización válida: del mismo procedimiento y oferta, con ese punto y esos archivos en su lista, con cada archivo todavía vigente, sin cambios y clasificado «otro», y sin otro pedido ya hecho con esa autorización (una vez).
- La propuesta externa (`second_pass_proposal`) guarda el resultado, el fundamento, las citas ubicadas y las descartadas, el hecho del pedido y el costo. No es un `Result`: el vigente del punto no cambia.
- Aceptarla es una decisión nueva (`second_pass_decision`) que llama a `review.decide` con «corregir» y una nota que copia el fundamento y la cita; rechazarla solo se registra.

Se gana: la regla central se prueba en un solo lugar y vale para cualquier camino futuro; el resultado vigente no se mueve sin una persona (P3); la decisión usa el rol, el registro y las pantallas de decisión que ya existen. Se pierde: cuatro tablas y su migración; «aceptar» se ve en el historial como una corrección del evaluador (con la nota que dice de dónde salió); una propuesta «No aplica» no se puede aceptar con un clic, porque una decisión de la Comisión no puede expresar «No aplica» (ver «Dudas» del plan).

### B. Comprobar la autorización solo en el servicio de la feature

Se gana: no se toca la puerta. Se pierde: es la regla que más importa de la feature y quedaría fuera del único lugar que se audita y se prueba; el próximo camino externo la olvidaría.

### C. Guardar la propuesta como un `Result` de una evaluación nueva

Se gana: aparece en todas las pantallas sin trabajo extra. Se pierde: el resultado más reciente pasa a ser el vigente, así que la propuesta externa cambiaría el resultado sin una decisión de la Comisión: contradice REQ-218 y P3.

### D. Una autorización «de sesión» o un interruptor por procedimiento, sin lista

Se gana: una pantalla más simple. Se pierde: no hay forma de probar que salió exactamente lo que el evaluador vio (REQ-216); un archivo agregado después saldría igual.

## Decisión

La alternativa **A**.

1. Tablas en una app nueva `evaluon/second_pass/`: `second_pass_authorization`, `second_pass_proposal`, `second_pass_decision` y `second_pass_document_class` (esta última, del ADR-0101). Todas de solo inserción, con el disparador de `assessment_reject_change` como las demás.
2. Hechos de auditoría nuevos (`second_pass_auth`, `second_pass_class`, `second_pass_prop`, `second_pass_decide`); cada pedido sigue siendo un `external_request` del libro (ADR-0068), que ahora lleva también el número de la autorización.
3. La puerta suma la regla 5 (autorización) solo para el grupo `relectura`; el resto de las etapas no cambia. Un pedido de ese grupo sin autorización es `Blocked` con motivo `sin_autorizacion`.
4. Una autorización es de un solo uso: sirve para esos puntos y esos archivos, una vez. Para volver a consultar, el evaluador autoriza otra vez.
5. Una propuesta con «Cumple» o «No cumple» sin ninguna cita ubicada se muestra como «No determinado» (P3: sin fundamento recuperable no hay afirmación); lo que dijo el modelo queda guardado.

## Consecuencias

- Más fácil: probar que nada sale sin autorización y que lo enviado es lo que el evaluador vio; reconstruir cualquier envío (P6).
- Más difícil: toda etapa externa del grupo `relectura` pasa por una regla más; hay que mantener la lista congelada en la autorización y la comprobación de que el archivo no cambió.
- Para revertir: dejar `EXTERNAL_STAGE_RELECTURA=local`; las tablas y los hechos quedan como registro. Quitar la regla 5 de la puerta es posible porque solo mira el grupo `relectura`.
