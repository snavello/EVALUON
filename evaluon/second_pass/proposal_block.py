"""Lo que muestra el bloque «Segunda lectura con un modelo externo (propuesta)» en un punto (REQ-218,
REQ-221; plan 030, «Pantallas», pantalla 2; T-432).

Solo lee y arma lo que la plantilla `second_pass/_propuesta.html` dibuja: nada se decide acá (P3).
La propuesta nunca es el resultado vigente: el bloque va debajo de la «Opinión del sistema», que no
cambia. Se muestra solo lo que una persona puede validar: el resultado propuesto, el fundamento,
cada cita con su archivo y su página, el origen y los avisos, en las oraciones de la maqueta
aprobada (`entregables/2026-12-08/maqueta-segunda-lectura.html`). Sin códigos internos.

- Apagada la función (`authorize.enabled()`), `build` devuelve `None` y el punto queda como hoy,
  aunque haya propuestas guardadas.
- Si un punto tiene más de una propuesta, se muestra la última y se dice cuántas hubo antes.
- `Proposal.discarded` mezcla tipos: acá solo se cuentan las entradas de `tipo == "cita"` como citas
  descartadas y las de `tipo == "nota_subclausula"` como remisiones que no se pudieron traer.
"""

import re
from dataclasses import dataclass, field

from django.utils import timezone

from evaluon.accounts.models import CommissionRole
from evaluon.assessment.models import Outcome
from evaluon.assessment.services import evaluate, review
from evaluon.journey import opinion
from evaluon.second_pass import authorize, decide, answer
from evaluon.second_pass.models import Proposal, ProposalOutcome, ProposalStatus

# El nombre, el ícono y la clase de cada resultado propuesto.
NAMES = {
    ProposalOutcome.CUMPLE: ("Cumple", "cumple"),
    ProposalOutcome.NO_CUMPLE: ("No cumple", "nocumple"),
    ProposalOutcome.NO_APLICA: ("No aplica", "na"),
    ProposalOutcome.NO_DETERMINADO: ("No determinado", "nodet"),
}

# Qué pasó con un punto que no tiene propuesta (una oración llana, sin datos técnicos).
NO_PROPOSAL = {
    ProposalStatus.SIN_RESPUESTA: ("No hubo respuesta del modelo externo para este punto. "
                                   "El punto quedó como estaba."),
    ProposalStatus.BLOQUEADA: ("Este punto no se envió al modelo externo: el pedido no cumplía las "
                               "condiciones para salir. El punto quedó como estaba."),
    ProposalStatus.TOPE: ("Este punto no se envió al modelo externo porque el gasto habría pasado el "
                          "tope de este procedimiento. El punto quedó como estaba."),
}

# T-440 (REQ-224; ADR-0084, punto 1): el modelo dijo «cumple» o «no cumple» y no quedó ninguna cita
# comprobable: se dice como «probablemente», sin botón de aceptar.
PROBABLY = {ProposalOutcome.CUMPLE: "probablemente cumple",
            ProposalOutcome.NO_CUMPLE: "probablemente no cumple"}
SENTENCE_NO_CITE = "No dio una cita que se pueda comprobar; verifíquelo en el archivo."

SENTENCE_DECIDES = "Esto es una propuesta: decide la Comisión."
SENTENCE_STAYS = "El resultado de arriba sigue vigente hasta que la Comisión decida."
SENTENCE_NO_ACCEPT = ("Esta propuesta no se puede aceptar desde acá. La Comisión resuelve el punto "
                      "con las opciones de siempre.")
SENTENCE_DECIDED = "La Comisión ya decidió este punto."
SENTENCE_OUTDATED = "Esta propuesta es de una evaluación anterior del punto. Ya no se puede aceptar."


def model_name(model):
    """«claude-opus-5-5» se lee «Claude Opus 5.5»; un modelo con otra forma se muestra como vino."""
    found = re.fullmatch(r"claude-([a-z]+)-(\d+)-(\d+)", model or "")
    if found:
        return f"Claude {found.group(1).capitalize()} {found.group(2)}.{found.group(3)}"
    return (model or "").strip() or "Un modelo externo"


def person(user):
    """Cómo se nombra a una persona: su nombre completo si el usuario lo tiene y, si no, su nombre de
    usuario (hoy el sistema guarda solo el segundo)."""
    full = getattr(user, "get_full_name", None)
    name = (full() if callable(full) else "") or ""
    return name.strip() or user.username


def day(moment):
    """«8/12»: el día y el mes de la hora local, sin ceros."""
    local = timezone.localtime(moment)
    return f"{local.day}/{local.month}"


@dataclass
class Cite:
    head: str
    folded: bool
    chars: int
    full: str
    file: str
    page: int | None
    document_id: int | None


