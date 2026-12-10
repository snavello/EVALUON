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
from django.test import RequestFactory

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
        for estado, palabra in ((cuentas.PROB_CUMPLE, r"probablemente cumpl"),
                                (cuentas.PROB_NO_CUMPLE, r"probablemente no cumpl")):
            dicho = re.search(rf"(\d+) {palabra}", fila.situation)
            yield Resultado(PANTALLA, f"Orden económico, oferta {numero}: {cuentas.NOMBRES[estado]}",
                            int(dicho.group(1)) if dicho else 0, oferta.n(estado) if oferta else 0)


@control
def resultado_por_oferta(c):
    """REQ-225, REQ-231, REQ-249: la tabla «Resultado por oferta» tiene los siete estados de la cuenta, cada
    número abre una lista de ese tamaño, los siete de cada oferta suman sus puntos y las causas de
    «Para revisar» y de «Espera un documento» suman el número del estado."""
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
    for numero, cuerpo in re.findall(r'<tr data-oferta="(\d+)">(.*?)</tr>', html, re.S):
        vistos = [int(n) for n in re.findall(r'aria-label="(\d+) [^",]+, oferta', cuerpo)]
        yield Resultado(PANTALLA, f"Resultado por oferta, oferta {numero}: estados dibujados", len(vistos),
                        len(cuentas.ESTADOS))
        yield Resultado(PANTALLA, f"Resultado por oferta, oferta {numero}: suma de los siete estados",
                        sum(vistos), c.cuenta.oferta(int(numero)).total)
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


def _linea_de_totales(c):
    """Los números de la línea de totales de «Propuesta del sistema» (`#e-resumen`), como los ve la pantalla."""
    from evaluon.journey.temas import s4_propuesta

    request = RequestFactory().get("/")
    request.user = c.user
    request.session = {}
    html = render_to_string("journey/temas/s4_propuesta.html",
                            {"t": s4_propuesta.context(c.user, c.procedure, request)})
    inicio = html.find('id="e-resumen"')
    fin = html.find("</div>", inicio)
    return {nombre.strip(): int(n) for nombre, n in re.findall(r"<span>([^<]*?)<b>(\d+)</b></span>", html[inicio:fin])}


@control
def linea_de_totales_del_detalle(c):
    """REQ-249, REQ-231: la línea de totales del detalle de la evaluación dice los probables, «Para revisar» y los
    propuestos con los números de la cuenta (un probable en cero no se nombra)."""
    if not c.cuenta.ofertas_evaluadas:
        return
    vistos = _linea_de_totales(c)
    for estado in (*cuentas.PROBABLES_ESTADOS, cuentas.REVISAR):
        yield Resultado(PANTALLA, f"Línea de totales: {cuentas.NOMBRES[estado]}",
                        vistos.get(cuentas.NOMBRES[estado], 0), c.cuenta.totales[estado])
    yield Resultado(PANTALLA, "Línea de totales: Propuestos sin confirmar",
                    vistos.get("Propuestos sin confirmar", 0), c.cuenta.propuestos)
    yield Resultado(PANTALLA, "Línea de totales: Puntos", vistos.get("Puntos", 0),
                    sum(c.cuenta.totales[e] for e in cuentas.ESTADOS))


