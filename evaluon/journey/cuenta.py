"""La cuenta única de la vista simple del evaluador (feature 031, T-442; REQ-225, REQ-226, REQ-231).

Sin plantillas ni HTML. Todas las vistas simples (el resumen de la portada y el de «Evaluación y
dictamen», y después «Pliego y matriz» y «Ofertas») toman sus números de acá. Reusa `por_hacer` (el
resultado vigente de cada punto y qué puntos la Comisión todavía no confirmó) y `not_applicable`
(vía `por_hacer`); no repite ninguna de sus reglas. Solo lee: no decide nada (P3).

**Siete estados** (feature 034, T-492, REQ-249; claves y nombres fijos, `ESTADOS` y `NOMBRES`, en este
orden): `cumple` «Cumple», `prob_cumple` «Probablemente cumple», `no_cumple` «No cumple»,
`prob_no_cumple` «Probablemente no cumple», `no_aplica` «No aplica», `revisar` «Para revisar» (el sistema
no pudo decidir solo ni se inclina a nada: sin dato, falta saber si aplica, falta el documento,
evidencia insuficiente o en los dos sentidos, no se pudo evaluar, o sin resultado) y `espera` «Espera un
documento» (el informe técnico del área o la hoja de compliance / consulta externa). Los dos probables
salen de `por_hacer` (causas `pc` y `pn`), que los lee de `assessment.inclination`: ninguna pantalla los
decide por su cuenta. Un probable no es «Cumple» ni «No cumple» ni «propuesto». Si la Comisión decidió,
vale su decisión (el resultado vigente de `por_hacer` ya la trae).

**Por oferta, la suma de los siete estados es la cantidad de requisitos que se evalúan** (`diferencias`
lo controla; no lanza: una vista nunca muestra un número silencioso, y el comando de control sí falla).
Una oferta sin ninguna evaluación (`evaluada = False`) no aporta puntos.

**Propuestos** (REQ-226): lo que el sistema propone como «Cumple», «No cumple» o «No aplica» y la
Comisión no confirmó. Cuentan en su estado (el punto «Cumple» es «Cumple») y, además, se informan
aparte (`Cuenta.propuestos`); nunca se suman a «Para revisar». Un probable NO es propuesto.

**Interfaz** (`of_procedure(user, procedure)` -> `Cuenta`):

- `Cuenta.procedure`, `.ofertas` (tuple de `PorOferta`), `.puntos` (tuple de `Punto`), `.totales`
  (`{estado: n}`), `.para_revisar` (= `totales["revisar"]`), `.propuestos` y `.propuestos_por_estado`
  (`{estado: n}`), `.requisitos` (`Requisitos`: `total`, `se_evaluan`, `no_se_evaluan`, `por_tipo`
  `{nombre del tipo: n}` de los que se evalúan, `por_tipo_total` `{nombre del tipo: n}` sobre el total de
  la matriz, `version`, `validada`), `.docs_pliego` (`DocsPliego`: `pliego`, `anexos`,
  `circulares`, `listados` (los que lista el Portal), `total`, `faltan`), `.docs_ofertas_cargados`, `.docs_ofertas_leidos`, `.faltan` (tuple de
  `Falta`: `clave`, `cantidad`, `ofertas`; solo las que corresponden), `.probables` (los dos probables) y `.confirmables` (`{número de
  oferta: n}` que la confirmación en conjunto de `journey/bloque.py` ofrece a este usuario).
- `PorOferta.oferta`, `.numero`, `.evaluada`, `.cantidades` (`{estado: n}`), `.total` (suma), `.puntos`,
  `.propuestos`, `.docs_cargados`, `.docs_leidos`, `.tiene_hoja`, `.tiene_informe`, `.n(estado)`.
- `Punto.oferta`, `.numero_oferta`, `.requisito`, `.estado`, `.estado_nombre`, `.causa` (clave de
  `por_hacer.RESULTADOS`), `.causa_nombre`, `.confirmado` (la Comisión decidió), `.propuesto` (el
  sistema propone y la Comisión no confirmó), `.celda`, `.key` (`(id de la oferta, id del requisito)`).
- `filas(cuenta, oferta=None, estado=None)`: los puntos de un filtro; `estado` es uno de `ESTADOS` o
  de `FILTROS_EXTRA` (`propuestos`, `probables`, `informe`, `hoja`). Es el detalle de cada número: la cantidad de
  filas es el número (REQ-231).
- `diferencias(cuenta)`: las inconsistencias de la cuenta (lista de textos; vacía si todo cierra).
"""

