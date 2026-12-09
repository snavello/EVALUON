"""El cuadro de cumplimiento con el panel lado a lado (feature 018, REQ-152 a REQ-154; T-352).

`expedientes/<id>/cuadro/`: los requisitos del pliego en filas (agrupados por tipo), las ofertas en
columnas y, en cada celda, el resultado del punto con su nombre escrito. Es una lectura de la misma
matriz que usan el mosaico «Resultado por oferta» y la tabla de la propuesta (`memo.matrix_page`):
el resultado de cada celda, los totales del pie, los números de los filtros y qué puntos están por
decidir son los de `journey/por_hacer.py`, la definición única, así que los números coinciden con
los mosaicos, el mapa y la lista «Por hacer» (REQ-152, REQ-189). Un punto sin determinar se llama
por su causa, en la celda, en los filtros y en el pie (REQ-198).

Con `?celda=<oferta>-<requisito>` la página dibuja a la derecha el panel del punto: el cuerpo de la
página del punto (`journey/_par.html`, `desde="cuadro"`), con el texto del pliego, el de la oferta, el
motivo y los mismos formularios. Esos formularios envían a la ruta de siempre (`review.decide`);
esta vista no decide ni escribe nada (P3, P6). El rol de lectura ve el panel sin botones.

El filtro (`?filtro=`, T-355) deja las filas que tienen al menos una celda de ese tipo y se conserva
para el regreso de una decisión. Los números de los filtros cuentan puntos (no filas): «Con puntos
por decidir» son los de la acción «Decidir N puntos» y los tres de los sin determinar, los de cada
causa, decididos o no (T-377, REQ-198); la clave vieja `a-decidir` los muestra juntos (los enlaces
que ya circulan siguen andando). Un grupo donde todas las ofertas
cumplen todo (y está confirmado) sale resumido en una línea. «Siguiente a decidir» sigue el orden del
cuadro (tipo, fila, oferta). Sin JavaScript (ADR-0076).
"""

import re
from collections import Counter

from django.http import Http404
from django.shortcuts import render
from django.template.loader import render_to_string
from django.urls import reverse
from django.views.decorators.http import require_GET

from evaluon.journey import bloque, memo, opinion, points, por_hacer, reevaluar
from evaluon.journey.proceso import pasos
from evaluon.journey.temas import s4_propuesta
from evaluon.journey.temas import s4_propuesta_acciones as acciones
from evaluon.journey.temas.s4_descartes import _money
from evaluon.journey.views import portada
from evaluon.portal.models import PortalOfferData
from evaluon.tenders.models import MatrixVersion, RequirementClass

SECTION = "evaluacion"
CELDA = re.compile(r"(\d{1,9})-(\d{1,9})")
RESUMEN_MAX = 110

# El texto de cada celda (los nueve resultados de `por_hacer`; REQ-198, REQ-211) y su clase de color. El color
# solo acompaña: el texto va siempre escrito (REQ-156). Los tres sin determinar, con el tono de su
# causa (`por_hacer.TONOS`: el mismo del mosaico, la dona y la opinión), salvo el lila de lo externo:
# el Cuadro no lo usa (REQ-157, `test_lila_exclusivo.py`: no confundirlo con «Vence hoy»), así que
# «Se resuelve con una consulta externa» queda acá con el tono de «No encontrado en la oferta».
# Decisión del Coordinador (2026-12-05): el nombre ya las distingue y en el Cuadro el lila queda reservado.
SIN_LILA = {"ext": "nd"}
TEXTO_CELDA = {clave: (por_hacer.RESULTADOS[clave], css) for clave, css in (
    (por_hacer.OK, "ok"), (por_hacer.NO, "no"),
    *((clave, SIN_LILA.get(por_hacer.TONOS[clave], por_hacer.TONOS[clave]))
      for clave in por_hacer.SIN_DETERMINAR),
    (por_hacer.ESP, "esp"), (por_hacer.PE, "sin"), (por_hacer.NA, "na"))}
