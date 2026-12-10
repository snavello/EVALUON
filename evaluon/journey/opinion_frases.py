"""Lo que la ficha de un punto le dice al evaluador a la vista (feature 028, T-413; REQ-205, REQ-207,
REQ-208, REQ-210, REQ-213).

La opinión de un punto se lee en tres líneas como máximo, con las 18 frases que aprobó el responsable
(`entregables/2026-12-06/frases-de-la-opinion-para-revisar.html`):

1. **El resultado y su razón**, en una frase: «**Cumple.** La oferta trae …».
2. **La prueba**: la frase de la oferta con su archivo, su página y el enlace para verla; si no hay cita
   y la conclusión se apoya en haber leído todo, «Se leyeron completos los N archivos de la oferta.»
   (solo si de verdad se leyeron completos); para la forma de garantía, el dato del Portal.
3. **Qué hacer**, solo si el evaluador tiene que hacer algo.

Todo lo demás (qué archivos se leyeron, la explicación larga de la lectura, el registro, las condiciones
una por una) sigue en la ficha, plegado en «Ver el detalle»: no se borra nada (P6).

Cada situación sale de lo que el código ya guardó y distingue (`Result.outcome`, `Result.doubt`,
`facts.regla` y los hechos `cuenta`, `firma`, `condicion_verificada`, `ausencia`, `lectura`,
`ilegible`): la oración es una plantilla fija por situación más los datos del punto. Cuando la razón
concreta solo la tiene la explicación del modelo (situaciones 1, 5 y 11), la línea 1 usa la primera
oración de esa explicación. Solo presentación: nada se decide acá (P3).

| N.º | Situación | Cómo se reconoce |
|---|---|---|
| 1 | El documento está y dice lo que pide el pliego | «Cumple» sin regla de las de abajo |
| 2 | Hay que hacer una cuenta y da bien | «Cumple» con `facts.cuenta` hecha |
| 3 | El documento está, pero falta mirar la firma | `facts.regla = cumple_firma_sin_comprobar` |
| 4 | El pliego prohíbe algo y la oferta no trae nada | `facts.regla = cumple_por_ausencia` |
| 5 | La oferta dice algo contrario | «No cumple» |
| 6 | Hay que hacer una cuenta y no da | «No cumple» con `facts.cuenta` hecha |
| 7 | Rige solo si pasa algo y la oferta dice que no pasa | `condicion_no_se_da` con cita |
| 8 | Rige solo si pasa algo y la oferta no lo menciona | `condicion_no_se_da` leyendo todo |
| 9 | El pliego da a elegir entre formas y la oferta eligió otra | `forma_garantia_no_elegida` |
| 10 | El pliego exige un documento y no está | `sin_documento`: «Falta el documento» |
| 11 | Hay algo, pero no alcanza para decidir | «Evidencia insuficiente» |
| 12 | El pliego prohíbe algo y la oferta parece hacerlo | `facts.ausencia` contradicha |
| 13 | La oferta dice las dos cosas, o no se sabe si el punto aplica | contradicción o `condicion_sin_determinar` («Falta saber si este punto aplica») |
| 14 | No se pudo leer una página que podía responder | `facts.lectura`, `facts.ilegible` |
| 15 | Falta un dato para hacer la cuenta | `facts.cuenta` no calculada |
| 16 | La respuesta está en un registro | motivo «externo» |
| 17 | El sistema falló al evaluar | motivo «no se pudo evaluar» |
| 18 | Requisito técnico | espera el informe técnico |
| 19 | Hay lectura pero no alcanza el dato | `sin_dato` que no es la 13: «Sin dato suficiente para decidir» |
| 20 | La lectura concluyó y la revisión no lo corroboró entero | `sin_corroborar` con conclusión de la primera lectura: «Probablemente cumple, a verificar» o «Probablemente no cumple, a verificar» |

T-421 (REQ-222): las tres causas que antes se llamaban «No encontrado en la oferta» (10, 13 y 19) se
distinguen solo por datos estructurados (`Result.outcome`, `Result.doubt`, `facts.regla`), nunca por
palabras del texto libre; «cárguela o intime» queda solo en la 10.
"""

import re
from dataclasses import dataclass, field

from evaluon.assessment import (
    calculations, condition as condition_rule, guarantee_form, not_applicable, presentation)
from evaluon.assessment.absence import RULE as ABSENCE_RULE
from evaluon.assessment.models import Doubt, Outcome
from evaluon.assessment.signature import RULE as SIGNATURE_RULE
from evaluon.journey import opinion as op
from evaluon.journey import por_hacer

# --- Los textos fijos de la página aprobada ----------------------------------------------------------

TODO_SIGNATURE = ("abra el original y mire si está firmada. Este punto no entra en la confirmación en "
                  "conjunto.")
TODO_NOT_FOUND = "si la tiene por otra vía, cárguela; si no, decida si se intima a presentarla."
TODO_UNKNOWN_CONDITION = "indique si se da; si no se da, el punto no aplica."
TODO_ANSWER = "responda la pregunta del punto."
MOTIVE_MAX = 220  # el motivo guardado, mostrado tal cual; más largo se corta con «…» (entero en el detalle)
# T-496 (REQ-251; ADR-0109; anexo del plan 034, frases 2 a 4): la ficha de un probable.
TODO_VERIFY = "abra el original y verifique la duda; después confirme que {sign} o corrija."
SIGN_WORDS = {"cumple": "cumple", "no_cumple": "no cumple"}
EVIDENCE_FOR = "Hay evidencia de que {sign}: {where}."
EVIDENCE_NO_QUOTE = ("la lectura concluyó que no cumple, pero no se encontró la frase en los archivos")
THE_DOUBT = "La duda: {doubt}."
DOUBT_APPLIES = "falta saber si este punto aplica"
BOTH_SENSES = ("Para revisar. Hay evidencia en los dos sentidos. Dice que cumple: {yes}. Dice que no cumple: "
               "{no}. Decida cuál rige.")
