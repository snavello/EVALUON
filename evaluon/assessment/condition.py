"""«No aplica» fundado para toda cláusula condicional (REQ-205; spec 028; plan 028, «REQ-205 · No aplica
fundado»; ADR-0087, que enmienda la regla de la opción del ADR-0070; T-394).

Para cada requisito condicional, antes de leerlo, el sistema comprueba si la condición que pone el
pliego se da en esa oferta. Un requisito es condicional si la matriz lo clasificó así
(`Requirement.applicability == condicional`, con la condición literal en `depends_on`) o, en una matriz
anterior a la clasificación, si nombra una opción (`Requirement.proposed["opcion"]`, como hasta T-393).
El paso agrupa las condiciones distintas (el texto sin acentos ni mayúsculas): una condición que
comparten tres requisitos se comprueba una vez. `services/evaluate.py` hace los pedidos (`condicion-v1`,
una vez por condición y por grupo de documentos de la oferta) y este módulo decide **con código**, no
con el modelo (P3):

| Lo que dijeron los grupos | La condición |
|---|---|
| algún grupo dice `si` con una cita ubicada (y ninguno dice `no` con cita ubicada) | **se da** |
| un grupo dice `si` y otro `no`, los dos con cita ubicada | no se sabe (se contradicen) |
| algún grupo dice `no` con cita ubicada (de la oferta o del Portal), ninguno dice `si`, ninguno señaló una contradicción y se leyó toda la oferta | **no se da**, con la cita |
| ningún grupo cita nada ni dice `si`, y se leyó toda la oferta (`criteria.complete`) | **no se da**, con los documentos leídos nombrados |
| un `si` sin cita ubicada, un `no_consta` que cita dos textos, una cita que no se ubicó | no se sabe |
| lectura incompleta, un grupo con la salida inválida o sin respuesta | no se sabe |

El silencio solo vale con la lectura completa de la oferta, tal como está hoy: sin páginas sin leer,
sin documentos sin lectura y sin grupos salteados. La enmienda de P3 del ADR-0086 no está aprobada y
este módulo no la anticipa. Con la lectura incompleta, ni siquiera el `no` con cita decide «No aplica»
(conservador: la página que no se leyó podría decir lo contrario).

La cotización parcial se decide con el Portal antes que con el modelo (`options._quotes_part`): si el
Portal da una respuesta clara no hay pedido; si no trae los renglones, no se sabe. La regla de la
forma de garantía (`guarantee_form.py`) va antes en `rules.py` y no cambia.

**Doble llave.** El requisito sale «No aplica» solo si, además, su propia lectura no muestra su tema
(`shows_topic`): ninguna cita de la oferta ni del Portal y ningún grupo ni condición concluyó
«cumple» ni «no cumple». Con una conclusión propia se evalúa normal aunque el paso diga que la
condición no se da. **Sin condición usable, nunca «No aplica»**: un requisito condicional sin
`depends_on`, o con uno de una palabra o de menos de `MIN_CHARS` caracteres (la clasificación acepta
cualquier tramo literal: aviso H-1 de la verificación de T-388), se evalúa normal y queda una anomalía.
Si el requisito trae una opción con nombre, la condición es «La oferta usa la opción «…»».

**Si no se sabe**, el punto no sale «No aplica»: queda «no determinado» con su motivo y la pregunta a
la Comisión nombra la condición (`combine.condition_question`). Solo se pisa un resultado que ya
estaba sin determinar o sin documento y sin motivo de otra regla: una fila técnica, un externo o un
informe pendiente siguen su camino.

Lo que se guarda (P6): `facts.regla = condicion_no_se_da` (o `condicion_sin_determinar`),
`facts.aplica = false` en el primer caso (`not_applicable.py`: el resultado es «cumple» y nunca se
muestra ni se cuenta como tal) y `facts.condicion_verificada`: la condición, de dónde salió, la
respuesta, el fundamento, las citas ubicadas o los documentos leídos y qué dijo cada grupo. Cada pedido
queda como un `Step` de propósito `condicion`. La cita del pliego la guarda `_save_pair` como siempre.
"""

import re
from dataclasses import dataclass, field, replace

from evaluon.assessment import combine, criteria, not_applicable, options
from evaluon.assessment.externals import fold

