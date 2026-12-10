"""Los controles de los números del detalle del proceso de la portada (feature 031, T-450; REQ-225,
REQ-226, REQ-231): los renglones de los pasos 4 y 6 y las líneas de «Qué se puede hacer ahora», contra la
cuenta única (`journey/cuenta.py`).

Se suman a los de `control.py` (`@control`). La portada se dibuja como en la pantalla (sin sesión; el
usuario ya viene identificado) y se leen los números que se ven, no los que se calcularon: así una
diferencia futura entre el detalle y la cuenta la delata el comando `controlar_numeros`. Solo imprimen
cantidades.
"""

import re
from html import unescape

from django.test import RequestFactory

from evaluon.journey import cuenta as cuentas
from evaluon.journey.control import Resultado, _filas_de_url, control

PANTALLA = "Detalle del proceso (portada)"
_PASO = r'<li class="pr-paso[^"]*" data-pieza="paso" data-paso="{n}">(.*?)</li>'
_DATO = re.compile(r'<p class="pr-dato">(.*?)</p>', re.S)
_ACCION_LI = re.compile(r'<li class="pr-accion[^"]*" data-accion="([^"]+)"[^>]*>(.*?)</li>', re.S)


def _texto(html):
    return unescape(re.sub(r"<[^>]+>", " ", html)).strip()


def _portada(c):
    from evaluon.journey.views import portada

    request = RequestFactory().get("/")
    request.user = c.user
    request.session = {}
    return portada.portada(request, c.procedure.pk).content.decode()


def _dato_del_paso(html, numero):
    paso = re.search(_PASO.format(n=numero), html, re.S)
    dato = _DATO.search(paso.group(1)) if paso else None
    return _texto(dato.group(1)) if dato else ""


def _numero_antes_de(texto, palabra):
    """El número que está justo antes de `palabra` en `texto` (0 si esa parte no está)."""
    hallado = re.search(rf"(\d+) {palabra}", texto)
    return int(hallado.group(1)) if hallado else 0


PALABRAS_PASO_4 = ((cuentas.CUMPLE, r"cumpl"), (cuentas.PROB_CUMPLE, r"probablemente cumpl"),
                   (cuentas.NO_CUMPLE, r"no cumpl"), (cuentas.PROB_NO_CUMPLE, r"probablemente no cumpl"),
                   (cuentas.NO_APLICA, r"no aplic"), (cuentas.REVISAR, r"para revisar"),
                   (cuentas.ESPERA, r"espera"))


@control
def detalle_paso_4(c):
    """REQ-225, REQ-249: el renglón del paso 4 dice los siete estados con los números de la cuenta (los dos
    probables solo cuando los hay: sin ellos el renglón no los nombra, y el control espera cero)."""
    if not c.cuenta.ofertas_evaluadas:
        return
    dato = _dato_del_paso(_portada(c), 4)
    for estado, palabra in PALABRAS_PASO_4:
        yield Resultado(PANTALLA, f"Paso 4: {cuentas.NOMBRES[estado]}", _numero_antes_de(dato, palabra),
                        c.cuenta.totales[estado])
    yield Resultado(PANTALLA, "Paso 4: suma de los siete estados",
                    sum(_numero_antes_de(dato, palabra) for _, palabra in PALABRAS_PASO_4),
                    sum(c.cuenta.totales[e] for e in cuentas.ESTADOS))


@control
def detalle_paso_6(c):
    """REQ-225, REQ-226: el renglón del paso 6 dice lo que falta con los números de la cuenta; ningún
    número de más (el «78» de por decidir ya no existe)."""
    if not c.cuenta.ofertas_evaluadas:
        return
    dato = _dato_del_paso(_portada(c), 6)
    yield Resultado(PANTALLA, "Paso 6: Para revisar", _numero_antes_de(dato, "para revisar"),
                    c.cuenta.totales[cuentas.REVISAR])
    yield Resultado(PANTALLA, "Paso 6: Probables a verificar", _numero_antes_de(dato, "probable"),
                    c.cuenta.probables)
    yield Resultado(PANTALLA, "Paso 6: propuestos sin confirmar", _numero_antes_de(dato, "propuest"),
                    c.cuenta.propuestos)
    yield Resultado(PANTALLA, "Paso 6: Espera un documento", _numero_antes_de(dato, "espera"),
                    c.cuenta.totales[cuentas.ESPERA])
    extra = len(re.findall(r"\d+", dato)) - sum(
        1 for n in (c.cuenta.totales[cuentas.REVISAR], c.cuenta.probables, c.cuenta.propuestos,
                    c.cuenta.totales[cuentas.ESPERA]) if n)
    yield Resultado(PANTALLA, "Paso 6: números de más en el renglón", extra, 0)


@control
def que_se_puede_hacer_ahora(c):
    """REQ-231: cada línea de «Qué se puede hacer ahora» que es lo mismo que una de «Qué falta para
    dictaminar» tiene su mismo número, y su enlace abre una lista de ese tamaño."""
    from evaluon.journey.proceso.acciones import _DE_LA_CUENTA

    html = _portada(c)
    inicio = html.find('data-pieza="acciones"')
    fin = html.find("</section>", inicio)
    lineas = {ident: _texto(cuerpo) for ident, cuerpo in _ACCION_LI.findall(html[inicio:fin])}
    enlaces = {ident: (re.search(r'href="([^"]*)"', cuerpo) or [None, ""])[1]
               for ident, cuerpo in _ACCION_LI.findall(html[inicio:fin])}
    for clave, (paso, kind, _) in _DE_LA_CUENTA.items():
        ident = next((i for i in lineas if i.startswith(f"{paso}-") and i.endswith(f"-{kind}")), None)
        falta = c.cuenta.falta(clave)
        mostrado = lineas.get(ident, "")
        primero = re.search(r"\d+", mostrado)  # «18 · Subir…», «Revisar 20 puntos»: el primer número
        numero = int(primero.group()) if primero else (-1 if ident and falta else 0)
        if clave == cuentas.F_HOJA and falta is None:
            continue  # sin puntos que esperen la hoja queda el faltante de la oferta, sin número
        yield Resultado(PANTALLA, f"Qué se puede hacer ahora: {clave}", numero,
                        falta.cantidad if falta else 0)
        url = unescape(enlaces.get(ident, ""))
        if falta and "estado=" in url:
            yield Resultado(PANTALLA, f"Qué se puede hacer ahora: {clave} (el enlace abre)",
                            falta.cantidad, _filas_de_url(url, c.cuenta))
