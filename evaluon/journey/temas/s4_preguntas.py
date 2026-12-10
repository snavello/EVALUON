"""Tema s4_preguntas: la lista «Por hacer» de la sección «Evaluación y dictamen» (REQ-090, plan 014,
T-208; feature 025, T-378, REQ-191).

Antes era un bloque y un mosaico de «Preguntas a la Comisión». Ahora es el detalle del mosaico «Por
hacer» (`DETAIL`, que `tablero/tiles.py` toma del tema en lugar del de `resumen.py`): una sola lista con
las tres clases de `journey/por_hacer.py` (puntos por decidir, informes técnicos por cargar y
observaciones por decidir) y, debajo, dos grupos plegados con lo que ya no cuenta como por hacer.

**Una ficha por punto** (`Ficha`): encabezado con la oferta, el oferente, el requisito y el estado del
punto; la opinión del sistema (feature 026, T-380: el resultado con su frase llana, por qué, con qué
evidencia y qué le pregunta a la Comisión, de `journey/opinion.py`), el texto completo del pliego y de
la oferta, plegable, y al pie «Decisión de la Comisión» con todas las acciones del punto y, plegado,
su estado y registro. Un punto por decidir es UNA ficha aunque tenga preguntas y subsanación
(REQ-190). Las preguntas y subsanaciones que no son de un punto por decidir siguen a la vista, con la misma ficha y sus acciones, en «De puntos ya decididos»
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

import dataclasses
from dataclasses import dataclass, field

from django.utils import timezone

from evaluon.accounts.models import CommissionRole
from evaluon.assessment.models import (
    Action,
    AnswerScope,
    Decision,
)
from evaluon.assessment.services import questions as questions_service
from evaluon.assessment.services import remedy as remedy_service
from evaluon.audit.models import Channel
from evaluon.journey import memo, opinion, points, por_hacer, renglones
from evaluon.journey.sections.base import TemaStatus
from evaluon.journey.tablero import resumen
from evaluon.journey.temas import s4_preguntas_acciones as acciones
from evaluon.journey.temas import s4_propuesta_acciones as propuesta
from evaluon.offers.services import offers as offers_service
from evaluon.tenders.models import RequirementClass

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


# Resultado de origen -> (ícono, clase que tiñe la opinión): la definición es de `journey/opinion.py`.
RESULT_LOOK = opinion.LOOK
NOT_APPLICABLE_LOOK = opinion.NOT_APPLICABLE_LOOK
ASK_REMEDY = "¿Se le pide al oferente que subsane?"
CLOSED_WHAT = "Subsanación: ya se evaluó de nuevo"


def when(moment):
    """Fecha y hora locales (America/Argentina/Buenos_Aires), no las de la base en UTC."""
    return f"{timezone.localtime(moment):%d/%m/%Y %H:%M}"


# Los datos del Portal agrupados por fuente: la definición es de `journey/opinion.py`.
PortalGroup = opinion.PortalGroup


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
class Espera:
    """Lo que espera un punto que espera un documento (T-455): el rótulo del pie de la tarjeta y el botón
    para cargarlo (el mismo destino de «Qué falta para dictaminar»); sin botón si quien mira no puede."""

    rotulo: str
    boton: str = ""
    url: str = ""


ROTULO_INFORME = "Espera el informe técnico del área"
ROTULO_HOJA = "Espera la hoja de compliance: haga la consulta y cargue el resultado"


def espera_de(punto, por_oferta, procedure, is_evaluator):
    """La `Espera` de un punto de la cuenta (`journey/cuenta.py`) que espera un documento, o `None`. Solo
    texto y enlace: no cambia qué se puede hacer con el punto."""
    from evaluon.journey import ofertas_simple, resumen_evaluador

    if punto.causa == por_hacer.ESP:
        return Espera(ROTULO_INFORME, "Subir el informe técnico" if is_evaluator else "Ver el informe",
                      resumen_evaluador.informe_url(procedure))
    if punto.causa == por_hacer.DF:
        return Espera(ROTULO_HOJA, "Subir la hoja de compliance" if is_evaluator else "",
                      ofertas_simple.hoja_url(procedure, por_oferta.oferta) if is_evaluator else "")
    return None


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
    read: object = None  # sin cita de la oferta: qué archivos se leyeron (`ReadDocuments`)
    # La opinión del sistema (feature 026, T-380): resultado, por qué, con qué evidencia y qué le
    # pregunta a la Comisión (`journey/opinion.py`).
    opinion: object = None
    state_text: str = ""  # el estado del punto en la matriz, para el pie
    pair_url: str = ""  # la página del punto, con su historial completo
    espera: object = None  # si el punto espera un documento: su `Espera` (T-455)
    titulo: str = ""  # una fila técnica de un renglón: su título, el mismo de la matriz (T-455)
    estado: str = ""  # el estado de la cuenta única (`cuenta.ESTADOS`): el color de la tarjeta (T-455)
    causa: str = ""  # la causa del punto en la cuenta (`por_hacer.PC`, `PN`...): solo el pie de la tarjeta (T-477)

    @property
    def con_propuesta(self):
        """Si el sistema propone un resultado para el punto (Cumple, No cumple o No aplica). Sin estado de
        la cuenta, se mira el resultado guardado (T-457, REQ-228)."""
        if self.estado:
            return self.estado in ("cumple", "no_cumple", "no_aplica")
        outcome = getattr(self.result, "outcome", None)
        return outcome not in ("no_determinado", "sin_documento")

    @property
    def probable(self):
        """El punto es «Probablemente cumple / no cumple»: la conclusión de la primera
        lectura que la segunda no pudo confirmar (T-477, REQ-228). Se lee la causa de la cuenta."""
        return self.causa in (por_hacer.PC, por_hacer.PN)

    @property
    def confirma(self):
        """Lo que confirma la Comisión en un probable: `"cumple"` o `"no_cumple"`; vacío si no lo es (T-496)."""
        return {por_hacer.PC: "cumple", por_hacer.PN: "no_cumple"}.get(self.causa, "")

    @property
    def questions(self):
        return [line for line in self.lines if line.kind == "pregunta"]

    @property
    def remedy(self):
        return next((line for line in self.lines if line.kind == "subsanacion"), None)

    @property
    def footer(self):
        """El pie «Decisión de la Comisión» se dibuja si hay algo que decidir o hacer, o si espera una
        decisión que este usuario no puede tomar («Lo decide un evaluador.»)."""
        return (self.can_decide or any(line.has_actions or line.waits for line in self.lines)
                or self.por_decidir or self.espera is not None)

    @property
    def only_note(self):
        """Quien no puede decidir ve la nota en lugar de los botones."""
        return self.footer and self.espera is None and not self.can_decide and not any(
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


def _outcomes_of(result, evidence):
    """Los resultados a los que se puede corregir: todos menos el propuesto (como el panel del
    punto, `review.pair_review`)."""
    return opinion.corrected_options(result, evidence=evidence)


def _ficha(anchor, offer, requirement, result, state, lines, *, por_decidir, is_evaluator,
           evidence=None):
    """`evidence` (`PorHacer.evidencia`) es obligatoria para la ficha de un punto por decidir de un
    evaluador, la única que ofrece «Corregir» (T-492)."""
    if por_decidir and is_evaluator and evidence is None:
        raise ValueError("La ficha de un punto por decidir necesita su evidencia")
    return Ficha(anchor=anchor, offer=offer, requirement=requirement, result=result,
                 icon=state[0], name=state[1], por_decidir=por_decidir,
                 can_decide=por_decidir and is_evaluator,
                 outcomes=_outcomes_of(result, evidence) if por_decidir and is_evaluator else [],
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
    state_of = {key: por_hacer.holds(cell, key in waiting) or "decidible"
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
                       por_decidir=True, is_evaluator=is_evaluator,
                       evidence=found.evidencia(point.key))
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
    punto completo del pliego de su requisito, lo que la oferta citó (archivo, página y enlace al
    original) y, si no citó nada, qué archivos se leyeron, y la opinión del sistema (feature 026,
    `journey/opinion.py`) con sus condiciones y lo que pregunta. Todo en pocas consultas, para
    todas las fichas."""
    from evaluon.journey.temas import s4_propuesta  # importa este módulo: se carga al usarlo
    from evaluon.journey.temas import s4_propuesta_acciones

    point_map = dict(points.points_of_page(page))
    extra = {f.requirement.pk: f.requirement for f in fichas
             if f.requirement.pk not in point_map}
    if extra:
        point_map.update(points.points_of(extra.values()))
    sentences = {pk: points.sentences_of_points(found) for pk, found in point_map.items()}
    results = {f.result.pk: f.result for f in fichas}
    for cell in page.cells.values():  # la oferta de cada resultado, sin una consulta más (T-382)
        if cell.result is not None and cell.result.pk in results:
            cell.result.offer = cell.offer
    # Sin punto guardado, la evidencia «Del pliego» dice la cita del requisito.
    texts = points.texts_of_page(page)
    fallbacks = {pk: s4_propuesta._excerpt(text.quotes[0].text)
                 for pk, text in texts.items() if text.quotes}
    opinions = opinion.build(results.values(), sentences=sentences, fallbacks=fallbacks,
                             conditions=s4_propuesta.condition_views,
                             estados=por_hacer.de(page).estados_de_resultados,
                             sin_inclinar=por_hacer.de(page).sin_inclinar)
    cells = {cell.result.pk: cell for cell in page.cells.values() if cell.result is not None}
    for ficha in fichas:
        result = ficha.result
        ficha.points = point_map.get(ficha.requirement.pk, [])
        text = texts.get(ficha.requirement.pk)
        if text is not None and ficha.requirement.category == RequirementClass.TECNICO:
            ficha.titulo = renglones.titulo(ficha.requirement, [q.text for q in text.quotes],
                                            procedure.pk) or ""
        ficha.sentences = points.limit(sentences.get(ficha.requirement.pk, []))
        # Una copia por ficha: dos fichas del mismo resultado (el punto y su pregunta ya respondida)
        # tienen cada una sus propias preguntas.
        base = opinions[result.pk]
        view = dataclasses.replace(base, questions=_question_views(ficha.lines, base.say))
        ficha.opinion = view
        if ficha.outcomes:  # «Corregir»: el «no determinado», con el nombre de su causa (REQ-198)
            ficha.outcomes = opinion.corrected_options(result, bool(view.quotes),
                                                       evidence=view.evidence)
        ficha.citations = [q.citation for q in view.quotes]
        ficha.read = view.read
        ficha.portal_groups = view.portal
        ficha.conditions = view.conditions
        cell = cells.get(result.pk)
        ficha.state_text = (s4_propuesta.STATE_TEXT.get(cell.state, "") if cell is not None
                            else "De una evaluación anterior")
        ficha.pair_url = s4_propuesta_acciones.pair_url(procedure, ficha.offer.pk,
                                                        ficha.requirement.pk)


