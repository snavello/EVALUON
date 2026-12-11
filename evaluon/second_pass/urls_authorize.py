"""Rutas de la pantalla «Segunda lectura» (REQ-216, REQ-221; T-431). Casi todas reciben formularios (POST) y
vuelven a la pantalla; `estado` es un GET de solo lectura (T-504); con la función apagada responden 404."""

from django.urls import path

from evaluon.second_pass import views_authorize as views

urlpatterns = [
    path("<int:procedure_id>/preparar/", views.prepare, name="preparar"),
    path("<int:procedure_id>/ver/", views.see, name="ver"),
    path("<int:procedure_id>/autorizar/", views.authorize_view, name="autorizar"),
    path("<int:procedure_id>/estado/", views.state_view, name="estado"),
]
