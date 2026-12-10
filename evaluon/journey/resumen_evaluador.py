"""El resumen del evaluador (feature 031, T-442; REQ-227, REQ-228, REQ-231, REQ-232): lo que dibuja
`templates/journey/_resumen_evaluador.html`, armado desde `journey/cuenta.py` (la única cuenta).

Es el mismo resumen en la portada del procedimiento y en «Evaluación y dictamen»: (1) qué hay
cargado, (2) la tabla de una fila por oferta y una columna por estado, con su barra, (3) qué falta
para dictaminar. La lista de puntos (4) la pone solo «Evaluación y dictamen». Cada número es un
enlace al listado que lo explica (`?oferta=N&estado=E#lista`) y la cantidad de tarjetas de ese
listado es el número (REQ-231). Solo lee: nada de lo que hay acá decide algo (P3).

Nada operativo (REQ-232): ni la pasada, ni las reglas, ni avisos de procesos terminados, ni plazos.
"""

from dataclasses import dataclass

from django.urls import reverse

from evaluon.accounts.models import CommissionRole
from evaluon.journey import cuenta as cuentas

LISTA = "lista"  # el ancla de la lista de puntos
DEFECTO = cuentas.REVISAR  # el filtro con que abre la lista


@dataclass(frozen=True)
class Dato:
    n: int
    titulo: str
    detalle: str
    url: str


@dataclass(frozen=True)
class Celda:
    estado: str
    n: int
    url: str
    nombre_accesible: str


@dataclass(frozen=True)
class Fila:
    numero: int
    oferente: str
    docs: str
    evaluada: bool
    celdas: tuple
    barra: tuple  # (estado, n, ancho en %)
    total: int


@dataclass(frozen=True)
class Linea:
    """Una cosa que falta para dictaminar: su cantidad, su explicación y su botón."""

    clave: str
    n: int
    clase: str  # el estado cuyo color lleva el número
    titulo: str
    detalle: str
    boton: str
    url: str
    secundarios: tuple = ()  # (texto, url) de otros accesos


@dataclass(frozen=True)
class Confirmacion:
    """«De esos N «Cumple», «No cumple» y «No aplica», la Comisión confirmó C; P son propuestas del
    sistema sin confirmar» (T-455): los tres estados incluyen las propuestas, y esta línea las separa."""

    total: int
    confirmados: int
    propuestos: int
    url: str  # el listado de los propuestos


@dataclass(frozen=True)
class Resumen:
    cargado: tuple
    filas: tuple
    totales: tuple  # Celda de cada estado, la suma de las ofertas
    requisitos: int  # los que se evalúan: «De N»
    faltan: tuple
    leyenda: tuple
    hay_probables: bool = False  # si algún punto es probable: la leyenda explica los dos
    puede_confirmar: bool = False
    confirmar: tuple = ()  # (oferta, n, url) de la confirmación en conjunto de `journey/bloque.py`
    menu: str = ""  # de qué se compone el número de la pestaña en el menú (T-445)
    confirmacion: Confirmacion | None = None


@dataclass(frozen=True)
class Filtro:
    oferta: int | None
    estado: str


def filtro_de(request, cuenta):
    """El filtro de la lista desde `?oferta=` y `?estado=`: lo desconocido se ignora y el estado por
    defecto es «Para revisar». `oferta=0` o vacío es «todas»."""
    estados = cuentas.ESTADOS + cuentas.FILTROS_EXTRA
    estado = request.GET.get("estado", "")
    estado = estado if estado in estados else DEFECTO
    try:
        oferta = int(request.GET.get("oferta", "") or 0)
    except ValueError:
        oferta = 0
    return Filtro(oferta if cuenta.oferta(oferta) is not None else None, estado)


def titulo_de(filtro, n):
    """«Puntos · Para revisar · Oferta 2 (5)»."""
    nombres = {**cuentas.NOMBRES, **cuentas.NOMBRES_EXTRA}
    partes = ["Puntos", nombres[filtro.estado]] + ([f"Oferta {filtro.oferta}"] if filtro.oferta else [])
    return " · ".join(partes) + f" ({n})"


