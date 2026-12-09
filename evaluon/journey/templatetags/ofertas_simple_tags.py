"""La vista simple de «Ofertas» (feature 031, T-444): arma lo que dibuja `_ofertas_simple.html` desde
el contexto de la sección (pedido, procedimiento y detalles ya dibujados), sin tocar la vista."""

from django import template

from evaluon.journey import cuenta, ofertas_simple

register = template.Library()


@register.simple_tag(takes_context=True)
def ofertas_simple_vista(context):
    request = context["request"]
    procedure = context["procedure"]
    return ofertas_simple.build(request.user, procedure, cuenta.of_procedure(request.user, procedure),
                                context.get("details") or [], context.get("abre") or "")
