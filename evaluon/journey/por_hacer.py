"""Lo que hay por hacer en la evaluación de un procedimiento: la única definición de los nombres y
de las cuentas (feature 025, T-377; REQ-187, REQ-188, REQ-189, REQ-190).

Un **punto** es un requisito mirado en una oferta. Todas las pantallas de las secciones (los
mosaicos de «Evaluación y dictamen» y su lista «Por hacer», el contador del menú, la portada, el
mapa del proceso, el Cuadro de cumplimiento y el resumen de la propuesta) toman de acá sus números
y sus nombres; ninguna cuenta por su lado. Todo sale de la página de la matriz que ya se usa
(`memo.matrix_page`): lo único que se suma son tres consultas por procedimiento para saber qué
subsanaciones esperan una decisión (no una por punto). Solo lee: no decide nada (P3).

**Resultado de un punto** (REQ-188), el que ven todas las pantallas (`RESULTADOS`): `ok` Cumple,
`no` No cumple (incluye «no se encontró el documento»), `nd` No determinado, `na` No aplica, `esp`
Espera el informe técnico y `pe` Sin resultado. Los puntos de una fila técnica cuya oferta no tiene
todavía el ok del informe esperan ese informe, aunque el sistema ya tenga una propuesta para ellos:
su decisión es el ok del informe, no la de la Comisión punto por punto.

**Punto por decidir:** tiene resultado, la Comisión no lo confirmó, corrigió ni rechazó, y no
espera el informe técnico. **Punto decidido:** el que la Comisión confirmó o corrigió, o el de una
fila técnica cuyo informe ya tiene el ok (lo decidió ese ok). Un punto que la Comisión rechazó queda
«Sin resultado» hasta una evaluación nueva: no está ni decidido ni por decidir.

**Invariantes** (para cualquier procedimiento; los prueba `tests/journey/test_por_hacer.py`):
1. total de puntos = cumple + no cumple + no determinado + no aplica + espera el informe técnico +
   sin resultado;
2. T (`de_los_que_no_esperan`, los puntos que se deciden) = total − espera el informe técnico − sin
   resultado;
3. decididos + por decidir = T.
Una oferta sin evaluar no aporta puntos.

**Por hacer** tiene tres clases (REQ-188): los puntos por decidir, los informes técnicos por cargar
(y los que esperan el ok de la Comisión) y las observaciones por decidir. Un punto por decidir se
cuenta una vez, tenga o no una pregunta del sistema o una subsanación por decidir: son parte de su
punto (REQ-190). Las de un punto ya decidido no cuentan como por hacer, pero se siguen viendo.
"""

from collections import Counter
from dataclasses import dataclass, field

from evaluon.assessment import not_applicable
from evaluon.assessment.models import Action, Doubt, Outcome
from evaluon.assessment.services import discards as discards_service
from evaluon.assessment.services import matrix as matrix_service
from evaluon.assessment.services import remedy as remedy_service
from evaluon.journey import memo

# --- Los nombres (REQ-187, REQ-188) ---------------------------------------------------------------

POR_HACER = "Por hacer"
PUNTO, PUNTOS = "punto", "puntos"

OK, NO, ND, NA, ESP, PE = "ok", "no", "nd", "na", "esp", "pe"
# El orden en que se listan los seis resultados y el nombre de cada uno.
RESULTADOS = {OK: "Cumple", NO: "No cumple", ND: "No determinado", NA: "No aplica",
              ESP: "Espera el informe técnico", PE: "Sin resultado"}

# Las tres clases de lo que hay por hacer.
CLASE_PUNTOS = "Puntos por decidir"
CLASE_INFORMES = "Informes técnicos por cargar"
CLASE_OBSERVACIONES = "Observaciones por decidir"
CLASES = (CLASE_PUNTOS, CLASE_INFORMES, CLASE_OBSERVACIONES)


def plural(n, uno, varios):
    """«1 punto», «2 puntos»."""
    return f"{n} {uno if n == 1 else varios}"


def puntos(n):
    return plural(n, PUNTO, PUNTOS)


# --- El resultado de cada punto -------------------------------------------------------------------


def technical_cells(page):
    """Los puntos de las filas técnicas (con el ok del informe pendiente o ya dado): se deciden con
    el ok del informe del área, no punto por punto."""
    return {(status.offer.pk, row.requirement.pk)
            for status in page.statuses for row in status.technical}


def waiting_cells(page):
    """Los puntos de filas técnicas cuya oferta todavía no tiene el ok del informe técnico."""
    return {(status.offer.pk, row.requirement.pk)
            for status in page.statuses for row in status.technical if not row.approved}


