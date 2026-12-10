"""Consistencia entre ofertas: qué requisitos dan un resultado distinto entre ofertas por la forma de
decidir del sistema, y por cuál de las causas del ADR-0104 (spec 032; plan 032, «Medición»; T-461).

Solo lectura: nada de este módulo escribe en la base. Las cuentas y las claves (número de requisito,
número de oferta, causa) son lo único que sale; nunca texto de documentos ni nombres de oferentes
(P4). La comparación entre corridas va por número de requisito y de oferta, porque los ids cambian
con una versión nueva de la matriz.

**Qué es «difiere por la forma de decidir».** Un requisito cuyo resultado difiere entre ofertas (el
estado de un punto es su resultado, su motivo de duda y si «no aplica») y en el que al menos un punto
salió por una de las seis causas del ADR-0104. La causa se reconoce solo con datos cerrados del
punto (`facts.regla`, `Result.doubt`, `facts.condicion_verificada.por_que_no_se_sabe` y
`respuesta`, `facts.verificador`), sin mirar las palabras del texto libre del modelo (ADR-0095).
Las diferencias por documentos distintos no cuentan: un punto de una oferta sin esos documentos no
sale por ninguna de las causas.

Las seis causas, y en este orden se asigna una sola por punto (así el conteo por causa suma lo
mismo que los puntos con causa):

1. `externo_modelo` (decisión 5): `facts.regla == "externo_modelo"`.
2. `presentacion_sin_marca` (decisión 1): `facts.regla == "presentacion_fisica_sin_marca"`.
3. `no_consta` (decisión 2): `facts.regla == "condicion_sin_determinar"` y
   `facts.condicion_verificada.por_que_no_se_sabe` en (`cita_sin_respuesta`, `citas_sin_ubicar`).
4. `condicion_frenada` (decisión 3): la condición se comprobó que no se da
   (`condicion_verificada.respuesta == "no_se_da"`) y el punto no salió «No aplica»
   (`facts.aplica` no es falso, `facts.regla` no es `condicion_no_se_da`) ni quedó con la lectura
   incompleta (`Result.doubt` distinto de `lectura_incompleta`): lo frenó una conclusión propia.
5. `segunda_lectura` (decisión 4): `Result.doubt == "sin_corroborar"` («probablemente cumple» o
   «probablemente no cumple, a verificar»).
6. `articulo_citado` (decisión 6): ningún dato de la respuesta; el texto del pliego del requisito
   cita un artículo de una norma con número y año (`article_citations`), y el punto no tiene
   otra causa de las anteriores.

Aparte de las causas se cuenta:
- los puntos «Para revisar» con la MISMA cuenta que la pantalla (`journey.cuenta`: los cinco estados,
  «Espera un documento» aparte y la decisión de la Comisión aplicada);
- los «Cumple» que el verificador debía revisar y no pasaron por la segunda lectura (`verifier.skip_reason`
  es `None` y no hay `facts.verificador`; cuenta solo citas de la oferta y el dato del Portal), aparte de
  los exceptuados por la puerta o por diseño (`requisito_externo`, `documento_compliance`, la clase del documento
  citado, `decidido_por_la_comision`; T-481), cada uno con su motivo;
- las decisiones de la Comisión sobre el procedimiento, los requisitos que citan un artículo (con el
  largo de cada unidad, si está en la base), los nombres de norma sin número y si el procedimiento tiene
  la página del Portal.
"""

import hashlib
import re
from collections import Counter, defaultdict
from dataclasses import dataclass

from evaluon.assessment.externals import fold

# Las causas, en el orden en que se asigna una sola a cada punto.
EXTERNO_MODELO = "externo_modelo"
PRESENTACION = "presentacion_sin_marca"
NO_CONSTA = "no_consta"
CONDICION_FRENADA = "condicion_frenada"
SEGUNDA_LECTURA = "segunda_lectura"
ARTICULO = "articulo_citado"
CAUSES = (EXTERNO_MODELO, PRESENTACION, NO_CONSTA, CONDICION_FRENADA, SEGUNDA_LECTURA, ARTICULO)
NO_CAUSE = "sin_causa"
# T-490: por qué un punto «Para revisar» no se inclina a ningún lado.
INCLINATION_WHY = ("sin_evidencia", "dos_sentidos", "formato_anterior", "contradiccion_sin_evidencia")

