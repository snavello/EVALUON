"""Comando `proponer_normas_citadas`: llena los artículos que citan los requisitos de un BORRADOR
de la matriz (REQ-238; T-467; P6). Es el camino para una versión nueva abierta sobre una matriz
validada, que no tiene propuesta propia: reconoce en el texto de cada requisito «artículo N,
inciso x» de una norma con número y año, lo resuelve contra la base de normativa vigente a la fecha
de autorización del procedimiento y lo guarda en `Requirement.norm_citations`.

Rol: operador o evaluador de la Comisión. Recibe el número del procedimiento y `--usuario`; la
clave se pide por teclado. Sin `--numero-version` toma el borrador abierto. Una versión validada o
descartada no se toca: se niega y se abre una versión nueva. Se puede repetir: recalcula y no
duplica, y no pisa una cita que la Comisión ya quitó. Imprime solo cuentas, nunca el texto del
pliego. Deja el hecho `matrix_version` con la acción `normas_citadas`.
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from evaluon.accounts import permissions
from evaluon.accounts.models import CommissionRole
from evaluon.accounts.permissions import RoleRejected
from evaluon.audit import services as audit
from evaluon.audit.models import Channel, EventType, Outcome
from evaluon.tenders.models import MatrixVersion, Procedure, VersionStatus
from evaluon.tenders.proposal import norm_citations

OPERATION = "evaluon.tenders.management.commands.proponer_normas_citadas"


class Command(BaseCommand):
    help = ("Llena los artículos que citan los requisitos de un borrador de la matriz y los "
            "resuelve contra la base de normativa. No toca una versión validada.")

    def add_arguments(self, parser):
        parser.add_argument("procedimiento", help="Número del procedimiento.")
        permissions.add_user_argument(parser)
        parser.add_argument("--numero-version", type=int, default=None,
                            help="Número de la versión de la matriz (por omisión, el borrador "
                                 "abierto).")

    def _version(self, procedure, number):
        versions = procedure.matrix_versions
        if number is None:
            version = versions.filter(status=VersionStatus.DRAFT).order_by("-number").first()
            if version is None:
                raise CommandError(
                    "El procedimiento no tiene un borrador abierto. Una matriz validada no se "
                    "modifica: abra una versión nueva y repita.")
            return version
        try:
            return versions.get(number=number)
        except MatrixVersion.DoesNotExist:
            raise CommandError("El procedimiento no tiene esa versión de la matriz.") from None

    def handle(self, *args, **options):
        user = permissions.authenticate_command(options["usuario"])
        try:
            permissions.require_commission_role(user, CommissionRole.OPERATOR,
                                                operation=OPERATION, channel=Channel.COMMAND)
        except RoleRejected as error:
            raise CommandError(str(error)) from None
        try:
            procedure = Procedure.objects.get(number=options["procedimiento"])
        except Procedure.DoesNotExist:
            raise CommandError("No hay un procedimiento con ese número.") from None
        version = self._version(procedure, options["numero_version"])
        detail = {"procedure": procedure.pk, "version": version.pk,
                  "version_number": version.number, "action": "normas_citadas"}
        if version.status != VersionStatus.DRAFT:
            audit.record(EventType.MATRIX_VERSION, outcome=Outcome.REJECTED,
                         channel=Channel.COMMAND, user=user,
                         detail={**detail, "reason": "version_not_draft"})
            raise CommandError(
                f"La versión {version.number} ya está validada o descartada y no se puede "
                "cambiar: abra una versión nueva.")
        corpus_version = audit.current_corpus_version()
        with transaction.atomic():
            locked = MatrixVersion.objects.select_for_update().get(pk=version.pk)
            if locked.status != VersionStatus.DRAFT:
                raise CommandError("La versión dejó de ser un borrador: no se cambia.")
            stats = norm_citations.fill_version(
                locked, procedure.authorization_date, corpus_version)
            audit.record(EventType.MATRIX_VERSION, outcome=Outcome.OK, channel=Channel.COMMAND,
                         user=user, corpus_version=corpus_version,
                         detail={**detail, "authorization_date":
                                 procedure.authorization_date.isoformat(), **stats})
        states = ", ".join(f"{state} {count}" for state, count in sorted(stats["por_estado"].items()))
        self.stdout.write(
            f"Procedimiento {procedure.number}, versión {version.number} (borrador): "
            f"{stats['requisitos']} requisitos revisados, {stats['requisitos_con_citas']} citan "
            f"artículos de normas con número y año, {stats['citas']} artículos citados"
            + (f" ({states})" if states else "") + f"; {stats['cambiados']} requisitos "
            "actualizados. Versión de la normativa " + f"{corpus_version}.")
