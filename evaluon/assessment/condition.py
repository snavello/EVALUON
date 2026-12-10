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
| ningún grupo dice `si` ni `no` con cita ubicada y se leyó toda la oferta (`criteria.complete`): todos `no_consta`, con o sin un párrafo copiado al lado (T-465, REQ-234) | **no se da**, con los documentos leídos nombrados; el párrafo ubicado se guarda como `texto_mirado` y no decide la condición. Si hay `texto_mirado` y la lectura del requisito no muestra su tema, el punto no sale «No aplica»: «Para revisar» por `no_consta_con_texto_mirado` (T-475, ADR-0104, punto 9); igual si el párrafo se escribió y no se ubicó: `no_consta_con_cita_sin_ubicar` (T-476) |
| un `si` sin cita ubicada, un `no_consta` que cita dos textos (se contradicen), una cita de un `no` que no se ubicó | no se sabe |
| un `no_consta` con un párrafo y la lectura incompleta o un `no` con cita ubicada al lado | no se sabe |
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

**Manda la condición, salvo contradicción (T-465, REQ-235; ADR-0104, decisión 3).** Si la condición no se da
y eso se funda en una cita (de la oferta o del Portal; `BASIS_QUOTE`) y la oferta se leyó completa, las
conclusiones de la lectura propia ya no la frenan: si no se le oponen (concluyó «cumple» o solo trajo
citas y datos sueltos) el punto es «No aplica» y `facts.condicion_verificada.lectura_propia` guarda la
conclusión dejada de lado; si concluyó «no cumple» (resultado, propuesto, grupo o condición) o el campo
cerrado `usa_opcion` dice `si`, va a «Para revisar» por `_unsure` con
`por_que_no_se_sabe = lectura_contradice_condicion`, el nombre «Falta saber si este punto aplica»
(`condicion_sin_determinar`) y las dos conclusiones guardadas. Una conclusión que no se pudo sostener
(`_unsound`) sigue bloqueando. La condición fundada en «no consta» (`BASIS_READING`) conserva la doble
llave tal como está. Ninguna regla lee palabras del texto libre del modelo: solo campos cerrados.

**La misma cita no es «tema mostrado» (T-411, ajuste A).** Si la condición «no se da» por una cita de
la oferta, las citas de la lectura propia del requisito que son ESE mismo texto no cuentan en la doble
llave: el el mismo documento y un tramo contenido en el de la condición que cubra al menos la mitad de su largo
(`_same_text`; sin posiciones, mismo documento, misma página y el texto dentro del otro). Si todas las citas de la oferta de la lectura
propia son de ese tipo, tampoco cuenta su conclusión («cumple» o «no cumple»): sale «No aplica» y
`facts.condicion_verificada.lectura_propia_mismo_texto` guarda qué citas se ignoraron (P6). Cualquier otra
cita de la oferta, un dato del Portal o una conclusión apoyada en otra cita: doble llave como siempre. Si
dos citas pueden ser o no el mismo texto, no lo son. Con la lectura incompleta, la marca `usa_opcion = si`
y las dudas de la lectura no cambia nada.

**Portal que muestra que la condición no se da (T-420, 2026-12-08, ADR-0098).** Solo si el SISTEMA comprobó
la condición con un dato del Portal (`portal_grounded`: la opción del Portal, sin grupos ni pedidos al modelo,
como la da `portal_verdict`; un «no se da» que leyó el modelo, aunque cite un bloque del Portal, no entra), las
citas sueltas de la lectura propia (de la oferta o del Portal) y el dato de una condición que no concluyó dejan
de contar como «tema mostrado»; `facts.condicion_verificada.lectura_propia_sin_conclusion` guarda cuántas y
de qué tipo (P6). Decisión del responsable: el «No aplica» «sigue bloqueándolo si la lectura llegó a una
conclusión propia ("cumple" o "no cumple")»; aceptó que, si el dato del Portal estuviera mal cargado y la oferta
lo desmintiera sin que la lectura concluya nada, saldría un «No aplica» de más: «La Comisión igual lo confirma
o lo corrige». Siguen bloqueando toda conclusión propia (resultado, `proposed`, grupo o condición con resultado
«cumple» o «no cumple»), la que no se pudo sostener, la marca `usa_opcion = si` y la lectura que no se hizo. Con
algo suelto de lado, tampoco sale «No aplica» un par con el motivo de otra regla, una fila técnica, un resultado
con `facts.regla` ni con la lectura incompleta (queda como antes). Las condiciones que salen de lo que leyó el
modelo conservan la doble llave.