def bucket(cell):
    """En qué estado cuenta una celda: `ok`, `no`, `nd`, `pe` o `na`. Sin resultado, rechazada o a
    la espera del informe técnico es `pe`; un requisito que no aplica nunca es «cumple» (T-240)."""
    if cell.result is None or cell.effective_outcome is None:
        return PE
    if cell.effective_key == not_applicable.KEY:
        return NA
    if cell.reason == Doubt.PENDIENTE_INFORME_TECNICO:
        return PE
    if cell.effective_outcome == Outcome.CUMPLE:
        return OK
    if cell.effective_outcome in (Outcome.NO_CUMPLE, Outcome.SIN_DOCUMENTO):
        return NO
    return ND


def visible_state(cell, waiting):
    """La clave de `RESULTADOS` de un punto, la que ven todas las pantallas: `bucket` y `esp` para
    lo que espera el informe técnico. `waiting` es `True` si el punto es de una fila técnica sin el
    ok del informe."""
    found = bucket(cell)
    if found in (OK, NO, ND) and cell.result is not None and waiting:
        return ESP
    if found == PE and cell.result is not None and cell.reason == Doubt.PENDIENTE_INFORME_TECNICO:
        return ESP
    return found


def visible_counts(page):
    """`{numero de oferta: Counter de resultados}` de las ofertas evaluadas."""
    waiting = waiting_cells(page)
    return {status.offer.number: Counter(
        visible_state(page.cells[(status.offer.pk, r.pk)], (status.offer.pk, r.pk) in waiting)
        for r in page.requirements) for status in page.statuses if status.evaluated}


# --- La subsanación de un punto -------------------------------------------------------------------


def is_remediable(result, effective):
    """`remedy.is_remediable(result)` con el resultado que rige ya conocido: «no se encontró el
    documento» o «falta la hoja de compliance»."""
    if effective == Outcome.SIN_DOCUMENTO:
        return True
    return (effective == Outcome.NO_DETERMINADO == result.outcome
            and result.doubt == Doubt.EXTERNO)


def _undecided_remedies(page):
    """Las claves `(oferta, requisito)` de los puntos con una subsanación por decidir: el resultado
    admite subsanación y la Comisión no la pidió ni decidió no pedirla. Con consultas para todos
    los resultados juntos, no una por punto."""
    remediable = {key: cell.result.pk for key, cell in page.cells.items()
                  if cell.result is not None and is_remediable(cell.result, cell.effective_outcome)}
    if not remediable:
        return set()
    ids = list(remediable.values())
    declined = remedy_service.declined_for(ids)
    path = remedy_service.path_decisions_for(ids)
    return {key for key, pk in remediable.items()
            if pk not in declined
            and not any(d.action == Action.PEDIR_SUBSANACION for d in path.get(pk, ()))}


# --- Las cuentas ----------------------------------------------------------------------------------


@dataclass(frozen=True)
class Punto:
    """Un punto por decidir, con su resultado propuesto, su pregunta abierta y su subsanación."""

    offer: object
    requirement: object
    cell: object
    estado: str  # `ok`, `no`, `nd`, `na` o `pe`: nunca `esp`
    preguntas: tuple = ()  # las preguntas del sistema abiertas de este punto
    subsanacion: bool = False  # tiene una subsanación por decidir

    @property
    def key(self):
        return (self.offer.pk, self.requirement.pk)

    @property
    def pregunta(self):
        return self.preguntas[0] if self.preguntas else None


@dataclass(frozen=True)
class PorHacer:
    """Las cuentas de la evaluación de un procedimiento (ver el módulo)."""

    requisitos: int
    ofertas: int  # las evaluadas: el total de puntos es requisitos × ofertas
    por_oferta: dict  # {número de oferta: Counter de resultados}, de las ofertas evaluadas
    por_resultado: Counter
    decididos: int
    de_los_que_no_esperan: int  # T: los puntos decididos y los por decidir: «D de T»
    por_decidir_de: dict  # {número de oferta: cuántos puntos por decidir}
    decididos_de: dict  # {número de oferta: cuántos puntos decididos}
    puntos: tuple  # los `Punto` por decidir, en el orden de la matriz (requisito y oferta)
    informes_por_cargar: tuple  # las ofertas con filas técnicas sin el ok y sin informe cargado
    informes_sin_ok: tuple  # las ofertas con el informe cargado y su ok pendiente
    observaciones: tuple  # las observaciones propuestas sin decidir
    preguntas_de_decididos: int = 0  # abiertas, de puntos YA DECIDIDOS (no cuentan en «Por hacer»)
    subsanaciones_de_decididos: int = 0
    claves_por_decidir: frozenset = field(default_factory=frozenset)

    @property
    def total_puntos(self):
        return sum(self.por_resultado.values())

    @property
    def por_decidir(self):
        return len(self.puntos)

    def cuantos(self, estado, *, sin_decidir=False):
        """Cuántos puntos tienen ese resultado o, con `sin_decidir`, cuántos de ellos son por
        decidir."""
        if sin_decidir:
            return sum(1 for p in self.puntos if p.estado == estado)
        return self.por_resultado.get(estado, 0)

    @property
    def no_determinados(self):
        """Los no determinados que son por decidir."""
        return self.cuantos(ND, sin_decidir=True)

    @property
    def no_determinados_con_pregunta(self):
        return sum(1 for p in self.puntos if p.estado == ND and p.preguntas)

    @property
    def no_determinados_con_subsanacion(self):
        return sum(1 for p in self.puntos if p.estado == ND and p.subsanacion)

    @property
    def cumple_sin_confirmar(self):
        return self.cuantos(OK, sin_decidir=True)

    @property
    def no_cumple_sin_confirmar(self):
        return self.cuantos(NO, sin_decidir=True)

    @property
    def no_aplica_sin_confirmar(self):
        return self.cuantos(NA, sin_decidir=True)

    @property
    def preguntas(self):
        """Las preguntas abiertas de los puntos por decidir."""
        return sum(len(p.preguntas) for p in self.puntos)

    @property
    def subsanaciones(self):
        """Los puntos por decidir con una subsanación por decidir."""
        return sum(1 for p in self.puntos if p.subsanacion)

    @property
    def n_informes_por_cargar(self):
        return len(self.informes_por_cargar)

    @property
    def n_informes_sin_ok(self):
        return len(self.informes_sin_ok)

    @property
    def n_observaciones(self):
        return len(self.observaciones)

    @property
    def total(self):
        """El total de «Por hacer»: puntos por decidir, informes técnicos y observaciones."""
        return (self.por_decidir + self.n_informes_por_cargar + self.n_informes_sin_ok
                + self.n_observaciones)

    @property
    def evaluada(self):
        return self.ofertas > 0


