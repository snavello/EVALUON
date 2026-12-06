"""Rutas del recorrido de la 013, bajo `recorrido/` (plan 013, «Rutas»), y las de la aplicación por
secciones, bajo `expedientes/` (plan 014, «Rutas»).

Las pantallas del recorrido redirigen a su sección (T-219). Las
rutas de acción de cada tema las suma `temas.url_patterns()`: después de T-192 nadie vuelve a
tocar este archivo. Lo único propio de este archivo son las que no cuelgan de un procedimiento: las
del alta (`nuevo/`, T-195) y la página de Normativas general (`normativas/`, T-225)."""

from django.urls import include, path

from evaluon.journey import temas
from evaluon.journey.sections import SECTIONS
from evaluon.journey.temas import s1_pliego, s5_normas
from evaluon.journey.views import (avance, bloque, cuadro, evi, index, normativas, nuevo, portada, procedure,
                                   reevaluar, stages)

app_name = "journey"

urlpatterns = [
    path("", index.index, name="index"),
    path("<int:procedure_id>/", procedure.procedure, name="procedure"),
    path("<int:procedure_id>/etapas/", stages.stages, name="stages"),
]

# Se incluye en `evaluon/urls.py` con el espacio de nombres `expedientes`.
# Se incluye en `evaluon/urls.py` con el espacio de nombres `expedientes`.
expedientes_urlpatterns = [
    path("", portada.lista, name="index"),
    path("nuevo/", nuevo.nuevo, name="nuevo"),
    # El alta subiendo el pliego (T-197): las rutas las define el tema s1_pliego.
    path("nuevo/pliego/", include(s1_pliego.draft_urlpatterns)),
    path("nuevo/<int:link_id>/", nuevo.enlace, name="nuevo_enlace"),
    path("nuevo/<int:link_id>/decidir/", nuevo.decidir, name="nuevo_decidir"),
    path("nuevo/<int:link_id>/revisar/", nuevo.revisar, name="nuevo_revisar"),
    path("nuevo/<int:link_id>/dejar-de-seguir/", nuevo.dejar, name="nuevo_dejar"),
    # La normativa no está atada a ningún procedimiento (T-225).
    path("normativas/", normativas.general, name="normativas_general"),
    path("normativas/", include(s5_normas.general_urlpatterns)),
    # Evi (020, T-367): el contenido de su panel se pide al abrirlo; no se calcula con cada página.
    path("evi/", evi.general, name="evi"),
    path("<int:procedure_id>/evi/", evi.procedimiento, name="evi_procedimiento"),
    path("evi/preguntar/", evi.preguntar_general, name="evi_preguntar"),
    path("evi/preguntar/<int:procedure_id>/", evi.preguntar_procedimiento, name="evi_preguntar_procedimiento"),
    path("<int:procedure_id>/", portada.portada, name="portada"),
    path("<int:procedure_id>/barra/", portada.barra, name="barra"),
    path("<int:procedure_id>/fila/", portada.fila, name="fila"),
    path("<int:procedure_id>/ventana/", portada.ventana, name="ventana"),
    path("<int:procedure_id>/avance/", avance.avance, name="avance"),
    # El cuadro de cumplimiento con el panel de la celda (018, T-352).
    path("<int:procedure_id>/cuadro/", cuadro.cuadro, name="cuadro"),
    # Confirmar en bloque los puntos de una oferta (027, T-383): la lista (GET) y la confirmación (POST).
    path("<int:procedure_id>/cuadro/confirmar-en-bloque/<int:offer_id>/", bloque.bloque,
         name="cuadro_bloque"),
    # Volver a evaluar los puntos «No se pudo evaluar» de una oferta (028, T-408): solo POST.
    path("<int:procedure_id>/cuadro/volver-a-evaluar/<int:offer_id>/", reevaluar.reevaluar,
         name="cuadro_reevaluar"),
    # Volver a evaluar un solo punto «No se pudo evaluar», desde su detalle (T-408).
    path("<int:procedure_id>/cuadro/volver-a-evaluar/<int:offer_id>/<int:requirement_id>/",
         reevaluar.punto, name="punto_reevaluar"),
    *[path(f"<int:procedure_id>/{module.SLUG}/", portada.seccion, {"key": module.KEY},
           name=module.KEY) for module in SECTIONS],
    *temas.url_patterns(),
]