def _plural(n, uno, varios):
    return f"{n} {uno if n == 1 else varios}"


def lista_url(procedure, oferta=None, estado=None):
    """El listado filtrado, en «Evaluación y dictamen». Sin JavaScript: parámetros de la dirección."""
    base = reverse("expedientes:evaluacion", args=[procedure.pk])
    query = "&".join(f"{k}={v}" for k, v in (("oferta", oferta), ("estado", estado)) if v)
    return f"{base}?{query}#{LISTA}" if query else f"{base}#{LISTA}"


def informe_url(procedure):
    """Dónde se sube el informe técnico del área: el de «Qué falta para dictaminar» y el de las tarjetas."""
    return reverse("expedientes:evaluacion", args=[procedure.pk]) + "#d-s4-informe"


def _cargado(cuenta, procedure):
    from evaluon.journey import pliego_simple  # importa este módulo: se carga al usarlo

    pliego = reverse("expedientes:pliego", args=[procedure.pk])
    ofertas = reverse("expedientes:ofertas", args=[procedure.pk])
    d, r = cuenta.docs_pliego, cuenta.requisitos
    doc_detalle = pliego_simple.frase_documentos(d)
    sin = r.no_se_evaluan
    req_detalle = (f"de {r.total}; {sin} no se evalúa contra las ofertas (posterior a la "
                   "adjudicación o de la Administración)" if sin == 1 else
                   f"de {r.total}; {sin} no se evalúan contra las ofertas (posteriores a la "
                   "adjudicación o de la Administración)" if sin else "Todos se evalúan")
    n_ofertas = len(cuenta.ofertas)
    sin_evaluar = n_ofertas - cuenta.ofertas_evaluadas
    # El sistema ya las leyó y opinó; no es lo mismo que «evaluadas»: la Comisión todavía confirma (T-455).
    of_detalle = ("Todas leídas, con la opinión del sistema" if n_ofertas and not sin_evaluar
                  else f"{cuenta.ofertas_evaluadas} de {n_ofertas} leídas, con la opinión del "
                  f"sistema; {sin_evaluar} sin evaluar" if n_ofertas
                  else "Todavía no hay ofertas")
    docs = " · ".join(str(o.docs_cargados) for o in cuenta.ofertas)
    return (
        Dato(d.total, "documento del pliego" if d.total == 1 else "documentos del pliego",
             doc_detalle, pliego + "#d-s2-documentos"),
        Dato(r.se_evaluan, "requisito a evaluar" if r.se_evaluan == 1 else "requisitos a evaluar",
             req_detalle, pliego + "#d-s2-matriz"),
        Dato(n_ofertas, "oferta" if n_ofertas == 1 else "ofertas", of_detalle,
             ofertas + "#d-s3-ofertas"),
        Dato(cuenta.docs_ofertas_cargados,
             "documento de ofertas" if cuenta.docs_ofertas_cargados == 1 else "documentos de ofertas",
             (f"{cuenta.docs_ofertas_leidos} leídos" + (f" · por oferta: {docs}" if docs else "")),
             ofertas + "#d-s3-ofertas"))


def _celda(procedure, estado, n, numero=None):
    quien = f", oferta {numero}" if numero else ", todas las ofertas"
    return Celda(estado, n, lista_url(procedure, numero, estado) if n else "",
                 f"{n} {cuentas.NOMBRES[estado]}{quien}")


def _filas(cuenta, procedure):
    filas = []
    for o in cuenta.ofertas:
        total = o.total
        barra = tuple((e, o.n(e), max(1, round(100 * o.n(e) / total))) for e in cuentas.ESTADOS
                      if o.n(e)) if total else ()
        filas.append(Fila(
            numero=o.numero, oferente=o.oferta.bidder,
            docs=_plural(o.docs_cargados, "documento", "documentos"), evaluada=o.evaluada,
            celdas=tuple(_celda(procedure, e, o.n(e), o.numero) for e in cuentas.ESTADOS),
            barra=barra, total=total))
    return tuple(filas)


