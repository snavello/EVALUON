"""Rutas de la segunda pasada (feature 030). Las de la pantalla de autorización y las de la
propuesta viven cada una en su archivo (`urls_authorize.py`, T-431; `urls_proposal.py`, T-432; las de la segunda lectura de los «Cumple» en `urls_reading.py`, T-484)."""

from django.urls import include, path

from evaluon.second_pass import urls_authorize, urls_proposal, urls_reading

app_name = "second_pass"

urlpatterns = [
    path("", include(urls_authorize.urlpatterns)),
    path("", include(urls_proposal.urlpatterns)),
    path("", include(urls_reading.urlpatterns)),
]
