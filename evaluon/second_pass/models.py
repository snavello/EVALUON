"""Tablas de la segunda pasada con un modelo externo (plan 030, «Modelo de datos»; ADR-0100 y
ADR-0101; T-423).

**Todas son de solo inserción** (P6, P3): los disparadores de la migración `0001_initial`
rechazan UPDATE y DELETE. Por eso cada fila nace completa: la clase vigente de un documento, la
propuesta vigente de un punto y el estado de una decisión se calculan (la última), no se guardan.
La propuesta externa nunca crea un `assessment.Result`. Los valores de dominio van en español sin
tildes, como en la 004.
"""

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from evaluon.assessment.models import Result
from evaluon.offers.models import Document, Offer, Reading
from evaluon.tenders.models import Procedure, Requirement


def _user_fk(verbose_name, related_name):
    return models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name=verbose_name, on_delete=models.PROTECT,
        related_name=related_name,
    )


def _event_fk(related_name):
    return models.ForeignKey(
        "audit.AuditEvent", verbose_name="hecho registrado", on_delete=models.PROTECT,
        related_name=related_name,
    )


def _valid(field, choices, name):
    return models.CheckConstraint(condition=Q(**{f"{field}__in": choices.values}), name=name)


class DocumentKind(models.TextChoices):
    TRIBUTARIO = "tributario", "Tributario"
    PREVISIONAL = "previsional", "Previsional"
    SANCIONES = "sanciones", "De sanciones"
    IDENTIDAD = "identidad", "De identidad"
    OTRO = "otro", "Otro"
    DUDOSO = "dudoso", "Dudoso"


class ClassReason(models.TextChoices):
    OTRO_CONFIRMADO = "otro_confirmado", "Otro, confirmado por la segunda lectura"
    CLASE_EXCLUIDA = "clase_excluida", "De una clase que no sale"
    CONTROL_DUDOSO = "control_dudoso", "La lectura de control dejó la duda"
    SIN_RESPUESTA = "sin_respuesta", "El motor local no respondió"
    SIN_LECTURA = "sin_lectura", "Sin lectura del documento"


class DocumentClass(models.Model):
    """La clase de un documento de una oferta para una lectura y una instrucción (ADR-0101)."""

    document = models.ForeignKey(
        Document, verbose_name="documento", on_delete=models.PROTECT,
        related_name="second_pass_classes",
    )
    reading = models.ForeignKey(
        Reading, verbose_name="lectura", on_delete=models.PROTECT, null=True, blank=True,
        related_name="second_pass_classes",
    )
    kind = models.CharField("clase", max_length=12, choices=DocumentKind.choices)
    reason = models.CharField("motivo", max_length=20, choices=ClassReason.choices)
    # Por ventana de páginas: la clase de la primera lectura, las cuatro respuestas de la
    # segunda y la salida cruda de cada una.
    windows = models.JSONField("ventanas", default=list)
    instruction_version = models.CharField("versión de la instrucción", max_length=60)
    instruction_sha256 = models.CharField("huella de la instrucción", max_length=64)
    model = models.CharField("modelo", max_length=120)
    created_at = models.DateTimeField("clasificado", default=timezone.now)

    class Meta:
        db_table = "second_pass_document_class"
        verbose_name = "clase de un documento"
        verbose_name_plural = "clases de los documentos"
        constraints = [
            _valid("kind", DocumentKind, "second_pass_document_class_kind_valid"),
            _valid("reason", ClassReason, "second_pass_document_class_reason_valid"),
        ]

    def __str__(self):
        return f"{self.document_id} · {self.kind}"


class Mode(models.TextChoices):
    DIRECTO = "directo", "Directo"
    LOTES = "lotes", "Por lotes"


class Stage(models.TextChoices):
    """De qué etapa es una autorización (spec 033, T-479). Las filas anteriores son «relectura»."""

    RELECTURA = "relectura", "Relectura de los puntos"
    VERIFICADOR = "verificador", "Segunda lectura de los «Cumple»"


class Authorization(models.Model):
    """Lo que autorizó un evaluador: una copia de la lista que vio (ADR-0100). Una por pedido."""

    procedure = models.ForeignKey(
        Procedure, verbose_name="procedimiento", on_delete=models.PROTECT,
        related_name="second_pass_authorizations",
    )
    user = _user_fk("autorizó", "second_pass_authorizations")
    at = models.DateTimeField("momento", default=timezone.now)
    provider = models.CharField("servicio", max_length=40)
    host = models.CharField("servidor", max_length=120)
    model = models.CharField("modelo", max_length=120)
    mode = models.CharField("modo", max_length=10, choices=Mode.choices)
    stage = models.CharField("etapa", max_length=12, choices=Stage.choices,
                             default=Stage.RELECTURA)
    # Esfuerzo, pensamiento y `max_tokens`.
    parameters = models.JSONField("parámetros", default=dict)
    estimate_usd = models.DecimalField("estimado (USD)", max_digits=10, decimal_places=4)
    case_cap_usd = models.DecimalField("tope del procedimiento (USD)", max_digits=10,
                                       decimal_places=4)
    spent_before_usd = models.DecimalField("gastado antes (USD)", max_digits=10,
                                           decimal_places=4)
    list_sha256 = models.CharField("huella de la lista", max_length=64)
    # Por oferta: archivos que salen (número, título, nombre, huella, clase), los que no salen
    # con su motivo, los que quitó el evaluador y los puntos (requisito y resultado vigente).
    plan = models.JSONField("lista autorizada")
    event = _event_fk("second_pass_authorizations")

    class Meta:
        db_table = "second_pass_authorization"
        verbose_name = "autorización de una segunda lectura"
        verbose_name_plural = "autorizaciones de segunda lectura"
        constraints = [
            _valid("mode", Mode, "second_pass_authorization_mode_valid"),
            _valid("stage", Stage, "second_pass_authorization_stage_valid"),
        ]

    def __str__(self):
        return f"Autorización {self.pk} · {self.procedure}"


