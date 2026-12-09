"""Los controles de los números de los detalles de «Evaluación y dictamen» (feature 031, T-453; REQ-225,
REQ-226, REQ-231): «para revisar» por oferta del orden económico, la tabla «Resultado por oferta» y las
líneas de «Por hacer», contra la cuenta única (`journey/cuenta.py`).

Se suman a los de `control.py` (`@control`). Se dibuja lo que ve la pantalla (el contexto real de cada
detalle y su plantilla) y se leen los números que se ven, no los que se calcularon: así una diferencia
futura entre un detalle y la cuenta la delata el comando `controlar_numeros`. Solo imprimen cantidades.
"""

import re
from html import unescape

from django.template.loader import render_to_string

from evaluon.journey import cuenta as cuentas
from evaluon.journey.control import Resultado, _filas_de_url, control

PANTALLA = "Detalle de Evaluación y dictamen"
_ETIQUETA = re.compile(r'aria-label="(\d+) ([^",]+), (?:oferta (\d+)|todas las ofertas)"')
_ENLACE = re.compile(r'<a class="rv-num[^"]*" href="([^"]*)" aria-label="(\d+) ([^",]+), '
                     r'(?:oferta (\d+)|todas las ofertas)"')
_DE_NOMBRE = {nombre: estado for estado, nombre in cuentas.NOMBRES.items()}
_LINEA = re.compile(r'<li data-falta="([^"]+)">\s*<span class="rv-n[^"]*">(\d+)</span>', re.S)


def _texto(html):
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", html))).strip()


def _suma_de_causas(texto):
    """La suma de los números que encabezan cada causa («4 sin dato suficiente, 1 …»)."""
    return sum(int(n) for n in re.findall(r"(?:^|, | y )(\d+) ", texto))


@control
def orden_economico(c):
    """REQ-225: el «N para revisar» de la situación de cada oferta en «Orden económico total» es el
    «Para revisar» de la cuenta para esa oferta."""
    from evaluon.journey.temas import s4_descartes

    if not c.cuenta.ofertas_evaluadas:
        return
    for fila in s4_descartes.context(c.user, c.procedure, None)["totals"]:
        if fila.situation.startswith("Observación confirmada"):
            continue  # la oferta quedó afuera: no tiene puntos para revisar que mostrar
        numero = int(fila.label.split(" · ", 1)[0])
        oferta = c.cuenta.oferta(numero)
        dicho = re.search(r"(\d+) para revisar", fila.situation)
        yield Resultado(PANTALLA, f"Orden económico, oferta {numero}: Para revisar",
                        int(dicho.group(1)) if dicho else 0, oferta.n(cuentas.REVISAR) if oferta else 0)


@control
def resultado_por_oferta(c):
    """REQ-225, REQ-231: la tabla «Resultado por oferta» tiene los cinco estados de la cuenta, cada
    número abre una lista de ese tamaño y las causas de «Para revisar» y de «Espera un documento»
    suman el número del estado."""
    if not c.cuenta.ofertas_evaluadas:
        return
    from evaluon.journey.temas import s4_descartes

    html = render_to_string("journey/_tabla_estados.html",
                            {"r": s4_descartes.context(c.user, c.procedure, None)["estados"]})
    for url, n, nombre, numero in _ENLACE.findall(html):
        estado = _DE_NOMBRE[nombre]
        quien = f"Oferta {numero}" if numero else "Todas las ofertas"
        yield Resultado(PANTALLA, f"Resultado por oferta, {quien}: {nombre} (la lista abre)", int(n),
                        _filas_de_url(unescape(url), c.cuenta))
    for numero, cuerpo in re.findall(r'<li data-oferta="(\d+)">(.*?)</li>', html, re.S):
        texto = _texto(cuerpo)
        for nombre, n, causas in re.findall(
                r"(Para revisar|Espera un documento) (\d+)(?:: (.*?))?(?= · |$)", texto):
            yield Resultado(PANTALLA, f"Resultado por oferta, oferta {numero}: causas de {nombre}",
                            _suma_de_causas(causas), int(n))
            esperado = c.cuenta.oferta(int(numero)).n(_DE_NOMBRE[nombre])
            yield Resultado(PANTALLA, f"Resultado por oferta, oferta {numero}: {nombre} (aclaración)",
                            int(n), esperado)


