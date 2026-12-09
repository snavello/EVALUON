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

Aparte de las causas se cuenta: los puntos «Para revisar» (`outcome == no_determinado`), los «Cumple»
sin segunda lectura cuando correspondía (`cumple` con cita de la oferta, sin `facts.verificador`,
sin regla o con una regla de `verifier.CITED_RULES`, sin criterios), las decisiones de la Comisión
sobre el procedimiento, los requisitos que citan un artículo (con el largo de cada unidad, si está
en la base), los nombres de norma sin número y si el procedimiento tiene la página del Portal.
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

_RULE_EXTERNAL_MODEL = "externo_modelo"
_RULE_PRESENTATION_MARK = "presentacion_fisica_sin_marca"
_RULE_CONDITION_UNSURE = "condicion_sin_determinar"
_RULE_CONDITION_NOT_GIVEN = "condicion_no_se_da"
_WHY_NO_CONSTA = ("cita_sin_respuesta", "citas_sin_ubicar")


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
    verified: bool = False
    cited: bool = False
    criteria: bool = False
    quote_key: str = ""

    @property
    def state(self):
        """El estado que se compara entre ofertas: «No aplica» no es lo mismo que «Cumple»."""
        if not self.applies:
            return "no_aplica"
        return f"{self.outcome}/{self.doubt}" if self.doubt else self.outcome


def _dict(value):
    return value if isinstance(value, dict) else {}


def point_of(result, requirement_number, offer_number, *, cited=False, quote_key=""):
    """El `Point` de un `Result` guardado. `cited` dice si tiene una cita de la oferta."""
    facts = _dict(result.facts)
    verified = _dict(facts.get("condicion_verificada"))
    return Point(
        requirement=requirement_number, offer=offer_number, outcome=result.outcome,
        doubt=result.doubt or "", rule=str(facts.get("regla") or ""),
        applies=facts.get("aplica") is not False,
        condition_answer=str(verified.get("respuesta") or ""),
        condition_why=str(verified.get("por_que_no_se_sabe") or ""),
        verified=bool(facts.get("verificador")), cited=cited,
        criteria=bool(facts.get("criterios")), quote_key=quote_key)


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


def is_unverified_cumple(point):
    """Un «Cumple» que correspondía pasar por la segunda lectura y no pasó: «cumple» con cita de la
    oferta, que no es «No aplica», sin criterios, sin `facts.verificador` y sin regla o con una regla
    que la segunda lectura revisa (`verifier.CITED_RULES`)."""
    from evaluon.assessment import verifier

    return (point.outcome == "cumple" and point.applies and point.cited and not point.criteria
            and not point.verified and (not point.rule or point.rule in verifier.CITED_RULES))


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

    return {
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
        "puntos_para_revisar": sum(1 for p in points if p.outcome == "no_determinado"),
        "cumple_sin_segunda_lectura": sorted(
            (p.requirement, p.offer) for p in points if is_unverified_cumple(p)),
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
        f"[{label}] requisitos que difieren por la forma de decidir: "
        f"{len(report['requisitos_difieren_por_forma'])} "
        f"{report['requisitos_difieren_por_forma']}, puntos {report['puntos_en_esos_requisitos']}",
        f"[{label}] difieren sin contar el artículo citado: "
        f"{len(report['requisitos_difieren_sin_articulo'])} "
        f"{report['requisitos_difieren_sin_articulo']}",
    ]
    for cause in (*CAUSES, NO_CAUSE):
        line = f"[{label}] causa {cause}: {report['puntos_por_causa'][cause]} puntos"
        if cause in report["requisitos_por_causa"]:
            line += f", requisitos {report['requisitos_por_causa'][cause]}"
        lines.append(line)
    lines.append(f"[{label}] requisitos que citan un artículo con norma: "
                 f"{report['requisitos_que_citan_articulo']}, "
                 f"puntos {report['puntos_de_requisitos_que_citan_articulo']}")
    lines.append(f"[{label}] puntos «Para revisar»: {report['puntos_para_revisar']}")
    unverified = report["cumple_sin_segunda_lectura"]
    lines.append(f"[{label}] «Cumple» sin segunda lectura cuando correspondía: {len(unverified)} "
                 f"(requisito, oferta) {unverified}")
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


def snapshot(procedure, request_id=None):
    """`(puntos, textos)` de una corrida del procedimiento. Con `request_id`, los resultados de ese
    pedido de evaluación; sin él, la corrida vigente: la versión de la matriz más nueva con resultados
    y, de cada par, el resultado de la evaluación más reciente (la definición de `current_result`).
    `textos` es `{número de requisito: texto citado del pliego}`; no sale de este módulo hacia la
    pantalla, solo se usa para reconocer artículos y la huella."""
    from django.db.models import Count

    from evaluon.assessment.models import Result

    results = Result.objects.filter(run__request__procedure=procedure)
    if request_id is not None:
        results = results.filter(run__request_id=request_id)
    else:
        top = (results.order_by("-run__matrix_version__number")
               .values_list("run__matrix_version__number", flat=True).first())
        results = results.filter(run__matrix_version__number=top) if top is not None else results.none()
    results = (results.select_related("run", "offer", "requirement")
               .annotate(cited_count=Count("citations"))
               .order_by("run__number", "pk"))
    latest = {}
    for result in results:
        latest[(result.requirement.number, result.offer.number)] = result
    texts = {}
    for result in latest.values():
        number = result.requirement.number
        if number not in texts:
            texts[number] = [q.text for q in result.requirement.quotes.order_by("order")]
    points = [point_of(result, req, off, cited=result.cited_count > 0,
                       quote_key=quote_key(texts[req]))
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


def unit_lengths(cites):
    """Para cada artículo citado con norma, el largo del texto de la unidad más profunda hallada en la
    base de normativa (el inciso si lo hay; si no, el artículo), o `None` si no está. Devuelve
    `[(requisito, artículo, inciso, norma, año, largo o None)]`. Solo cifras y claves."""
    from evaluon.norms.models import Norm, Reading, Unit

    rows = []
    for number, found in sorted(cites.items()):
        for cite in found:
            length = None
            norms = Norm.objects.filter(number=cite.norm_number, year=cite.norm_year,
                                        documents__in_use=True).distinct()
            for norm in norms:
                reading = (Reading.objects.filter(document__norm=norm, document__in_use=True,
                                                  superseded_at__isnull=True)
                           .order_by("-sequence").first())
                if reading is None:
                    continue
                unit = Unit.objects.filter(reading=reading, unit_type="articulo",
                                           number=cite.article).first()
                if unit is not None and cite.inciso:
                    unit = (Unit.objects.filter(reading=reading, parent=unit, unit_type="inciso",
                                                number__iexact=cite.inciso).first() or unit)
                if unit is not None:
                    length = len(unit.text)
                    break
            rows.append((number, cite.article, cite.inciso, cite.norm_number, cite.norm_year,
                         length))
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
