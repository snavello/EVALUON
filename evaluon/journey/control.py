"""El control de los números de las vistas simples (feature 031, T-442; REQ-231).

Cada número de una vista simple lleva a un listado que lo explica, y la cantidad de filas de ese listado
es el número. `controlar(user, procedure)` recorre todos los números y devuelve un `Resultado` por
cada uno, con el número que muestra la pantalla, la cantidad de filas de su detalle y si coinciden. Solo
lee: no escribe en la base ni registra eventos (el usuario lee como en las pantallas, con `viewing`).

**Cómo se amplía.** Cada control es una función `f(contexto) -> iterable de Resultado` decorada con
`@control`; el comando `controlar_numeros` las corre todas. «Pliego y matriz» y «Ofertas» (T-443, T-444)
suman las suyas acá, con sus propios números y el detalle que los explica (una consulta que no sea la
del número). No se imprime texto de documentos ni nombres de oferentes: solo números de oferta, estados
y cantidades.
"""

import re
from dataclasses import dataclass, field
from urllib.parse import parse_qs, urlparse

from django.test import RequestFactory

from evaluon.accounts import permissions
from evaluon.audit.models import Channel
from evaluon.journey import cuenta as cuentas
from evaluon.journey import memo, por_hacer, resumen_evaluador


@dataclass(frozen=True)
class Resultado:
    """Un número de una pantalla y la cantidad de filas de su detalle."""

    pantalla: str
    nombre: str
    numero: int
    filas: int

    @property
    def coincide(self):
        return self.numero == self.filas


@dataclass
class Contexto:
    user: object
    procedure: object
    page: object
    cuenta: object
    resumen: object
    extra: dict = field(default_factory=dict)


CONTROLES = []


def control(funcion):
    """Registra un control (ver el módulo)."""
    CONTROLES.append(funcion)
    return funcion


def _filtro_de_url(url, cuenta):
    """El filtro (oferta, estado) que la dirección de un número le pide a la lista: pasa por el mismo
    camino que la pantalla (`resumen_evaluador.filtro_de`)."""
    consulta = {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}
    request = RequestFactory().get("/", consulta)
    filtro = resumen_evaluador.filtro_de(request, cuenta)
    return filtro


def _filas_de_url(url, cuenta):
    filtro = _filtro_de_url(url, cuenta)
    return len(cuentas.filas(cuenta, filtro.oferta, filtro.estado))


@control
def suma_por_oferta(c):
    """REQ-225, REQ-249: por oferta evaluada, la suma de los siete estados es la cantidad de requisitos que
    se evalúan (contados aparte, desde la matriz); y en total, la suma de los siete es la de todas las
    ofertas evaluadas."""
    from evaluon.offers.services import sheets

    esperados = len(sheets.evaluable_requirements(c.page.version)) if c.page.version else 0
    for o in c.cuenta.ofertas:
        if o.evaluada:
            yield Resultado("Evaluación y dictamen", f"Oferta {o.numero}: suma de los siete estados",
                            sum(o.n(e) for e in cuentas.ESTADOS), esperados)
    evaluadas = [o for o in c.cuenta.ofertas if o.evaluada]
    yield Resultado("Evaluación y dictamen", "Todas las ofertas: suma de los siete estados",
                    sum(c.cuenta.totales[e] for e in cuentas.ESTADOS), esperados * len(evaluadas))


@control
def tabla_contra_su_lista(c):
    """REQ-231: cada número de la tabla del resumen contra las filas de la lista que abre."""
    for fila in c.resumen.filas:
        for celda in fila.celdas:
            if not fila.evaluada:
                continue
            filas = _filas_de_url(celda.url, c.cuenta) if celda.url else 0
            yield Resultado("Evaluación y dictamen",
                            f"Oferta {fila.numero}: {cuentas.NOMBRES[celda.estado]}", celda.n, filas)
    for celda in c.resumen.totales:
        filas = _filas_de_url(celda.url, c.cuenta) if celda.url else 0
        yield Resultado("Evaluación y dictamen", f"Todas las ofertas: {cuentas.NOMBRES[celda.estado]}",
                        celda.n, filas)


