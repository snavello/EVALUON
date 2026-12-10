"""Hacia dónde se inclina un punto sin determinar: «Probablemente cumple» o «Probablemente no cumple»
(spec 034, REQ-246 a REQ-248 y REQ-252; ADR-0109; plan 034, pieza A; T-490).

Es una lectura de lo ya guardado: no escribe nada ni vuelve a evaluar. Mira solo campos cerrados
(`Step.parsed.resultado`, `citas_ubicadas`, `citas_portal`, `Result.facts.regla`,
`Result.facts.condiciones[i].resultado_modelo` y `resultado`, `Result.doubt`,
`facts.condicion_verificada.por_que_no_se_sabe`). Nunca lee `explanation`, `razonamiento`, `falta` ni
`dato` (ADR-0095). Un campo que falta cuenta como «sin evidencia»: nunca fabrica un probable.

**La definición** (decisión del responsable, ADR-0109):

- Evidencia PARA CUMPLE: algún grupo de lectura del requisito (el último paso de cada `group_index`)
  con `parsed.resultado == "cumple"` (lo que respondió el modelo, no `resultado_derivado`) y alguna
  cita ubicada o del Portal; o una regla del Portal con su cita (`portal_cumple`, `portal_cita_agregada`,
  o `portal_cubre_parte` con una condición final «cumple» con cita). La evidencia de un grupo solo vale
  si algún paso de grupo del punto tiene la forma actual (trae la clave `resultado_derivado`); las
  corridas anteriores a T-237 quedan «sin evidencia» (`Evidence.old_format`).
- Evidencia PARA NO CUMPLE: algún grupo con `parsed.resultado == "no_cumple"`; alguna condición con
  `resultado_modelo` o `resultado` «no_cumple» (del resultado o del propio grupo); o
  `Result.outcome == no_cumple`.
- BLOQUEO: `Result.doubt == contradiccion`, o `condicion_verificada.por_que_no_se_sabe` en `contradiccion`
  o `lectura_contradice_condicion`. Una contradicción no prueba que no cumple: el punto queda sin
  inclinación haya o no evidencia a favor (`Evidence.blocked` dice el motivo).
- Con la primera y sin la segunda: `cumple`. Al revés: `no_cumple`. Las dos o ninguna: vacío (el punto
  sigue «Para revisar» con su motivo de hoy).

**Qué puntos se clasifican.** Solo los de resultado guardado `no_determinado` que no esperan un documento
(`doubt` en `externo`, `pendiente_informe_tecnico`) ni son «no se pudo evaluar». Quién llama excluye
además lo que no se ve desde acá: las filas técnicas que esperan el informe y los puntos con decisión de
la Comisión (los resultados que no son candidatos dan una `Evidence` con `candidate=False` y `""`).

**Contrato para las pantallas.**

    evidence = inclination.of_results(results)      # {result.pk: Evidence}; 2 consultas más una por nivel de derivación
    kind = inclination.inclination(evidence[pk])    # "cumple" | "no_cumple" | ""

`of_results` pide una sola consulta con los pasos de grupo de todos los resultados (claves del JSON, sin
el pedido ni la salida cruda) y otra, solo si hay un resultado de regla del Portal, con sus citas del
Portal; ninguna si no hay candidatos. Los resultados que no son candidatos están en el diccionario con
`candidate=False`. La evidencia que muestra la ficha: `Evidence.cumple_group` (índice del grupo),
`cumple_document` y `cumple_page` (de la primera cita ubicada), `cumple_cites` (cuántas citas ubicadas),
`portal` (rótulo `portal_kind` si la evidencia viene del Portal) y `for_cumple` / `for_no_cumple` por
separado para mostrar las dos cuando están las dos. `inclination` y `evidence_of` no consultan la base.
"""

from dataclasses import dataclass

from django.db.models import BooleanField, Case, F, Value, When

INCLINATION_VERSION = "probables-v1"

CUMPLE = "cumple"
NO_CUMPLE = "no_cumple"

_PORTAL_RULES = ("portal_cumple", "portal_cita_agregada", "portal_cubre_parte")
_RULE_PARTIAL = "portal_cubre_parte"
_WHY_BLOCK = ("contradiccion", "lectura_contradice_condicion")
# Motivos de duda de un punto que no se clasifica: espera un documento o no se pudo evaluar.
_NOT_CANDIDATE_DOUBTS = ("externo", "pendiente_informe_tecnico", "no_se_pudo_evaluar")


