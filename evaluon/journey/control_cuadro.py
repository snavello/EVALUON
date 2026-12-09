"""Los controles de los números del Cuadro de cumplimiento (feature 031, T-446; REQ-225, REQ-226, REQ-231).

Se suman a los de `control.py` (`@control`): cada número que muestra el cuadro (los chips de estado, los de
causa, las celdas que cuenta cada filtro y los requisitos de cada grupo) contra su detalle, que sale de la
cuenta única (`cuenta.filas`) o de la matriz, contado por otro camino. El cuadro se dibuja como en la
pantalla (sin sesión; el usuario ya viene identificado). Solo imprimen cantidades.
"""

import re

from django.test import RequestFactory

from evaluon.journey import cuenta as cuentas
from evaluon.journey.control import Resultado, control

PANTALLA = "Cuadro de cumplimiento"
_CHIP = re.compile(r'<a class="rv-chip" href="[^"]*"[^>]*>(.*?) \((\d+)\)</a>', re.S)
# Las cuatro formas de `views.cuadro.cuantos`: «14 requisitos», «5 de 14 requisitos», «14 de 15 (1 no se evalúa
# contra las ofertas)» y «5 de 14 que se evalúan (…)». En todas se toma el total que se evalúa (T-456).
_GRUPO = re.compile(r'class="cu-gl">[^·<]+· (?:\d+ de (\d+) que se eval|(\d+) de \d+ \(|(?:\d+ de )?(\d+) requisito)')


def grupos_de(html):
    """Los requisitos que se evalúan de cada grupo, leídos del rótulo del grupo en la página."""
    return [int(next(n for n in found if n)) for found in _GRUPO.findall(html)]
_NOMBRE_A_ESTADO = {**{n: e for e, n in cuentas.NOMBRES.items()},
                    cuentas.NOMBRES_EXTRA[cuentas.PROPUESTOS]: cuentas.PROPUESTOS}


def _html(c, **consulta):
    """El HTML del cuadro con esa consulta, dibujado como lo hace la pantalla."""
    from evaluon.journey.views import cuadro

    request = RequestFactory().get("/", consulta)
    request.user = c.user
    request.session = {}
    return cuadro.cuadro(request, c.procedure.pk).content.decode()


def _chips(html, rotulo):
    """`[(nombre, n)]` de la fila de chips que empieza con ese rótulo («Estado:» o «Causa:»)."""
    inicio = html.find(f'<span class="rv-filtro-rot">{rotulo}</span>')
    if inicio < 0:
        return []
    return [(nombre, int(n)) for nombre, n in _CHIP.findall(html[inicio:html.index("</nav>", inicio)])]


@control
def cuadro_filtros(c):
    """REQ-225, REQ-231: cada chip de estado del cuadro contra las filas de la cuenta."""
    for nombre, n in _chips(_html(c), "Estado:"):
        estado = _NOMBRE_A_ESTADO.get(nombre)
        filas = len(cuentas.filas(c.cuenta, None, estado))
        yield Resultado(PANTALLA, f"Filtro: {nombre}", n, filas)


@control
def cuadro_causas(c):
    """REQ-225, REQ-231: en «Para revisar» y «Espera un documento», la suma de las causas es el número del
    estado y el chip del estado es el de la cuenta."""
    for estado in (cuentas.REVISAR, cuentas.ESPERA):
        html = _html(c, estado=estado)
        causas = _chips(html, "Causa:")
        yield Resultado(PANTALLA, f"Causas de {cuentas.NOMBRES[estado]}: todas", causas[0][1] if causas else 0,
                        c.cuenta.totales[estado])
        yield Resultado(PANTALLA, f"Causas de {cuentas.NOMBRES[estado]}: suma",
                        sum(n for _, n in causas[1:]), c.cuenta.totales[estado])


@control
def cuadro_celdas_por_filtro(c):
    """REQ-225, REQ-231: la cantidad de celdas que dibuja el cuadro como del filtro es el número del filtro."""
    for estado in (*cuentas.ESTADOS, cuentas.PROPUESTOS):
        dibujadas = _html(c, estado=estado).count('data-coincide="1"')
        yield Resultado(PANTALLA, f"Celdas dibujadas: {(cuentas.NOMBRES | cuentas.NOMBRES_EXTRA)[estado]}",
                        dibujadas, len(cuentas.filas(c.cuenta, None, estado)))


@control
def cuadro_grupos(c):
    """REQ-225, REQ-231: la suma de los requisitos de los grupos es la de los que se evalúan."""
    if not c.cuenta.ofertas:
        return  # sin ofertas el cuadro no dibuja la tabla: no hay grupos que controlar (T-449)
    grupos = grupos_de(_html(c))
    yield Resultado(PANTALLA, "Requisitos de los grupos", sum(grupos), c.cuenta.requisitos.se_evaluan)