@control
def probables_en_cada_pantalla(c):
    """REQ-249, REQ-231 (control nuevo b): el número de cada probable es el mismo en el resumen, «Ofertas», el
    Cuadro, el detalle de la evaluación y la portada: cada pantalla se lee como la ve la persona y se compara
    con la cuenta única. Cada pantalla se controla además por oferta en sus propios controles."""
    from evaluon.journey import control_cuadro, control_ofertas, control_proceso
    from evaluon.journey.temas import s4_descartes

    if not c.cuenta.ofertas_evaluadas:
        return
    tabla = render_to_string("journey/_tabla_estados.html",
                             {"r": s4_descartes.context(c.user, c.procedure, None)["estados"]})
    en_la_tabla = {}
    pie = re.search(r"<tfoot>(.*?)</tfoot>", tabla, re.S)
    # Con varias ofertas la tabla trae el total en su pie; con una sola se lee la fila de esa oferta.
    for n, nombre in re.findall(r'aria-label="(\d+) ([^",]+), (?:todas las ofertas|oferta \d+)"',
                                pie.group(1) if pie else tabla):
        en_la_tabla[_DE_NOMBRE[nombre]] = int(n)
    chips = dict(control_cuadro._chips(control_cuadro._html(c), "Estado:"))
    paso4 = control_proceso._dato_del_paso(control_proceso._portada(c), 4)
    palabras = dict(control_proceso.PALABRAS_PASO_4)
    linea = _linea_de_totales(c)
    for estado in cuentas.PROBABLES_ESTADOS:
        nombre = cuentas.NOMBRES[estado]
        esperado = c.cuenta.totales[estado]
        vistos = {
            "resumen": next(ce.n for ce in c.resumen.totales if ce.estado == estado),
            "Ofertas": sum(ce.n for t in control_ofertas._tarjetas(c) if t.evaluada
                           for e, _, ce in t.estados if e == estado),
            "Cuadro (filtro)": chips.get(nombre, 0),
            "Cuadro (pie)": sum(p.get(estado, 0) for p in control_cuadro.pie_del_cuadro(c).values()),
            "Resultado por oferta": en_la_tabla.get(estado, 0),
            "línea de totales": linea.get(nombre, 0),
            "portada (paso 4)": control_proceso._numero_antes_de(paso4, palabras[estado]),
        }
        for donde, numero in vistos.items():
            yield Resultado("Entre pantallas", f"{nombre}: {donde}", numero, esperado)


@control
def menu_con_su_desglose(c):
    """REQ-249, REQ-231: el número del menú de «Evaluación y dictamen» es lo que hay por hacer, y la frase que lo
    desglosa suma ese número y dice los probables de la cuenta."""
    from evaluon.journey import memo, por_hacer, resumen_evaluador
    from evaluon.journey.stages import matriz_evaluacion

    if not c.cuenta.ofertas_evaluadas:
        return
    page = memo.matrix_page(c.user, c.procedure.pk)
    texto = resumen_evaluador._menu(c.user, c.procedure)
    if not texto:
        return
    total = int(re.search(r"\((\d+)\)", texto).group(1))
    partes = [int(n) for n in re.findall(r"(\d+) (?:punto|probable|informe|observaci)", texto)]
    yield Resultado("Menú", "Número del menú: lo que hay por hacer", total, matriz_evaluacion.counts(page).pending)
    yield Resultado("Menú", "Número del menú: suma de su desglose", sum(partes), total)
    dicho = re.search(r"(\d+) probables? por verificar", texto)
    yield Resultado("Menú", "Número del menú: probables por verificar", int(dicho.group(1)) if dicho else 0,
                    c.cuenta.probables)
    # «Para revisar» del menú son los que faltan decidir (no los ya confirmados por la Comisión), que cuenta `por_hacer`.
    dicho = re.search(r"(\d+) puntos? para revisar", texto)
    yield Resultado("Menú", "Número del menú: puntos para revisar", int(dicho.group(1)) if dicho else 0,
                    por_hacer.de(page).para_revisar)


@control
def probables_en_los_mosaicos(c):
    """REQ-249, REQ-231: los probables de las donas y los mosaicos de «Resultado por oferta» son los de la
    cuenta, por oferta."""
    from evaluon.journey import memo
    from evaluon.journey.temas import s4_propuesta
    from evaluon.journey.tablero import ingreso

    if not c.cuenta.ofertas_evaluadas:
        return
    page = memo.matrix_page(c.user, c.procedure.pk)
    cifras = {o.number: o for o in s4_propuesta.figures_of(page).offers}
    donas = {int(d.label.split()[-1]): d for d in ingreso.evaluation(c.user, c.procedure).donuts}
    for o in c.cuenta.ofertas:
        if not o.evaluada:
            continue
        for estado, campo in ((cuentas.PROB_CUMPLE, "pc"), (cuentas.PROB_NO_CUMPLE, "pn")):
            nombre = cuentas.NOMBRES[estado]
            yield Resultado("Donas y mosaicos", f"Oferta {o.numero}: {nombre} (mosaicos)",
                            getattr(cifras[o.numero], campo), o.n(estado))
            yield Resultado("Donas y mosaicos", f"Oferta {o.numero}: {nombre} (dona del ingreso)",
                            getattr(donas[o.numero], campo), o.n(estado))
