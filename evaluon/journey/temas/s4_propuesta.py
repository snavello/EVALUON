"""Tema s4_propuesta: la propuesta de evaluación por oferta y requisito de la sección «Evaluación y
dictamen» (REQ-089, REQ-097; plan 014, T-207).

Muestra «Evaluar todas las ofertas», el avance del pedido y la tabla de requisitos por ofertas con
lo que el sistema propone (cumple, no cumple o, sin determinar, el nombre de su causa: REQ-198) y su
fundamento: cada fila se abre y
dice, por oferta, el fundamento, el estado de la propuesta y, si la Comisión decidió, quién, cuándo
y con qué motivo. El evaluador confirma, corrige o rechaza desde la fila o desde el detalle del par
(que se abre dentro de la pestaña, con su historial); un operador ve el estado y no los botones.
Todo sale de `matrix_page` (la definición única de «vigente» y del estado de un par, ADR-0039): el
tema no los redefine ni decide nada (P3). Las acciones están en `s4_propuesta_acciones`.

Las cuentas de pendientes y sugerencias las suma la etapa `matriz_evaluacion` de la 013; este tema
las lista una por una, con su enlace a esta pestaña, y coinciden con las de la barra.

El fundamento de cada celda se ve completo (P3, T-264): el dato del Portal con el enlace a su página y
la fecha en que se tomó, y la cita de una página leída por visión con la marca, el aviso de que
conviene que la Comisión la vuelva a chequear y el enlace a la imagen, como en la pantalla de la 004.
Las citas de todas las celdas se traen juntas, sin una consulta por celda (T-223).
"""

import dataclasses
from dataclasses import dataclass, field

from django.http import Http404
from django.shortcuts import render
from django.urls import path, reverse
from django.utils import timezone
from django.views.decorators.http import require_GET

from evaluon.accounts.models import CommissionRole
from evaluon.assessment import inclination
from evaluon.assessment.models import Decision, Outcome, Result
from evaluon.assessment.services import evaluate, external_stages, review
from evaluon.assessment.services import matrix as matrix_service
from evaluon.audit.models import Channel
from evaluon.journey import basis, cuenta, external, memo, opinion, points, por_hacer, reevaluar
from evaluon.journey.renglones import lines_of, renglon_text, table_rows
from evaluon.journey.sections.base import Item, TemaStatus
from evaluon.journey.stages import base as stage_base
from evaluon.journey.stages import evaluacion as evaluation_stage
from evaluon.journey.stages import stage_of
from evaluon.journey.tablero import charts
from evaluon.journey.tablero.tiles import Tile, detail_id
from evaluon.journey.temas import s4_preguntas
from evaluon.journey.temas import s4_propuesta_acciones as acciones
from evaluon.journey.window import plain_reason
from evaluon.tenders.models import RequirementClass

KEY = "s4_propuesta"
SECTION = "evaluacion"
PARTIAL = "journey/temas/s4_propuesta.html"

TYPE_ORDER = (RequirementClass.FORMAL, RequirementClass.ECONOMICO, RequirementClass.TECNICO)
TYPE_LABELS = {
    RequirementClass.FORMAL: "Requisitos formales",
    RequirementClass.ECONOMICO: "Requisitos económicos",
    RequirementClass.TECNICO: "Requisitos técnicos por renglón",
}
EXTERNAL = "externo"
EXTERNAL_LABEL = "Requisitos que se cumplen con información externa"
TYPE_OPTIONS = (("formal", "Formales"), ("economico", "Económicos"),
                ("tecnico", "Técnicos por renglón"), (EXTERNAL, "Con información externa"))
SHOW_OPTIONS = (("", "Todos los requisitos"),
                ("sin-decidir", "Solo los que falta atender: para revisar, probables, propuestos sin confirmar o que esperan un documento"),
                ("abiertas", "Solo lo abierto (sin decidir, rechazado o sin que el sistema afirme "
                             "si cumple)"),
                ("nocumple", "Solo los que no cumplen"))
EXCERPT = 200

# Resultado vigente (la clave de `por_hacer.RESULTADOS`) -> ícono. El nombre es el de la celda del
# Cuadro (`opinion.cell_name`, REQ-197).
STATE_ICONS = {por_hacer.OK: "cumple", por_hacer.NO: "nocumple", por_hacer.NA: "na",
               por_hacer.ESP: "pend", por_hacer.PE: "pend",
               **{clave: opinion.undetermined_look(clave)[0] for clave in por_hacer.SIN_DETERMINAR},
               # T-495 (REQ-249): los dos probables tienen su propia marca («✓?» y «×?»), no la del «?» de
               # «Para revisar» (`_sprite.html`; el color lo pone la pieza de estilos).
               por_hacer.PC: "prob-cumple", por_hacer.PN: "prob-nocumple"}
# La leyenda de la tabla: los tres sin determinar con su ícono y su nombre (REQ-198).
UNDETERMINED_LEGEND = tuple((STATE_ICONS[clave], por_hacer.RESULTADOS[clave])
                            for clave in por_hacer.SIN_DETERMINAR)
# Resultado de cada condición del requisito -> (ícono, nombre) (T-237, REQ-104).
CONDITION_ICONS = {
    "cumple": ("cumple", "Cumple"),
    "no_cumple": ("nocumple", "No cumple"),
    "no_consta": ("nodet", "No consta"),
}
# Una condición «no determinada» se nombra como un punto sin determinar sin motivo (REQ-198, regla
# del ADR-0083): «Evidencia insuficiente en la oferta» si trae una cita y, si no, «No encontrado en
# la oferta».
CONDITION_UNDETERMINED = {True: ("nodet", por_hacer.RESULTADOS[por_hacer.EI]),
                          False: ("nodet", por_hacer.RESULTADOS[por_hacer.NE])}  # T-421: «Sin dato suficiente»
