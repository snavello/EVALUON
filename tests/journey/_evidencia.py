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
