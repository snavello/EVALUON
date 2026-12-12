"""La pantalla «Segunda lectura» de Evaluación y dictamen (REQ-215, REQ-216, REQ-217, REQ-220,
REQ-221; plan 030, «Pantallas», pantalla 1; ADR-0099 a ADR-0102; T-431).

Es un mosaico del tablero de la sección, con su cifra de puntos, que despliega su detalle (sin
JavaScript, ADR-0076). Toda la lógica está en los servicios de T-427 (`eligibility`, `plan`,
`authorize`): acá se traduce lo que devuelven a oraciones y se los llama. **Esta pantalla nunca
llama al proveedor ni arma pedidos**: solo lee y, por `authorize.prepare` y `authorize.authorize`,
deja pedidos en la cola.

Quién puede qué (P3): solo un evaluador de la Comisión ve los botones y puede usarlos; el operador
y el rol de lectura ven la cuenta y que la autoriza un evaluador. Las vistas vuelven a comprobar el
rol del lado del servidor (los servicios lo hacen con `require_commission_role`: un POST de un
operador se rechaza con 403 y queda el hecho `rejected`). Con la función apagada (REQ-221) el
mosaico no se dibuja y las rutas responden 404.

Los estados (el aspecto y los textos son los de la maqueta aprobada): antes de pedir la lista,
clasificando, la lista lista para autorizar (con su aviso de tope o de lista cambiada), enviando,
terminado, el servicio sin respuesta y sin puntos. El estado sale de lo que hay guardado: el último
pedido de clasificación y el último pedido de segunda lectura del procedimiento, y las propuestas
de la autorización. «Quitar» un archivo es destildar y apretar «Ver qué saldría»: un formulario que
recarga la pantalla con lo quitado en la dirección; «Autorizar el envío» manda la huella de la
lista que se mostró y los ids quitados.
"""

from dataclasses import dataclass, field
from decimal import ROUND_UP, Decimal
from urllib.parse import urlencode

from django.http import Http404, JsonResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from evaluon.accounts.models import CommissionRole
from evaluon.accounts.permissions import require_commission_role
from evaluon.ai.external import ledger
from evaluon.audit.models import Channel
from evaluon.journey import memo, por_hacer
from evaluon.journey import points as journey_points
from evaluon.journey.tablero.tiles import Detail, Tile, detail_id
from evaluon.offers.models import Document as OfferDocument
from evaluon.second_pass import authorize, eligibility, plan
from evaluon.second_pass.models import (
    Authorization, DecisionAction, Proposal, ProposalOutcome, ProposalStatus,
)
from evaluon.tenders.models import Job, JobKind, JobStatus, Procedure, Requirement

CHANNEL = Channel.SCREEN
KEY = "segunda_lectura"
TITLE = "Segunda lectura"
DETAIL = detail_id(KEY)  # d-segunda-lectura
TEMPLATE = "second_pass/_detalle.html"
OPERATION_STATE = "evaluon.second_pass.views_authorize.state"

# Los parámetros de la dirección con que la pantalla se recarga: lo quitado y el motivo de un rechazo.
PARAM_REMOVED = "sl_quitar"
PARAM_REASON = "sl_motivo"
# Los ids de documento de una dirección o de un formulario no se cortan: el límite lo pone Django (1.000
# campos por pedido, que responde 400). Cortar «visto» dejaría salir un archivo que la persona destildó.

# Los estados de la pantalla.
ANTES, OPERADOR, CLASIFICANDO, CLASIF_FALLO = "antes", "operador", "clasificando", "clasif_fallo"
LISTA, ENVIANDO, TERMINADO, SIN_RESPUESTA = "lista", "enviando", "terminado", "sin_respuesta"
SIN_PUNTOS = "sin_puntos"

# --- Las oraciones --------------------------------------------------------------------------------

# Por qué un archivo no sale: la clave de `plan.REASONS` como oración llana.
REASON_TEXT = {
    plan.HOJA_COMPLIANCE: "Hoja de compliance: nunca sale.",
    plan.SUGERIDO_COMPLIANCE: "Informe de consultas (compliance): nunca sale.",
    plan.INFORME_TECNICO: "Informe técnico del área: nunca sale.",
    "tributario": "Parece un documento tributario: no sale.",
    "previsional": "Parece un documento previsional: no sale.",
    "sanciones": "Parece un documento de sanciones: no sale.",
    "identidad": "Parece un documento de identidad: no sale.",
    plan.DUDOSO: "No pudimos decir con seguridad de qué trata: no sale.",
    plan.SIN_LECTURA: "No se pudo leer lo que dice: no sale.",
    plan.COPIA: "Es una copia de otro archivo que ya sale.",
    plan.QUITADO: "Lo quitó usted.",
}
REMOVED_NOTE = "Lo quitó usted."

