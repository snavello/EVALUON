"""Confirmar en bloque los puntos de una oferta, desde el Cuadro de cumplimiento (feature 027, T-383;
REQ-204; P3, P6).

`expedientes/<id>/cuadro/confirmar-en-bloque/<oferta>/`:

- GET dibuja la lista de los puntos que el sistema propone «Cumple» o «No aplica» con fundamento y
  que todavía no tienen decisión (`journey/bloque.py`), cada uno con su casilla tildada. No guarda
  nada.
- POST (con CSRF) manda los puntos que quedaron tildados a `review.confirm_many`, que vuelve a
  comprobar en el servidor que cada uno es confirmable y los confirma todos o ninguno, cada uno con
  su propia decisión y su propio registro. Después vuelve al Cuadro (o a la lista, si no se
  confirmó nada) con el mensaje firmado de siempre.

Funciona sin JavaScript. Solo el evaluador de la Comisión: el operador y el usuario de lectura reciben
403, como al confirmar de a uno.
"""

from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from evaluon.accounts.models import CommissionRole
from evaluon.accounts.permissions import require_commission_role
from evaluon.assessment.services import review
from evaluon.audit.models import Channel
from evaluon.journey import bloque as datos
from evaluon.journey import memo
from evaluon.journey.temas import s4_propuesta_acciones as acciones
from evaluon.journey.views import portada
from evaluon.offers.models import Offer

SECTION = "evaluacion"
OPERATION = "evaluon.journey.views.bloque.bloque"
ANCHOR = "#bl-aviso"


def _mensaje(user, offer, done):
    """«X puntos de la oferta N confirmados por <usuario> · dd/mm/aaaa hh:mm. …»"""
    n = done.count
    when = timezone.localtime(max(d.decision.at for d in done.decided)).strftime("%d/%m/%Y %H:%M")
    if n == 1:
        return (f"1 punto de la oferta {offer.number} confirmado por {user.username} · {when}. "
                "Quedó registrado y se puede corregir.")
    return (f"{n} puntos de la oferta {offer.number} confirmados por {user.username} · {when}. "
            "Cada uno quedó registrado por separado y se puede corregir.")


def _confirmar(request, procedure, offer):
    cuadro = reverse("expedientes:cuadro", args=[procedure.pk])
    lista = reverse("expedientes:cuadro_bloque", args=[procedure.pk, offer.pk])
    try:
        done = review.confirm_many(request.user, request.POST.getlist("resultado"),
                                   offer_id=offer.pk, channel=Channel.SCREEN)
    except review.ReviewRefused as error:
        return redirect(f"{lista}?aviso={acciones.pack(str(error), ok=False)}{ANCHOR}")
    return redirect(f"{cuadro}?aviso={acciones.pack(_mensaje(request.user, offer, done))}{ANCHOR}")


@require_http_methods(["GET", "POST"])
@memo.scoped
@portada.reading
def bloque(request, procedure_id, offer_id):
    overview = portada.overview_of(request, procedure_id)
    procedure = overview.procedure
    require_commission_role(request.user, CommissionRole.EVALUATOR, operation=OPERATION,
                            channel=Channel.SCREEN)
    offer = Offer.objects.filter(pk=offer_id, procedure=procedure).first()
    if offer is None:
        raise Http404("Esa oferta no es de este procedimiento.")
    if request.method == "POST":
        return _confirmar(request, procedure, offer)
    page = memo.matrix_page(request.user, procedure.pk)
    items = datos.for_offer(page, offer.pk)
    firma = datos.signature_note(datos.signature_counts(page).get(offer.pk, 0))
    context = portada.shell(request, overview, active=SECTION)
    context.update({
        "section": overview.get(SECTION), "offer": offer, "items": items, "n": len(items),
        "firma": firma,
        "aviso": acciones.unpack(request.GET.get("aviso")),
        "cuadro_url": reverse("expedientes:cuadro", args=[procedure.pk]),
        "action_url": reverse("expedientes:cuadro_bloque", args=[procedure.pk, offer.pk]),
    })
    return render(request, "journey/bloque.html", context)
