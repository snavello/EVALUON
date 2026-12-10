"""Las líneas de «Qué se puede hacer ahora» (REQ-146, REQ-147, REQ-157; plan 018, «Acciones»; T-344).

Se arman desde el `Overview` que devuelve `sections_for` (secciones 1 a 4; Normativas queda fuera)
y desde el `matrix_page` de la evaluación. No consultan nada que el sistema no calcule ya, no
escriben y no deciden estados (P3). Tres familias, todas con un `Accion` (`pasos.Accion`):

- **Pendientes** (`tipo = pendiente`): los renglones de `pending_items`, repartidos en un paso por
  su `origen` (`PASO_DE_ORIGEN`) y agrupados por `(paso, kind)` con la cuenta sumada. La suma de
  sus cuentas es `Overview.pending` menos las de Normativas. Los puntos para revisar de la
  evaluación (paso 6; `kind = par`; feature 031, REQ-226: sin lo que el sistema propone) son una sola acción, «Revisar N puntos», con la cuenta de
  `journey/por_hacer.py` (feature 025, T-377: antes se partía en tres según el resultado y las
  preguntas se contaban aparte); lleva al cuadro de cumplimiento con el filtro «Con puntos por
  decidir» y la primera celda por decidir (T-353).
- **Cierres** (`tipo = cierre`, cuenta 0): siete acciones, cada una con su disparador.
- **Faltantes** (`tipo = faltante`, cuenta 0): los `Missing` de `Section.tema_missing` que ninguna
  línea de pendiente o de cierre cubre. No cambian el estado del paso: cada uno es además una
  advertencia del paso (`advertencias`).

Orden: lo vencido, lo que vence hoy, y después pendientes, cierres y faltantes; dentro de cada
grupo, por paso. `cortar` deja las primeras `TOPE_VISIBLES` y el resto para «ver las N restantes».
Una acción que depende de otra todavía no hecha no se lista: sin matriz validada no hay acciones
de los pasos 4 y 6 (salvo resolver un error).

El renglón agrupado de `group_items` pierde su `kind`; `_kind` lo recupera por el sustantivo con
que se arma su texto (`NOMBRES_DE_TIPO`), que `test_acciones.py` compara con los temas.
"""

from dataclasses import dataclass, field

from django.urls import reverse

from evaluon.accounts import permissions
from evaluon.accounts.models import CommissionRole
from evaluon.assessment.models import Run
from evaluon.audit.models import Channel
from evaluon.journey import cuenta, memo, por_hacer, resumen_evaluador
from evaluon.journey.proceso import pasos, vencimientos
from evaluon.journey.stages import base as stage_base
from evaluon.journey.tablero import ingreso
from evaluon.journey.temas import s2_documentos, s3_circulares, s3_ofertas
from evaluon.journey.temas import s4_dictamen, s4_informe, s4_propuesta
from evaluon.journey.window import plain_reason
from evaluon.offers.models import DocumentKind as OfferDocumentKind
from evaluon.offers.services import document_history
from evaluon.portal.models import ItemState
from evaluon.tenders.models import RequirementClass
from evaluon.tenders.services.validation import latest_validated

TOPE_VISIBLES = 6

# Las secciones que arman la lista (la 5, Normativas, no es de un paso).
SECCIONES = ("procedimiento", "pliego", "ofertas", "evaluacion")

# A qué paso pertenece el renglón de cada origen (`Item.origen`, `Missing.origen`).
PASO_DE_ORIGEN = {
    "etapa:portal": 1, "s1_portal": 1, "s1_datos": 1, "etapa:pliego": 1, "s2_documentos": 1,
    "etapa:matriz": 2, "s2_matriz": 2, "s3_circulares": 2,
    "etapa:ofertas": 3, "s3_ofertas": 3, "s3_ficha": 3, "s3_anexos": 3,
    "etapa:evaluacion": 4, "s4_informe": 4,
    "etapa:matriz_evaluacion": 6, "s4_propuesta": 6, "s4_descartes": 6, "s4_preguntas": 6,
    "s4_dictamen": 7,
}
# Respaldo si aparece un origen nuevo: el paso por omisión de su sección.
PASO_DE_SECCION = {"procedimiento": 1, "pliego": 2, "ofertas": 3, "evaluacion": 6}
# La etapa de la 013 que falló, y el paso al que pertenece su error.
PASO_DE_ETAPA = {"portal": 1, "pliego": 1, "matriz": 2, "ofertas": 3, "evaluacion": 4,
                 "matriz_evaluacion": 6}

