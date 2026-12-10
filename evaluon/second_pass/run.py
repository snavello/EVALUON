"""El manejador del pedido `second_pass`: lee los puntos de una autorización y guarda sus propuestas
(REQ-216, REQ-218, REQ-219, REQ-220; plan 030, «Segunda lectura externa» y «Registro de auditoría»;
ADR-0100, ADR-0102; constitución, P3, P4 y P6; T-428).

Lo atiende el servicio con salida a internet (`segunda_pasada_worker`, T-430), nunca `app` ni `worker`.

**Qué hace.** Por oferta de la lista autorizada, en orden de número de oferta, arma el pedido de cada punto
que todavía no tiene propuesta (`request.build`, que pasa por la puerta con la autorización) y manda los de la
oferta juntos con `ledger.send(..., mode="directo")`: **un envío por oferta**, para que el libro vuelva a
mirar el tope entre una oferta y la siguiente. Guarda una `second_pass_proposal` por punto, con el hecho
`external_request` de su pedido y su costo, y un hecho `second_pass_prop` por oferta con las cuentas. Informa
el avance con `jobs.report`.

**La propuesta nunca cambia el resultado vigente del punto**: no se crea ningún `assessment.Result`.

**Qué pasa ante cada falla** (el punto queda como estaba en todas):

| Qué ocurre | Propuesta | Aviso en `discarded` |
|---|---|---|
| La puerta bloquea el pedido | `bloqueada`, con el hecho `bloqueado` (sin texto) | `bloqueo` con los motivos |
| El libro lo detiene por el tope del procedimiento o del mes, o por el freno de la etapa | `tope`, con el hecho `bloqueado` | `tope` con el motivo (`tope`/`etapa`) y cuál tope |
| El servicio no responde, vence o la respuesta viene cortada o fuera de esquema | `sin_respuesta` | `sin_respuesta` con el motivo |
| La lista de la oferta está mal formada | `bloqueada`, sin pedido | `bloqueo` con `lista_mal_formada` |

**Reanudación.** Una autorización sirve una vez por punto. Si el proceso murió a mitad de un envío, o el
libro avisa que el punto ya se usó (`autorizacion_usada`: un reintento ya servido, no un error), se mira el
registro antes de volver a mandar nada: si el pedido terminó `ok`, la propuesta se arma con la respuesta ya
registrada (sin gastar de nuevo); si terminó con error o vencido, queda `sin_respuesta`; si solo hay el hecho
previo `en_vuelo`, el pedido pudo haber salido: se cuenta como usado, queda `sin_respuesta` con el aviso
`pudo_haber_salido`, se informa en el resumen y **no se reenvía solo**.

**Qué se guarda de más.** Las notas de las subcláusulas (`subclauses.Subclauses.notes`: remisión ambigua, no
encontrada, sin número, tope, y el texto recortado) van a la propuesta como avisos `nota_subclausula`, para que
el punto las informe.
"""

import logging
from decimal import ROUND_CEILING, Decimal

from django.conf import settings
from django.db import DatabaseError, IntegrityError, transaction

from evaluon.ai.external import ledger
from evaluon.assessment import citations as citing
from evaluon.assessment.models import Result
from evaluon.audit import services as audit
from evaluon.audit.models import AuditEvent, Channel, EventType, Outcome
from evaluon.offers.models import Offer
from evaluon.second_pass import answer as answering
from evaluon.second_pass import plan as plan_module
from evaluon.second_pass import request, subclauses
from evaluon.second_pass.models import Authorization, Proposal, ProposalStatus, Stage
from evaluon.tenders import jobs
from evaluon.tenders.models import Requirement

logger = logging.getLogger(__name__)

COST_PLACES = Decimal("0.000001")

# Avisos de `discarded` que no son citas.
LIST_MALFORMED = "lista_mal_formada"
NO_FILES = "sin_archivos"
NOT_SENDABLE = "documento_no_enviable"
MAY_HAVE_GONE_OUT = "pudo_haber_salido"
NOT_SAVED = "no_se_pudo_guardar"
TRUNCATED = "recortada"


