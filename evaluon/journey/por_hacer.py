"""Lo que hay por hacer en la evaluación de un procedimiento: la única definición de los nombres y
de las cuentas (feature 025, T-377; REQ-187, REQ-188, REQ-189, REQ-190; feature 026, T-381,
REQ-198).

Un **punto** es un requisito mirado en una oferta. Todas las pantallas de las secciones (los
mosaicos de «Evaluación y dictamen» y su lista «Por hacer», el contador del menú, la portada, el
mapa del proceso, el Cuadro de cumplimiento y el resumen de la propuesta) toman de acá sus números
y sus nombres; ninguna cuenta por su lado. Todo sale de la página de la matriz que ya se usa
(`memo.matrix_page`): lo único que se suma son dos consultas por procedimiento para saber qué
subsanaciones esperan una decisión y, solo cuando una pantalla pide el reparto por resultado, una
para saber qué propuestas tienen una cita de la oferta (no una por punto; el contador del menú no la
paga). Solo lee: no decide nada (P3).

**Resultado de un punto** (REQ-188, REQ-198, REQ-211), el que ven todas las pantallas
(`RESULTADOS`): `ok` Cumple, `no` No cumple (solo el «no cumple» guardado), los cuatro del punto sin
determinar (`SIN_DETERMINAR`: `ne` Sin dato suficiente para decidir, `cs` Falta saber si este punto
aplica, `fd` Falta el documento, `ei` Evidencia insuficiente en la oferta, `df` Se resuelve con una
consulta externa y `nse` No se pudo evaluar), `na` No aplica, `esp`
Espera el informe técnico y `pe` Sin resultado. Los seis sin determinar son el «no determinado»
guardado (P3), nombrado por su causa con la regla del ADR-0083 (`cause`); `nse` (feature 028, T-408)
es el del punto cuyo pedido al modelo no respondió (`Doubt.NO_SE_PUDO_EVALUAR`). Con ellos, «no se
encontró el documento» es «Falta el documento» (T-421, REQ-222): el resultado guardado
no cambia; `cs` sale de `facts.regla = condicion_sin_determinar`, nunca de palabras del texto. Los puntos de una fila técnica cuya oferta no tiene
todavía el ok del informe esperan ese informe, aunque el sistema ya tenga una propuesta para ellos:
su decisión es el ok del informe, no la de la Comisión punto por punto.

**Punto por decidir:** tiene resultado, la Comisión no lo confirmó, corrigió ni rechazó, y no
espera el informe técnico. **Punto decidido:** el que la Comisión confirmó o corrigió, o el de una
fila técnica cuyo informe ya tiene el ok (lo decidió ese ok). Un punto que la Comisión rechazó queda
«Sin resultado» hasta una evaluación nueva: no está ni decidido ni por decidir.

**Probables** (feature 034, T-492; REQ-246 a REQ-249): `pc` «Probablemente cumple» y `pn` «Probablemente no
cumple» son el punto sin determinar y sin decisión de la Comisión hacia el que se inclina la evidencia
guardada; salen solo de `assessment.inclination` (`cause_of`, con la evidencia que dan `evidence_of_page` y
`PorHacer.evidencias`: una consulta para todos los puntos, memorizada por pedido). `bucket` y
`visible_state` piden la evidencia sin valor por defecto: ninguna pantalla nombra un punto sin ella. Un
punto que espera un documento (`holds`) no se clasifica. En las cuentas son trabajo por hacer
(`PorHacer.probables`), no «propuestos» ni «para revisar».

**Invariantes** (para cualquier procedimiento; los prueba `tests/journey/test_por_hacer.py`):
1. total de puntos = la suma de los once resultados: cumple + no cumple + sin dato suficiente + falta saber si
   aplica + falta el documento + evidencia insuficiente + se resuelve con una consulta externa + no se pudo evaluar + no aplica + espera el
   informe técnico + sin resultado;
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
from functools import cached_property

from evaluon.assessment import absence as absence_rule
from evaluon.assessment import calculations, condition as condition_rule, inclination, not_applicable
from evaluon.assessment.models import Action, Doubt, Outcome
from evaluon.assessment.signature import RULE as SIGNATURE_RULE
from evaluon.assessment.services import discards as discards_service
from evaluon.assessment.services import matrix as matrix_service
from evaluon.assessment.services import remedy as remedy_service
from evaluon.journey import basis, memo

# --- Los nombres (REQ-187, REQ-188) ---------------------------------------------------------------

POR_HACER = "Por hacer"
PUNTO, PUNTOS = "punto", "puntos"

OK, NO, NE, EI, DF, NSE, NA, ESP, PE = ("ok", "no", "ne", "ei", "df", "nse", "na", "esp", "pe")
# T-421 (REQ-222): `ne` («No encontrado en la oferta») se partió por su causa. `ne` queda para el punto
# con lectura pero sin el dato (`sin_dato`), con el nombre «Sin dato suficiente para decidir»; `cs` es
# el punto condicional cuya condición no se pudo saber y `fd` el documento que el pliego exige y no está.
CS, FD = "cs", "fd"
# T-440 (REQ-224) y T-492 (REQ-246 a REQ-249, ADR-0109): `pc` («Probablemente cumple») y `pn`
# («Probablemente no cumple») son el punto sin determinar hacia el que se inclina la evidencia guardada.
# La única definición es `assessment.inclination` (campos cerrados; ninguna palabra del texto libre):
# `cause_of` la lee y ninguna otra parte decide. Solo cambia el nombre: el resultado guardado sigue
# siendo «no determinado» y el punto se decide uno por uno; en la cuenta única son dos estados propios.
PC, PN = "pc", "pn"
# El punto sin determinar (el «no determinado» guardado), nombrado por su causa (ADR-0083). `nse`
# (T-408, REQ-206): el punto cuya lectura no obtuvo respuesta; su causa no es la oferta sino la
# evaluación, y por eso lleva su propio nombre.
SIN_DETERMINAR = (NE, CS, FD, PC, PN, EI, DF, NSE)
# Las causas en que la opinión dice qué falta («Qué falta», «Dónde se buscó»).
CAUSAS_DE_FALTA = (NE, CS, FD, PC, PN, EI)
# El orden en que se listan los nueve resultados y el nombre de cada uno.
RESULTADOS = {OK: "Cumple", NO: "No cumple", NE: "Sin dato suficiente para decidir",
              CS: "Falta saber si este punto aplica", FD: "Falta el documento",
              PC: "Probablemente cumple", PN: "Probablemente no cumple",
              EI: "Evidencia insuficiente en la oferta", DF: "Se resuelve con una consulta externa",
              NSE: "No se pudo evaluar",
              NA: "No aplica", ESP: "Espera el informe técnico", PE: "Sin resultado"}
# El «Cumple» al que solo le falta mirar la firma en el original (T-413, REQ-213, ADR-0093): no es un
# resultado aparte, es el nombre de ese «Cumple» en la ficha del punto y en la exportación.
NOMBRE_FIRMA = "Cumple, falta mirar la firma"
# El tono de cada sin determinar (REQ-198), definido una sola vez: el mismo en la celda del Cuadro,
# el mosaico de su causa, la dona, la caja «Opinión del sistema» y el ícono. Son tonos que ya existen
# en `diseno/tokens.css`: `nd` (--nd), `mute` (--s2, la serie neutra) y `ext` (--ext, lo externo).
# `okp` y `nop` (T-492): el verde y el rojo claros de los dos probables (los estilos son de otra tarea).
TONOS = {NE: "nd", CS: "nd", FD: "nd", PC: "okp", PN: "nop", EI: "mute", DF: "ext", NSE: "nd"}
# En las cuentas, en singular y en plural: «1 no encontrado en la oferta», «3 con evidencia
# insuficiente», «2 se resuelven con una consulta externa».
EN_CUENTAS = {NE: ("sin dato suficiente para decidir", "sin dato suficiente para decidir"),
              CS: ("falta saber si aplica", "faltan por saber si aplican"),
              FD: ("sin el documento exigido", "sin el documento exigido"),
              PC: ("probablemente cumple", "probablemente cumplen"),
              PN: ("probablemente no cumple", "probablemente no cumplen"),
              EI: ("con evidencia insuficiente", "con evidencia insuficiente"),
              DF: ("se resuelve con una consulta externa",
                   "se resuelven con una consulta externa"),
              NSE: ("no se pudo evaluar", "no se pudieron evaluar")}

# Las tres clases de lo que hay por hacer.
CLASE_PUNTOS = "Puntos para revisar"
CLASE_INFORMES = "Informes técnicos por cargar"
CLASE_OBSERVACIONES = "Observaciones por decidir"
CLASES = (CLASE_PUNTOS, CLASE_INFORMES, CLASE_OBSERVACIONES)


def plural(n, uno, varios):
    """«1 punto», «2 puntos»."""
    return f"{n} {uno if n == 1 else varios}"


def puntos(n):
    return plural(n, PUNTO, PUNTOS)


def cuenta(clave, n):
    """«N no encontrados en la oferta», «N con evidencia insuficiente», «N se resuelven con una
    consulta externa» (y su singular)."""
    return plural(n, *EN_CUENTAS[clave])


# --- La causa de un punto sin determinar (REQ-198, ADR-0083) ----------------------------------------

# Por el motivo guardado (`Doubt`). Los que no están en ninguno de los tres (duda, lectura
# incompleta, sin motivo) se nombran según tengan o no una cita de la oferta.
NOT_FOUND_DOUBTS = frozenset({Doubt.SIN_DATO, Doubt.NO_SE_PUDO_LEER})
INSUFFICIENT_DOUBTS = frozenset({Doubt.SIN_CORROBORAR, Doubt.SIN_CITA, Doubt.CONTRADICCION,
                                 Doubt.EN_PORTAL, Doubt.FALTA_COINCIDENCIA})
MISSING_DOCUMENT_DOUBTS = frozenset({Doubt.EXTERNO})
NOT_EVALUATED_DOUBTS = frozenset({Doubt.NO_SE_PUDO_EVALUAR})


def doubt_of(result):
    """El motivo guardado de un resultado «no determinado» (vacío si el sistema propuso otra cosa: la
    Comisión lo corrigió a «no determinado» sin motivo)."""
    if result is None or result.outcome != Outcome.NO_DETERMINADO:
        return ""
    return result.doubt or ""


def needs_quote(result):
    """Si el nombre del «no determinado» de `result` depende de que tenga una cita de la oferta."""
    doubt = doubt_of(result)
    return doubt not in (NOT_FOUND_DOUBTS | INSUFFICIENT_DOUBTS | MISSING_DOCUMENT_DOUBTS
                         | NOT_EVALUATED_DOUBTS)


def cause(doubt, quoted):
    """`NE`, `EI`, `DF` o `NSE` de un punto sin determinar, con la regla del ADR-0083: por el motivo
    guardado y, para la duda, la lectura incompleta o sin motivo, según tenga (`quoted`) o no una
    cita de la oferta."""
    if doubt in NOT_EVALUATED_DOUBTS:
        return NSE
    if doubt in MISSING_DOCUMENT_DOUBTS:
        return DF
    if doubt in NOT_FOUND_DOUBTS:
        return NE
    if doubt in INSUFFICIENT_DOUBTS:
        return EI
    return EI if quoted else NE


def _dict(value):
    return value if isinstance(value, dict) else {}


def _dicts(value):
    return [item for item in value if isinstance(item, dict)] if isinstance(value, (list, tuple)) else []


def _has_text(cite):
    return isinstance(cite.get("texto"), str) and bool(cite["texto"].strip())


def finds_text(result):
    """Si el punto sin determinar, que dice «falta un dato», trae algo que el sistema SÍ encontró en la
    oferta y la pantalla puede mostrar (ADR-0083; feature 028, T-397): la cita que la revisión de la
    ausencia ubicó como posible contradicción, el texto ubicado de la oferta sobre una condición que no
    se pudo saber, o una cifra de la oferta de una cuenta que no se pudo hacer. Solo lee `facts`, con
    tolerancia a un valor de otra forma: sin esas claves, `False`."""
    facts = _dict(getattr(result, "facts", None))
    found = _dict(facts.get("ausencia"))
    if found.get("resultado") == absence_rule.CONTRADICTED and any(
            q.get("tipo") != "portal" and _has_text(q)
            for q in _dicts(_dict(found.get("revision")).get("citas_ubicadas"))):
        return True
    verified = _dict(facts.get("condicion_verificada"))
    if facts.get("regla") == condition_rule.RULE_UNSURE and any(
            _has_text(c) for c in _dicts(verified.get("citas"))):
        return True
    cuenta = _dict(facts.get("cuenta"))
    return (cuenta.get("tipo") in (calculations.TYPE_PERCENT, calculations.TYPE_MODULES)
            and cuenta.get("resultado") == calculations.NOT_CALCULATED
            and any(f.get("fuente") == calculations.SOURCE_OFFER for f in _dicts(cuenta.get("cifras"))))


def first_conclusion(facts):
    """Lo que concluyó la primera lectura, «cumple» o «no cumple», de lo guardado en
    `facts["condiciones"][i]["resultado_modelo"]` (lo que dijo el modelo de cada condición, antes de
    la revisión), con la regla de `prompting.derive_result`: una que no cumple basta; si no, todas
    cumplen. Vacío si no se puede saber. Es un dato estructurado: nunca se lee del texto libre."""
    said = [c.get("resultado_modelo") for c in (_dict(facts).get("condiciones") or [])
            if isinstance(c, dict)]
    if not said:
        # T-470: una regla por código («Cumple» de la presentación por el Portal) no guarda condiciones: la
        # conclusión que la segunda lectura revisó es `facts.verificador.antes.resultado` (campo cerrado).
        before = _dict(_dict(_dict(facts).get("verificador")).get("antes")).get("resultado")
        return {"cumple": "cumple", "no_cumple": "no cumple"}.get(before, "") if isinstance(
            before, str) else ""
    if "no_cumple" in said:
        return "no cumple"
    return "cumple" if all(s == "cumple" for s in said) else ""


def cause_of(result, quoted, evidence):
    """`cause` de un resultado: `quoted` dice si tiene una cita de la oferta y `evidence` es su
    `inclination.Evidence` (obligatoria: sin ella una pantalla podría nombrar el punto por su cuenta).
    `PC`/`PN` salen solo de `inclination.inclination` (REQ-246 a REQ-248); un «falta un dato» con un
    texto o una cifra de la oferta a la vista es «Evidencia insuficiente» (T-397, ADR-0083)."""
    named = cause(doubt_of(result), quoted)
    if result is not None and result.outcome == Outcome.NO_DETERMINADO:
        kind = inclination.inclination(evidence)
        if kind:
            return PC if kind == inclination.CUMPLE else PN
    if (named in (NE, EI) and result is not None and result.outcome == Outcome.NO_DETERMINADO
            and _dict(result.facts).get("regla") == condition_rule.RULE_UNSURE):
        return CS  # T-421: la condición no se pudo saber (dato estructurado, no el texto)
    if named == NE and doubt_of(result) == Doubt.SIN_DATO and finds_text(result):
        return EI
    return named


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


def _evidence_of_cell(cell, evidence):
    """La `Evidence` de la celda dentro de `evidence` (`{id del resultado: Evidence}`, ver
    `evidence_of_page`): solo se clasifica el punto sin decisión de la Comisión. Un resultado por
    clasificar que falta en `evidence` es un error (KeyError), no una diferencia silenciosa."""
    result = cell.result
    if (result is None or result.outcome != Outcome.NO_DETERMINADO
            or cell.state != matrix_service.PENDING):
        return inclination.Evidence()
    return evidence[result.pk]


def bucket(cell, quoted, evidence):
    """En qué estado cuenta una celda: `ok`, `no`, uno de `SIN_DETERMINAR`, `pe` o `na`. Sin
    resultado, rechazada o a la espera del informe técnico es `pe`; un requisito que no aplica nunca
    es «cumple» (T-240). `quoted` son los ids de los resultados con una cita de la oferta
    (`PorHacer.citados`); `evidence` es `{id del resultado: Evidence}` (`PorHacer.evidencias`): los dos
    son obligatorios (T-492), así ninguna pantalla nombra un punto sin ellos."""
    if cell.result is None or cell.effective_outcome is None:
        return PE
    if cell.effective_key == not_applicable.KEY:
        return NA
    if cell.reason == Doubt.PENDIENTE_INFORME_TECNICO:
        return PE
    if cell.effective_outcome == Outcome.CUMPLE:
        return OK
    if cell.effective_outcome == Outcome.NO_CUMPLE:
        return NO
    if cell.effective_outcome == Outcome.SIN_DOCUMENTO:
        # «No se encontró el documento» es «Falta el documento» (T-421; antes ADR-0083, punto 4).
        return FD
    return cause_of(cell.result, cell.result.pk in quoted, _evidence_of_cell(cell, evidence))


def holds(cell, waiting):
    """`ESP` o `PE` si la celda no tiene resultado, está rechazada o espera el informe técnico; si no,
    `None`: el punto se nombra por `bucket`. No necesita ni citas ni evidencia: sirve para saber qué
    puntos se deciden («T») sin nombrar la causa de cada uno."""
    result = cell.result
    if result is None or cell.effective_outcome is None:
        return PE
    if cell.effective_key == not_applicable.KEY:
        return None
    if cell.reason == Doubt.PENDIENTE_INFORME_TECNICO:
        return ESP
    return ESP if waiting else None


def visible_state(cell, waiting, quoted, evidence):
    """La clave de `RESULTADOS` de un punto, la que ven todas las pantallas: `bucket` y `esp` para
    lo que espera el informe técnico. `waiting` es `True` si el punto es de una fila técnica sin el
    ok del informe; `quoted` y `evidence`, como en `bucket` (las pantallas usan `PorHacer.estados`).
    Un punto que espera un documento no se clasifica (REQ-252)."""
    return holds(cell, waiting) or bucket(cell, quoted, evidence)


def visible_counts(page):
    """`{numero de oferta: Counter de resultados}` de las ofertas evaluadas (los de `de(page)`)."""
    return de(page).por_oferta


def quoted_of(page, cells=None):
    """Los ids de los resultados de `page` que tienen una cita de la oferta, entre los que la
    necesitan para nombrar su causa (`needs_quote`): una consulta para todos, ninguna si no hay."""
    cells = page.cells.values() if cells is None else cells
    ids = [cell.result.pk for cell in cells
           if cell.result is not None and cell.effective_outcome == Outcome.NO_DETERMINADO
           and needs_quote(cell.result)]
    return basis.offer_quoted(ids)


def evidence_of_page(page):
    """`{id del resultado: Evidence}` de los puntos de `page` que el sistema dejó sin determinar y la
    Comisión no decidió: la única lectura de la clasificación de «probable» (`inclination.of_results`,
    una consulta para todos, ninguna si no hay), memorizada por pedido. Las pantallas piden la
    evidencia de un punto con `evidence_of_page(page)[resultado.pk]`."""
    def compute():
        return page, inclination.of_results(
            cell.result for cell in page.cells.values()
            if cell.result is not None and cell.result.outcome == Outcome.NO_DETERMINADO
            and cell.state == matrix_service.PENDING)
    cached_page, found = memo.once(("evidencia", id(page)), compute)
    return found if cached_page is page else compute()[1]


def is_signature_pending(result):
    """Si `result` es el «Cumple» con aviso de firma (`facts.regla = cumple_firma_sin_comprobar`)."""
    return (result is not None and result.outcome == Outcome.CUMPLE
            and _dict(result.facts).get("regla") == SIGNATURE_RULE)


def export_names(page):
    """El nombre de cada punto sin determinar para la exportación (T-397): la misma definición que las
    pantallas, sin que `assessment` conozca `journey`. Devuelve `name(cell, proposed=False)`: el nombre
    de `RESULTADOS` del resultado vigente de la celda (o, con `proposed`, del que propuso el sistema) si
    es un punto sin determinar o «no se encontró el documento»; `None` si no lo es (la exportación
    sigue diciendo lo de siempre). Una consulta para todos los puntos, ninguna si no hace falta."""
    cells = list(page.cells.values())
    quoted = basis.offer_quoted(
        cell.result.pk for cell in cells
        if cell.result is not None and needs_quote(cell.result)
        and Outcome.NO_DETERMINADO in (cell.result.outcome, cell.effective_outcome))
    evidence = evidence_of_page(page)
    waiting = waiting_cells(page)
    sin_resultado = (Outcome.NO_DETERMINADO, Outcome.SIN_DOCUMENTO)
    proposed_evidence, loaded = {}, []

    def name(cell, proposed=False):
        result = cell.result
        if result is None:
            return None
        key = (cell.offer.pk, cell.requirement.pk)
        if is_signature_pending(result):
            # T-413 (REQ-213): el «Cumple» que falta mirar en el original; ya decidido por la Comisión,
            # el resultado vigente es un «Cumple» como cualquiera.
            if proposed or (cell.state == matrix_service.PENDING
                            and cell.effective_outcome == Outcome.CUMPLE):
                return NOMBRE_FIRMA
        if not proposed:
            if cell.effective_outcome not in sin_resultado:
                return None
            return RESULTADOS[visible_state(cell, key in waiting, quoted, evidence)]
        if result.outcome not in sin_resultado:
            return None
        if key in waiting or doubt_of(result) == Doubt.PENDIENTE_INFORME_TECNICO:
            return RESULTADOS[ESP]
        if result.outcome == Outcome.SIN_DOCUMENTO:
            return RESULTADOS[FD]
        # Lo que el sistema propuso, aunque la Comisión ya haya decidido: su inclinación se lee de lo
        # guardado para todos los puntos sin determinar (una consulta, solo si se pide).
        if not loaded:
            loaded.append(True)
            proposed_evidence.update(inclination.of_results(
                c.result for c in cells
                if c.result is not None and c.result.outcome == Outcome.NO_DETERMINADO))
        return RESULTADOS[cause_of(result, result.pk in quoted,
                                   proposed_evidence.get(result.pk, inclination.Evidence()))]

    return name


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
    estado: str  # `ok`, `no`, uno de `SIN_DETERMINAR` o `na`: nunca `esp` ni `pe`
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
    decididos: int
    de_los_que_no_esperan: int  # T: los puntos decididos y los por decidir: «D de T»
    por_decidir_de: dict  # {número de oferta: cuántos puntos por decidir}
    decididos_de: dict  # {número de oferta: cuántos puntos decididos}
    informes_por_cargar: tuple  # las ofertas con filas técnicas sin el ok y sin informe cargado
    informes_sin_ok: tuple  # las ofertas con el informe cargado y su ok pendiente
    observaciones: tuple  # las observaciones propuestas sin decidir
    preguntas_de_decididos: int = 0  # abiertas, de puntos YA DECIDIDOS (no cuentan en «Por hacer»)
    subsanaciones_de_decididos: int = 0
    claves_por_decidir: frozenset = field(default_factory=frozenset)
    # Lo que hace falta para el reparto por resultado, que se arma recién cuando se pide (`_reparto`):
    # la página, las ofertas evaluadas, las preguntas y las subsanaciones de cada punto.
    page: object = field(default=None, repr=False, compare=False)
    shown: frozenset = field(default_factory=frozenset, repr=False, compare=False)
    questions: dict = field(default_factory=dict, repr=False, compare=False)
    remedies: frozenset = field(default_factory=frozenset, repr=False, compare=False)

    # --- El reparto por resultado: pide saber qué propuestas tienen cita (una consulta) ---------

    @cached_property
    def citados(self):
        """Los ids de los resultados con una cita de la oferta, entre los que la necesitan para
        nombrar su causa (`quoted_of`). Una consulta, la primera vez que se pide."""
        return quoted_of(self.page)

    @cached_property
    def evidencias(self):
        """`{id del resultado: Evidence}` de los puntos por clasificar (`evidence_of_page`): la lectura
        de la que sale si un punto es «Probablemente cumple» o «Probablemente no cumple»."""
        return evidence_of_page(self.page)

    def evidencia(self, key):
        """La `Evidence` del punto `(oferta, requisito)`; sin inclinación si no se clasifica."""
        cell = self.page.cells.get(key)
        return _evidence_of_cell(cell, self.evidencias) if cell is not None else inclination.Evidence()

    @cached_property
    def estados(self):
        """`{(oferta, requisito): clave de RESULTADOS}` de todas las celdas de la página: la que ven
        todas las pantallas (celda del Cuadro, tabla de la propuesta, fichas)."""
        waiting = waiting_cells(self.page)
        citados, evidencias = self.citados, self.evidencias
        return {key: visible_state(cell, key in waiting, citados, evidencias)
                for key, cell in self.page.cells.items()}

    def estado(self, key):
        return self.estados.get(key, PE)

    @cached_property
    def sin_inclinar(self):
        """Los ids de los resultados que la ficha no inclina a «probable»: el punto con decisión de la Comisión
        o que espera un documento (REQ-250, REQ-252); manda eso, no la lectura guardada."""
        return {cell.result.pk for key, cell in self.page.cells.items()
                if cell.result is not None
                and (cell.state != matrix_service.PENDING or self.estados[key] == ESP)}

    @cached_property
    def estados_de_resultados(self):
        """`{id del resultado: clave de RESULTADOS}`: el estado visible de cada punto con resultado (REQ-250)."""
        return {cell.result.pk: self.estados[key]
                for key, cell in self.page.cells.items() if cell.result is not None}

    @cached_property
    def _reparto(self):
        estados = self.estados
        por_oferta = {number: Counter() for number in sorted(self.shown)}
        puntos_por_decidir = []
        for requirement in self.page.requirements:
            for offer in self.page.offers:
                key = (offer.pk, requirement.pk)
                state = estados[key]
                if offer.number in self.shown:
                    por_oferta[offer.number][state] += 1
                if key in self.claves_por_decidir:
                    puntos_por_decidir.append(Punto(
                        offer=offer, requirement=requirement, cell=self.page.cells[key],
                        estado=state, preguntas=tuple(self.questions.get(key, ())),
                        subsanacion=key in self.remedies))
        return por_oferta, tuple(puntos_por_decidir)

    @property
    def por_oferta(self):
        """`{número de oferta: Counter de resultados}`, de las ofertas evaluadas."""
        return self._reparto[0]

    @cached_property
    def por_resultado(self):
        return sum(self.por_oferta.values(), Counter())

    @property
    def puntos(self):
        """Los `Punto` por decidir, en el orden de la matriz (requisito y oferta)."""
        return self._reparto[1]

    @property
    def total_puntos(self):
        return self.requisitos * self.ofertas

    @property
    def por_decidir(self):
        return len(self.claves_por_decidir)

    def cuantos(self, estado, *, sin_decidir=False):
        """Cuántos puntos tienen ese resultado o, con `sin_decidir`, cuántos de ellos son por
        decidir."""
        if sin_decidir:
            return sum(1 for p in self.puntos if p.estado == estado)
        return self.por_resultado.get(estado, 0)

    def sin_determinar(self, *, sin_decidir=False):
        """`{NE: n, EI: n, DF: n}`: cuántos puntos de cada causa o, con `sin_decidir`, cuántos de
        ellos son por decidir."""
        return {clave: self.cuantos(clave, sin_decidir=sin_decidir) for clave in SIN_DETERMINAR}

    @property
    def sin_determinar_por_decidir(self):
        """Los sin determinar (las tres causas) que son por decidir."""
        return sum(self.sin_determinar(sin_decidir=True).values())

    @property
    def sin_determinar_con_pregunta(self):
        return sum(1 for p in self.puntos if p.estado in SIN_DETERMINAR and p.preguntas)

    @property
    def sin_determinar_con_subsanacion(self):
        return sum(1 for p in self.puntos if p.estado in SIN_DETERMINAR and p.subsanacion)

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
    def propuestos(self):
        """Lo que el sistema propone como «Cumple», «No cumple» o «No aplica» y la Comisión todavía no
        confirmó (feature 031, REQ-226): se cuenta aparte de lo que pide revisión."""
        return (self.cumple_sin_confirmar + self.no_cumple_sin_confirmar
                + self.no_aplica_sin_confirmar)

    @property
    def esperan_hoja(self):
        """Los puntos por decidir que se resuelven con una consulta externa (la hoja de compliance)."""
        return self.cuantos(DF, sin_decidir=True)

    @property
    def probables(self):
        """Los puntos por decidir «Probablemente cumple» o «Probablemente no cumple» (REQ-249): son
        trabajo por hacer, pero no son «propuestos» ni «para revisar»."""
        return self.cuantos(PC, sin_decidir=True) + self.cuantos(PN, sin_decidir=True)

    @property
    def para_revisar(self):
        """Los puntos por decidir que el sistema no pudo decidir solo (REQ-226): los por decidir sin
        lo propuesto, lo que espera la hoja de compliance ni los probables (que tienen su cuenta)."""
        return self.por_decidir - self.propuestos - self.esperan_hoja - self.probables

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
    shown = {s.offer.number for s in evaluated}
    remedies = _undecided_remedies(page)
    questions = {}
    for status in page.statuses:
        for question in status.open_questions:
            questions.setdefault((question.offer_id, question.requirement_id), []).append(question)
    por_decidir, decididos, decididas = [], 0, set()
    por_decidir_de, decididos_de = {}, {}
    for requirement in page.requirements:
        for offer in page.offers:
            key = (offer.pk, requirement.pk)
            cell = page.cells[key]
            # Sin las citas ni la evidencia: alcanza para saber si espera o no tiene resultado (la
            # causa de un sin determinar se nombra recién en el reparto, `PorHacer.estados`).
            state = holds(cell, key in waiting)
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
                por_decidir.append(key)
                por_decidir_de[offer.number] = por_decidir_de.get(offer.number, 0) + 1
    claves = frozenset(por_decidir)
    pending_offers = informes_pendientes(page)
    sin_informe = tuple(s.offer for s in pending_offers if not s.reports)
    con_informe = tuple(s.offer for s in pending_offers if s.reports)
    return PorHacer(
        requisitos=len(page.requirements), ofertas=len(evaluated), decididos=decididos,
        de_los_que_no_esperan=decididos + len(por_decidir),
        por_decidir_de=por_decidir_de, decididos_de=decididos_de,
        informes_por_cargar=sin_informe,
        informes_sin_ok=con_informe,
        observaciones=tuple(u for u in discards_service.units(page)
                            if u.state == discards_service.PROPOSED),
        preguntas_de_decididos=sum(len(qs) for k, qs in questions.items() if k in decididas),
        subsanaciones_de_decididos=len(remedies & decididas), claves_por_decidir=claves,
        page=page, shown=frozenset(shown), questions=questions, remedies=frozenset(remedies))


def de(page):
    """Las cuentas de la evaluación de `page` (una `matrix_page`), calculadas una vez por pedido
    (`memo.once`) para esa página."""
    cached_page, found = memo.once(("por_hacer", id(page)), lambda: (page, _compute(page)))
    return found if cached_page is page else _compute(page)
