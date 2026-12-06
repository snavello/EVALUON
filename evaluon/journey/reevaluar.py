"""Volver a evaluar los puntos «No se pudo evaluar», desde el Cuadro de cumplimiento (feature 028,
T-408; REQ-211; P3, P6).

Un punto «No se pudo evaluar» es el que el sistema no llegó a evaluar (su lectura no obtuvo respuesta,
`por_hacer.NSE`). Esta acción pide evaluarlo de nuevo, y solo a esos puntos, con el servicio que ya
existe (`evaluate.request_evaluation`): un pedido por oferta con los requisitos de sus puntos «No se
pudo evaluar» (el pedido es ofertas × requisitos, así que por oferta no se evalúa un punto de más).
Qué puntos son y cuántos, lo dice `por_hacer` (la definición única); acá solo se arma lo que dibuja
el Cuadro. No decide nada ni cambia ningún resultado: el pedido genera una evaluación nueva que
queda registrada como cualquier otra (P6). El servicio exige el rol de la Comisión (operador o
evaluador) y admite un solo pedido en curso por procedimiento: si hay uno, se dice en vez de
ofrecer la acción.
"""

from django.urls import reverse

from evaluon.accounts.models import CommissionRole
from evaluon.journey import por_hacer

ROLES = (CommissionRole.OPERATOR, CommissionRole.EVALUATOR)


def can_request(user):
    """Quien hoy puede pedir una evaluación: el operador y el evaluador de la Comisión."""
    return getattr(user, "commission_role", "") in ROLES


def requirement_ids_by_offer(page):
    """`{id de la oferta: [id de cada requisito de sus puntos «No se pudo evaluar»]}`, en el orden
    de la matriz y solo de ofertas evaluadas con alguno. Solo los puntos SIN decisión de la Comisión
    (los «por decidir»): uno que la Comisión ya confirmó o corrigió no se ofrece ni se pide (P3);
    conserva su nombre y su cuenta."""
    found = por_hacer.de(page)
    out = {}
    for requirement in page.requirements:
        for offer in page.offers:
            key = (offer.pk, requirement.pk)
            if (offer.number in found.shown and found.estado(key) == por_hacer.NSE
                    and key in found.claves_por_decidir):
                out.setdefault(offer.pk, []).append(requirement.pk)
    return out


def for_point(page, user, procedure, offer_id, requirement_id):
    """Lo que dibuja el detalle de un punto: `None` si el punto no es «No se pudo evaluar» o `user` no
    puede pedir la evaluación; si no, `{"url", "en_curso"}` (el POST pide solo ese punto)."""
    if not can_request(user):
        return None
    if requirement_id not in requirement_ids_by_offer(page).get(offer_id, ()):
        return None
    return {"url": reverse("expedientes:punto_reevaluar", args=[procedure.pk, offer_id,
                                                                 requirement_id]),
            "en_curso": page.pending_job is not None}


def of(page, user, procedure):
    """Lo que dibuja el Cuadro: `None` si no hay puntos «No se pudo evaluar» o `user` no puede pedir
    la evaluación; si no, `{"total", "en_curso", "buttons"}` (cada botón, con su oferta, la cantidad
    de puntos y el destino del POST)."""
    if not can_request(user):
        return None
    by_offer = requirement_ids_by_offer(page)
    if not by_offer:
        return None
    buttons = [{"text": f"Oferta {offer.number} · Volver a evaluar {por_hacer.puntos(len(ids))}",
                "n": len(ids), "number": offer.number,
                "url": reverse("expedientes:cuadro_reevaluar", args=[procedure.pk, offer.pk])}
               for offer in page.offers if (ids := by_offer.get(offer.pk))]
    total = sum(b["n"] for b in buttons)
    one = total == 1
    # La franja cuenta solo los que siguen sin decidir; el filtro, todos los de ese nombre: el título
    # lo dice para que los dos números no parezcan la misma cuenta.
    title = (f"No se pudo evaluar {por_hacer.puntos(total)} y sigue sin decidir." if one
             else f"No se pudieron evaluar {por_hacer.puntos(total)} y siguen sin decidir.")
    return {"total": total, "title": title,
            "intro": ("El sistema no llegó a evaluarlo. Se puede volver a intentar solo con ese "
                      "punto; los demás no cambian." if one else
                      "El sistema no llegó a evaluarlos. Se puede volver a intentar solo con esos "
                      "puntos; los demás no cambian."),
            "waiting": (f"cuando termine se podrá volver a evaluar {'ese punto' if one else 'esos puntos'}."),
            "en_curso": page.pending_job is not None, "buttons": buttons}