_RULE_EXTERNAL_MODEL = "externo_modelo"
_RULE_PRESENTATION_MARK = "presentacion_fisica_sin_marca"
_RULE_CONDITION_UNSURE = "condicion_sin_determinar"
_RULE_CONDITION_NOT_GIVEN = "condicion_no_se_da"
_WHY_NO_CONSTA = ("cita_sin_respuesta", "citas_sin_ubicar")
# T-476 (D de la tarea): resultados NUEVOS de la feature 032, no causas de la línea de base: puntos que la
# feature manda a «Para revisar» como «Falta saber si este punto aplica», por motivo cerrado. Se cuentan
# aparte (`puntos_que_la_feature_manda_a_revision`) para que no queden como «sin causa».
FEATURE_WHY = ("lectura_contradice_condicion", "no_consta_con_texto_mirado", "no_consta_con_cita_sin_ubicar")


@dataclass(frozen=True)
class Point:
    """Un punto (requisito, oferta) con solo los datos cerrados que el guion necesita."""

    requirement: int
    offer: int
    outcome: str
    doubt: str = ""
    rule: str = ""
    applies: bool = True
    condition_answer: str = ""
    condition_why: str = ""
    # Algún grupo de la condición escribió más citas de las que el sistema ubicó (`citas_escritas >
    # citas_ubicadas`, campos cerrados de `condicion_verificada.grupos`).
    unlocated: bool = False
    # El estado que ve la pantalla (`journey.cuenta`: cumple, no_cumple, no_aplica, revisar, espera).
    screen: str = ""
    # Solo en un «Cumple»: `paso` (tiene `facts.verificador`), `debia_y_no_paso`, o el motivo por el que
    # la puerta del verificador lo exceptúa (`requisito_externo`, `documento_compliance`).
    second: str = ""
    # `activa` o `apagada`: si la etapa del verificador externo corrió en la evaluación de este punto
    # (la clave `externo.verificador` guardada en `Run.parameters`).
    stage: str = ""
    quote_key: str = ""
    # T-490 (spec 034): hacia dónde se inclina (`cumple`, `no_cumple` o vacío) y, si no se inclina, por qué
    # (`dos_sentidos`, `formato_anterior` o `sin_evidencia`). Lo calcula `snapshot` con `inclination`.
    inclination: str = ""
    incl_why: str = ""

    @property
    def state(self):
        """El estado que se compara entre ofertas: «No aplica» no es lo mismo que «Cumple»."""
        if not self.applies:
            return "no_aplica"
        return f"{self.outcome}/{self.doubt}" if self.doubt else self.outcome


def _dict(value):
    return value if isinstance(value, dict) else {}


def _wrote_unlocated(verified):
    return any(isinstance(g, dict) and (g.get("citas_escritas") or 0) > (g.get("citas_ubicadas") or 0)
               for g in (verified.get("grupos") or []))


def point_of(result, requirement_number, offer_number, *, screen="", second="", stage="",
             quote_key="", evidence=None):
    """El `Point` de un `Result` guardado, con el estado de pantalla y lo de la segunda lectura ya
    calculados por `snapshot`."""
    facts = _dict(result.facts)
    verified = _dict(facts.get("condicion_verificada"))
    return Point(
        requirement=requirement_number, offer=offer_number, outcome=result.outcome,
        doubt=result.doubt or "", rule=str(facts.get("regla") or ""),
        applies=facts.get("aplica") is not False,
        condition_answer=str(verified.get("respuesta") or ""),
        condition_why=str(verified.get("por_que_no_se_sabe") or ""),
        unlocated=_wrote_unlocated(verified),
        screen=screen, second=second, stage=stage, quote_key=quote_key,
        **_inclination_fields(screen, evidence))


_SCREENS_TO_REVIEW = ("revisar", "prob_cumple", "prob_no_cumple")