STATE_TEXT = {
    matrix_service.PENDING: "Propuesto, sin decidir",
    matrix_service.CONFIRMED: "Confirmado",
    matrix_service.CORRECTED: "Corregido",
    matrix_service.REJECTED: "Rechazado",
}
VERBS = {"confirmar": "Confirmado", "corregir": "Corregido", "rechazar": "Rechazado"}


# T-257: con qué resolvió el sistema una condición que el modelo dejó sin dato (`cubierta_por`).
COVERED_BY = {
    "portal": "dato del Portal de Compras",
    "iva_precio_final_portal": "criterio de la Comisión: el precio del Portal es final con IVA",
    "ausencia_verificada": "por ausencia: ningún documento leído lo contradice",
}


def condition_views(facts):
    """Las condiciones del requisito que revisó el modelo, una por una, para la celda (T-237,
    REQ-104): lo que exige cada una, su dato, su resultado y dónde está su cita. Vacía si el
    resultado no las trae (lo decidió una regla, o es anterior a `evaluacion-v6`)."""
    views = []
    for item in (facts or {}).get("condiciones") or []:
        cite = item.get("cita") or {}
        icon, name = CONDITION_ICONS.get(item.get("resultado")) or CONDITION_UNDETERMINED[
            cite.get("tipo") in ("oferta", "portal")]
        if cite.get("tipo") == "oferta":
            where = f"{cite.get('documento', '')} · página {cite.get('pagina', '')}"
        elif cite.get("tipo") == "portal":
            where = "dato del Portal de Compras"
        else:
            where = ""
        # T-257: la condición que resolvió una regla dice con qué (el Portal o un criterio).
        covered = "ausencia_verificada" if item.get("por_ausencia") else item.get("cubierta_por")
        where = COVERED_BY.get(covered, where)
        views.append({"text": item.get("condicion", ""), "datum": item.get("dato", ""),
                      "icon": icon, "name": name, "where": where})
    return views


@dataclass
class CellView:
    """Un par de la tabla, con lo que se muestra y lo que se puede hacer."""

    offer: object
    cell: object
    icon: str = ""
    name: str = ""  # el resultado vigente, con el nombre de la celda del Cuadro (REQ-197)
    note: str = ""  # debajo de «No encontrado en la oferta»: «falta el documento»
    state_text: str = ""
    decided: str = ""  # «Corregido por … el 07/10/2026 16:40 · motivo: …»
    # La opinión del sistema (feature 026, T-380): resultado propuesto, por qué, con qué evidencia
    # y qué le pregunta a la Comisión (`journey/opinion.py`).
    opinion: object = None
    technical: bool = False
    counted: bool = False  # punto por decidir: el que cuenta «Por hacer» (`por_hacer`)
    can_decide: bool = False
    options: list = field(default_factory=list)  # resultados a los que se puede corregir
    pair_url: str = ""

    @property
    def result(self):
        return self.cell.result

    @property
    def open(self):
        """Algo que la Comisión debe mirar: sin decidir, sin determinar (REQ-198) o rechazado."""
        if self.cell.result is None:
            return False
        return (self.cell.state in (matrix_service.PENDING, matrix_service.REJECTED)
                or self.cell.effective_outcome in (Outcome.NO_DETERMINADO, Outcome.SIN_DOCUMENTO))


@dataclass
class Row:
    requirement: object
    number: int
    category: str
    text: str
    document: str
    quote: str
    cells: list
    technical: bool
    points: list = field(default_factory=list)  # el punto completo del pliego (T-228)
    external: tuple = ()  # consultas externas que lo cubren; vacío si se resuelve con la oferta
    lead: str = ""  # de un renglón técnico: el comienzo de su cita (T-339)
    commons_count: int = 0  # cuántos puntos comunes tiene (se ven una vez, en el grupo)
    sentences: list = field(default_factory=list)  # su oración del pliego con el punto (T-379)


def _day(moment):
    """La fecha en hora local (America/Argentina/Buenos_Aires), no la de la base en UTC."""
    return f"{timezone.localtime(moment):%d/%m/%Y}"


def when(moment):
    return f"{timezone.localtime(moment):%d/%m/%Y %H:%M}"


def _excerpt(text):
    text = " ".join((text or "").split())
    return text if len(text) <= EXCERPT else text[:EXCERPT].rstrip() + "…"


def _tab(procedure):
    return reverse("expedientes:evaluacion", args=[procedure.pk])


def _technical_cells(page):
    """Los puntos de las filas técnicas: se deciden con el ok del informe del área, no acá. La
    definición es de `journey/por_hacer.py`."""
    return por_hacer.technical_cells(page)


def waiting_cells(page):
    """Los puntos de filas técnicas cuya oferta todavía no tiene el ok del informe técnico (ver
    `por_hacer.waiting_cells`)."""
    return por_hacer.waiting_cells(page)


def visible_state(cell, waiting, quoted, evidence):
    """La clave de resultado que ven el cuadro, el paso 4 y sus totales (ver
    `por_hacer.visible_state`)."""
    return por_hacer.visible_state(cell, waiting, quoted, evidence)


def visible_counts(page):
    """`{numero de oferta: Counter de resultados}` de las ofertas evaluadas (ver
    `por_hacer.visible_counts`)."""
    return por_hacer.visible_counts(page)


# --- Estado y lista de pendientes ----------------------------------------------------------------


# Por qué importa cada pendiente (REQ-129; T-318 suma `Item.why`). Lo escribe el tema y no inventa
# nada del caso: dice qué es el renglón y qué pasa si se lo deja.
WHY_PAIR = ("Es una propuesta del sistema: no vale como resultado hasta que un evaluador la "
            "confirme, la corrija o la rechace.")
WHY_QUESTION = ("El sistema no pudo concluir este requisito y pide una respuesta de la Comisión; "
                "mientras no se responda, el punto sigue abierto.")
NOUN_POINTS = "puntos para revisar"
NOUN_WAITING = "puntos que esperan un documento"  # la hoja de compliance (feature 031, T-453)
NOUN_PROPOSED = "propuestos por el sistema, sin confirmar"
PROPOSED = (por_hacer.OK, por_hacer.NO, por_hacer.NA)