from collections import Counter
from dataclasses import dataclass, field

from evaluon.accounts import permissions
from evaluon.audit.models import Channel
from evaluon.journey import memo, por_hacer

CUMPLE, PROB_CUMPLE, NO_CUMPLE, PROB_NO_CUMPLE, NO_APLICA, REVISAR, ESPERA = (
    "cumple", "prob_cumple", "no_cumple", "prob_no_cumple", "no_aplica", "revisar", "espera")
ESTADOS = (CUMPLE, PROB_CUMPLE, NO_CUMPLE, PROB_NO_CUMPLE, NO_APLICA, REVISAR, ESPERA)
NOMBRES = {CUMPLE: "Cumple", PROB_CUMPLE: "Probablemente cumple", NO_CUMPLE: "No cumple",
           PROB_NO_CUMPLE: "Probablemente no cumple", NO_APLICA: "No aplica",
           REVISAR: "Para revisar", ESPERA: "Espera un documento"}
# Los dos estados de lo que el sistema ve probable y la Comisión debe verificar.
PROBABLES_ESTADOS = (PROB_CUMPLE, PROB_NO_CUMPLE)
# Filtros del listado que no son un estado: los propuestos sin confirmar, los dos probables juntos y,
# dentro de «Espera un documento», lo que espera cada documento.
PROPUESTOS, PROBABLES, INFORME, HOJA = "propuestos", "probables", "informe", "hoja"
FILTROS_EXTRA = (PROPUESTOS, PROBABLES, INFORME, HOJA)
NOMBRES_EXTRA = {PROPUESTOS: "Propuestos por el sistema, sin confirmar",
                 PROBABLES: "Probables, a verificar",
                 INFORME: "Esperan el informe técnico", HOJA: "Esperan la hoja de compliance"}

# El estado de cada resultado visible de `por_hacer` (`RESULTADOS`). Los puntos sin determinar son
# «Para revisar», salvo el que se resuelve con una consulta externa (la hoja de compliance), que espera
# un documento, igual que el que espera el informe técnico, y los dos probables (`pc` y `pn`).
_DE_CLAVE = {
    por_hacer.OK: CUMPLE, por_hacer.NO: NO_CUMPLE, por_hacer.NA: NO_APLICA,
    por_hacer.ESP: ESPERA, por_hacer.DF: ESPERA, por_hacer.PE: REVISAR,
    por_hacer.PC: PROB_CUMPLE, por_hacer.PN: PROB_NO_CUMPLE,
    **{clave: REVISAR for clave in por_hacer.SIN_DETERMINAR
       if clave not in (por_hacer.DF, por_hacer.PC, por_hacer.PN)},
}
_PROPONE = (CUMPLE, NO_CUMPLE, NO_APLICA)


def state_of_key(clave):
    """El estado de la clave de `por_hacer.RESULTADOS` de un punto."""
    return _DE_CLAVE[clave]


def state_of(cell, waiting, quoted, evidence):
    """El estado de un punto (una celda de la matriz): el resultado vigente, que ya es la decisión de
    la Comisión si la hay (`por_hacer.visible_state`). `waiting`, `quoted` y `evidence`, como allá."""
    return _DE_CLAVE[por_hacer.visible_state(cell, waiting, quoted, evidence)]


@dataclass(frozen=True)
class Punto:
    """Un requisito mirado en una oferta, con su estado."""

    oferta: object
    requisito: object
    estado: str
    causa: str
    confirmado: bool
    propuesto: bool
    celda: object = field(default=None, repr=False, compare=False)

    @property
    def numero_oferta(self):
        return self.oferta.number

    @property
    def estado_nombre(self):
        return NOMBRES[self.estado]

    @property
    def causa_nombre(self):
        return por_hacer.RESULTADOS[self.causa]

    @property
    def key(self):
        return (self.oferta.pk, self.requisito.pk)