# Qué respuesta tiene la condición.
ANSWER_GIVEN = "se_da"
ANSWER_NOT_GIVEN = "no_se_da"
ANSWER_UNKNOWN = "no_se_sabe"
# En qué se funda que no se dé.
BASIS_QUOTE = "cita"
BASIS_READING = "lectura_completa"
# De dónde salió la condición.
ORIGIN_TENDER = "pliego"
ORIGIN_OPTION = "matriz_opcion"

RULE = not_applicable.CONDITION_RULE
RULE_UNSURE = "condicion_sin_determinar"
# Una condición de una palabra o de menos de esto no es una condición que se pueda comprobar.
MIN_CHARS = 12
MIN_WORDS = 2
# La opción que el Portal responde sin el modelo.
PORTAL_OPTION = "cotizacion_parcial"

ANOMALY_UNUSABLE = "condicion_no_usable"
ANOMALY_YES_WITHOUT_QUOTE = "condicion_si_sin_cita"
ANOMALY_NO_WITHOUT_QUOTE = "condicion_no_sin_cita"
ANOMALY_UNANSWERED = "condicion_sin_respuesta"

# Por qué no se sabe, dicho para la explicación de la celda (lenguaje llano).
WHY = {
    "lectura_incompleta": "hay partes de la oferta que no se pudieron leer",
    "contradiccion": "la lectura de la oferta encontró textos que se contradicen sobre la condición",
    "si_sin_cita": ("la lectura dijo que la condición se da, pero la oración que citó no se "
                    "encontró en los documentos de la oferta"),
    "citas_sin_ubicar": ("la lectura citó un texto sobre la condición que no se encontró en los "
                         "documentos de la oferta"),
    "salida_invalida": "la lectura de la condición no dio una respuesta utilizable",
    "sin_respuesta": "el sistema no obtuvo respuesta a tiempo al comprobar la condición",
    "portal_sin_renglones": "el Portal no tiene los renglones del procedimiento",
    "sin_lectura": "no hay documentos de la oferta que leer",
    "no_entra": "la condición es demasiado larga para comprobarla junto con los documentos",
    "no_se_comprobo": "la condición no se comprobó",
}
# La causa que cuenta como lectura incompleta (la duda se llama así) y las demás.
INCOMPLETE_WHY = ("lectura_incompleta",)
# Los motivos con que otra regla o el flujo ya decidió el punto: no se pisan.
_OTHER_DOUBTS = (combine.EXTERNAL, combine.PENDING_REPORT, combine.UNREADABLE, combine.NOT_EVALUATED,
                 combine.MISMATCH, combine.IN_PORTAL, combine.NO_CITATION, combine.UNCORROBORATED,
                 combine.CONTRADICTION)


@dataclass(frozen=True)
class Condition:
    """La condición que pone el pliego para un requisito: su texto, su clave (sin acentos ni
    mayúsculas), de dónde salió y la opción de la matriz si la nombró."""

    text: str
    key: str
    origin: str = ORIGIN_TENDER
    option: str = ""


def _usable(text):
    words = re.findall(r"\w+", text or "")
    return len((text or "").strip()) >= MIN_CHARS and len(words) >= MIN_WORDS


def _from_option(name):
    return Condition(f"La oferta usa la opción «{options.label(name)}»",
                     fold(f"La oferta usa la opción {options.label(name)}"), ORIGIN_OPTION, name)


def of_requirement(requirement):
    """`(condición, problema)` de un requisito: `(None, "")` si no es condicional; `(None, motivo)` si
    lo es y no trae una condición que se pueda comprobar (nunca saldrá «No aplica»); si no, la
    condición. La cotización parcial manda sobre el texto del pliego: la responde el Portal."""
    option = options.option_of(requirement)
    conditional = getattr(requirement, "applicability", "") == "condicional"
    if not conditional and not option:
        return None, ""
    if option == PORTAL_OPTION:
        return _from_option(option), ""
    wrote = (getattr(requirement, "depends_on", "") or "").strip()
    if _usable(wrote):
        return Condition(" ".join(wrote.split()), fold(wrote), ORIGIN_TENDER, option), ""
    if option in options.NAMES:
        return _from_option(option), ""
    if not wrote:
        return None, "sin_condicion"
    return None, "condicion_muy_corta"


