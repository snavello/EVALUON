"""Comando `completar_requisitos_portal`: completa los «Requisitos mínimos de participación»
de los procedimientos ya cargados desde el Portal (spec 032, REQ-233; ADR-0105).

Toma la página YA guardada del procedimiento (`PortalProcedureData.item.page`), la lee con el
mismo analizador que la carga y completa `PortalProcedureData.requirements`. No sale a
internet: no usa el cliente del Portal. El enlace y la fecha del dato son los de esa página.
Deja un hecho de auditoría con el antes y el después (P6). Si el procedimiento se cargó desde
un documento del pliego (sin ítem del Portal), lo informa y no completa nada. Es idempotente:
si el dato ya es el que la página dice, no cambia nada ni deja otro hecho.
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from evaluon.audit import services as audit
from evaluon.audit.models import Channel, EventType, Outcome
from evaluon.portal.importers import jsonable
from evaluon.portal.models import PortalProcedureData
from evaluon.portal.parsing.pagina import parse_page


class Command(BaseCommand):
    help = ("Completa los requisitos de participación de los procedimientos ya cargados, "
            "leyendo la página del Portal que ya está guardada (sin salir a internet).")

    def add_arguments(self, parser):
        parser.add_argument(
            "--procedimiento", action="append", default=[], metavar="NUMERO",
            help="Número del procedimiento a completar; se puede repetir. Sin esto, todos.")

    def handle(self, *args, **options):
        queryset = PortalProcedureData.objects.select_related("procedure").order_by("pk")
        numbers = options["procedimiento"]
        if numbers:
            queryset = queryset.filter(procedure__number__in=numbers)
            found = {d.procedure.number for d in queryset}
            for number in numbers:
                if number not in found:
                    raise CommandError(f"El procedimiento {number} no tiene datos del Portal.")
        completed = 0
        for data in queryset:
            if self._complete(data):
                completed += 1
        self.stdout.write(f"Completados: {completed}.")

    def _complete(self, data):
        number = data.procedure.number
        if data.item_id is None:
            self.stdout.write(f"{number}: se cargó desde un documento del pliego, sin página "
                              "del Portal guardada; no se completa nada.")
            return False
        with transaction.atomic():
            data = PortalProcedureData.objects.select_for_update(of=("self",)).select_related(
                "item__page").get(pk=data.pk)
            page = data.item.page
            parsed = parse_page(bytes(page.content))
            after = jsonable(parsed.data["requisitos_participacion"])
            before = data.requirements
            if before == after:
                self.stdout.write(f"{number}: ya estaba completo; sin cambios.")
                return False
            data.requirements = after
            data.save(update_fields=["requirements"])
            audit.record(
                EventType.PORTAL_DECISION, outcome=Outcome.OK, channel=Channel.COMMAND,
                detail={"action": "completar_requisitos_portal", "procedure": data.procedure_id,
                        "item": data.item_id, "page_url": page.url,
                        "page_fetched_at": page.fetched_at.isoformat(),
                        "before": before, "after": after})
        estado = "leída" if after["leida"] else "NO se pudo leer completa"
        self.stdout.write(f"{number}: sección {estado}, {len(after['items'])} requisitos "
                          f"(página consultada el {page.fetched_at:%Y-%m-%d}: {page.url}).")
        return True