# La leyenda de abajo: cada sin determinar con su nombre y su tono (REQ-198).
LEYENDA = tuple(TEXTO_CELDA[clave] for clave in por_hacer.SIN_DETERMINAR)
TIPOS = (RequirementClass.FORMAL, RequirementClass.ECONOMICO, RequirementClass.TECNICO)
TIPO_TEXTO = {RequirementClass.FORMAL: "Formales", RequirementClass.ECONOMICO: "Económicos",
              RequirementClass.TECNICO: "Técnicos"}


def estado_de(cell, waiting=False, quoted=frozenset()):
    """La clave de `TEXTO_CELDA` de una celda: `_bucket` (la única definición) y «esp» para lo que
    espera el informe técnico. `waiting`: el punto es de una fila técnica de una oferta sin el ok del
    informe; la decisión de esas filas es ese ok, así que se ven «Espera el informe técnico» aunque
    el sistema ya tenga una propuesta (que se sigue viendo en el panel). `quoted`: los resultados
    con una cita de la oferta. Ver `por_hacer.visible_state`."""
    return por_hacer.visible_state(cell, waiting, quoted)


# Un filtro por cada causa de un punto sin determinar (REQ-198, REQ-211), con el nombre en plural.
POR_CAUSA = {"no-encontrado": por_hacer.NE, "falta-saber-si-aplica": por_hacer.CS,
             "documento-exigido": por_hacer.FD,
             "probablemente-cumple": por_hacer.PC, "probablemente-no-cumple": por_hacer.PN,
             "evidencia-insuficiente": por_hacer.EI,
             "falta-documento": por_hacer.DF, "no-se-pudo-evaluar": por_hacer.NSE}
# La clave de antes de REQ-198: los tres juntos. No tiene botón, pero sus enlaces siguen andando.
SIN_DETERMINAR = "a-decidir"
FILTROS = (("todos", "Todos"), ("pendiente", "Con puntos por decidir"),
           ("no-encontrado", "Sin dato suficiente para decidir"),
           ("falta-saber-si-aplica", "Falta saber si este punto aplica"),
           ("documento-exigido", "Falta el documento"),
           ("probablemente-cumple", "Probablemente cumple, a verificar"),
           ("probablemente-no-cumple", "Probablemente no cumple, a verificar"),
           ("evidencia-insuficiente", "Evidencia insuficiente en la oferta"),
           ("falta-documento", "Se resuelven con una consulta externa"),
           ("no-se-pudo-evaluar", "No se pudieron evaluar"),
           ("no-cumple", "No cumple"), ("espera-informe", "Esperan el informe técnico"))


def _coincide(filtro, celda):
    """Si una celda (`key`, `pendiente`) cuenta para ese filtro. «Con puntos por decidir» son los
    de `por_hacer` (con resultado, sin decidir por la Comisión y sin esperar el informe); los de una
    causa, los sin determinar de esa causa, estén decididos o no; `a-decidir`, las tres causas."""
    if filtro == "pendiente":
        return celda["pendiente"]
    if filtro == SIN_DETERMINAR:
        return celda["key"] in por_hacer.SIN_DETERMINAR
    if filtro in POR_CAUSA:
        return celda["key"] == POR_CAUSA[filtro]
    if filtro == "no-cumple":
        return celda["key"] == "no"
    if filtro == "espera-informe":
        return celda["key"] == "esp"
    return True


def _resumen(text):
    text = " ".join((text or "").split())
    return text if len(text) <= RESUMEN_MAX else text[:RESUMEN_MAX].rstrip() + "…"


