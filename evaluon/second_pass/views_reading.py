"""La pantalla «Segunda lectura de los «Cumple»» de Evaluación y dictamen (REQ-240, REQ-241, REQ-242,
REQ-244; plan 033, pieza F; ADR-0107, ADR-0108; T-484).

Es un mosaico del tablero de la sección que despliega su detalle (sin JavaScript, ADR-0076), con el mismo
nivel y estilo que «Segunda lectura» (`views_authorize.py`, feature 030). **Esta pantalla nunca llama al
proveedor ni arma pedidos de envío**: solo lee (`reading_plan.build`, que no escribe nada) y, por
`reading_run.authorize_and_enqueue` y `reading_run.retry`, deja el pedido en la cola; el que envía es el
servicio con salida.

Todo texto sale de las frases que aprobó el responsable (`tasks.md` de la 033, «Frases de pantalla
aprobadas»); lo que va entre corchetes allí se completa acá con datos de la lista, del libro de gasto o de
la configuración (el modelo y los montos no van fijos). La lista que se muestra no lleva texto de ningún
documento: solo el requisito del pliego, el nombre del archivo como sale, su clase y las páginas citadas.

Quién puede qué (P3, P4): solo un evaluador de la Comisión ve la lista y los botones y puede usarlos; el
operador y el rol de lectura ven la cuenta y que la autoriza un evaluador. Las rutas vuelven a comprobar el
rol del lado del servidor (`require_commission_role`: otro rol recibe 403 y queda el hecho `rejected`).
Con la función apagada el mosaico no se dibuja y las rutas responden 404.

«Autorizar el envío» manda la huella de la lista que se mostró; si cambió, el servicio lo rechaza y la
pantalla vuelve con la lista nueva. Mientras haya una autorización sin guardar no se ofrece autorizar otra:
se muestra su estado (en cola, en curso, fallida con su motivo y «Reintentar»), y terminada, sus cifras.
"""

from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal
from urllib.parse import urlencode

from django.http import Http404, JsonResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from evaluon.accounts.models import CommissionRole
from evaluon.accounts.permissions import require_commission_role
from evaluon.assessment import models as am
from evaluon.audit.models import Channel
from evaluon.journey import memo
from evaluon.journey import points as journey_points
from evaluon.journey.tablero.tiles import Detail, Tile, detail_id
from evaluon.second_pass import reading_authorize, reading_gate, reading_plan, reading_run
from evaluon.second_pass.models import Authorization, DocumentClass, Stage
from evaluon.second_pass.views_authorize import model_name, usd
from evaluon.tenders import jobs
from evaluon.tenders.models import Job, JobKind, JobStatus, Procedure, Requirement

CHANNEL = Channel.SCREEN
KEY = "segunda_lectura_cumple"
TITLE = "Segunda lectura de los «Cumple»"
DETAIL = detail_id(KEY)  # d-segunda-lectura-cumple
TEMPLATE = "second_pass/_detalle_lectura.html"
PARAM_REASON = "slc_motivo"
OPERATION_PREPARE = "evaluon.second_pass.views_reading.prepare"
OPERATION_SEE = "evaluon.second_pass.views_reading.see"
OPERATION_RETRY = "evaluon.second_pass.views_reading.retry"
OPERATION_STATE = "evaluon.second_pass.views_reading.state"
WAIT_MINUTES = 5   # pasado este tiempo en cola, el servicio de envío «no respondió» (frase 11)
UNFINISHED = (JobStatus.QUEUED, JobStatus.RUNNING)

# Los estados de lo que pasó con la autorización (`Status.kind`).
EN_ESPERA, LEYENDO, TERMINO, FALLO = "en_espera", "leyendo", "termino", "fallo"

# --- Las frases aprobadas (tasks.md de la 033, «Frases de pantalla aprobadas») -------------------------------

