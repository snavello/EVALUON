"""La etiqueta que dibuja el bloque de la propuesta externa en un punto (REQ-218, REQ-221; T-432).

`{% propuesta_externa opinion desde filtro %}` va debajo de la «Opinión del sistema». Apagada la
función, o sin propuestas del punto, no dibuja nada (ni siquiera espacios)."""

from django import template
from django.template.loader import render_to_string
from django.utils.safestring import mark_safe

from evaluon.second_pass import proposal_block

register = template.Library()


@register.simple_tag(takes_context=True)
def propuesta_externa(context, opinion, desde="par", filtro=""):
    result = getattr(opinion, "result", None)
    request = context.get("request")
    if result is None or request is None:
        return ""
    block = proposal_block.build(request.user, result.offer_id, result.requirement_id)
    if block is None:
        return ""
    return mark_safe(render_to_string(
        "second_pass/_propuesta.html",
        {"b": block, "desde": desde or "par", "filtro": filtro or ""}, request=request))
