"""La etiqueta que arma la pantalla «Segunda lectura de los «Cumple»» con lo que trae la dirección (el
motivo de un rechazo): el detalle de un mosaico se dibuja sin el pedido, y la pantalla lo necesita (T-484)."""

from django import template

from evaluon.second_pass import views_reading

register = template.Library()


@register.simple_tag(takes_context=True)
def lectura_cumple(context):
    return views_reading.screen_for_request(context["request"], context["procedure"])
