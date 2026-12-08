"""Revision y validacion NEUTRA de la matriz propuesta (runbook, paso 10). Regla, aplicada tal cual:
  1. Se confirma todo requisito que el sistema propuso: los firmes (`propuesto`) y los sugeridos
     (se pasan a requisito con `accept_suggestion` y se confirman). No se quita ni se agrega ninguno.
  2. Cada tramo pendiente de revision se resuelve «revisado, sin requisitos» (`resolve_pending`),
     la opcion que no agrega filas.
  3. La consecuencia de cada requisito es la que el sistema propone (la primera opcion de origen
     sistema que no sea «no determinada»); si no propone ninguna, «El pliego no indica
     consecuencia» (sin_consecuencia).
  4. Se valida con `validation.validate`. Cualquier otra decision que pida el sistema detiene el guion.
Uso (desde comun.sh): pyscript matriz-validar.py USUARIO NUMERO_DEL_PROCEDIMIENTO
"""
import json
import os
import sys

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "evaluon.settings")
django.setup()

from evaluon.accounts import permissions  # noqa: E402
from evaluon.audit.models import Channel  # noqa: E402
from evaluon.tenders.models import (  # noqa: E402
    ConsequenceOrigin, ConsequenceType, MatrixVersion, PendingItem, Procedure,
    Requirement, RequirementState, VersionStatus,
)
from evaluon.tenders.services import consequences, review, suggestions, validation  # noqa: E402

CH = Channel.COMMAND
user = permissions.authenticate_command(sys.argv[1])
procedure = Procedure.objects.get(number=sys.argv[2])
version = procedure.matrix_versions.filter(status=VersionStatus.DRAFT).order_by("-number").first()
if version is None:
    sys.exit("No hay borrador de la matriz.")


def counts():
    out = {}
    for r in Requirement.objects.filter(version=version):
        out[r.state] = out.get(r.state, 0) + 1
    return out


antes = counts()
pend_antes = PendingItem.objects.filter(version=version, resolved_at__isnull=True).count()
print("version", version.number, "estado", version.status, "requisitos al proponer:", antes,
      "| tramos pendientes:", pend_antes)

# 1a. Sugeridos -> requisito (uno por uno, por los servicios)
n_sug = 0
for r in Requirement.objects.filter(version=version, state=RequirementState.SUGERIDO).order_by("number"):
    suggestions.accept_suggestion(user, r.pk, channel=CH)
    n_sug += 1
print("sugeridos pasados a requisito:", n_sug)

# 2. Tramos pendientes -> sin requisitos
n_pend = 0
for p in PendingItem.objects.filter(version=version, resolved_at__isnull=True).order_by("id"):
    review.resolve_pending(user, p.pk, channel=CH)
    n_pend += 1
print("tramos pendientes resueltos como «no es un requisito»:", n_pend)

# 1b. Confirmar todo lo propuesto
ids = list(Requirement.objects.filter(version=version, state=RequirementState.PROPUESTO)
           .order_by("number").values_list("pk", flat=True))
review.confirm(user, ids, channel=CH)
print("requisitos confirmados:", len(ids))

# 3. Consecuencias
elegidas = {}
for r in Requirement.objects.filter(version=version).exclude(state=RequirementState.QUITADO).order_by("number"):
    propuestas = [c for c in r.consequences.order_by("id")
                  if c.origin == ConsequenceOrigin.SISTEMA
                  and c.consequence_type != ConsequenceType.NO_DETERMINADA]
    if propuestas:
        c = consequences.choose(user, r.pk, option=propuestas[0].pk, channel=CH)
        how = "propuesta del sistema"
    else:
        c = consequences.choose(user, r.pk, consequence_type=ConsequenceType.SIN_CONSECUENCIA.value, channel=CH)
        how = "sin_consecuencia (el sistema no propuso ninguna)"
    elegidas.setdefault((c.consequence_type, how), 0)
    elegidas[(c.consequence_type, how)] += 1
print("consecuencias elegidas:", {f"{k[0]} / {k[1]}": v for k, v in elegidas.items()})

# 4. Validar
validated = validation.validate(user, version.pk, channel=CH)
print("validada: version", validated.number, validated.status, "el", validated.validated_at)
print("estados finales:", counts())