P1_SIN_PUNTOS = "No hay puntos «Cumple» para una segunda lectura."
P2_SOLO_EVALUADOR = "La segunda lectura la autoriza un evaluador de la Comisión."
P3_CLASIFICANDO = "Estamos revisando de qué trata cada archivo citado. Puede seguir trabajando."
P6_AVISO = ("Sale tal cual: la oración citada de la oferta y la anterior y la siguiente, el nombre de cada "
            "archivo como figura en el sistema y los datos del Portal citados. No se reemplazan nombres, "
            "números de documento ni datos de contacto: si esa oración los trae, salen.")
P8_AUTORIZAR = "Autorizar el envío"
P8_LISTA_CAMBIO = "La lista cambió mientras la miraba. Revísela de nuevo."
P8_NO_SALE = "No puede salir."
P11_SIN_RESPUESTA = ("El servicio de envío no respondió. No salió nada y la evaluación local quedó como "
                     "estaba.")
P12_GUARDADO = ("Las respuestas llegaron pero no se pudieron guardar. No cambió ningún resultado. Puede "
                "reintentar: no se paga de nuevo.")
EN_COLA = "El envío está en espera."  # el plan, «Dónde corre y cómo se pide»

# Por qué un punto no sale (frase 5): la clave de `reading_gate` / `reading_plan` como oración.
NOT_SENT = {
    reading_gate.CLASS_REASONS["identidad"]: "No sale. Cita un documento que parece de identidad.",
    reading_gate.CLASS_REASONS["tributario"]: "No sale. Cita un documento que parece tributario.",
    reading_gate.CLASS_REASONS["previsional"]: "No sale. Cita un documento que parece previsional.",
    reading_gate.CLASS_REASONS["sanciones"]: "No sale. Cita un documento que parece de sanciones.",
    reading_gate.DOUBTFUL: ("No sale. No pudimos decir con seguridad de qué trata el documento que "
                            "cita."),
    reading_gate.UNCLASSIFIED: ("No sale. Todavía no se revisó de qué trata el documento que cita."),
    reading_gate.COMPLIANCE_DOCUMENT: "No sale. Cita la hoja de compliance: nunca sale.",
    reading_gate.DECIDED_BY_COMMISSION: "No sale. La Comisión ya decidió este punto.",
    reading_gate.ALREADY_READ: "No sale. Ya tuvo segunda lectura.",
    reading_plan.NOT_PERMITTED: "No sale. Cita un documento de un tipo que no se envía.",
}

# El motivo con que terminó mal un pedido (`reading_run.FAILURES`) como oración: el guardado (frase 12), el
# envío sin respuesta (frase 11) y, para los que se rechazan antes de enviar nada, la mitad de la frase 11 que
# es cierta en ellos.
FAILED = {
    reading_run.FALLO_EL_GUARDADO: P12_GUARDADO,
    reading_run.FALLO_EL_ENVIO: P11_SIN_RESPUESTA,
    reading_run.INTERRUMPIDO: P11_SIN_RESPUESTA,
    reading_run.ERROR_INESPERADO: P11_SIN_RESPUESTA,
}
P_SIN_PUNTOS = "No hay puntos para enviar."
P_CONFIGURAR = "No puede salir: falta configurar el servicio de envío. Avise a quien administra el sistema."
FAILED_BEFORE_SENDING = "No salió nada y la evaluación local quedó como estaba."


def num(value):
    """Un entero en formato local: el punto separa los miles."""
    return f"{int(value):,}".replace(",", ".")


def plural(n, one, many):
    return f"{num(n)} {one if n == 1 else many}"


# --- Lo que la pantalla lee ----------------------------------------------------------------------


def section_url(procedure):
    return reverse("expedientes:evaluacion", args=[procedure.pk])


def detail_url(procedure, reason=""):
    query = f"?{urlencode([(PARAM_REASON, reason)])}" if reason else ""
    return section_url(procedure) + query + f"#{DETAIL}"