def _question_views(lines, say=opinion.plain_fixed):
    """Las preguntas y la subsanación de la ficha, como las muestra la opinión del sistema («Qué le
    pregunta a la Comisión»): con su ancla, su número si hay más de una pregunta, su estado si ya no
    espera nada y lo registrado."""
    asked = [line for line in lines if line.kind == "pregunta"]
    views = []
    for line in lines:
        label = ""
        if line.kind == "pregunta" and len(asked) > 1:
            label = f"Pregunta {asked.index(line) + 1} de {len(asked)}"
        views.append(opinion.QuestionView(
            anchor=line.anchor, title=say(line.title), note=say(line.note or line.asks),
            kind=line.kind,
            done=line.done, icon=line.icon if line.done else "",
            state=line.name if line.done else "", registered=list(line.registered),
            label=label))
    return views


_portal_groups = opinion.portal_groups


def status(user, procedure):
    """Sin cuentas propias: los pendientes de los puntos ya los lista `s4_propuesta`."""
    return TemaStatus()


def _count(fichas):
    """`(preguntas, subsanaciones)` de las fichas de un grupo."""
    return (sum(len(f.questions) for f in fichas), sum(1 for f in fichas if f.remedy))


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
    # Las fichas de los puntos por decidir no se dibujan en este detalle: están en la lista de puntos de
    # «Evaluación y dictamen» (feature 031, REQ-228; `fichas_de`). Sus grupos aparte (`sin_contexto`)
    # reciben su contexto (opinión, pliego, cita) junto con las tarjetas, en una sola vez: lo hace
    # `fichas_de(..., ademas=...)`, antes de dibujar el detalle.
    # T-231 (E-3): los puntos respondidos que se pueden evaluar de nuevo, de una vez.
    answered = questions_service.answered_pairs(procedure)
    blocked = questions_service.blocked_notice(procedure, answered) if len(answered) else ""
    first = len(answered.groups[0]) if len(answered) else 0
    aviso = propuesta.unpack(request.GET.get("aviso")) if request is not None else None
    from evaluon.journey import cuenta, resumen_evaluador  # se cargan al usarlos
    from evaluon.journey.proceso import frases
    counted = cuenta.of_procedure(user, procedure)
    return {
        "para_revisar": counted.para_revisar, "propuestos": counted.propuestos,
        # Todo número de puntos sale de la cuenta única (feature 031, T-453): las líneas son las de «Qué
        # falta para dictaminar» y los totales los de la cuenta.
        "requisitos": counted.requisitos.se_evaluan, "ofertas_evaluadas": counted.ofertas_evaluadas,
        "total_puntos": sum(counted.totales.values()),
        "faltan": resumen_evaluador.lineas(counted, procedure, is_evaluator),
        "causas": frases.nota_revisar(counted),
        "lista_url": resumen_evaluador.lista_url(procedure, None, cuenta.REVISAR),
        "aviso": aviso, "aviso_id": acciones.AVISO, "evaluated": evaluated,
        "por_hacer": found, "pid": procedure.pk, "is_evaluator": is_evaluator,
        # El botón solo si el pedido no se va a rechazar; si no, el aviso dice qué hacer (D-2).
        "reevaluate_count": 0 if blocked else first, "reevaluate_blocked": blocked,
        "reevaluate_rest": len(answered) - first,
        "fichas": fichas, "reports": _report_rows(found),
        "reports_ok": found.informes_sin_ok,
        "n_reports": found.n_informes_por_cargar + found.n_informes_sin_ok,
        "decided": groups.decided, "closed": groups.closed, "other": groups.other,
        "sin_contexto": groups.decided + groups.closed + groups.other,
        # Cada resumen cuenta las fichas que su grupo muestra, por clase.
        "decided_count": _count(groups.decided), "closed_count": _count(groups.closed),
        "other_count": _count(groups.other),
        "scopes": AnswerScope.choices, "default_scope": AnswerScope.REQUISITO,
    }