def _with_why(why, **fields):
    """Un `Item` con su `why`, si `Item` ya tiene el campo (lo suma T-318); si no, sin él."""
    if "why" in {f.name for f in dataclasses.fields(Item)}:
        fields["why"] = why
    return Item(**fields)


def _items(page, procedure):
    """`(pendientes, propuestos)`: cada punto por decidir de esta pestaña, con su ancla, y ninguna otra
    cosa. Los pendientes son los para revisar y los que esperan la hoja de compliance; los propuestos,
    lo que el sistema propone como «Cumple», «No cumple» o «No aplica» sin confirmar (REQ-226). Los
    puntos: la pregunta del
    sistema y la subsanación por decidir son parte de su punto y no se cuentan aparte (REQ-190);
    el descarte propuesto es decisión de la Comisión y lo lista `s4_descartes` (T-210), y los oks
    del informe técnico del área, `s4_informe` (T-209). Los puntos salen de `por_hacer`, la
    definición única de qué es un punto por decidir (REQ-189)."""
    base = _tab(procedure)
    point_map = points.points_of_page(page)
    found = por_hacer.de(page)
    offers = {offer.pk: offer for offer in page.offers}
    pending, proposed = [], []
    # Las claves por decidir, en el orden de la matriz. El nombre de un sin determinar pide saber si
    # tiene cita: una consulta para todos (`PorHacer.citados`, REQ-198).
    for requirement in page.requirements:
        for offer in page.offers:
            if (offer.pk, requirement.pk) not in found.claves_por_decidir:
                continue
            item = _point_item(base, found, offers[offer.pk], requirement, point_map)
            # Lo que el sistema propone como «Cumple», «No cumple» o «No aplica» no es «para revisar»
            # (feature 031, REQ-226): es una sugerencia, a confirmar en conjunto.
            if found.estado((offer.pk, requirement.pk)) in PROPOSED:
                proposed.append(dataclasses.replace(item, kind="propuesto", noun=NOUN_PROPOSED))
            elif cuenta.state_of_key(found.estado((offer.pk, requirement.pk))) == cuenta.ESPERA:
                # Lo que espera la hoja no es «para revisar»: se nombra «espera un documento».
                pending.append(dataclasses.replace(
                    item, kind="par_espera", noun=NOUN_WAITING,
                    group_url=f"{base}?estado={cuenta.ESPERA}#lista"))
            else:
                pending.append(item)
    return pending, proposed


def _point_text(found, offer, requirement):
    key = (offer.pk, requirement.pk)
    name = por_hacer.RESULTADOS[found.estado(key)]
    # Lo que el sistema propone, sin confirmar, se dice como propuesta (REQ-226).
    proposed = ", propuesto por el sistema, sin confirmar" if found.estado(key) in PROPOSED else ""
    return (f"Oferta {offer.number} · requisito {requirement.number}: "
            f"{name[:1].lower() + name[1:]}{proposed}")


def _point_item(base, found, offer, requirement, point_map):
    """El renglón de «Por hacer» de un punto por decidir (ver `_items`)."""
    key = (offer.pk, requirement.pk)
    return _with_why(
        WHY_QUESTION if found.questions.get(key) else WHY_PAIR,
        text=_point_text(found, offer, requirement),
        url=(f"{base}?oferta={offer.number}&estado={cuenta.state_of_key(found.estado(key))}"
             f"#punto-{offer.pk}-{requirement.pk}"),
        count=1, action="Resolver", kind="par", noun=NOUN_POINTS,
        group_url=f"{base}?estado={cuenta.REVISAR}#lista",
        points=tuple(point_map.get(requirement.pk, ())))


def status(user, procedure):
    page = memo.matrix_page(user, procedure.pk, channel=Channel.SCREEN)
    runs = [s.run for s in page.statuses if s.evaluated]
    if not runs:
        return TemaStatus(detailed_stages=("matriz_evaluacion",))
    latest = max(run.built_at for run in runs)
    source = (f"Propuesta del sistema: {len(runs)} de {len(page.offers)} ofertas evaluadas con "
              f"la matriz versión {page.version.number}, la última el {_day(latest)}.")
    pending, suggestions = _items(page, procedure)
    return TemaStatus(sources=(source,), pending_items=tuple(pending),
                      suggestion_items=tuple(suggestions),
                      detailed_stages=("matriz_evaluacion",))


# --- La tabla --------------------------------------------------------------------------------------


def _where(quote):
    segment = quote.segment
    document = segment.reading.document.title
    return f"{document} › {segment.path}" if segment.path else document


def decision_line(decision, result=None, quoted=False, *, evidence):
    """«Corregido por X el 07/10/2026 16:40 · resultado: No cumple · motivo: …» (hora local). Un
    «no determinado» se nombra por la causa del resultado decidido (`result`, que tiene una cita de
    la oferta si `quoted`), como su celda (REQ-198)."""
    who = decision.user.username if decision.user_id else "—"
    verb = VERBS.get(decision.action, decision.get_action_display())
    line = f"{verb} por {who} el {when(decision.at)}"
    if decision.outcome_after:
        line += f" · resultado: {opinion.outcome_name(decision.outcome_after, result, quoted, evidence=evidence)}"
    if decision.note:
        line += f" · motivo: {decision.note}"
    return line


def origin_look(result, evidence):
    """(ícono, clase) del resultado de origen: el que propuso el sistema, con el mismo criterio que
    la opinión (`journey/opinion.py`); nunca la corrección de la Comisión (feature 024, REQ-184)."""
    return opinion.look_of(result, evidence=evidence)


def origin_class(result, evidence):
    """La clase que tiñe la caja «El sistema propone» (ver `origin_look`)."""
    return origin_look(result, evidence)[1]