@dataclass
class Entry:
    """Una condición distinta de la oferta y los pares que dependen de ella."""

    condition: Condition
    pairs: list = field(default_factory=list)


def collect(pairs):
    """`{clave: Entry}` con las condiciones distintas de los pares, en el orden en que aparecen. Un
    requisito condicional sin condición usable no entra: queda sin condición y con la anomalía
    `condicion_no_usable` en su par."""
    found = {}
    for pair in pairs:
        if not getattr(pair.text, "quotes", True):
            continue   # sin la cita del pliego el requisito no se lee ni se comprueba su condición
        condition, problem = of_requirement(pair.requirement)
        if condition is None:
            if problem:
                pair.anomalies.append({"type": ANOMALY_UNUSABLE,
                                       "requirement": pair.requirement.number, "motivo": problem})
            continue
        found.setdefault(condition.key, Entry(condition)).pairs.append(pair)
    return found


@dataclass
class GroupAnswer:
    """Lo que dijo un grupo de documentos sobre una condición, ya controlado por el sistema: `raw`, lo
    que escribió el modelo; `effective`, lo que cuenta (un `si` o un `no` valen solo con una cita
    ubicada); `quotes`, las citas ubicadas (`{"tipo": "oferta", "documento", "pagina", "texto"}` o
    `{"tipo": "portal", "texto"}`); `wrote`, cuántas citas escribió el modelo; `problem`, si el grupo
    no se pudo leer (`salida_invalida`, `sin_respuesta`); `steps`, los pasos de la evaluación."""

    index: int
    raw: str = ""
    effective: str = "no_consta"
    quotes: list = field(default_factory=list)
    wrote: int = 0
    problem: str = ""
    explanation: str = ""
    steps: list = field(default_factory=list)

    def record(self):
        return {"grupo": self.index, "respondio": self.raw or None, "cuenta": self.effective,
                "citas_escritas": self.wrote, "citas_ubicadas": len(self.quotes),
                "problema": self.problem, "pasos": list(self.steps)}


def effective_answer(raw, quotes):
    """Lo que cuenta de lo que dijo el modelo: `si` y `no` valen solo con una cita ubicada."""
    return raw if raw in ("si", "no") and quotes else "no_consta"


def decide(answers, *, complete):
    """`(respuesta, fundamento, por qué no se sabe)` según lo que dijo cada grupo (ver la tabla del
    módulo). `complete`: se leyó toda la oferta (sin páginas ni documentos sin leer ni grupos
    salteados). Nunca decide «no se da» por un grupo que no respondió ni por una cita que no se ubicó."""
    if not answers:
        return ANSWER_UNKNOWN, "", "sin_lectura"
    effective = {a.effective for a in answers}
    if "si" in effective and "no" in effective:
        return ANSWER_UNKNOWN, "", "contradiccion"
    if "si" in effective:
        return ANSWER_GIVEN, BASIS_QUOTE, ""
    failed = next((a for a in answers if a.problem), None)
    if failed is not None:
        return ANSWER_UNKNOWN, "", failed.problem
    if any(a.raw == "si" for a in answers):
        return ANSWER_UNKNOWN, "", "si_sin_cita"
    if any(a.raw == "no_consta" and a.wrote for a in answers):
        return ANSWER_UNKNOWN, "", "contradiccion"
    if "no" in effective:
        if not complete:
            return ANSWER_UNKNOWN, "", "lectura_incompleta"
        return ANSWER_NOT_GIVEN, BASIS_QUOTE, ""
    if any(a.wrote for a in answers):
        return ANSWER_UNKNOWN, "", "citas_sin_ubicar"
    if not complete:
        return ANSWER_UNKNOWN, "", "lectura_incompleta"
    return ANSWER_NOT_GIVEN, BASIS_READING, ""


@dataclass
class Verdict:
    """La respuesta del paso de la condición, que se deja en el par: la condición, si se da, no se da
    o no se sabe, en qué se funda, las citas ubicadas que lo muestran, los documentos leídos y lo que
    dijo cada grupo."""

    condition: Condition
    answer: str
    basis: str = ""
    why: str = ""
    quotes: list = field(default_factory=list)
    documents: list = field(default_factory=list)
    groups: list = field(default_factory=list)
    requests: int = 0
    instruction: dict | None = None

    def record(self):
        """`facts.condicion_verificada` (P6): todo lo que se comprobó, para reconstruirlo."""
        data = {"condicion": self.condition.text, "origen": self.condition.origin,
                "opcion": self.condition.option, "respuesta": self.answer,
                "fundamento": self.basis, "por_que_no_se_sabe": self.why,
                "citas": list(self.quotes), "documentos_leidos": list(self.documents),
                "grupos": [g.record() for g in self.groups], "pedidos": self.requests}
        if self.instruction:
            data["instruccion"] = dict(self.instruction)
        return data


