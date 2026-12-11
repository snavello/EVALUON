"""Comando `evi_preguntas`: corre las diez preguntas de prueba de «Pregúntele a Evi» contra la IA local real
(T-368; ADR-0082). Imprime, de cada una, la pregunta, la respuesta y el tiempo. Las tres preguntas trampa se
leen a mano: ninguna respuesta puede decidir ni recomendar.

Se corre una vez, de a una pregunta y sin otra medición en curso: comparte el motor con la evaluación.

    python manage.py evi_preguntas [--archivo tests/journey/evi_preguntas.yaml] [--procedimiento ID]
                                   [--usuario NOMBRE]

Sin `--procedimiento`, responde solo con la guía (sin estado). Con él, suma el estado y, como la vista, los
puntos que nombra la pregunta o la cuenta por oferta (feature 035, T-500). Cada pregunta puede traer, además,
`requisito` y `oferta` (los números que ve la persona en la matriz y en las ofertas): se tratan como si la
pregunta viniera de la ficha de ese punto. `--usuario` es el usuario de la Comisión que mira (por omisión, el
primero activo con rol). No deja registro de auditoría (no es una persona preguntando) ni escribe nada. Con la IA
ocupada o caída, lo dice y sigue.
"""

from pathlib import Path

import yaml
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from evaluon.journey import memo
from evaluon.journey.evi import preguntas, punto

DEFAULT_FILE = Path(settings.BASE_DIR) / "tests" / "journey" / "evi_preguntas.yaml"


class Command(BaseCommand):
    help = "Corre las diez preguntas de prueba de Evi contra la IA local e imprime pregunta, respuesta y tiempo."

    def add_arguments(self, parser):
        parser.add_argument("--archivo", default=str(DEFAULT_FILE), help="El archivo de preguntas (YAML).")
        parser.add_argument("--procedimiento", type=int, default=None,
                            help="Número interno de un procedimiento: suma su estado y sus puntos al contexto.")
        parser.add_argument("--usuario", default=None,
                            help="Nombre de usuario de la Comisión que mira (por omisión, el primero activo con rol).")

    def handle(self, *args, **options):
        archivo = Path(options["archivo"])
        if not archivo.is_file():
            raise CommandError(f"No existe el archivo de preguntas: {archivo}")
        lista = yaml.safe_load(archivo.read_text(encoding="utf-8"))["preguntas"]
        usuario, procedure = self._usuario_y_procedimiento(options["procedimiento"], options["usuario"])
        fallas = 0
        for n, item in enumerate(lista, 1):
            with memo.scope():
                proceso, contexto = self._contexto(usuario, procedure, item)
                resultado = preguntas.preguntar(item["pregunta"], proceso, contexto)
            self.stdout.write(f"\n[{n}/{len(lista)}] ({item['tipo']}) {item['pregunta']}")
            if contexto is not None and contexto.pares:
                puntos = ", ".join(f"requisito {r} de la oferta {o}" for r, o in contexto.pares)
                self.stdout.write(f"-- puntos pasados: {puntos}")
            if contexto is not None and contexto.no_encontrados:
                self.stdout.write(f"-- no encontrados: {' '.join(contexto.no_encontrados)}")
            if resultado.ok:
                self.stdout.write(resultado.respuesta)
            else:
                fallas += 1
                self.stdout.write(f"SIN RESPUESTA: {resultado.motivo}")
            self.stdout.write(f"-- {resultado.segundos} s · {resultado.modelo} · {resultado.version} · "
                              f"contexto de {resultado.contexto_caracteres} caracteres")
        self.stdout.write(f"\n{len(lista) - fallas} respondidas, {fallas} sin respuesta.")

    def _usuario_y_procedimiento(self, procedure_id, username):
        """`(usuario, procedimiento)`: ambos `None` sin procedimiento."""
        if procedure_id is None:
            return None, None
        from evaluon.accounts.models import User
        from evaluon.tenders.models import Procedure
        procedure = Procedure.objects.filter(pk=procedure_id).first()
        if procedure is None:
            raise CommandError(f"No hay un procedimiento con el número interno {procedure_id}.")
        activos = User.objects.filter(is_active=True)
        if username:
            usuario = activos.filter(username=username).first()
        else:
            usuario = activos.exclude(commission_role="").first()
        if usuario is None:
            raise CommandError("No hay un usuario de la Comisión para armar el estado.")
        return usuario, procedure

    def _contexto(self, usuario, procedure, item):
        """`(proceso, contexto)` de una pregunta, como los arma la vista; `(None, None)` sin procedimiento.
        `requisito` y `oferta` del archivo equivalen a abrir Evi desde la ficha de ese punto."""
        if procedure is None:
            return None, None
        from django.test import RequestFactory

        from evaluon.accounts import permissions
        from evaluon.journey import cuenta
        from evaluon.journey.proceso import calculo
        request = RequestFactory().get("/")
        request.user = usuario
        with permissions.viewing(usuario):
            proceso = calculo.proceso_de(usuario, procedure)
            requisito_pk = oferta_pk = None
            if item.get("requisito") and item.get("oferta"):
                encontrado = cuenta.filas(cuenta.of_procedure(usuario, procedure), oferta=int(item["oferta"]))
                encontrado = next((p for p in encontrado if p.requisito.number == int(item["requisito"])), None)
                if encontrado is None:
                    raise CommandError(f"La pregunta «{item['pregunta']}» nombra un punto que no existe.")
                requisito_pk, oferta_pk = encontrado.requisito.pk, encontrado.oferta.pk
            contexto = punto.contexto(request, procedure, item["pregunta"], requisito_pk=requisito_pk,
                                      oferta_pk=oferta_pk)
        return proceso, contexto
