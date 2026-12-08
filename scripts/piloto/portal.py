"""Carga del Portal desde las paginas guardadas del caso-00 (runbook, paso 8).

Hace lo que haria un usuario en pantalla (registrar el enlace, explorar, aprobar todo), pero con
el transporte de paginas guardadas de `evaluon.portal.evaluation.ReplayTransport` en lugar de
`portal_worker` (el entorno no tiene salida a internet), y deja los datos cargados (la medicion
`medir_portal` los deshace). Todo por los servicios del sistema; no escribe en la base por fuera
de ellos. Uso (desde comun.sh): pyscript portal.py USUARIO
"""
import os
import sys

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "evaluon.settings")
django.setup()

from evaluon.accounts import permissions  # noqa: E402
from evaluon.audit.models import Channel  # noqa: E402
from evaluon.portal.evaluation import ReplayTransport, _confirmations  # noqa: E402
from evaluon.portal.models import ItemState, PortalItem  # noqa: E402
from evaluon.portal.services import approval, explore, links  # noqa: E402
from evaluon.tenders import jobs  # noqa: E402
from evaluon.tenders.models import PORTAL_JOB_KINDS, JobKind  # noqa: E402

user = permissions.authenticate_command(sys.argv[1])
transport = ReplayTransport("/app/corpus/casos/caso-00/portal")
link = links.register_link(user, transport.process_url, channel=Channel.COMMAND)
print("enlace", link.pk, "registrado; pedido de exploracion en cola")

# Lo que hace `portal_worker`: toma el pedido y lo atiende; aca con las paginas guardadas.
job = jobs.claim(kinds=PORTAL_JOB_KINDS)
assert job is not None and job.kind == JobKind.PORTAL_EXPLORE and job.target_id == link.pk, job
try:
    explore.run_explore(job, client=transport.client())
except Exception as error:  # noqa: BLE001
    jobs.fail(job, f"{type(error).__name__}: {error}")
    raise
jobs.finish(job)
proposal = link.proposals.filter(job=job).first()
print("propuesta", proposal.pk, "anomalias:", len(proposal.anomalies))
for a in proposal.anomalies:
    print("  anomalia:", a)
by_kind = {}
for item in proposal.items.all():
    by_kind[item.kind] = by_kind.get(item.kind, 0) + 1
print("items propuestos por tipo:", by_kind)
print("pedidos no guardados:", sorted(set(transport.missing)))

conf = _confirmations(proposal)  # fecha candidata del procedimiento; circulares como aclaratorias
print("confirmaciones aplicadas:", {k: list(v) for k, v in conf.items()})
results = approval.approve_all(user, link.pk, confirmations=conf, channel=Channel.COMMAND)
states = {}
for r in results:
    states[r.result] = states.get(r.result, 0) + 1
print("resultado de aprobar todo:", states)
for r in results:
    if r.result in ("fallido", "pendiente"):
        print("  ", r.item.kind, r.result, r.reason)
print("estado final de los items:", {
    s: PortalItem.objects.filter(state=s).count() for s in ItemState.values})