def _cell_views(page, user, sentences=None):
    """Una `CellView` por par, con la opinión del sistema y la decisión, en pocas consultas."""
    technical = _technical_cells(page)
    por_hacer_now = por_hacer.de(page)  # qué puntos están por decidir: los de «Por hacer»
    results = [cell.result for cell in page.cells.values() if cell.result is not None]
    for cell in page.cells.values():  # la oferta de cada resultado, sin una consulta más (T-382)
        if cell.result is not None:
            cell.result.offer = cell.offer
    ids = [result.pk for result in results]
    # La opinión de todos los pares de una vez (citas, lo leído y la oración del pliego):
    # `journey/opinion.py`.
    opinions = opinion.build(results, sentences=sentences, conditions=condition_views,
                             estados=por_hacer_now.estados_de_resultados,
                             sin_inclinar=por_hacer_now.sin_inclinar)
    last = {}
    for decision in (Decision.objects.filter(result_id__in=ids, action__in=review.STATE_ACTIONS)
                     .select_related("user").order_by("at", "pk")):
        last[decision.result_id] = decision
    is_evaluator = getattr(user, "commission_role", "") == CommissionRole.EVALUATOR
    views = {}
    for key, cell in page.cells.items():
        view = CellView(offer=cell.offer, cell=cell)
        views[key] = view
        if cell.result is None:
            continue
        result = cell.result
        view.state_text = STATE_TEXT[cell.state]
        state = por_hacer_now.estado(key)
        view.icon, view.name = STATE_ICONS[state], por_hacer.RESULTADOS[state]
        view.note = opinion.cell_note(cell) if state == por_hacer.NE else ""
        view.opinion = opinions[result.pk]
        quoted = bool(view.opinion.quotes)
        decision = last.get(result.pk)
        evidence = view.opinion.evidence  # la misma lectura que dio el nombre (`opinion.build`)
        view.decided = (decision_line(decision, result, quoted, evidence=evidence)
                        if decision else "")
        view.technical = key in technical
        view.counted = key in por_hacer_now.claves_por_decidir
        view.can_decide = is_evaluator and not view.technical
        view.options = opinion.corrected_options(result, quoted, evidence=evidence)
        view.pair_url = acciones.pair_url(page.procedure, cell.offer.pk, cell.requirement.pk)
    return views


def _rows(page, user):
    sentence_map = points.sentences_of_page(page)
    views = _cell_views(page, user, sentence_map)
    quotes = points.quotes_of_page(page)
    texts = points.texts_of_page(page)
    point_map = points.points_of_page(page)
    flagged = {e.requirement.pk: e.checks for e in external.requirements_of_page(page)}
    rows = []
    for requirement in page.requirements:
        mine = quotes.get(requirement.pk, [])
        first = mine[0] if mine else None
        # El texto vigente después de las circulares, el que lee la evaluación.
        current = texts[requirement.pk].quotes
        now = current[0].text if current else ""
        items = ", ".join(str(i) for i in requirement.items)
        text = lead = _excerpt(now) if first else "Sin cita"
        if requirement.category == RequirementClass.TECNICO:
            text = f"Renglón {items or '—'} · {text}"
        cells = [views[(offer.pk, requirement.pk)] for offer in page.offers]
        rows.append(Row(
            requirement=requirement, number=requirement.number, category=requirement.category,
            text=text, document=_where(first) if first else "Sin cita",
            quote=now, cells=cells,
            technical=any(c.technical for c in cells),
            points=point_map.get(requirement.pk, []),
            external=flagged.get(requirement.pk, ()), lead=lead,
            # Un renglón técnico se presenta con su bien (T-339); su cláusula común va una vez en el
            # grupo, no repetida en cada fila.
            sentences=([] if requirement.category == RequirementClass.TECNICO
                       else sentence_map.get(requirement.pk, []))))
    return rows


# --- Renglones técnicos: su bien y sus puntos comunes (T-339) ------------------------------------


def _shared_segments(technical, quotes):
    """Los tramos que citan todos los renglones técnicos con los mismos fragmentos: de ahí salen
    los puntos comunes. Se compara lo citado (no el texto vigente), para que un cambio de circular
    en un renglón no saque al punto de los comunes de los demás."""
    if len(technical) < 2:
        return set()
    marks = []
    for row in technical:
        found = {}
        for quote in quotes.get(row.requirement.pk, []):
            found.setdefault(quote.segment_id, []).append((quote.char_start, quote.char_end))
        marks.append({segment: tuple(sorted(spans)) for segment, spans in found.items()})
    return {segment for segment, spans in marks[0].items()
            if all(other.get(segment) == spans for other in marks[1:])}


def _own_row(point, row):
    """El punto de la tabla de renglones con solo el encabezado de las columnas y la fila del
    renglón (el literal completo queda una vez en el grupo, P3)."""
    header = point.text.split("\n")[0]
    marked = any(mark for _, mark in point.parts)
    text = f"{header}\n{row}"
    parts = ((header + "\n", False), (row, marked))
    return dataclasses.replace(point, parts=parts, head=parts, long=False, chars=len(text))


def technical_views(rows, procedure_id, quotes):
    """Arma lo que se ve al abrir los renglones técnicos, como en el Pliego (T-338): cada renglón
    con su bien en el título, la fila de la tabla de renglones que le toca (no la tabla entera) y
    un enlace a los puntos comunes, que se muestran una sola vez en la cabecera del grupo. Es común
    el punto que citan todos los renglones, con los mismos fragmentos y sin cambios de circular.
    Devuelve `{"points": [...], "tables": [...]}`: los puntos comunes y las tablas, completos (P3:
    el literal no se pierde, solo se deja de repetir). Cambia las filas en el lugar; no toca las
    celdas ni las acciones de la Comisión (P6)."""
    technical = [row for row in rows if row.category == RequirementClass.TECNICO
                 and not row.external]
    common = {"points": [], "tables": []}
    if not technical:
        return common
    everywhere = _shared_segments(technical, quotes)
    seen_points, seen_tables = set(), set()
    for row in technical:
        items = row.requirement.items
        number = items[0] if len(items) == 1 else None
        views, mine = [], 0
        for point in row.points:
            key = point.segment_id
            of_table = table_rows(point.text)
            if of_table and number in of_table and not point.changes:
                views.append(_own_row(point, of_table[number]))
                if key not in seen_tables:
                    seen_tables.add(key)
                    common["tables"].append(point)
            elif not of_table and not point.changes and key in everywhere:
                mine += 1
                if key not in seen_points:
                    seen_points.add(key)
                    common["points"].append(point)
            else:
                views.append(point)
        row.points, row.commons_count = views, mine
        if number is not None:
            tables = [q.text for q in quotes.get(row.requirement.pk, []) if table_rows(q.text)]
            text = renglon_text(number, tables, {}, None)
            if text is None:
                text = renglon_text(number, tables, lines_of(procedure_id), row.lead)
            row.text = text
    return common