@dataclass(frozen=True)
class PorOferta:
    oferta: object
    evaluada: bool
    cantidades: dict
    puntos: tuple = field(default=(), repr=False)
    docs_cargados: int = 0
    docs_leidos: int = 0
    tiene_hoja: bool = False
    tiene_informe: bool = False

    @property
    def numero(self):
        return self.oferta.number

    def n(self, estado):
        return self.cantidades.get(estado, 0)

    @property
    def total(self):
        return sum(self.cantidades.values())

    @property
    def propuestos(self):
        return sum(1 for p in self.puntos if p.propuesto)


@dataclass(frozen=True)
class Requisitos:
    total: int = 0
    se_evaluan: int = 0
    por_tipo: dict = field(default_factory=dict)
    version: object = None
    validada: bool = False
    # El desglose por tipo sobre el total de la matriz (los que se evalúan y los que no): suma `total`.
    por_tipo_total: dict = field(default_factory=dict)

    @property
    def no_se_evaluan(self):
        return self.total - self.se_evaluan


@dataclass(frozen=True)
class DocsPliego:
    pliego: int = 0
    anexos: int = 0
    circulares: int = 0
    # Cuántos documentos del pliego y anexos lista el Portal (cargados, por tomar y no bajados).
    listados: int = 0
    # Cuántos de los que el Portal lista y no dejó bajar son el pliego general o su disposición, que ya
    # están en la normativa del sistema (T-460): no cuentan en `listados` ni en `faltan`.
    normativa: int = 0

    @property
    def total(self):
        return self.pliego + self.anexos + self.circulares

    @property
    def faltan(self):
        """Cuántos documentos del pliego y anexos lista el Portal y todavía no están cargados."""
        return max(0, self.listados - self.pliego - self.anexos)


# Lo que falta para dictaminar (`Falta.clave`).
F_INFORME, F_OK_INFORME, F_HOJA, F_REVISAR, F_PROPUESTOS, F_VERIFICAR = (
    "informe", "ok_informe", "hoja", "revisar", "propuestos", "verificar")


@dataclass(frozen=True)
class Falta:
    """Una cosa que falta para dictaminar: su clave, su cantidad y las ofertas (números) a las que
    toca. `cantidad` es el número que se muestra; su detalle es `filas(...)` con el filtro de la clave
    (`informe`, `hoja`, `revisar`, `propuestos`, `verificar` = los dos probables) o, en `ok_informe`, la cantidad de ofertas."""

    clave: str
    cantidad: int
    ofertas: tuple = ()


@dataclass(frozen=True)
class Cuenta:
    procedure: object
    ofertas: tuple
    puntos: tuple
    totales: dict
    propuestos_por_estado: dict
    requisitos: Requisitos
    docs_pliego: DocsPliego
    docs_ofertas_cargados: int
    docs_ofertas_leidos: int
    faltan: tuple
    confirmables: dict = field(default_factory=dict)
    # Cuántas ofertas tienen alguna evaluación y cuántas hay (para «Todas leídas y evaluadas»).
    ofertas_evaluadas: int = 0

    @property
    def para_revisar(self):
        return self.totales[REVISAR]

    @property
    def probables(self):
        """Los dos probables juntos (trabajo por hacer: verificarlos). No son propuestos."""
        return sum(self.totales[e] for e in PROBABLES_ESTADOS)

    @property
    def propuestos(self):
        return sum(self.propuestos_por_estado.values())

    def oferta(self, numero):
        return next((o for o in self.ofertas if o.numero == numero), None)

    def falta(self, clave):
        return next((f for f in self.faltan if f.clave == clave), None)


def _docs_de_ofertas(ofertas):
    """`{id de la oferta: [cargados, leídos]}`. Los documentos propios: sin el informe técnico del área,
    que no es de la oferta. Un documento está leído con la regla de `offers_service` (su último pedido de
    lectura terminó, o no hay pedido, y tiene una lectura), en una sola consulta para todos."""
    from django.db.models import Exists, OuterRef, Subquery

    from evaluon.offers.models import Document, DocumentKind, Reading
    from evaluon.tenders.models import Job, JobKind, JobStatus

    found = {o.pk: [0, 0] for o in ofertas}
    ultimo = (Job.objects.filter(kind=JobKind.READ_OFFER_DOCUMENT, target_id=OuterRef("pk"))
              .order_by("-requested_at", "-id").values("status")[:1])
    docs = (Document.objects.filter(offer__in=ofertas).exclude(kind=DocumentKind.INFORME_TECNICO)
            .annotate(leido=Exists(Reading.objects.filter(document=OuterRef("pk"))),
                      pedido=Subquery(ultimo))
            .values_list("offer_id", "leido", "pedido"))
    for offer_id, leido, pedido in docs:
        found[offer_id][0] += 1
        if leido and pedido in (None, JobStatus.DONE):
            found[offer_id][1] += 1
    return found