def informes_pendientes(page):
    """Los estados de las ofertas con alguna fila técnica ya evaluada y sin ok vigente."""
    return [status for status in page.statuses
            if any(not row.approved
                   and page.cells[(status.offer.pk, row.requirement.pk)].result is not None
                   for row in status.technical
                   if (status.offer.pk, row.requirement.pk) in page.cells)]


def _compute(page):
    technical = technical_cells(page)
    waiting = waiting_cells(page)
    evaluated = [s for s in page.statuses if s.evaluated]
    por_oferta = {s.offer.number: Counter() for s in evaluated}
    shown = {s.offer.number for s in evaluated}
    remedies = _undecided_remedies(page)
    questions = {}
    for status in page.statuses:
        for question in status.open_questions:
            questions.setdefault((question.offer_id, question.requirement_id), []).append(question)
    puntos_por_decidir, decididos, decididas = [], 0, set()
    por_decidir_de, decididos_de = {}, {}
    for requirement in page.requirements:
        for offer in page.offers:
            key = (offer.pk, requirement.pk)
            cell = page.cells[key]
            state = visible_state(cell, key in waiting)
            if offer.number in shown:
                por_oferta[offer.number][state] += 1
            # Los puntos que se deciden («T») son los que no esperan el informe técnico y tienen
            # resultado: T = total − espera el informe técnico − sin resultado. Un punto rechazado
            # queda «Sin resultado» y no entra.
            if state in (ESP, PE):
                continue
            if key in technical:  # fila técnica con el ok del informe: lo decidió ese ok
                decidido = True
            else:
                decidido = cell.state != matrix_service.PENDING
            if decidido:
                decididos += 1
                decididos_de[offer.number] = decididos_de.get(offer.number, 0) + 1
                decididas.add(key)
            else:
                puntos_por_decidir.append(Punto(
                    offer=offer, requirement=requirement, cell=cell, estado=state,
                    preguntas=tuple(questions.get(key, ())), subsanacion=key in remedies))
                por_decidir_de[offer.number] = por_decidir_de.get(offer.number, 0) + 1
    claves = frozenset(p.key for p in puntos_por_decidir)
    pending_offers = informes_pendientes(page)
    sin_informe = tuple(s.offer for s in pending_offers if not s.reports)
    con_informe = tuple(s.offer for s in pending_offers if s.reports)
    return PorHacer(
        requisitos=len(page.requirements), ofertas=len(evaluated), por_oferta=por_oferta,
        por_resultado=sum(por_oferta.values(), Counter()), decididos=decididos,
        de_los_que_no_esperan=decididos + len(puntos_por_decidir),
        por_decidir_de=por_decidir_de, decididos_de=decididos_de,
        puntos=tuple(puntos_por_decidir), informes_por_cargar=sin_informe,
        informes_sin_ok=con_informe,
        observaciones=tuple(u for u in discards_service.units(page)
                            if u.state == discards_service.PROPOSED),
        preguntas_de_decididos=sum(len(qs) for k, qs in questions.items() if k in decididas),
        subsanaciones_de_decididos=len(remedies & decididas), claves_por_decidir=claves)


def de(page):
    """Las cuentas de la evaluación de `page` (una `matrix_page`), calculadas una vez por pedido
    (`memo.once`) para esa página."""
    cached_page, found = memo.once(("por_hacer", id(page)), lambda: (page, _compute(page)))
    return found if cached_page is page else _compute(page)