**Si no se sabe**, el punto no sale «No aplica»: queda «no determinado» con su motivo y la pregunta a
la Comisión nombra la condición (`combine.condition_question`). Desde T-411 (ajuste B) lo dice aunque la
lectura propia tenga citas: queda `condicion_sin_determinar` con esas citas a la vista; el «no cumple» de la
lectura propia no queda firme (el requisito podría no aplicar) y solo se conserva su «cumple» con cita
ubicada (si aplica se cumple y si no, da igual). No se pisa una fila técnica, un resultado de otra regla
(`facts.regla`), un externo, un informe pendiente ni un punto `no_se_pudo_evaluar` o con la lectura
inválida.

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

# La condición no se da y la lectura del requisito concluyó otra cosa (REQ-235, T-465).
WHY_CONTRADICTS = "lectura_contradice_condicion"
# Por qué no se sabe, dicho para la explicación de la celda (lenguaje llano).
WHY = {
    "lectura_incompleta": "hay partes de la oferta que no se pudieron leer",
    "contradiccion": "la lectura de la oferta encontró textos que se contradicen sobre la condición",
    "si_sin_cita": ("la lectura dijo que la condición se da, pero la oración que citó no se "
                    "encontró en los documentos de la oferta"),
    "citas_sin_ubicar": ("la lectura citó un texto sobre la condición que no se encontró en los "
                         "documentos de la oferta"),
    "cita_sin_respuesta": ("la lectura citó un texto sobre la condición pero no dijo si se da, y no hay "
                           "otro dato que lo decida"),
    "salida_invalida": "la lectura de la condición no dio una respuesta utilizable",
    "sin_respuesta": "el sistema no obtuvo respuesta a tiempo al comprobar la condición",
    "portal_sin_renglones": "el Portal no tiene los renglones del procedimiento",
    "sin_lectura": "no hay documentos de la oferta que leer",
    "no_entra": "la condición es demasiado larga para comprobarla junto con los documentos",
    "no_se_comprobo": "la condición no se comprobó",
}
# La causa de T-465 va aparte de `WHY`: la frase llana de la ficha (`opinion.UNKNOWN_CONDITION`) es de T-470.
# T-475 (REQ-234, ADR-0104 punto 9): la condición «no se da» por un «no consta» con un párrafo ubicado y la
# lectura del requisito no muestra su tema.
WHY_LOOKED = "no_consta_con_texto_mirado"
# T-476 (REQ-234; ADR-0104, punto 9): lo mismo con un párrafo que la lectura escribió y el sistema no ubicó
# en los archivos (`citas_escritas > citas_ubicadas`); no hay párrafo que mostrar.
WHY_UNLOCATED = "no_consta_con_cita_sin_ubicar"
WHY_OWN = {WHY_CONTRADICTS: ("la oferta muestra que la condición no se da, pero la lectura del requisito "
                              "concluyó que no se cumple"),
           WHY_LOOKED: ("la lectura no encontró que la condición se dé, pero copió un párrafo de la oferta "
                        "que conviene mirar, y la lectura del requisito no muestra nada sobre el tema"),
           WHY_UNLOCATED: ("la lectura no encontró que la condición se dé, pero escribió un párrafo que el "
                           "sistema no pudo ubicar en los archivos de la oferta, y la lectura del requisito "
                           "no muestra nada sobre el tema")}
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
    if sum(a.wrote for a in answers if a.raw == "no_consta") >= 2:
        # La instrucción pide citar los dos textos de una contradicción (T-401, H4): con uno solo no lo es.
        return ANSWER_UNKNOWN, "", "contradiccion"
    if any(a.raw == "no_consta" and a.wrote for a in answers):
        # REQ-234 (T-465): con la oferta leída completa y sin un `no` con cita ubicada, el campo cerrado
        # `no_consta` manda: el párrafo copiado al lado no decide (sigue abajo, como si no lo hubiera).
        if not complete or "no" in effective:
            located = any(a.raw == "no_consta" and a.wrote and a.quotes for a in answers)
            return ANSWER_UNKNOWN, "", "cita_sin_respuesta" if located else "citas_sin_ubicar"
    if "no" in effective:
        if not complete:
            return ANSWER_UNKNOWN, "", "lectura_incompleta"
        return ANSWER_NOT_GIVEN, BASIS_QUOTE, ""
    if any(a.wrote for a in answers if a.raw != "no_consta"):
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
    looked: list = field(default_factory=list)

    def record(self):
        """`facts.condicion_verificada` (P6): todo lo que se comprobó, para reconstruirlo."""
        data = {"condicion": self.condition.text, "origen": self.condition.origin,
                "opcion": self.condition.option, "respuesta": self.answer,
                "fundamento": self.basis, "por_que_no_se_sabe": self.why,
                "citas": list(self.quotes), "documentos_leidos": list(self.documents),
                "grupos": [g.record() for g in self.groups], "pedidos": self.requests}
        if self.looked:
            data["texto_mirado"] = list(self.looked)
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
    looked = []
    if answer == ANSWER_NOT_GIVEN and basis == BASIS_READING:
        # REQ-234: el párrafo que el sistema ubicó en los archivos se guarda para mostrarlo como lo que
        # miró; no decide. Uno que no se ubicó solo se cuenta (`citas_escritas`, `citas_ubicadas`).
        looked = [q for a in answers if a.raw == "no_consta" for q in a.quotes]
    return Verdict(condition, answer, basis, why, quotes, list(documents), list(answers), requests,
                   instruction, looked)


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