def _select(rows, query):
    """Aplica los filtros de la dirección. Un valor desconocido se ignora."""
    kind = query.get("tipo", "")
    show = query.get("ver", "")
    if kind not in dict(TYPE_OPTIONS):
        kind = ""
    if show not in dict(SHOW_OPTIONS):
        show = ""
    chosen = []
    for row in rows:
        if kind == EXTERNAL and not row.external:
            continue
        if kind and kind != EXTERNAL and row.category != kind:
            continue
        if show == "sin-decidir" and not any(c.counted for c in row.cells):
            continue
        if show == "abiertas" and not any(c.open for c in row.cells):
            continue
        # «No cumple» es solo el «no cumple» guardado: «no se encontró el documento» es «No
        # encontrado en la oferta» (ADR-0083, punto 4).
        if show == "nocumple" and not any(
                c.cell.effective_outcome == Outcome.NO_CUMPLE for c in row.cells):
            continue
        chosen.append(row)
    return chosen, kind, show


def _groups(rows, common=None):
    """Los requisitos que se cumplen con información externa, aparte y primero (T-228); después los
    de cada clase. Los técnicos llevan en la cabecera sus puntos comunes (T-339)."""
    groups = []
    outside = [row for row in rows if row.external]
    if outside:
        groups.append({"category": EXTERNAL, "label": EXTERNAL_LABEL, "count": len(outside),
                       "rows": outside, "external": True})
    rows = [row for row in rows if not row.external]
    for category in TYPE_ORDER:
        mine = [row for row in rows if row.category == category]
        if mine:
            shared = common if (category == RequirementClass.TECNICO and common
                                and (common["points"] or common["tables"])) else None
            groups.append({"category": category, "label": TYPE_LABELS[category],
                           "count": len(mine), "rows": mine, "common": shared})
    return groups


def _progress(user, procedure):
    """El avance del pedido en curso o la falla del último, desde la etapa de la 013."""
    stage = stage_of(evaluation_stage, user, procedure)
    return {
        "running": stage.state == stage_base.EN_CURSO,
        "failed": stage.state == stage_base.CON_ERROR,
        "detail": stage.detail,
        "error": plain_reason(stage.error) if stage.error else "",
        "progress": stage.progress,
    }


def _why_not(page):
    """Por qué no se puede pedir la evaluación (vacío si se puede)."""
    if page.can_request:
        return ""
    if page.pending_job is not None:
        return "Ya hay una evaluación en espera o en curso."
    if not page.offers:
        return "Todavía no hay ofertas cargadas."
    if len(page.without_documents) == len(page.offers):
        return "Ninguna oferta tiene documentos cargados."
    return "Falta una matriz de requisitos validada."


def _externals(page):
    """Los requisitos que se cumplen con información externa, con su punto del pliego, y por
    oferta qué falta de la hoja de compliance (T-228). Se ven desde antes de evaluar."""
    found = external.requirements_of_page(page)
    if not found or not page.offers:
        return {"externals": [], "sheet_gaps": [], "can_upload_sheet": False}
    point_map = points.points_of_page(page)
    return {
        "externals": [{"requirement": e.requirement, "number": e.number,
                       "checks": ", ".join(e.checks), "points": point_map.get(e.requirement.pk, [])}
                      for e in found],
        "sheet_gaps": external.gaps_of_page(page),
        "can_upload_sheet": page.can_upload_sheet,
    }


def context(user, procedure, request):
    page = memo.matrix_page(user, procedure.pk, channel=Channel.SCREEN)
    evaluated = any(s.evaluated for s in page.statuses)
    base = {
        "pid": procedure.pk, "aviso": acciones.unpack(request.GET.get("aviso")),
        "types": TYPE_OPTIONS, "shows": SHOW_OPTIONS, "offers": page.offers,
        "progress": _progress(user, procedure), "can_request": page.can_request,
        "why_not": _why_not(page), "evaluated": evaluated, "version": page.version,
        "newer_version": page.newer_version, "without_documents": page.without_documents,
        "pliego_url": reverse("expedientes:pliego", args=[procedure.pk]),
        "ofertas_url": reverse("expedientes:ofertas", args=[procedure.pk]),
        "is_evaluator": getattr(user, "commission_role", "") == CommissionRole.EVALUATOR,
        "undetermined_legend": UNDETERMINED_LEGEND,
        "groups": [], "shown": 0, "total": 0, "kind": "", "show": "",
        # Las cifras del tablero salen de la misma matriz, una sola vez por pedido (T-327).
        "tablero": figures_of(page) if evaluated else None,
        **_externals(page),
    }
    if not evaluated or not page.requirements:
        return base
    rows = _rows(page, user)
    common = technical_views(rows, procedure.pk, points.quotes_of_page(page))
    chosen, kind, show = _select(rows, request.GET)
    # Los números de «Para revisar» y de los propuestos son los de la cuenta única (REQ-225, REQ-226).
    counted = cuenta.of_procedure(user, procedure)
    return {
        **base, "groups": _groups(chosen, common), "shown": len(chosen), "total": len(rows),
        "kind": kind, "show": show, "colspan": 3 + len(page.offers),
        "por_hacer": por_hacer.de(page),
        "para_revisar": counted.para_revisar, "propuestos": counted.propuestos,
        # Los dos probables van aparte de «Para revisar» (REQ-249); la línea de totales los dice solo si hay.
        "prob_cumple": counted.totales[cuenta.PROB_CUMPLE],
        "prob_no_cumple": counted.totales[cuenta.PROB_NO_CUMPLE],
    }