@control
def por_hacer(c):
    """REQ-225, REQ-231: las líneas de «Por hacer» tienen los números de «Qué falta para dictaminar»
    (la cuenta) y la descomposición de los para revisar suma el total."""
    from evaluon.journey.temas import s4_preguntas

    if not c.cuenta.ofertas_evaluadas:
        return
    contexto = s4_preguntas.context(c.user, c.procedure, None)
    html = render_to_string("journey/_por_hacer_faltan.html",
                            {"faltan": contexto["faltan"], "causas": contexto["causas"]})
    vistas = {clave: int(n) for clave, n in _LINEA.findall(html)}
    for falta in c.cuenta.faltan:
        yield Resultado(PANTALLA, f"Por hacer: {falta.clave}", vistas.get(falta.clave, -1), falta.cantidad)
    sobran = [clave for clave in vistas if c.cuenta.falta(clave) is None]
    yield Resultado(PANTALLA, "Por hacer: líneas de más", len(sobran), 0)
    nota = re.search(r'id="ph-causas">(.*?)</p>', html, re.S)
    if c.cuenta.para_revisar:
        causas = _texto(nota.group(1)).split(" son ", 1)[-1] if nota else ""
        yield Resultado(PANTALLA, "Por hacer: causas de los para revisar", _suma_de_causas(causas),
                        c.cuenta.para_revisar)


@control
def confirmados_y_propuestos(c):
    """REQ-226, REQ-231 (T-455): la línea «De esos N… la Comisión confirmó C; P son propuestas» del resumen
    y de «Resultado por oferta»: N es el total de los tres estados, P las filas del listado de propuestos
    y C los puntos de esos tres estados que la Comisión confirmó (contados aparte)."""
    from evaluon.journey import resumen_evaluador
    from evaluon.journey.temas import s4_descartes

    if not c.cuenta.ofertas_evaluadas:
        return
    tres = (cuentas.CUMPLE, cuentas.NO_CUMPLE, cuentas.NO_APLICA)
    esperado_n = sum(len(cuentas.filas(c.cuenta, estado=e)) for e in tres)
    esperado_c = sum(1 for p in c.cuenta.puntos if p.estado in tres and p.confirmado)
    esperado_p = len(cuentas.filas(c.cuenta, estado=cuentas.PROPUESTOS))
    vistas = {"el resumen": c.resumen.confirmacion,
              "Resultado por oferta": s4_descartes.context(c.user, c.procedure, None)["estados"]["confirmacion"]}
    for donde, conf in vistas.items():
        html = render_to_string("journey/_confirmacion.html", {"c": conf})
        texto = _texto(html)
        n = re.search(r"De esos (\d+) ", texto)
        conf_ = re.search(r"confirmó (\d+)", texto)
        prop = re.search(r"(\d+) (?:es una|son) propuestas?", texto)
        yield Resultado(PANTALLA, f"Confirmados y propuestos ({donde}): total", int(n.group(1)) if n else 0,
                        esperado_n)
        yield Resultado(PANTALLA, f"Confirmados y propuestos ({donde}): confirmados",
                        int(conf_.group(1)) if conf_ else 0, esperado_c)
        yield Resultado(PANTALLA, f"Confirmados y propuestos ({donde}): propuestos (la lista abre)",
                        int(prop.group(1)) if prop else 0,
                        _filas_de_url(unescape(re.search(r'href="([^"]+)"', html).group(1)), c.cuenta)
                        if prop else 0)
        if prop:
            yield Resultado(PANTALLA, f"Confirmados y propuestos ({donde}): propuestos", int(prop.group(1)),
                            esperado_p)