def _says_something(item, ctx=None):
    """Si una condición que revisó el modelo (`pair.conditions`) dice algo del tema: concluyó «cumple» o
    «no cumple» (también la que el sistema bajó por no tener su cita) o trae un dato aunque quede sin
    determinar."""
    result = item.get("resultado_modelo") or item.get("resultado")
    if _concluded(result) or _concluded(item.get("resultado")):
        return True
    if criteria.says_no_content(item, ctx):
        # T-401 (H4): un dato que solo cuenta que no se encontró nada es un comentario del modelo.
        return False
    return bool((item.get("dato") or "").strip()) and result != "no_consta"


def _bounds(cite):
    """`(id del documento, inicio, fin)` de una cita (ubicada o del registro), o `None` si no los trae."""
    if isinstance(cite, dict):
        found = (cite.get("documento_id"), cite.get("inicio"), cite.get("fin"))
    else:
        document = getattr(cite, "document", None)
        found = (getattr(document, "pk", None), getattr(cite, "char_start", None),
                 getattr(cite, "char_end", None))
    return found if all(isinstance(v, int) and not isinstance(v, bool) for v in found) else None


def _where(cite):
    """`(título del documento, página, texto)` de una cita (ubicada o del registro)."""
    if isinstance(cite, dict):
        return cite.get("documento"), cite.get("pagina"), cite.get("texto")
    return (getattr(getattr(cite, "document", None), "title", None), getattr(cite, "page", None),
            getattr(cite, "text", None))


def _same_text(cite, quote):
    """Si `cite` (una cita de la lectura propia) es el mismo texto que `quote` (la cita que prueba que la
    condición no se da), como lo compara el sistema (no el modelo): su tramo está contenido en el de
    `quote` (o es igual) y cubre al menos la mitad de su largo y `MIN_CHARS` caracteres. Una cita que
    contiene a `quote` y se extiende más allá, que solo se solapa en parte o que es un fragmento corto
    no es el mismo texto (T-411, H1 y H2). Sin posiciones en las dos: el mismo documento (título) y
    página y el texto de `cite` (sin acentos, mayúsculas ni espacios) dentro del de `quote`, con el
    mismo mínimo de largo. Ante la duda, no lo son."""
    one, other = _bounds(cite), _bounds(quote)
    if one and other:
        size = one[2] - one[1]
        return (one[0] == other[0] and other[1] <= one[1] and one[2] <= other[2]
                and size >= MIN_CHARS and size * 2 >= other[2] - other[1])
    (title, page, text), (title2, page2, text2) = _where(cite), _where(quote)
    if not title or title != title2 or page is None or page != page2:
        return False
    mine, theirs = fold(text or ""), fold(text2 or "")
    return (len(mine) >= MIN_CHARS and len(mine) * 2 >= len(theirs) and mine in theirs)