# Lo que se dice cuando el servicio rechaza (`authorize.REFUSALS`): la conclusión y qué hacer.
REFUSAL_TEXT = {
    authorize.LISTA_CAMBIADA: ("La lista cambió mientras la miraba.", "Revísela de nuevo.", "nd"),
    authorize.TOPE_SUPERADO: (
        "Este envío pasaría el tope de este procedimiento.", "No puede salir.", "no"),
    authorize.PEDIDO_EN_CURSO: (
        "Ya hay una segunda lectura en marcha para este procedimiento.",
        "Espere a que termine para pedir otra.", "nd"),
    authorize.SIN_PUNTOS: (
        "Ya no hay puntos para una segunda lectura.", "No salió nada.", "nd"),
    authorize.SIN_ARCHIVOS: (
        "No quedó ningún archivo para enviar.",
        "Deje marcado al menos uno y vuelva a mirar la lista.", "nd"),
    authorize.SIN_PRECIO: (
        "No se pudo estimar el costo de este envío.",
        "Falta el precio del modelo, así que no puede salir.", "no"),
    authorize.FUNCION_APAGADA: (
        "La segunda lectura no está disponible.", "No salió nada.", "no"),
}

PLAIN_COUNT = ("criterio_de_la_comision", "consulta_externa", "sin_archivos")


def _plural(n, one, many):
    return f"{n} {one if n == 1 else many}"


def usd(value):
    """«US$ 0,80»: dos decimales, coma, siempre hacia arriba (un tope no se subestima)."""
    cents = Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_UP)
    return "US$ " + f"{cents:.2f}".replace(".", ",")


def model_name(model):
    """«claude-opus-5-5» -> «Claude Opus 5.5»."""
    words, numbers = [], []
    for token in str(model).split("-"):
        (numbers if token.isdigit() else words).append(token)
    if not words:
        return str(model)
    return " ".join(word.capitalize() for word in words) + (
        " " + ".".join(numbers) if numbers else "")


def not_consulted_sentence(counts):
    """La oración de los puntos de causa de lectura que no se consultan, con su número y su motivo
    llano (`eligibility.counts`); vacía si no hay."""
    parts = []
    n = counts.get(eligibility.CRITERIO, 0)
    if n:
        parts.append(f"{n} ya " + ("tiene un criterio de la Comisión" if n == 1
                                    else "tienen un criterio de la Comisión"))
    n = counts.get(eligibility.EXTERNA, 0)
    if n:
        parts.append(f"{n} " + ("depende de una consulta externa" if n == 1
                                 else "dependen de una consulta externa"))
    n = counts.get(eligibility.SIN_ARCHIVOS, 0)
    if n:
        parts.append(f"{n} " + ("es de una oferta sin archivos que puedan salir" if n == 1
                                 else "son de ofertas sin archivos que puedan salir"))
    if not parts:
        return ""
    total = sum(counts.get(key, 0) for key in PLAIN_COUNT)
    joined = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " y " + parts[-1]
    lead = "Otro 1 no se consulta" if total == 1 else f"Otros {total} no se consultan"
    return f"{lead}: {joined}."


# --- Lo que la pantalla lee ----------------------------------------------------------------------


def section_url(procedure):
    return reverse("expedientes:evaluacion", args=[procedure.pk])


def detail_url(procedure, removed=(), reason=""):
    query = [(PARAM_REMOVED, i) for i in removed]
    if reason:
        query.append((PARAM_REASON, reason))
    return section_url(procedure) + (f"?{urlencode(query)}" if query else "") + f"#{DETAIL}"


def ints(values):
    """Los enteros de `values` (cadenas de un formulario o de una dirección), sin repetir y en orden;
    todo lo demás se ignora (el servicio solo reconoce lo que está en la lista del sistema)."""
    out = []
    for value in values:
        try:
            number = int(str(value).strip())
        except (TypeError, ValueError):
            continue
        if number not in out:
            out.append(number)
    return out


