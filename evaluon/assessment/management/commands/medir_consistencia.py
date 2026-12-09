"""Comando `medir_consistencia`: cuenta qué requisitos dan un resultado distinto entre ofertas por la
forma de decidir del sistema y por cuál causa del ADR-0104 (spec 032; plan 032, «Medición»; T-461).

Solo lectura: no escribe nada en la base y no pide usuario ni clave (no deja ni el hecho de ingreso).
Imprime cifras y claves (número de requisito, número de oferta, causa), nunca texto de documentos ni
nombres de oferentes. Toda la lógica está en `evaluon.assessment.consistency`.

- `--procedimiento`: número del procedimiento.
- `--pedido`: id del pedido de evaluación a medir; sin él, la corrida vigente (la versión más nueva
  de la matriz y, de cada par, la evaluación más reciente).
- `--partida`: id del pedido de la corrida de partida; si se da, compara punto por punto contra lo
  medido, por número de requisito y de oferta (los ids cambian con la versión nueva de la matriz).
"""

from django.core.management.base import BaseCommand, CommandError

from evaluon.assessment import consistency
from evaluon.assessment.grounds import NORM_UNIT_MAX_CHARS
from evaluon.tenders.models import Procedure


class Command(BaseCommand):
    help = "Cuenta por causa los requisitos que difieren entre ofertas (solo lectura)."

    def add_arguments(self, parser):
        parser.add_argument("--procedimiento", required=True, help="Número del procedimiento.")
        parser.add_argument("--pedido", type=int, default=None,
                            help="Id del pedido de evaluación a medir (por omisión, el vigente).")
        parser.add_argument("--partida", type=int, default=None,
                            help="Id del pedido de la corrida de partida, para comparar.")

    def handle(self, *args, **options):
        try:
            procedure = Procedure.objects.get(number=options["procedimiento"])
        except Procedure.DoesNotExist:
            raise CommandError("No hay un procedimiento con ese número.") from None

        points, texts = consistency.snapshot(procedure, options["pedido"])
        if not points:
            raise CommandError("No hay resultados guardados para medir.")
        cites, unnamed = consistency.article_requirements(texts)
        report = consistency.build_report(points, set(cites))

        label = f"pedido {options['pedido']}" if options["pedido"] else "vigente"
        lines = [f"Procedimiento {procedure.number}; corrida {label}."]
        lines += consistency.render(report, label=label)

        lines.append(f"[{label}] nombres de norma sin número junto a un artículo: {unnamed}")
        from evaluon.assessment import verifier

        lines.append(f"[{label}] etapa del verificador externo en el entorno ahora: "
                     f"{'activa' if verifier.enabled() else 'apagada'}")
        for number, article, inciso, norm_number, year, state, length in consistency.unit_lengths(
                cites):
            where = f"artículo {article}" + (f" inciso {inciso}" if inciso else "")
            size = state
            if length is not None:
                size += (f", {length} caracteres, "
                         + ("alcanza" if length <= NORM_UNIT_MAX_CHARS else "NO alcanza")
                         + f" con el tope de {NORM_UNIT_MAX_CHARS}")
            lines.append(f"[{label}] requisito {number}: {where} de la norma "
                         f"{norm_number}/{year}: {size}")
        counts = consistency.commission_counts(procedure)
        lines.append(f"[{label}] decisiones de la Comisión sobre el procedimiento: "
                     f"{counts['decisiones']}; respuestas: {counts['respuestas']}")
        lines.append(f"[{label}] página del Portal guardada: "
                     f"{'sí' if consistency.portal_page_saved(procedure) else 'no'}")

        if options["partida"] is not None:
            base, _ = consistency.snapshot(procedure, options["partida"])
            if not base:
                raise CommandError("La corrida de partida no tiene resultados.")
            lines += consistency.render_compare(consistency.compare(base, points))
        self.stdout.write("\n".join(lines))