def _own_citations(pair):
    """Las citas de la oferta de la lectura propia del requisito: las del resultado y las de cada grupo."""
    found = list(pair.combined.citations or [])
    for group in getattr(pair, "groups", None) or []:
        found += [c for c in (getattr(group, "citations", None) or []) if c not in found]
    return found


def _echo(pair, verdict):
    """Las citas de la lectura propia que son el mismo texto que prueba que la condición no se da, si TODAS
    las citas de la oferta de la lectura propia lo son (ajuste A de T-411); si no, `[]`."""
    if verdict.answer != ANSWER_NOT_GIVEN or verdict.basis != BASIS_QUOTE:
        return []
    proofs = [q for q in verdict.quotes if q.get("tipo") == "oferta"]
    own = _own_citations(pair)
    if not proofs or not own:
        return []
    if not all(any(_same_text(c, q) for q in proofs) for c in own):
        return []
    records = []
    for cite in own:
        title, page, text = _where(cite)
        record = {"tipo": "oferta", "documento": title, "pagina": page, "texto": text}
        bounds = _bounds(cite)
        if bounds:
            record.update(documento_id=bounds[0], inicio=bounds[1], fin=bounds[2])
        records.append(record)
    return records


def _supported_elsewhere(item, proofs, ctx=None):
    """Si una condición que revisó el modelo dice algo del tema con una cita que no es la de la condición
    (o sin cita): cuenta en la doble llave."""
    if not _says_something(item, ctx):
        return False
    cite = item.get("cita")
    return not (cite and any(_same_text(cite, q) for q in proofs))


def portal_grounded(verdict):
    """Si el «no se da» lo comprobó el SISTEMA con un dato del Portal (`portal_verdict`), sin pedirle nada al
    modelo: la condición es la opción del Portal (`PORTAL_OPTION`, que `of_requirement` siempre manda a
    `portal_verdict`), no hay grupos ni pedidos al modelo (`requests == 0`) y las citas son del Portal. El
    modelo no puede producir esa combinación: sus citas de un bloque del Portal vienen con grupos y pedidos
    (T-420, H-420-1; ADR-0098)."""
    quotes = verdict.quotes or []
    return (verdict.answer == ANSWER_NOT_GIVEN and verdict.basis == BASIS_QUOTE
            and verdict.condition.option == PORTAL_OPTION
            and not verdict.groups and not verdict.requests
            and bool(quotes) and all(q.get("tipo") == "portal" for q in quotes))


def _set_aside(pair, aside):
    """Anota en `aside` cuántas citas sueltas de la lectura propia (de la oferta y del Portal) y cuántas
    condiciones con un dato sin conclusión se dejaron de lado (P6; cada condición una vez)."""
    groups = getattr(pair, "groups", None) or []
    own = _own_citations(pair)
    portal = list(pair.combined.portal or [])
    for group in groups:
        portal += [c for c in (getattr(group, "portal", None) or []) if c not in portal]
    records = [item for found in (getattr(pair, "conditions", None) or {}).values()
               for item in found] + criteria.conditions_of(pair)
    loose = []
    for item in records:
        if (item.get("dato") or "").strip() and item not in loose:
            loose.append(item)
    for key, count in (("citas_oferta", len(own)), ("citas_portal", len(portal)),
                       ("condiciones_con_dato_sin_conclusion", len(loose))):
        if count:
            aside[key] = count


