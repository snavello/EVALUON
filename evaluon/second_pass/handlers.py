"""Manejadores de la cola de la segunda pasada (plan 030, «Componentes»).

`tenders.jobs.HANDLERS` los nombra por su ruta. Importan `classify` y `run` recién al llamarse,
para que la cola pueda registrarlos sin importar esos módulos al arrancar. Hasta T-426 y T-428
levantan `NotImplementedError`.
"""


def run_classify_documents(job):
    """Manejador de `classify_documents` (ADR-0101)."""
    try:
        from evaluon.second_pass import classify
    except ImportError as error:
        raise NotImplementedError("La clasificación de documentos todavía no existe (T-426).") from error
    from evaluon.audit.models import Channel
    from evaluon.second_pass import eligibility

    # Solo las ofertas con puntos que se pueden consultar (REQ-215): no se gasta motor local en el resto.
    offers = ([] if job.procedure is None else eligibility.offers_with_points(
        job.requested_by, job.procedure, channel=Channel.COMMAND))
    return classify.run_classify_documents(job, offers=offers)


def run_second_pass(job):
    """Manejador de `second_pass` (ADR-0100)."""
    try:
        from evaluon.second_pass import run
    except ImportError as error:
        raise NotImplementedError("La segunda pasada todavía no existe (T-428).") from error
    return run.run_second_pass(job)