CONDITION_NOT_GIVEN = "la condición del requisito no se da según la lectura"
SOME_FILE = "un archivo de la oferta"
TODO_ENOUGH = "decida si alcanza o si se pide una aclaración."
TODO_EXTERNAL = "haga la consulta y cargue el resultado."
TODO_RERUN = "volver a evaluar este punto."
TODO_ACCOUNT = "busque el dato en la oferta y haga la cuenta."
TODO_OPPOSED = "decida cuál de los dos textos rige."
SENTENCE_RERUN = "El sistema no llegó a evaluar este punto."
SENTENCE_WAITING = ("Lo decide el área técnica; cuando cargue su informe, el punto se completa.")
NOT_APPLICABLE_NAME = "No aplica"

# --- Las frases de la feature 032 (T-470; ADR-0104, decisión 8: «1 ok las 13 frases», literales) --------
# Solo se completa lo que va entre llaves.
PORTAL_ELECTRONIC_MANY = ('El Portal no pide presentar nada en Mesa de Entrada: los {n} requisitos que lista '
                          'dicen "Requiere adjuntar documentación electrónica".')
PORTAL_ELECTRONIC_ONE = ('El Portal no pide presentar nada en Mesa de Entrada: el requisito que lista dice '
                         '"Requiere adjuntar documentación electrónica".')  # singular de la frase 6
PORTAL_DESK_SENTENCE = ("El Portal pide presentar en Mesa de Entrada {where}. "
                        "¿Consta esa presentación?")
NOT_APPLICABLE_OWN_CUMPLE = ("Este punto rige solo si {cond}, y {who} que no. La lectura del requisito había "
                             "concluido que cumple.")
CONTRADICTS_SENTENCE = ("{Who} que la condición no se da, pero la lectura concluyó que no cumple. Indique "
                        "si el punto rige para esta oferta.")
WHO_PORTAL, WHO_OFFER = "el Portal muestra", "la oferta dice"
LOOKED_AT = "Lo que el sistema miró"
SECOND_PARTIAL = "La segunda lectura lo confirmó en parte; no confirmó: {falta}."
SECOND_NO = "La segunda lectura no lo confirmó: {falta}."
SECOND_PARTIAL_NO_SAID = "La segunda lectura lo confirmó en parte y no dijo qué parte."
SECOND_NO_NO_SAID = "La segunda lectura no lo confirmó y no dijo qué parte."
EXTERNAL_NOTE = ("Nota: al leer esta oferta, el sistema opinó que esto podría verificarse con una consulta "
                 "externa. El pliego no lo pide así, y por eso el punto se evalúa con lo que trae la oferta.")
MISSING_MAX = 300  # `verifier.MISSING_MAX_CHARS`: lo que falta ya viene recortado
# PENDIENTE DE APROBACIÓN DEL RESPONSABLE (causa de T-475, `condicion_sin_determinar` con párrafo mirado):
# no hay frase aprobada; este texto es provisorio y se reemplaza por la que apruebe.
WHY_NO_CONSTA_MIRADO = "no_consta_con_texto_mirado"
PENDING_NO_CONSTA_MIRADO = ("La lectura no encontró que se dé la condición, pero copió un párrafo de la "
                            "oferta que conviene mirar. Indique si el punto rige para esta oferta.")
# PENDIENTE DE APROBACIÓN DEL RESPONSABLE (T-476, causa `no_consta_con_cita_sin_ubicar` de la regla
# `condicion_sin_determinar`: la lectura escribió un párrafo y el sistema no lo ubicó): no hay frase aprobada;
# este texto es provisorio y se reemplaza por la que apruebe.
WHY_NO_CONSTA_SIN_UBICAR = "no_consta_con_cita_sin_ubicar"
# El nombre del punto («Falta saber si este punto aplica.») lo pone la ficha antes de la frase.
PENDING_NO_CONSTA_SIN_UBICAR = ("La lectura no encontró que se dé la condición, pero escribió un párrafo que "
                                "el sistema no pudo ubicar en los archivos de la oferta. Indique si el "
                                "punto rige para esta oferta.")
ALIAS = re.compile(r"\bD\d{1,3}\b")
SENTENCE_MAX = 220  # una sola oración: más larga se corta


@dataclass
class Cite:
    """La prueba de la línea 2: la frase de la oferta, su archivo, su página y el archivo para verla."""

    head: str
    file: str = ""
    page: object = None
    document_id: object = None


@dataclass
class Summary:
    """Las tres líneas de la ficha (`situation` es el número de la página aprobada, 1 a 18)."""

    situation: int
    name: str
    sentence: str
    cites: list = field(default_factory=list)
    note: str = ""  # la línea 2 cuando no hay cita: «Se leyeron completos…», «Dato del Portal…»
    todo: str = ""  # la línea 3, sin «Qué hacer:»
    todo_link: object = None  # `(id del archivo, página)` de «ver» en la línea 3
    looked: object = None  # `Cite` de «Lo que el sistema miró» (frase 10), bajo la opinión
    notes: list = field(default_factory=list)  # líneas de nota bajo la opinión (frase 13)


# --- Pequeñas ayudas ---------------------------------------------------------------------------------

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÑ¿¡«\"(])")