class ProposalStatus(models.TextChoices):
    PROPUESTA = "propuesta", "Propuesta"
    SIN_RESPUESTA = "sin_respuesta", "Sin respuesta"
    BLOQUEADA = "bloqueada", "Bloqueada por la puerta"
    TOPE = "tope", "Detenida por el tope"


class ProposalOutcome(models.TextChoices):
    CUMPLE = "cumple", "Cumple"
    NO_CUMPLE = "no_cumple", "No cumple"
    NO_APLICA = "no_aplica", "No aplica"
    NO_DETERMINADO = "no_determinado", "No determinado"


class Proposal(models.Model):
    """Lo que propone el modelo externo para un punto. Nunca es el resultado vigente (P3)."""

    authorization = models.ForeignKey(
        Authorization, verbose_name="autorización", on_delete=models.PROTECT,
        related_name="proposals",
    )
    offer = models.ForeignKey(
        Offer, verbose_name="oferta", on_delete=models.PROTECT,
        related_name="second_pass_proposals",
    )
    requirement = models.ForeignKey(
        Requirement, verbose_name="requisito", on_delete=models.PROTECT,
        related_name="second_pass_proposals",
    )
    # El resultado vigente del punto al pedir (puede no haber ninguno).
    base_result = models.ForeignKey(
        Result, verbose_name="resultado vigente al pedir", on_delete=models.PROTECT,
        null=True, blank=True, related_name="second_pass_proposals",
    )
    status = models.CharField("estado", max_length=15, choices=ProposalStatus.choices)
    # Lo que dijo el modelo y lo que se muestra: difieren solo si «cumple» o «no cumple» se
    # quedó sin ninguna cita literal. Vacíos si no hubo respuesta.
    outcome_model = models.CharField("resultado según el modelo", max_length=15,
                                     choices=ProposalOutcome.choices, blank=True)
    outcome = models.CharField("resultado mostrado", max_length=15,
                               choices=ProposalOutcome.choices, blank=True)
    rationale = models.TextField("fundamento", blank=True)
    missing = models.TextField("lo que falta", blank=True)
    citations = models.JSONField("citas ubicadas", default=list)
    discarded = models.JSONField("citas descartadas", default=list)
    # El hecho `external_request` del pedido; una propuesta que no llegó a pedirse no lo tiene.
    request_event = models.ForeignKey(
        "audit.AuditEvent", verbose_name="pedido registrado", on_delete=models.PROTECT,
        null=True, blank=True, related_name="second_pass_proposals",
    )
    cost_usd = models.DecimalField("costo real (USD)", max_digits=10, decimal_places=6,
                                   default=0)
    model = models.CharField("modelo que respondió", max_length=120, blank=True)
    created_at = models.DateTimeField("momento", default=timezone.now)

    class Meta:
        db_table = "second_pass_proposal"
        verbose_name = "propuesta de segunda lectura"
        verbose_name_plural = "propuestas de segunda lectura"
        constraints = [
            _valid("status", ProposalStatus, "second_pass_proposal_status_valid"),
            models.CheckConstraint(
                condition=Q(outcome_model__in=ProposalOutcome.values) | Q(outcome_model=""),
                name="second_pass_proposal_outcome_model_valid"),
            models.CheckConstraint(
                condition=Q(outcome__in=ProposalOutcome.values) | Q(outcome=""),
                name="second_pass_proposal_outcome_valid"),
            models.UniqueConstraint(fields=["authorization", "offer", "requirement"],
                                    name="second_pass_proposal_point_unique"),
        ]

    def __str__(self):
        return f"Propuesta {self.pk} · {self.status}"


class DecisionAction(models.TextChoices):
    ACEPTAR = "aceptar", "Aceptar"
    RECHAZAR = "rechazar", "Rechazar"


class Decision(models.Model):
    """Lo que la Comisión hace con una propuesta (REQ-218)."""

    proposal = models.ForeignKey(
        Proposal, verbose_name="propuesta", on_delete=models.PROTECT,
        related_name="decisions",
    )
    action = models.CharField("acción", max_length=10, choices=DecisionAction.choices)
    user = _user_fk("usuario", "second_pass_decisions")
    at = models.DateTimeField("momento", default=timezone.now)
    note = models.TextField("nota", blank=True)
    # La corrección que se creó al aceptar.
    decision = models.ForeignKey(
        "assessment.Decision", verbose_name="corrección creada", on_delete=models.PROTECT,
        null=True, blank=True, related_name="second_pass_decisions",
    )
    event = _event_fk("second_pass_decisions")

    class Meta:
        db_table = "second_pass_decision"
        verbose_name = "decisión sobre una propuesta de segunda lectura"
        verbose_name_plural = "decisiones sobre propuestas de segunda lectura"
        constraints = [
            _valid("action", DecisionAction, "second_pass_decision_action_valid"),
        ]
