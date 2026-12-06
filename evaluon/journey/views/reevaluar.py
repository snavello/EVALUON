"""Volver a evaluar los puntos «No se pudo evaluar» de una oferta, desde el Cuadro de cumplimiento
(feature 028, T-408; REQ-211; P3, P6).

`expedientes/<id>/cuadro/volver-a-evaluar/<oferta>/`, solo POST (con CSRF): pide con
`evaluate.request_evaluation` la evaluación de esa oferta y de los requisitos de sus puntos «No se
pudo evaluar» (`journey/reevaluar.py`), y vuelve al Cuadro con el mensaje firmado de siempre. Los
puntos se vuelven a calcular en el servidor: lo que mande el formulario no elige ninguno. El servicio
exige el rol de la Comisión (sin él, 403 con el rechazo registrado) y rechaza si ya hay un pedido
en espera o en curso: el mensaje dice por qué y no cambia nada. Funciona sin JavaScript.
"""

from django.http import Http404
from django.shortcuts import redirect
from django.urls import reverse
from django.views.decorators.http import require_POST

from evaluon.accounts import permissions
from evaluon.accounts.models import CommissionRole
from evaluon.accounts.permissions import require_commission_role
from evaluon.assessment.models import Cause
from evaluon.assessment.services import evaluate
from evaluon.audit.models import Channel
from evaluon.journey import memo, por_hacer
from evaluon.journey import reevaluar as datos
from evaluon.journey.temas import s4_propuesta_acciones as acciones
from evaluon.journey.views import portada
from evaluon.offers.models import Offer

OPERATION = "evaluon.journey.views.reevaluar.reevaluar"
ANCHOR = "#bl-aviso"


def _back(procedure, text, ok=True):
    cuadro = reverse("expedientes:cuadro", args=[procedure.pk])
    return redirect(f"{cuadro}?aviso={acciones.pack(text, ok)}{ANCHOR}")


def _pedir(request, procedure_id, offer_id, requirement_id=None):
    """El pedido de la oferta con los requisitos de sus puntos «No se pudo evaluar» o, con
    `requirement_id`, solo con ese. Devuelve `(procedure, offer, ids, error o None)`."""
    # El rol antes que cualquier búsqueda: sin él, 403 también con una oferta ajena.
    require_commission_role(request.user, CommissionRole.OPERATOR, operation=OPERATION,
                            channel=Channel.SCREEN)
    procedure = portada.overview_of(request, procedure_id).procedure
    offer = Offer.objects.filter(pk=offer_id, procedure=procedure).first()
    if offer is None:
        raise Http404("Esa oferta no es de este procedimiento.")
    with permissions.viewing(request.user):
        page = memo.matrix_page(request.user, procedure.pk)
        ids = datos.requirement_ids_by_offer(page).get(offer.pk, [])
    if requirement_id is not None:
        ids = [i for i in ids if i == requirement_id]
    if not ids:
        return procedure, offer, ids, None
    try:
        evaluate.request_evaluation(request.user, procedure, offers=[offer], requirements=ids,
                                    cause=Cause.MANUAL, channel=Channel.SCREEN)
    except evaluate.EvaluationRefused as error:
        return procedure, offer, ids, str(error)
    return procedure, offer, ids, None


@require_POST
@memo.scoped
def reevaluar(request, procedure_id, offer_id):
    procedure, offer, ids, error = _pedir(request, procedure_id, offer_id)
    if not ids:
        return _back(procedure, f"La oferta {offer.number} no tiene puntos «"
                     f"{por_hacer.RESULTADOS[por_hacer.NSE]}» sin decidir: no hay nada para volver "
                     "a evaluar.", ok=False)
    if error:
        return _back(procedure, error, ok=False)
    return _back(procedure, (
        f"Se pidió volver a evaluar {por_hacer.puntos(len(ids))} de la oferta {offer.number} que no "
        "se pudieron evaluar. El avance se ve en Evaluación y dictamen; le avisamos cuando termine."))


@require_POST
@memo.scoped
def punto(request, procedure_id, offer_id, requirement_id):
    """«Volver a evaluar este punto»: el mismo pedido, solo con ese requisito. Vuelve al detalle del
    punto, en el panel del Cuadro (`desde=cuadro`) o en su página."""
    procedure, offer, ids, error = _pedir(request, procedure_id, offer_id, requirement_id)
    desde = request.POST.get("desde")
    kwargs = ({"cuadro": (offer.pk, requirement_id, request.POST.get("filtro", ""))}
              if desde == "cuadro" else {"pair": (offer.pk, requirement_id)})
    if not ids:
        return acciones.back(procedure, "Este punto no está «No se pudo evaluar» o la Comisión ya "
                             "lo decidió: no hay nada para volver a evaluar.", ok=False, **kwargs)
    if error:
        return acciones.back(procedure, error, ok=False, **kwargs)
    return acciones.back(procedure, (
        f"Se pidió volver a evaluar este punto de la oferta {offer.number}. El avance se ve en Evaluación y dictamen; le avisamos cuando "
        "termine."), **kwargs)
