"""«Cumple por ausencia, con fundamento» (REQ-104, REQ-207; spec 015, decisiones del 2026-10-12;
spec 028; plan 028, «REQ-207 · Ausencia»; ADR-0058, que enmienda el ADR-0089; constitución 1.4, P3;
T-257, T-395).

Un requisito negativo (lo que la oferta no puede traer: condicionamientos, reservas, ajustes) o
supletorio (rige lo del pliego si la oferta no dice otra cosa) se cumple si la oferta no dice algo en
contra. Hasta T-394 lo decidía una lista cerrada de formas; desde T-395 lo **propone el modelo** y lo
**confirma una revisión**; la decisión final es del código (P3):

1. **Propuesta** (`ausencia-v1`, una vez por requisito y por pedido de evaluación; `services/evaluate.py`
   la reutiliza para las demás ofertas con el paso de origen registrado): el modelo ve solo el
   requisito, sin documentos, y dice `motivo`, `cita` y `por_defecto`. El sistema comprueba que la
   `cita` esté letra por letra en el texto del requisito (`criteria.literal_in`, al menos tres palabras)
   y dentro de una oración marcada de prohibición o supletoria (`criteria.in_marked_sentence`); si no,
   o si el modelo dice «no», **no hay propuesta**.
2. **Candidato**: el punto no tiene conclusión del modelo ni citas de la oferta, su exigencia es
   «condición», la lectura fue completa (`criteria.complete`), ninguna condición lo contradice y el
   veto `criteria.vetoed` no lo excluye: identificación positiva, oración por oración (tiene una oración
   de prohibición o supletoria, ninguna oración obliga a hacer o traer algo ni nombra un documento o un
   dato); sin una oración marcada no hay ausencia, lo proponga o no el modelo.
3. **Revisión** (`ausencia-revision-v1`, por oferta y candidato): el modelo lee el primer grupo de
   documentos por relevancia y dice si algo lo contradice, con sus citas. El sistema las ubica en el
   archivo (`citations.locate_quote`).
4. **Resultado**, con código (`decide`):

| Propuesta | Revisión | Resultado |
|---|---|---|
| sin propuesta (cita no literal, «no», salida inválida, sin respuesta) | no se pide | queda lo anterior |
| válida | `contradice = si` con una cita ubicada | no sale «Cumple»; queda lo anterior y la cita a la vista |
| válida | `contradice = si` sin ninguna cita ubicada | no sale «Cumple»; queda sin determinar, con anomalía |
| válida | `contradice = no` pero con citas escritas | no sale «Cumple» (el modelo vio un texto del tema) |
| válida | salida inválida o pedido sin respuesta | no sale «Cumple» |
| válida | `contradice = no`, sin citas, salida válida | **«Cumple»** |

El «Cumple» no lleva citas de la oferta: su fundamento son los documentos leídos y que ninguno lo
contradice (`criteria.absence_note`). La lectura completa sigue siendo la guarda (P3: la enmienda del
ADR-0086 no está aprobada y este módulo no la anticipa). Un «cumple» que el modelo ya sostiene con su
cita no cambia. `facts` registra el criterio, los documentos leídos, la regla y la versión de las
reglas, y `facts.ausencia` la propuesta (con su paso de origen), la revisión y las citas ubicadas
(P6): el recorte del archivo, nunca el texto que escribió el modelo.
"""

from dataclasses import dataclass, field, replace

from evaluon.assessment import combine, criteria

RULE = "cumple_por_ausencia"
FACTS_KEY = "ausencia"