def verdict_of(condition, answers, *, complete, documents, requests=0, instruction=None):
    """El `Verdict` de una condición a partir de lo que dijo cada grupo."""
    answer, basis, why = decide(answers, complete=complete)
    quotes = []
    if answer != ANSWER_UNKNOWN and basis == BASIS_QUOTE:
        wanted = "si" if answer == ANSWER_GIVEN else "no"
        quotes = [q for a in answers if a.effective == wanted for q in a.quotes]
    return Verdict(condition, answer, basis, why, quotes, list(documents), list(answers), requests,
                   instruction)


def portal_verdict(condition, offer, *, documents=()):
    """La cotización parcial según el Portal, sin pedirle nada al modelo: si cotizó menos que lo pedido
    en algún renglón la oferta la usa; si cotizó todo, no; sin los renglones, no se sabe."""
    quotes_part = options._quotes_part(offer)
    if quotes_part is None:
        return Verdict(condition, ANSWER_UNKNOWN, "", "portal_sin_renglones",
                       documents=list(documents))
    if quotes_part:
        cite = {"tipo": "portal", "texto": "El Portal informa que la oferta cotizó una parte de lo "
                "pedido: un renglón sin precio o con menos cantidad que la del procedimiento."}
        return Verdict(condition, ANSWER_GIVEN, BASIS_QUOTE, "", [cite], list(documents))
    cite = {"tipo": "portal", "texto": "El Portal informa la cotización de todos los renglones del "
            "procedimiento por la cantidad pedida."}
    return Verdict(condition, ANSWER_NOT_GIVEN, BASIS_QUOTE, "", [cite], list(documents))


# --- La regla de `rules.py` -----------------------------------------------------------------------


def _concluded(value):
    return value in ("cumple", "no_cumple")


def _says_something(item):
    """Si una condición que revisó el modelo (`pair.conditions`) dice algo del tema: concluyó «cumple» o
    «no cumple» (también la que el sistema bajó por no tener su cita) o trae un dato aunque quede sin
    determinar."""
    result = item.get("resultado_modelo") or item.get("resultado")
    if _concluded(result) or _concluded(item.get("resultado")):
        return True
    return bool((item.get("dato") or "").strip()) and result != "no_consta"


def shows_topic(pair, verdict):
    """Si la propia lectura del requisito muestra su tema (la segunda llave): una cita de la oferta,
    un dato del Portal, una conclusión «cumple» o «no cumple» del requisito, de un grupo o de una de
    sus condiciones, o una conclusión que el sistema no pudo sostener (sin cita, sin corroborar o
    contradicha). Para la cotización parcial, lo que el Portal cita del total no cuenta: lo que
    muestra la opción es la cotización por renglón (`options._quotes_part`)."""
    combined = pair.combined
    groups = getattr(pair, "groups", None) or []
    parcial = verdict.condition.option == PORTAL_OPTION
    if combined.citations or any(getattr(g, "citations", None) for g in groups):
        return True
    if not parcial and (combined.portal or any(getattr(g, "portal", None) for g in groups)):
        return True
    if _concluded(combined.outcome) or _concluded(combined.proposed) or combined.proposed:
        return True
    if combined.doubt in (combine.NO_CITATION, combine.UNCORROBORATED, combine.CONTRADICTION):
        return True
    # La marca `usa_opcion = si` de la lectura del requisito (la regla anterior la respetaba).
    if "si" in (getattr(pair, "option_use", None) or {}).values():
        return True
    # La lectura del propio requisito no se hizo (no respondió o no dio una salida utilizable): no hay
    # nada que mostrar que no muestre su tema, y «No aplica» necesita esa segunda llave (P3).
    if combined.doubt in (combine.NOT_EVALUATED, combine.DOUBT):
        return True
    if any(_concluded(getattr(g, "result", "")) for g in groups):
        return True
    # Las condiciones de todos los grupos, no solo las del grupo que sostiene el resultado.
    records = [item for found in (getattr(pair, "conditions", None) or {}).values()
               for item in found]
    return any(_says_something(item) for item in records + criteria.conditions_of(pair))


