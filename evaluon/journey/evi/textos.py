"""Los textos fijos de Evi (REQ-167, REQ-170; feature 020, T-367): los siete pasos, el circuito
completo y los seis términos. Es el ÚNICO lugar donde se escriben; el responsable los aprueba acá.
Trato de «usted», lenguaje llano, sin términos de programación. Salen del prototipo aprobado
(`docs/diseno/evi/index.html`), sin lo que ese prototipo marcaba como «requiere desarrollo».

Los nombres de los pasos NO se escriben acá: salen de `evaluon/journey/proceso/pasos.py`. Lo que sí
vive acá es el nombre corto que se usa en pantallas angostas (`CORTOS`) y los textos de cada paso.
Los textos describen y explican qué hay que completar; ninguno decide ni recomienda (REQ-169).
"""

from dataclasses import dataclass, field

SHY = "­"  # guion blando: el navegador parte la palabra solo si no entra

# Nombre corto de cada paso, para el gráfico en pantallas angostas (el nombre completo es el de `pasos.py`).
CORTOS = {1: "Pliego", 2: "Matriz", 3: "Ofertas", 4: f"Cumpli{SHY}miento", 5: f"Compa{SHY}ración",
          6: f"Evalua{SHY}ción", 7: "Dictamen"}


@dataclass(frozen=True)
class Termino:
    """Un recuadro de «Qué es …»: el título y una explicación de dos frases."""

    titulo: str
    texto: str


@dataclass(frozen=True)
class TextosPaso:
    que_es: str
    sirve: str
    hacer: tuple
    terminos: tuple = field(default_factory=tuple)


CIRCUITO_TITULO = "De la carga del pliego al dictamen"
CIRCUITO_QUE_ES = ("Un procedimiento recorre siete pasos: se cargan los datos y el pliego, se arma la matriz de "
                   "requisitos, se reciben las ofertas, se revisa si cumplen, se comparan los precios, la "
                   "Comisión decide y se carga el dictamen.")
CIRCUITO_COMO_SE_LEE = ("No hace falta ir en orden: varios pasos pueden estar en marcha a la vez, y cada uno "
                        "muestra su propio estado.")
CIRCUITO_QUIEN_DECIDE = Termino("Quién decide", "El sistema propone y la Comisión decide.")
CIRCUITO_NORMATIVAS = Termino("Qué es Normativas", "Las normas de compras no están atadas a un procedimiento: "
                              "sirven para todos. En Normativas se sube una norma, se lee su informe de lectura, "
                              "se la valida y queda en la lista de normas. Cada procedimiento muestra qué normas "
                              "lo rigen según la fecha en que se autorizó.")
ESTADOS_TITULO = "Qué significa cada estado"
ESTADOS_SIGNIFICADO = (
    ("Hecho", "Lo que pide el paso ya está completo. Puede volver a «En curso» si aparece algo nuevo, como una "
              "circular o un documento agregado a una oferta."),
    ("En curso", "El paso ya empezó o se puede empezar, y todavía falta algo. Varios pasos pueden estar en curso "
                 "a la vez."),
    ("Todavía no", "El paso depende de otros que aún no están hechos. El propio paso dice de cuáles."),
    ("Con error", "Algo falló, por ejemplo no se pudo tomar el dictamen del Portal. Hay que resolver el error."),
)
CIRCUITO_PARA_RECORRER = ("Con un procedimiento abierto, cada paso muestra qué falta en ese procedimiento. "
                          "Para recorrer el circuito, toque un paso del gráfico o use «Siguiente».")