def enabled():
    """Si la segunda lectura corre: el uso externo encendido y la etapa `relectura` en `externo`."""
    return bool(settings.EXTERNAL_ENABLED) and settings.EXTERNAL_STAGES.get(request.STAGE) == "externo"


def _cost(detail):
    try:
        value = Decimal(str((detail or {}).get("costo_usd") or 0))
    except ArithmeticError:
        return Decimal(0)
    return value.quantize(COST_PLACES, rounding=ROUND_CEILING)


def _response_text(detail):
    body = (detail or {}).get("respuesta")
    content = body.get("content") if isinstance(body, dict) else None
    if not isinstance(content, list):
        return ""
    return "".join(block.get("text", "") for block in content
                   if isinstance(block, dict) and block.get("type") == "text"
                   and isinstance(block.get("text"), str))


def _note(kind, **data):
    return {"tipo": kind, **data}


def subclause_notes(found):
    """Los avisos de `Proposal.discarded` de las subcláusulas de un requisito (`Subclauses`)."""
    notes = [_note(answering.KIND_NOTE, referencia=item.reference, motivo=item.reason,
                   detalle=item.detail) for item in found.notes]
    notes.extend(_note(answering.KIND_NOTE, referencia=item.label, motivo=TRUNCATED,
                       detalle="el texto de la subcláusula se recortó por largo")
                 for item in found.found if item.truncated)
    return notes