def _inclination_fields(screen, evidence):
    """`inclination` e `incl_why` de un punto que hoy se ve «Para revisar» (o ya probable)."""
    from evaluon.assessment import inclination

    if evidence is None or screen not in _SCREENS_TO_REVIEW:
        return {}
    kind = inclination.inclination(evidence)
    if kind:
        return {"inclination": kind}
    if evidence.blocked:
        # Una contradicción registrada bloquea; es «dos sentidos» solo si además hay evidencia a favor.
        why = "dos_sentidos" if evidence.for_cumple else "contradiccion_sin_evidencia"
    elif evidence.for_cumple and evidence.for_no_cumple:
        why = "dos_sentidos"
    elif evidence.old_format and not evidence.for_no_cumple:
        why = "formato_anterior"
    else:
        why = "sin_evidencia"
    return {"incl_why": why}


def cause_of(point, cites_article=False):
    """La causa del ADR-0104 por la que salió el punto, o `NO_CAUSE`. Solo datos cerrados."""
    if point.rule == _RULE_EXTERNAL_MODEL:
        return EXTERNO_MODELO
    if point.rule == _RULE_PRESENTATION_MARK:
        return PRESENTACION
    if point.rule == _RULE_CONDITION_UNSURE and point.condition_why in _WHY_NO_CONSTA:
        return NO_CONSTA
    if (point.condition_answer == "no_se_da" and point.applies
            and point.rule != _RULE_CONDITION_NOT_GIVEN and point.doubt != "lectura_incompleta"):
        return CONDICION_FRENADA
    if point.doubt == "sin_corroborar":
        return SEGUNDA_LECTURA
    if cites_article:
        return ARTICULO
    return NO_CAUSE


def differs(points):
    """Si el resultado de un requisito difiere entre las ofertas (los puntos de ese requisito)."""
    return len({p.state for p in points}) > 1


SECOND_PASSED = "paso"
SECOND_MISSED = "debia_y_no_paso"
# Debía pasar y no pasó, pero la etapa del verificador estaba apagada en esa evaluación: es una decisión
# de despliegue, no un incumplimiento del umbral.
SECOND_CANDIDATE = "candidato_etapa_apagada"
STAGE_ON, STAGE_OFF = "activa", "apagada"
# T-481 (spec 033, umbral 3): lo que la puerta, la clase del documento o la Comisión impiden por diseño
# se informa aparte y no cuenta como «debía pasar y no pasó».
_GATE_REASONS = ("requisito_externo", "documento_compliance", "documento_identidad",
                 "documento_tributario", "documento_previsional", "documento_sanciones",
                 "documento_dudoso", "documento_sin_clasificar", "decidido_por_la_comision")
_ALREADY_READ = "ya_tuvo_segunda_lectura"


def second_reading_of(result, reason):
    """Lo de la segunda lectura de un «Cumple» guardado (vacío en cualquier otro resultado). `reason` es
    lo que devuelve la decisión previa (`reading_gate.reason`, que parte de `verifier.skip_reason`) de su celda:
    `None` si el verificador lo revisa. Con `None`,
    pasó si trae `facts.verificador` y si no, debía pasar y no pasó; `requisito_externo` y
    `documento_compliance` son las excepciones de la puerta y se informan aparte; cualquier otro motivo
    (regla que decide sola, «No aplica», criterio de la Comisión, sin cita de la oferta ni del Portal) no
    es un «Cumple» que correspondía revisar."""
    if result.outcome != "cumple":
        return ""
    if reason in (None, _ALREADY_READ):
        return SECOND_PASSED if _dict(result.facts).get("verificador") else SECOND_MISSED
    return reason if reason in _GATE_REASONS else ""


def is_unverified_cumple(point):
    """Un «Cumple» que correspondía pasar por la segunda lectura y no pasó."""
    return point.second == SECOND_MISSED


def stage_of(run):
    """Si el verificador externo corrió en la evaluación `run`: la evidencia es la entrada `verificador`
    de `Run.parameters["externo"]` (la guarda `Verification.record`)."""
    external = (run.parameters or {}).get("externo")
    return STAGE_ON if isinstance(external, dict) and external.get("verificador") else STAGE_OFF


# --- Artículos que el requisito cita (texto del pliego; sin modelo) --------------------------

_FLAGS = re.IGNORECASE
_ARTICLE = re.compile(
    r"\b(?:art\.?|art[ií]culos?)\s*(\d+)(?:\s*[º°]|\s+o\b)?"
    r"(?:\s*,?\s*(?:inciso|inc\.?)\s*([a-z0-9])\b)?", _FLAGS)