@dataclass(frozen=True)
class GroupRead:
    """Lo que el punto necesita del último paso de un grupo de lectura (todo cerrado)."""

    group_index: int
    answer: object = None          # parsed.resultado (lo que respondió el modelo)
    has_derived: bool = False      # trae la clave `resultado_derivado` (forma actual)
    located: tuple = ()            # parsed.citas_ubicadas
    portal: int = 0                # cuántas parsed.citas_portal
    conditions: tuple = ()         # parsed.condiciones (las del propio grupo)


@dataclass(frozen=True)
class Evidence:
    candidate: bool = False
    for_cumple: bool = False
    for_no_cumple: bool = False
    # Evidencia de lectura «cumple» con cita que no vale por ser de la forma anterior.
    old_format: bool = False
    # Una contradicción registrada (`contradiccion` en `Result.doubt`, o `contradiccion` /
    # `lectura_contradice_condicion` en `por_que_no_se_sabe`): no prueba que no cumple, es no saber. Bloquea
    # toda inclinación; vale el motivo cerrado, o vacío.
    blocked: str = ""
    version: str = INCLINATION_VERSION
    # Lo que la ficha va a mostrar.
    cumple_group: object = None
    cumple_document: object = None
    cumple_page: object = None
    cumple_cites: int = 0
    portal: str = ""


def _dict(value):
    return value if isinstance(value, dict) else {}


def _list(value):
    return value if isinstance(value, (list, tuple)) else []


def _group_cites(group):
    located = [c for c in _list(group.located) if isinstance(c, dict)]
    return located, (group.portal if isinstance(group.portal, int) else 0)


def _conditions_against(conditions):
    return any(isinstance(c, dict) and NO_CUMPLE in (c.get("resultado_modelo"), c.get("resultado"))
               for c in conditions)


def _partial_cumple(conditions):
    return any(isinstance(c, dict) and c.get("resultado") == CUMPLE and isinstance(c.get("cita"), dict)
               for c in conditions)


def evidence_of(outcome, doubt, facts, groups=(), portal_kind=None):
    """La `Evidence` de un resultado guardado, sin consultas. `groups` son los `GroupRead` del último
    paso de cada grupo del punto; `portal_kind` es `None` si el resultado no tiene una cita del Portal, o
    el rótulo (`portal_kind` de la cita; puede ser vacío) si la tiene."""
    facts = _dict(facts)
    candidate = outcome == "no_determinado" and (doubt or "") not in _NOT_CANDIDATE_DOUBTS
    groups = list(groups)
    conditions = _list(facts.get("condiciones"))

    verified_why = _dict(facts.get("condicion_verificada")).get("por_que_no_se_sabe")
    blocked = ("contradiccion" if doubt == "contradiccion"
               else verified_why if verified_why in _WHY_BLOCK else "")
    against = (outcome == NO_CUMPLE
               or any(g.answer == NO_CUMPLE or _conditions_against(_list(g.conditions)) for g in groups)
               or _conditions_against(conditions))

    first = None
    for group in sorted(groups, key=lambda g: g.group_index):
        located, portal = _group_cites(group)
        if group.answer == CUMPLE and (located or portal):
            first = (group, located)
            break
    current_form = any(g.has_derived for g in groups)

    portal_rule = (portal_kind is not None and facts.get("regla") in _PORTAL_RULES
                   and (facts.get("regla") != _RULE_PARTIAL or _partial_cumple(conditions)))
    for_cumple = bool(portal_rule or (first is not None and current_form))

    data = {}
    if first is not None and current_form:
        group, located = first
        data = {"cumple_group": group.group_index, "cumple_cites": len(located),
                "cumple_document": located[0].get("documento") if located else None,
                "cumple_page": located[0].get("pagina") if located else None}
    if portal_rule:
        data["portal"] = portal_kind or ""
    return Evidence(candidate=candidate, for_cumple=for_cumple, for_no_cumple=bool(against), blocked=blocked,
                    old_format=first is not None and not for_cumple, **data)


def inclination(evidence):
    """`"cumple"`, `"no_cumple"` o `""` (sin inclinación: sigue «Para revisar»)."""
    if evidence is None or not evidence.candidate or evidence.blocked:
        return ""
    if evidence.for_cumple and not evidence.for_no_cumple:
        return CUMPLE
    if evidence.for_no_cumple and not evidence.for_cumple:
        return NO_CUMPLE
    return ""


_MAX_CHAIN = 25


