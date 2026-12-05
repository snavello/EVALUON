"""Tema s4_preguntas: preguntas a la Comisión y pedidos de subsanación de la sección «Evaluación y
dictamen» (REQ-090; plan 014, T-208).

Una ficha por pregunta o pedido (feature 024, T-372): encabezado con el tipo, la oferta, el requisito
y el estado; la pregunta como título; lo que el pliego pide, lo que la oferta dice y lo que el sistema
propone en tres cajas separadas (`journey/fuentes.css`); y al pie la respuesta registrada y la acción que
corresponde. Las preguntas abiertas se responden desde la fila (texto y alcance) y las respondidas
muestran su respuesta, quién y cuándo. Los resultados que se pueden subsanar (no se encontró el
documento o falta la hoja de compliance) muestran su recorrido: por decidir, pedida, documento
agregado. Todo sale de los servicios de `assessment` (`questions`, `remedy`): el tema no decide
nada (P3) y las acciones (`s4_preguntas_acciones`) llaman a los mismos servicios y vuelven a la
pestaña con el aviso de lo hecho.

Los pendientes de preguntas (con su enlace «Resolver») los lista `s4_propuesta`, que ya los suma a
la cuenta de la sección; este tema no agrega pendientes propios para no duplicarlos. Un resultado
subsanable sin pedido queda «por decidir» hasta que el evaluador pide la subsanación o decide no
pedirla («No pedir», `remedy.decline_remedy`, T-225): la decisión queda con quién, cuándo y el
motivo, y la fila deja de estar por decidir.

El contexto de cada fila muestra el fundamento completo (P3, T-264): la cita de la oferta, con la
marca «leída por visión» si su página se leyó por visión, y el dato del Portal que motivó la
pregunta, con su enlace y la fecha en que se tomó. Las citas de todas las filas se traen juntas
(`journey/basis.py`), sin una consulta por fila.
"""

from dataclasses import dataclass, field

from django.utils import timezone

from evaluon.accounts.models import CommissionRole
from evaluon.assessment import not_applicable
from evaluon.assessment.models import (
    Action,
    AnswerScope,
    Decision,
    Doubt,
    Outcome,
    Result,
)
from evaluon.assessment.services import questions as questions_service
from evaluon.assessment.services import remedy as remedy_service
from evaluon.audit.models import Channel
from evaluon.journey import basis, memo, points, por_hacer, reading_note
from evaluon.journey.sections.base import TemaStatus
from evaluon.journey.tablero.tiles import Tile, detail_id
from evaluon.journey.temas import s4_preguntas_acciones as acciones
from evaluon.journey.temas import s4_propuesta_acciones as propuesta
from evaluon.offers.services import offers as offers_service

KEY = "s4_preguntas"
SECTION = "evaluacion"
PARTIAL = "journey/temas/s4_preguntas.html"

OPEN = ("nodet", "Abierta")
ANSWERED = ("cumple", "Respondida")
TO_DECIDE = ("nodet", "Por decidir")
REQUESTED = ("pend", "Pedida, falta el documento")
ADDED = ("pend", "Documento agregado")
CLOSED = ("cumple", "Subsanada")
DECLINED = ("cumple", "No se pide")


# Resultado de origen -> (ícono, clase que tiñe la caja del sistema). Sin documento se ve como
# «no cumple», igual que en la propuesta; lo demás sin conclusión, como «no determinado».
RESULT_LOOK = {
    Outcome.CUMPLE: ("cumple", "r-cumple"),
    Outcome.NO_CUMPLE: ("nocumple", "r-nocumple"),
    Outcome.SIN_DOCUMENTO: ("nocumple", "r-nocumple"),
    Outcome.NO_DETERMINADO: ("nodet", "r-nodet"),
}
NOT_APPLICABLE_LOOK = ("na", "r-nodet")
SHOWN_PORTAL = 3  # datos del Portal a la vista por fuente; el resto va plegado
ASK_REMEDY = "¿se le pide al oferente que subsane?"


def when(moment):
    """Fecha y hora locales (America/Argentina/Buenos_Aires), no las de la base en UTC."""
    return f"{timezone.localtime(moment):%d/%m/%Y %H:%M}"