_NORM = re.compile(
    r"\b(decreto|disposici[oó]n|ley|resoluci[oó]n|decisi[oó]n administrativa)\b[^0-9]{0,40}?"
    r"(\d{1,5})\s*/\s*(\d{4}|\d{2})\b", _FLAGS)
_NORM_NAME = re.compile(
    r"\b(?:reglamento|r[eé]gimen|decreto|disposici[oó]n|ley|resoluci[oó]n)\b", _FLAGS)
# Fin de oración: punto y una palabra que empieza con mayúscula (así «art. 7» y «N.º 12» no cortan).
_SENTENCE_END = re.compile(r"\.\s+(?=[A-ZÁÉÍÓÚ][a-záéíóú]+)")


def _year(text):
    year = int(text)
    if len(text) == 4:
        return year
    return 1900 + year if year >= 50 else 2000 + year


@dataclass(frozen=True)
class ArticleCitation:
    article: str
    inciso: str
    norm_type: str
    norm_number: str
    norm_year: int


def article_citations(text):
    """`(citas con norma de número y año, cantidad de artículos citados con un nombre de norma sin
    número)` del texto de un requisito. Una cita de artículo sin norma («artículo 12 del presente
    pliego») no cuenta. Solo expresiones sobre el texto del pliego, sin modelo."""
    found, unnamed = [], 0
    original = text or ""
    for match in _ARTICLE.finditer(original):
        sentence = original[match.end():match.end() + 240]
        end = _SENTENCE_END.search(sentence)
        if end:
            sentence = sentence[:end.start()]
        norm = _NORM.search(sentence)
        if norm:
            found.append(ArticleCitation(
                match.group(1), (match.group(2) or "").lower(), fold(norm.group(1)),
                norm.group(2), _year(norm.group(3))))
        elif _NORM_NAME.search(sentence):
            unnamed += 1
    return found, unnamed


def quote_key(texts):
    """Una huella corta del texto citado del requisito: sirve para saber si el requisito de dos
    corridas es el mismo sin guardar ni imprimir su texto."""
    digest = hashlib.sha256("\n".join(texts).encode("utf-8")).hexdigest()
    return digest[:10]


# --- Informe ----------------------------------------------------------------------------------


def _seven_states(points):
    """`{estado de la cuenta única: cuántos puntos}` en el orden de `journey.cuenta.ESTADOS`."""
    from evaluon.journey import cuenta

    return {state: sum(1 for p in points if p.screen == state) for state in cuenta.ESTADOS}