def _celda_pedida(request, procedure, page):
    """`(oferta, requisito)` de `?celda=`, o `None` si no viene. 404 si no son dos números o si la
    oferta o el requisito no son de este procedimiento. Un requisito de una versión anterior de la
    matriz (hubo una evaluación nueva) es del procedimiento pero ya no está en el cuadro: se
    devuelve igual y la página se dibuja sin panel."""
    raw = request.GET.get("celda", "")
    if not raw:
        return None
    found = CELDA.fullmatch(raw)  # `$` aceptaría un salto de línea al final
    if found is None:
        raise Http404("La celda no es válida.")
    offer_id, requirement_id = int(found.group(1)), int(found.group(2))
    if not any(o.pk == offer_id for o in page.offers):
        raise Http404("Esa oferta no es de este procedimiento.")
    if not any(r.pk == requirement_id for r in page.requirements) and not (
            MatrixVersion.objects.filter(procedure=procedure,
                                         requirements__pk=requirement_id).exists()):
        raise Http404("Ese requisito no es de este procedimiento.")
    return offer_id, requirement_id


def _columnas(page, figures):
    """Las ofertas en columnas: número, oferente, total del acta y lo cumplido hasta ahora, de las
    cuentas de `por_hacer` (las mismas del paso 4 y del mosaico «Resultado por oferta»)."""
    data = {d.offer_id: d for d in PortalOfferData.objects.filter(offer__in=page.offers)}
    by_number = {o.number: o for o in figures.offers} if figures else {}
    found = por_hacer.de(page).por_oferta
    columns = []
    for offer in page.offers:
        info = data.get(offer.pk)
        mine = by_number.get(offer.number)
        seen = found.get(offer.number, Counter())
        sin_determinar = [(por_hacer.RESULTADOS[clave], seen[clave])
                          for clave in por_hacer.SIN_DETERMINAR]
        columns.append({
            "number": offer.number, "bidder": offer.bidder, "figures": mine,
            "total": _money(info.total, info.currency) if info and info.total is not None else "",
            "count": (seen["ok"] + seen["no"] + sum(n for _, n in sin_determinar) + seen["esp"]
                      + seen["pe"]),
            "ok": seen["ok"], "no": seen["no"], "sin_determinar": sin_determinar,
            "ne": seen[por_hacer.NE], "cs": seen[por_hacer.CS], "fd": seen[por_hacer.FD],
            "pc": seen[por_hacer.PC], "pn": seen[por_hacer.PN],
            "ei": seen[por_hacer.EI], "df": seen[por_hacer.DF],
            "nse": seen[por_hacer.NSE],
            "waiting": seen["esp"], "without": seen["pe"]})
    return columns