@dataclass
class PortalGroup:
    """Los datos del Portal de una misma fuente: se muestran juntos y la fuente (enlace y fecha) una
    sola vez. `head` son los primeros a la vista y `rest` el resto, plegado."""

    item: object
    label: str
    head: list = field(default_factory=list)
    rest: list = field(default_factory=list)

    @property
    def total(self):
        return len(self.head) + len(self.rest)


@dataclass
class Line:
    """Una ficha: una pregunta a la Comisión o un pedido de subsanación."""

    anchor: str
    title: str  # la pregunta, o qué falta y la decisión que se pide
    rot: str  # el rótulo sobre el título
    icon: str
    name: str
    kind: str  # «pregunta» o «subsanacion»
    registered: list = field(default_factory=list)  # líneas de lo ya registrado
    question_id: int | None = None
    result_id: int | None = None
    can_answer: bool = False
    can_ask: bool = False  # pedir la subsanación
    can_decline: bool = False  # decidir no pedirla
    can_revert: bool = False  # revertir «no pedir»
    can_add: bool = False  # agregar el documento
    can_reevaluate: bool = False
    reevaluate_waits: bool = False
    reason: str = ""
    note: str = ""  # lo que sigue a la pregunta en su último renglón
    # Presentación del resultado de origen (feature 024, REQ-183).
    result_icon: str = ""
    result_class: str = ""
    result_name: str = ""
    result_motive: str = ""
    result_text: str = ""
    result_motive2: str = ""  # otro motivo conocido de la pregunta, por su nombre
    result_note: str = ""  # motivo de la pregunta en texto libre
    # El contexto de la fila (T-228): se llena después, con pocas consultas para todas las filas.
    requirement: object = None
    offer: object = None
    result: object = None
    points: list = field(default_factory=list)  # el punto completo del pliego del requisito
    citations: list = field(default_factory=list)  # lo citado de la oferta (documento y página)
    portal: list = field(default_factory=list)  # los datos del Portal citados (página y fecha)
    portal_groups: list = field(default_factory=list)  # los mismos, agrupados por fuente
    read: object = None  # sin cita de la oferta: qué documentos se leyeron (`ReadDocuments`)


def split_question(text):
    """`(título, nota)` del texto guardado de una pregunta. `compose_question` lo arma en cuatro
    renglones (la cita del pliego, la conclusión del sistema, el texto de la oferta y la pregunta de
    cierre): el título es el último, hasta el primer «?», y lo que sigue es la nota. Sin ese formato
    (un solo renglón) el texto entero es el título. El texto guardado no se toca."""
    lines = [line.strip() for line in (text or "").strip().split("\n") if line.strip()]
    if len(lines) < 2:
        return " ".join((text or "").split()), ""
    last = lines[-1]
    end = last.find("?")
    if end < 0:
        return last, ""
    return last[:end + 1], last[end + 1:].strip()


def _question_lines(user, procedure, is_evaluator):
    lines = []
    for row in questions_service.question_list(user, procedure, channel=Channel.SCREEN):
        question = row.question
        state = ANSWERED if row.answer else OPEN
        title, note = split_question(question.text)
        line = Line(anchor=f"preg-{question.pk}", title=title, note=note,
                    rot="Se le pregunta a la Comisión", kind="pregunta",
                    icon=state[0], name=state[1], question_id=question.pk,
                    reason=question.reason, can_answer=is_evaluator,
                    requirement=question.requirement, offer=question.offer,
                    result=question.result)
        if row.answer is not None:
            who = row.answer.answered_by.username if row.answer.answered_by_id else "—"
            line.registered = [f"«{row.answer.text}»",
                               f"{who} · {when(row.answer.answered_at)} · "
                               f"{AnswerScope(row.answer.scope).label}"]
            if row.previous_answers:
                line.registered.append(
                    f"Reemplaza {len(row.previous_answers)} respuesta(s) anterior(es), "
                    "que quedan en el registro.")
        lines.append(line)
    return lines


