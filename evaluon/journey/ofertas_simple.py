"""«Ofertas» en la vista simple (feature 031, T-444; REQ-230, REQ-231, REQ-232): lo que dibuja
`templates/journey/_ofertas_simple.html`, armado desde `journey/cuenta.py` (la única cuenta).

La pestaña abre con (1) una tarjeta por oferta, todas con lo mismo y en el mismo orden, (2) una línea de
comparación de precios y (3) los accesos directos a los detalles de siempre. Cada número de una tarjeta
es un enlace al listado que lo explica (`resumen_evaluador.lista_url`) y la cantidad de filas de ese
listado es el número (REQ-231). Solo lee: nada de lo que hay acá decide algo (P3).

Nada operativo (REQ-232): ni avisos de procesos terminados, ni pasadas, ni etapas internas, ni plazos.
"""

from dataclasses import dataclass, field

from django.urls import reverse

from evaluon.accounts.models import CommissionRole
from evaluon.journey import cuenta as cuentas
from evaluon.journey import resumen_evaluador
from evaluon.journey.tablero import economico
from evaluon.journey.temas import s3_anexos, s3_circulares, s3_ficha, s3_ofertas

# Los detalles de «Ofertas» que tienen su acceso directo; el resto va en «Más detalle».
PROPIOS = (s3_ofertas.DETAIL_ACTA, s3_ficha.DETAIL, s3_anexos.DETAIL, s3_circulares.DETAIL)
SIN_TOTAL = "Sin total cargado"


@dataclass(frozen=True)
class Numero:
    """Un número de una tarjeta y su listado (un cero no enlaza)."""

    n: int
    url: str
    texto: str  # lo que se lee: «cumple 11 de 32»


@dataclass(frozen=True)
class Tarjeta:
    numero: int
    oferente: str
    total: str
    docs_leidos: int
    docs_cargados: int
    docs_url: str
    hoja: bool
    informe: bool
    evaluada: bool
    cumple: Numero | None
    revisar: Numero | None
    espera: Numero | None
    acciones: tuple = ()  # (texto, url, es_principal)


@dataclass(frozen=True)
class Precio:
    nombre: str
    monto: str
    diferencia: str  # «+4,3 %»; vacío en la más baja
    es_baja: bool


@dataclass(frozen=True)
class Vista:
    tarjetas: tuple
    precios: tuple
    accesos: tuple  # (nombre, url)
    details: tuple
    mas_detalle: tuple
    abre: str = ""
    abre_mas: bool = False
    hay_ofertas: bool = False
    alta_url: str = ""


def _plural(n, uno, varios):
    return f"{n} {uno if n == 1 else varios}"


def _hash_of(procedure, oferta, ancla):
    return s3_ofertas.tab_url(procedure.pk, f"oferta={oferta.pk}") + f"#{ancla}"


def _precios(procedure):
    """`({número de oferta: monto en texto}, comparación de menor a mayor)`. Con el formato del
    orden económico («$ 1.234,50»); sin comparación si hay monedas distintas o menos de dos totales."""
    vista = s3_ofertas._economic(procedure)
    if vista.state != economico.STATE_ORDERED:
        return {}, ()
    montos = {r.number: r.amount_text for r in vista.rows if r.amount is not None}
    con_total = sorted((r for r in vista.rows if r.amount is not None), key=lambda r: (r.amount, r.number))
    if vista.warning or len(con_total) < 2:
        return montos, ()
    return montos, tuple(Precio(r.name, r.amount_text, r.diff_text, r.is_low) for r in con_total)


def _tarjeta(procedure, o, montos, puede_hoja, puede_cargar):
    n = o.numero
    cumple = revisar = espera = None
    if o.evaluada:
        c, r, e = o.n(cuentas.CUMPLE), o.n(cuentas.REVISAR), o.n(cuentas.ESPERA)

        def uno(cantidad, estado, texto):
            return Numero(cantidad, resumen_evaluador.lista_url(procedure, n, estado) if cantidad else "",
                          texto)

        cumple = uno(c, cuentas.CUMPLE, f"cumple {c} de {o.total}")
        revisar = uno(r, cuentas.REVISAR, f"{r} para revisar")
        espera = uno(e, cuentas.ESPERA,
                     f"{e} {'espera' if e == 1 else 'esperan'} un documento")
    acciones = [("Ver documentos", _hash_of(procedure, o.oferta, "s3-documentos"), False)]
    if puede_hoja and not o.tiene_hoja:
        acciones.append(("Subir la hoja", _hash_of(procedure, o.oferta, "s3-anexos-detalle"), True))
    if puede_cargar:
        acciones.append(("Subir más documentos", _hash_of(procedure, o.oferta, "s3-subir-documentos"),
                         False))
    return Tarjeta(
        numero=n, oferente=o.oferta.bidder or "Oferente sin nombre", total=montos.get(n, SIN_TOTAL),
        docs_leidos=o.docs_leidos, docs_cargados=o.docs_cargados,
        docs_url=_hash_of(procedure, o.oferta, "s3-documentos"), hoja=o.tiene_hoja,
        informe=o.tiene_informe, evaluada=o.evaluada, cumple=cumple, revisar=revisar, espera=espera,
        acciones=tuple(acciones))


def build(user, procedure, cuenta, details, abre=""):
    """La `Vista` de «Ofertas» para `user`. `details` son los detalles del tablero ya dibujados
    (`{id, title, html}`); `abre` es el que pide abrir la consulta."""
    rol = getattr(user, "commission_role", "")
    puede_hoja = rol == CommissionRole.EVALUATOR
    puede_cargar = s3_ofertas.can_load(user)
    montos, precios = _precios(procedure)
    tarjetas = tuple(_tarjeta(procedure, o, montos, puede_hoja, puede_cargar) for o in cuenta.ofertas)
    ids = {d["id"] for d in details}
    nombres = ((s3_ficha.DETAIL, "Fichas opcionales"), (s3_anexos.DETAIL, "Anexos y hojas de compliance"),
               (s3_circulares.DETAIL, "Circulares"), (s3_ofertas.DETAIL_ACTA, "Ofertas y sus documentos"))
    accesos = [(nombre, f"#{detalle}") for detalle, nombre in nombres if detalle in ids]
    alta = s3_ofertas.tab_url(procedure.pk, "alta=archivos") + "#s3-alta-archivos"
    if puede_cargar:
        accesos.append(("Agregar una oferta", alta))
    accesos.append(("Agregar oferta del acta del Portal", s3_ofertas.tab_url(procedure.pk, "alta=portal") + "#s3-alta-portal"))
    accesos.append(("Más detalle", "#mas-detalle"))
    return Vista(
        tarjetas=tarjetas, precios=precios, accesos=tuple(accesos),
        details=tuple(d for d in details if d["id"] in PROPIOS),
        mas_detalle=tuple(d for d in details if d["id"] not in PROPIOS),
        abre=abre, abre_mas=bool(abre) and abre not in PROPIOS, hay_ofertas=bool(tarjetas),
        alta_url=alta)
