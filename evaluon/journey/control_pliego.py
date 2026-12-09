"""Los controles de «Pliego y matriz» (feature 031, T-443; REQ-229, REQ-231).

Se suman a los de `journey/control.py` con `@control`: cada número de la pestaña contra el detalle que lo
explica (una consulta que no es la del número) y la pestaña contra la portada. Solo lee e imprime
cantidades: ni texto de documentos ni nombres.
"""

import re
from urllib.parse import parse_qs, urlparse

from django.test import RequestFactory

from evaluon.audit.models import Channel
from evaluon.journey import pliego_simple
from evaluon.journey.control import Resultado, control

PANTALLA = "Pliego y matriz"


def _filas_de_la_matriz(c):
    """Las filas de la matriz vigente, como las arma la pantalla (`s2_matriz._rows`)."""
    from evaluon.journey.temas import s2_matriz
    from evaluon.tenders.services import matrix_page

    version = c.cuenta.requisitos.version
    if version is None:
        return s2_matriz, []
    page = matrix_page.matrix_page(c.user, version.pk, channel=Channel.SCREEN)
    return s2_matriz, s2_matriz._rows(page)


def _contar(modulo, filas, url):
    """Cuántas filas de la matriz deja el filtro que pide la dirección de un número."""
    if not url:
        return 0
    consulta = {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}
    return len(modulo._select(filas, consulta)[0])


@control
def pliego_documentos(c):
    """REQ-229, REQ-231: el número de documentos del pliego contra los documentos vigentes (pliego, anexos
    y especificaciones) más las circulares, contados aparte."""
    from evaluon.tenders.models import DocumentKind
    from evaluon.tenders.services import circular_version, document_history

    propios = (DocumentKind.PLIEGO, DocumentKind.ANEXO, DocumentKind.ESPECIFICACIONES)
    cargados = document_history.current_documents(c.procedure).filter(kind__in=propios).count()
    pantalla = pliego_simple.build(c.user, c.procedure, c.cuenta)
    yield Resultado(PANTALLA, "Documentos del pliego", pantalla.documentos.n,
                    cargados + len(circular_version.states(c.procedure)))


@control
def pliego_requisitos(c):
    """REQ-229, REQ-231: total, «se evalúan» y «no se evalúan» contra las filas de la matriz que deja el
    filtro de su enlace; la suma por tipo contra su total y cada tipo contra su filtro."""
    modulo, filas = _filas_de_la_matriz(c)
    pantalla = pliego_simple.build(c.user, c.procedure, c.cuenta).requisitos
    if not pantalla.hay_matriz:
        return
    for nombre, dato in (("Requisitos en la matriz", pantalla.total),
                         ("Requisitos que se evalúan", pantalla.se_evaluan),
                         ("Requisitos que no se evalúan", pantalla.no_se_evaluan)):
        yield Resultado(PANTALLA, nombre, dato.n, _contar(modulo, filas, dato.url))
    yield Resultado(PANTALLA, "Los que se evalúan contra las ofertas (cuenta)",
                    pantalla.se_evaluan.n, c.cuenta.requisitos.se_evaluan)
    yield Resultado(PANTALLA, "Se evalúan más los que no se evalúan, contra el total",
                    pantalla.se_evaluan.n + pantalla.no_se_evaluan.n, pantalla.total.n)
    yield Resultado(PANTALLA, "Suma por tipo contra el total", sum(d.n for d in pantalla.tipos),
                    pantalla.total.n)
    for dato in pantalla.tipos:
        yield Resultado(PANTALLA, f"Requisitos {dato.titulo.lower()}", dato.n,
                        _contar(modulo, filas, dato.url))


def _documentos_de(html, ident):
    """El número y la frase de «documentos del pliego» del bloque `ident` de una página."""
    inicio = html.index(f'id="{ident}"')
    bloque = html[inicio:html.index("</div>", html.index('class="rv-d"', inicio)) + 6]
    numero = re.search(r'class="rv-n[^"]*"[^>]*>(\d+)<', bloque)
    frase = re.search(r'class="rv-d">([^<]*)<', bloque)
    return int(numero.group(1)), frase.group(1).strip()


def _requisitos_de_la_portada(html):
    """El número de «requisitos a evaluar» de «Qué hay cargado» de la portada."""
    inicio = html.index('id="rv-cargado"')
    return int(re.findall(r'class="rv-n"[^>]*>(\d+)<', html[inicio:])[1])


def _numero_de(html, ident):
    inicio = html.index(f'id="{ident}"')
    return int(re.search(r'class="rv-n[^"]*"[^>]*>(\d+)<', html[inicio:]).group(1))


@control
def portada_y_pliego(c):
    """REQ-229: la portada y «Pliego y matriz» dicen lo mismo de los documentos del pliego (el número y
    la frase) y de los requisitos que se evalúan."""
    from evaluon.journey.views import portada

    paginas = {}
    for nombre, vista, kwargs in (("portada", portada.portada, {}),
                                  ("pliego", portada.seccion, {"key": "pliego"})):
        request = RequestFactory().get("/")
        request.user = c.user
        request.session = {}
        paginas[nombre] = vista(request, c.procedure.pk, **kwargs).content.decode()
    n_portada, frase_portada = _documentos_de(paginas["portada"], "rv-cargado")
    n_pliego, frase_pliego = _documentos_de(paginas["pliego"], "pl-documentos")
    yield Resultado("Portada y pliego", "Documentos del pliego: número", n_portada, n_pliego)
    yield Resultado("Portada y pliego", "Documentos del pliego: frase distinta (1 si difiere)",
                    int(frase_portada != frase_pliego), 0)
    if c.cuenta.requisitos.version is not None:
        yield Resultado("Portada y pliego", "Requisitos que se evalúan",
                        _requisitos_de_la_portada(paginas["portada"]),
                        _numero_de(paginas["pliego"], "pl-r-2"))