def _is_remediable(result, effective):
    """`remedy_service.is_remediable(result)` con el resultado que rige ya conocido (la definición
    es de `por_hacer`, que también cuenta qué subsanaciones esperan una decisión)."""
    return por_hacer.is_remediable(result, effective)


def _remedy_lines(user, procedure, is_evaluator):
    page = memo.matrix_page(user, procedure.pk, channel=Channel.SCREEN)
    lines = []
    live = set()
    # Las decisiones de «no pedir» de todos los resultados subsanables, en una sola consulta.
    remediable = [cell.result.pk for cell in page.cells.values()
                  if cell.result is not None
                  and _is_remediable(cell.result, cell.effective_outcome)]
    declined = remedy_service.declined_for(remediable)
    reverted = remedy_service.reverted_for(remediable)
    path = remedy_service.path_decisions_for(remediable)
    for requirement in page.requirements:
        for offer in page.offers:
            cell = page.cells[(offer.pk, requirement.pk)]
            result = cell.result
            # `cell.effective_outcome` es `review.effective_outcome(result)` ya calculado por la
            # matriz: así no se consulta la decisión de nuevo por cada par (T-221).
            if result is None or not _is_remediable(result, cell.effective_outcome):
                continue
            # El resultado de la celda es el vigente (T-223): no se vuelve a buscar.
            state = remedy_service.state(result, declined=declined.get(result.pk),
                                         applicable=True, decisions=path.get(result.pk, []))
            if not state.applicable:
                continue
            live.add(result.pk)
            what = ("Falta la hoja de compliance" if result.outcome == "no_determinado"
                    else "Falta el documento")
            line = Line(anchor=f"sub-{result.pk}", title=f"{what}: {ASK_REMEDY}",
                        rot="Decide la Comisión", kind="subsanacion",
                        icon=TO_DECIDE[0], name=TO_DECIDE[1], result_id=result.pk,
                        requirement=requirement, offer=offer, result=result)
            if state.requested is not None:
                line.icon, line.name = REQUESTED
                line.registered.append(
                    f"Pedida por {state.requested.user.username} el {when(state.requested.at)}"
                    f" · motivo: {state.requested.note}")
            if state.added is not None:
                line.icon, line.name = ADDED
                reading = ("ya leído" if state.reading == offers_service.STATE_READ
                           else "se está leyendo")
                line.registered.append(
                    f"Documento agregado: «{state.added.document.title}» por "
                    f"{state.added.user.username} el {when(state.added.at)} ({reading})")
                line.can_reevaluate = is_evaluator
                line.reevaluate_waits = not state.can_reevaluate
            if state.declined is not None and state.requested is None:
                line.icon, line.name = DECLINED
                who = (state.declined.user.username if state.declined.user_id
                       else state.declined.username)
                line.registered.append(
                    f"Se decidió no pedirla: {who} el {when(state.declined.occurred_at)}"
                    f" · motivo: {state.declined.detail.get('note', '')}")
            if result.pk in reverted:
                undo = reverted[result.pk]
                who = undo.user.username if undo.user_id else undo.username
                line.registered.append(
                    f"Se revirtió «no pedir»: {who} el {when(undo.occurred_at)}"
                    f" · motivo: {undo.detail.get('note', '')}")
            undecided = state.requested is None and state.declined is None
            line.can_ask = is_evaluator and undecided
            line.can_decline = is_evaluator and undecided
            line.can_revert = (is_evaluator and state.declined is not None
                               and state.requested is None)
            line.can_add = is_evaluator and state.requested is not None
            lines.append(line)
    lines.extend(_closed_lines(procedure, live))
    return lines


