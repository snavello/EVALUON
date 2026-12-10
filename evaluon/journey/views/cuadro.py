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

El filtro (T-355, T-446) son los de la cuenta única (`journey/cuenta.py`; feature 031, REQ-225, REQ-226):
primero los cinco estados con su cantidad (más «Propuestos por el sistema, sin confirmar»), por la dirección
`?estado=`; y, dentro de «Para revisar» y «Espera un documento», sus causas (`?causa=`). Los números cuentan
puntos (no filas) y son los del resumen del evaluador: salen de `cuenta.filas`. La clave vieja `?filtro=`
sigue andando: se traduce al filtro nuevo. Un grupo donde todas las ofertas cumplen todo (y está
confirmado) sale resumido en una línea. «Siguiente a decidir» sigue el orden del cuadro (tipo, fila,
oferta). Sin JavaScript (ADR-0076).
"""

import re
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal

from django.http import Http404
from django.shortcuts import render
from django.template.loader import render_to_string
from django.urls import reverse
from django.views.decorators.http import require_GET

from evaluon.journey import bloque, memo, opinion, points, por_hacer, reevaluar, renglones
from evaluon.journey import cuenta as cuentas
from evaluon.journey.proceso import pasos
from evaluon.journey.temas import s4_propuesta
from evaluon.journey.temas import s4_propuesta_acciones as acciones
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


def estado_de(cell, waiting, quoted, evidence):
    """La clave de `TEXTO_CELDA` de una celda: `_bucket` (la única definición) y «esp» para lo que
    espera el informe técnico. `waiting`: el punto es de una fila técnica de una oferta sin el ok del
    informe; la decisión de esas filas es ese ok, así que se ven «Espera el informe técnico» aunque
    el sistema ya tenga una propuesta (que se sigue viendo en el panel). `quoted`: los resultados
    con una cita de la oferta; `evidence`: la evidencia de cada punto (`PorHacer.evidencias`). Ver
    `por_hacer.visible_state`."""
    return por_hacer.visible_state(cell, waiting, quoted, evidence)


# Las causas de cada estado que se desdobla (REQ-198, REQ-211): la clave de la dirección (`?causa=`) y la
# clave de `por_hacer` del punto. La suma de las causas de un estado es el número del estado.
CAUSAS = {
    cuentas.REVISAR: (("no-encontrado", por_hacer.NE), ("falta-saber-si-aplica", por_hacer.CS),
                      ("documento-exigido", por_hacer.FD),
                      ("evidencia-insuficiente", por_hacer.EI),
                      ("no-se-pudo-evaluar", por_hacer.NSE), ("sin-resultado", por_hacer.PE)),
    cuentas.ESPERA: (("falta-documento", por_hacer.DF), ("espera-informe", por_hacer.ESP)),
}
# «Sin resultado» solo se ofrece cuando hay puntos (no es una causa que se busque).
CAUSA_SOLO_CON_PUNTOS = ("sin-resultado",)
# Los filtros de la primera fila, en su orden: «Todos», los siete estados, los propuestos y los dos
# probables juntos (034, REQ-249).
TODOS = "todos"
FILTROS = ((TODOS, "Todos"), *((e, cuentas.NOMBRES[e]) for e in cuentas.ESTADOS),
           (cuentas.PROPUESTOS, cuentas.NOMBRES_EXTRA[cuentas.PROPUESTOS]),
           (cuentas.PROBABLES, cuentas.NOMBRES_EXTRA[cuentas.PROBABLES]))
# La marca de cada probable en su celda (el color solo acompaña): «✓?» y «×?».
MARCAS = {por_hacer.PC: "✓?", por_hacer.PN: "×?"}
NOTA_PROBABLE = "a verificar por la Comisión"
# La clave de antes (`?filtro=`) y su filtro nuevo `(estado, causa)`: los enlaces que ya circulan siguen
# andando. «Con puntos por decidir» mezclaba lo que espera revisión con lo propuesto (REQ-226): ya no
# existe y su dirección muestra todos los puntos.
SIN_DETERMINAR = "a-decidir"
DE_FILTRO_VIEJO = {
    "todos": ("", ""), "pendiente": ("", ""), SIN_DETERMINAR: (cuentas.REVISAR, ""),
    "no-cumple": (cuentas.NO_CUMPLE, ""), "espera-informe": (cuentas.ESPERA, "espera-informe"),
    "falta-documento": (cuentas.ESPERA, "falta-documento"),
    **{clave: (cuentas.REVISAR, clave) for clave, _ in CAUSAS[cuentas.REVISAR]},
    # Los enlaces de antes a las dos causas que hoy son estados propios (034).
    "probablemente-cumple": (cuentas.PROB_CUMPLE, ""),
    "probablemente-no-cumple": (cuentas.PROB_NO_CUMPLE, "")}


@dataclass(frozen=True)
class Filtro:
    """El filtro del cuadro: un estado (o `""`: todos, o `propuestos`) y, a veces, una causa."""

    estado: str = ""
    causa: str = ""

    @property
    def activo(self):
        return bool(self.estado)

    @property
    def query(self):
        return "&".join(f"{k}={v}" for k, v in (("estado", self.estado), ("causa", self.causa)) if v)

    @property
    def viejo(self):
        """La clave de `?filtro=` más cercana (la que entiende el regreso de una decisión), o `None`."""
        if self.causa:
            return self.causa if self.causa != "sin-resultado" else SIN_DETERMINAR
        return {cuentas.REVISAR: SIN_DETERMINAR, cuentas.NO_CUMPLE: "no-cumple"}.get(self.estado)


def filtro_pedido(request):
    """El `Filtro` de `?estado=` y `?causa=`, o el de la clave vieja `?filtro=`. Lo desconocido se ignora."""
    estado = request.GET.get("estado", "")
    if estado not in (*cuentas.ESTADOS, cuentas.PROPUESTOS, cuentas.PROBABLES):
        estado = ""
    causa = request.GET.get("causa", "")
    if estado:
        return Filtro(estado, causa if causa in dict(CAUSAS.get(estado, ())) else "")
    viejo = request.GET.get("filtro", "")
    return Filtro(*DE_FILTRO_VIEJO.get(viejo, ("", "")))


def puntos_de(cuenta, filtro):
    """Los puntos de un filtro, de la cuenta (`cuenta.filas`): el detalle de su número."""
    puntos = cuentas.filas(cuenta, None, filtro.estado or None)
    if filtro.causa:
        clave = dict(CAUSAS[filtro.estado])[filtro.causa]
        puntos = [p for p in puntos if p.causa == clave]
    return puntos


def monto(value, currency=""):
    """Un monto en formato argentino, siempre con dos decimales, como en «Ofertas» y en el orden
    económico («$ 96.387.689,50», «$ 100.900.600,00»): el mismo monto se lee igual en todas las pantallas."""
    value = Decimal(value)
    symbol = "$" if (currency or "").strip().upper() in ("", "ARS", "$") else currency.strip()
    texto = f"{value:,.2f}"
    return f"{symbol} " + texto.replace(",", "X").replace(".", ",").replace("X", ".")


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


def _columnas(page, figures, cuenta):
    """Las ofertas en columnas: número, oferente, total del acta y lo cumplido hasta ahora, de las
    cuentas de `por_hacer` (las mismas del paso 4 y del mosaico «Resultado por oferta»); el pie dice los
    cinco estados de la cuenta única (`estados`)."""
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
        mia = cuenta.oferta(offer.number)
        columns.append({
            "number": offer.number, "bidder": offer.bidder, "figures": mine,
            "evaluada": mia.evaluada, "cumple": mia.n(cuentas.CUMPLE), "puntos": mia.total,
            "estados": [(cuentas.NOMBRES[e], mia.n(e)) for e in cuentas.ESTADOS[1:]],
            "total": monto(info.total, info.currency) if info and info.total is not None else "",
            "count": (seen["ok"] + seen["no"] + sum(n for _, n in sin_determinar) + seen["esp"]
                      + seen["pe"]),
            "ok": seen["ok"], "no": seen["no"], "sin_determinar": sin_determinar,
            "ne": seen[por_hacer.NE], "cs": seen[por_hacer.CS], "fd": seen[por_hacer.FD],
            "pc": seen[por_hacer.PC], "pn": seen[por_hacer.PN],
            "ei": seen[por_hacer.EI], "df": seen[por_hacer.DF],
            "nse": seen[por_hacer.NSE],
            "waiting": seen["esp"], "without": seen["pe"]})
    return columns


def _nota(punto, cell, key):
    """`(nota, registro, falta)` de una celda: debajo del estado, la causa si es «Para revisar» o «Espera
    un documento», o «propuesto por el sistema, sin confirmar», o «confirmado por la Comisión»."""
    missing = opinion.cell_note(cell) if key == por_hacer.NE else ""
    registry = (opinion.registry_note(cell.result)
                if key == por_hacer.DF and cell.result is not None else "")
    if punto.estado in cuentas.PROBABLES_ESTADOS:
        nota = NOTA_PROBABLE
    elif punto.estado in (cuentas.REVISAR, cuentas.ESPERA):
        nota = punto.causa_nombre
    elif punto.propuesto:
        nota = "propuesto por el sistema, sin confirmar"
    elif punto.confirmado:
        nota = "confirmado por la Comisión"
    else:
        nota = ""
    if registry:
        nota = f"{registry} · {nota}" if nota else registry
    return nota, bool(registry), missing


def _grupos(page, cuenta, base_url, selected, filtro):
    """Las filas por tipo de requisito, cada celda con el nombre de su estado (los cinco de la cuenta), su
    clase y su enlace. `coincide`: la celda es de las que cuenta el filtro (`puntos_de`)."""
    texts = points.texts_of_page(page)
    sentences = points.sentences_of_page(page)
    por_punto = {p.key: p for p in cuenta.puntos}
    cuentan = {p.key for p in puntos_de(cuenta, filtro)} if filtro.activo else set()
    groups = []
    for kind in TIPOS:
        rows = []
        for requirement in page.requirements:
            if requirement.category != kind:
                continue
            quotes = texts[requirement.pk].quotes if requirement.pk in texts else []
            title = _resumen(quotes[0].text if quotes else "Sin cita")
            renglon = (renglones.titulo(requirement, [q.text for q in quotes], page.procedure.pk)
                       if kind == RequirementClass.TECNICO else None)
            if renglon:  # el mismo título de la matriz del pliego (T-455)
                title = renglon
            elif kind == RequirementClass.TECNICO and not quotes:
                # La cita del pliego ya dice «1. RENGLÓN N° 1 - …»: solo sin cita se escribe el renglón.
                items = ", ".join(str(i) for i in requirement.items)
                title = f"Renglón {items or '—'} · {title}"
            cells = []
            for offer in page.offers:
                cell = page.cells[(offer.pk, requirement.pk)]
                punto = por_punto.get((offer.pk, requirement.pk))
                anchor = f"c-{offer.pk}-{requirement.pk}"
                query = f"celda={offer.pk}-{requirement.pk}" + (f"&{filtro.query}" if filtro.activo else "")
                if punto is None:  # la oferta no tiene ninguna evaluación: no aporta puntos
                    cells.append({
                        "key": "pe", "estado": "", "marca": "", "text": "Sin evaluar", "css": "sin", "id": anchor,
                        "unconfirmed": False, "falta": "", "nota": "", "registro": False,
                        "evaluada": False, "coincide": False, "revisar": False,
                        "label": f"Oferta {offer.number}, requisito {requirement.number}",
                        "url": "", "selected": selected == (offer.pk, requirement.pk)})
                    continue
                key = punto.causa
                nota, registro, falta = _nota(punto, cell, key)
                cells.append({
                    "key": key, "estado": punto.estado, "marca": MARCAS.get(key, ""),
                    "text": punto.estado_nombre,
                    "css": TEXTO_CELDA[key][1], "id": anchor,
                    "unconfirmed": punto.propuesto, "falta": falta, "nota": nota, "registro": registro,
                    "evaluada": True, "coincide": punto.key in cuentan,
                    "revisar": punto.estado == cuentas.REVISAR and key != por_hacer.PE,
                    "label": f"Oferta {offer.number}, requisito {requirement.number}",
                    "url": f"{base_url}?{query}#{anchor}" if cell.result is not None else "",
                    "selected": selected == (offer.pk, requirement.pk)})
            # La oración del pliego con su punto (REQ-192); `title` queda para quien no tiene punto
            # guardado: la cita (o «Sin cita») y, en una fila técnica, su renglón.
            mine = sentences.get(requirement.pk, [])
            if kind == RequirementClass.TECNICO:
                mine = points.technical_lead(mine, requirement.items)
                if renglon:
                    mine = [points.Sentence(label="", parts=((renglon, False),))] + list(mine[1:])
            rows.append({"number": requirement.number, "title": title, "cells": cells,
                         "sentences": points.limit(mine)})
        if rows:
            groups.append({"kind": kind, "label": TIPO_TEXTO[kind], "rows": rows,
                           "en_matriz": cuenta.requisitos.por_tipo_total.get(
                               RequirementClass(kind).label, 0)})
    return groups


def cuantos(total, mostradas, en_matriz):
    """«14 requisitos», «5 de 14 requisitos» o, si el grupo tiene requisitos que no se evalúan contra las
    ofertas, «14 de 15 (1 no se evalúa contra las ofertas)»: el mismo número que «Pliego y matriz» (T-455).
    `total` son los que se evalúan, `mostradas` las filas que deja el filtro y `en_matriz` los de la matriz."""
    fuera = max(0, en_matriz - total)
    if not fuera:
        return (f"{mostradas} de {total} requisitos" if mostradas != total
                else f"{total} requisito{'' if total == 1 else 's'}")
    nota = f"{fuera} no se evalúa" if fuera == 1 else f"{fuera} no se evalúan"
    if mostradas != total:
        return f"{mostradas} de {total} que se evalúan ({nota} contra las ofertas)"
    return f"{total} de {en_matriz} ({nota} contra las ofertas)"


def _filtrar(groups, filtro):
    """Los grupos con las filas que deja el filtro. Cada grupo dice `total` (sus requisitos, de los que
    la suma de los grupos es `cuenta.requisitos.se_evaluan`) y `mostradas`. Con filtro, los grupos sin
    filas desaparecen; sin filtro, el que cumple todo se marca `resumido`."""
    shown = []
    for group in groups:
        rows = group["rows"]
        if filtro.activo:
            rows = [r for r in rows if any(c["coincide"] for c in r["cells"])]
        if not rows:
            continue
        cells = [c for r in rows for c in r["cells"]]
        resumido = (not filtro.activo and all(c["estado"] == cuentas.CUMPLE and not c["unconfirmed"]
                                              and c["nota"] == "confirmado por la Comisión"
                                              and not c["selected"] for c in cells))
        shown.append({**group, "rows": rows, "total": len(group["rows"]), "mostradas": len(rows),
                      "resumido": resumido,
                      "cuantos": cuantos(len(group["rows"]), len(rows), group["en_matriz"])})
    return shown


def _siguiente(groups, filtro, selected):
    """El enlace a la próxima celda a decidir después de la abierta, en el orden del cuadro y con el
    mismo filtro; sin filtro, la próxima «Para revisar» y después la próxima propuesta. `""` si no hay
    panel abierto o no queda ninguna con resultado para abrir."""
    if selected is None:
        return ""
    orden = [c for g in groups for r in g["rows"] for c in r["cells"]]
    posicion = next((i for i, c in enumerate(orden) if c["selected"]), -1)
    reglas = ((lambda c: c["coincide"]),) if filtro.activo else (
        lambda c: c["revisar"], lambda c: c["unconfirmed"])
    for regla in reglas:
        for c in orden[posicion + 1:]:
            if c["url"] and regla(c):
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


def _filtros(cuenta, filtro, base):
    """`(estados, causas)`: la primera fila de chips (todos, los siete estados, los propuestos y los probables) y, con
    «Para revisar» o «Espera un documento», la segunda (sus causas). Todos los números son de la cuenta."""
    primera = []
    for clave, texto in FILTROS:
        estado = "" if clave == TODOS else clave
        n = len(cuentas.filas(cuenta, None, estado or None))
        primera.append({"clave": clave, "texto": texto, "n": n,
                        "url": f"{base}?estado={clave}" if estado else base,
                        "act": filtro.estado == estado and not filtro.causa})
    segunda = []
    if filtro.estado in CAUSAS:
        de_estado = cuentas.filas(cuenta, None, filtro.estado)
        segunda.append({"clave": "", "texto": f"Todas las causas de «{cuentas.NOMBRES[filtro.estado]}»",
                        "n": len(de_estado), "url": f"{base}?estado={filtro.estado}",
                        "act": not filtro.causa})
        for clave, por_clave in CAUSAS[filtro.estado]:
            n = sum(1 for p in de_estado if p.causa == por_clave)
            if n or clave not in CAUSA_SOLO_CON_PUNTOS:
                segunda.append({"clave": clave, "texto": por_hacer.RESULTADOS[por_clave], "n": n,
                                "url": f"{base}?estado={filtro.estado}&causa={clave}",
                                "act": filtro.causa == clave})
    return primera, segunda


@require_GET
@memo.scoped
@portada.reading
def cuadro(request, procedure_id):
    overview = portada.overview_of(request, procedure_id)
    procedure = overview.procedure
    page = memo.matrix_page(request.user, procedure.pk)
    cuenta = cuentas.of_procedure(request.user, procedure)
    selected = _celda_pedida(request, procedure, page)
    filtro = filtro_pedido(request)
    figures = s4_propuesta.figures_of(page)
    base = reverse("expedientes:cuadro", args=[procedure.pk])
    todos = _grupos(page, cuenta, base, selected, filtro)
    panel, con_acciones = _panel(request, procedure, selected, filtro.viejo)
    siguiente = _siguiente(todos, filtro, selected)
    groups = _filtrar(todos, filtro)
    context = portada.shell(request, overview, active=SECTION)
    columns = _columnas(page, figures, cuenta)
    estados, causas = _filtros(cuenta, filtro, base)
    context.update({
        "section": overview.get(SECTION), "columns": columns, "groups": groups,
        "bloque": _bloque(request, procedure, page, columns),
        # El mensaje de lo que se confirmó en bloque; con una celda abierta lo dibuja su panel.
        "aviso": acciones.unpack(request.GET.get("aviso")) if selected is None else None,
        "total_rows": len(page.requirements), "evaluated": figures is not None,
        "filtro": filtro.query, "panel": panel, "con_acciones": con_acciones, "siguiente": siguiente,
        "filtros": estados, "causas": causas,
        "no_se_evaluan": cuenta.requisitos.no_se_evaluan, "pasos": pasos.PASOS, "pasos_aqui": (4, 6),
        "tab_url": acciones.tab_url(procedure), "leyenda": LEYENDA,
        "reevaluar": reevaluar.of(page, request.user, procedure),
    })
    return render(request, "journey/cuadro.html", context)
