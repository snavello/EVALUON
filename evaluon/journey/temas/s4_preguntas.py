"""Tema s4_preguntas: la lista «Por hacer» de la sección «Evaluación y dictamen» (REQ-090, plan 014,
T-208; feature 025, T-378, REQ-191).

Antes era un bloque y un mosaico de «Preguntas a la Comisión». Ahora es el detalle del mosaico «Por
hacer» (`DETAIL`, que `tablero/tiles.py` toma del tema en lugar del de `resumen.py`): una sola lista con
las tres clases de `journey/por_hacer.py` (puntos por decidir, informes técnicos por cargar y
observaciones por decidir) y, debajo, dos grupos plegados con lo que ya no cuenta como por hacer.

**Una ficha por punto** (`Ficha`): encabezado con la oferta, el oferente, el requisito y el estado del
punto; las tres cajas separadas (`journey/fuentes.css`): lo que el pliego pide, lo que la oferta dice y
lo que el sistema propone (resultado, motivo, explicación y condiciones, como el panel del punto);
«El sistema pregunta» con la pregunta sola y «El sistema necesita» con qué falta y el recorrido de la
subsanación; y al pie «Decide la Comisión» con todas las acciones del punto. Un punto por decidir es
UNA ficha aunque tenga preguntas y subsanación (REQ-190). Las preguntas y subsanaciones que no son de un
punto por decidir siguen a la vista, con la misma ficha y sus acciones, en «De puntos ya decididos»
(abiertas o por decidir) y «Respondidas y cerradas» (historial); si alguna es de un punto que espera el
informe técnico o una evaluación nueva, en un tercer grupo que solo se dibuja si no está vacío.

Todo sale de `por_hacer` (qué es un punto por decidir y cuántos son) y de los servicios de `assessment`
(`questions`, `remedy`): el tema no decide nada (P3) y las acciones (`s4_preguntas_acciones`,
`s4_propuesta_acciones`) llaman a los mismos servicios y vuelven a esta lista con el aviso de lo
hecho. Un resultado subsanable sin pedido queda «por decidir» hasta que el evaluador pide la
subsanación o decide no pedirla («No pedir», `remedy.decline_remedy`, T-225).

El fundamento de cada ficha es completo (P3, T-264): la cita de la oferta, con la marca «leída por
visión», y el dato del Portal que motivó la pregunta, con su enlace y la fecha en que se tomó. Los de
todas las fichas se traen juntos (`journey/basis.py`), sin una consulta por ficha.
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
from evaluon.journey.tablero import resumen
from evaluon.journey.temas import s4_preguntas_acciones as acciones
from evaluon.journey.temas import s4_propuesta_acciones as propuesta
from evaluon.offers.services import offers as offers_service

KEY = "s4_preguntas"
SECTION = "evaluacion"
PARTIAL = "journey/temas/s4_por_hacer.html"
# El detalle que dibuja este tema: el del mosaico «Por hacer» (`tablero/resumen.py` no lo repite).
DETAIL = resumen.DETAIL_PENDING
# Los orígenes de las filas de pendientes que esta lista dibuja con sus tres clases: los puntos por
# decidir (`s4_propuesta`), los informes técnicos (`s4_informe`), las observaciones (`s4_descartes`)
# y la etapa de la matriz de evaluación, que los detallan. Cualquier otra fila que la sección suma a
# «Por hacer» (aprobar el dictamen del Portal) se sigue viendo, con su acción, debajo de las clases.
ORIGINS = ("s4_propuesta", "s4_informe", "s4_descartes", "s4_preguntas",
           "etapa:matriz_evaluacion")

OPEN = ("nodet", "Abierta")
ANSWERED = ("cumple", "Respondida")
TO_DECIDE = ("nodet", "Por decidir")
REQUESTED = ("pend", "Pedida, falta el documento")
ADDED = ("pend", "Documento agregado")
CLOSED = ("cumple", "Subsanada")
DECLINED = ("cumple", "No se pide")

# El estado del punto en el encabezado de su ficha. Los que esperan el informe técnico o una
# evaluación nueva se nombran como el resto de las pantallas (`por_hacer.RESULTADOS`).
POINT_TO_DECIDE = ("nodet", "Por decidir")
POINT_DECIDED = ("cumple", "Decidido")
POINT_OTHER = {por_hacer.ESP: ("pend", por_hacer.RESULTADOS[por_hacer.ESP]),
               por_hacer.PE: ("pend", por_hacer.RESULTADOS[por_hacer.PE])}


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
ASK_REMEDY = "¿Se le pide al oferente que subsane?"
CLOSED_WHAT = "Subsanación: ya se evaluó de nuevo"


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
    """Una pregunta del sistema a la Comisión o un pedido de subsanación, con su estado y lo que se
    puede hacer con ella. Es parte de la ficha de su punto (`Ficha`)."""

    anchor: str  # `preg-N` o `sub-N`
    title: str  # la pregunta; o, en una subsanación, qué falta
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
    asks: str = ""  # la decisión que se pide, si la subsanación está por decidir
    done: bool = False  # ya no espera nada de la Comisión (respondida, cerrada o decidida)
    in_course: bool = False  # subsanación pedida que espera el documento o su evaluación nueva
    requirement: object = None
    offer: object = None
    result: object = None

    @property
    def is_open(self):
        """La pregunta espera su respuesta."""
        return self.kind == "pregunta" and not self.done

    @property
    def has_actions(self):
        return any((self.can_answer, self.can_ask, self.can_decline, self.can_revert,
                    self.can_add, self.can_reevaluate))

    @property
    def waits(self):
        """Espera una respuesta o una decisión de la Comisión."""
        return self.icon == "nodet"


@dataclass
class Ficha:
    """La ficha de un punto: el punto (oferta × requisito), lo que el pliego pide, lo que la oferta
    dice, lo que el sistema propone, lo que pregunta o necesita y lo que decide la Comisión. Un punto
    por decidir tiene una sola ficha con todas sus preguntas y su subsanación; las preguntas y
    subsanaciones de los demás puntos tienen una ficha cada una."""

    anchor: str
    offer: object
    requirement: object
    result: object
    icon: str  # el estado del punto
    name: str
    por_decidir: bool = False
    can_decide: bool = False  # confirmar, corregir o rechazar la propuesta
    outcomes: list = field(default_factory=list)  # los resultados a los que se puede corregir
    lines: list = field(default_factory=list)  # preguntas y subsanación, en ese orden
    answered: list = field(default_factory=list)  # preguntas ya respondidas de este punto
    # El contexto del punto: se llena después, con pocas consultas para todas las fichas.
    points: list = field(default_factory=list)  # el punto completo del pliego del requisito
    sentences: list = field(default_factory=list)  # su oración con el punto (T-379, REQ-192)
    citations: list = field(default_factory=list)  # lo citado de la oferta (documento y página)
    portal_groups: list = field(default_factory=list)  # datos del Portal, agrupados por fuente
    read: object = None  # sin cita de la oferta: qué documentos se leyeron (`ReadDocuments`)
    conditions: list = field(default_factory=list)  # las condiciones del requisito, una por una
    # El resultado propuesto por el sistema (REQ-183).
    result_icon: str = ""
    result_class: str = ""
    result_name: str = ""
    result_motive: str = ""
    result_motive2: str = ""  # otro motivo conocido de la pregunta, por su nombre
    result_note: str = ""  # motivo de la pregunta en texto libre
    result_text: str = ""

    @property
    def questions(self):
        return [line for line in self.lines if line.kind == "pregunta"]

    @property
    def remedy(self):
        return next((line for line in self.lines if line.kind == "subsanacion"), None)

    @property
    def footer(self):
        """El pie «Decide la Comisión» se dibuja si hay algo que decidir o hacer, o si espera una
        decisión que este usuario no puede tomar («Lo decide un evaluador.»)."""
        return (self.can_decide or any(line.has_actions or line.waits for line in self.lines)
                or self.por_decidir)

    @property
    def only_note(self):
        """Quien no puede decidir ve la nota en lugar de los botones."""
        return self.footer and not self.can_decide and not any(
            line.has_actions for line in self.lines)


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
        line = Line(anchor=f"preg-{question.pk}", title=title, note=note, kind="pregunta",
                    icon=state[0], name=state[1], question_id=question.pk,
                    reason=question.reason, can_answer=is_evaluator, done=row.answer is not None,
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
            # matriz: así no se consulta la decisión de nuevo por cada punto (T-221).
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
            line = Line(anchor=f"sub-{result.pk}", title=what, kind="subsanacion",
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
            line.asks = ASK_REMEDY if undecided else ""
            line.done = not undecided
            # Pedida (con o sin documento agregado): sigue en curso, no está cerrada.
            line.in_course = state.requested is not None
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
        line = Line(anchor=f"sub-{result_id}", title=CLOSED_WHAT, kind="subsanacion",
                    icon=CLOSED[0], name=CLOSED[1], result_id=result_id, done=True,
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


# --- Las fichas ------------------------------------------------------------------------------------


def _outcomes_of(result):
    """Los resultados a los que se puede corregir: todos menos el propuesto (como el panel del
    punto, `review.pair_review`)."""
    return [(value, label) for value, label in Outcome.choices if value != result.outcome]


def _ficha(anchor, offer, requirement, result, state, lines, *, por_decidir, is_evaluator):
    return Ficha(anchor=anchor, offer=offer, requirement=requirement, result=result,
                 icon=state[0], name=state[1], por_decidir=por_decidir,
                 can_decide=por_decidir and is_evaluator,
                 outcomes=_outcomes_of(result) if por_decidir and is_evaluator else [],
                 lines=lines)


@dataclass
class Groups:
    """Lo que no es un punto por decidir pero se sigue viendo y atendiendo."""

    decided: list = field(default_factory=list)  # preguntas y subsanaciones de puntos decididos
    closed: list = field(default_factory=list)  # respondidas y cerradas: el historial
    other: list = field(default_factory=list)  # de puntos que esperan el informe o una evaluación


def _group(page, found, question_lines, remedy_lines, is_evaluator):
    """`(fichas de puntos por decidir, Groups)`. Los números de los grupos son los de `por_hacer`
    (REQ-190): las abiertas y las por decidir de puntos ya decididos; todo lo respondido o cerrado
    va al historial."""
    waiting = por_hacer.waiting_cells(page)
    to_decide = found.claves_por_decidir
    # Decidido es lo mismo que cuenta `por_hacer`: con resultado, sin esperar el informe y sin estar
    # por decidir. Un punto rechazado o a la espera del informe no es ni una cosa ni la otra.
    state_of = {key: por_hacer.visible_state(cell, key in waiting)
                for key, cell in page.cells.items()}
    decided = {key for key, state in state_of.items()
               if state not in (por_hacer.ESP, por_hacer.PE)} - to_decide
    counted = {q.pk for status in page.statuses for q in status.open_questions}
    by_key = {}
    for line in question_lines + remedy_lines:
        by_key.setdefault((line.offer.pk, line.requirement.pk), []).append(line)

    fichas, used = [], set()
    for point in found.puntos:
        mine = by_key.get(point.key, [])
        lines = [line for line in mine if line.kind == "pregunta" and not line.done
                 and line.question_id in counted]
        lines += [line for line in mine if line.kind == "subsanacion"
                  and line.result_id == point.cell.result.pk]
        used.update(id(line) for line in lines)
        ficha = _ficha(f"punto-{point.offer.pk}-{point.requirement.pk}", point.offer,
                       point.requirement, point.cell.result, POINT_TO_DECIDE, lines,
                       por_decidir=True, is_evaluator=is_evaluator)
        ficha.answered = [line for line in mine if line.kind == "pregunta" and line.done]
        fichas.append(ficha)

    def state_of_point(key):
        if key in to_decide:
            return POINT_TO_DECIDE
        if key in decided:
            return POINT_DECIDED
        return POINT_OTHER[state_of.get(key, por_hacer.PE)]

    groups = Groups()
    for line in question_lines + remedy_lines:
        if id(line) in used:
            continue
        key = (line.offer.pk, line.requirement.pk)
        if line.done and not line.in_course:
            bucket = groups.closed  # respondida, «no se pide» o ya evaluada de nuevo
        elif key in decided and (line.kind == "subsanacion" or line.question_id in counted):
            bucket = groups.decided  # abierta, por decidir o en curso, de un punto decidido
        else:
            bucket = groups.other
        bucket.append(_ficha(line.anchor, line.offer, line.requirement, line.result,
                             state_of_point(key), [line], por_decidir=False,
                             is_evaluator=is_evaluator))
    return fichas, groups


def _add_context(fichas, user, procedure, page):
    """A cada ficha le suma lo que hace falta para decidir sin volver atrás (T-228, T-264): el
    punto completo del pliego de su requisito, lo que la oferta citó (documento, página y enlace al
    original) y, si no citó nada, qué se leyó, y el resultado propuesto con sus condiciones. Todo en
    pocas consultas, para todas las fichas."""
    from evaluon.journey.temas import s4_propuesta  # importa este módulo: se carga al usarlo

    point_map = dict(points.points_of_page(page))
    extra = {f.requirement.pk: f.requirement for f in fichas
             if f.requirement.pk not in point_map}
    if extra:
        point_map.update(points.points_of(extra.values()))
    result_ids = {f.result.pk for f in fichas}
    cited, portal = basis.of_results(result_ids)
    uncited = Result.objects.filter(pk__in=result_ids - set(cited)).select_related("run")
    reads = reading_note.lists_for(uncited)
    for ficha in fichas:
        result = ficha.result
        ficha.points = point_map.get(ficha.requirement.pk, [])
        ficha.sentences = points.limit(points.sentences_of_points(ficha.points))
        ficha.citations = cited.get(result.pk, [])
        ficha.portal_groups = _portal_groups(portal.get(result.pk, []))
        ficha.read = reads.get(result.pk)
        ficha.conditions = s4_propuesta.condition_views(result.facts)
        _add_result(ficha)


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


def _add_result(ficha):
    """Lo que propone el sistema para la ficha: el resultado de origen con su motivo por nombre y su
    explicación completa (REQ-183). Solo presentación: nada se decide acá (P3)."""
    result = ficha.result
    if not_applicable.shows_not_applicable(result):
        ficha.result_icon, ficha.result_class = NOT_APPLICABLE_LOOK
    else:
        ficha.result_icon, ficha.result_class = RESULT_LOOK[result.outcome]
    ficha.result_name = not_applicable.result_label(result)
    ficha.result_motive = result.get_doubt_display() if result.doubt else ""
    ficha.result_text = result.explanation
    # El motivo de la pregunta (`question.reason`): nunca el código crudo.
    reason = next((line.reason for line in ficha.questions if line.reason), "")
    if reason in Doubt.values:
        name = Doubt(reason).label
        if name != ficha.result_motive:
            ficha.result_motive2 = name
    else:
        ficha.result_note = reason


def status(user, procedure):
    """Sin cuentas propias: los pendientes de los puntos ya los lista `s4_propuesta`."""
    return TemaStatus()


def _count(fichas):
    """`(preguntas, subsanaciones)` de las fichas de un grupo."""
    return (sum(len(f.questions) for f in fichas), sum(1 for f in fichas if f.remedy))


def _chips(found):
    """El desglose de los puntos por decidir: `(antes, cuenta, después)` de cada etiqueta, solo las
    que no son cero. «De ellos» abre la primera de las dos que son de los no determinados."""
    chips = []
    n = found.no_determinados
    if n:
        chips.append(("", n, "no determinado" + ("" if n == 1 else "s")))
    inside = [(found.no_determinados_con_pregunta, "con una pregunta del sistema"),
              (found.no_determinados_con_subsanacion, "con una subsanación por decidir")]
    first = True
    for count, text in inside:
        if count:
            chips.append(("de ellos, " if first else "y ", count, text))
            first = False
    for count, text in ((found.cumple_sin_confirmar, "«cumple» sin confirmar"),
                        (found.no_cumple_sin_confirmar, "«no cumple» sin confirmar"),
                        (found.no_aplica_sin_confirmar, "«no aplica» sin confirmar")):
        if count:
            chips.append(("", count, text))
    return chips


def _report_rows(found):
    """Una fila por oferta que espera su informe técnico: cuántos puntos esperan y adónde se sube;
    y una por oferta con el informe cargado y el ok pendiente."""
    waiting = []
    for offer in found.informes_por_cargar:
        count = found.por_oferta.get(offer.number, {}).get(por_hacer.ESP, 0)
        waiting.append((offer, count))
    return waiting


def context(user, procedure, request):
    is_evaluator = getattr(user, "commission_role", "") == CommissionRole.EVALUATOR
    page = memo.matrix_page(user, procedure.pk, channel=Channel.SCREEN)
    found = por_hacer.de(page)
    evaluated = any(s.evaluated for s in page.statuses)
    question_lines = _question_lines(user, procedure, is_evaluator)
    remedy_lines = _remedy_lines(user, procedure, is_evaluator)
    fichas, groups = _group(page, found, question_lines, remedy_lines, is_evaluator)
    _add_context(fichas + groups.decided + groups.closed + groups.other, user, procedure, page)
    # T-231 (E-3): los puntos respondidos que se pueden evaluar de nuevo, de una vez.
    answered = questions_service.answered_pairs(procedure)
    blocked = questions_service.blocked_notice(procedure, answered) if len(answered) else ""
    first = len(answered.groups[0]) if len(answered) else 0
    aviso = propuesta.unpack(request.GET.get("aviso")) if request is not None else None
    return {
        "aviso": aviso, "aviso_id": acciones.AVISO, "evaluated": evaluated,
        "por_hacer": found, "pid": procedure.pk, "is_evaluator": is_evaluator,
        # El botón solo si el pedido no se va a rechazar; si no, el aviso dice qué hacer (D-2).
        "reevaluate_count": 0 if blocked else first, "reevaluate_blocked": blocked,
        "reevaluate_rest": len(answered) - first,
        "fichas": fichas, "chips": _chips(found), "reports": _report_rows(found),
        "reports_ok": found.informes_sin_ok,
        "n_reports": found.n_informes_por_cargar + found.n_informes_sin_ok,
        "waiting": found.por_resultado.get(por_hacer.ESP, 0),
        "decided": groups.decided, "closed": groups.closed, "other": groups.other,
        # Cada resumen cuenta las fichas que su grupo muestra, por clase.
        "decided_count": _count(groups.decided), "closed_count": _count(groups.closed),
        "other_count": _count(groups.other),
        "scopes": AnswerScope.choices, "default_scope": AnswerScope.REQUISITO,
    }


def opens(request):
    """Las direcciones viejas del bloque de preguntas (`?preg=abiertas`) abren la lista «Por
    hacer»."""
    return DETAIL if request.GET.get("preg") == "abiertas" else None


urlpatterns = acciones.urlpatterns