def cut_text(text, limit):
    """`text` cortado a `limit` caracteres como máximo, sin dejar una oración a medias (T-455): en el último
    fin de oración que entre; si no hay, en la última cláusula (coma, punto y coma o dos puntos) con «…»; solo
    si tampoco hay, en una palabra con «…». El texto entero queda en el detalle."""
    if len(text) <= limit:
        return text
    window = text[:limit + 1]
    ends = [m.start() for m in re.finditer(r"[.!?](?=\s)", window) if m.start() > limit // 3]
    if ends:
        return text[:ends[-1] + 1]
    clauses = [m.start() for m in re.finditer(r"[,;:](?=\s)", window) if m.start() > limit // 2]
    if clauses:
        return text[:clauses[-1]].rstrip(" ,;:.") + "…"
    stop = text.rfind(" ", 0, limit)
    return text[:stop if stop > limit // 2 else limit].rstrip(" ,;:.") + "…"


def first_sentence(text, limit=SENTENCE_MAX):
    """La primera oración de `text`, con su punto final; si es muy larga, cortada en una palabra."""
    text = " ".join((text or "").split())
    if not text:
        return ""
    first = _SENTENCE_END.split(text, 1)[0]
    first = cut_text(first, limit)
    return first if first.endswith((".", "!", "?", "…")) else first + "."


def _sentence(text):
    """`text` como una oración: con mayúscula inicial y su punto final."""
    text = " ".join((text or "").split()).strip()
    if not text:
        return ""
    text = op._capital(text)
    return text if text.endswith((".", "!", "?", "…")) else text + "."


THIS_POINT = "lo que pide este punto"  # la cláusula ya se ve en la ficha: no se copia en la oración


def _ref(view):
    return THIS_POINT


def _condition_of(view):
    """La condición del requisito (`depends_on`, tal cual la pone el pliego); si no está, la que se
    comprobó (`facts.condicion_verificada`)."""
    given = " ".join(op._text(getattr(view.result.requirement, "depends_on", "")).split()).strip(" .")
    return given or _condition_text(view) or (view.ground.condition if view.ground is not None else "")


def _files_of(count):
    return "el archivo de la oferta" if count == 1 else f"los {count} archivos de la oferta"


def _read_all(count):
    return ("Se leyó completo el archivo de la oferta." if count == 1
            else f"Se leyeron completos los {count} archivos de la oferta.")


def _facts(view):
    return op._dict(view.result.facts)


def _doc_ids(view):
    """`{título del archivo: id}` de lo que conoce el punto: los archivos de la corrida, las citas y los
    archivos sin leer."""
    found = {}
    run = getattr(view.result, "run", None)
    for entry in op._list(getattr(run, "documents", None) or []):
        if entry.get("title") and entry.get("document"):
            found.setdefault(entry["title"], entry["document"])
    for quote in view.quotes:
        document = quote.citation.document
        found.setdefault(document.title, quote.citation.document_id)
        found.setdefault(document.file_name, quote.citation.document_id)
    if view.read is not None:
        for (title, _), document_id in zip(view.read.gaps, view.read.gap_documents):
            if document_id:
                found.setdefault(title, document_id)
    return found


def _head(text):
    return op.fold_quote(" ".join((text or "").split()))[0]


def _quote_cite(quote):
    citation = quote.citation
    return Cite(" ".join(quote.head.split()), citation.document.title, citation.page,
                citation.document_id)


def _fact_cite(cite, ids):
    title = op._text(cite.get("documento"))
    return Cite(_head(cite.get("texto")), title, op._int(cite.get("pagina")), ids.get(title))


def _usable_explanation(view):
    """La primera oración de la explicación del modelo, si es una lectura del modelo y se dice sin
    jerga; vacío si es una frase fija del sistema, una revisión que no sostuvo la conclusión o no hay."""
    explanation = view.result.explanation
    if (not view.why or op.is_fixed_explanation(explanation) or op.contrast_of(explanation)):
        return ""
    sentence = first_sentence(view.why[0])
    return "" if op.JARGON.search(sentence) or ALIAS.search(sentence) else sentence


def _complete_count(view):
    """Cuántos archivos se leyeron completos, si de verdad se leyeron todos completos; si no, 0."""
    read = view.read
    if (read is None or not read.exact or not read.files or read.gaps or read.partial
            or view.reach is not None):
        return 0
    return len(read.files)


def _portal_note(view):
    for group in view.portal:
        if group.head:
            return f"Dato del Portal de Compras: «{' '.join(group.head[0].split())}»."
    return ""


# --- Qué situación es --------------------------------------------------------------------------------


def _unread_gaps(view):
    """`[(archivo, [páginas], id del archivo)]` de lo que no se pudo leer y podía responder el punto."""
    if view.reach is not None:
        return list(view.reach.relevant_docs)
    facts = _facts(view)
    found = op._dict(facts.get("ilegible"))
    pages = [p for p in [found.get("pagina"), *(found.get("paginas") or [])] if op._int(p) is not None]
    title = op._text(found.get("documento")) or op._text(found.get("archivo"))
    if pages and title:
        return [(title, sorted(set(pages)), op._int(found.get("documento_id")))]
    read = view.read
    if read is not None and read.gaps and (
            view.result.doubt == Doubt.NO_SE_PUDO_LEER
            or (view.result.doubt == Doubt.LECTURA_INCOMPLETA and not view.quotes)):
        ids = list(read.gap_documents) + [None] * len(read.gaps)
        return [(title, sorted(set(numbers)), ids[i]) for i, (title, numbers) in enumerate(read.gaps)]
    return []


def _portal_forms(facts):
    """Los requisitos de participación que el Portal lista (`facts.requisitos_portal`), cada uno con su forma."""
    return op._list(facts.get("requisitos_portal"))


# Las tres partes de los requisitos de participación del Portal (`portal/parsing/pagina.py`), en singular.
PORTAL_SECTIONS = {"economicos": "económico", "tecnicos": "técnico", "administrativos": "administrativo"}


def _desk_where(facts):
    """«el requisito técnico 1 y el requisito económico 3»: los requisitos del Portal que piden Mesa de
    Entrada. Una sección que no es una de las tres: «el requisito N de la sección «…»»."""
    names = []
    for entry in _portal_forms(facts):
        if entry.get("forma") != presentation.FORM_DESK:
            continue
        section, number = op._text(entry.get("seccion")), entry.get("numero")
        known = PORTAL_SECTIONS.get(section)
        names.append(f"el requisito {known} {number}" if known
                     else f"el requisito {number} de la sección «{section}»")
    return " y ".join(names)


def _own_cumple(facts):
    """La lectura propia del requisito que se dejó de lado concluyó «cumple» (campo cerrado)."""
    own = op._dict(op._dict(facts.get("condicion_verificada")).get("lectura_propia"))
    return own.get("resultado") == Outcome.CUMPLE.value


def _who(facts):
    """«el Portal muestra» si la condición se fundó solo en datos del Portal; «la oferta dice» si lo hizo con
    una cita de la oferta; vacío si no hay citas guardadas (`tipo` de cada cita)."""
    kinds = [c.get("tipo") for c in op._list(op._dict(facts.get("condicion_verificada")).get("citas"))
             if op._text(c.get("texto"))]
    if not kinds:
        return ""
    return WHO_PORTAL if all(k == "portal" for k in kinds) else WHO_OFFER


def _unsure_why(facts):
    return op._text(op._dict(facts.get("condicion_verificada")).get("por_que_no_se_sabe"))


def _looked_cite(view, ids):
    """La frase 10: el primer párrafo que el sistema miró (`condicion_verificada.texto_mirado`) como cita."""
    for quote in op._list(op._dict(_facts(view).get("condicion_verificada")).get("texto_mirado")):
        if op._text(quote.get("texto")):
            if quote.get("tipo") == "portal":
                return Cite(_head(quote.get("texto")), "Portal de Compras")
            return _fact_cite(quote, ids)
    return None


def _second_reading(view):
    """Frases 11 y 12 (REQ-236): lo que dijo la segunda lectura de un probable (`facts.verificador` o
    `facts.contraste`, `respuesta` `parcial` o `no`), en una oración: «La segunda lectura lo confirmó en
    parte; no confirmó: …» o «La segunda lectura no lo confirmó: …». Vacía si el punto no pasó por ahí.
    Lo que falta se muestra tal cual (recortado) y nunca decide."""
    verified = op._dict(_facts(view).get("verificador"))
    if verified.get("respuesta") not in ("parcial", "no"):
        # T-476 (REQ-236): sin la segunda lectura externa, la del contraste local (`facts.contraste`, mismos
        # campos cerrados); si están las dos, manda el verificador externo.
        verified = op._dict(_facts(view).get("contraste")) or verified
    answer = verified.get("respuesta")
    if answer not in ("parcial", "no"):
        return ""
    missing = " ".join(op.local_format(view.say(op._text(verified.get("falta")))).split())
    missing = cut_text(missing, MISSING_MAX).rstrip(" .") if missing else ""
    if answer == "parcial":
        return SECOND_PARTIAL.format(falta=missing) if missing else SECOND_PARTIAL_NO_SAID
    return SECOND_NO.format(falta=missing) if missing else SECOND_NO_NO_SAID


def _place(found, view, *, page=None):
    """«archivo», página N: dónde está lo que encontró el sistema (`opinion_evidencia.Found`)."""
    title = found.title or SOME_FILE
    page = page if page is not None else found.page
    return f"«{title}»" + (f", página {page}" if page else "")


def _portal_where(view, evidence):
    """«el Portal de Compras informa {rótulo del dato} (página consultada el …)»: con la fecha en que se
    tomó, como en las demás citas del Portal (P3)."""
    label, date = "", ""
    for group in view.portal:
        label = " ".join(op._text(group.label).split()) or label
        page = getattr(getattr(group.item, "page", None), "fetched_at", None)
        if page is not None:
            date = f" (página consultada el {op.timezone.localtime(page):%d/%m/%Y %H:%M})"
        break
    if not label:
        kind = op._text(getattr(evidence, "portal", ""))
        label = {"garantia": "la garantía", "cotizacion": "la cotización", "total": "el total ofertado",
                 "cuit": "el CUIT", "requisito": "el requisito de participación"}.get(kind, "un dato")
    return f"el Portal de Compras informa {label}{date}"


def _evidence_for(view):
    """`(dónde, enlace)` de lo que encontró el sistema a favor de «cumple»: el archivo y la página (con «y N
    más» si hay más citas) o el dato del Portal; el enlace es `(id del archivo, página)` o `None`."""
    evidence, found = view.evidence, view.reads.cumple
    if evidence is not None and evidence.cumple_document is not None:
        where = _place(found, view, page=evidence.cumple_page)
        more = (evidence.cumple_cites or 1) - 1
        if more > 0:
            where += f" y {more} más"
        link = (found.document_id, evidence.cumple_page) if found.document_id else None
        return where, link
    return _portal_where(view, evidence), None


def _evidence_against(view):
    """`(dónde, enlace)` de lo que encontró el sistema a favor de «no cumple»: el archivo y la página del
    grupo de lectura que lo concluyó, o (sin cita ubicada) lo que lo dice sin callarlo."""
    found = view.reads.no_cumple
    if found.located:
        return _place(found, view), ((found.document_id, found.page) if found.document_id else None)
    return None, None


def _doubt_phrase(view):
    """La duda de un probable: la frase aprobada del motivo guardado (`Result.doubt`), nunca el texto libre
    del modelo; «falta saber si este punto aplica» si la regla que lo dejó así es la de la condición."""
    if _facts(view).get("regla") == condition_rule.RULE_UNSURE:
        return DOUBT_APPLIES
    return (op.DOUBT_PHRASES.get(view.result.doubt or "") or op.UNDETERMINED)[0]


def _probable(view):
    """Situación 20 (T-496, REQ-250, REQ-251; ADR-0109): «Hay evidencia de que {cumple|no cumple}: …. La
    duda: …», lo que dijo la segunda lectura si hubo una, y qué hacer. Devuelve `(oración, qué hacer,
    enlace «ver» si la cita no está entre las del resultado)`."""
    sign = view.probable
    words = SIGN_WORDS[sign]
    if sign == "cumple":
        where, link = _evidence_for(view)
    else:
        where, link = _evidence_against(view)
        where = where or EVIDENCE_NO_QUOTE
    parts = [EVIDENCE_FOR.format(sign=words, where=where), THE_DOUBT.format(doubt=_doubt_phrase(view))]
    second = _second_reading(view)
    if second:
        parts.append(second)
    return " ".join(parts), TODO_VERIFY.format(sign=words), (None if view.quotes else link)


def _both_senses_note(view):
    """La línea de REQ-248 (anexo, frase 4): con evidencia en los dos sentidos el punto sigue «Para revisar»
    y esta línea dice las dos."""
    yes, _ = _evidence_for(view)
    no, _ = _evidence_against(view)
    if no is None:
        facts = _facts(view)
        why = op._text(op._dict(facts.get("condicion_verificada")).get("por_que_no_se_sabe"))
        if why in ("contradiccion", "lectura_contradice_condicion"):
            no = CONDITION_NOT_GIVEN
        elif view.result.doubt == Doubt.CONTRADICCION:
            no = op.DOUBT_PHRASES[Doubt.CONTRADICCION][0]
        else:
            no = EVIDENCE_NO_QUOTE
    return BOTH_SENSES.format(yes=yes, no=no)


def situation_of(view):
    """El número (1 a 18) de la situación de la página aprobada a la que corresponde `view`."""
    result = view.result
    facts, rule = _facts(view), _facts(view).get("regla")
    if op.is_waiting_report(result):
        return 18
    if not_applicable.shows_not_applicable(result):
        if rule == not_applicable.CONDITION_RULE:
            if _own_cumple(facts) and _who(facts):
                return 23
            return 7 if view.ground is not None and view.ground.proofs else 8
        return 9  # la forma de garantía; la opción no usada (retirada) se dice igual
    if result.outcome == Outcome.CUMPLE:
        if rule == presentation.RULE_PORTAL_ELECTRONIC and _portal_forms(facts):
            return 21
        if rule == SIGNATURE_RULE:
            return 3
        if view.account is not None and view.account.done:
            return 2
        return 4 if rule == ABSENCE_RULE else 1
    if result.outcome == Outcome.NO_CUMPLE:
        return 6 if view.account is not None and view.account.done else 5
    if result.doubt == Doubt.NO_SE_PUDO_EVALUAR:
        return 17
    if result.doubt == Doubt.EXTERNO:
        return 16
    if rule == presentation.RULE_PORTAL_DESK and _desk_where(facts):
        return 22
    if rule == condition_rule.RULE_UNSURE:
        why = _unsure_why(facts)
        if why == condition_rule.WHY_CONTRADICTS and _who(facts):
            return 24
        if why == WHY_NO_CONSTA_MIRADO:
            return 25
        if why == WHY_NO_CONSTA_SIN_UBICAR:
            return 26
    if view.clash:
        return 12
    if rule == condition_rule.RULE_UNSURE or result.doubt == Doubt.CONTRADICCION:
        return 13
    if view.account is not None and not view.account.done:
        return 15
    if view.cause in (por_hacer.PC, por_hacer.PN):
        return 20
    if view.cause == por_hacer.EI:
        return 11
    if _unread_gaps(view):
        return 14
    return 10 if result.outcome == Outcome.SIN_DOCUMENTO else 19


# --- Las frases de cada situación --------------------------------------------------------------------


def _amount_prefix(literal):
    return "$ " if (literal or "").lstrip().startswith("$") else ""


def _percent_account(view, figures, found):
    amount = op._literal(figures, "monto de la garantía")
    percent = op._literal(figures, "porcentaje de la garantía")
    total = op._literal(figures, "total ofertado")
    match = op._PERCENT_OPERATION.match(op._text(found.get("operacion")))
    if not (match and amount and percent and total):
        return ""
    if found.get("resultado") == calculations.COINCIDE:
        return f"La garantía es de {amount}, que es el {percent} del total ofertado ({total})."
    prefix = _amount_prefix(amount)
    expected = f"{prefix}{calculations.ar(match['result'])}"
    try:
        offered = next(op.Decimal(str(i.get("valor"))) for i in figures
                       if i.get("nombre") == "monto de la garantía")
        gap = abs(offered - op.Decimal(match["result"]))
        verb = "Faltan" if offered < op.Decimal(match["result"]) else "Sobran"
        return (f"La garantía es de {amount}; el {percent} del total ofertado ({total}) son "
                f"{expected}. {verb} {prefix}{calculations.ar(gap)}.")
    except (StopIteration, ArithmeticError, ValueError):
        return f"La garantía es de {amount}; el {percent} del total ofertado ({total}) son {expected}."


def _account_sentence(view):
    found = op._dict(_facts(view).get("cuenta"))
    figures = op._clean_figures(found.get("cifras"))
    if found.get("tipo") == calculations.TYPE_PERCENT:
        said = _percent_account(view, figures, found)
        if said:
            return said
    if view.account is not None:
        return view.account.sentence.removeprefix(op.DONE + ": ")
    return ""


def _account_cite(view, ids):
    """La cifra de la oferta de la cuenta, con su archivo y su página."""
    for item in op._clean_figures(op._dict(_facts(view).get("cuenta")).get("cifras")):
        if item.get("fuente") == calculations.SOURCE_OFFER:
            cite = op._dict(item.get("cita"))
            if op._text(cite.get("texto")):
                return [_fact_cite(cite, ids)]
    return []


_MISSING_NOUN = re.compile(r"^\s*falta (?P<art>el|la|los|las) (?P<noun>[^,.;:]+?)"
                           r"(?: de la oferta| con su cita|[,.;:]|$)", re.I)


def _unfinished_account(view, ids):
    """Situación 15: lo que falta para hacer la cuenta, y lo que sí hay de la oferta."""
    found = op._dict(_facts(view).get("cuenta"))
    figures = op._clean_figures(found.get("cifras"))
    missing = op._text(found.get("faltante"))
    kind = found.get("tipo")
    subject, amount_name = (("La garantía", "monto de la garantía") if kind == calculations.TYPE_PERCENT
                            else ("El pagaré", "monto del pagaré"))
    amount = op._literal(figures, amount_name)
    wanted = _MISSING_NOUN.match(missing)
    if amount and wanted and wanted["noun"].lower() != amount_name:
        what = f"{wanted['art'].lower()} {wanted['noun']}"
        percent = op._literal(figures, "porcentaje de la garantía")
        goal = f"saber si es el {percent}" if kind == calculations.TYPE_PERCENT and percent else (
            "saber si está dentro del tope" if kind == calculations.TYPE_MODULES
            else "hacer la cuenta")
        return (f"{subject} es de {amount}, pero falta {what} para {goal}.", f"compare con {what}.",
                _account_cite(view, ids))
    return (_sentence(f"No se pudo hacer la cuenta. {_sentence(missing)}" if missing
                      else "No se pudo hacer la cuenta."), TODO_ACCOUNT, _account_cite(view, ids))


def _firma(view):
    return "Lo que pide este punto está en la oferta. La firma no se puede comprobar leyendo el texto."


def _capital_ref(view):
    return op._capital(_ref(view))


def _condition_text(view):
    verified = op._dict(_facts(view).get("condicion_verificada"))
    return " ".join(op._text(verified.get("condicion")).split()).strip(" .")


def _inline_condition(cond):
    """La condición dentro de una frase: siempre citada entre comillas angulares, tal cual la guarda el
    pliego, porque un recorte del pliego no siempre forma oración (T-455, T-477)."""
    return f"se da la condición «{cond}»" if cond else "se da lo que pone el pliego"


def _not_applicable_condition(view, with_cite):
    """Situaciones 7 y 8: el pliego pone una condición y la oferta no la cumple."""
    cond = _inline_condition(_condition_of(view))
    if with_cite:
        return f"Este punto rige solo si {cond}, y esta oferta dice que no."
    return f"Este punto rige solo si {cond}, y nada en la oferta dice que sea así."


def _guarantee_form(view):
    facts = _facts(view)
    required = " o ".join(guarantee_form.LABELS.get(f, f) for f in facts.get("forma_requisito") or [])
    chosen = " o ".join(guarantee_form.LABELS.get(f, f) for f in facts.get("forma_oferta") or [])
    if not (required and chosen):
        return op.NOT_APPLICABLE_PHRASES.get(facts.get("regla"), ""), ""
    shown = re.search(r"el Portal informa «([^»]+)»", view.result.explanation or "")
    return (f"Este requisito es para quien garantiza con {required}; la oferta garantizó con {chosen}.",
            f"Dato del Portal de Compras: forma de garantía «{shown[1] if shown else chosen}».")


def _condition_cites(view, ids, limit=1):
    verified = op._dict(_facts(view).get("condicion_verificada"))
    cites = []
    for cite in op._list(verified.get("citas")):
        if not op._text(cite.get("texto")):
            continue
        if cite.get("tipo") == "portal":
            cites.append(Cite(_head(cite.get("texto")), "Portal de Compras"))
        else:
            cites.append(_fact_cite(cite, ids))
    return cites[:limit]


def _consultas_in(names):
    parts = []
    for name in names:
        low = name.lower()
        if low.startswith(("el ", "la ", "los ", "las ")):
            parts.append(f"en {name}")
        elif low.startswith("registro "):
            parts.append(f"en el {name}")
        else:
            parts.append(f"en «{name}»")
    return " y ".join(parts)


def _pages_text(pages):
    shown = [str(p) for p in pages]
    return shown[0] if len(shown) == 1 else ", ".join(shown[:-1]) + " y " + shown[-1]


def _unread(view):
    """Situación 14: las páginas que no se pudieron leer y podían tener la respuesta."""
    gaps = _unread_gaps(view)
    name, pages, document_id = gaps[0]
    if not pages:
        where = f"Hay páginas de «{name}» que no se pudieron leer y pueden tener la respuesta."
    elif len(pages) == 1:
        where = f"La página {pages[0]} de «{name}» no se pudo leer y puede tenerlo."
    else:
        where = f"Las páginas {_pages_text(pages)} de «{name}» no se pudieron leer y pueden tenerlo."
    if len(gaps) > 1:
        where += " Lo mismo en otro archivo." if len(gaps) == 2 else (
            f" Lo mismo en otros {len(gaps) - 1} archivos.")
    sentence = f"{_capital_ref(view)} no está en lo que se pudo leer. {where}"
    link = (document_id, pages[0] if pages else None) if document_id else None
    return sentence, ("abra esa página" if len(pages) <= 1 else "abra esas páginas"), link


def _contradiction(view, ids):
    """Situación 13: la oferta dice las dos cosas, o no se pudo saber si se da la condición."""
    facts = _facts(view)
    verified = op._dict(facts.get("condicion_verificada"))
    if facts.get("regla") == condition_rule.RULE_UNSURE:
        # T-421 (REQ-222): «Falta saber si este punto aplica. Rige solo si {condición}, y con lo leído no
        # se pudo saber. Qué hacer: indique si se da; si no se da, el punto no aplica.» La condición va
        # tal como la pone el pliego, entre comillas angulares.
        sentence = f"Rige solo si {_quoted_condition(view)}, y con lo leído no se pudo saber."
        known = _condition_cites(view, ids, limit=2)
        cites = known or [_quote_cite(q) for q in view.quotes[:2]]
        return sentence, TODO_UNKNOWN_CONDITION, cites
    cites = [_quote_cite(q) for q in view.quotes[:2]]
    return ("Dos archivos de la oferta dicen cosas opuestas sobre este punto del pliego.",
            TODO_OPPOSED, cites)


def _quoted_condition(view):
    """La condición tal como la guarda el pliego, entre comillas angulares y sin su «Si» inicial (para
    no decir «si Si …»); sin condición guardada, «se da lo que pone el pliego»."""
    cond = _condition_of(view)
    if len(cond) > 2 and cond[:2].lower() == "si" and cond[2] == " ":
        cond = cond[3:].lstrip()
    return f"«{cond}»" if cond else "se da lo que pone el pliego"


def _motive(view):
    """El motivo guardado del punto (su explicación, dicha sin alias de archivo), tal cual; con más de
    `MOTIVE_MAX` caracteres se corta en una palabra con «…» (el texto entero está en el detalle)."""
    text = " ".join(view.say(view.result.explanation).split())
    if not text:
        text = " ".join(op._text(view.phrase).split())
    text = cut_text(text, MOTIVE_MAX)
    return text if not text or text.endswith((".", "!", "?", "…")) else text + "."


def _no_data(view):
    """Situación 19: hay lectura pero no alcanza el dato. «Motivo: {motivo guardado}.», y si el sistema
    registró la lectura completa, «Se leyeron completos los N archivos.»"""
    motive = _motive(view)
    sentence = f"Motivo: {motive}" if motive else "No consta el motivo."
    count = _complete_count(view)
    note = ("" if not count else "Se leyó completo el archivo." if count == 1
            else f"Se leyeron completos los {count} archivos.")
    return sentence, note, (_todo_answer(view) if view.questions else TODO_ENOUGH)


def _todo_answer(view):
    """«responda: {la pregunta}»: la primera oración del título de la primera pregunta pendiente (hasta
    el primer «?»); sin título, `TODO_ANSWER` (T-441)."""
    pending = [q for q in view.questions if not getattr(q, "done", False)] or list(view.questions)
    title = " ".join(str(getattr(pending[0], "title", "") or "").split()) if pending else ""
    if not title:
        return TODO_ANSWER
    if "?" in title:
        title = title[:title.index("?") + 1]
    else:
        title = re.split(r"(?<=\.)\s", title, 1)[0]
    # La pregunta va entera: es lo que la Comisión tiene que responder (T-455).
    return f"responda: {title}"


def _clip(text, sentences=2, limit=SENTENCE_MAX):
    """`text` en hasta `sentences` oraciones y `limit` caracteres; lo que sobra se corta en una palabra
    con «…» (el texto entero está en el detalle)."""
    text = " ".join((text or "").split())
    parts = _SENTENCE_END.split(text)
    short = " ".join(parts[:sentences])
    if len(short) > limit:
        short = cut_text(short, limit)
    elif len(parts) > sentences:
        short = short.rstrip(" ,;:.") + "…"
    return short


def _missing_document(view):
    """Situación 10: el pliego exige presentar un documento y ninguno de los archivos leídos lo es. Lo
    que exige es la parte marcada del requisito (`where.part`) o, sin ella, el comienzo de su texto."""
    part = view.where.part
    if part and len(part) <= op.PART_MAX:
        asks = f"El pliego exige «{part}»"
    else:
        start = view.pliego_pide
        if len(start) > 120:
            cut = start.rfind(" ", 0, 120)
            start = start[:cut if cut > 60 else 120].rstrip(" ,;:") + "…"
        asks = f"El pliego exige: «{start}»" if start else "El pliego exige un documento"
    count = _complete_count(view)
    read = ("y el archivo leído no lo es" if count == 1 else
            f"y ninguno de los {count} archivos leídos lo es" if count else
            "y ninguno de los archivos leídos lo es")
    return f"{asks} {read}.", TODO_NOT_FOUND


def _clash(view, ids):
    """Situación 12: la revisión de la ausencia encontró un texto que podría contradecir el punto."""
    quotes = op.clash_quotes(view.result.facts)
    cites = [_fact_cite(q, ids) for q in quotes[:1]]
    if quotes:
        text = " ".join(str(quotes[0]["texto"]).split())
        matching = [q for q in view.quotes if " ".join(str(q.citation.text).split()) == text]
        if matching:
            cites = [_quote_cite(matching[0])]
    return ("La oferta trae una frase que podría contradecir este punto del pliego.",
            "decida si esa frase lo contradice.", cites)


def summary_of(view):
    """El `Summary` de `view` (una `opinion.Opinion`)."""
    result, ids = view.result, _doc_ids(view)
    number = situation_of(view)
    name = view.name
    cites, note, todo, link = [], "", "", None
    ref = _ref(view)
    if number == 1:
        sentence = _usable_explanation(view) or f"La oferta trae {ref}."
        cites = [_quote_cite(view.quotes[0])] if view.quotes else []
        note = "" if cites else _portal_note(view)
    elif number == 2:
        sentence = _account_sentence(view)
        cites = _account_cite(view, ids) or ([_quote_cite(view.quotes[0])] if view.quotes else [])
    elif number == 3:
        sentence = _firma(view)
        cites = [_quote_cite(view.quotes[0])] if view.quotes else []
        todo = TODO_SIGNATURE
    elif number == 4:
        sentence = "La oferta no trae nada que contradiga este punto del pliego."
        count = _complete_count(view)
        note = _read_all(count) if count else ""
    elif number == 5:
        sentence = _usable_explanation(view) or f"La oferta no cumple {ref}."
        cites = [_quote_cite(view.quotes[0])] if view.quotes else []
        note = "" if cites else _portal_note(view)
    elif number == 6:
        sentence = _account_sentence(view)
        cites = _account_cite(view, ids) or ([_quote_cite(view.quotes[0])] if view.quotes else [])
    elif number == 21:
        count = len(_portal_forms(_facts(view)))
        sentence = (PORTAL_ELECTRONIC_ONE if count == 1 else PORTAL_ELECTRONIC_MANY.format(n=count))
    elif number == 22:
        sentence = PORTAL_DESK_SENTENCE.format(where=_desk_where(_facts(view)))
        todo = TODO_ANSWER
    elif number == 23:
        name = NOT_APPLICABLE_NAME
        sentence = NOT_APPLICABLE_OWN_CUMPLE.format(cond=_inline_condition(_condition_of(view)),
                                                    who=_who(_facts(view)))
        cites = _condition_cites(view, ids)
    elif number == 24:
        sentence = CONTRADICTS_SENTENCE.format(Who=op._capital(_who(_facts(view))))
        cites = _condition_cites(view, ids)
    elif number == 25:
        sentence = PENDING_NO_CONSTA_MIRADO
    elif number == 26:
        sentence = PENDING_NO_CONSTA_SIN_UBICAR
    elif number in (7, 8):
        name = NOT_APPLICABLE_NAME
        sentence = _not_applicable_condition(view, number == 7)
        if number == 7:
            cites = _condition_cites(view, ids)
        else:
            verified = op._dict(_facts(view).get("condicion_verificada"))
            titles = op._texts(verified.get("documentos_leidos")) or op._texts(
                _facts(view).get("documentos_leidos"))
            count = len(titles) if titles and view.reach is None and not (
                view.read is not None and view.read.gaps) else 0
            note = _read_all(count) if count else ""
    elif number == 9:
        name = NOT_APPLICABLE_NAME
        sentence, note = _guarantee_form(view)
    elif number == 10:
        sentence, todo = _missing_document(view)
    elif number == 11:
        sentence = _usable_explanation(view) or _sentence(view.phrase)
        cites = [_quote_cite(view.quotes[0])] if view.quotes else []
        todo = TODO_ENOUGH
    elif number == 12:
        sentence, todo, cites = _clash(view, ids)
    elif number == 13:
        sentence, todo, cites = _contradiction(view, ids)
    elif number == 14:
        sentence, todo, link = _unread(view)
    elif number == 15:
        sentence, todo, cites = _unfinished_account(view, ids)
    elif number == 16:
        names = op.consultas_of(result)
        where = _consultas_in(names) if names else "fuera de la oferta"
        sentence = (f"{_capital_ref(view)} se comprueba {where}, no en la oferta." if names
                    else f"{_capital_ref(view)} se comprueba fuera de la oferta, no leyéndola.")
        todo = TODO_EXTERNAL
    elif number == 17:
        sentence, todo = SENTENCE_RERUN, TODO_RERUN
    elif number == 20:
        sentence, todo, link = _probable(view)
        cites = [_quote_cite(view.quotes[0])] if view.quotes else []
    elif number == 19:
        sentence, note, todo = _no_data(view)
    else:
        sentence = SENTENCE_WAITING
    notes = []
    if view.both_senses:  # REQ-248: el punto sigue «Para revisar» y la ficha dice las dos evidencias
        notes.append(_both_senses_note(view))
    if _facts(view).get("externo_nota", {}) and op._dict(_facts(view).get("externo_nota")).get(
            "marcado_por_el_modelo") is True and result.doubt != Doubt.EXTERNO:
        notes.append(EXTERNAL_NOTE)  # frase 13 (A4 de T-466)
    # T-477: un monto suelto sale con formato local aunque el texto no pase por `view.say` (lo literal entre «»
    # no se toca).
    sentence, note, todo = (op.local_format(text) for text in (sentence, note, todo))
    return Summary(number, name, sentence, cites, note, todo, link, _looked_cite(view, ids), notes)
