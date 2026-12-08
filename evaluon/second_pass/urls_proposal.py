"""Rutas de la propuesta en el punto: aceptar y rechazar (T-432). Apagada la función, responden 404."""

from django.urls import path

from evaluon.second_pass import views_proposal

urlpatterns = [
    path("propuesta/<int:proposal_id>/aceptar/", views_proposal.accept, name="propuesta_aceptar"),
    path("propuesta/<int:proposal_id>/rechazar/", views_proposal.reject,
         name="propuesta_rechazar"),
]