@dataclass
class FileRow:
    id: int
    name: str
    detail: str
    checked: bool

    @property
    def note(self):
        return "" if self.checked else REMOVED_NOTE


@dataclass
class OfferBox:
    number: int
    bidder: str
    files: list
    blocked: list  # [(nombre del archivo, oración del motivo)]
    summary: str


@dataclass
class PointRow:
    offer: int
    requirement: int
    label: str
    text: str
    result: str


@dataclass
class SummaryRow:
    """Un punto consultado en el resumen del resultado (T-505): qué propone el modelo y qué hizo la Comisión."""

    offer: int
    requirement: int
    label: str
    proposes: str
    status: str
    url: str


@dataclass
class Alert:
    key: str
    tone: str
    title: str
    rest: str
    button: str = ""  # "ver": recarga la lista; "preparar": pide la lista de nuevo

    @property
    def near_cost(self):
        """Lo que impide autorizar se dice junto al costo, donde está el botón que falta."""
        return self.key in (authorize.TOPE_SUPERADO, authorize.SIN_ARCHIVOS, authorize.SIN_PRECIO)


@dataclass
class Screen:
    procedure: object
    state: str
    evaluator: bool
    count: int
    counts: dict
    url: str
    prepare_url: str = ""
    see_url: str = ""
    authorize_url: str = ""
    lead: str = ""
    rest: str = ""
    only_evaluator: str = ""
    not_consulted: str = ""
    alerts: list = field(default_factory=list)
    # La lista (estado `lista`).
    sha: str = ""
    points: list = field(default_factory=list)
    point_count: int = 0
    offers: list = field(default_factory=list)
    seen_ids: list = field(default_factory=list)
    destination: str = ""
    cost: str = ""
    cost_rest: str = ""
    can_authorize: bool = False
    reload_url: str = ""
    # El avance y el resumen (estados `clasificando`, `enviando`, `terminado`).
    headline: str = ""
    headline_rest: str = ""
    percent: int = 0
    progress_label: str = ""
    summary: str = ""
    summary_rest: str = ""
    # El resumen del resultado (estado `terminado`, T-505): la cuenta por resultado, lo que resolvió la
    # Comisión y una fila por punto consultado.
    result_line: str = ""
    commission_line: str = ""
    summary_rows: list = field(default_factory=list)
    # El indicador del envío en curso (T-504, REQ-216): el mismo que el de la segunda lectura de los «Cumple».
    state_url: str = ""
    update_url: str = ""
    kind: str = ""
    steps: list = field(default_factory=list)
    seconds: int = 0

    @property
    def elapsed(self):
        from evaluon.second_pass.views_reading import elapsed_text  # lo comparte con la otra pantalla
        return elapsed_text(self.seconds) if self.state == ENVIANDO else ""

    @property
    def show_count(self):
        return self.state in (ANTES, OPERADOR, CLASIFICANDO, LISTA, SIN_PUNTOS, CLASIF_FALLO)


def _latest(procedure, kind):
    return (Job.objects.filter(kind=kind, procedure=procedure)
            .order_by("-requested_at", "-id").first())


def _state(procedure):
    """`(estado, pedido de clasificación, pedido de segunda lectura)` según lo guardado."""
    classify = _latest(procedure, JobKind.CLASSIFY_DOCUMENTS)
    second = _latest(procedure, JobKind.SECOND_PASS)
    unfinished = (JobStatus.QUEUED, JobStatus.RUNNING)
    if second is not None and second.status in unfinished:
        return ENVIANDO, classify, second
    if classify is not None and classify.status in unfinished:
        return CLASIFICANDO, classify, second
    if second is not None and (classify is None or second.requested_at >= classify.requested_at):
        return (TERMINADO if second.status == JobStatus.DONE else SIN_RESPUESTA), classify, second
    if classify is not None and classify.status == JobStatus.DONE:
        return LISTA, classify, second
    if classify is not None:
        return CLASIF_FALLO, classify, second
    return ANTES, classify, second


def _classified(procedure):
    """Ya se clasificaron los archivos alguna vez: la cuenta descuenta las ofertas sin archivos que
    puedan salir. Antes de eso todo archivo está sin clasificar y la cuenta sería siempre cero."""
    return Job.objects.filter(kind=JobKind.CLASSIFY_DOCUMENTS, procedure=procedure,
                              status=JobStatus.DONE).exists()