def _concluded_by_reading(pair, ctx=None):
    """Si la lectura propia llegó a una conclusión («cumple» o «no cumple») o a una que no se pudo sostener:
    lo que sigue bloqueando el «No aplica» cuando el Portal muestra que la condición no se da. Una cita
    suelta o el dato de una condición sin conclusión no bloquean."""
    combined = pair.combined
    groups = getattr(pair, "groups", None) or []
    if _concluded(combined.outcome) or _concluded(combined.proposed) or combined.proposed:
        return True
    if combined.doubt in (combine.NO_CITATION, combine.UNCORROBORATED, combine.CONTRADICTION,
                          combine.NOT_EVALUATED, combine.DOUBT):
        return True
    if "si" in (getattr(pair, "option_use", None) or {}).values():
        return True
    if any(_concluded(getattr(g, "result", "")) for g in groups):
        return True
    records = [item for found in (getattr(pair, "conditions", None) or {}).values()
               for item in found] + criteria.conditions_of(pair)
    return any(_concluded(item.get("resultado_modelo") or item.get("resultado"))
               or _concluded(item.get("resultado")) for item in records)


def _protected(pair):
    """Si el par lo trata otra regla o causa y una cita suelta no alcanza para pisarlo: fila técnica,
    resultado con `facts.regla` o motivo de `_OTHER_DOUBTS` (H-420-3)."""
    combined = pair.combined
    return (getattr(pair.requirement, "category", "") == "tecnico" or bool((combined.facts or {}).get("regla"))
            or combined.doubt in _OTHER_DOUBTS)


def shows_topic(pair, verdict, ignored=None, ctx=None, aside=None):
    """Si la propia lectura del requisito muestra su tema (la segunda llave): una cita de la oferta,
    un dato del Portal, una conclusión «cumple» o «no cumple» del requisito, de un grupo o de una de
    sus condiciones, o una conclusión que el sistema no pudo sostener (sin cita, sin corroborar o
    contradicha). Para la cotización parcial, lo que el Portal cita del total no cuenta: lo que
    muestra la opción es la cotización por renglón (`options._quotes_part`). Ajuste A (T-411): si todas
    las citas de la oferta de la lectura propia son el mismo texto que prueba que la condición no se da
    (`_echo`), ni esas citas ni las conclusiones apoyadas en ellas cuentan; `ignored` (una lista) recibe
    esas citas."""
    combined = pair.combined
    groups = getattr(pair, "groups", None) or []
    if portal_grounded(verdict):
        # T-420 (ADR-0098): con el Portal mostrando que no se da, una cita suelta no es «tema mostrado».
        if _concluded_by_reading(pair, ctx):
            return True
        found = {}
        _set_aside(pair, found)
        if found and (_protected(pair) or not criteria.complete(combined)):
            return True   # con una cita suelta, el resguardo de antes: otra regla o lectura incompleta (H-420-3/4)
        if aside is not None:
            aside.update(found)
        return False
    parcial = verdict.condition.option == PORTAL_OPTION
    echo = _echo(pair, verdict)
    if not echo and (combined.citations or any(getattr(g, "citations", None) for g in groups)):
        return True
    if not parcial and (combined.portal or any(getattr(g, "portal", None) for g in groups)):
        return True
    if not echo and (_concluded(combined.outcome) or _concluded(combined.proposed)
                     or combined.proposed):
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
    if not echo and any(_concluded(getattr(g, "result", "")) for g in groups):
        return True
    # Las condiciones de todos los grupos, no solo las del grupo que sostiene el resultado.
    records = [item for found in (getattr(pair, "conditions", None) or {}).values()
               for item in found] + criteria.conditions_of(pair)
    if echo:
        proofs = [q for q in verdict.quotes if q.get("tipo") == "oferta"]
        if any(_supported_elsewhere(item, proofs, ctx) for item in records):
            return True
        if ignored is not None:
            ignored.extend(echo)
        return False
    return any(_says_something(item, ctx) for item in records)


def _read_titles(ctx):
    titles = criteria.documents_read(ctx)
    return ", ".join(f"«{t}»" for t in titles) if titles else "todos los documentos de la oferta"


def _quote_text(quote):
    if quote.get("tipo") == "portal":
        return f"el Portal informa: {quote['texto']}"
    where = f" ({quote['documento']}, página {quote['pagina']})" if quote.get("documento") else ""
    return f"la oferta dice: «{quote['texto']}»{where}"