# Por qué no hay propuesta.
NO_PROPOSAL_NOT_DEFAULT = "no_por_defecto"
NO_PROPOSAL_QUOTE = "cita_no_literal"
NO_PROPOSAL_OUTSIDE = "cita_fuera_de_oracion_de_plantilla"
NO_PROPOSAL_INVALID = "salida_invalida"
NO_PROPOSAL_UNANSWERED = "sin_respuesta"
# Por qué la revisión no deja «Cumple».
REVIEW_CONTRADICTS = "contradice"
REVIEW_UNLOCATED = "contradiccion_sin_ubicar"
REVIEW_NO_WITH_QUOTES = "no_con_citas"
REVIEW_INVALID = "salida_invalida"
REVIEW_UNANSWERED = "sin_respuesta"
REVIEW_NOT_ASKED = "sin_revision"
REVIEW_NO_READING = "sin_lectura"
REVIEW_TOO_LONG = "no_entra"

# Los resultados de `decide`.
MET = "cumple"
CONTRADICTED = "contradice"
UNVERIFIED = "no_comprobada"

ANOMALY_UNLOCATED_CONTRADICTION = "ausencia_contradiccion_sin_ubicar"
ANOMALY_NO_WITH_QUOTES = "ausencia_no_con_citas"
ANOMALY_QUOTE_NOT_LITERAL = "ausencia_cita_no_literal"
ANOMALY_UNANSWERED = "ausencia_sin_respuesta"

# Lo que dice la explicación cuando la ausencia no se pudo confirmar (lenguaje llano).
WHY = {
    REVIEW_UNLOCATED: ("la revisión dijo que algo de la oferta lo contradice, pero la oración que "
                       "citó no se encontró en los documentos"),
    REVIEW_NO_WITH_QUOTES: "la revisión citó textos de la oferta sobre el tema",
    REVIEW_INVALID: "la revisión no dio una respuesta utilizable",
    REVIEW_UNANSWERED: "el sistema no obtuvo respuesta a tiempo en la revisión",
    REVIEW_NOT_ASKED: "no se hizo la revisión",
    REVIEW_NO_READING: "no hay documentos de la oferta que revisar",
    REVIEW_TOO_LONG: "la revisión no entra junto con los documentos",
}


@dataclass
class Proposal:
    """Lo que el modelo propuso sobre un requisito (`ausencia-v1`): `reason`, `quote`, `said` (lo que
    dijo en `por_defecto`: «si», «no» o vacío si no respondió). `problem` dice por qué no hay propuesta
    (`""` si la hay); `origin` es el paso donde se pidió (`oferta`, `numero`, `paso`); `instruction`, la
    instrucción con su versión y su huella."""

    requirement: int
    reason: str = ""
    quote: str = ""
    said: str = ""
    problem: str = ""
    origin: dict = field(default_factory=dict)
    instruction: dict | None = None

    @property
    def valid(self):
        return self.said == "si" and not self.problem

    def record(self, offer=None):
        """`facts.ausencia.propuesta`: lo que dijo el modelo, si hubo propuesta y de qué paso salió (y si
        esta oferta la reutilizó de otra)."""
        origin = dict(self.origin)
        if offer is not None and origin:
            origin["reutilizada"] = origin.get("oferta") != getattr(offer, "pk", offer)
        data = {"requisito": self.requirement, "motivo": self.reason, "cita": self.quote,
                "por_defecto": self.said or None, "hay_propuesta": self.valid,
                "problema": self.problem, "paso_de_origen": origin}
        if self.instruction:
            data["instruccion"] = dict(self.instruction)
        return data


def proposal_of(requirement, text, parsed, *, origin=None, instruction=None):
    """La `Proposal` de lo que contestó el modelo (`prompting.AbsenceAnswer`) sobre el requisito de
    texto `text`. La cita tiene que estar letra por letra en el requisito: si no, no hay propuesta."""
    if parsed.default != "si":
        problem = NO_PROPOSAL_NOT_DEFAULT
    elif not criteria.literal_in(parsed.quote, text):
        problem = NO_PROPOSAL_QUOTE
    elif not criteria.in_marked_sentence(parsed.quote, text):
        problem = NO_PROPOSAL_OUTSIDE
    else:
        problem = ""
    return Proposal(requirement, parsed.reason, parsed.quote, parsed.default, problem,
                    origin or {}, instruction)