def tabla(cuenta, procedure):
    """`(filas, totales, leyenda)` de la tabla de siete estados: la misma del resumen, para quien la
    repite en otro detalle (T-453)."""
    return (_filas(cuenta, procedure),
            tuple(_celda(procedure, e, cuenta.totales[e]) for e in cuentas.ESTADOS),
            tuple((e, cuentas.NOMBRES[e]) for e in cuentas.ESTADOS))


def confirmacion(cuenta, procedure):
    """La línea que separa lo confirmado de lo propuesto dentro de «Cumple», «No cumple» y «No aplica»;
    `None` si no hay ningún punto en esos tres estados. Confirmados = el total de esos tres estados menos
    los propuestos (REQ-226, REQ-231)."""
    total = sum(cuenta.totales[e] for e in (cuentas.CUMPLE, cuentas.NO_CUMPLE, cuentas.NO_APLICA))
    if not total:
        return None
    return Confirmacion(total, total - cuenta.propuestos, cuenta.propuestos,
                        lista_url(procedure, None, cuentas.PROPUESTOS) if cuenta.propuestos else "")


def lineas(cuenta, procedure, evaluador):
    """Las líneas de «Qué falta para dictaminar»: las usa también «Qué se puede hacer ahora» de la portada
    (T-450), así dicen lo mismo con las mismas palabras y los mismos enlaces."""
    evaluacion = reverse("expedientes:evaluacion", args=[procedure.pk])
    ofertas = reverse("expedientes:ofertas", args=[procedure.pk])
    lineas = []
    # «Verificar lo que el sistema ve probable» va antes de «Revisar los puntos que no pudo decidir» (T-493).
    faltan = list(cuenta.faltan)
    verificar = next((f for f in faltan if f.clave == cuentas.F_VERIFICAR), None)
    if verificar is not None:
        faltan.remove(verificar)
        revisar = next((i for i, f in enumerate(faltan) if f.clave == cuentas.F_REVISAR), len(faltan))
        faltan.insert(revisar, verificar)
    for f in faltan:
        quienes = ", ".join(str(n) for n in f.ofertas)
        de = (f"de la oferta {quienes}" if len(f.ofertas) == 1 else f"de las ofertas {quienes}")
        if f.clave == cuentas.F_INFORME:
            lineas.append(Linea(
                f.clave, f.cantidad, cuentas.ESPERA, "Subir el informe técnico del área",
                f"{_plural(f.cantidad, 'punto espera', 'puntos esperan')} ese informe ({de})",
                "Subir informe" if evaluador else "Ver el informe", informe_url(procedure)))
        elif f.clave == cuentas.F_OK_INFORME:
            lineas.append(Linea(
                f.clave, f.cantidad, cuentas.ESPERA,
                "Dar el ok al informe técnico del área",
                f"{_plural(f.cantidad, 'oferta tiene', 'ofertas tienen')} el informe cargado y su ok "
                "pendiente", "Dar el ok" if evaluador else "Ver el informe",
                evaluacion + "#d-s4-informe"))
        elif f.clave == cuentas.F_HOJA:
            lineas.append(Linea(
                f.clave, f.cantidad, cuentas.ESPERA, "Subir la hoja de compliance",
                f"{_plural(f.cantidad, 'punto espera', 'puntos esperan')} esa hoja ({de}): son consultas "
                "que la Comisión hace fuera del sistema",
                "Subir hoja" if evaluador else "Ver las ofertas", ofertas + "#d-s3-anexos"))
        elif f.clave == cuentas.F_REVISAR:
            lineas.append(Linea(
                f.clave, f.cantidad, cuentas.REVISAR, "Revisar los puntos que el sistema no pudo decidir",
                "Cada uno dice qué encontró y qué le falta saber", f"Ver los {f.cantidad}"
                if f.cantidad > 1 else "Ver el punto", lista_url(procedure, None, cuentas.REVISAR)))
        elif f.clave == cuentas.F_VERIFICAR:
            t = cuenta.totales
            partes = [f"{t[e]} «{cuentas.NOMBRES[e]}»" for e in cuentas.PROBABLES_ESTADOS if t[e]]
            lineas.append(Linea(
                f.clave, f.cantidad, cuentas.PROB_CUMPLE if t[cuentas.PROB_CUMPLE] else cuentas.PROB_NO_CUMPLE,
                "Verificar lo que el sistema ve probable",
                " y ".join(partes) + ". No cuentan como «Cumple» ni «No cumple» hasta que la Comisión "
                "los confirme", f"Ver los {f.cantidad}" if f.cantidad > 1 else "Ver el punto",
                lista_url(procedure, None, cuentas.PROBABLES)))
        elif f.clave == cuentas.F_PROPUESTOS:
            por = cuenta.propuestos_por_estado
            partes = [f"{n} «{cuentas.NOMBRES[e]}»" for e, n in por.items() if n]
            lineas.append(Linea(
                f.clave, f.cantidad, cuentas.CUMPLE,
                "Confirmar lo que el sistema propone: " + ", ".join(partes),
                "Son propuestas: no están confirmadas hasta que la Comisión las confirme. "
                "No piden nada más que objetar alguna si corresponde",
                "Verlos", lista_url(procedure, None, cuentas.PROPUESTOS)))
    return tuple(lineas)