def build_report(points, article_requirements=frozenset()):
    """El conteo sobre una corrida. `points` son los `Point` de todas las ofertas y requisitos;
    `article_requirements` son los números de los requisitos cuyo texto cita un artículo con norma de
    número y año."""
    by_requirement = defaultdict(list)
    for point in points:
        by_requirement[point.requirement].append(point)
    cites = set(article_requirements)

    differing = {}
    for number, group in sorted(by_requirement.items()):
        if not differs(group):
            continue
        causes = {id(p): cause_of(p, number in cites) for p in group}
        if any(c != NO_CAUSE for c in causes.values()):
            differing[number] = (group, causes)

    by_cause = Counter()
    requirements_by_cause = defaultdict(set)
    points_in_differing = 0
    for number, (group, causes) in differing.items():
        points_in_differing += len(group)
        for point in group:
            cause = causes[id(point)]
            by_cause[cause] += 1
            if cause != NO_CAUSE:
                requirements_by_cause[cause].add(number)

    by_feature = {why: sorted((p.requirement, p.offer) for p in points
                                  if p.rule == _RULE_CONDITION_UNSURE and p.condition_why == why)
                  for why in FEATURE_WHY}
    return {
        "puntos_que_la_feature_manda_a_revision": {why: len(keys) for why, keys in by_feature.items()},
        "puntos_que_la_feature_manda_a_revision_claves": by_feature,
        "puntos_con_cita_escrita_sin_ubicar": sorted(
            (p.requirement, p.offer) for p in points if p.unlocated),
        "requisitos_totales": len(by_requirement),
        "puntos_totales": len(points),
        "requisitos_difieren_por_forma": sorted(differing),
        "puntos_en_esos_requisitos": points_in_differing,
        "puntos_por_causa": {c: by_cause.get(c, 0) for c in (*CAUSES, NO_CAUSE)},
        "requisitos_por_causa": {c: sorted(requirements_by_cause.get(c, ())) for c in CAUSES},
        "requisitos_difieren_sin_articulo": sorted(
            n for n, (_, causes) in differing.items()
            if any(c not in (NO_CAUSE, ARTICULO) for c in causes.values())),
        "requisitos_que_citan_articulo": sorted(cites & set(by_requirement)),
        "puntos_de_requisitos_que_citan_articulo": sum(
            1 for p in points if p.requirement in cites),
        "puntos_para_revisar": sum(1 for p in points if p.screen == "revisar"),
        # T-492 (REQ-249): los siete estados de la cuenta única, en su orden, y su suma (el total de puntos).
        "puntos_por_estado_de_pantalla": _seven_states(points),
        "puntos_probablemente_cumple": sorted(
            (p.requirement, p.offer) for p in points if p.inclination == "cumple"),
        "puntos_probablemente_no_cumple": sorted(
            (p.requirement, p.offer) for p in points if p.inclination == "no_cumple"),
        "puntos_sin_inclinacion": {
            why: sorted((p.requirement, p.offer) for p in points if p.incl_why == why)
            for why in INCLINATION_WHY},
        "cumple_sin_segunda_lectura": sorted(
            (p.requirement, p.offer) for p in points if is_unverified_cumple(p)),
        "cumple_candidatos_etapa_apagada": sorted(
            (p.requirement, p.offer) for p in points if p.second == SECOND_CANDIDATE),
        "ofertas_etapa_activa": sorted({p.offer for p in points if p.stage == STAGE_ON}),
        "ofertas_etapa_apagada": sorted({p.offer for p in points if p.stage == STAGE_OFF}),
        "cumple_exceptuados_por_la_puerta": {
            reason: sorted((p.requirement, p.offer) for p in points if p.second == reason)
            for reason in _GATE_REASONS},
    }


def compare(base, new):
    """Compara dos corridas punto por punto, por número de requisito y de oferta. Cada una es una
    lista de `Point`. Devuelve los puntos que cambiaron de estado (con el estado de antes y de
    después), los que solo están en una, y cuántos requisitos tienen otra huella de texto citado."""
    before = {(p.requirement, p.offer): p for p in base}
    after = {(p.requirement, p.offer): p for p in new}
    changed = [(key, before[key].state, after[key].state)
               for key in sorted(before.keys() & after.keys())
               if before[key].state != after[key].state]
    other_text = sorted({key[0] for key in before.keys() & after.keys()
                         if before[key].quote_key != after[key].quote_key})
    return {
        "puntos_comparados": len(before.keys() & after.keys()),
        "cambiaron": changed,
        "solo_en_la_partida": sorted(before.keys() - after.keys()),
        "solo_en_la_nueva": sorted(after.keys() - before.keys()),
        "requisitos_con_otro_texto_citado": other_text,
    }