class _Run:
    """Una corrida del pedido: la autorización, la instrucción y las cuentas."""

    def __init__(self, job, authorization):
        self.job = job
        self.authorization = authorization
        self.user = job.requested_by
        self.instruction = request.load_instruction()
        self.finder = citing.PageFinder()
        self.subclauses = {}
        self.done = 0
        self.total = 0
        self.counts = {"propuestas": 0, "por_estado": {}, "por_resultado": {}, "citas_ubicadas": 0,
                       "citas_descartadas": 0, "sin_cita": 0, "costo_usd": Decimal(0),
                       "pudieron_haber_salido": 0}

    # --- Lo que se cuenta y se informa

    def _count(self, proposal, interpreted):
        counts = self.counts
        counts["propuestas"] += 1
        counts["por_estado"][proposal.status] = counts["por_estado"].get(proposal.status, 0) + 1
        if proposal.outcome:
            counts["por_resultado"][proposal.outcome] = (
                counts["por_resultado"].get(proposal.outcome, 0) + 1)
        counts["citas_ubicadas"] += len(proposal.citations)
        counts["citas_descartadas"] += sum(1 for item in proposal.discarded
                                           if item.get("tipo") == answering.KIND_CITATION)
        counts["sin_cita"] += int(bool(interpreted and interpreted.lost_for_no_citation))
        counts["costo_usd"] += proposal.cost_usd

    def _report(self, offer):
        step = (f"Leyendo el punto {min(self.done + 1, self.total)} de {self.total}. "
                "La evaluación local no cambia.")
        jobs.report(self.job, step, self.done, self.total, scope=f"Oferta {offer.number}")

    # --- Los datos del punto

    def subclauses_of(self, requirement):
        if requirement.pk not in self.subclauses:
            self.subclauses[requirement.pk] = subclauses.for_requirement(requirement)
        return self.subclauses[requirement.pk]

    # --- Guardar una propuesta

    def save(self, offer, point, interpreted, *, event=None, extra=()):
        """Guarda la propuesta del punto (una sola por autorización, oferta y requisito) con el hecho de
        su pedido y su costo; devuelve la fila, o `None` si otro proceso ya la guardó."""
        requirement, base = point
        try:
            return self._insert(offer, point, interpreted, event, extra)
        except IntegrityError:
            if Proposal.objects.filter(authorization=self.authorization, offer=offer,
                                       requirement=requirement).exists():
                return None   # otro proceso ya la guardó
            error = "integridad"
        except (DatabaseError, ValueError) as caught:
            error = type(caught).__name__
        # Cualquier error de la base deja ese punto sin respuesta, con su motivo (H-428-1): no tumba el
        # pedido ni los demás puntos, y un reintento no vuelve a fallar con lo mismo.
        logger.warning("No se pudo guardar la propuesta del punto %s de la oferta %s: %s",
                       requirement.pk, offer.pk, error)
        failed = answering.Interpreted(status=ProposalStatus.SIN_RESPUESTA)
        return self._insert(offer, point, failed, event,
                            [_note(answering.KIND_NO_ANSWER, motivo=NOT_SAVED)])

    def _insert(self, offer, point, interpreted, event, extra):
        requirement, base = point
        detail = event.detail if event is not None else {}
        discarded = [*interpreted.discarded, *extra, *subclause_notes(self.subclauses_of(requirement))]
        proposal = Proposal(
            authorization=self.authorization, offer=offer, requirement=requirement,
            base_result_id=base, status=interpreted.status, outcome_model=interpreted.outcome_model,
            outcome=interpreted.outcome, rationale=interpreted.rationale, missing=interpreted.missing,
            citations=interpreted.citations, discarded=discarded,
            request_event=event, cost_usd=_cost(detail),
            model=((detail or {}).get("modelo_respuesta") or "") if event is not None else "")
        with transaction.atomic():
            proposal.save(force_insert=True)
        self._count(proposal, interpreted)
        self.done += 1
        self._report(offer)
        return proposal

    def without_answer(self, offer, point, status, notes, *, event=None):
        return self.save(offer, point, answering.Interpreted(status=status), event=event, extra=notes)

    # --- Lo que ya quedó registrado de un punto (reanudación)

    def registered(self, offer, requirement_id):
        """Los hechos de pedido del punto con esta autorización que pudieron haber salido (no
        `bloqueado`), del más viejo al más nuevo."""
        return list(AuditEvent.objects.filter(
            event_type=EventType.EXTERNAL_REQUEST, detail__autorizacion=self.authorization.pk,
            detail__oferta=offer.pk, detail__requisito=requirement_id)
            .exclude(detail__resultado=ledger.BLOCKED).order_by("pk"))

    def from_registry(self, offer, point, pack):
        """La propuesta de un punto cuyo pedido ya se hizo, con lo que quedó registrado y sin mandar
        nada: la respuesta `ok` si la hay; si no, `sin_respuesta` (error, vencido, o solo el hecho
        previo `en_vuelo`: pudo haber salido y no se reenvía)."""
        requirement, _ = point
        events = self.registered(offer, requirement.pk)
        finished = [e for e in events if e.detail.get("resultado") == ledger.OK]
        documents = pack.documents if pack is not None else {}
        if finished:
            event = finished[-1]
            interpreted = answering.interpret(
                _response_text(event.detail), event.detail.get("stop_reason"), documents,
                self.finder)
            return self.save(offer, point, interpreted, event=event)
        closed = [e for e in events if e.detail.get("resultado") != ledger.IN_FLIGHT]
        if closed:
            event = closed[-1]
            motive = event.detail.get("resultado")
            return self.without_answer(
                offer, point, ProposalStatus.SIN_RESPUESTA,
                [_note(answering.KIND_NO_ANSWER, motivo=motive)], event=event)
        self.counts["pudieron_haber_salido"] += 1
        return self.without_answer(
            offer, point, ProposalStatus.SIN_RESPUESTA,
            [_note(answering.KIND_NO_ANSWER, motivo=MAY_HAVE_GONE_OUT)],
            event=events[-1] if events else None)

    # --- Lo que contestó el libro

    def from_answer(self, offer, point, pack, answer, sent):
        """La propuesta de un punto a partir de lo que contestó el libro (`ledger.Answer`)."""
        event = AuditEvent.objects.filter(pk=answer.event_id).first() if answer.event_id else None
        if answer.ok:
            stop = event.detail.get("stop_reason") if event is not None else None
            interpreted = answering.interpret(answer.text, stop, pack.documents, self.finder)
            extra = ([_note(answering.KIND_NO_ANSWER, motivo=interpreted.problem)]
                     if interpreted.status == ProposalStatus.SIN_RESPUESTA else [])
            return self.save(offer, point, interpreted, event=event, extra=extra)
        if answer.outcome == ledger.BLOCKED:
            if answer.reason in (ledger.CAP, ledger.STAGE_STOP):
                kind = next((a.get("tope") for a in sent.anomalies
                             if a.get("motivo") == answer.reason and a.get("tope")), None)
                return self.without_answer(
                    offer, point, ProposalStatus.TOPE,
                    [_note(answering.KIND_CAP, motivo=answer.reason, tope=kind)], event=event)
            if answer.reason == ledger.AUTHORIZATION_USED:
                # Un reintento ya servido: no es un error, se resuelve con lo registrado.
                return self.from_registry(offer, point, pack)
            return self.without_answer(
                offer, point, ProposalStatus.BLOQUEADA,
                [_note(answering.KIND_BLOCK, motivos=[answer.reason])], event=event)
        return self.without_answer(
            offer, point, ProposalStatus.SIN_RESPUESTA,
            [_note(answering.KIND_NO_ANSWER, motivo=answer.reason or answer.outcome)], event=event)

    # --- Una oferta

    def offer(self, offer, entry, points):
        """Lee los puntos de una oferta que todavía no tienen propuesta."""
        existing = set(Proposal.objects.filter(
            authorization=self.authorization, offer=offer).values_list("requirement_id", flat=True))
        todo = [point for point in points if point[0].pk not in existing]
        if not todo:
            return
        before = dict(self.counts, por_estado=dict(self.counts["por_estado"]),
                      por_resultado=dict(self.counts["por_resultado"]))
        self._report(offer)
        try:
            pack, malformed = None, False
            try:
                pack = request.build_pack(self.authorization, offer, entry, self.instruction)
            except request.PlanError:
                malformed = True
            if pack is not None and not pack.documents:
                malformed, reason = True, NO_FILES
            else:
                reason = LIST_MALFORMED
            admitted, to_send = [], []
            for point in todo:
                requirement = point[0]
                if malformed:
                    self.without_answer(offer, point, ProposalStatus.BLOQUEADA,
                                        [_note(answering.KIND_BLOCK, motivos=[reason])])
                    continue
                if ledger.authorization_used(self.authorization.pk, offer.pk, requirement.pk):
                    self.from_registry(offer, point, pack)
                    continue
                decision = request.build(
                    self.authorization, offer, requirement, pack, self.instruction,
                    subclauses=self.subclauses_of(requirement), user=self.user,
                    channel=Channel.COMMAND)
                if decision.blocked:
                    self.without_answer(
                        offer, point, ProposalStatus.BLOQUEADA,
                        [_note(answering.KIND_BLOCK, motivos=list(decision.reasons))],
                        event=AuditEvent.objects.filter(pk=decision.event_id).first())
                elif pack.refused:
                    # La puerta lo admitió pero un archivo de la lista ya no se puede mandar: no sale.
                    self.without_answer(
                        offer, point, ProposalStatus.BLOQUEADA,
                        [_note(answering.KIND_BLOCK, motivos=[NOT_SENDABLE],
                               documentos=sorted(pack.refused))])
                else:
                    admitted.append(decision)
                    to_send.append(point)
            if admitted:
                sent = ledger.send(admitted, mode=plan_module.MODE, channel=Channel.COMMAND,
                                   user=self.user)
                for point, decision in zip(to_send, admitted):
                    self.from_answer(offer, point, pack, sent.answers[decision.custom_id], sent)
        except Exception as error:
            self._record(offer, before, Outcome.FAILED, error=f"{type(error).__name__}: {error}")
            raise
        self._record(offer, before, Outcome.OK)

    def _record(self, offer, before, outcome, error=None):
        """El hecho `second_pass_prop` de la oferta, con lo que se guardó en esta corrida."""
        now = self.counts
        counts = {
            "propuestas": now["propuestas"] - before["propuestas"],
            "por_estado": {k: v - before["por_estado"].get(k, 0)
                           for k, v in now["por_estado"].items()
                           if v - before["por_estado"].get(k, 0)},
            "por_resultado": {k: v - before["por_resultado"].get(k, 0)
                              for k, v in now["por_resultado"].items()
                              if v - before["por_resultado"].get(k, 0)},
            "citas_ubicadas": now["citas_ubicadas"] - before["citas_ubicadas"],
            "citas_descartadas": now["citas_descartadas"] - before["citas_descartadas"],
            "sin_cita_a_no_determinado": now["sin_cita"] - before["sin_cita"],
            "pudieron_haber_salido": (now["pudieron_haber_salido"]
                                      - before["pudieron_haber_salido"]),
            "costo_usd": str(now["costo_usd"] - before["costo_usd"]),
        }
        detail = {"procedure": offer.procedure_id, "offer": offer.pk, "number": offer.number,
                  "authorization": self.authorization.pk, "job": self.job.pk,
                  "model": self.authorization.model,
                  "instruccion": {"nombre": request.INSTRUCTION_NAME,
                                  "version": self.instruction.version,
                                  "sha256": self.instruction.sha256},
                  "counts": counts}
        if error:
            detail["error"] = error
        audit.record(EventType.SECOND_PASS_PROP, outcome=outcome, channel=Channel.COMMAND,
                     user=self.user, detail=detail)