# Sustantivo (lo que sigue a la cuenta en el texto de un renglón agrupado) -> `kind`.
NOMBRES_DE_TIPO = {
    "puntos para revisar": "par",
    "puntos que esperan un documento": "par_espera",
    "ofertas sin el ok del informe técnico": "informe_ok",
    "informes técnicos por cargar": "informe_falta",
    "observaciones por decidir": "descarte",
    "ofertas con filas de la ficha por confirmar": "ficha",
    "ofertas subidas con nombre y CUIT para aprobar": "oferta_borrador",
    "ofertas subidas que no se pudieron leer": "oferta_borrador_fallida",
}

# `kind` de las acciones (el id es `"<paso>-<tipo>-<kind>"`).
K_PORTAL = "portal"
K_CIRCULAR_VALIDAR = "circular_validar"
K_CIRCULAR_ABRIR = "circular_abrir"
K_MATRIZ = "matriz"
K_BORRADORES = "borradores"
K_FICHA = "ficha"
K_INFORME_FALTA = "informe_falta"
K_INFORME_OK = "informe_ok"
K_DECIDIR = "decidir"
K_DESCARTE = "descarte"
K_ETAPA = "etapa"
K_PROPONER = "proponer_matriz"
K_VALIDAR = "validar_matriz"
K_TOMAR = "tomar_portal"
K_EVALUAR = "evaluar"
K_ERROR = "error"
K_DATOS = "datos"
K_SIN_BAJAR = "documentos_sin_bajar"
K_COMPLIANCE = "compliance"
K_SIN_OFERTAS = "sin_ofertas"

# Los `Missing` que ya cubre una línea de pendiente o de cierre (no se repiten como faltante).
_CUBIERTOS = {
    "s3_circulares", "s4_informe", "s4_dictamen",  # tomar del Portal / informe falta / dictamen
}
_ACCION_TOMAR = "Tomar del Portal"
_ACCION_ACTA = "Agregar oferta desde el Portal"


@dataclass
class Lista:
    """Lo que dibuja el bloque: todas las acciones en orden y el corte de 6."""

    todas: list = field(default_factory=list)
    visibles: list = field(default_factory=list)
    restantes: list = field(default_factory=list)


def _plural(n, uno, varios):
    return f"{n} {uno if n == 1 else varios}"


def _kind(item):
    """El `kind` de un renglón; si se agrupó (perdió el `kind`), el que dice su sustantivo."""
    if item.kind:
        return item.kind
    return NOMBRES_DE_TIPO.get(item.text.partition(" ")[2], "")


def _paso_de(origen, seccion):
    return PASO_DE_ORIGEN.get(origen) or PASO_DE_SECCION[seccion.key]


def _secciones(overview):
    return [s for s in overview.sections if s.key in SECCIONES]


# --- Pendientes -----------------------------------------------------------------------------------


def _url_celda(procedure, oferta, requisito, filtro):
    """El cuadro con su filtro y la celda abierta, parado en ella: pliego y oferta lado a lado."""
    ancla = f"c-{oferta}-{requisito}"
    return (reverse("expedientes:cuadro", args=[procedure.pk])
            + f"?filtro={filtro}&celda={oferta}-{requisito}#{ancla}")