def render(report, *, label="corrida"):
    """El informe como líneas de texto: cifras y claves, nunca texto de documentos."""
    lines = [
        f"[{label}] requisitos {report['requisitos_totales']}, puntos {report['puntos_totales']}",
        f"[{label}] requisitos que difieren por la forma de decidir (sin contar el artículo citado; "
        f"la cifra que se compara con los 8 de partida): "
        f"{len(report['requisitos_difieren_sin_articulo'])} "
        f"{report['requisitos_difieren_sin_articulo']}",
        f"[{label}] aparte, contando también el artículo citado: "
        f"{len(report['requisitos_difieren_por_forma'])} "
        f"{report['requisitos_difieren_por_forma']}, puntos {report['puntos_en_esos_requisitos']}",
    ]
    for cause in (*CAUSES, NO_CAUSE):
        line = f"[{label}] causa {cause}: {report['puntos_por_causa'][cause]} puntos"
        if cause in report["requisitos_por_causa"]:
            line += f", requisitos {report['requisitos_por_causa'][cause]}"
        lines.append(line)
    # Resultados nuevos de la feature 032: no son causas de la línea de base (arriba aparecerían «sin causa»).
    sent = report["puntos_que_la_feature_manda_a_revision"]
    lines.append(f"[{label}] puntos que la feature manda a revisión, por motivo (resultados nuevos, no "
                 f"causas de la línea de base): {sum(sent.values())}")
    for why in FEATURE_WHY:
        lines.append(f"[{label}]   motivo {why}: {sent[why]} puntos, (requisito, oferta) "
                     f"{report['puntos_que_la_feature_manda_a_revision_claves'][why]}")
    unlocated = report["puntos_con_cita_escrita_sin_ubicar"]
    lines.append(f"[{label}] puntos con citas escritas > citas ubicadas en la condición: {len(unlocated)} "
                 f"(requisito, oferta) {unlocated}")
    lines.append(f"[{label}] requisitos que citan un artículo con norma: "
                 f"{report['requisitos_que_citan_articulo']}, "
                 f"puntos {report['puntos_de_requisitos_que_citan_articulo']}")
    lines.append(f"[{label}] puntos «Para revisar» (la cuenta de la pantalla): {report['puntos_para_revisar']}")
    states = report["puntos_por_estado_de_pantalla"]
    lines.append(f"[{label}] puntos por estado de pantalla (los siete, suman {sum(states.values())}): "
                 + ", ".join(f"{state} {n}" for state, n in states.items()))
    lines += _render_probables(report, label)
    unverified = report["cumple_sin_segunda_lectura"]
    lines.append(f"[{label}] «Cumple» que debían pasar por la segunda lectura y no pasaron "
                 f"(umbral 0): {len(unverified)} (requisito, oferta) {unverified}")
    lines.append(f"[{label}] etapa del verificador externo en la evaluación de cada oferta: activa en "
                 f"{report['ofertas_etapa_activa']}, apagada en {report['ofertas_etapa_apagada']}")
    candidates = report["cumple_candidatos_etapa_apagada"]
    if candidates:
        lines.append(f"[{label}] «Cumple» candidatos a segunda lectura; la etapa estaba apagada en "
                     f"esta corrida (no cuentan contra el umbral): {len(candidates)} "
                     f"(requisito, oferta) {candidates}")
    for reason, keys in report["cumple_exceptuados_por_la_puerta"].items():
        lines.append(f"[{label}] «Cumple» exceptuados por la puerta, motivo {reason}: {len(keys)} "
                     f"(requisito, oferta) {keys}")
    return lines


def _render_probables(report, label):
    """Las líneas de la inclinación de los puntos (T-490): solo cifras y claves (requisito, oferta)."""
    from evaluon.assessment.inclination import INCLINATION_VERSION

    up, down = report["puntos_probablemente_cumple"], report["puntos_probablemente_no_cumple"]
    apart = report["puntos_sin_inclinacion"]
    lines = [f"[{label}] puntos Probablemente cumple: {len(up)} (requisito, oferta) {up} "
             f"(regla {INCLINATION_VERSION})",
             f"[{label}] puntos Probablemente no cumple: {len(down)} (requisito, oferta) {down}",
             f"[{label}] puntos Para revisar sin inclinación: {sum(len(k) for k in apart.values())}"]
    for why, text in (("sin_evidencia", "sin evidencia"), ("dos_sentidos", "evidencia en los dos sentidos"),
                      ("formato_anterior", "de formato anterior (corrida sin la forma actual)"),
                      ("contradiccion_sin_evidencia", "contradicción registrada, sin evidencia")):
        lines.append(f"[{label}]   {text}: {len(apart[why])} (requisito, oferta) {apart[why]}")
    return lines


def render_compare(comparison):
    lines = [f"[comparación] puntos comparados {comparison['puntos_comparados']}, "
             f"cambiaron {len(comparison['cambiaron'])}"]
    for (requirement, offer), before, after in comparison["cambiaron"]:
        lines.append(f"[comparación] requisito {requirement} oferta {offer}: {before} -> {after}")
    lines.append(f"[comparación] solo en la partida: {comparison['solo_en_la_partida']}")
    lines.append(f"[comparación] solo en la nueva: {comparison['solo_en_la_nueva']}")
    lines.append(f"[comparación] requisitos con otro texto citado: "
                 f"{comparison['requisitos_con_otro_texto_citado']}")
    return lines


# --- Lo que se lee de la base (solo lectura) -------------------------------------------------


