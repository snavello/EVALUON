"""Pide la evaluacion de todas las ofertas del procedimiento (runbook, paso 12): lo que hace el
boton «Evaluar todas las ofertas» (`evaluon.assessment.services.matrix.request_all`). El pedido
queda en la cola y lo atiende el `worker` del piloto con el motor de generacion; no corre aca.
Uso (desde comun.sh): pyscript evaluar-pedir.py USUARIO NUMERO_DEL_PROCEDIMIENTO"""
import os
import sys

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "evaluon.settings")
django.setup()

from evaluon.accounts import permissions  # noqa: E402
from evaluon.assessment.services import evaluate  # noqa: E402
from evaluon.assessment.services import matrix as assessment_matrix  # noqa: E402
from evaluon.audit.models import Channel  # noqa: E402
from evaluon.tenders.models import Procedure  # noqa: E402

user = permissions.authenticate_command(sys.argv[1])
procedure = Procedure.objects.get(number=sys.argv[2])
try:
    requested, without = assessment_matrix.request_all(user, procedure, channel=Channel.COMMAND)
except evaluate.EvaluationRefused as error:
    sys.exit(f"No se pudo pedir la evaluacion: {error}")
print("pedido", requested.job.pk, "solicitud", requested.request.pk,
      "ofertas:", len(requested.request.offers), "requisitos:", "todos" if requested.request.requirements is None else len(requested.request.requirements),
      "ofertas sin documentos que quedaron afuera:", len(without))