def _docs_pliego(procedure):
    from evaluon.journey.temas import s2_documentos, s3_circulares
    from evaluon.tenders.models import DocumentKind

    documentos = s2_documentos.documents_of(procedure)
    pliego = sum(1 for d in documentos if d.kind == DocumentKind.PLIEGO)
    listados, _ = s2_documentos.listed_count(procedure)
    return DocsPliego(pliego=pliego, anexos=len(documentos) - pliego,
                      circulares=len(s3_circulares.states(procedure)), listados=listados,
                      normativa=len(s2_documentos.in_normativa(procedure)))


def _requisitos(page):
    from evaluon.offers.services import sheets
    from evaluon.tenders.models import RequirementClass, VersionStatus

    version = page.version
    if version is None:
        return Requisitos()
    firmes = sheets.firm_requirements(version)
    tipos = Counter(r.category for r in page.requirements)
    tipos_total = Counter(r.category for r in firmes)
    return Requisitos(
        total=len(firmes), se_evaluan=len(page.requirements),
        por_tipo={RequirementClass(clave).label: n for clave, n in tipos.items()},
        version=version, validada=version.status == VersionStatus.VALIDATED,
        por_tipo_total={RequirementClass(clave).label: n for clave, n in tipos_total.items()})


def of_procedure(user, procedure):
    """La cuenta del procedimiento para `user`, calculada una vez por pedido. Respeta los permisos de
    las pantallas: sin rol de la Comisión ni lectura, la matriz se rechaza (`RoleRejected`)."""
    return memo.once(("cuenta", getattr(user, "pk", None), procedure.pk),
                     lambda: _compute(user, procedure))


def _compute(user, procedure):
    from evaluon.journey import bloque

    with permissions.viewing(user):
        page = memo.matrix_page(user, procedure.pk, channel=Channel.SCREEN)
    found = por_hacer.de(page)
    estados = found.estados  # la clasificación de «probable» sale de una sola función (`inclination`)
    evaluadas = {s.offer.pk for s in page.statuses if s.evaluated}
    waiting = por_hacer.waiting_cells(page)
    technical = por_hacer.technical_cells(page)
    status_of = {s.offer.pk: s for s in page.statuses}
    docs = _docs_de_ofertas(page.offers)

    puntos, por_oferta = [], []
    for offer in page.offers:
        propios = []
        if offer.pk in evaluadas:
            for requirement in page.requirements:
                key = (offer.pk, requirement.pk)
                clave = estados[key]
                estado = _DE_CLAVE[clave]
                confirmado = (clave not in (por_hacer.ESP, por_hacer.PE)
                              and (key in technical or key not in found.claves_por_decidir))
                propios.append(Punto(
                    oferta=offer, requisito=requirement, estado=estado, causa=clave,
                    confirmado=confirmado,
                    propuesto=estado in _PROPONE and key in found.claves_por_decidir,
                    celda=page.cells[key]))
        puntos += propios
        counted = Counter(p.estado for p in propios)
        status = status_of[offer.pk]
        por_oferta.append(PorOferta(
            oferta=offer, evaluada=offer.pk in evaluadas,
            cantidades={e: counted.get(e, 0) for e in ESTADOS}, puntos=tuple(propios),
            docs_cargados=docs[offer.pk][0], docs_leidos=docs[offer.pk][1],
            tiene_hoja=bool(status.sheets), tiene_informe=bool(status.reports)))
    totales = {e: sum(o.n(e) for o in por_oferta) for e in ESTADOS}
    propuestos = Counter(p.estado for p in puntos if p.propuesto)

    # Lo que falta: solo lo que corresponde (cantidad mayor que cero).
    sin_informe = {p.numero_oferta for p in puntos if p.causa == por_hacer.ESP
                   and not por_oferta_de(por_oferta, p).tiene_informe}
    puntos_informe = sum(1 for p in puntos if p.causa == por_hacer.ESP
                         and p.numero_oferta in sin_informe)
    sin_hoja = {p.numero_oferta for p in puntos if p.causa == por_hacer.DF
                and not por_oferta_de(por_oferta, p).tiene_hoja}
    puntos_hoja = sum(1 for p in puntos if p.causa == por_hacer.DF
                      and p.numero_oferta in sin_hoja)
    falta = []
    if puntos_informe:
        falta.append(Falta(F_INFORME, puntos_informe, tuple(sorted(sin_informe))))
    if found.n_informes_sin_ok:
        falta.append(Falta(F_OK_INFORME, found.n_informes_sin_ok,
                           tuple(sorted(o.number for o in found.informes_sin_ok))))
    if puntos_hoja:
        falta.append(Falta(F_HOJA, puntos_hoja, tuple(sorted(sin_hoja))))
    if totales[REVISAR]:
        falta.append(Falta(F_REVISAR, totales[REVISAR],
                           tuple(sorted({p.numero_oferta for p in puntos if p.estado == REVISAR}))))
    if totales[PROB_CUMPLE] + totales[PROB_NO_CUMPLE]:
        falta.append(Falta(F_VERIFICAR, totales[PROB_CUMPLE] + totales[PROB_NO_CUMPLE],
                           tuple(sorted({p.numero_oferta for p in puntos
                                         if p.estado in PROBABLES_ESTADOS}))))
    if propuestos:
        falta.append(Falta(F_PROPUESTOS, sum(propuestos.values()),
                           tuple(sorted({p.numero_oferta for p in puntos if p.propuesto}))))
    number_of = {o.pk: o.number for o in page.offers}
    return Cuenta(
        procedure=procedure, ofertas=tuple(por_oferta), puntos=tuple(puntos), totales=totales,
        propuestos_por_estado={e: propuestos.get(e, 0) for e in _PROPONE},
        requisitos=_requisitos(page), docs_pliego=_docs_pliego(procedure),
        docs_ofertas_cargados=sum(o.docs_cargados for o in por_oferta),
        docs_ofertas_leidos=sum(o.docs_leidos for o in por_oferta), faltan=tuple(falta),
        confirmables={number_of[pk]: n for pk, n in bloque.counts(page, user).items() if n},
        ofertas_evaluadas=len(evaluadas))


