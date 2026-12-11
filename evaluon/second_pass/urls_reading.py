"""Rutas de la pantalla «Segunda lectura de los «Cumple»» (REQ-241, REQ-242; plan 033, pieza F; T-484). Casi todas
reciben formularios (POST, con el CSRF de Django) y vuelven a la pantalla; `estado` es un GET de solo lectura; con la función apagada responden
404."""

from django.urls import path

from evaluon.second_pass import views_reading as views

urlpatterns = [
    path("<int:procedure_id>/lectura/preparar/", views.prepare, name="lectura_preparar"),
    path("<int:procedure_id>/lectura/ver/", views.see, name="lectura_ver"),
    path("<int:procedure_id>/lectura/autorizar/", views.authorize_view, name="lectura_autorizar"),
    path("<int:procedure_id>/lectura/reintentar/", views.retry_view, name="lectura_reintentar"),
    path("<int:procedure_id>/lectura/estado/", views.state_view, name="lectura_estado"),
]