def _not_applicable(pair, ctx, verdict, ignored=(), aside=None, set_aside=False):
    combined = pair.combined
    text = verdict.condition.text
    titles = criteria.documents_read(ctx)
    record = verdict.record()
    if set_aside:
        record["lectura_propia"] = _own_record(pair)   # REQ-235: la conclusión que se dejó de lado
    if ignored:
        record["lectura_propia_mismo_texto"] = list(ignored)
    if aside:
        record["lectura_propia_sin_conclusion"] = dict(aside)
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
               "condicion_verificada": record, "documentos_leidos": titles})


def _own_record(pair):
    """La conclusión de la lectura propia del requisito, para guardarla junto a la de la condición (P6)."""
    combined = pair.combined
    record = {"resultado": combined.outcome, "citas": len(combined.citations or [])}
    if combined.proposed:
        record["propuesto"] = combined.proposed
    return record


def _own_conclusions(pair):
    """Las conclusiones («cumple» o «no cumple») de la lectura propia: del resultado, de lo propuesto, de
    cada grupo y de cada condición que revisó el modelo. Solo campos cerrados."""
    combined = pair.combined
    found = {combined.outcome, combined.proposed}
    found |= {getattr(g, "result", "") for g in getattr(pair, "groups", None) or []}
    records = [item for items in (getattr(pair, "conditions", None) or {}).values()
               for item in items] + criteria.conditions_of(pair)
    for item in records:
        found |= {item.get("resultado_modelo"), item.get("resultado")}
    return {c for c in found if _concluded(c)}


def _unsound(pair):
    """Si la conclusión de la lectura propia no se pudo sostener o el par lo trata otra regla o causa: sigue
    bloqueando el «No aplica» (`_protected` y las dudas de la lectura)."""
    return _protected(pair) or pair.combined.doubt in (
        combine.NO_CITATION, combine.UNCORROBORATED, combine.CONTRADICTION, combine.NOT_EVALUATED,
        combine.DOUBT)


def _decided_by_condition(pair, verdict):
    """REQ-235 (T-465; ADR-0104, decisión 3): con la condición que no se da fundada en una cita de la
    oferta o en un dato del Portal, manda la condición. Devuelve `"no_aplica"` si la lectura propia no se
    le opone (concluyó «cumple» o solo trajo citas y datos sueltos), `"contradice"` si concluyó «no
    cumple» o marcó `usa_opcion = si`, y `None` si no se suelta (fundada en «no consta», una conclusión que
    no se pudo sostener o una lectura que no se hizo). Solo con campos cerrados."""
    if verdict.basis != BASIS_QUOTE or _unsound(pair):
        return None
    if combine.OUT_NO_CUMPLE in _own_conclusions(pair) or "si" in (
            getattr(pair, "option_use", None) or {}).values():
        return "contradice"
    return "no_aplica"


def _unsure(pair, verdict, why):
    combined = pair.combined
    text = verdict.condition.text
    reason = WHY_OWN.get(why) or WHY.get(why, WHY["no_se_comprobo"])
    incomplete = why in INCOMPLETE_WHY
    record = {**verdict.record(), "respuesta": ANSWER_UNKNOWN, "respuesta_del_paso": verdict.answer,
              "por_que_no_se_sabe": why}
    if combined.outcome == combine.OUT_NO_CUMPLE or why == WHY_CONTRADICTS:
        record["lectura_propia"] = _own_record(pair)
    return replace(
        combined, outcome=combine.OUT_NO_DETERMINADO,
        doubt=combine.INCOMPLETE if incomplete else combine.NO_DATA, ask=True, proposed="",
        question=combine.condition_question(text),
        explanation=(f"No se puede afirmar si se da la condición «{text}»: {reason}. Mientras no se "
                     "sepa, el requisito no se da por no aplicable."),
        facts={**combined.facts, "regla": RULE_UNSURE, "condicion_verificada": record})


