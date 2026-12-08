"""Los puntos que se pueden consultar con una segunda lectura externa (REQ-215; plan 030, «Los
puntos que se pueden consultar»; T-427).

**Una sola definición.** Un punto es consultable si `journey.por_hacer` lo da como un punto por
decidir sin determinar por una causa de lectura: «Sin dato suficiente para decidir» (`ne`), «Falta
saber si este punto aplica» (`cs`), «Falta el documento» (`fd`), «Evidencia insuficiente en la
oferta» (`ei`) y «No se pudo evaluar» (`nse`, decisión del responsable del 2026-12-08: entra con las
mismas condiciones que los otros). Las claves y la cuenta son las de `por_hacer`: este módulo no
cuenta nada por su lado, así el número de la pantalla «Segunda lectura» es el del Cuadro de
cumplimiento.

**Quedan fuera** los que `por_hacer` no da como por decidir sin determinar —los que ya tienen
resultado, los que esperan el informe técnico (`esp`), los que se resuelven con una consulta externa
(`df`)—, los que traen un criterio de la Comisión (`facts["criterios"]`: lo resolvió una regla, no la
lectura) y los que la puerta bloquearía por depender de una consulta externa (el catálogo de
`assessment/externals.py` o la marca guardada del resultado). Para esto último se usa la misma
comprobación de la puerta (`guard._external_requirement`), no una lista aparte.

Solo lee. Rol: el que pide la matriz (operador o evaluador): quien no tiene rol de la Comisión es
rechazado y queda el hecho `rejected` (`matrix_page`).
"""

from dataclasses import dataclass

from evaluon.accounts.models import CommissionRole
from evaluon.ai.external import guard
from evaluon.audit.models import Channel
from evaluon.journey import memo, por_hacer

# Las causas de lectura: las que `por_hacer` nombra con lo que falta (ne, cs, fd, ei) y «No se pudo
# evaluar». Se toman de `por_hacer`, no se repiten.
READING_CAUSES = (*por_hacer.CAUSAS_DE_FALTA, por_hacer.NSE)


@dataclass(frozen=True)
class Point:
    """Un punto consultable: la oferta, el requisito, el resultado vigente y su estado visible."""

    offer: object
    requirement: object
    result: object
    estado: str

    @property
    def key(self):
        return (self.offer.pk, self.requirement.pk)


def _has_committee_criteria(result):
    facts = result.facts if isinstance(result.facts, dict) else {}
    return bool(facts.get("criterios"))


def _depends_on_external(point):
    """Lo que la puerta bloquearía por ser de una consulta externa (la misma comprobación)."""
    return bool(guard._external_requirement(point.requirement.pk, point.offer.pk, False))


def consultable(user, procedure, *, page=None, channel=Channel.SCREEN):
    """Los puntos consultables del procedimiento, en el orden de la matriz (requisito y oferta).
    `page` es la `matrix_page` si quien llama ya la tiene (así la cuenta sale de la misma página)."""
    if page is None:
        page = memo.matrix_page(user, procedure.pk, channel=channel)
    found = []
    for punto in por_hacer.de(page).puntos:
        if punto.estado not in READING_CAUSES or punto.cell.result is None:
            continue
        point = Point(offer=punto.offer, requirement=punto.requirement, result=punto.cell.result,
                      estado=punto.estado)
        if _has_committee_criteria(point.result) or _depends_on_external(point):
            continue
        found.append(point)
    return found


def by_offer(points):
    """`{oferta: [punto]}` en el orden del número de oferta; el de los puntos se conserva."""
    grouped = {}
    for point in points:
        grouped.setdefault(point.offer, []).append(point)
    return dict(sorted(grouped.items(), key=lambda item: item[0].number))


def count(user, procedure, **options):
    """Cuántos puntos se pueden consultar: la cuenta de la pantalla."""
    return len(consultable(user, procedure, **options))


def offers_with_points(user, procedure, **options):
    """Las ofertas con algún punto consultable, por número: las únicas que se clasifican."""
    return list(by_offer(consultable(user, procedure, **options)))


def can_authorize(user):
    """Solo un evaluador de la Comisión autoriza y prepara; el operador solo ve la cuenta."""
    return bool(user is not None and getattr(user, "is_authenticated", False)
                and user.is_active and user.commission_role == CommissionRole.EVALUATOR)