def _grupos(page, base_url, selected, filtro):
    """Las filas por tipo de requisito, cada celda con su texto, su clase y su enlace."""
    texts = points.texts_of_page(page)
    sentences = points.sentences_of_page(page)
    found = por_hacer.de(page)
    shown = {status.offer.pk for status in page.statuses if status.evaluated}
    groups = []
    for kind in TIPOS:
        rows = []
        for requirement in page.requirements:
            if requirement.category != kind:
                continue
            quotes = texts[requirement.pk].quotes if requirement.pk in texts else []
            title = _resumen(quotes[0].text if quotes else "Sin cita")
            if kind == RequirementClass.TECNICO and not quotes:
                # La cita del pliego ya dice «1. RENGLÓN N° 1 - …»: solo sin cita se escribe el renglón.
                items = ", ".join(str(i) for i in requirement.items)
                title = f"Renglón {items or '—'} · {title}"
            cells = []
            for offer in page.offers:
                cell = page.cells[(offer.pk, requirement.pk)]
                key = found.estado((offer.pk, requirement.pk))
                text, css = TEXTO_CELDA[key]
                anchor = f"c-{offer.pk}-{requirement.pk}"
                query = f"celda={offer.pk}-{requirement.pk}" + (f"&filtro={filtro}" if filtro else "")
                undecided = (offer.pk, requirement.pk) in found.claves_por_decidir
                # «No encontrado en la oferta» por un documento que no se encontró lo dice debajo,
                # como el detalle (REQ-197; ADR-0083, punto 4): «falta el documento», y debajo
                # «por decidir» si no se decidió.
                missing = opinion.cell_note(cell) if key == por_hacer.NE else ""
                note = ("" if not undecided
                        else "por decidir" if key in por_hacer.SIN_DETERMINAR else "sin confirmar")
                # «Se resuelve con una consulta externa» dice qué registro se consulta, antes del
                # estado: «Registro de Proveedores · por decidir» (REQ-203).
                registry = (opinion.registry_note(cell.result)
                            if key == por_hacer.DF and cell.result is not None else "")
                if registry:
                    note = f"{registry} · {note}" if note else registry
                cells.append({
                    "key": key, "text": text, "css": css, "id": anchor,
                    # Un punto por decidir lleva su nota debajo: «por decidir» si es uno de los
                    # tres sin determinar y «sin confirmar» si el sistema propone un resultado
                    # (T-377, REQ-198).
                    "unconfirmed": undecided,
                    # Dos renglones fijos: «falta el documento» y debajo la nota.
                    "falta": missing, "nota": note, "registro": bool(registry),
                    "evaluada": offer.pk in shown,
                    "label": f"Oferta {offer.number}, requisito {requirement.number}",
                    "url": f"{base_url}?{query}#{anchor}" if cell.result is not None else "",
                    "selected": selected == (offer.pk, requirement.pk),
                    "pendiente": undecided})
            # La oración del pliego con su punto (REQ-192); `title` queda para quien no tiene punto
            # guardado: la cita (o «Sin cita») y, en una fila técnica, su renglón.
            mine = sentences.get(requirement.pk, [])
            if kind == RequirementClass.TECNICO:
                mine = points.technical_lead(mine, requirement.items)
            rows.append({"number": requirement.number, "title": title, "cells": cells,
                         "sentences": points.limit(mine)})
        if rows:
            groups.append({"kind": kind, "label": TIPO_TEXTO[kind], "rows": rows})
    return groups


def _filtrar(groups, filtro):
    """`(grupos, cantidades)`: las filas que dejan los filtros y cuántos puntos cuenta cada uno (los
    de las ofertas evaluadas, como `por_hacer`). Con filtro,
    los grupos sin filas desaparecen; sin filtro, el que cumple todo se marca `resumido`."""
    counts = {clave: sum(1 for g in groups for r in g["rows"] for c in r["cells"]
                         if c["evaluada"] and _coincide(clave, c)) for clave, _ in FILTROS}
    shown = []
    for group in groups:
        rows = group["rows"]
        if filtro not in ("", "todos"):
            rows = [r for r in rows if any(_coincide(filtro, c) for c in r["cells"])]
        if not rows:
            continue
        cells = [c for r in rows for c in r["cells"]]
        resumido = (filtro in ("", "todos") and all(c["key"] == "ok" and not c["unconfirmed"]
                                                    and not c["selected"] for c in cells))
        shown.append({**group, "rows": rows, "resumido": resumido})
    return shown, counts


def _siguiente(groups, filtro, selected, base_url):
    """El enlace a la próxima celda a decidir después de la abierta, en el orden del cuadro y con el
    mismo filtro; si ya no queda ninguna de ese filtro, la próxima con algo pendiente. `""` si no
    hay panel abierto o no queda ninguna con resultado para abrir."""
    if selected is None:
        return ""
    orden = [c for g in groups for r in g["rows"] for c in r["cells"]]
    posicion = next((i for i, c in enumerate(orden) if c["selected"]), -1)
    # Con un filtro puesto solo se sigue dentro de ese filtro: la tabla no muestra otras celdas. Sin
    # filtro (todas las filas a la vista) se prefieren las de decidir y después las pendientes.
    claves = ((filtro,) if filtro in (*dict(FILTROS), SIN_DETERMINAR) and filtro != "todos"
              else (SIN_DETERMINAR, "pendiente"))
    for clave in claves:
        for c in orden[posicion + 1:]:
            if c["url"] and _coincide(clave, c) and (clave != "pendiente" or filtro == "pendiente" or c["key"] != "esp"):
                return c["url"]
    return ""