# --- El tablero: cifras y mosaicos (REQ-126, REQ-141; T-327) ---------------------------------------

DETAIL = detail_id(KEY)
MISSING = "Pendiente"
CLASS_LABELS = {RequirementClass.FORMAL: "Formales", RequirementClass.ECONOMICO: "Económicos",
                RequirementClass.TECNICO: "Técnicos"}


@dataclass(frozen=True)
class OfferFigures:
    """Cuántos requisitos de la oferta están en cada estado. `ok + no + ne + ei + df + nse + pe + na` es la
    cantidad de requisitos de la matriz; `na` (no aplica) no entra en ningún total. `ne`, `cs`, `fd`, `ei`, `df` y
    `nse` son los seis sin determinar (REQ-198): no hay una suma con un nombre propio."""

    number: int
    ok: int = 0
    no: int = 0
    ne: int = 0
    cs: int = 0
    fd: int = 0
    pc: int = 0
    pn: int = 0
    ei: int = 0
    df: int = 0
    nse: int = 0
    pe: int = 0
    na: int = 0

    @property
    def label(self):
        return f"Of. {self.number}"


@dataclass(frozen=True)
class Figures:
    """Las cifras del tablero de la propuesta. Solo de las celdas guardadas (P3): las ofertas con
    evaluación, su cuenta por estado y el cumplimiento por clase de requisito."""

    offers: tuple  # OfferFigures de las ofertas con evaluación, en el orden de la matriz
    unevaluated: tuple  # números de las ofertas sin evaluación
    total_offers: int
    requirements: int
    version: int
    heat: tuple  # (clase, (cumplen, total) o None por cada oferta evaluada)

    @property
    def no(self):
        return sum(o.no for o in self.offers)

    def sin_determinar(self, clave):
        """Cuántos puntos de una de las causas de `por_hacer.SIN_DETERMINAR` (REQ-198)."""
        return sum(getattr(o, clave) for o in self.offers)

    @property
    def na(self):
        return sum(o.na for o in self.offers)


def _bucket(cell, quoted, evidence):
    """En qué estado cuenta una celda (ver `por_hacer.bucket`)."""
    return por_hacer.bucket(cell, quoted, evidence)


# Nombre público: lo usan otros módulos (T-359).
bucket = _bucket


def _offer_figures(number, counts):
    """La cuenta de una oferta desde `por_hacer` (la misma de todas las pantallas, REQ-189): lo que
    no tiene resultado vigente, o espera el informe técnico, es pendiente."""
    return OfferFigures(
        number=number, ok=counts[por_hacer.OK], no=counts[por_hacer.NO], ne=counts[por_hacer.NE],
        cs=counts[por_hacer.CS], fd=counts[por_hacer.FD],
        pc=counts[por_hacer.PC], pn=counts[por_hacer.PN], ei=counts[por_hacer.EI], df=counts[por_hacer.DF], nse=counts[por_hacer.NSE],
        pe=counts[por_hacer.PE] + counts[por_hacer.ESP], na=counts[por_hacer.NA])


def figures_of(page):
    """Las cifras del tablero desde la matriz del pedido, o `None` si no hay evaluación (o no hay
    requisitos): entonces cada mosaico dice «Pendiente» y no muestra valor (REQ-141). Las cuentas
    por oferta son las de `por_hacer`; el cumplimiento por tipo, de los mismos resultados."""
    evaluated = [s for s in page.statuses if s.evaluated]
    if not evaluated or not page.requirements:
        return None
    found = por_hacer.de(page)
    heat = []
    for category in TYPE_ORDER:
        mine = [r for r in page.requirements if r.category == category]
        if not mine:
            continue
        row = []
        for status in evaluated:
            buckets = [found.estado((status.offer.pk, r.pk)) for r in mine]
            applicable = [b for b in buckets if b != por_hacer.NA]
            row.append((applicable.count(por_hacer.OK), len(applicable)) if applicable else None)
        heat.append((category, tuple(row)))
    return Figures(
        offers=tuple(_offer_figures(s.offer.number, found.por_oferta[s.offer.number])
                     for s in evaluated),
        unevaluated=tuple(s.offer.number for s in page.statuses if not s.evaluated),
        total_offers=len(page.offers), requirements=len(page.requirements),
        version=page.version.number if page.version else 0, heat=tuple(heat))


def _plural(n, one, many):
    return f"{n} {one if n == 1 else many}"


# Los mosaicos de los tres sin determinar (REQ-198): clave, resultado y línea de apoyo.
UNDETERMINED_TILES = (
    # (clave del mosaico, resultado, «Puntos» + calificativo, qué son, cierre). T-421 (REQ-222): las
    # descripciones del responsable, una por causa; «Puntos {en N ofertas evaluadas} …» las completa.
    ("noencontrado", por_hacer.NE, "", "en que lo leído no alcanza para decidir; cada uno dice su motivo",
     "los resuelve la Comisión"),
    ("faltasaberaplica", por_hacer.CS, " condicionales", "en que no se pudo saber si la condición del "
     "pliego se da", "los resuelve la Comisión"),
    ("documentoexigido", por_hacer.FD, "", "en que falta un documento que el pliego exige presentar",
     ""),
    # T-440 (REQ-224): los que la primera lectura concluyó y la revisión no pudo corroborar entero.
    ("probablementecumple", por_hacer.PC, "", "en que la lectura concluyó que cumple y la revisión no pudo "
     "corroborarlo entero; cada uno dice qué falta verificar", "los resuelve la Comisión"),
    ("probablementenocumple", por_hacer.PN, "", "en que la lectura concluyó que no cumple y la revisión no "
     "pudo corroborarlo entero; cada uno dice qué falta verificar", "los resuelve la Comisión"),
    ("evidenciainsuficiente", por_hacer.EI, "", "en que el texto encontrado no alcanza para afirmar "
     "que cumple ni que no cumple", "los resuelve la Comisión"),
    ("documentofalta", por_hacer.DF, "", "que no se verifican leyendo la oferta: falta cargar la hoja "
     "de compliance", "los resuelve la Comisión"),
    ("nosepudoevaluar", por_hacer.NSE, "", "que el sistema no llegó a evaluar",
     "se pueden volver a evaluar desde el Cuadro de cumplimiento"),
)


