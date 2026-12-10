"""Manejadores de la cola de la segunda pasada (plan 030, «Componentes»).

`tenders.jobs.HANDLERS` los nombra por su ruta. Importan `classify` y `run` recién al llamarse,
para que la cola pueda registrarlos sin importar esos módulos al arrancar. Hasta T-426 y T-428
levantan `NotImplementedError`. `run_second_reading` (T-483) es el de la segunda lectura de los «Cumple».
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
    # Más los documentos que citan los «Cumple» vigentes (T-483): la segunda lectura necesita su clase
    # antes de poder mostrarlos. Si ya tienen clase, no se usa el motor local para ellos.
    cited = {} if job.procedure is None else classify.cited_by_offer(job.procedure)
    return classify.run_classify_documents(job, offers=offers, cited=cited)


def run_second_pass(job):
    """Manejador de `second_pass` (ADR-0100)."""
    try:
        from evaluon.second_pass import run
    except ImportError as error:
        raise NotImplementedError("La segunda pasada todavía no existe (T-428).") from error
    return run.run_second_pass(job)


def run_second_reading(job):
    """Manejador de `second_reading` (ADR-0107, ADR-0108; T-483): la segunda lectura externa de los
    «Cumple» que autorizó un evaluador. Lo atiende solo el servicio con salida."""
    from evaluon.second_pass import reading_run

    return reading_run.run_second_reading(job)
