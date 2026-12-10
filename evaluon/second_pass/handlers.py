"""Manejadores de la cola de la segunda pasada (plan 030, «Componentes»; plan 033).

`tenders.jobs.HANDLERS` los nombra por su ruta. Los atiende `segunda_pasada_worker`, el servicio con salida,
y hay DOS etapas con salida, cada una con su tipo de pedido:

- `second_pass` (`run_second_pass`): la relectura de los puntos sin determinar (etapa `relectura`).
- `second_reading` (`run_second_reading`): la segunda lectura de los «Cumple» (etapa `verificador`). Solo
  envía lo que un evaluador autorizó en pantalla, con su lista de puntos y el tope de gasto.

`classify_documents` (`run_classify_documents`) usa el motor local y no sale nada de acá. Los manejadores
importan `classify` y `run` recién al llamarse, para que la cola pueda registrarlos sin importar esos módulos
al arrancar.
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
    """Manejador de `second_pass` (ADR-0100): la relectura de los puntos pendientes, primera etapa con salida."""
    try:
        from evaluon.second_pass import run
    except ImportError as error:
        raise NotImplementedError("La segunda pasada todavía no existe (T-428).") from error
    return run.run_second_pass(job)


def run_second_reading(job):
    """Manejador de `second_reading` (ADR-0107, ADR-0108; T-483): la segunda lectura externa de los
    «Cumple» que autorizó un evaluador en pantalla, segunda etapa con salida. Lo atiende solo el servicio con
    salida; sin la autorización no envía nada."""
    from evaluon.second_pass import reading_run

    return reading_run.run_second_reading(job)