@dataclass
class Tarjeta:
    """Un punto de la lista de «Evaluación y dictamen» (feature 031, REQ-228): el punto de la cuenta y
    su ficha (la de siempre, `_ph_ficha.html`); sin ficha si el punto no tiene resultado."""

    punto: object
    ficha: Ficha | None


# El estado de cada punto en el encabezado de su ficha, con los nombres de la cuenta única.
# T-495 (REQ-249): los dos probables llevan su propia marca y su propia caja (clases fijadas en el plan;
# el estilo lo pone la pieza de colores), no las de «Para revisar».
_ICONO = {"cumple": "cumple", "no_cumple": "nocumple", "no_aplica": "na", "revisar": "nodet",
          "espera": "pend", "prob_cumple": "prob-cumple", "prob_no_cumple": "prob-nocumple"}
# La clase de la caja «Opinión del sistema» de cada estado (T-455): un color por estado, el mismo de la
# tabla del resumen y del Cuadro (`journey/opinion.css`).
_CAJA = {"cumple": "r-cumple", "no_cumple": "r-nocumple", "no_aplica": "r-na", "revisar": "r-nodet",
         "espera": "r-espera", "prob_cumple": "r-prob-cumple", "prob_no_cumple": "r-prob-nocumple"}


def fichas_de(user, procedure, page, puntos, *, por_decidir=None, ademas=()):
    """Las `Tarjeta` de `puntos` (los `cuenta.Punto` de un filtro), en ese orden. La ficha de un punto
    por decidir es la de «Por hacer» (con sus preguntas y su subsanación); la de uno ya decidido o que
    espera un documento, la misma sin ellas. Solo arma el contexto (opinión, pliego, cita) de los puntos
    pedidos: la página pesa lo de su filtro. `por_decidir` son las fichas que ya armó `context()` (las
    mismas, sin repetir las consultas); `ademas` son las fichas de los grupos del detalle «Por hacer»
    (`context()["sin_contexto"]`), que reciben su contexto en la misma pasada. Solo lee (P3)."""
    from evaluon.journey import cuenta  # importa este módulo: se carga al usarlo

    is_evaluator = getattr(user, "commission_role", "") == CommissionRole.EVALUATOR
    if por_decidir is None:  # sin las de `context()`, las arma
        fichas, _ = _group(page, por_hacer.de(page), _question_lines(user, procedure, is_evaluator),
                           _remedy_lines(user, procedure, is_evaluator), is_evaluator)
    else:
        fichas = por_decidir
    por_decidir = {(f.offer.pk, f.requirement.pk): f for f in fichas}
    tarjetas, con_ficha = [], []
    cuenta_ = cuenta.of_procedure(user, procedure)
    for punto in puntos:
        result = punto.celda.result
        ficha = por_decidir.get(punto.key)
        if ficha is None and result is not None:
            ficha = _ficha(f"punto-{punto.oferta.pk}-{punto.requisito.pk}", punto.oferta,
                           punto.requisito, result, POINT_DECIDED, [], por_decidir=False,
                           is_evaluator=is_evaluator)
        if ficha is not None:
            nombre = cuenta.NOMBRES[punto.estado]
            if punto.propuesto:
                nombre += ", propuesto por el sistema"
            elif punto.confirmado:
                nombre += ", confirmado por la Comisión"
            ficha.icon, ficha.name = _ICONO[punto.estado], nombre
            ficha.estado = punto.estado
            ficha.causa = punto.causa
            ficha.espera = espera_de(punto, cuenta_.oferta(punto.numero_oferta), procedure, is_evaluator)
            con_ficha.append(ficha)
        tarjetas.append(Tarjeta(punto, ficha))
    if con_ficha or ademas:
        _add_context(con_ficha + list(ademas), user, procedure, page)
    for tarjeta in tarjetas:  # la opinión toma el color del estado de la cuenta, no el de su causa
        ficha = tarjeta.ficha
        if ficha is not None and ficha.opinion is not None and ficha.estado:
            ficha.opinion.icon, ficha.opinion.css = _ICONO[ficha.estado], _CAJA[ficha.estado]
    return tarjetas


def lista_context(procedure):
    """Lo que el parcial de la ficha usa del contexto de la lista (`t`)."""
    return {"pid": procedure.pk, "scopes": AnswerScope.choices,
            "default_scope": AnswerScope.REQUISITO}


def opens(request):
    """Las direcciones viejas del bloque de preguntas (`?preg=abiertas`) abren la lista «Por
    hacer»."""
    return DETAIL if request.GET.get("preg") == "abiertas" else None


urlpatterns = acciones.urlpatterns
