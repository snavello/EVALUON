"""La decisión previa de la segunda lectura de los «Cumple»: qué puntos pueden enviarse y por cuál
motivo cerrado no sale el resto (T-480; REQ-240, REQ-241, REQ-245; ADR-0107, ADR-0108; plan 033,
«La decisión previa»).

Una sola función para todos los que arman o muestran esta etapa (`verifier._prepare`, la lista y la
pantalla): dado un punto candidato dice si puede enviarse o, si no, con qué motivo (lista cerrada,
`REASONS`). **No es la garantía**: la garantía es la puerta (`ai.external.guard`, regla 5), que repite
todo desde la base y bloquea lo que esta función deje pasar. Esta función existe para que la pantalla
y el registro muestren «no sale» y por qué, sin generar un pedido bloqueado por cada punto.

Todo se decide con datos de la base y campos cerrados (nunca con el texto libre de un modelo,
ADR-0095). Orden fijo; se devuelve el primer motivo que aplica:

1. Los motivos de `verifier.skip_reason` (no concluye, decidida por regla, criterio de la Comisión,
   sin cita, requisito externo, documento compliance).
2. `decidido_por_la_comision`: el resultado tiene una decisión de estado de la Comisión.
3. `ya_tuvo_segunda_lectura`: el resultado trae `facts["verificador"]`.
4. Por cada documento **citado** (el texto de esos documentos es el que sale), en orden:
   no vigente o sin clase vigente: `documento_sin_clasificar`; clase `identidad`, `tributario`,
   `previsional` o `sanciones`: `documento_<clase>`; `dudoso`: `documento_dudoso`. Solo `otro` deja
   pasar (`guard.ALLOWED_CLASS`, el mismo criterio de clase que la puerta: `classify.classes_of`).
   Una clase desconocida cuenta como sin clasificar (falla cerrada).
5. `sin_autorizacion`, solo si quien llama dice que la etapa la necesita y no hay una (que sea la
   autorización correcta lo comprueba la puerta, no esta función).

Funciones sin efectos: solo leen la base.
"""

from dataclasses import dataclass

from evaluon.ai.external import guard
from evaluon.offers.models import Document as OfferDocument
from evaluon.offers.services import document_history
from evaluon.second_pass import classify
from evaluon.second_pass.models import DocumentKind

# 1. Los motivos de `verifier.skip_reason` (un test comprueba que son los mismos que sus `SKIP_*`).
NOT_CONCLUDING = "no_concluye"
RULE_DECIDED = "decidida_por_regla"
COMMISSION_CRITERION = "criterio_de_la_comision"
NO_CITATION = "sin_cita"
EXTERNAL_REQUIREMENT = "requisito_externo"
COMPLIANCE_DOCUMENT = "documento_compliance"
SKIP_REASONS = (NOT_CONCLUDING, RULE_DECIDED, COMMISSION_CRITERION, NO_CITATION,
                EXTERNAL_REQUIREMENT, COMPLIANCE_DOCUMENT)

# 2 y 3.
DECIDED_BY_COMMISSION = "decidido_por_la_comision"
ALREADY_READ = "ya_tuvo_segunda_lectura"

# 4. Por documento citado.
UNCLASSIFIED = "documento_sin_clasificar"
DOUBTFUL = "documento_dudoso"
RESERVED_CLASSES = (DocumentKind.IDENTIDAD, DocumentKind.TRIBUTARIO, DocumentKind.PREVISIONAL,
                    DocumentKind.SANCIONES)
CLASS_REASONS = {kind.value: f"documento_{kind.value}" for kind in RESERVED_CLASSES}

# 5.
NO_AUTHORIZATION = "sin_autorizacion"

REASONS = (*SKIP_REASONS, DECIDED_BY_COMMISSION, ALREADY_READ, *CLASS_REASONS.values(),
           DOUBTFUL, UNCLASSIFIED, NO_AUTHORIZATION)


@dataclass(frozen=True)
class Verdict:
    """La decisión previa de un punto: `reason` es el motivo cerrado (`REASONS`) por el que no se
    envía, o `None` si puede enviarse; `document_id` es el documento citado que lo causa (solo en los
    motivos por documento) y `kind` su clase vigente (`None` si no la tiene)."""

    reason: str | None = None
    document_id: int | None = None
    kind: str | None = None

    @property
    def can_send(self):
        return self.reason is None


def _id(value):
    return getattr(value, "pk", value)


def decide(cell, *, result=None, reserved=frozenset(), authorization=None,
           needs_authorization=False):
    """La decisión previa del punto `cell` (un `verifier.Cell`). `result`: el resultado vigente
    guardado del punto (`assessment.Result`), si se lo evalúa sobre una evaluación guardada: de él
    salen la decisión de la Comisión y la marca de segunda lectura previa. `reserved`: los
    documentos de la oferta que nunca salen (`verifier.reserved_documents`). `authorization`: la
    autorización (objeto o id) y `needs_authorization`: si la etapa la necesita aquí. Devuelve un
    `Verdict`."""
    from evaluon.assessment import verifier
    from evaluon.assessment.services import review

    reason = verifier.skip_reason(cell, reserved)
    if reason:
        return Verdict(reason)
    if result is not None:
        if review.current_decision(result) is not None:
            return Verdict(DECIDED_BY_COMMISSION)
        facts = result.facts if isinstance(result.facts, dict) else {}
        if facts.get("verificador"):
            return Verdict(ALREADY_READ)
    verdict = _documents(verifier.cited_documents(cell.combined))
    if verdict is not None:
        return verdict
    if needs_authorization and not authorization:
        return Verdict(NO_AUTHORIZATION)
    return Verdict()


def reason(cell, **kwargs):
    """El motivo cerrado por el que el punto no se envía, o `None` si puede enviarse (ver `decide`)."""
    return decide(cell, **kwargs).reason


def _documents(document_ids):
    """El primer documento citado que no puede salir, o `None` si todos pueden."""
    ids = [_id(value) for value in document_ids]
    rows = classify.classes_of([value for value in ids if value is not None])
    found = {d.pk: d for d in OfferDocument.objects.filter(
        pk__in=[value for value in ids if value is not None])}
    for document_id in ids:
        document = found.get(document_id)
        if document is None or document_history.state(document) != document_history.STATE_CURRENT:
            return Verdict(UNCLASSIFIED, document_id)
        row = rows.get(document_id)
        kind = None if row is None else row.kind
        if kind == guard.ALLOWED_CLASS:
            continue
        if kind in CLASS_REASONS:
            return Verdict(CLASS_REASONS[kind], document_id, kind)
        if kind == DocumentKind.DUDOSO:
            return Verdict(DOUBTFUL, document_id, kind)
        return Verdict(UNCLASSIFIED, document_id, kind)
    return None