@dataclass
class Block:
    proposal: Proposal
    origin: str
    earlier: int
    # Qué pasó, si no hay propuesta (`sin_respuesta`, `bloqueada`, `tope`): una oración.
    no_proposal: str = ""
    name: str = ""
    icon: str = ""
    cuts: str = ""  # «Cumple» o «No cumple», lo que dijo el modelo si quedó como No determinado
    differs: str = ""
    # «probablemente cumple» / «probablemente no cumple»: lo que dijo el modelo sin una cita comprobable.
    probably: str = ""
    rationale: str = ""
    cites: list = field(default_factory=list)
    discarded: int = 0
    notes: int = 0
    can_accept: bool = False
    can_reject: bool = False
    # «No aplica» no se acepta desde acá (decisión del responsable, 2026-12-08).
    no_accept: bool = False
    base_decided: bool = False
    # El punto tiene un resultado más nuevo que el de la propuesta: ya no se acepta ni se rechaza.
    outdated: bool = False
    decision: object = None
    decided_on: str = ""
    decided_by: str = ""
    outcome_name: str = ""

    @property
    def has_proposal(self):
        return not self.no_proposal

    @property
    def decided(self):
        return self.decision is not None

    @property
    def accepted(self):
        return self.decided and self.decision.action == "aceptar"

    @property
    def css(self):
        return "sl-prop sl-sin-cita" if self.cuts else "sl-prop"


def _cites(proposal, *, with_file_link):
    found = []
    for item in proposal.citations or []:
        if not isinstance(item, dict) or not item.get("texto"):
            continue
        head, folded, chars = opinion.fold_quote(item["texto"])
        found.append(Cite(head=head, folded=folded, chars=chars, full=item["texto"],
                          file=item.get("archivo") or "",
                          page=item.get("pagina") or None,
                          document_id=item.get("documento") if with_file_link else None))
    return found


def _count(proposal, kind):
    return sum(1 for item in proposal.discarded or []
               if isinstance(item, dict) and item.get("tipo") == kind)


def _differs(proposal):
    """El resto de la frase «Difiere de la lectura del sistema, …», si la propuesta lleva un resultado que el
    sistema local no tenía: «No cumple» donde el sistema no pudo decidir, o cualquier resultado que
    contradiga a uno que el sistema sí dio. «Cumple» sobre un punto sin determinar es lo esperado de
    una segunda lectura y no se marca."""
    base = proposal.base_result
    if proposal.outcome not in (ProposalOutcome.CUMPLE, ProposalOutcome.NO_CUMPLE) or base is None:
        return ""
    if base.outcome == proposal.outcome:
        return ""
    if base.outcome == Outcome.NO_DETERMINADO:
        if proposal.outcome == ProposalOutcome.CUMPLE:
            return ""
        return "que no pudo decidir este punto. Léala y decida."
    return f"que dice «{base.get_outcome_display()}». Léala y decida."


def latest_for(offer_id, requirement_id):
    """`(última propuesta, cuántas hubo antes)` del punto, o `(None, 0)`."""
    found = list(Proposal.objects.filter(offer_id=offer_id, requirement_id=requirement_id)
                 .select_related("authorization__user", "base_result")
                 .order_by("-created_at", "-pk")[:50])
    if not found:
        return None, 0
    return found[0], len(found) - 1


def build(user, offer_id, requirement_id):
    """El bloque del punto para `user`, o `None` si la función está apagada o el punto no tiene
    propuestas."""
    if not authorize.enabled():
        return None
    proposal, earlier = latest_for(offer_id, requirement_id)
    if proposal is None:
        return None
    role = getattr(user, "commission_role", "")
    authorization = proposal.authorization
    block = Block(
        proposal=proposal, earlier=earlier,
        origin=(f"{model_name(proposal.model or authorization.model)}, el "
                f"{day(proposal.created_at)}, autorizada por {person(authorization.user)}."))
    if proposal.status != ProposalStatus.PROPUESTA:
        block.no_proposal = NO_PROPOSAL.get(proposal.status, NO_PROPOSAL[ProposalStatus.SIN_RESPUESTA])
        return block
    block.name, block.icon = NAMES.get(proposal.outcome, NAMES[ProposalOutcome.NO_DETERMINADO])
    block.outcome_name = block.name
    if proposal.outcome_model and proposal.outcome_model != proposal.outcome:
        if (proposal.outcome == ProposalOutcome.NO_DETERMINADO
                and proposal.outcome_model in PROBABLY):
            block.probably = PROBABLY[proposal.outcome_model]
        block.cuts = NAMES[proposal.outcome_model][0]
    block.differs = _differs(proposal)
    block.rationale = (proposal.rationale or "").strip()
    block.cites = _cites(proposal, with_file_link=bool(role))
    block.discarded = _count(proposal, answer.KIND_CITATION)
    block.notes = _count(proposal, answer.KIND_NOTE)
    block.decision = proposal.decisions.select_related("user").order_by("-at", "-pk").first()
    if block.decision is not None:
        block.decided_on = day(block.decision.at)
        block.decided_by = person(block.decision.user)
    block.no_accept = proposal.outcome == ProposalOutcome.NO_APLICA
    if proposal.base_result is not None:
        block.base_decided = review.current_decision(proposal.base_result) is not None
        newest = evaluate.current_result(proposal.offer_id, proposal.requirement_id)
        block.outdated = newest is not None and newest.pk != proposal.base_result_id
    if (role == CommissionRole.EVALUATOR and block.decision is None and decide.decidable(proposal)
            and not block.base_decided and not block.outdated):
        block.can_accept = block.can_reject = True
    return block
