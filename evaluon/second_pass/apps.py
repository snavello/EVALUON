"""Segunda pasada con un modelo externo, autorizada por el evaluador (feature 030)."""

from django.apps import AppConfig


class SecondPassConfig(AppConfig):
    name = "evaluon.second_pass"
    label = "second_pass"
    verbose_name = "Segunda lectura con un modelo externo"
