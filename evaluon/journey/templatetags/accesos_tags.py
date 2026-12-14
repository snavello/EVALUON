"""El recuadro «Accesos directos» de las vistas simples (T-512): lo dibuja `journey/_accesos.html`."""

from django import template

from evaluon.journey import accesos

register = template.Library()


@register.inclusion_tag("journey/_accesos.html")
def accesos_directos(lista, seccion):
    return {"mosaicos": accesos.build(lista, seccion)}