def por_oferta_de(por_oferta, punto):
    return next(o for o in por_oferta if o.oferta.pk == punto.oferta.pk)


def filas(cuenta, oferta=None, estado=None):
    """Los puntos de un filtro, en el orden de la lista (por oferta y, dentro de cada una, por requisito).
    `oferta` es un número de oferta (o `None`: todas); `estado`, uno de `ESTADOS` o de `FILTROS_EXTRA`
    (o `None`: todos). Es el detalle de cada número de las vistas simples."""
    sin_informe = {o.numero for o in cuenta.ofertas if not o.tiene_informe}
    sin_hoja = {o.numero for o in cuenta.ofertas if not o.tiene_hoja}

    def coincide(p):
        if estado is None:
            return True
        if estado == PROPUESTOS:
            return p.propuesto
        if estado == PROBABLES:
            return p.estado in PROBABLES_ESTADOS
        if estado == INFORME:
            return p.causa == por_hacer.ESP and p.numero_oferta in sin_informe
        if estado == HOJA:
            return p.causa == por_hacer.DF and p.numero_oferta in sin_hoja
        return p.estado == estado

    return [p for p in cuenta.puntos
            if (oferta is None or p.numero_oferta == oferta) and coincide(p)]


def diferencias(cuenta):
    """Las inconsistencias de la cuenta: por oferta evaluada, que la suma de los siete estados sea la
    cantidad de requisitos que se evalúan; y que los totales sean la suma de las ofertas."""
    found = []
    for o in cuenta.ofertas:
        if o.evaluada and o.total != cuenta.requisitos.se_evaluan:
            found.append(f"Oferta {o.numero}: los siete estados suman {o.total} y los requisitos "
                         f"que se evalúan son {cuenta.requisitos.se_evaluan}")
        if not o.evaluada and o.total:
            found.append(f"Oferta {o.numero}: no está evaluada y tiene {o.total} puntos")
    for e in ESTADOS:
        if cuenta.totales[e] != len(filas(cuenta, estado=e)):
            found.append(f"{NOMBRES[e]}: el total {cuenta.totales[e]} no es la suma de las ofertas")
    return found

