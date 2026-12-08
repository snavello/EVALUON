"""Pide la propuesta de la matriz (runbook, paso 10): lo que hace el boton «Proponer matriz».
Uso (desde comun.sh): pyscript matriz-pedir.py USUARIO NUMERO_DEL_PROCEDIMIENTO
El pedido queda en la cola del trabajador, que lo atiende con el motor de generacion."""
import os
import sys

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "evaluon.settings")
django.setup()

from evaluon.accounts import permissions  # noqa: E402
from evaluon.audit.models import Channel  # noqa: E402
from evaluon.tenders.models import Procedure  # noqa: E402
from evaluon.tenders.services import matrix  # noqa: E402

user = permissions.authenticate_command(sys.argv[1])
procedure = Procedure.objects.get(number=sys.argv[2])
requested = matrix.request_matrix(user, procedure, channel=Channel.COMMAND)
print("pedido", requested.job.pk, "corrida", requested.run.pk, "proceso", requested.run.process)
