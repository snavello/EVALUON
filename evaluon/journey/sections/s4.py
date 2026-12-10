"""Sección 4, Evaluación y dictamen (plan 014). Insumo: las etapas de evaluación y de matriz de
evaluación."""

from django.urls import reverse

from evaluon.accounts.models import CommissionRole

KEY = "evaluacion"
LABEL = "Evaluación y dictamen"
SLUG = "evaluacion"
STAGE_KEYS = ("evaluacion", "matriz_evaluacion")
# El orden de los mosaicos y de los bloques de la pestaña (plan 017, maqueta aprobada): primero el
# resultado de la propuesta (resultado por oferta, no cumple, los tres sin determinar por su causa
# y cumplimiento por tipo), después descartes, el informe, el dictamen y exportar. `s4_preguntas` ya no tiene mosaico
# propio (feature 025, T-378): dibuja la lista «Por hacer», el detalle del mosaico «Por hacer».
TEMA_KEYS = ("s4_propuesta", "s4_descartes", "s4_preguntas", "s4_informe", "s4_dictamen",
             "s4_exportar")


def legacy_links(procedure):
    return [("Matriz de evaluación", reverse("expedientes:evaluacion", args=[procedure.pk]))]


def upload_url(procedure, user=None):
    """«Subir archivo» del encabezado lleva a un formulario que quien lo toca puede usar, en esta
    misma pestaña: el evaluador, a la subida del informe técnico del área (T-209); el operador,
    que no sube el informe, a la subida del dictamen (T-227)."""
    anchor = ("#s4-informe"
              if getattr(user, "commission_role", "") == CommissionRole.EVALUATOR
              else "#dictamen-subir")
    return reverse("expedientes:evaluacion", args=[procedure.pk]) + anchor


def tiles(section, user, procedure, contexts):
    """Los mosaicos «Segunda lectura» (feature 030, T-431) y «Segunda lectura de los «Cumple»» (feature
    033, T-484): con su función apagada no se dibuja (REQ-221). La pantalla es de `second_pass/views_authorize.py`; se importa al usarla (evita
    importaciones circulares con los temas)."""
    from evaluon.second_pass import views_authorize, views_reading
    found = [views_authorize.tile(user, procedure), views_reading.tile(user, procedure)]
    return [tile for tile in found if tile is not None]


def details(section, user, procedure, contexts):
    from evaluon.second_pass import views_authorize, views_reading
    return views_authorize.details(user, procedure) + views_reading.details(user, procedure)