def _may_override(pair):
    """Si el resultado del par se puede cambiar por «no se sabe si se da la condición»: solo uno que ya
    estaba sin determinar o sin documento (o, desde T-411, un «no cumple» de la lectura propia, que con la
    condición sin saber no queda firme), sin el motivo de otra regla ni de la lectura del requisito, sin
    una regla que ya lo decidió y que no es una fila técnica (la decide `technical.rule`)."""
    combined = pair.combined
    if getattr(pair.requirement, "category", "") == "tecnico":
        return False
    if combined.outcome not in (combine.OUT_NO_DETERMINADO, combine.OUT_SIN_DOCUMENTO,
                                combine.OUT_NO_CUMPLE):
        return False
    if (combined.facts or {}).get("regla"):
        return False
    return combined.doubt not in _OTHER_DOUBTS + (combine.DOUBT,)


def _wrote_unlocated(verdict):
    """Algún grupo respondió «no consta» y escribió más citas de las que el sistema ubicó."""
    return any(g.raw == "no_consta" and g.wrote > len(g.quotes) for g in verdict.groups)


def _keeps_its_cumple(combined):
    """La lectura propia concluyó «cumple» con una cita de la oferta ubicada: queda aunque la condición
    no se sepa (si el requisito aplica se cumple; si no aplica, da igual)."""
    return combined.outcome == combine.OUT_CUMPLE and bool(combined.citations)


def rule(pair, ctx):
    """La regla de `rules.py` (lugar de la que era `options.rule`): devuelve el resultado nuevo del par
    o `None`. «No aplica» solo con la condición que no se da (`condition.decide`), la lectura completa
    (`criteria.complete`), la cita del requisito ubicada en el pliego y la propia lectura del requisito
    sin mostrar su tema (la doble llave, con el ajuste A); sin respuesta de la condición, o con una
    condición que se da, no decide. Si no se sabe, «no determinado» con la pregunta que nombra la
    condición, aunque la lectura propia tenga citas (ajuste B), salvo su «cumple» con cita ubicada."""
    verdict = getattr(pair, "condition", None)
    combined = pair.combined
    if verdict is None or combined is None or verdict.answer == ANSWER_GIVEN:
        return None
    if not getattr(pair.text, "quotes", None):
        # Sin la cita del requisito ubicada en el pliego no se sabe a qué alcanza la condición.
        return None
    if verdict.answer == ANSWER_UNKNOWN:
        if _keeps_its_cumple(combined) or "si" in (getattr(pair, "option_use", None) or {}).values():
            return None
        why = verdict.why
    else:
        ignored, aside = [], {}
        if shows_topic(pair, verdict, ignored, ctx, aside):
            # REQ-235: la lectura propia muestra su tema; manda la condición si se funda en una cita o en
            # el Portal y la lectura completa, salvo contradicción.
            decided = _decided_by_condition(pair, verdict) if criteria.complete(combined) else None
            if decided == "no_aplica":
                return _not_applicable(pair, ctx, verdict, ignored, aside, set_aside=True)
            if decided != "contradice":
                return None
            return _unsure(pair, verdict, WHY_CONTRADICTS)
        if criteria.complete(combined):
            if verdict.basis == BASIS_READING and verdict.looked:
                # T-475 (REQ-234; ADR-0104, punto 9): «no consta» con un párrafo ubicado y sin nada del tema en
                # la lectura propia nunca termina «No aplica»: queda para revisar con el párrafo a la vista.
                # Si otra regla o causa ya decidió el par, no se pisa (tampoco queda «No aplica»).
                return _unsure(pair, verdict, WHY_LOOKED) if _may_override(pair) else None
            if verdict.basis == BASIS_READING and _wrote_unlocated(verdict):
                # T-476 (REQ-234; punto 9): el párrafo escrito y no ubicado va también a revisión. Solo cuenta
                # citas escritas y ubicadas por grupo (campos cerrados), nunca el texto.
                return _unsure(pair, verdict, WHY_UNLOCATED) if _may_override(pair) else None
            return _not_applicable(pair, ctx, verdict, ignored, aside)
        why = "lectura_incompleta"
    if not _may_override(pair):
        return None
    return _unsure(pair, verdict, why)