def _points(entry, offer, requirements):
    """`[(Requirement, id del resultado vigente al autorizar o None)]` del orden de la matriz."""
    found = []
    for requirement_id, result_id in request.points_of(entry):
        requirement = requirements.get(requirement_id)
        if requirement is None:
            continue
        base = (result_id if result_id is not None and Result.objects.filter(
            pk=result_id, offer=offer, requirement=requirement).exists() else None)
        found.append((requirement, base))
    return sorted(found, key=lambda point: (point[0].number, point[0].pk))


def run_second_pass(job):
    """Manejador del pedido `second_pass` (ADR-0100): lee los puntos de la autorización `job.target_id`.
    No marca el estado del pedido: eso es de `jobs.run`. Devuelve un resumen."""
    authorization = Authorization.objects.filter(pk=job.target_id).first()
    if authorization is None or job.procedure_id != authorization.procedure_id:
        raise ValueError("La autorización del pedido no es del procedimiento del pedido.")
    if authorization.stage != Stage.RELECTURA:
        # T-483: la lista de la segunda lectura de los «Cumple» tiene la misma forma y no se lee como si
        # fuera la de la relectura.
        raise ValueError("La autorización del pedido no es de la etapa de la relectura.")
    if not enabled():
        raise RuntimeError("La segunda lectura con un modelo externo está apagada.")
    entries = request.plan_entries(authorization)
    offers = {o.pk: o for o in Offer.objects.filter(
        pk__in=[request.as_int(e["oferta"]) for e in entries], procedure=authorization.procedure)}
    if len(offers) != len(entries):
        raise ValueError("La lista autorizada nombra una oferta que no es del procedimiento.")
    requirement_ids = {requirement for entry in entries for requirement, _ in request.points_of(entry)}
    requirements = {r.pk: r for r in Requirement.objects.filter(
        pk__in=requirement_ids, version__procedure=authorization.procedure)
        .select_related("version__procedure")}
    run = _Run(job, authorization)
    plan = [(offers[request.as_int(entry["oferta"])], entry) for entry in entries]
    prepared = [(offer, entry, _points(entry, offer, requirements)) for offer, entry in plan]
    run.total = sum(len(points) for _, _, points in prepared)
    run.done = Proposal.objects.filter(authorization=authorization).count()
    for offer, entry, points in prepared:
        run.offer(offer, entry, points)
    counts = run.counts
    if counts["pudieron_haber_salido"]:
        jobs.report(job, f"{counts['pudieron_haber_salido']} puntos pudieron haberse pedido antes de que "
                    "se cortara el trabajo: no se piden de nuevo solos. La evaluación local no cambia.",
                    run.done, run.total)
    return {"autorizacion": authorization.pk, "ofertas": len(prepared), "puntos": run.total,
            "propuestas": counts["propuestas"], "por_estado": counts["por_estado"],
            "pudieron_haber_salido": counts["pudieron_haber_salido"],
            "costo_usd": str(counts["costo_usd"])}