@control
def lo_que_falta(c):
    """REQ-227, REQ-231: la cantidad de cada línea de «Qué falta para dictaminar» contra su detalle."""
    for f in c.cuenta.faltan:
        if f.clave == cuentas.F_OK_INFORME:
            filas = len(por_hacer.de(c.page).informes_sin_ok)
        else:
            filas = len(cuentas.filas(c.cuenta, estado={
                cuentas.F_INFORME: cuentas.INFORME, cuentas.F_HOJA: cuentas.HOJA,
                cuentas.F_REVISAR: cuentas.REVISAR, cuentas.F_PROPUESTOS: cuentas.PROPUESTOS,
                cuentas.F_VERIFICAR: cuentas.PROBABLES}[f.clave]))
        yield Resultado("Evaluación y dictamen", f"Qué falta: {f.clave}", f.cantidad, filas)
    for linea in c.resumen.faltan:
        esperado = c.cuenta.falta(linea.clave)
        yield Resultado("Evaluación y dictamen", f"Qué falta (pantalla): {linea.clave}", linea.n,
                        esperado.cantidad if esperado else 0)
        if linea.clave == cuentas.F_VERIFICAR:
            yield Resultado("Evaluación y dictamen", "Verificar lo que el sistema ve probable (la lista abre)",
                            linea.n, _filas_de_url(linea.url, c.cuenta))
            yield Resultado("Evaluación y dictamen", "Verificar lo que el sistema ve probable: los dos probables",
                            linea.n, sum(c.cuenta.totales[e] for e in cuentas.PROBABLES_ESTADOS))


@control
def lo_cargado(c):
    """REQ-227: los cuatro números de «Qué hay cargado» contra su detalle, contado aparte."""
    from evaluon.offers.models import Document as OfferDocument
    from evaluon.offers.models import DocumentKind as OfferDocumentKind
    from evaluon.offers.services import sheets
    from evaluon.tenders.models import DocumentKind
    from evaluon.tenders.services import circular_version
    from evaluon.tenders.services import document_history

    pliego, requisitos, ofertas, docs = c.resumen.cargado
    propios = (DocumentKind.PLIEGO, DocumentKind.ANEXO, DocumentKind.ESPECIFICACIONES)
    cargados = document_history.current_documents(c.procedure).filter(kind__in=propios).count()
    circulares = len(circular_version.states(c.procedure))
    yield Resultado("Resumen", "Documentos del pliego", pliego.n, cargados + circulares)
    evaluables = len(sheets.evaluable_requirements(c.page.version)) if c.page.version else 0
    yield Resultado("Resumen", "Requisitos que se evalúan", requisitos.n, evaluables)
    yield Resultado("Resumen", "Ofertas", ofertas.n, c.procedure.offers.count())
    yield Resultado("Resumen", "Documentos de las ofertas", docs.n,
                    OfferDocument.objects.filter(offer__procedure=c.procedure)
                    .exclude(kind=OfferDocumentKind.INFORME_TECNICO).count())


def _cifras(html):
    """Los números del resumen, en orden, de un HTML (de «Qué hay cargado» a «Qué falta»)."""
    inicio = html.index('id="rv-cargado"')
    fin = html.index('id="rv-falta"')
    fin = html.index("</section>", fin)
    texto = re.sub(r"<[^>]+>", " ", html[inicio:fin])
    return re.findall(r"\d+", texto)


@control
def portada_y_evaluacion(c):
    """REQ-225, REQ-227: el resumen de la portada y el de «Evaluación y dictamen» dan los mismos
    números. Se dibujan las dos pantallas, sin sesión (el usuario ya viene identificado)."""
    from evaluon.journey.views import portada

    cifras = {}
    for nombre, vista, kwargs in (("portada", portada.portada, {}),
                                  ("evaluación", portada.seccion, {"key": "evaluacion"})):
        request = RequestFactory().get("/")
        request.user = c.user
        request.session = {}
        respuesta = vista(request, c.procedure.pk, **kwargs)
        cifras[nombre] = _cifras(respuesta.content.decode())
    yield Resultado("Portada y evaluación", "Cantidad de números del resumen",
                    len(cifras["portada"]), len(cifras["evaluación"]))
    distintos = sum(1 for a, b in zip(cifras["portada"], cifras["evaluación"]) if a != b)
    yield Resultado("Portada y evaluación", "Números distintos entre las dos pantallas", distintos, 0)


def contexto_de(user, procedure):
    """El contexto de los controles: la cuenta y el resumen de `user` en `procedure`."""
    with permissions.viewing(user):
        page = memo.matrix_page(user, procedure.pk, channel=Channel.SCREEN)
    cuenta = cuentas.of_procedure(user, procedure)
    return Contexto(user, procedure, page, cuenta, resumen_evaluador.build(user, procedure, cuenta))


def controlar(user, procedure):
    """Todos los `Resultado` de los controles registrados."""
    with memo.scope(), permissions.viewing(user):
        contexto = contexto_de(user, procedure)
        encontrados = []
        for funcion in CONTROLES:
            encontrados += list(funcion(contexto))
    return encontrados

from evaluon.journey import control_cuadro  # noqa: E402,F401
from evaluon.journey import control_detalle_evaluacion  # noqa: E402,F401
from evaluon.journey import control_ofertas  # noqa: E402,F401
from evaluon.journey import control_pliego  # noqa: E402,F401
from evaluon.journey import control_proceso  # noqa: E402,F401