@dataclass
class Row:
    """Un punto que saldría, con uno de sus documentos."""

    requirement: str
    label: str
    text: str
    title: str
    file: str
    kind: str
    pages: str


@dataclass
class Blocked:
    """Los puntos de una oferta que no salen por un mismo motivo."""

    sentence: str
    points: list   # [(requisito, rótulo, texto, archivos)]


@dataclass
class OfferBox:
    number: int
    bidder: str
    summary: str
    rows: list
    blocked: list


# Los pasos del envío en fila (T-503, REQ-242): el actual va resaltado.
PASO_COLA, PASO_LEYENDO, PASO_GUARDANDO, PASO_TERMINO = "cola", "leyendo", "guardando", "termino"
PASOS = (PASO_COLA, PASO_LEYENDO, PASO_GUARDANDO, PASO_TERMINO)
PASO_ROTULOS = {PASO_COLA: "En cola", PASO_LEYENDO: "Leyendo los puntos",
                PASO_GUARDANDO: "Guardando el resultado", PASO_TERMINO: "Terminó"}
IN_FLIGHT = (EN_ESPERA, LEYENDO)


def steps_of(step, current=0, total=0):
    """`[(clave, rótulo, estado)]` con estado «hecho», «actual» o «pendiente»; el de lectura lleva el punto
    de la cuenta cuando ya empezó."""
    at = PASOS.index(step)
    out = []
    for index, key in enumerate(PASOS):
        label = PASO_ROTULOS[key]
        if key == PASO_LEYENDO and current and total:
            label = f"{label} ({num(current)} de {num(total)})"
        out.append((key, label, "hecho" if index < at else "actual" if index == at else "pendiente"))
    return out


def elapsed_text(seconds):
    """«Hace 12 s» o «Hace 3 min»."""
    return f"Hace {seconds} s" if seconds < 60 else f"Hace {seconds // 60} min"


def _seconds_since(job):
    return max(0, int((timezone.now() - job.requested_at).total_seconds())) if job is not None else 0


@dataclass
class Status:
    kind: str
    headline: str
    rest: str = ""
    percent: int = 0
    progress_label: str = ""
    can_retry: bool = False
    step: str = ""
    steps: list = field(default_factory=list)
    seconds: int = 0

    @property
    def in_flight(self):
        return self.kind in IN_FLIGHT

    @property
    def elapsed(self):
        return elapsed_text(self.seconds) if self.in_flight else ""

    def as_json(self):
        """Lo que lee la pantalla para actualizarse: sin texto de documentos ni nombres."""
        return {"kind": self.kind, "headline": self.headline, "percent": self.percent,
                "progress_label": self.progress_label, "step": self.step,
                "steps": [{"key": k, "label": label, "state": state} for k, label, state in self.steps],
                "seconds": self.seconds, "elapsed": self.elapsed, "can_retry": self.can_retry}


@dataclass
class Screen:
    procedure: object
    evaluator: bool
    points: int
    lead: str
    only_evaluator: str = ""
    classifying: bool = False
    percent: int = 0
    progress_label: str = ""
    status: object = None
    alerts: list = field(default_factory=list)
    offers: list = field(default_factory=list)
    rule_line: str = ""
    show_list: bool = False
    notice: str = ""
    destination: str = ""
    cost: str = ""
    cost_rest: str = ""
    can_authorize: bool = False
    sha: str = ""
    # Las rutas.
    refresh_url: str = ""
    update_url: str = ""
    state_url: str = ""
    can_prepare: bool = False
    authorize_url: str = ""
    retry_url: str = ""
    # El mosaico.
    sub: str = ""


def listing_of(procedure):
    """La lista de lo que saldría, una vez por pedido."""
    return memo.once(("segunda-lectura-cumple", procedure.pk), lambda: reading_plan.build(procedure))