def failed_proposal(requirement, problem, *, origin=None, instruction=None):
    """Una propuesta que no llegó: `salida_invalida` o `sin_respuesta`."""
    return Proposal(requirement, problem=problem, origin=origin or {}, instruction=instruction)


@dataclass
class Review:
    """Lo que dijo la revisión de un candidato (`ausencia-revision-v1`): `contradicts` («si», «no» o
    vacío si no hubo respuesta utilizable), `quotes` (las citas que el sistema ubicó: `{"tipo":
    "oferta", "documento", "pagina", "inicio", "fin", "texto"}` o `{"tipo": "portal", ...}`), `wrote`
    (cuántas citas escribió el modelo), `located` (las citas de la oferta ubicadas, para mostrarlas) y
    `problem` (`salida_invalida`, `sin_respuesta`, `no_entra` o `sin_lectura`)."""

    contradicts: str = ""
    quotes: list = field(default_factory=list)
    wrote: int = 0
    explanation: str = ""
    problem: str = ""
    located: list = field(default_factory=list)
    documents: list = field(default_factory=list)
    steps: list = field(default_factory=list)
    instruction: dict | None = None

    def record(self):
        """`facts.ausencia.revision`."""
        data = {"contradice": self.contradicts or None, "explicacion": self.explanation,
                "citas_escritas": self.wrote, "citas_ubicadas": list(self.quotes),
                "problema": self.problem, "documentos_revisados": list(self.documents),
                "pasos": list(self.steps)}
        if self.instruction:
            data["instruccion"] = dict(self.instruction)
        return data


@dataclass
class Verdict:
    """Lo que se dejó en el par sobre la ausencia: la propuesta y, si el punto era candidato, la
    revisión. `answer` y `why` los decide `decide`."""

    proposal: Proposal
    review: Review | None = None

    @property
    def answer(self):
        return decide(self.proposal, self.review)[0]

    @property
    def why(self):
        return decide(self.proposal, self.review)[1]

    def record(self, offer=None):
        """`facts.ausencia` (P6): la propuesta con su paso de origen, la revisión, qué se decidió y
        por qué."""
        answer, why = decide(self.proposal, self.review)
        return {"propuesta": self.proposal.record(offer),
                "revision": self.review.record() if self.review is not None else None,
                "resultado": answer, "por_que": why}


def decide(proposal, review):
    """`(resultado, por qué)` con código, nunca con el modelo (ver la tabla del módulo): `cumple` solo
    con una propuesta válida y una revisión válida que dijo «no» sin citar nada."""
    if proposal is None or not proposal.valid:
        return UNVERIFIED, proposal.problem if proposal is not None else NO_PROPOSAL_NOT_DEFAULT
    if review is None:
        return UNVERIFIED, REVIEW_NOT_ASKED
    if review.problem:
        return UNVERIFIED, review.problem
    if review.contradicts == "si":
        if review.quotes:
            return CONTRADICTED, REVIEW_CONTRADICTS
        return UNVERIFIED, REVIEW_UNLOCATED
    if review.contradicts == "no":
        if review.wrote:
            return UNVERIFIED, REVIEW_NO_WITH_QUOTES
        return MET, ""
    return UNVERIFIED, REVIEW_INVALID


