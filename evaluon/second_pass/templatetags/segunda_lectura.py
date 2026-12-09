"""La etiqueta que arma la pantalla «Segunda lectura» con lo que trae la dirección (lo quitado de la
lista y el motivo de un rechazo): el detalle de un mosaico se dibuja sin el pedido, y la pantalla
lo necesita (T-431)."""

from django import template

from evaluon.second_pass import views_authorize

register = template.Library()


@register.simple_tag(takes_context=True)
def segunda_lectura(context):
    return views_authorize.screen_for_request(context["request"], context["procedure"])