def _percent(done, total):
    """El avance en pasos de 5 (la hoja de estilos tiene una clase por paso: sin estilos en línea)."""
    return max(0, min(100, int(done * 100 / total) // 5 * 5)) if total else 0


def _authorization_of(procedure):
    """La autorización que cuenta para la pantalla: la que está sin guardar o, si no, la última guardada."""
    pending = reading_run.unsaved_authorization(procedure)
    if pending is not None:
        return pending
    return (Authorization.objects.filter(procedure=procedure, stage=Stage.VERIFICADOR)
            .order_by("-pk").first())


def _points_of(authorization):
    plan = authorization.plan if isinstance(authorization.plan, dict) else {}
    return sum(len(entry.get("puntos", [])) for entry in plan.get("ofertas", []) or [])


def status_of(procedure):
    """`Status` de la autorización de la pantalla, o `None` si todavía no se autorizó nada."""
    authorization = _authorization_of(procedure)
    if authorization is None:
        return None
    state = reading_run.status_of(authorization)
    if state.status == reading_run.EN_COLA:
        waited = timezone.now() - state.job.requested_at
        seconds = _seconds_since(state.job)
        steps = steps_of(PASO_COLA)
        if waited > timedelta(minutes=WAIT_MINUTES):
            return Status(EN_ESPERA, P11_SIN_RESPUESTA, step=PASO_COLA, steps=steps, seconds=seconds)
        return Status(EN_ESPERA, EN_COLA, step=PASO_COLA, steps=steps, seconds=seconds)
    if state.status == reading_run.EN_CURSO:
        total = _points_of(authorization)
        progress = state.job.progress if isinstance(state.job.progress, dict) else {}
        done = progress.get("done") if isinstance(progress.get("done"), int) else 0
        current = min(done + 1, total) if total else 0
        saving = bool(total) and done >= total   # todo leído: lo que sigue es guardar
        step = PASO_GUARDANDO if saving else PASO_LEYENDO
        headline = ("Guardando el resultado. La evaluación local no cambia hasta que termine." if saving
                    else f"Leyendo el punto {num(current)} de {num(total)}. La evaluación local no cambia "
                         "hasta que termine.")
        return Status(
            LEYENDO, headline, percent=_percent(done, total),
            progress_label=f"{num(done)} de {num(total)} puntos leídos", step=step,
            steps=steps_of(step, current, total), seconds=_seconds_since(state.job))
    if state.status == reading_run.TERMINADA:
        return Status(TERMINO, finished_text(state.counts or {}))
    if state.status == reading_run.FALLIDA:
        text = FAILED.get(state.reason, FAILED_BEFORE_SENDING)
        if state.reason in CUT_REASONS:
            text = cut_text(state.reason, text, reading_run.external_requests(authorization),
                            _points_of(authorization))
        return Status(FALLO, text, can_retry=state.can_retry)
    return Status(FALLO, FAILED_BEFORE_SENDING, can_retry=state.can_retry)   # sin pedido


CUT_REASONS = (reading_run.FALLO_EL_ENVIO, reading_run.INTERRUMPIDO, reading_run.ERROR_INESPERADO,
               reading_run.FALLO_EL_GUARDADO)


def cut_text(reason, default, sent, total):
    """Lo que dice un envío que falló cuando ya salió algo: cuántos puntos salieron de cuántos. Si no salió
    ninguno, la frase de siempre; si falló el guardado con todo enviado, la frase 12."""
    if not sent or (reason == reading_run.FALLO_EL_GUARDADO and sent >= total):
        return default
    out = (f"{'Salió' if sent == 1 else 'Salieron'} {num(sent)} de {num(total)} puntos")
    return (f"El envío se cortó. {out} y no se guardó ningún resultado. Al reintentar no se vuelve a pagar "
            "lo que ya salió.")


def finished_text(counts):
    """La frase 10 con las cifras guardadas al cerrar la segunda lectura."""
    confirmed = int(counts.get("confirmados") or 0)
    not_confirmed = int(counts.get("no_confirmados") or 0)
    without = int(counts.get("sin_respuesta") or 0)
    cost = Decimal(str(counts.get("costo_usd") or 0))
    parts = ["La segunda lectura terminó.", f"Confirmó {plural(confirmed, 'punto', 'puntos')}."]
    if not_confirmed:
        parts.append(
            f"No confirmó {num(not_confirmed)}: "
            f"{'pasó' if not_confirmed == 1 else 'pasaron'} a «Probablemente cumple», con lo "
            "que dijo que falta.")
    parts.append(f"Costo: {usd(cost)}.")
    changed = int(counts.get("cambiados_mientras_tanto") or 0)
    if changed:
        parts.append(
            f"{plural(changed, 'punto cambió', 'puntos cambiaron')} mientras se hacía la segunda lectura "
            f"y {'quedó como estaba' if changed == 1 else 'quedaron como estaban'}.")
    if without:
        parts.append(
            f"{plural(without, 'punto quedó', 'puntos quedaron')} sin respuesta; "
            f"{'se puede pedir' if without == 1 else 'se pueden pedir'} de nuevo con otra autorización.")
    return " ".join(parts)


def _classify_job(procedure):
    return (Job.objects.filter(kind=JobKind.CLASSIFY_DOCUMENTS, procedure=procedure, status__in=UNFINISHED)
            .order_by("requested_at", "id").first())


def _classify_progress(job):
    """`(porcentaje, rótulo)` de la revisión de archivos en curso."""
    progress = job.progress if isinstance(job.progress, dict) else {}
    done, total = progress.get("done"), progress.get("total")
    if isinstance(done, int) and isinstance(total, int) and total > 0:
        scope = str(progress.get("scope") or "")
        return _percent(done, total), ((f"{scope} · " if scope else "")
                                       + f"{num(done)} de {num(total)} archivos revisados")
    return 0, "Todavía no se revisó ningún archivo."


def lead_of(points):
    if points == 0:
        return P1_SIN_PUNTOS
    return (f"Hay {plural(points, 'punto', 'puntos')} «Cumple» que una segunda lectura externa puede "
            "confirmar. Un modelo externo lee la cita de cada uno.")


def sub_of(points, status):
    """La frase de estado del mosaico: una sola oración."""
    if status is not None and status.kind != TERMINO:
        return status.headline.split(". ")[0].rstrip(".") + "."
    if status is not None:
        return "La segunda lectura terminó."
    if points == 0:
        return P1_SIN_PUNTOS
    return "Un modelo externo lee la cita de cada uno."


def tile(user, procedure):
    """El mosaico del tablero, o `None` con la función apagada."""
    if not reading_authorize.enabled():
        return None
    points = listing_of(procedure).points
    return Tile(key=KEY, title=TITLE, detail=DETAIL, big=points,
                unit="punto" if points == 1 else "puntos", sub=sub_of(points, status_of(procedure)))


def details(user, procedure):
    if not reading_authorize.enabled():
        return []
    return [Detail(DETAIL, TITLE, TEMPLATE)]


def _classes(entries):
    ids = [item["clase"] for entry in entries for item in entry["salen"]]
    return {row.pk: row.get_kind_display() for row in DocumentClass.objects.filter(pk__in=ids)}


def _pages(point_results):
    """`{(resultado, documento): "pág. 3" o "págs. 3 y 5"}` de las citas guardadas."""
    found = {}
    for citation in am.Citation.objects.filter(result_id__in=point_results, document__isnull=False):
        if citation.page:
            found.setdefault((citation.result_id, citation.document_id), set()).add(citation.page)
    out = {}
    for key, pages in found.items():
        ordered = sorted(pages)
        out[key] = ("pág. " + str(ordered[0]) if len(ordered) == 1
                    else "págs. " + ", ".join(str(p) for p in ordered[:-1]) + " y " + str(ordered[-1]))
    return out


def _requirement_texts(requirement_ids):
    """`{id: (número, rótulo, texto)}` del requisito tal como lo dice el pliego (texto público)."""
    found = Requirement.objects.in_bulk(requirement_ids)
    sentences = journey_points.sentences_of(list(found.values()))
    out = {}
    for pk, requirement in found.items():
        shown = journey_points.limit(sentences.get(pk, []))
        label = next((s.label for s in shown if s.label), "")
        out[pk] = (requirement.number, f"punto {label} del pliego" if label else "",
                   " ".join(" ".join(s.text for s in shown).split()))
    return out


def _offers_of(listing):
    from evaluon.offers.models import Document as OfferDocument

    entries = listing.entries
    bidders = {offer.pk: offer.bidder for offer in listing.procedure.offers.all()}
    requirements = _requirement_texts({p["requisito"] for e in entries
                                       for p in (*e["puntos"], *e["puntos_no_enviados"])})
    classes = _classes(entries)
    pages = _pages({p["resultado"] for e in entries for p in e["puntos"]})
    names = {d.pk: d.file_name for d in OfferDocument.objects.filter(
        pk__in={d for e in entries for p in e["puntos_no_enviados"] for d in p["documentos"]})}
    boxes = []
    for entry in entries:
        out = {item["documento"]: item for item in entry["salen"]}
        rows = []
        for point in entry["puntos"]:
            number, label, text = requirements[point["requisito"]]
            for document_id in point["documentos"]:
                item = out.get(document_id)
                if item is None:
                    continue
                rows.append(Row(
                    requirement=f"Requisito {num(number)}", label=label, text=text,
                    title=item["titulo"], file=item["archivo"], kind=classes.get(item["clase"], ""),
                    pages=pages.get((point["resultado"], document_id), "")))
        grouped = {}
        for point in entry["puntos_no_enviados"]:
            number, label, text = requirements[point["requisito"]]
            files = ", ".join(sorted({names[d] for d in point["documentos"] if d in names}))
            grouped.setdefault(NOT_SENT.get(point["motivo"], NOT_SENT[reading_plan.NOT_PERMITTED]), []).append(
                (f"Requisito {num(number)}", label, text, files))
        sent, kept = len(entry["puntos"]), len(entry["puntos_no_enviados"])
        if not sent and not kept:
            continue
        if sent:
            summary = (f"Oferta {num(entry['numero'])}: "
                       f"{'saldría' if sent == 1 else 'saldrían'} {plural(sent, 'punto', 'puntos')} con "
                       f"{plural(len(entry['salen']), 'archivo', 'archivos')}.")
        else:
            summary = f"Oferta {num(entry['numero'])}: no hay puntos para enviar."
        if kept:
            summary += f" {'No sale' if kept == 1 else 'No salen'} {plural(kept, 'punto', 'puntos')}."
        boxes.append(OfferBox(number=entry["numero"], bidder=bidders.get(entry["oferta"], ""),
                              summary=summary, rows=rows,
                              blocked=[Blocked(sentence, found) for sentence, found in grouped.items()]))
    return boxes


def _rule_line(count):
    if not count:
        return ""
    if count == 1:
        return "1 «Cumple» más se decide por una regla y no tiene una cita para releer."
    return f"{num(count)} «Cumple» más se deciden por una regla y no tienen una cita para releer."


def build_screen(user, procedure, *, reason=""):
    """Lo que dibuja el detalle para `user` (ver el módulo). `reason`: la clave de un rechazo del servicio
    al volver de «Autorizar el envío» o de «Reintentar»."""
    listing = listing_of(procedure)
    evaluator = reading_authorize.can_authorize(user)
    screen = Screen(
        procedure=procedure, evaluator=evaluator, points=listing.points, lead=lead_of(listing.points),
        refresh_url=reverse("second_pass:lectura_ver", args=[procedure.pk]),
        update_url=detail_url(procedure), state_url=reverse("second_pass:lectura_estado", args=[procedure.pk]),
        authorize_url=reverse("second_pass:lectura_autorizar", args=[procedure.pk]),
        retry_url=reverse("second_pass:lectura_reintentar", args=[procedure.pk]))
    if not evaluator:
        screen.only_evaluator = P2_SOLO_EVALUADOR
        return screen
    if listing.points:
        screen.lead += " Solo sale lo que usted autorice acá."
    status = status_of(procedure)
    screen.status = status
    screen.sub = sub_of(listing.points, status)
    in_flight = status is not None and status.kind != TERMINO
    if in_flight:
        screen.lead = ""   # lo que pasa con el envío lo dice su estado
        return screen
    if status is not None and status.kind == TERMINO and not listing.points:
        screen.lead = ""   # va solo la frase de terminada
    screen.show_list = True
    job = _classify_job(procedure)
    if job is not None:
        screen.classifying = True
        screen.percent, screen.progress_label = _classify_progress(job)
    if listing.by_reason.get(reading_gate.UNCLASSIFIED) and job is None:
        screen.refresh_url = reverse("second_pass:lectura_preparar", args=[procedure.pk])
        screen.can_prepare = True
    screen.offers = _offers_of(listing)
    screen.rule_line = _rule_line(listing.rule_count)
    if listing.points:
        screen.notice = P6_AVISO
        destination = listing.destination
        screen.destination = (f"Van a {destination['servicio'].capitalize()} ({destination['servidor']}), "
                              f"con el modelo {model_name(listing.model)}.")
        if listing.priced:
            screen.cost = f"Costo estimado: hasta {usd(listing.estimate_usd)}."
            if listing.cap_usd is not None:
                screen.cost_rest = (f"Ya se gastó {usd(listing.spent_usd)} de los {usd(listing.cap_usd)} "
                                    "de este procedimiento.")
    # Lo que se avisa (cada aviso una vez): la lista que cambió, el rechazo al autorizar y lo que impide autorizar.
    shown = []

    def warn(tone, text):
        if text not in shown:
            shown.append(text)
            screen.alerts.append((tone, text))

    cap_text = (f"Este envío pasaría el tope de {usd(listing.cap_usd)} de este procedimiento. {P8_NO_SALE}"
                if listing.cap_usd is not None else P8_NO_SALE)
    if reason == reading_authorize.LISTA_CAMBIADA:
        warn("nd", P8_LISTA_CAMBIO)
    elif reason == reading_authorize.SIN_PUNTOS:
        warn("nd", P_SIN_PUNTOS)
    elif reason == reading_authorize.TOPE_SUPERADO:
        warn("no", cap_text)
    elif reason in (reading_authorize.SIN_PRECIO, reading_authorize.CONFIGURACION):
        warn("no", P_CONFIGURAR)
    if listing.points:
        if listing.misconfigured or not listing.priced:
            warn("no", P_CONFIGURAR)
        elif listing.exceeds_case_cap:
            warn("no", cap_text)
        elif not listing.can_authorize:
            warn("no", P8_NO_SALE)
    screen.sha = listing.list_sha256
    screen.can_authorize = bool(listing.can_authorize and not screen.classifying)
    return screen


def screen_for_request(request, procedure):
    return build_screen(request.user, procedure, reason=request.GET.get(PARAM_REASON, ""))


# --- Las rutas -----------------------------------------------------------------------------------


def _procedure(procedure_id):
    try:
        return Procedure.objects.get(pk=procedure_id)
    except Procedure.DoesNotExist:
        raise Http404("No hay un procedimiento con ese número.")


def _enabled(view):
    """Apagada la función las rutas no existen, sea cual sea el método."""
    def wrapper(request, procedure_id):
        if not reading_authorize.enabled():
            raise Http404("No existe.")
        return view(request, procedure_id)
    wrapper.__name__ = view.__name__
    wrapper.__module__ = view.__module__
    return wrapper


@_enabled
@require_POST
def prepare(request, procedure_id):
    """«Ver qué saldría» cuando hay archivos sin revisar: pide la clasificación local de los documentos que
    citan los «Cumple» (el pedido `classify_documents` ya sabe cuáles). Solo un evaluador. No envía nada."""
    procedure = _procedure(procedure_id)
    require_commission_role(request.user, CommissionRole.EVALUATOR, operation=OPERATION_PREPARE,
                            channel=CHANNEL)
    listing = listing_of(procedure)
    if listing.by_reason.get(reading_gate.UNCLASSIFIED) and _classify_job(procedure) is None:
        jobs.enqueue(JobKind.CLASSIFY_DOCUMENTS, procedure=procedure, requested_by=request.user,
                     target_id=procedure.pk)
    return redirect(detail_url(procedure))


@_enabled
@require_POST
def see(request, procedure_id):
    """«Ver qué saldría» con todo revisado: recarga la pantalla con la lista de ahora. No guarda nada;
    igual lo hace solo un evaluador (si no, 403 y el rechazo queda registrado)."""
    procedure = _procedure(procedure_id)
    require_commission_role(request.user, CommissionRole.EVALUATOR, operation=OPERATION_SEE,
                            channel=CHANNEL)
    return redirect(detail_url(procedure))


@_enabled
@require_GET
def state_view(request, procedure_id):
    """El estado del envío en curso como JSON, para que la pantalla se actualice sola (T-503, REQ-242). Solo
    lee: no guarda ni manda nada, y no lleva texto de documentos ni nombres de archivos u oferentes. Solo un
    evaluador (otro rol: 403 y queda el hecho `rejected`). Sin autorización: `{"kind": null}`."""
    procedure = _procedure(procedure_id)
    require_commission_role(request.user, CommissionRole.EVALUATOR, operation=OPERATION_STATE,
                            channel=CHANNEL)
    status = status_of(procedure)
    body = status.as_json() if status is not None else {"kind": None}
    body["clasificando"] = None
    if status is None or not status.in_flight:
        job = _classify_job(procedure)
        if job is not None:
            percent, label = _classify_progress(job)
            body["clasificando"] = {"percent": percent, "progress_label": label}
    response = JsonResponse(body)
    response["Cache-Control"] = "no-store"
    return response


@_enabled
@require_POST
def authorize_view(request, procedure_id):
    """«Autorizar el envío»: manda al servicio la huella de la lista que se mostró. Lo que el servicio
    rechaza vuelve a la pantalla con su oración; un segundo envío del mismo formulario no crea nada."""
    procedure = _procedure(procedure_id)
    try:
        reading_run.authorize_and_enqueue(request.user, procedure, request.POST.get("huella", ""),
                                          channel=CHANNEL)
    except reading_authorize.AuthorizationRefused as refused:
        if refused.reason == reading_authorize.FUNCION_APAGADA:
            raise Http404("No existe.")
        return redirect(detail_url(procedure, refused.reason))
    return redirect(detail_url(procedure))


@_enabled
@require_POST
def retry_view(request, procedure_id):
    """«Reintentar»: otro pedido sobre la autorización sin guardar del procedimiento (la que el servidor
    conoce; nada de lo que manda el formulario elige la autorización). No se paga de nuevo lo ya
    respondido."""
    procedure = _procedure(procedure_id)
    require_commission_role(request.user, CommissionRole.EVALUATOR, operation=OPERATION_RETRY,
                            channel=CHANNEL)
    authorization = reading_run.unsaved_authorization(procedure)
    if authorization is None:
        return redirect(detail_url(procedure))
    try:
        reading_run.retry(request.user, authorization, channel=CHANNEL)
    except reading_run.ReadingRefused as refused:
        if refused.reason == reading_run.FUNCION_APAGADA:
            raise Http404("No existe.")
        return redirect(detail_url(procedure, refused.reason))
    return redirect(detail_url(procedure))
