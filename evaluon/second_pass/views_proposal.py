"""Aceptar o rechazar la propuesta de un punto (REQ-218, REQ-221; plan 030, «Pantallas», pantalla 2;
T-432). La vista traduce y llama a `decide`: el rol y las condiciones se comprueban en el servicio.

- Apagada la función, 404 (la ruta no existe). Una propuesta que no existe, también.
- Un POST de quien no es evaluador de la Comisión: 403 y el hecho `rejected` (lo deja el servicio).
- Si el servicio rechaza por otra causa, no cambia nada y el aviso dice por qué.
- Se vuelve adonde se estaba (el Cuadro, la página del punto o la lista «Por hacer»), con el aviso
  firmado de siempre (`s4_propuesta_acciones.back`).
"""

from django.http import Http404
from django.views.decorators.http import require_POST

from evaluon.assessment.services import review
from evaluon.audit.models import Channel
from evaluon.journey.temas import s4_propuesta_acciones as acciones
from evaluon.second_pass import authorize, decide
from evaluon.second_pass.models import Proposal

CHANNEL = Channel.SCREEN


def _proposal(proposal_id):
    if not authorize.enabled():
        raise Http404("No existe.")
    proposal = (Proposal.objects.select_related("offer__procedure", "offer", "requirement")
                .filter(pk=proposal_id).first())
    if proposal is None:
        raise Http404("No hay una propuesta con ese número.")
    return proposal


def _enabled(view):
    """Apagada la función las rutas no existen, sea cual sea el método: 404 antes de mirar el método
    (REQ-221)."""
    def wrapper(request, proposal_id):
        if not authorize.enabled():
            raise Http404("No existe.")
        return view(request, proposal_id)
    wrapper.__name__ = view.__name__
    wrapper.__module__ = view.__module__
    wrapper.__doc__ = view.__doc__
    return wrapper


def _back(request, proposal, text, ok):
    procedure = proposal.offer.procedure
    desde = request.POST.get("desde")
    anchor = f"#{acciones.POR_HACER_AVISO}" if desde == acciones.DESDE_POR_HACER else acciones.ANCHOR
    pair = (proposal.offer_id, proposal.requirement_id) if desde == "par" else None
    cuadro = ((proposal.offer_id, proposal.requirement_id, request.POST.get("filtro", ""))
              if desde == "cuadro" else None)
    return acciones.back(procedure, text, ok=ok, pair=pair, cuadro=cuadro, anchor=anchor)


def _where(proposal):
    return (f"de la oferta {proposal.offer.number} para el requisito "
            f"{proposal.requirement.number}")


@_enabled
@require_POST
def accept(request, proposal_id):
    """«Aceptar la propuesta»: queda como decisión de la Comisión, con el fundamento y la cita en la
    nota."""
    proposal = _proposal(proposal_id)
    try:
        decide.accept(request.user, proposal.pk, channel=CHANNEL)
    except (decide.ProposalRefused, review.ReviewRefused) as error:
        return _back(request, proposal, str(error), False)
    return _back(request, proposal,
                 f"Se aceptó la propuesta externa {_where(proposal)}. Quedó como decisión de la "
                 "Comisión, con quién y cuándo.", True)


@_enabled
@require_POST
def reject(request, proposal_id):
    """«Rechazar la propuesta»: pide el motivo y solo deja registrado el rechazo."""
    proposal = _proposal(proposal_id)
    try:
        decide.reject(request.user, proposal.pk, request.POST.get("note", ""), channel=CHANNEL)
    except decide.ProposalRefused as error:
        return _back(request, proposal, str(error), False)
    return _back(request, proposal,
                 f"Se rechazó la propuesta externa {_where(proposal)}. El resultado del punto no "
                 "cambió; queda el motivo, quién y cuándo.", True)