def _menu(user, procedure):
    """De qué se compone el número de «Evaluación y dictamen» en el menú: lo que hay por hacer
    (`stages/matriz_evaluacion.counts`), parte por parte. Vacío si no hay nada por hacer."""
    from evaluon.accounts import permissions
    from evaluon.audit.models import Channel
    from evaluon.journey import memo, por_hacer

    with permissions.viewing(user):
        found = por_hacer.de(memo.matrix_page(user, procedure.pk, channel=Channel.SCREEN))
    partes = [(found.para_revisar, "punto para revisar", "puntos para revisar"),
              (found.probables, "probable por verificar", "probables por verificar"),
              (found.esperan_hoja, "punto que espera un documento (la hoja de compliance)",
               "puntos que esperan un documento (la hoja de compliance)"),
              (found.n_informes_por_cargar, "informe técnico por subir",
               "informes técnicos por subir"),
              (found.n_informes_sin_ok, "informe técnico con su ok pendiente",
               "informes técnicos con su ok pendiente"),
              (found.n_observaciones, "observación por decidir", "observaciones por decidir")]
    partes = [(n, uno if n == 1 else varios) for n, uno, varios in partes if n]
    total = sum(n for n, _ in partes)
    if not total:
        return ""
    textos = [f"{n} {nombre}" for n, nombre in partes]
    lista = textos[0] if len(textos) == 1 else ", ".join(textos[:-1]) + " y " + textos[-1]
    return (f"El número del menú ({total}) es lo que hay por hacer: {lista}. "
            "Lo que el sistema propone y falta confirmar no se cuenta ahí.")


def build(user, procedure, cuenta):
    """El `Resumen` que dibuja la plantilla."""
    evaluador = getattr(user, "commission_role", "") == CommissionRole.EVALUATOR
    falta = lineas(cuenta, procedure, evaluador)
    confirmar = tuple(
        (numero, n, reverse("expedientes:cuadro_bloque", args=[procedure.pk, cuenta.oferta(numero).oferta.pk]))
        for numero, n in sorted(cuenta.confirmables.items()))
    return Resumen(
        cargado=_cargado(cuenta, procedure), filas=_filas(cuenta, procedure),
        totales=tuple(_celda(procedure, e, cuenta.totales[e]) for e in cuentas.ESTADOS),
        requisitos=cuenta.requisitos.se_evaluan, faltan=falta,
        leyenda=tuple((e, cuentas.NOMBRES[e]) for e in cuentas.ESTADOS),
        hay_probables=bool(cuenta.probables),
        puede_confirmar=evaluador and bool(confirmar), confirmar=confirmar,
        menu=_menu(user, procedure), confirmacion=confirmacion(cuenta, procedure))