def _waiting_for_report(offer, requirement):
    """Si el punto es de una fila técnica de la oferta sin el ok del informe (como `waiting_cells`)."""
    from evaluon.assessment.services import technical
    from evaluon.offers.services import sheets

    try:
        return sheets.is_item_row(requirement) and not technical.has_ok(
            offer, int(requirement.items[0]))
    except (TypeError, ValueError, IndexError):
        return False


def screen_states(latest):
    """`{id del resultado: estado de pantalla}` de los resultados vigentes `latest` (`Result`), con la
    misma cuenta de `journey.cuenta` (los siete estados) y la decisión de la Comisión ya aplicada: arma la
    celda de la matriz y le pide el estado a `por_hacer.visible_state` y a `cuenta.state_of_key`. La
    clasificación de «probable» sale de `inclination.of_results`, la misma función de las pantallas
    (T-492, REQ-249)."""
    from evaluon.assessment import inclination
    from evaluon.assessment.services import matrix, review
    from evaluon.journey import basis, cuenta, por_hacer

    results = list(latest)
    decisions = review.current_decisions(results)
    quoted = basis.offer_quoted([r.pk for r in results if r.outcome == "no_determinado"])
    cells = {}
    for result in results:
        decision = decisions.get(result.pk)
        cells[result.pk] = matrix.Cell(
            result.offer, result.requirement, result, review.state_from(decision),
            review.outcome_from(result, decision))
    evidence = inclination.of_results(
        c.result for c in cells.values()
        if c.result.outcome == "no_determinado" and c.state == matrix.PENDING)
    states = {}
    for result in results:
        waiting = _waiting_for_report(result.offer, result.requirement)
        states[result.pk] = cuenta.state_of_key(
            por_hacer.visible_state(cells[result.pk], waiting, quoted, evidence))
    return states


def second_readings(latest):
    """`{id del resultado: lo de la segunda lectura}` de los «Cumple» vigentes, con el criterio del
    verificador (`verifier.skip_reason`, citas de la oferta y datos del Portal)."""
    from evaluon.assessment import verifier
    from evaluon.assessment.models import Citation
    from evaluon.second_pass import reading_gate

    found = {}
    by_run = defaultdict(list)
    for result in latest:
        if result.outcome == "cumple":
            by_run[result.run_id].append(result)
    for results in by_run.values():
        citations = defaultdict(list)
        for citation in Citation.objects.filter(result__in=results):
            citations[citation.result_id].append(citation)
        cells = verifier._saved_cells(results[0].run, results, citations)
        reserved = {}
        for result, cell in zip(results, cells):
            offer = result.offer
            if offer.pk not in reserved:
                reserved[offer.pk] = verifier.reserved_documents(offer)
            second = second_reading_of(result, reading_gate.reason(
                cell, result=result, reserved=reserved[offer.pk]))
            if second == SECOND_MISSED and stage_of(result.run) == STAGE_OFF:
                second = SECOND_CANDIDATE
            found[result.pk] = second
    return found


def snapshot(procedure, request_id=None):
    """`(puntos, textos)` de una corrida del procedimiento. Con `request_id`, los resultados de ese
    pedido de evaluación; sin él, la corrida vigente: la versión de la matriz más nueva con resultados
    y, de cada par, el resultado de la evaluación más reciente (la definición de `current_result`).
    `textos` es `{número de requisito: texto citado del pliego}`; no sale de este módulo hacia la
    pantalla, solo se usa para reconocer artículos y la huella."""
    from evaluon.assessment.models import Result

    results = Result.objects.filter(run__request__procedure=procedure)
    if request_id is not None:
        results = results.filter(run__request_id=request_id)
    else:
        top = (results.order_by("-run__matrix_version__number")
               .values_list("run__matrix_version__number", flat=True).first())
        results = results.filter(run__matrix_version__number=top) if top is not None else results.none()
    results = (results.select_related("run", "offer", "requirement")
               .order_by("run__number", "pk"))
    latest = {}
    for result in results:
        latest[(result.requirement.number, result.offer.number)] = result
    texts = {}
    for result in latest.values():
        number = result.requirement.number
        if number not in texts:
            texts[number] = [q.text for q in result.requirement.quotes.order_by("order")]
    screens = screen_states(latest.values())
    seconds = second_readings(latest.values())
    from evaluon.assessment import inclination

    evidences = inclination.of_results(
        [r for r in latest.values() if screens[r.pk] in _SCREENS_TO_REVIEW])
    points = [point_of(result, req, off, screen=screens[result.pk],
                       second=seconds.get(result.pk, ""), stage=stage_of(result.run),
                       quote_key=quote_key(texts[req]), evidence=evidences.get(result.pk))
              for (req, off), result in sorted(latest.items())]
    return points, texts