def _primer_punto(user, procedure):
    """La `url` del cuadro con el filtro «Con puntos por decidir» y la PRIMERA celda por decidir,
    en el orden del cuadro (tipo de requisito, fila, oferta): el panel abre solo (REQ-154). Vacía
    si no hay ninguno. Los puntos por decidir son los de `por_hacer` (los de las filas técnicas se
    deciden con el ok del informe y no están)."""
    with permissions.viewing(user):
        page = memo.matrix_page(user, procedure.pk, channel=Channel.SCREEN)
    claves = por_hacer.de(page).claves_por_decidir
    for tipo in (RequirementClass.FORMAL, RequirementClass.ECONOMICO, RequirementClass.TECNICO):
        for requisito in (r for r in page.requirements if r.category == tipo):
            for oferta in page.offers:
                if (oferta.pk, requisito.pk) in claves:
                    return _url_celda(procedure, oferta.pk, requisito.pk, "pendiente")
    return ""


def _texto_decidir(n):
    return f"Revisar {por_hacer.puntos(n)}"


def _agrupar(overview):
    """`{(paso, kind): {"cuenta", "primero", "items"}}` con los renglones de pendientes."""
    grupos = {}
    for seccion in _secciones(overview):
        for item in seccion.pending_items:
            paso = _paso_de(item.origen, seccion)
            kind = _kind(item)
            if item.origen in ("s2_matriz", "etapa:matriz"):
                kind = K_MATRIZ
            elif item.origen == "s3_circulares":
                kind = K_CIRCULAR_VALIDAR if item.action == "Validar" else K_CIRCULAR_ABRIR
            elif item.origen in ("s1_portal", "etapa:portal"):
                kind = K_PORTAL
            elif item.origen == "s3_ofertas":
                kind = K_BORRADORES
            elif item.origen == "s4_dictamen":
                kind = pasos.KIND_DICTAMEN
            elif item.origen.startswith("etapa:") or not kind:
                kind = K_ETAPA if item.origen.startswith("etapa:") else (kind or K_ETAPA)
            grupo = grupos.setdefault((paso, kind), {"cuenta": 0, "primero": item, "items": []})
            grupo["cuenta"] += item.count
            grupo["items"].append(item)
    return grupos


def _url_evaluacion(procedure):
    return reverse("expedientes:evaluacion", args=[procedure.pk])


def _linea_pendiente(paso, kind, grupo, procedure):
    """`(texto, boton, url, post)` de un grupo de pendientes."""
    n, primero = grupo["cuenta"], grupo["primero"]
    url, boton, post = primero.group_url or primero.url or "", primero.action or "Ver", None
    ev = _url_evaluacion(procedure)
    if kind == K_PORTAL:
        texto, url, boton = f"Aprobar lo que leyó el sistema del Portal ({n})", primero.url, "Aprobar"
    elif kind == K_CIRCULAR_VALIDAR:
        texto, url = "Validar la versión con la circular" + (f" ({n})" if n > 1 else ""), primero.url
    elif kind == K_CIRCULAR_ABRIR:
        texto, url = "Abrir la versión nueva de la matriz" + (f" ({n})" if n > 1 else ""), primero.url
    elif kind == K_MATRIZ:
        base = reverse("expedientes:pliego", args=[procedure.pk])
        texto, url, boton = f"Validar la matriz: {n} por resolver", f"{base}?filtro=falta#s2-matriz", "Validar"
    elif kind == K_BORRADORES:
        texto, boton = f"Revisar {_plural(n, 'oferta subida', 'ofertas subidas')} por archivos", "Revisar"
        url = primero.url if len(grupo["items"]) == 1 else (primero.group_url or primero.url)
    elif kind == K_FICHA:
        texto, boton = f"Confirmar {_plural(n, 'fila', 'filas')} de la ficha", "Confirmar"
    elif kind == K_INFORME_FALTA:
        texto = f"Cargar el informe técnico del área (falta en {_plural(n, 'oferta', 'ofertas')})"
        url, boton = f"{ev}{s4_informe.ANCHOR}", "Subir"
    elif kind == K_INFORME_OK:
        texto = f"Dar el ok al informe técnico ({_plural(n, 'oferta', 'ofertas')})"
        url, boton = f"{ev}{s4_informe.ANCHOR}", "Dar el ok"
    elif kind == "descarte":
        texto, boton = f"Resolver {_plural(n, 'observación propuesta', 'observaciones propuestas')}", "Resolver"
    elif kind == pasos.KIND_DICTAMEN:
        texto, post = "Aprobar el dictamen publicado en el Portal", primero.post
        url = primero.url or ""
    else:  # el renglón genérico de una etapa
        texto = " · ".join(i.text for i in grupo["items"])
    return texto, boton, url or "", post