PASOS = {
    1: TextosPaso(
        que_es=("Es donde se cargan los datos del procedimiento y el pliego de bases y condiciones, con sus "
                "anexos y circulares. Se toman del Portal de Compras o, si no están ahí, de un archivo."),
        sirve="Todo el resto del trabajo se apoya en lo que se cargue acá.",
        hacer=("Pegue el enlace del procedimiento en el Portal de Compras.",
               "Mire lo que el sistema encontró y apruebe lo que esté bien. Nada se carga hasta que se aprueba.",
               "Si algo no está en el Portal, súbalo desde un archivo.",
               "Revise las circulares nuevas, si las hay."),
        terminos=(Termino("Qué es una circular",
                          "Es un aviso que se publica después del pliego para aclararlo o para cambiarlo. Si "
                          "cambia un requisito, se abre una versión nueva de la matriz y hay que validarla "
                          "otra vez."),)),
    2: TextosPaso(
        que_es=("Es la lista de lo que el pliego le exige a cada oferta, ordenada en formales, económicos y "
                "técnicos. Cada requisito cita el texto del pliego que lo pide."),
        sirve="Es la vara con la que después se mide cada oferta.",
        hacer=("Pida al sistema que proponga la matriz a partir del pliego.",
               "Revise cada requisito: confirme, corrija, quite o agregue.",
               "Decida las sugerencias dudosas del sistema. Con una sin decidir, no se puede validar.",
               "Valide la matriz. Queda fija: si algo cambia, se abre una versión nueva."),
        terminos=(Termino("Qué es la matriz de requisitos",
                          "La propone el sistema y la valida una persona de la Comisión. Mientras no esté "
                          "validada, se puede ver e imprimir, pero siempre con la leyenda «BORRADOR "
                          "INCOMPLETO»."),)),
    3: TextosPaso(
        que_es=("Es donde se registran las ofertas recibidas. Cada oferta tiene sus documentos: propuesta "
                "económica, declaraciones juradas, garantías, constancias y anexos técnicos."),
        sirve="El sistema solo puede revisar lo que está cargado.",
        hacer=("Agregue las ofertas del acta de apertura desde el Portal, o suba los archivos de cada una.",
               "Controle que cada oferta tenga todos sus documentos.",
               "Suba la hoja de compliance de cada oferta (se explica en el paso 4).",
               "Si llega un documento nuevo, por ejemplo una subsanación, súbalo a su oferta.")),
    4: TextosPaso(
        que_es=("El sistema revisa cada oferta contra cada requisito de la matriz y propone un resultado: "
                "cumple o no cumple. Cuando no puede afirmar ninguno de los dos, dice por qué: «Sin dato "
                "suficiente para decidir», «Falta saber si este punto aplica», «Falta el documento», «Evidencia "
                "insuficiente en la oferta» o «Se resuelve con una consulta "
                "externa»; y si encontró evidencia de un lado y ninguna del otro, lo dice como «Probablemente "
                "cumple» o «Probablemente no cumple». Cada propuesta cita el texto del pliego y el de la oferta."),
        sirve="Le ahorra buscar a mano en cada documento. Es una propuesta: todavía no decide nada.",
        hacer=("Pida evaluar las ofertas. Se evalúan todas juntas, con la matriz validada.",
               "Suba la hoja de compliance de cada oferta.",
               "Cargue el informe técnico del área para las filas técnicas.",
               "Cuando el informe técnico esté aprobado, dé el ok."),
        terminos=(
            Termino("Qué quieren decir «Sin dato suficiente para decidir», «Falta saber si este punto aplica», "
                    "«Falta el documento», «Probablemente cumple», «Probablemente no cumple», «Evidencia "
                    "insuficiente en la oferta» y «Se resuelve con una consulta externa»",
                    "Son los casos en que el sistema no afirma que la oferta cumple ni que no cumple. "
                    "«Sin dato suficiente para decidir»: el sistema leyó la oferta, pero lo leído no alcanza "
                    "para decidir; el punto dice su motivo. «Falta saber si este punto aplica»: el punto rige "
                    "solo si se da una condición del pliego y con lo leído no se pudo saber si se da. «Falta el "
                    "documento»: el pliego exige presentar un documento y ninguno de los archivos leídos lo es. "
                    "«Probablemente cumple»: el sistema encontró evidencia de que cumple y ninguna de que no cumple, "
                    "y le queda una duda; hay que verificarlo. «Probablemente no cumple»: lo mismo, al revés. "
                    "«Para revisar»: el sistema no encontró evidencia a favor ni en contra, o la encontró en los "
                    "dos sentidos. Los dos «probablemente» son resultados propios, no motivos de «Para revisar». "
                    "«Evidencia insuficiente en la oferta»: encontró un texto, pero "
                    "no alcanza para afirmar que cumple ni que no cumple. «Se resuelve con una consulta "
                    "externa»: no se verifica leyendo la oferta, sino con una consulta que se hace fuera "
                    "del sistema y se carga en la hoja de compliance. En todos, la Comisión decide: puede confirmar, corregir o rechazar lo "
                    "que se propone. Aparte, «No se pudo evaluar» quiere decir que el sistema no llegó a evaluar ese "
                    "punto: no es una opinión sobre la oferta, y se puede volver a intentar desde el "
                    "Cuadro de cumplimiento."),
            Termino("Qué son los siete resultados de un punto",
                    "Un punto es un requisito mirado en una oferta. El sistema propone para cada punto uno de "
                    "siete resultados, y las pantallas los nombran igual. «Cumple»: el sistema encontró lo que "
                    "el pliego pide. «Probablemente cumple»: encontró evidencia de que cumple y ninguna de que "
                    "no cumple, pero le queda una duda; hay que verificarlo. «No cumple»: el sistema encontró "
                    "que la oferta no cumple lo que el pliego pide. «Probablemente no cumple»: lo mismo, al "
                    "revés. «No aplica»: el requisito no rige para esa oferta, porque no se da la condición "
                    "que el pliego pone. «Para revisar»: el sistema no pudo decidir solo; el punto dice su "
                    "motivo, por ejemplo «Sin dato suficiente para decidir» o «Falta el documento». «Espera un "
                    "documento»: el punto se resuelve con un documento que todavía no está, que es el informe "
                    "técnico del área («Espera el informe técnico») o la hoja de compliance («Se resuelve con "
                    "una consulta externa»). Si la Comisión ya decidió un punto, vale su decisión. Si "
                    "rechazó la propuesta, el punto queda «Sin resultado» (cuenta como «Para revisar») hasta "
                    "que se evalúe de nuevo. En todos los casos el sistema propone y la Comisión decide."),
            Termino("Qué es una hoja de compliance",
                    "Es un documento que se sube una vez por oferta. Reúne los chequeos que la Comisión hace "
                    "en sistemas externos: registro de proveedores, sanciones, deudas y validez de la póliza. "
                    "Vale para todos los requisitos externos de esa oferta. También se sube una hoja que diga "
                    "que no cumple. Es información reservada: se procesa solo en este equipo."),
            Termino("Qué es el informe técnico",
                    "Es el informe del área que pidió la compra. Las filas técnicas por renglón las resuelve "
                    "ese informe, no la Comisión punto por punto. La Comisión solo da el ok de que tiene el "
                    "informe aprobado."))),
    5: TextosPaso(
        que_es=("Ordena las ofertas por precio: el total y el precio de cada renglón, con la cotización del "
                "Portal cuando la hay. Muestra cuál es la más baja y cuál la más alta."),
        sirve=("Permite comparar las ofertas por precio. El orden es una propuesta: lo decide la "
               "Comisión."),
        hacer=("Controle que cada oferta tenga su total.",
               "Mire el orden y los precios por renglón.",
               "Tenga en cuenta que, si las ofertas están en monedas distintas, no hay orden.",
               "Complete el cumplimiento (paso 4) para dar este paso por hecho.")),
    6: TextosPaso(
        que_es=("Es donde la Comisión revisa lo que propuso el sistema y decide. En cada punto puede confirmar "
                "la propuesta, corregirla o rechazarla. Cada decisión queda registrada con quién la tomó y "
                "cuándo."),
        sirve="Acá se resuelve lo que el sistema no puede decidir solo. La decisión es siempre de la Comisión.",
        hacer=("Abra el cuadro de cumplimiento y empiece por los puntos «Sin dato suficiente para decidir», "
               "«Falta saber si este punto aplica», «Falta el documento», «Probablemente cumple», «Probablemente no cumple», «Evidencia insuficiente en la oferta», «Se resuelve con una consulta externa» y «No se "
               "pudo evaluar».",
               "Revise los «no cumple» que propuso el sistema.",
               "Confirme los «cumple».",
               "Revise los puntos para revisar, confirme lo que propone el sistema y resuelva las observaciones."),
        terminos=(Termino("Cómo se confirma un «Probablemente cumple» o un «Probablemente no cumple»",
                          "Se abre la ficha del punto, desde el Cuadro de cumplimiento o desde la lista de lo que "
                          "hay por hacer. La ficha muestra lo que el sistema encontró, en qué archivo y página, y "
                          "la duda que le queda. Un evaluador de la Comisión puede tocar «Confirmar que cumple» o "
                          "«Confirmar que no cumple» (según el caso), cambiar la nota si quiere y guardar la "
                          "confirmación. También puede corregir el resultado o rechazar la propuesta. Queda "
                          "registrado quién decidió y cuándo. Mientras nadie lo confirme, el punto sigue "
                          "pendiente: el sistema no lo confirma por su cuenta."),
                   Termino("Qué es una observación",
                           "Es lo que el sistema propone sobre una oferta entera o sobre un renglón cuando "
                           "encuentra un motivo para dejarlo fuera del orden económico. Lo que antes se llamaba "
                           "descarte hoy se llama «observación» en todas las pantallas. Las observaciones sin decidir figuran en «Observaciones por decidir», "
                           "dentro de lo que hay por hacer. Un evaluador de la Comisión la confirma o la "
                           "rechaza; una oferta o un renglón con la observación confirmada no entra en el "
                           "orden económico."),
                   Termino("Qué es una subsanación",
                          "Si el pliego pide un documento y la oferta no lo trae, el resultado es «Falta "
                          "el documento», no «No cumple». La Comisión puede "
                          "pedir que se subsane. "
                          "Cuando el oferente presenta el documento, se agrega a la oferta y ese requisito se "
                          "evalúa de nuevo."),)),
    7: TextosPaso(
        que_es=("Es el documento donde la Comisión deja asentado el resultado de su evaluación. Se toma del "
                "Portal cuando se publica, o se sube desde un archivo."),
        sirve="Cierra el procedimiento: con el dictamen cargado, pasa a «Terminados».",
        hacer=("Termine los pasos 4 y 6. Si el mantenimiento de las ofertas vence hoy o ya venció, la carga del "
               "dictamen se habilita igual, sin esperar a esos pasos.",
               "Cargue el dictamen: tómelo del Portal o suba el archivo.",
               "Si el Portal ya publicó uno, apruebe su carga.",
               "Exporte la planilla y el cuadro comparativo si los necesita."),
        terminos=(Termino("Qué es la segunda lectura de los «Cumple»",
                          "Es la segunda opinión de un modelo externo. Está en «Evaluación y dictamen», con el "
                          "nombre «Segunda lectura de los «Cumple»». Un "
                          "servicio externo vuelve a leer la cita de cada punto que el sistema dio por «Cumple» y "
                          "dice si la sostiene. Cómo se pide: abra «Evaluación y dictamen», despliegue «Segunda "
                          "lectura de los «Cumple»», mire la lista de lo que saldría y el costo estimado, y use "
                          "«Autorizar el envío». Condiciones: la autoriza un evaluador de la Comisión; entran solo "
                          "los «Cumple» que tienen una cita para releer, que la Comisión todavía no decidió y que "
                          "no tuvieron ya una segunda lectura. El resultado se guarda aparte: no cambia por su cuenta ninguna "
                          "decisión de la Comisión. Lo que sale es la oración citada de la oferta con la anterior "
                          "y la siguiente, el nombre de cada archivo y los datos del Portal citados, tal cual "
                          "figuran. Nunca salen los documentos de identidad, los tributarios, los previsionales, "
                          "los de sanciones, los que el sistema no pudo clasificar con seguridad, los que "
                          "todavía no se clasificaron ni la hoja de compliance. Solo sale lo que un evaluador de "
                          "la Comisión autoriza: ve la lista exacta de puntos y archivos y la autoriza; si la "
                          "lista cambió, tiene que mirarla de nuevo; sin su autorización no sale nada. Hay un "
                          "tope de gasto por procedimiento y por mes."),
                   Termino("Qué es un dictamen",
                          "Lo redacta la Comisión; el sistema no lo escribe. Una vez cargado, el procedimiento "
                          "sale de la lista de abiertos."),)),
}

# «Pregúntele a Evi» (REQ-171 a REQ-173; T-368, ADR-0082): lo que dice el bloque de preguntas.
PREGUNTA_TITULO = "Pregúntele a Evi"
PREGUNTA_ROTULO = "Experimental"
PREGUNTA_PENSANDO = "Evi está pensando…"
PREGUNTA_AVISO = ("Respuesta generada por la IA local. Puede equivocarse: no reemplaza al pliego ni a la decisión "
                  "de la Comisión.")
PREGUNTA_FALLA = "Evi no pudo responder ahora. La guía de arriba sigue disponible."
PREGUNTA_VACIA = "Escriba una pregunta."