def _closed_lines(procedure, live):
    """Las subsanaciones de resultados que ya no rigen (se evaluaron de nuevo): quedan a la
    vista con lo que se pidió y lo que se agregó."""
    decisions = (Decision.objects.filter(
        result__offer__procedure=procedure,
        action__in=(Action.PEDIR_SUBSANACION, Action.SUBSANAR))
        .exclude(result_id__in=live)
        .select_related("user", "document", "result__offer", "result__requirement")
        .order_by("at", "pk"))
    by_result = {}
    for decision in decisions:
        by_result.setdefault(decision.result_id, []).append(decision)
    lines = []
    for result_id, mine in by_result.items():
        result = mine[0].result
        line = Line(anchor=f"sub-{result_id}", title="Subsanación: ya se evaluó de nuevo",
                    rot="Pedido de subsanación", kind="subsanacion",
                    icon=CLOSED[0], name=CLOSED[1], result_id=result_id,
                    requirement=result.requirement, offer=result.offer, result=result)
        for decision in mine:
            if decision.action == Action.PEDIR_SUBSANACION:
                line.registered.append(
                    f"Pedida por {decision.user.username} el {when(decision.at)}"
                    f" · motivo: {decision.note}")
            else:
                line.registered.append(
                    f"Documento agregado: «{decision.document.title}» por "
                    f"{decision.user.username} el {when(decision.at)}")
        lines.append(line)
    return lines


def _add_context(lines, user, procedure):
    """A cada fila le suma lo que hace falta para decidir sin volver atrás (T-228): el punto
    completo del pliego de su requisito, lo que la oferta citó (documento, página y enlace al
    original) y, si no citó nada, qué se leyó. Todo en pocas consultas, para todas las filas."""
    page = memo.matrix_page(user, procedure.pk, channel=Channel.SCREEN)
    point_map = dict(points.points_of_page(page))
    extra = {line.requirement.pk: line.requirement for line in lines
             if line.requirement.pk not in point_map}
    if extra:
        point_map.update(points.points_of(extra.values()))
    result_ids = {line.result.pk for line in lines}
    cited, portal = basis.of_results(result_ids)
    uncited = Result.objects.filter(pk__in=result_ids - set(cited)).select_related("run")
    reads = reading_note.lists_for(uncited)
    for line in lines:
        line.points = point_map.get(line.requirement.pk, [])
        line.citations = cited.get(line.result.pk, [])
        line.portal = portal.get(line.result.pk, [])
        line.portal_groups = _portal_groups(line.portal)
        line.read = reads.get(line.result.pk)
        _add_result(line)


def _portal_groups(citations):
    """Los datos del Portal agrupados por su fuente (el ítem de origen y la etiqueta), en el orden
    de la evaluación."""
    groups = {}
    for citation in citations:
        # Una misma página del Portal puede traer datos de fuentes distintas (cuadro comparativo, acta
        # de apertura): cada dato queda bajo su propia etiqueta (P3).
        group = groups.setdefault((citation.portal_item_id, citation.label), PortalGroup(
            item=citation.portal_item, label=citation.label))
        (group.head if len(group.head) < SHOWN_PORTAL else group.rest).append(citation.text)
    return list(groups.values())


def _add_result(line):
    """Lo que propone el sistema para la ficha: el resultado de origen con su motivo por nombre y su
    explicación completa (REQ-183). Solo presentación: nada se decide acá (P3)."""
    result = line.result
    if not_applicable.shows_not_applicable(result):
        line.result_icon, line.result_class = NOT_APPLICABLE_LOOK
    else:
        line.result_icon, line.result_class = RESULT_LOOK[result.outcome]
    line.result_name = result.get_outcome_display()
    line.result_motive = result.get_doubt_display() if result.doubt else ""
    line.result_text = result.explanation
    # El motivo de la pregunta (`question.reason`): nunca el código crudo.
    reason = line.reason
    if reason in Doubt.values:
        name = Doubt(reason).label
        if name != line.result_motive:
            line.result_motive2 = name
    else:
        line.result_note = reason


def status(user, procedure):
    """Sin cuentas propias: los pendientes de preguntas ya los lista `s4_propuesta`."""
    return TemaStatus()