def origin_run_ids(run_ids):
    """`{id de la evaluación: id de su evaluación de origen o None}`. Una evaluación derivada (segunda
    lectura externa, REQ-243) no tiene pasos de lectura propios: están en la evaluación de la que deriva
    (`parameters["derivada_de"]`, la misma cadena que `verifier.origin_run`). Se sigue de a un nivel por
    consulta para todas a la vez (no una por resultado). `None` si la cadena no se puede seguir (el origen
    no está o da una vuelta): el punto queda sin evidencia."""
    from evaluon.assessment.models import Run

    run_ids = set(run_ids)
    done = {}          # id inicial -> id de origen o None
    seen = {pk: {pk} for pk in run_ids}
    current = {pk: pk for pk in run_ids}
    for _level in range(_MAX_CHAIN):
        if not current:
            break
        params = dict(Run.objects.filter(pk__in=set(current.values())).values_list("pk", "parameters"))
        nxt = {}
        for start, pk in current.items():
            if pk not in params:
                done[start] = None          # la corrida no existe
                continue
            source = _dict(params[pk]).get("derivada_de")
            if source is None:
                done[start] = pk
                continue
            parent = _dict(source).get("evaluacion")
            if not isinstance(parent, int) or isinstance(parent, bool) or parent in seen[start]:
                done[start] = None          # cadena rota o con vuelta
                continue
            seen[start].add(parent)
            nxt[start] = parent
        current = nxt
    for start in current:
        done[start] = None                  # cadena demasiado larga
    return done


def of_results(results):
    """`{id del resultado: Evidence}` de `results` (`Result` con `run_id`, `requirement_id`, `outcome`,
    `doubt` y `facts` ya cargados). Una consulta para los pasos de grupo de todos y otra para las citas del
    Portal de los que lo necesitan; ninguna si no hay candidatos.

    Los pasos de lectura de un resultado de una evaluación derivada se leen de su evaluación de origen
    (`origin_run_ids`); una consulta más por nivel de la cadena, solo si algún candidato tiene
    resultado anterior (T-483, REQ-243, REQ-246)."""
    from evaluon.assessment.models import Citation, CitationKind, Purpose, Step

    results = list(results)
    candidates = [r for r in results
                  if r.outcome == "no_determinado" and (r.doubt or "") not in _NOT_CANDIDATE_DOUBTS]
    with_previous = {r.run_id for r in candidates if r.previous_id is not None}
    origins = origin_run_ids(with_previous) if with_previous else {}

    def source_of(result):
        return origins.get(result.run_id, result.run_id)

    pairs = {(source_of(r), r.requirement_id) for r in candidates if source_of(r) is not None}
    steps = {}
    if pairs:
        rows = (Step.objects.filter(purpose=Purpose.GRUPO,
                                    run_id__in={p[0] for p in pairs},
                                    requirement_id__in={p[1] for p in pairs})
                .annotate(derived=Case(When(parsed__has_key="resultado_derivado", then=Value(True)),
                                       default=Value(False), output_field=BooleanField()),
                          answer=F("parsed__resultado"), located=F("parsed__citas_ubicadas"),
                          portal_cites=F("parsed__citas_portal"),
                          group_conditions=F("parsed__condiciones"))
                .order_by("id").values("run_id", "requirement_id", "group_index", "derived", "answer",
                                       "located", "portal_cites", "group_conditions"))
        last = {}
        for row in rows:  # el de mayor id de cada grupo es el último intento
            last[(row["run_id"], row["requirement_id"], row["group_index"])] = row
        for (run_id, requirement_id, index), row in last.items():
            if (run_id, requirement_id) in pairs:
                steps.setdefault((run_id, requirement_id), []).append(GroupRead(
                    group_index=index if index is not None else 0, answer=row["answer"],
                    has_derived=bool(row["derived"]), located=tuple(_list(row["located"])),
                    portal=len(_list(row["portal_cites"])),
                    conditions=tuple(_list(row["group_conditions"]))))
    needs_portal = [r.pk for r in candidates if _dict(r.facts).get("regla") in _PORTAL_RULES]
    portal = {}
    if needs_portal:
        for result_id, kind in (Citation.objects.filter(result_id__in=needs_portal, kind=CitationKind.PORTAL)
                                .order_by("order").values_list("result_id", "portal_kind")):
            portal.setdefault(result_id, kind)
    return {r.pk: evidence_of(r.outcome, r.doubt, r.facts, steps.get((source_of(r), r.requirement_id), ()),
                              portal.get(r.pk))
            for r in results}