def tiles(user, procedure, ctx):
    """Resultado por oferta, No cumple, los tres sin determinar (REQ-198) y Cumplimiento por tipo;
    todos abren el detalle de la propuesta (con su fundamento y su cita). Sin evaluación cada uno dice
    «Pendiente» y no dibuja cifra ni gráfico. Reusa las cifras que calculó `context()`; solo si no
    vienen (otro llamador) las arma de la matriz."""
    if ctx is not None and "tablero" in ctx:
        fig = ctx["tablero"]
    else:
        fig = figures_of(memo.matrix_page(user, procedure.pk, channel=Channel.SCREEN))
    if fig is None:
        return [Tile(key=key, title=title, detail=DETAIL, width=width, missing=MISSING)
                for key, title, width in (
                    ("resultado", "Resultado por oferta", 2), ("nocumple", "No cumple", 1),
                    *((key, por_hacer.RESULTADOS[clave], 1)
                      for key, clave, *_ in UNDETERMINED_TILES),
                    ("tipo", "Cuadro de cumplimiento (resumen por tipo)", 2))]  # sin tono: sin dato
    evaluated = len(fig.offers)
    sub = ("Puntos que cumple cada una, según el resultado vigente. «Sin resultado»: "
           "los puntos para revisar que no tienen resultado vigente y los que esperan el informe técnico (un documento).")
    if fig.unevaluated:
        word = "oferta" if len(fig.unevaluated) == 1 else "ofertas"
        sub += f" Sin evaluar: {word} {', '.join(str(n) for n in fig.unevaluated)}."
    if fig.na:
        sub += (f" {fig.na} no aplica y no se cuenta." if fig.na == 1
                else f" {fig.na} no aplican y no se cuentan.")
    scope = f"en {_plural(evaluated, 'oferta evaluada', 'ofertas evaluadas')}"
    donuts = charts.Donuts(
        uid="s4-resultado", title="Resultado por oferta",
        items=[charts.DonutItem(o.label, ok=o.ok, no=o.no, ne=o.ne, cs=o.cs, fd=o.fd, pc=o.pc, pn=o.pn, ei=o.ei, df=o.df, nse=o.nse,
                                pe=o.pe)
               for o in fig.offers])
    heat = charts.Heat(
        uid="s4-tipo", title="Cuadro de cumplimiento (resumen por tipo)",
        columns=[o.label for o in fig.offers],
        rows=[charts.HeatRow(CLASS_LABELS[category], [
            None if cell is None else charts.HeatCell(cell[0], cell[1]) for cell in cells])
            for category, cells in fig.heat])
    unit = ("de 1 oferta evaluada" if fig.total_offers == 1
            else f"de {fig.total_offers} ofertas evaluadas")
    return [
        Tile(key="resultado", title="Resultado por oferta", detail=DETAIL, width=2,
             big=evaluated, unit=unit, sub=sub, chart=donuts, missing=MISSING),
        Tile(key="nocumple", title="No cumple", detail=DETAIL, big=fig.no,
             unit=points_word(fig.no),
             sub=f"Puntos que no cumplen {scope}", missing=MISSING),
        *(Tile(key=key, title=por_hacer.RESULTADOS[clave], detail=DETAIL,
               accent=por_hacer.TONOS[clave],
               big=fig.sin_determinar(clave), unit=points_word(fig.sin_determinar(clave)),
               sub=f"Puntos{qualifier} {scope} {sub_text}" + (f"; {tail}" if tail else ""),
               missing=MISSING)
          for key, clave, qualifier, sub_text, tail in UNDETERMINED_TILES),
        Tile(key="tipo", title="Cuadro de cumplimiento (resumen por tipo)", detail=DETAIL, width=2,
             big=fig.requirements, unit=requirements_word(fig.requirements),
             sub=f"Cumplen / total, por tipo y oferta · matriz versión {fig.version}",
             chart=heat, missing=MISSING),
    ]


def requirements_word(count):
    """«requisito» con la cifra 1 y «requisitos» con cualquier otra."""
    return "requisito" if count == 1 else "requisitos"


def points_word(count):
    """«punto» con la cifra 1 y «puntos» con cualquier otra (REQ-187)."""
    return por_hacer.PUNTO if count == 1 else por_hacer.PUNTOS


def opens(request):
    """Los filtros de la tabla de la propuesta (`?ver=`, `?tipo=`) abren su detalle. Un valor
    desconocido se ignora, igual que en la tabla (`_select`)."""
    show, kind = request.GET.get("ver", ""), request.GET.get("tipo", "")
    if (show and show in dict(SHOW_OPTIONS)) or (kind and kind in dict(TYPE_OPTIONS)):
        return DETAIL
    return None


# --- Detalle de un par, dentro de la pestaña ------------------------------------------------------


# La cita larga se pliega con el criterio de un punto del pliego: la definición es de `opinion.py`.
fold_quote = opinion.fold_quote