def context(user, procedure, request):
    is_evaluator = getattr(user, "commission_role", "") == CommissionRole.EVALUATOR
    lines = (_question_lines(user, procedure, is_evaluator)
             + _remedy_lines(user, procedure, is_evaluator))
    _add_context(lines, user, procedure)
    total = len(lines)
    to_decide = sum(1 for line in lines if line.icon == "nodet")
    answered_n = sum(1 for line in lines if line.kind == "pregunta" and line.icon == ANSWERED[0])
    only_open = request is not None and request.GET.get("preg") == "abiertas"
    if only_open:  # filtro simple por dirección: solo lo que espera una respuesta o decisión
        # solo las preguntas abiertas de la matriz vigente (las de `status.open_questions`), sin
        # subsanaciones; no es la cuenta de «Por hacer» (esa es de `por_hacer`)
        counted = {q.pk for status in memo.matrix_page(
            user, procedure.pk, channel=Channel.SCREEN).statuses
            for q in status.open_questions}
        lines = [line for line in lines
                 if line.kind == "pregunta" and line.question_id in counted]
    # T-231 (E-3): los puntos respondidos que se pueden evaluar de nuevo, de una vez.
    answered = questions_service.answered_pairs(procedure)
    blocked = questions_service.blocked_notice(procedure, answered) if len(answered) else ""
    first = len(answered.groups[0]) if len(answered) else 0
    page = memo.matrix_page(user, procedure.pk, channel=Channel.SCREEN)
    aviso = propuesta.unpack(request.GET.get("aviso")) if request is not None else None
    return {
        "aviso": aviso, "aviso_id": acciones.AVISO,
        "evaluated": any(s.evaluated for s in page.statuses),
        "por_hacer": por_hacer.de(page),  # las cuentas de «Por hacer»: las usan el mosaico y la cabecera
        "answered": answered_n,
        "only_open": only_open,
        # El botón solo si el pedido no se va a rechazar; si no, el aviso dice qué hacer (D-2).
        "reevaluate_count": 0 if blocked else first, "reevaluate_blocked": blocked,
        "reevaluate_rest": len(answered) - first,
        "pid": procedure.pk, "lines": lines, "to_decide": to_decide,
        "resolved": total - to_decide, "is_evaluator": is_evaluator,
        "scopes": AnswerScope.choices, "default_scope": AnswerScope.REQUISITO,
    }


def tiles(user, procedure, ctx):
    """El mosaico «Preguntas a la Comisión» (plan 017, T-328; feature 025, T-377): cuántas
    preguntas abiertas y subsanaciones por decidir son de puntos por decidir, los mismos números de
    `por_hacer` que cuentan en «Por hacer» (la pregunta y la subsanación son parte de su punto,
    REQ-190), y cuántas son de puntos ya decididos: esas no cuentan, pero se siguen viendo y se
    pueden atender. Sin evaluación no hay preguntas y dice «Pendiente»: un «0» sería un dato
    inventado (REQ-141). Responder o decidir se hace en el detalle (P6)."""
    ctx = ctx if ctx is not None else context(user, procedure, None)
    detail = detail_id(KEY)
    if not ctx["evaluated"]:
        return [Tile(key="preguntas", title="Preguntas a la Comisión", detail=detail,
                     sub="Todavía no hay una evaluación", missing="Pendiente")]
    found = ctx["por_hacer"]
    sub = (f"{por_hacer.plural(found.preguntas, 'pregunta abierta', 'preguntas abiertas')} y "
           f"{por_hacer.plural(found.subsanaciones, 'subsanación por decidir', 'subsanaciones por decidir')}")
    aparte = []
    if found.preguntas_de_decididos:
        aparte.append(por_hacer.plural(found.preguntas_de_decididos, "pregunta", "preguntas"))
    if found.subsanaciones_de_decididos:
        aparte.append(por_hacer.plural(found.subsanaciones_de_decididos, "subsanación",
                                       "subsanaciones"))
    if aparte:
        sub += f" · de puntos ya decididos, a la vista y sin contar: {' y '.join(aparte)}"
    return [Tile(key="preguntas", title="Preguntas a la Comisión", detail=detail,
                 big=found.preguntas + found.subsanaciones, unit="de puntos por decidir", sub=sub)]


def opens(request):
    """El filtro de preguntas abiertas (`?preg=abiertas`) abre su detalle."""
    return detail_id(KEY) if request.GET.get("preg") == "abiertas" else None


urlpatterns = acciones.urlpatterns