def _read_titles(ctx):
    titles = criteria.documents_read(ctx)
    return ", ".join(f"«{t}»" for t in titles) if titles else "todos los documentos de la oferta"


def _quote_text(quote):
    if quote.get("tipo") == "portal":
        return f"el Portal informa: {quote['texto']}"
    where = f" ({quote['documento']}, página {quote['pagina']})" if quote.get("documento") else ""
    return f"la oferta dice: «{quote['texto']}»{where}"


def _not_applicable(pair, ctx, verdict):
    combined = pair.combined
    text = verdict.condition.text
    titles = criteria.documents_read(ctx)
    if verdict.basis == BASIS_QUOTE:
        shown = "; ".join(_quote_text(q) for q in verdict.quotes)
        why = f"el pliego pone la condición «{text}» y no se da: {shown}"
    else:
        why = (f"el pliego pone la condición «{text}» y ni los documentos de la oferta "
               f"({_read_titles(ctx)}) ni el Portal muestran que se dé; los documentos se leyeron "
               "completos")
    return replace(
        combined, outcome=combine.OUT_CUMPLE, doubt="", citations=[], supports=[], portal=[],
        question="", ask=False, proposed="", unread_warning=False,
        explanation=f"No aplica: {why}.",
        facts={**combined.facts, "regla": RULE, "aplica": False,
               "condicion_verificada": verdict.record(), "documentos_leidos": titles})


def _unsure(pair, verdict, why):
    combined = pair.combined
    text = verdict.condition.text
    reason = WHY.get(why, WHY["no_se_comprobo"])
    incomplete = why in INCOMPLETE_WHY
    record = {**verdict.record(), "respuesta": ANSWER_UNKNOWN, "respuesta_del_paso": verdict.answer,
              "por_que_no_se_sabe": why}
    return replace(
        combined, outcome=combine.OUT_NO_DETERMINADO,
        doubt=combine.INCOMPLETE if incomplete else combine.NO_DATA, ask=True, proposed="",
        question=combine.condition_question(text),
        explanation=(f"No se puede afirmar si se da la condición «{text}»: {reason}. Mientras no se "
                     "sepa, el requisito no se da por no aplicable."),
        facts={**combined.facts, "regla": RULE_UNSURE, "condicion_verificada": record})


def _may_override(pair):
    """Si el resultado del par se puede cambiar por «no se sabe si se da la condición»: solo uno que ya
    estaba sin determinar o sin documento, sin el motivo de otra regla ni de la lectura del requisito, y
    que no es una fila técnica (la decide `technical.rule`)."""
    combined = pair.combined
    if getattr(pair.requirement, "category", "") == "tecnico":
        return False
    if combined.outcome not in (combine.OUT_NO_DETERMINADO, combine.OUT_SIN_DOCUMENTO):
        return False
    return combined.doubt not in _OTHER_DOUBTS


def rule(pair, ctx):
    """La regla de `rules.py` (lugar de la que era `options.rule`): devuelve el resultado nuevo del par
    o `None`. «No aplica» solo con la condición que no se da (`condition.decide`), la lectura completa
    (`criteria.complete`), la cita del requisito ubicada en el pliego y la propia lectura del requisito
    sin mostrar su tema (la doble llave); sin respuesta de la condición, o con una condición que se da,
    no decide. Si no se sabe, «no determinado» con la pregunta que nombra la condición."""
    verdict = getattr(pair, "condition", None)
    combined = pair.combined
    if verdict is None or combined is None or verdict.answer == ANSWER_GIVEN:
        return None
    if not getattr(pair.text, "quotes", None):
        # Sin la cita del requisito ubicada en el pliego no se sabe a qué alcanza la condición.
        return None
    if shows_topic(pair, verdict):
        return None
    if verdict.answer == ANSWER_NOT_GIVEN:
        if criteria.complete(combined):
            return _not_applicable(pair, ctx, verdict)
        why = "lectura_incompleta"
    else:
        why = verdict.why
    if not _may_override(pair):
        return None
    return _unsure(pair, verdict, why)