def par_context(request, procedure, offer_id, requirement_id, *, desde="par", filtro=None):
    """Lo que `journey/_par.html` necesita para dibujar el par oferta × requisito: lo usan la
    página del par (`desde="par"`) y el panel del cuadro de cumplimiento (`desde="cuadro"`, T-351,
    REQ-154). `filtro` es el del cuadro y solo vale si es uno conocido. Levanta `Http404` si el
    requisito no se evaluó para esa oferta o la oferta no es del procedimiento."""
    try:
        page = evaluate.pair_page(request.user, offer_id, requirement_id,
                                  channel=Channel.SCREEN)
        stages = review.history(request.user, offer_id, requirement_id,
                                channel=Channel.SCREEN)
    except Result.DoesNotExist:
        raise Http404("Ese requisito todavía no se evaluó para esa oferta.")
    if page.offer.procedure_id != procedure.pk:
        raise Http404("Esa oferta no es de este procedimiento.")
    pair_review = review.pair_review(request.user, page)
    matrix = matrix_service.matrix_page(request.user, procedure.pk, channel=Channel.SCREEN)
    key = (page.offer.pk, page.requirement.pk)
    technical = key in _technical_cells(matrix)
    waiting = key in por_hacer.waiting_cells(matrix)
    _label_stages(stages)
    requirement_points = points.points_of([page.requirement])[page.requirement.pk]
    cited = page.requirement_citations
    sentences = points.sentences_of_points(requirement_points)
    fallback = _excerpt(cited[0].text) if cited else "Sin cita"
    # La opinión del sistema (feature 026, T-380): resultado, por qué, con qué evidencia y qué le
    # pregunta a la Comisión, de la misma definición que las demás pantallas.
    found = opinion.build([page.result], sentences={page.requirement.pk: sentences},
                          fallbacks={page.requirement.pk: _excerpt(cited[0].text) if cited else ""},
                          conditions=condition_views,
                          estados=por_hacer.de(matrix).estados_de_resultados,
                          sin_inclinar=por_hacer.de(matrix).sin_inclinar)
    view = found[page.result.pk]
    quoted = bool(view.quotes)
    if page.question:
        title, note = s4_preguntas.split_question(page.question.text)
        view.questions = [opinion.QuestionView(
            anchor="par-pregunta", title=view.say(title), note=view.say(note),
            link=f"{_tab(procedure)}#preg-{page.question.pk}", link_text="Responder en Por hacer")]
    offer_quotes = [opinion.Quote(c, *opinion.fold_quote(c.text))
                    for c in page.offer_citations]
    return {
        "page": page, "stages": stages,
        # El requisito entero (T-379, REQ-192): su oración del pliego con el punto; sin punto
        # guardado, la cita o «Sin cita».
        "sentences": points.limit(sentences), "requirement_fallback": fallback,
        "opinion": view, "offer_quotes": offer_quotes,
        "review": pair_review, "technical": technical, "waiting": waiting and technical,
        "outcome_options": opinion.options(pair_review.outcomes, page.result, quoted,
                                           evidence=view.evidence),
        "vigente": _vigente(pair_review, page.result, quoted, view.evidence),
        "can_decide": pair_review.can_decide and not technical,
        "aviso": acciones.unpack(request.GET.get("aviso")), "pid": procedure.pk,
        "tab_url": _tab(procedure), "built": when(page.run.built_at),
        "decided": (decision_line(pair_review.decision, page.result, quoted, evidence=view.evidence)
                    if pair_review.decision else ""),
        "state_text": STATE_TEXT.get(pair_review.state, pair_review.state),
        "points": requirement_points,
        "external_line": external_stages.line([page.run]),
        "desde": "cuadro" if desde == "cuadro" else "par",
        "filtro": filtro if filtro in acciones.FILTROS_CUADRO else None,
        "reevaluar": reevaluar.for_point(matrix, request.user, procedure, page.offer.pk,
                                         page.requirement.pk),
    }


def _vigente(pair_review, result, quoted, evidence):
    """Si la Comisión ya cambió lo que propuso el sistema, el resultado que rige, con el mismo nombre
    que la celda del Cuadro (REQ-197): «Sin resultado» si rechazó la propuesta; el resultado
    corregido si la corrigió. Vacío si rige lo propuesto."""
    decision = pair_review.decision
    if pair_review.state == matrix_service.REJECTED:
        return (f"Resultado vigente: {opinion.WITHOUT}. La Comisión rechazó la propuesta; queda sin "
                "resultado hasta que se evalúe de nuevo.")
    if pair_review.state == matrix_service.CORRECTED and decision and decision.outcome_after:
        name = opinion.outcome_name(decision.outcome_after, result, quoted, evidence=evidence)
        return f"Resultado vigente: {name} (la Comisión corrigió la propuesta)."
    return ""


def _label_stages(stages):
    """El historial del punto: cada propuesta con el nombre y la frase de la opinión (sin nombres
    internos) y cada decisión en una línea. Una consulta para saber cuáles tenían cita (también da
    el nombre de un sin determinar, REQ-198)."""
    quoted = basis.offer_quoted(s.result.pk for s in stages)
    evidence = inclination.of_results([s.result for s in stages])  # una consulta, la misma función
    for stage in stages:
        cited = stage.result.pk in quoted
        found = evidence[stage.result.pk]
        stage.lines = [decision_line(d, stage.result, cited, evidence=found) for d in stage.decisions]
        phrase = opinion.phrase_of(stage.result, quoted=cited)
        stage.label = (opinion.name_of(stage.result, cited, evidence=found)
                       + (f" — {phrase}" if phrase else ""))


@require_GET
def pair(request, procedure_id, offer_id, requirement_id):
    """El par abierto dentro de la pestaña: lo que exige el pliego, lo que presentó la oferta, la
    propuesta, la decisión y todo el recorrido (propuestas y decisiones, con quién y cuándo)."""
    from evaluon.journey.views import portada

    overview = portada.overview_of(request, procedure_id)
    procedure = overview.procedure
    panel = par_context(request, procedure, offer_id, requirement_id)
    context = portada.shell(request, overview, active=SECTION)
    context.update(panel)
    context["section"] = overview.get(SECTION)
    return render(request, "journey/temas/s4_propuesta_par.html", context)


urlpatterns = [
    *acciones.urlpatterns,
    path("evaluacion/par/<int:offer_id>/<int:requirement_id>/", pair, name="s4_par"),
]