def counts_of(user, procedure):
    """La cuenta de la pantalla (`eligibility.counts`), una vez por pedido."""
    def compute():
        if _classified(procedure):
            entries, _, _, (found, left_out) = plan.system_entries(user, procedure,
                                                                    channel=CHANNEL)
            without = [e["oferta"] for e in entries if not e["salen"]]
        else:
            found, left_out = eligibility.split(user, procedure, channel=CHANNEL)
            without = ()
        return eligibility.counts(found, left_out, without)
    return memo.once(("segunda-lectura", getattr(user, "pk", None), procedure.pk), compute)


def _lead(n):
    if n == 0:
        return "No hay puntos para una segunda lectura.", ""
    one = n == 1
    return (f"Hay {n} {'punto que depende' if one else 'puntos que dependen'} de la lectura de "
            "las ofertas.",
            f"Un modelo externo puede {'leerlo' if one else 'leerlos'} otra vez.")


def tile(user, procedure):
    """El mosaico del tablero, o `None` con la función apagada (REQ-221)."""
    if not authorize.enabled():
        return None
    n = counts_of(user, procedure)["consultables"]
    return Tile(key=KEY, title=TITLE, detail=DETAIL, big=n, unit="punto" if n == 1 else "puntos",
                sub=_lead(n)[1].rstrip(".") or "No hay puntos para una segunda lectura")


def details(user, procedure):
    if not authorize.enabled():
        return []
    return [Detail(DETAIL, TITLE, TEMPLATE)]


# --- La pantalla ---------------------------------------------------------------------------------


def build_screen(user, procedure, *, removed=(), reason=""):
    """Lo que dibuja el detalle para `user` (ver el módulo). `removed`: los ids que se quitaron de la
    lista; `reason`: la clave de un rechazo del servicio al volver de «Autorizar el envío»."""
    state, classify, second = _state(procedure)
    evaluator = authorize.can_authorize(user)
    counts = counts_of(user, procedure)
    n = counts["consultables"]
    screen = Screen(
        procedure=procedure, state=state, evaluator=evaluator, count=n, counts=counts,
        url=section_url(procedure),
        prepare_url=reverse("second_pass:preparar", args=[procedure.pk]),
        see_url=reverse("second_pass:ver", args=[procedure.pk]),
        authorize_url=reverse("second_pass:autorizar", args=[procedure.pk]),
        state_url=reverse("second_pass:estado", args=[procedure.pk]), update_url=detail_url(procedure),
        not_consulted=not_consulted_sentence(counts))
    screen.lead, screen.rest = _lead(n)
    if not evaluator:
        screen.state = SIN_PUNTOS if n == 0 else OPERADOR
        screen.only_evaluator = "La segunda lectura la autoriza un evaluador de la Comisión."
        return screen
    screen.rest = (screen.rest + " Solo sale lo que usted autorice acá.") if n else ""
    if state in (ANTES, LISTA, CLASIF_FALLO) and n == 0:
        screen.state = SIN_PUNTOS
        return screen
    reason = reason if reason in authorize.REFUSALS else ""
    if state == LISTA:
        _fill_list(screen, user, procedure, removed, reason)
    elif state == CLASIFICANDO:
        _fill_classifying(screen, classify)
    elif state == ENVIANDO:
        _fill_sending(screen, procedure, second)
    elif state == TERMINADO:
        _fill_summary(screen, user, procedure, second)
    elif state == SIN_RESPUESTA:
        screen.alerts.append(Alert(
            "sin_respuesta", "nd", "El servicio externo no respondió.",
            "La evaluación local quedó como estaba.", button="preparar"))
    elif state == CLASIF_FALLO:
        screen.alerts.append(Alert(
            "clasif_fallo", "nd", "No se pudo revisar de qué trata cada archivo.",
            "La evaluación local quedó como estaba.", button="preparar"))
    if reason and state != LISTA:
        title, rest, tone = REFUSAL_TEXT[reason]
        screen.alerts.insert(0, Alert(reason, tone, title, rest))
    return screen


