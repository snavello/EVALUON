"""Comando `procesar_segunda_pasada`: atiende los pedidos `second_pass` de la cola (plan 030,
«Componentes»; ADR-0099, REQ-216, REQ-221). Lo corre el servicio `segunda_pasada_worker`, el
único con salida a internet y con la clave del proveedor (después del `portal_worker`, que no la
tiene).

Igual que `procesar_pedidos` y `procesar_portal`, pero solo de los tipos `SECOND_PASS_JOB_KINDS`:
al arrancar pasa a `failed` "interrumpido" solo los suyos que quedaron `running`, y no toma nunca un
pedido del `worker`. Con la cola vacía espera `WORKER_POLL_SECONDS`; con `--hasta-vaciar` termina
cuando no quedan pedidos en espera.

No toma ningún pedido, ni toca los que quedaron en curso, si la función está apagada
(`EXTERNAL_ENABLED` falso o la etapa `relectura` en `local`) o si falta la clave del proveedor en
el entorno: lo dice en una línea y espera (con `--hasta-vaciar`, termina). Nunca imprime la clave
ni variables de entorno. La orden de detenerse corta el pedido en curso, que queda `failed`
"interrumpido", y termina. Solo traduce y llama a `evaluon.tenders.jobs`.
"""

import os
import signal
import time

from django.conf import settings
from django.core.management.base import BaseCommand

from evaluon.tenders import jobs
from evaluon.tenders.models import SECOND_PASS_JOB_KINDS

STAGE = "relectura"
KEY_ENV = "ANTHROPIC_API_KEY"


def _stop(signum, frame):
    raise SystemExit(0)


def why_off():
    """Por qué no se atiende nada, en una frase sin datos del entorno; `None` si se puede."""
    if not settings.EXTERNAL_ENABLED:
        return "el uso externo está apagado (EXTERNAL_ENABLED)"
    if settings.EXTERNAL_STAGES.get(STAGE) != "externo":
        return "la etapa de la segunda lectura está en local"
    if not os.environ.get(KEY_ENV, "").strip():
        return "falta la clave del proveedor en el entorno del servicio"
    return None


class Command(BaseCommand):
    help = "Atiende los pedidos de la segunda pasada externa (solo con la función encendida y la clave)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--hasta-vaciar",
            action="store_true",
            help="Termina cuando no quedan pedidos en espera, en lugar de seguir esperando.",
        )

    def handle(self, *args, **options):
        previous = signal.signal(signal.SIGTERM, _stop)
        try:
            self._loop(options["hasta_vaciar"])
        except (KeyboardInterrupt, SystemExit):
            self._say("Detenido.")
        finally:
            signal.signal(signal.SIGTERM, previous)

    def _loop(self, until_empty):
        reason = why_off()
        if reason:
            self._say(f"Segunda pasada sin atender pedidos: {reason}.")
            while not until_empty:
                time.sleep(settings.WORKER_POLL_SECONDS)
            return
        interrupted = jobs.fail_interrupted(kinds=SECOND_PASS_JOB_KINDS)
        if interrupted == 1:
            self._say("1 pedido interrumpido pasó a fallido.")
        elif interrupted:
            self._say(f"{interrupted} pedidos interrumpidos pasaron a fallidos.")
        self._say("Esperando pedidos de la segunda pasada.")
        while True:
            job = jobs.run_next(kinds=SECOND_PASS_JOB_KINDS)
            if job is not None:
                line = f"Pedido {job.pk} ({job.kind}): {job.status}"
                self._say(f"{line}. {job.error}" if job.error else f"{line}.")
            elif until_empty:
                return
            else:
                time.sleep(settings.WORKER_POLL_SECONDS)

    def _say(self, text):
        self.stdout.write(text)
        self.stdout.flush()