def candidate(pair, ctx):
    """Si el punto puede cumplirse por ausencia, antes de saber qué propuso el modelo: las guardas de
    la regla (resultado sin determinar o sin documento, sin conclusión ni cita de la oferta, exigencia
    «condición», lectura completa, ninguna contradicción en las condiciones) y que el veto
    `criteria.vetoed` no lo excluya. Con esto `services/evaluate.py` decide si pide la revisión."""
    combined = pair.combined
    if combined is None or combined.outcome not in (combine.OUT_NO_DETERMINADO,
                                                    combine.OUT_SIN_DOCUMENTO):
        return False
    if combined.doubt not in ("", combine.NO_DATA):
        return False
    if criteria.vetoed(pair.text.text):
        return False
    records = criteria.conditions_of(pair)
    if not records or criteria.contradicted(pair) or criteria.unverified(pair):
        return False
    if combined.exigence != "condicion":
        # Reverificación de T-257 (decisión del Coordinador): la exigencia tiene que ser una
        # condición, no un documento.
        return False
    if any(r.get("cita")
           or (r.get("resultado_modelo") or r.get("resultado")) in ("cumple", "no_cumple")
           or ((r.get("dato") or "").strip()
               and not criteria.only_says_nothing(r, ctx))
           for r in records):
        # El modelo trae una cita, una conclusión o un dato sobre la condición: no es ausencia.
        # T-285 (D-283-6, d): el «dato» de una condición sin cita ni conclusión que solo dice que la
        # oferta no trae nada («no lo menciona») y no está en sus documentos es un comentario del
        # modelo, no un texto de la oferta: no frena la regla.
        return False
    return bool(criteria.documents_read(ctx))


def rule(pair, ctx):
    """La regla de `rules.py`: devuelve el resultado nuevo del par o `None`.

    Rige solo si el par es candidato (`candidate`), el modelo propuso la ausencia con una cita literal
    del requisito y la revisión de esta oferta no encontró nada que la contradiga (`decide`): «cumple»
    nombrando los documentos leídos y diciendo que ninguno lo contradice, sin citas de la oferta. Sin la
    propuesta o la revisión en el par (`pair.absence`), o ante cualquier duda, no decide: queda el
    resultado anterior con su pregunta."""
    verdict = getattr(pair, "absence", None)
    if verdict is None or verdict.answer != MET or not candidate(pair, ctx):
        return None
    combined = pair.combined
    titles = criteria.documents_read(ctx)
    shown = []
    for item in criteria.conditions_of(pair):
        if item.get("resultado") != "cumple":
            item = {**item, "resultado": "cumple", "por_ausencia": True}
        shown.append(item)
    return replace(
        combined, outcome=combine.OUT_CUMPLE, doubt="", question="", ask=False, proposed="",
        citations=[], portal=[], explanation=criteria.absence_note(titles),
        facts={**combined.facts, "regla": RULE, "condiciones": shown,
               "criterios": [criteria.record(criteria.ABSENCE, documentos_leidos=titles)],
               FACTS_KEY: verdict.record(getattr(ctx, "offer", None))})


def keep(pair, ctx):
    """Lo que queda en el punto cuando la ausencia no se confirmó: el resultado anterior, con
    `facts.ausencia` (P6) y, si la revisión encontró un texto que lo contradice y el sistema lo
    ubicó, esa cita a la vista (en el resultado y en la explicación). Nunca «Cumple»."""
    verdict = getattr(pair, "absence", None)
    combined = pair.combined
    if verdict is None or combined is None:
        return combined
    facts = {**combined.facts, FACTS_KEY: verdict.record(getattr(ctx, "offer", None))}
    answer, why = verdict.answer, verdict.why
    review = verdict.review
    note, citations = "", list(combined.citations)
    if answer == CONTRADICTED and review is not None:
        known = {c.span for c in citations if hasattr(c, "span")}
        citations += [c for c in review.located if c.span not in known]
        shown = "; ".join(_quote_text(q) for q in review.quotes)
        note = ("La revisión de la ausencia encontró un texto que podría contradecir el requisito: "
                f"{shown}. Por eso no se da por cumplido por ausencia.")
    elif answer == UNVERIFIED and verdict.proposal.valid and WHY.get(why):
        note = (f"El requisito se propuso como cumplido por ausencia, pero {WHY[why]}. Por eso no se "
                "da por cumplido.")
    explanation = f"{combined.explanation} {note}".strip() if note else combined.explanation
    return replace(combined, citations=citations, explanation=explanation, facts=facts)


def _quote_text(quote):
    if quote.get("tipo") == "portal":
        return f"el Portal informa: {quote['texto']}"
    where = f" ({quote['documento']}, página {quote['pagina']})" if quote.get("documento") else ""
    return f"la oferta dice: «{quote['texto']}»{where}"