def _pendientes(user, procedure, overview):
    acciones = []
    grupos = _agrupar(overview)
    for (paso, kind), grupo in sorted(grupos.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        if kind in ("par", "par_espera"):
            continue  # una sola acción: «Decidir N puntos»
        texto, boton, url, post = _linea_pendiente(paso, kind, grupo, procedure)
        acciones.append(pasos.Accion(paso, pasos.PENDIENTE, kind, texto, grupo["cuenta"], boton,
                                     url, post))
    propios = [grupos[clave] for clave in ((6, "par"), (6, "par_espera")) if clave in grupos]
    if propios:
        base = propios[0]["primero"]
        # Lo que espera un documento (la hoja) suma al mismo número del menú (feature 031, T-453).
        n = sum(g["cuenta"] for g in propios)
        if n:
            acciones.append(pasos.Accion(6, pasos.PENDIENTE, K_DECIDIR, _texto_decidir(n), n,
                                         "Revisar", _primer_punto(user, procedure)
                                         or base.group_url or base.url or ""))
    return acciones


# --- Cierres --------------------------------------------------------------------------------------


def _etapas(overview):
    return {stage.key: stage for stage in overview.journey.stages}


def _sin_usar(documento, corrida):
    """Si la última evaluación de la oferta dejó afuera este documento vigente. Una evaluación
    guarda los documentos que usó en `Run.documents`; si esa lista está vacía (corridas que no la
    registraron) se compara por fecha: el documento se cargó después de armarse."""
    usados = {entrada.get("document") for entrada in (corrida.documents or [])}
    if usados:
        return documento.pk not in usados
    return documento.loaded_at > corrida.built_at


def _hay_que_evaluar(procedure, version, ofertas):
    """Alguna oferta con documentos sin evaluación de la versión validada, o con un documento
    vigente que su última evaluación no tuvo en cuenta (`stages/evaluacion.py`, plan punto 3)."""
    con = memo.offer_ids_with_documents(ofertas)
    for oferta in (o for o in ofertas if o.pk in con):
        corrida = (Run.objects.filter(offer=oferta, matrix_version=version)
                   .order_by("-built_at", "-pk").first())
        if corrida is None:
            return True
        vigentes = document_history.current_documents(oferta).exclude(
            kind=OfferDocumentKind.INFORME_TECNICO)
        if any(_sin_usar(d, corrida) for d in vigentes):
            return True
    return False


def _cierres(procedure, overview, pendientes, plazos, hoy, dictamen_cargado, hechos_4_y_6):
    etapas = _etapas(overview)
    acciones = []
    pliego_url = reverse("expedientes:pliego", args=[procedure.pk])
    # «Validar la matriz» no se repite si ya hay un pendiente que lleva al mismo lugar: los
    # renglones de la matriz por resolver o la validación de la versión con una circular.
    cubre_validar = any(a.paso == 2 and a.kind in (K_MATRIZ, K_CIRCULAR_VALIDAR)
                        for a in pendientes)

    matriz = etapas.get("matriz")
    if (matriz is not None and matriz.state == stage_base.PENDIENTE
            and etapas["pliego"].state == stage_base.LISTA):
        acciones.append(pasos.Accion(2, pasos.CIERRE, K_PROPONER, "Proponer la matriz", 0,
                                     "Proponer", pliego_url))
    if matriz is not None and matriz.state == stage_base.A_DECIDIR and not cubre_validar:
        acciones.append(pasos.Accion(2, pasos.CIERRE, K_VALIDAR, "Validar la matriz", 0,
                                     "Validar", pliego_url))

    faltan = (len(s2_documentos.missing_from_portal(procedure))
              + len(s3_circulares.missing_from_portal(procedure)))
    if faltan:
        acciones.append(pasos.Accion(
            1, pasos.CIERRE, K_TOMAR, f"Tomar del Portal lo que lista y no se tomó ({faltan})",
            0, _ACCION_TOMAR, s2_documentos.portal_url(procedure)))

    acta = s3_ofertas.portal_offers(procedure)
    if acta:
        acciones.append(pasos.Accion(
            3, pasos.CIERRE, pasos.KIND_ACTA,
            "Agregar las ofertas del acta", 0, "Agregar",
            f"{s3_ofertas.tab_url(procedure.pk, 'alta=portal')}#s3-alta-portal"))

    version = latest_validated(procedure)
    if (version is not None and etapas["evaluacion"].state != stage_base.EN_CURSO
            and _hay_que_evaluar(procedure, version, memo.offers(procedure))):
        acciones.append(pasos.Accion(4, pasos.CIERRE, K_EVALUAR, "Evaluar las ofertas", 0,
                                     "Evaluar", _url_evaluacion(procedure)))

    for clave, etapa in etapas.items():
        if etapa.state == stage_base.CON_ERROR:
            acciones.append(pasos.Accion(
                PASO_DE_ETAPA[clave], pasos.CIERRE, f"{K_ERROR}_{clave}",
                f"Resolver el error: «{plain_reason(etapa.error)}»", 0, "Ver", etapa.view_url or ""))

    if not dictamen_cargado:
        portal = s4_dictamen.portal_dictamen(procedure)
        if portal is not None and portal.state == ItemState.FALLIDO:
            acciones.append(pasos.Accion(
                7, pasos.CIERRE, f"{K_ERROR}_dictamen",
                f"Resolver el error: «{plain_reason(portal.failure)}»", 0, "Ver",
                f"{s4_dictamen._tab(procedure)}{s4_dictamen.ANCHOR}"))

    if not dictamen_cargado and not s4_dictamen_pendiente(overview):
        mant = plazos.maintenance
        vence = mant.state == "computed" and mant.due <= hoy
        if hechos_4_y_6 or vence:
            acciones.append(pasos.Accion(
                7, pasos.CIERRE, pasos.KIND_DICTAMEN, "Cargar el dictamen", 0, "Subir",
                f"{s4_dictamen._tab(procedure)}{s4_dictamen.ANCHOR}"))
    return acciones


def s4_dictamen_pendiente(overview):
    """Si el Portal publicó un dictamen sin aprobar: esa línea de pendiente cubre al cierre."""
    return any(i.origen == "s4_dictamen" for i in overview.get("evaluacion").pending_items)


# --- Faltantes ------------------------------------------------------------------------------------


def _faltantes_sueltos(overview):
    """`[(paso, Missing)]` de `Section.tema_missing` que ninguna línea de pendiente o de cierre
    cubre. Los de una etapa (`etapa:*`) son el estado de esa etapa, que cubre un cierre o la
    dependencia entre pasos."""
    sueltos = []
    for seccion in _secciones(overview):
        for m in seccion.tema_missing:
            if m.origen.startswith("etapa:") or m.origen in _CUBIERTOS:
                continue
            if m.origen == "s2_documentos" and m.action == _ACCION_TOMAR:
                continue
            if m.origen == "s3_ofertas" and m.action == _ACCION_ACTA:
                continue
            sueltos.append((_paso_de(m.origen, seccion), m))
    return sueltos


def advertencias(overview):
    """`{paso: [texto, ...]}`: cada faltante suelto es una advertencia de su paso (REQ-146)."""
    por_paso = {}
    for paso, m in _faltantes_sueltos(overview):
        por_paso.setdefault(paso, []).append(m.text)
    return por_paso


def _faltantes(procedure, overview):
    grupos = {}
    for paso, m in _faltantes_sueltos(overview):
        kind = {"s1_datos": K_DATOS, "s2_documentos": K_SIN_BAJAR, "s3_anexos": K_COMPLIANCE,
                "s3_ofertas": K_SIN_OFERTAS}.get(m.origen, f"falta_{m.origen}")
        grupos.setdefault((paso, kind), []).append(m)
    acciones = []
    for (paso, kind), lista in sorted(grupos.items()):
        n, primero = len(lista), lista[0]
        if kind == K_DATOS:
            texto = (primero.text if n == 1
                     else f"Tomar del Portal lo que falta de los datos ({n})")
        elif kind == K_SIN_BAJAR:
            texto = "Subir los documentos que no se pudieron bajar"
        elif kind == K_COMPLIANCE:
            texto = f"Subir la hoja de compliance ({_plural(n, 'oferta', 'ofertas')})"
        elif kind == K_SIN_OFERTAS:
            texto = "Subir los archivos de una oferta"
        else:
            texto = primero.text if n == 1 else f"{primero.text} ({n})"
        # Los datos del procedimiento se toman en su bloque del Portal, no en el alta de uno nuevo.
        url = s2_documentos.portal_url(procedure) if kind == K_DATOS else primero.url or ""
        acciones.append(pasos.Accion(paso, pasos.FALTANTE, kind, texto, 0,
                                     primero.action or "Ver", url))
    return acciones


# --- Lo que falta, dicho con las palabras de la cuenta (feature 031, T-450) --------------------------

# Qué línea de «Qué falta para dictaminar» (`cuenta.F_*`) es cada acción: `(paso, kind, tipo)`.
_DE_LA_CUENTA = {
    cuenta.F_INFORME: (4, K_INFORME_FALTA, pasos.PENDIENTE),
    cuenta.F_OK_INFORME: (4, K_INFORME_OK, pasos.PENDIENTE),
    cuenta.F_HOJA: (3, K_COMPLIANCE, pasos.FALTANTE),
    cuenta.F_VERIFICAR: (6, "verificar", pasos.PENDIENTE),
    cuenta.F_REVISAR: (6, K_DECIDIR, pasos.PENDIENTE),
    cuenta.F_PROPUESTOS: (6, "propuestos", pasos.PENDIENTE),
}


def _con_la_cuenta(user, procedure, todas):
    """Las acciones que son lo mismo que una línea de «Qué falta para dictaminar» (el informe técnico, su
    ok, la hoja de compliance, los puntos para revisar y los propuestos sin confirmar) se arman con los
    datos de esa línea: el mismo número, las mismas palabras y el mismo enlace, todo de `journey/cuenta.py`
    (REQ-225, REQ-231). Cada una conserva su `cuenta` (lo que suma al contador del menú); las que la
    cuenta ya no ve se quitan. Lo propio de otros pasos queda como estaba, salvo el número de lo que el
    Portal lista y falta, que también sale de la cuenta."""
    cuenta_ = cuenta.of_procedure(user, procedure)
    evaluador = getattr(user, "commission_role", "") == CommissionRole.EVALUATOR
    lineas = {l.clave: l for l in resumen_evaluador.lineas(cuenta_, procedure, evaluador)}
    claves = {(paso, kind): clave for clave, (paso, kind, _) in _DE_LA_CUENTA.items()}
    viejas = {(a.paso, a.kind): a for a in todas}
    resultado = []
    for accion in todas:
        clave = claves.get((accion.paso, accion.kind))
        if clave is None:
            resultado.append(accion)
        elif clave not in lineas and clave == cuenta.F_HOJA:
            resultado.append(accion)  # sin puntos que la esperen: queda el faltante de la oferta
        elif clave in lineas:
            resultado.append(_de_la_linea(lineas[clave], viejas.get((accion.paso, accion.kind))))
    ya = {(a.paso, a.kind) for a in resultado}
    for clave, linea in lineas.items():
        paso, kind, _ = _DE_LA_CUENTA[clave]
        if (paso, kind) not in ya:
            resultado.append(_de_la_linea(linea, None))
    faltan = cuenta_.docs_pliego.faltan
    for accion in resultado:
        if accion.paso == 1 and accion.kind == K_SIN_BAJAR and faltan:
            accion.texto = (f"{faltan} · Subir {'el documento' if faltan == 1 else 'los documentos'} del "
                            "pliego que el Portal lista y faltan")
    return resultado


def _de_la_linea(linea, vieja):
    paso, kind, tipo = _DE_LA_CUENTA[linea.clave]
    texto, boton = f"{linea.n} · {linea.titulo}", linea.boton
    if linea.clave == cuenta.F_REVISAR:
        # La acción de siempre del paso 6, con el número y el enlace de la cuenta.
        texto, boton = _texto_decidir(linea.n), "Revisar"
    return pasos.Accion(
        paso, vieja.tipo if vieja else tipo, kind, texto,
        vieja.cuenta if vieja else 0, boton, linea.url, vieja.post if vieja else None,
        detalle=linea.detalle)


# --- Orden y corte --------------------------------------------------------------------------------

_GRUPO_MARCA = {pasos.MARCA_VENCIDO: 0, pasos.MARCA_HOY: 1}
_ORDEN_TIPO = {pasos.PENDIENTE: 0, pasos.CIERRE: 1, pasos.FALTANTE: 2}


def ordenar(acciones):
    """Vencido, vence hoy, pendientes, cierres y faltantes; dentro de cada grupo, por paso. Es
    estable: a igual grupo y paso se conserva el orden en que se armaron."""
    return sorted(acciones, key=lambda a: (_GRUPO_MARCA.get(a.marca, 2),
                                           _ORDEN_TIPO[a.tipo] if a.marca == "" else 0, a.paso))


def cortar(acciones, tope=TOPE_VISIBLES):
    """`(visibles, restantes)`: las primeras `tope` y el resto, en el mismo orden."""
    return list(acciones[:tope]), list(acciones[tope:])


def _depende_de_la_matriz(accion):
    return accion.paso in (4, 6) and not accion.kind.startswith(K_ERROR)


def armar(user, procedure, overview, *, pasos_4_y_6_hechos=False, plazos=None, hoy=None,
          dictamen_cargado=None):
    """Todas las acciones de «Qué se puede hacer ahora», ordenadas y con su marca de vencimiento.

    `pasos_4_y_6_hechos` lo calcula quien arma los pasos (T-345/T-346): sin él, «Cargar el
    dictamen» solo aparece si el mantenimiento vence hoy o ya venció. `plazos`, `hoy` y
    `dictamen_cargado` se leen del procedimiento si no se pasan."""
    hoy = hoy or ingreso.today()
    plazos = plazos if plazos is not None else ingreso.plazos(procedure)
    if dictamen_cargado is None:
        dictamen_cargado = s4_dictamen.dictamen_cargado(procedure)
    pendientes = _pendientes(user, procedure, overview)
    todas = (pendientes
             + _cierres(procedure, overview, pendientes, plazos, hoy, dictamen_cargado,
                        pasos_4_y_6_hechos)
             + _faltantes(procedure, overview))
    if latest_validated(procedure) is None:
        todas = [a for a in todas if not _depende_de_la_matriz(a)]
    else:
        todas = _con_la_cuenta(user, procedure, todas)
    for accion in todas:
        accion.marca = vencimientos.marca_de(accion, plazos, hoy, dictamen_cargado=dictamen_cargado)
    return ordenar(todas)


def lista(user, procedure, overview, **kwargs):
    """`armar` con el corte de 6 ya hecho."""
    todas = armar(user, procedure, overview, **kwargs)
    visibles, restantes = cortar(todas)
    return Lista(todas, visibles, restantes)
