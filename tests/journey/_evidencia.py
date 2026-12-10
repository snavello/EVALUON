"""Ayuda de los tests (T-492): la evidencia de un resultado, la que hoy exigen `por_hacer` y `opinion`."""

from evaluon.assessment import inclination


def evidencia(result):
    """`inclination.Evidence` de `result` leída de lo guardado (una consulta); sin inclinación si el
    resultado no está guardado (un resultado de mentira)."""
    if getattr(result, "pk", None) is None or getattr(result, "run_id", None) is None:
        return inclination.Evidence()
    return inclination.of_results([result])[result.pk]


def de_celdas(*results):
    """`{id del resultado: Evidence}` de varios resultados guardados, como `PorHacer.evidencias`."""
    return inclination.of_results([r for r in results if r is not None])


def paso_de_lectura(caso, result, archivo, frase, *, respuesta="cumple", grupo=0, citas=1):
    """T-496: el paso de lectura guardado que hace «probable» a un punto: el grupo `grupo` concluyó `respuesta`
    con `citas` cita(s) ubicada(s) en `archivo`, donde está `frase` (la primera). Datos de la oferta de prueba
    (`caso`, de `tests/journey/test_opinion_028.py`); la forma es la que guarda `evaluate.py`."""
    from evaluon.assessment import models as am
    from tests.journey.test_opinion_028 import doc, pagina

    lectura = doc(caso, archivo).readings.get()
    inicio = lectura.canonical_text.index(frase)
    cita = {"documento": doc(caso, archivo).pk, "pagina": pagina(caso, archivo, frase),
            "inicio": inicio, "fin": inicio + len(frase), "fragmento_inicio": inicio,
            "fragmento_fin": inicio + len(frase)}
    return am.Step.objects.create(
        run=result.run, offer=result.offer, requirement=result.requirement, purpose="grupo",
        group_index=grupo, documents=[],
        parsed={"resultado": respuesta, "resultado_derivado": respuesta,
                "citas_ubicadas": [cita] * citas, "citas_portal": [], "condiciones": []})
