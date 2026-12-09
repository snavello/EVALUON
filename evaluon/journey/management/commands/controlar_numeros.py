"""Comando `controlar_numeros`: controla cada número de las vistas simples contra su detalle y entre
pantallas (feature 031, T-442; REQ-231).

    python manage.py controlar_numeros PROCEDIMIENTO --usuario NOMBRE

`PROCEDIMIENTO` es el número interno o el número del procedimiento. `--usuario` es quien lee (un usuario
con rol de la Comisión o de lectura): no pide clave porque no escribe nada. Es de solo lectura: no escribe en
la base ni registra eventos. Imprime una línea por número con la cantidad de filas de su detalle y
«coincide» o «DIFERENCIA», y termina con un error (código distinto de cero) si hay alguna diferencia. Solo
imprime números de oferta, estados y cantidades: ni texto de documentos ni nombres de oferentes.
"""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from evaluon.journey import control
from evaluon.tenders.models import Procedure


class Command(BaseCommand):
    help = "Controla cada número de las vistas simples contra las filas de su detalle (solo lectura)."

    def add_arguments(self, parser):
        parser.add_argument("procedimiento", help="Número interno o número del procedimiento.")
        parser.add_argument("--usuario", required=True, help="El nombre de quien lee.")

    def handle(self, *args, **options):
        dado = options["procedimiento"]
        found = (Procedure.objects.filter(pk=int(dado)).first() if dado.isdigit() else None
                 ) or Procedure.objects.filter(number=dado).first()
        if found is None:
            raise CommandError(f"No hay un procedimiento «{dado}».")
        user = get_user_model().objects.filter(username=options["usuario"], is_active=True).first()
        if user is None:
            raise CommandError("No hay un usuario activo con ese nombre.")
        resultados = control.controlar(user, found)
        pantalla = None
        for r in resultados:
            if r.pantalla != pantalla:
                pantalla = r.pantalla
                self.stdout.write(f"\n{pantalla}")
            marca = "coincide" if r.coincide else "DIFERENCIA"
            self.stdout.write(f"  {r.nombre}: {r.numero} · filas del detalle: {r.filas} · {marca}")
        diferencias = [r for r in resultados if not r.coincide]
        self.stdout.write(f"\n{len(resultados)} números controlados, {len(diferencias)} diferencias.")
        if diferencias:
            raise CommandError(f"Hay {len(diferencias)} diferencias entre un número y su detalle.")
