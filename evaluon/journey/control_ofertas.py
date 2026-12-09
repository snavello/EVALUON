"""El control de los números de «Ofertas» (feature 031, T-444; REQ-230, REQ-231, REQ-232).

Se registra en `journey/control.py` con `@control`. Cada número de una tarjeta se controla contra una
consulta aparte (los documentos y sus lecturas) o contra el listado que abre su enlace (`cuenta.filas`
con el filtro de la dirección), y contra la fila de esa oferta en el resumen del evaluador. Solo
imprime números de oferta y cantidades: ni nombres de oferentes ni texto de documentos. Solo lee.
"""

from evaluon.journey import cuenta as cuentas
from evaluon.journey import ofertas_simple
from evaluon.journey.control import Resultado, _filas_de_url, control

PANTALLA = "Ofertas"


def _tarjetas(c):
    """Las tarjetas que dibuja la pestaña (sin sus detalles: solo se miran los números)."""
    return ofertas_simple.build(c.user, c.procedure, c.cuenta, []).tarjetas


@control
def tarjetas_contra_ofertas(c):
    """REQ-230: una tarjeta por oferta del procedimiento (contadas aparte)."""
    yield Resultado(PANTALLA, "Cantidad de tarjetas", len(_tarjetas(c)), c.procedure.offers.count())


@control
def documentos_de_cada_oferta(c):
    """REQ-230, REQ-231: por oferta, los documentos cargados y los leídos contra una consulta aparte
    (cada documento propio y su estado de lectura, sin el informe técnico del área)."""
    from evaluon.offers.models import Document, DocumentKind
    from evaluon.offers.services import offers as offers_service

    for t in _tarjetas(c):
        documentos = list(Document.objects.filter(offer__procedure=c.procedure, offer__number=t.numero)
                          .exclude(kind=DocumentKind.INFORME_TECNICO))
        leidos = sum(1 for d in documentos
                     if offers_service.document_row(d).state == offers_service.STATE_READ)
        yield Resultado(PANTALLA, f"Oferta {t.numero}: documentos cargados", t.docs_cargados,
                        len(documentos))
        yield Resultado(PANTALLA, f"Oferta {t.numero}: documentos leídos", t.docs_leidos, leidos)


@control
def hoja_e_informe(c):
    """REQ-230: «está» (1) o «falta» (0) de la hoja y del informe contra los documentos reales."""
    from evaluon.offers.models import Document, DocumentKind

    for t in _tarjetas(c):
        propios = Document.objects.filter(offer__procedure=c.procedure, offer__number=t.numero)
        yield Resultado(PANTALLA, f"Oferta {t.numero}: hoja de compliance (1 está, 0 falta)", int(t.hoja),
                        int(propios.filter(kind=DocumentKind.COMPLIANCE).exists()))
        yield Resultado(PANTALLA, f"Oferta {t.numero}: informe técnico (1 está, 0 falta)",
                        int(t.informe), int(propios.filter(kind=DocumentKind.INFORME_TECNICO).exists()))


@control
def puntos_de_cada_oferta(c):
    """REQ-231: «cumple», «para revisar» y «esperan» de cada tarjeta contra las filas del listado que
    abre su enlace (sin enlace, cero filas)."""
    for t in _tarjetas(c):
        for nombre, numero in (("cumple", t.cumple), ("para revisar", t.revisar),
                               ("esperan un documento", t.espera)):
            if numero is None:
                continue
            filas = _filas_de_url(numero.url, c.cuenta) if numero.url else 0
            yield Resultado(PANTALLA, f"Oferta {t.numero}: {nombre}", numero.n, filas)


@control
def tarjetas_contra_el_resumen(c):
    """REQ-230, REQ-231: los números de cada tarjeta son los de la fila de esa oferta en el resumen del
    evaluador (misma cuenta), y lo que el resumen dice que falta (hoja, informe) figura como «falta»."""
    celdas = {(f.numero, ce.estado): ce.n for f in c.resumen.filas for ce in f.celdas}
    for t in _tarjetas(c):
        if not t.evaluada:
            continue
        for estado, numero in ((cuentas.CUMPLE, t.cumple), (cuentas.REVISAR, t.revisar),
                               (cuentas.ESPERA, t.espera)):
            yield Resultado(PANTALLA, f"Oferta {t.numero}: {cuentas.NOMBRES[estado]} (contra el resumen)",
                            numero.n, celdas[(t.numero, estado)])
    por_numero = {t.numero: t for t in _tarjetas(c)}
    for clave, campo in ((cuentas.F_HOJA, "hoja"), (cuentas.F_INFORME, "informe")):
        falta = c.cuenta.falta(clave)
        sin_marcar = [n for n in (falta.ofertas if falta else ()) if getattr(por_numero[n], campo)]
        yield Resultado(PANTALLA, f"Ofertas que el resumen dice sin {campo} y la tarjeta da por «está»",
                        len(sin_marcar), 0)