def article_requirements(texts):
    """`({número de requisito: [citas]}, nombres de norma sin número en total)` de los textos del
    pliego de cada requisito."""
    cites, unnamed = {}, 0
    for number, quotes in texts.items():
        found, loose = [], 0
        for text in quotes:
            more, less = article_citations(text)
            found.extend(more)
            loose += less
        if found:
            cites[number] = found
        unnamed += loose
    return cites, unnamed


UNIT_FOUND = "existe"
UNIT_NO_INCISO = "articulo_sin_ese_inciso"
UNIT_NO_ARTICLE = "articulo_no_hallado"
UNIT_NO_NORM = "norma_no_cargada"
UNIT_AMBIGUOUS = "ambigua"


def _current_readings(norm):
    """La lectura vigente (`superseded_at` nulo, mayor `sequence`) de cada documento en uso de la norma:
    el cuerpo y los anexos."""
    from evaluon.norms.models import Reading

    readings = []
    for document in norm.documents.filter(in_use=True):
        reading = (Reading.objects.filter(document=document, superseded_at__isnull=True)
                   .order_by("-sequence").first())
        if reading is not None:
            readings.append(reading)
    return readings


def unit_lengths(cites):
    """Para cada artículo citado con norma, `(requisito, artículo, inciso, norma, año, estado, largo)`:
    `existe` (largo del inciso si se pidió y existe; si no, del artículo), `articulo_sin_ese_inciso`
    (largo del artículo), `articulo_no_hallado`, `norma_no_cargada` o `ambigua` (más de un hallazgo en la
    base: no se elige en silencio). Busca la norma por tipo normalizado, número y año y recorre todos sus
    documentos en uso (cuerpo y anexos). Solo cifras y claves."""
    from evaluon.norms.models import Norm, Unit

    rows = []
    for number, found in sorted(cites.items()):
        for cite in found:
            norms = [n for n in Norm.objects.filter(number=cite.norm_number, year=cite.norm_year)
                     if fold(n.norm_type) == cite.norm_type]
            readings = [r for n in norms for r in _current_readings(n)]
            hits, partial, articles = [], [], 0
            for reading in readings:
                for article in Unit.objects.filter(reading=reading, unit_type="articulo",
                                                   number=cite.article):
                    articles += 1
                    if not cite.inciso:
                        hits.append(len(article.text))
                        continue
                    inciso = Unit.objects.filter(parent=article, unit_type="inciso",
                                                 number__iexact=cite.inciso).first()
                    if inciso is not None:
                        hits.append(len(inciso.text))
                    else:
                        partial.append(len(article.text))
            if not readings:
                state, length = UNIT_NO_NORM, None
            elif len(hits) > 1 or (not hits and len(partial) > 1):
                state, length = UNIT_AMBIGUOUS, None
            elif hits:
                state, length = UNIT_FOUND, hits[0]
            elif partial:
                state, length = UNIT_NO_INCISO, partial[0]
            else:
                state, length = UNIT_NO_ARTICLE, None
            rows.append((number, cite.article, cite.inciso, cite.norm_number, cite.norm_year,
                         state, length))
    return rows


def commission_counts(procedure):
    """Cuántas decisiones y respuestas de la Comisión hay sobre el procedimiento."""
    from evaluon.assessment.models import Answer, Decision

    return {
        "decisiones": Decision.objects.filter(
            result__run__request__procedure=procedure).count(),
        "respuestas": Answer.objects.filter(question__procedure=procedure).count(),
    }


def portal_page_saved(procedure):
    """Si el procedimiento tiene la página del Portal guardada (el origen es un ítem con página)."""
    from evaluon.portal.models import PortalProcedureData

    data = (PortalProcedureData.objects.filter(procedure=procedure)
            .select_related("item").first())
    return bool(data and data.item_id and data.item.page_id)
