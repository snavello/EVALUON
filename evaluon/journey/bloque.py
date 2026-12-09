"""Confirmar en bloque, por oferta, en el Cuadro de cumplimiento (feature 027, T-383; REQ-204).

Qué puntos se pueden confirmar en bloque lo define una sola vez `review.block_checks` (el servicio que
confirma y esta pantalla usan la misma): el resultado vigente lo propuso el sistema como «Cumple»
(o «No aplica»), la Comisión no decidió nada y tiene fundamento (una cita de la oferta, un dato del
Portal o una regla). Acá se parte de los puntos «por decidir» de `por_hacer` (la definición única de
qué falta decidir) y se les pregunta a `block_checks`; la lista de cada oferta suma, para cada punto,
el requisito con su punto del pliego, la opinión y el fundamento en una línea. Solo lee: no confirma
nada (P3); confirmar es un POST del evaluador a `confirm_many`.
"""

from dataclasses import dataclass, replace

from django.urls import reverse

from evaluon.accounts.models import CommissionRole
from evaluon.assessment import not_applicable
from evaluon.assessment.absence import RULE as ABSENCE_RULE
from evaluon.assessment.models import CitationKind
from evaluon.assessment.services import review
from evaluon.journey import basis, opinion, points, por_hacer

LINE_CHARS = 140
RULE_TEXT = {
    ABSENCE_RULE: "Regla de cumplimiento por ausencia: ningún documento leído lo contradice",
    "cumple_con_partes_impuestas": ("Regla: el pliego lo impone a toda oferta y la oferta, leída completa, "
                                    "no lo contradice"),
}
# Una regla sin frase propia no muestra su nombre interno (REQ-232): se remite a la ficha del punto.
RULE_FALLBACK = "Regla del sistema: el fundamento está en la ficha del punto"


@dataclass(frozen=True)
class Item:
    """Un punto confirmable: su resultado, su requisito y lo que la lista dibuja."""

    result: object
    requirement: object
    estado: str  # `por_hacer.OK` o `por_hacer.NA`
    ground: str  # `review.GROUND_*`
    sentences: list
    fundamento: str = ""
    url: str = ""

    @property
    def opinion(self):
        return por_hacer.RESULTADOS[self.estado]


def can_confirm(user):
    """Quien hoy puede confirmar un punto de a uno: el evaluador de la Comisión."""
    return getattr(user, "commission_role", "") == CommissionRole.EVALUATOR


def _one_line(text, chars=LINE_CHARS):
    text = " ".join((text or "").split())
    return text if len(text) <= chars else text[:chars].rstrip() + "…"


def confirmables(page):
    """`{id de la oferta: [Item]}` de los puntos confirmables en bloque de `page`, en el orden de la
    matriz (requisito) y solo de ofertas con alguno. Dos consultas más las de `por_hacer`."""
    return _classify(page)[0]


def signature_counts(page):
    """`{id de la oferta: cuántos puntos}` que el sistema propone «Cumple», todavía sin decisión, y quedan
    fuera del bloque porque hay que mirar la firma en el original (T-413, REQ-213)."""
    return _classify(page)[1]


def _classify(page):
    """`(confirmables, con aviso de firma)` de `page`: la definición única de `review.block_checks`."""
    found = por_hacer.de(page)
    candidates = []
    for requirement in page.requirements:
        for offer in page.offers:
            key = (offer.pk, requirement.pk)
            cell = page.cells[key]
            if (cell.result is not None and key in found.claves_por_decidir
                    and found.estado(key) in (por_hacer.OK, por_hacer.NA)):
                candidates.append((offer, requirement, cell, found.estado(key)))
    checks = review.block_checks([c[2].result for c in candidates])
    sentences = points.sentences_of_page(page)
    base = reverse("expedientes:cuadro", args=[page.procedure.pk])
    out, signed = {}, {}
    for offer, requirement, cell, estado in candidates:
        check = checks[cell.result.pk]
        if check.reason == "signature":
            signed[offer.pk] = signed.get(offer.pk, 0) + 1
        if not check.confirmable:
            continue
        anchor = f"c-{offer.pk}-{requirement.pk}"
        out.setdefault(offer.pk, []).append(Item(
            result=cell.result, requirement=requirement, estado=estado, ground=check.ground,
            sentences=points.limit(sentences.get(requirement.pk, [])),
            url=f"{base}?celda={offer.pk}-{requirement.pk}#{anchor}"))
    return out, signed


def counts(page, user):
    """`{id de la oferta: cuántos puntos}`; vacío si `user` no puede confirmar."""
    if not can_confirm(user):
        return {}
    return {offer_id: len(items) for offer_id, items in confirmables(page).items()}


def signature_note(count):
    """La frase de la pantalla de «Confirmar en bloque» sobre los puntos que quedan fuera por la firma;
    vacía si no hay (T-413, REQ-213)."""
    if not count:
        return ""
    if count == 1:
        return ("1 punto queda fuera porque hay que mirar la firma en el original: se confirma de a "
                "uno, desde su ficha.")
    return (f"{count} puntos quedan fuera porque hay que mirar la firma en el original: se confirman "
            "de a uno, desde su ficha.")


def _fundamento(item, grounds):
    """El fundamento en una línea: archivo, página y comienzo de la cita de la oferta; o el dato del
    Portal; o la regla."""
    pk = item.result.pk
    if item.ground == review.GROUND_OFFER and grounds.offer.get(pk):
        cita = grounds.offer[pk][0]
        page = f", página {cita.page}" if cita.page else ""
        return f"Archivo «{cita.document.title}»{page}: «{_one_line(cita.text)}»"
    if item.ground == review.GROUND_PORTAL and grounds.portal.get(pk):
        return ("Dato del Portal de Compras: «"
                f"{_one_line(opinion.local_format(grounds.portal[pk][0].text))}»")
    rule = (item.result.facts or {}).get("regla")
    if not_applicable.is_not_applicable(item.result):
        why = opinion.NOT_APPLICABLE_PHRASES.get(rule, "no aplica a la oferta")
        return f"Regla: {why}"
    return RULE_TEXT.get(rule, RULE_FALLBACK)


def for_offer(page, offer_id):
    """Los `Item` de la oferta, con su fundamento escrito (para la lista)."""
    items = confirmables(page).get(offer_id, [])
    grounds = basis.grounds_of([i.result.pk for i in items],
                               kinds=(CitationKind.OFERTA, CitationKind.PORTAL))
    return [replace(item, fundamento=_fundamento(item, grounds)) for item in items]