def _bloque(request, procedure, page, columns):
    """Los botones de «Confirmar en bloque» (REQ-204): uno por oferta con puntos confirmables, solo
    para quien puede confirmar. Lista vacía: no hay franja."""
    found = bloque.counts(page, request.user)
    return [{"text": f"Oferta {c['number']} · {por_hacer.puntos(found[offer.pk])}",
             "url": reverse("expedientes:cuadro_bloque", args=[procedure.pk, offer.pk])}
            for c, offer in zip(columns, page.offers) if found.get(offer.pk)]


def _panel(request, procedure, selected, filtro):
    """`(HTML, con_acciones)` del panel de la celda elegida: `("", False)` si no hay celda o su punto ya
    no existe (por ejemplo tras una evaluación nueva), y entonces se muestra el cuadro sin panel.
    `con_acciones`: el panel trae los botones de decidir (para ofrecer «Ir a decidir», T-361)."""
    if selected is None:
        return "", False
    try:
        context = s4_propuesta.par_context(request, procedure, *selected, desde="cuadro",
                                           filtro=filtro or None)
    except Http404:
        return "", False
    # Quien no tiene rol de la Comisión no puede abrir el archivo original (403): la plantilla no le
    # ofrece el enlace y dibuja solo el nombre. El HTML sale entero de la plantilla (nada se reemplaza
    # a mano sobre el texto ya dibujado); `_par.html` no cambia sin `sin_original`.
    context["sin_original"] = not request.user.commission_role
    con_acciones = bool(context.get("can_decide")) and not context.get("technical")
    return render_to_string("journey/_par.html", context, request=request), con_acciones


@require_GET
@memo.scoped
@portada.reading
def cuadro(request, procedure_id):
    overview = portada.overview_of(request, procedure_id)
    procedure = overview.procedure
    page = memo.matrix_page(request.user, procedure.pk)
    selected = _celda_pedida(request, procedure, page)
    filtro = request.GET.get("filtro", "")
    filtro = filtro if filtro in acciones.FILTROS_CUADRO else ""
    figures = s4_propuesta.figures_of(page)
    groups = _grupos(page, reverse("expedientes:cuadro", args=[procedure.pk]), selected, filtro)
    panel, con_acciones = _panel(request, procedure, selected, filtro)
    base = reverse("expedientes:cuadro", args=[procedure.pk])
    siguiente = _siguiente(groups, filtro, selected, base)
    groups, counts = _filtrar(groups, filtro)
    context = portada.shell(request, overview, active=SECTION)
    columns = _columnas(page, figures)
    context.update({
        "section": overview.get(SECTION), "columns": columns, "groups": groups,
        "bloque": _bloque(request, procedure, page, columns),
        # El mensaje de lo que se confirmó en bloque; con una celda abierta lo dibuja su panel.
        "aviso": acciones.unpack(request.GET.get("aviso")) if selected is None else None,
        "total_rows": len(page.requirements), "evaluated": figures is not None,
        "filtro": filtro, "panel": panel, "con_acciones": con_acciones, "siguiente": siguiente,
        # Con la clave vieja `a-decidir` se marcan los tres filtros de los sin determinar.
        "filtros": [{"clave": c, "texto": t, "n": counts[c], "url": f"{base}?filtro={c}",
                     "act": c == filtro or (not filtro and c == "todos")
                     or (filtro == SIN_DETERMINAR and c in POR_CAUSA)}
                    for c, t in FILTROS], "pasos": pasos.PASOS, "pasos_aqui": (4, 6),
        "tab_url": acciones.tab_url(procedure), "leyenda": LEYENDA,
        "reevaluar": reevaluar.of(page, request.user, procedure),
    })
    return render(request, "journey/cuadro.html", context)