def _classify_progress(job):
    """`(porcentaje, rótulo)` de la revisión de archivos en curso."""
    progress = job.progress if isinstance(job.progress, dict) else {}
    done, total = progress.get("done"), progress.get("total")
    if isinstance(done, int) and isinstance(total, int) and total > 0:
        scope = str(progress.get("scope") or "")
        return _percent(done, total), (f"{scope} · " if scope else "") + f"{done} de {total} archivos revisados"
    return 0, "Todavía no se revisó ningún archivo."


def _fill_classifying(screen, job):
    screen.headline = "Estamos revisando de qué trata cada archivo."
    screen.headline_rest = "Puede seguir trabajando."
    screen.percent, screen.progress_label = _classify_progress(job)


def _percent(done, total):
    """El avance en pasos de 5 (la hoja de estilos tiene una clase por paso: sin estilos en línea)."""
    return max(0, min(100, int(done * 100 / total) // 5 * 5))


def _authorization(job):
    return Authorization.objects.filter(pk=job.target_id).first() if job is not None else None


def _points_of(authorization):
    if authorization is None:
        return 0
    return sum(len(entry.get("puntos", [])) for entry in authorization.plan.get("ofertas", []))


SAVING_SENTENCE = "Guardando el resultado."


def _sending(job):
    """Lo que se sabe del envío en curso: el estado, la frase, el avance y el paso (T-504). Con todos los
    puntos leídos lo que sigue es guardar. Los pasos son los de la segunda lectura de los «Cumple»."""
    from evaluon.second_pass import views_reading as reading  # lo comparte con la otra pantalla
    authorization = _authorization(job)
    total = _points_of(authorization)
    done = Proposal.objects.filter(authorization=authorization).count() if authorization else 0
    current = min(done + 1, total) if total else 0
    seconds = reading._seconds_since(job)
    percent, label = (_percent(done, total) if total else 0), f"{done} de {total} puntos leídos"
    rest = "La evaluación local no cambia."
    if job.status == JobStatus.QUEUED:
        return dict(kind=reading.EN_ESPERA, headline="El envío está en espera.", rest=rest, percent=percent,
                    progress_label=label, step=reading.PASO_COLA,
                    steps=reading.steps_of(reading.PASO_COLA), seconds=seconds)
    saving = bool(total) and done >= total
    step = reading.PASO_GUARDANDO if saving else reading.PASO_LEYENDO
    headline = (SAVING_SENTENCE if saving else
                f"Leyendo el punto {current} de {total}." if total else "Leyendo los puntos.")
    return dict(kind=reading.LEYENDO, headline=headline, rest=rest, percent=percent, progress_label=label,
                step=step, steps=reading.steps_of(step, current, total), seconds=seconds)


def _fill_sending(screen, procedure, job):
    data = _sending(job)
    screen.kind, screen.steps, screen.seconds = data["kind"], data["steps"], data["seconds"]
    screen.headline, screen.headline_rest = data["headline"], data["rest"]
    screen.percent, screen.progress_label = data["percent"], data["progress_label"]


# Cómo se nombra lo que propone el modelo, en el orden en que se cuenta (T-505).
PROPOSED_ORDER = ("Cumple", "Probablemente cumple", "No cumple", "Probablemente no cumple", "No aplica",
                  "No pudo determinarlo", "Sin respuesta")
_PROPOSED_NAME = {ProposalOutcome.CUMPLE: "Cumple", ProposalOutcome.NO_CUMPLE: "No cumple",
                  ProposalOutcome.NO_APLICA: "No aplica"}
_PROBABLY = {ProposalOutcome.CUMPLE: "Probablemente cumple",
             ProposalOutcome.NO_CUMPLE: "Probablemente no cumple"}
UNDECIDED, ACCEPTED, REJECTED, NO_PROPOSAL = "Sin decidir", "Aceptada", "Rechazada", "Sin propuesta"


def proposed_name(proposal):
    """Lo que propone el modelo, con los mismos nombres que el bloque del punto (`proposal_block.build`)."""
    if proposal.status != ProposalStatus.PROPUESTA:
        return "Sin respuesta"
    if proposal.outcome in _PROPOSED_NAME:
        return _PROPOSED_NAME[proposal.outcome]
    if proposal.outcome == ProposalOutcome.NO_DETERMINADO and proposal.outcome_model in _PROBABLY:
        return _PROBABLY[proposal.outcome_model]
    return "No pudo determinarlo"


def _list_of(parts):
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " y " + parts[-1]


def commission_sentence(accepted, rejected, left):
    """«La Comisión aceptó A, rechazó R y quedan S sin decidir.», sin las partes en cero."""
    if not (accepted or rejected or left):
        return ""
    if not (accepted or rejected):
        return "La Comisión todavía no decidió ninguna propuesta."
    parts = ([f"aceptó {accepted}"] if accepted else []) + ([f"rechazó {rejected}"] if rejected else [])
    if left:
        parts.append(f"queda {left} sin decidir" if left == 1 else f"quedan {left} sin decidir")
    return f"La Comisión {_list_of(parts)}."


def _card_url(procedure, offer_number, state, offer_id, requirement_id):
    """La ficha del punto en la lista de la misma pantalla: el filtro de su oferta y su estado de hoy, con
    el ancla de su tarjeta (`punto-oferta-requisito`, la de `journey/_lista_puntos.html`). Si no se sabe
    el estado, cae en la lista de esa oferta."""
    from evaluon.journey.resumen_evaluador import lista_url  # importa los temas: se carga al usarlo
    link = lista_url(procedure, offer_number, state)
    if state is None:
        return link
    return link.rsplit("#", 1)[0] + f"#punto-{offer_id}-{requirement_id}"


def _fill_summary(screen, user, procedure, job):
    from evaluon.journey import cuenta  # importa los temas: se carga al usarlo
    authorization = _authorization(job)
    rows = []
    if authorization:
        rows = sorted(Proposal.objects.filter(authorization=authorization)
                      .select_related("offer", "requirement").prefetch_related("decisions"),
                      key=lambda p: (p.offer.number, p.requirement.number, p.pk))
    made = sum(1 for p in rows if p.status == ProposalStatus.PROPUESTA)
    without = sum(1 for p in rows if p.status != ProposalStatus.PROPUESTA)
    spent = ledger.spent_case(procedure.pk)
    screen.headline = "La segunda lectura terminó."
    parts = [f"El modelo externo hizo {_plural(made, 'propuesta', 'propuestas')}."]
    if without:
        parts.append(f"A {_plural(without, 'punto', 'puntos')} no se pudo responder.")
    parts.append(f"Costo: {usd(spent)} de los {usd(ledger.case_cap())} de este procedimiento.")
    screen.headline_rest = " ".join(parts)
    screen.summary_rest = ("Cada propuesta está en su punto, marcada como del modelo externo. "
                           "No cambia ningún resultado: decide la Comisión.")
    if not rows:
        return
    names = [proposed_name(p) for p in rows]
    counted = [f"{names.count(n)} {n}" for n in PROPOSED_ORDER if n in names]
    screen.result_line = f"Por resultado propuesto: {_list_of(counted)}."
    last = {}
    for p in rows:  # la última decisión de cada propuesta
        found = sorted(p.decisions.all(), key=lambda d: (d.at, d.pk))
        last[p.pk] = found[-1].action if found else None
    open_ = [p for p in rows if p.status == ProposalStatus.PROPUESTA]
    screen.commission_line = commission_sentence(
        sum(1 for p in open_ if last[p.pk] == DecisionAction.ACEPTAR),
        sum(1 for p in open_ if last[p.pk] == DecisionAction.RECHAZAR),
        sum(1 for p in open_ if last[p.pk] is None))
    states = {punto.key: punto.estado for punto in cuenta.of_procedure(user, procedure).puntos}
    requirements = [p.requirement for p in rows]
    sentences = journey_points.sentences_of(requirements)
    for p, name in zip(rows, names):
        found = journey_points.limit(sentences.get(p.requirement_id, []))
        label = next((s.label for s in found if s.label), "")
        action = last[p.pk]
        status = (NO_PROPOSAL if p.status != ProposalStatus.PROPUESTA else
                  ACCEPTED if action == DecisionAction.ACEPTAR else
                  REJECTED if action == DecisionAction.RECHAZAR else UNDECIDED)
        screen.summary_rows.append(SummaryRow(
            offer=p.offer.number, requirement=p.requirement.number,
            label=f"punto {label} del pliego" if label else "", proposes=name, status=status,
            url=_card_url(procedure, p.offer.number, states.get((p.offer_id, p.requirement_id)),
                          p.offer_id, p.requirement_id)))


def _fill_list(screen, user, procedure, removed, reason):
    listing = plan.build(user, procedure, removed, channel=CHANNEL)
    screen.counts = listing.counts
    screen.count = listing.counts["consultables"]
    screen.not_consulted = not_consulted_sentence(listing.counts)
    screen.lead, screen.rest = _lead(screen.count)
    screen.rest += " Solo sale lo que usted autorice acá." if screen.count else ""
    screen.sha = listing.list_sha256
    screen.reload_url = detail_url(procedure, listing.removed)
    removed_ids = set(listing.removed)
    documents = OfferDocument.objects.in_bulk(
        [item["documento"] for entry in listing.entries for item in entry["salen"]])
    bidders = {offer.pk: offer.bidder for offer in listing.offers}
    for entry in listing.entries:
        files = []
        for item in entry["salen"]:
            document = documents.get(item["documento"])
            kind = document.get_kind_display() if document is not None and document.kind else ""
            title = item["titulo"] if item["titulo"] and item["titulo"] != item["archivo"] else ""
            files.append(FileRow(id=item["documento"], name=item["archivo"],
                                 detail=" · ".join(x for x in (title, kind) if x),
                                 checked=item["documento"] not in removed_ids))
            screen.seen_ids.append(item["documento"])
        blocked = [(item["archivo"], REASON_TEXT.get(item["motivo"], REASON_TEXT[plan.DUDOSO]))
                   for item in entry["no_salen"]]
        kept = sum(1 for f in files if f.checked)
        no = len(blocked) + len(files) - kept
        sale = ("no saldría ningún archivo" if kept == 0
                else "saldría 1 archivo" if kept == 1 else f"saldrían {kept} archivos")
        nosale = ("no sale ninguno" if no == 0 else "no sale 1" if no == 1 else f"no salen {no}")
        screen.offers.append(OfferBox(
            number=entry["numero"], bidder=bidders.get(entry["oferta"], ""), files=files,
            blocked=blocked, summary=f"{sale} y {nosale}."))
    _fill_points(screen, listing)
    destination = plan.destination()
    screen.destination = (
        f"Los archivos van a {destination['servicio'].capitalize()} ({destination['servidor']}), "
        f"con el modelo {model_name(listing.model)}.")
    if listing.priced:
        screen.cost = f"Costo estimado: hasta {usd(listing.estimate_usd)}."
        screen.cost_rest = (f"Ya se gastó {usd(listing.spent_usd)} de los {usd(listing.cap_usd)} "
                            "de este procedimiento.")
    screen.can_authorize = listing.can_authorize
    # Lo que impide autorizar, con su oración (una sola vez: si volvió por el mismo motivo, esa).
    stopped = []
    if not listing.priced:
        stopped.append(authorize.SIN_PRECIO)
    elif listing.exceeds_cap:
        stopped.append(authorize.TOPE_SUPERADO)
    if listing.files == 0:
        stopped.append(authorize.SIN_ARCHIVOS)
    for key in ([reason] if reason and reason not in stopped else []) + stopped:
        title, rest, tone = REFUSAL_TEXT[key]
        if key == authorize.TOPE_SUPERADO:
            title = f"Este envío pasaría el tope de {usd(listing.cap_usd)} de este procedimiento."
        screen.alerts.append(Alert(key, tone, title, rest,
                                   button="ver" if key == authorize.LISTA_CAMBIADA else ""))


def _fill_points(screen, listing):
    """Los puntos que se consultarían, cada uno con lo que pide el pliego y cómo está hoy."""
    wanted = [p["requisito"] for entry in listing.plan["ofertas"] for p in entry["puntos"]]
    requirements = Requirement.objects.in_bulk(wanted)
    sentences = journey_points.sentences_of(list(requirements.values()))
    for entry in listing.plan["ofertas"]:
        for point in entry["puntos"]:
            requirement = requirements[point["requisito"]]
            found = journey_points.limit(sentences.get(requirement.pk, []))
            text = " ".join(s.text for s in found)
            label = next((s.label for s in found if s.label), "")
            screen.points.append(PointRow(
                offer=entry["numero"], requirement=requirement.number,
                label=f"punto {label} del pliego" if label else "",
                text=" ".join(text.split()), result=por_hacer.RESULTADOS[point["estado"]]))
    screen.point_count = len(screen.points)


def screen_for_request(request, procedure):
    """La pantalla para quien la pide: lo quitado y el motivo de un rechazo vienen en la dirección."""
    removed = ints(request.GET.getlist(PARAM_REMOVED))
    return build_screen(request.user, procedure, removed=removed,
                        reason=request.GET.get(PARAM_REASON, ""))


# --- Las rutas -----------------------------------------------------------------------------------


def _procedure(procedure_id):
    try:
        return Procedure.objects.get(pk=procedure_id)
    except Procedure.DoesNotExist:
        raise Http404("No hay un procedimiento con ese número.")


def _enabled(view):
    """Apagada la función las rutas no existen (REQ-221), sea cual sea el método."""
    def wrapper(request, procedure_id):
        if not authorize.enabled():
            raise Http404("No existe.")
        return view(request, procedure_id)
    wrapper.__name__ = view.__name__
    wrapper.__module__ = view.__module__
    return wrapper


def _removed_from(post):
    """Lo quitado: lo que se vio en la lista y ya no está marcado."""
    seen, kept = ints(post.getlist("visto")), set(ints(post.getlist("sale")))
    return [i for i in seen if i not in kept]


@_enabled
@require_POST
def prepare(request, procedure_id):
    """«Ver qué saldría»: pide la clasificación local de los archivos. Solo un evaluador."""
    procedure = _procedure(procedure_id)
    try:
        authorize.prepare(request.user, procedure, channel=CHANNEL)
    except authorize.AuthorizationRefused as refused:
        return redirect(detail_url(procedure, reason=refused.reason))
    return redirect(detail_url(procedure))


@_enabled
@require_POST
def see(request, procedure_id):
    """«Ver qué saldría» con la lista abierta: recarga la pantalla con lo que se destildó. No guarda
    nada; igual lo hace solo un evaluador (si no, 403 y el rechazo queda registrado)."""
    procedure = _procedure(procedure_id)
    require_commission_role(request.user, CommissionRole.EVALUATOR,
                            operation="evaluon.second_pass.views_authorize.see", channel=CHANNEL)
    return redirect(detail_url(procedure, _removed_from(request.POST)))


@_enabled
@require_POST
def authorize_view(request, procedure_id):
    """«Autorizar el envío»: manda al servicio la huella de la lista que se mostró y lo quitado. Lo
    que el servicio rechaza vuelve a la pantalla con su oración."""
    procedure = _procedure(procedure_id)
    removed = _removed_from(request.POST)
    try:
        authorize.authorize(request.user, procedure, request.POST.get("huella", ""), removed,
                            channel=CHANNEL)
    except authorize.AuthorizationRefused as refused:
        if refused.reason == authorize.FUNCION_APAGADA:
            raise Http404("No existe.")
        return redirect(detail_url(procedure, removed, refused.reason))
    return redirect(detail_url(procedure))


@_enabled
@require_GET
def state_view(request, procedure_id):
    """El estado del envío o de la revisión de archivos en curso como JSON, para que la pantalla se
    actualice sola (T-504, REQ-216). Solo lee: no guarda ni manda nada y no lleva texto de documentos ni
    nombres de archivos u oferentes. Solo un evaluador (otro rol: 403 y queda el hecho `rejected`). Sin
    autorización: `{"kind": null}`. Lleva las mismas claves que la ruta de la otra pantalla."""
    procedure = _procedure(procedure_id)
    require_commission_role(request.user, CommissionRole.EVALUATOR, operation=OPERATION_STATE,
                            channel=CHANNEL)
    state, classify, second = _state(procedure)
    body = {"kind": None, "clasificando": None}
    if state == ENVIANDO:
        from evaluon.second_pass import views_reading as reading
        data = _sending(second)
        body = {"kind": data["kind"], "headline": f"{data['headline']} {data['rest']}",
                "percent": data["percent"], "progress_label": data["progress_label"],
                "step": data["step"],
                "steps": [{"key": k, "label": label, "state": st} for k, label, st in data["steps"]],
                "seconds": data["seconds"], "elapsed": reading.elapsed_text(data["seconds"]),
                "can_retry": False, "clasificando": None}
    elif state == CLASIFICANDO:
        percent, label = _classify_progress(classify)
        body["clasificando"] = {"percent": percent, "progress_label": label}
    response = JsonResponse(body)
    response["Cache-Control"] = "no-store"
    return response
