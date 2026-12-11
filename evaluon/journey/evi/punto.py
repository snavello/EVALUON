"""El punto por el que se pregunta (feature 035, T-500; REQ-255, REQ-256, REQ-257).

Un **punto** es un requisito mirado en una oferta. Evi no lee pliegos ni ofertas: recibe, de cada punto, lo
mismo que la ficha del punto ya muestra a la persona (`temas/s4_propuesta.par_context`, que arma la opinión
del sistema con `journey/opinion.py`) y el resultado que cuentan las pantallas (`journey/cuenta.py`, que se
apoya en `por_hacer.py`). Este módulo no calcula ningún resultado ni lo decide: si la ficha no lo muestra,
Evi no lo recibe (P3).

**Qué puntos se pasan** (REQ-255, REQ-257), por orden y sin repetir:

1. El de la pantalla: Evi se abrió desde la ficha de un punto (la ruta trae la oferta y el requisito).
2. Los que nombra la pregunta: «requisito N», «req. N» o «punto N», con N el número de requisito que ve la
   persona en la matriz validada, y «oferta M», con M el número de oferta que ve la persona. Con requisito y
   sin oferta, el punto de cada oferta. Es un análisis de los números de la pregunta contra datos cerrados de
   la base (la matriz validada y las ofertas del procedimiento); no decide ningún resultado. Un número que no
   existe no trae ningún punto: queda anotado como «no encontrado» para que Evi lo diga.

Sin ningún punto y con el procedimiento abierto, Evi recibe la cuenta de los siete resultados por oferta, la
misma de las pantallas.

**Tope** (`MAX_PUNTOS`, `MAX_CARACTERES`): como mucho seis puntos y un máximo de caracteres del bloque; si se
corta, el bloque lo dice.

**Oferentes** (REQ-256): ningún texto que sale de acá lleva el nombre de un oferente. Se reemplaza por
«Oferta N», también dentro de los nombres de archivo y de las citas (`Contexto.anonimizar`, que usa también
`preguntas.mensajes` sobre todo el pedido).
"""

import re
import unicodedata
from dataclasses import dataclass, field

from django.core.exceptions import PermissionDenied
from django.http import Http404

from evaluon.audit.models import Channel
from evaluon.journey import cuenta, memo

MAX_PUNTOS = 6
MAX_CARACTERES = 6000  # del bloque entero de puntos
MAX_CARACTERES_PUNTO = 1500  # de cada punto
MAX_CITA = 300

TITULO_PUNTOS = "PUNTOS DEL PROCEDIMIENTO"
TITULO_CUENTA = "CUENTA POR OFERTA"

_LISTA = r"(\d{1,6}(?:\s*(?:,|;|\by\b|\be\b)\s*\d{1,6})*)"
_NUMERO = r"(?:n[úu]mero|n[°º]|nro\.?)?\s*"
_REQUISITO = re.compile(rf"\b(?:requisitos?|req\.?|puntos?)\s*{_NUMERO}{_LISTA}", re.I)
_OFERTA = re.compile(rf"\bofertas?\s*{_NUMERO}{_LISTA}", re.I)
# Lo que acompaña al nombre de un oferente y suele no repetirse entero en un archivo («S.A.», «SRL»…).
_FORMA_LEGAL = re.compile(r"[\s,]*\b(?:S\.?\s?A\.?\s?S?\.?|S\.?\s?R\.?\s?L\.?|S\.?\s?C\.?\s?A\.?|S\.?\s?H\.?|UTE|LTDA\.?)\s*$",
                          re.I)
_LETRA = "A-Za-z0-9ÁÉÍÓÚÜÑáéíóúüñ"
# Un nombre de archivo suele perder las tildes («Pérez» → «perez_»): cada letra con tilde coincide también sin ella.
_SIN_TILDE = {"a": "aáàäâ", "e": "eéèëê", "i": "iíìïî", "o": "oóòöô", "u": "uúùüû", "n": "nñ"}


def _plegado(texto):
    """El patrón de `texto` que acepta cada letra con o sin tilde (sin distinguir mayúsculas: el patrón es `re.I`)."""
    salida = []
    for c in texto:
        base = unicodedata.normalize("NFD", c)[0].lower()
        salida.append(f"[{_SIN_TILDE[base]}]" if base in _SIN_TILDE else re.escape(c))
    return "".join(salida)


def numeros_de(pregunta):
    """`(requisitos, ofertas)`: los números que la pregunta nombra, sin repetir y en el orden en que aparecen."""
    def numeros(patron):
        vistos = []
        for lista in patron.findall(pregunta or ""):
            for n in re.findall(r"\d+", lista):
                if int(n) not in vistos:
                    vistos.append(int(n))
        return vistos
    return numeros(_REQUISITO), numeros(_OFERTA)


def _anonimizador(procedure):
    """Una función `texto -> texto` que reemplaza el nombre de cada oferente del procedimiento por «Oferta N»."""
    reglas = []
    for oferta in memo.offers(procedure):
        nombre = " ".join((oferta.bidder or "").split())
        variantes = {nombre, _FORMA_LEGAL.sub("", nombre).strip(" ,")}
        for variante in variantes:
            if len(variante) < 3:
                continue
            partes = [_plegado(p) for p in variante.split(" ")]
            patron = rf"(?<![{_LETRA}])" + r"[\s_\-]+".join(partes) + rf"(?![{_LETRA}])"
            reglas.append((len(variante), re.compile(patron, re.I), f"Oferta {oferta.number}"))
    reglas.sort(key=lambda regla: -regla[0])  # el nombre más largo primero

    def anonimizar(texto):
        for _, patron, reemplazo in reglas:
            texto = patron.sub(reemplazo, texto)
        return texto
    return anonimizar


@dataclass
class Contexto:
    """Lo que Evi recibe además de la guía y el estado: los puntos (o la cuenta) y lo que no se encontró."""

    pares: list = field(default_factory=list)  # [(número de requisito, número de oferta)] de los pasados
    no_encontrados: list = field(default_factory=list)  # frases de lo que se nombró y no existe
    cortado: bool = False
    puntos_texto: str = ""
    cuenta_texto: str = ""
    ruta: str = ""
    anonimizar: object = lambda texto: texto

    def bloques(self):
        """Los bloques de texto que se suman al pedido, en orden."""
        return [b for b in (self.puntos_texto, self.cuenta_texto) if b]

    def fuente(self):
        """«lo que el sistema muestra del requisito N de la oferta M», una vez por punto pasado."""
        partes = [f"lo que el sistema muestra del requisito {r} de la oferta {o}" for r, o in self.pares]
        if self.cuenta_texto:
            partes.append("la cuenta de resultados por oferta")
        return partes


def _corto(texto, limite):
    texto = " ".join((texto or "").split())
    if len(texto) <= limite:
        return texto
    cortado = texto[:limite]
    espacio = cortado.rfind(" ")
    return (cortado[:espacio] if espacio > limite // 2 else cortado).rstrip(" ,;:") + "…"


def _por_numero(c):
    """`{(número de requisito, número de oferta): Punto}` de la cuenta."""
    return {(p.requisito.number, p.numero_oferta): p for p in c.puntos}


def del_cuadro(c, requisito_pk, oferta_pk):
    """El `cuenta.Punto` de la oferta y el requisito (números internos de la ruta de la ficha), o `None`."""
    return next((p for p in c.puntos if p.requisito.pk == requisito_pk and p.oferta.pk == oferta_pk), None)


def de_la_pantalla(request, procedure, requisito_pk, oferta_pk):
    """El punto de la ficha desde la que se abrió Evi: `(número de requisito, número de oferta, resultado)` o
    `None` si no es de este procedimiento o todavía no tiene resultado (entonces valen las preguntas del
    procedimiento). El resultado es el que muestran el Cuadro y las cuentas."""
    if requisito_pk is None or oferta_pk is None:
        return None
    try:
        c = cuenta.of_procedure(request.user, procedure)
    except PermissionDenied:
        return None
    p = del_cuadro(c, requisito_pk, oferta_pk)
    if p is None:
        return None
    return p.requisito.number, p.numero_oferta, p.estado_nombre


def _texto_cuenta(c):
    lineas = [TITULO_CUENTA,
              "Cuántos puntos tiene cada oferta en cada uno de los siete resultados, con los números que "
              "muestran las pantallas."]
    for o in c.ofertas:
        if o.evaluada:
            cantidades = ", ".join(f"{cuenta.NOMBRES[e]} {o.n(e)}" for e in cuenta.ESTADOS)
            lineas.append(f"Oferta {o.numero}: {cantidades}.")
        else:
            lineas.append(f"Oferta {o.numero}: todavía no se evaluó.")
    if c.requisitos.se_evaluan:
        lineas.append(f"Requisitos que se evalúan en cada oferta: {c.requisitos.se_evaluan}.")
    return "\n".join(lineas)


def _texto_punto(request, procedure, p):
    """Lo que la ficha del punto muestra, en líneas; `None` si la ficha no lo puede armar."""
    from evaluon.journey.temas import s4_propuesta  # arma la ficha: se carga al usarlo

    try:
        ficha = s4_propuesta.par_context(request, procedure, p.oferta.pk, p.requisito.pk)
    except (Http404, PermissionDenied):
        return None
    opinion = ficha["opinion"]
    resumen = opinion.summary
    lineas = [f"Punto: requisito {p.requisito.number} de la Oferta {p.numero_oferta}"]
    pide = opinion.pliego_pide
    if pide:
        lineas.append(f"Lo que el pliego pide en el requisito {p.requisito.number}: «{_corto(pide, MAX_CITA)}»")
    lineas.append(f"Resultado: {p.estado_nombre}")
    if resumen.name and resumen.name != p.estado_nombre:
        lineas.append(f"Nombre del resultado en la ficha del punto: {resumen.name}")
    lineas.append(f"Opinión del sistema: {_corto(resumen.sentence, 500)}")
    for cita in resumen.cites:
        donde = f" · archivo «{cita.file}»" + (f", página {cita.page}" if cita.page else "") if cita.file else ""
        lineas.append(f"Evidencia: «{_corto(cita.head, MAX_CITA)}»{donde}")
    if resumen.note:
        lineas.append(f"Nota de la ficha: {_corto(resumen.note, 300)}")
    mirado = resumen.looked
    if mirado is not None:
        donde = f", archivo «{mirado.file}»" + (f", página {mirado.page}" if mirado.page else "") if mirado.file else ""
        lineas.append(f"Lo que el sistema miró: «{_corto(mirado.head, MAX_CITA)}»{donde}")
    if resumen.todo:
        lineas.append(f"Qué hacer, según la ficha: {_corto(resumen.todo, 400)}")
    if ficha["vigente"]:
        lineas.append(ficha["vigente"])
    lineas.append("Decisión de la Comisión: " + (ficha["decided"] if ficha["decided"]
                                                  else "todavía no hay una decisión de la Comisión sobre este punto."))
    return _corto_bloque("\n".join(lineas), MAX_CARACTERES_PUNTO)


def _corto_bloque(texto, limite):
    return texto if len(texto) <= limite else texto[:limite].rstrip() + "…"


def contexto(request, procedure, pregunta, *, requisito_pk=None, oferta_pk=None, ruta=""):
    """El `Contexto` de una pregunta: los puntos de la pantalla y los que nombra la pregunta, o la cuenta por
    oferta si no hay ninguno. `requisito_pk` y `oferta_pk` son los de la ruta de la ficha (o `None`)."""
    anonimizar = _anonimizador(procedure)
    salida = Contexto(ruta=ruta, anonimizar=anonimizar)
    try:
        c = cuenta.of_procedure(request.user, procedure)
        page = memo.matrix_page(request.user, procedure.pk, channel=Channel.SCREEN)
    except PermissionDenied:
        return salida
    pedidos = []  # los `cuenta.Punto`, sin repetir
    de_pantalla = del_cuadro(c, requisito_pk, oferta_pk) if requisito_pk is not None else None
    if de_pantalla is not None:
        pedidos.append(de_pantalla)

    requisitos, ofertas = numeros_de(pregunta)
    hay_requisito = {r.number for r in page.requirements}
    hay_oferta = {o.number for o in page.offers}
    por_numero = _por_numero(c)
    for n in requisitos:
        if n not in hay_requisito:
            salida.no_encontrados.append(f"El requisito {n} no figura entre los que se evalúan en este procedimiento.")
    for m in ofertas:
        if m not in hay_oferta:
            salida.no_encontrados.append(f"La oferta {m} no figura entre las ofertas de este procedimiento.")
    for n in (r for r in requisitos if r in hay_requisito):
        destinos = [m for m in ofertas if m in hay_oferta] if ofertas else sorted(hay_oferta)
        for m in destinos:
            p = por_numero.get((n, m))
            if p is None:
                salida.no_encontrados.append(
                    f"El requisito {n} de la oferta {m} todavía no tiene resultado: la oferta no se evaluó.")
            elif p not in pedidos:
                pedidos.append(p)

    if not pedidos:
        salida.cuenta_texto = _texto_cuenta(c)
        if salida.no_encontrados:
            salida.puntos_texto = _bloque_puntos([], salida.no_encontrados, 0)
        salida.puntos_texto = anonimizar(salida.puntos_texto)
        salida.cuenta_texto = anonimizar(salida.cuenta_texto)
        return salida

    textos, fallidos = [], 0
    for p in pedidos[:MAX_PUNTOS]:
        texto = _texto_punto(request, procedure, p)
        if texto is None:
            salida.no_encontrados.append(
                f"El requisito {p.requisito.number} de la oferta {p.numero_oferta} no se pudo abrir.")
            fallidos += 1
            continue
        if sum(len(t) + 2 for t in textos) + len(texto) > MAX_CARACTERES and textos:
            break
        textos.append(texto)
        salida.pares.append((p.requisito.number, p.numero_oferta))
    salida.cortado = len(pedidos) - fallidos > len(textos)
    salida.puntos_texto = anonimizar(_bloque_puntos(textos, salida.no_encontrados,
                                                    len(pedidos) - fallidos if salida.cortado else 0))
    if not textos:
        salida.cuenta_texto = anonimizar(_texto_cuenta(c))
    return salida


def _bloque_puntos(textos, no_encontrados, pedidos):
    """El bloque «PUNTOS DEL PROCEDIMIENTO»: los puntos, lo que no se encontró y, si se cortó, cuántos faltan."""
    lineas = [TITULO_PUNTOS,
              "Un punto es un requisito mirado en una oferta. Esto es lo que el sistema muestra de cada punto "
              "en su pantalla. La decisión es de la Comisión."]
    for texto in textos:
        lineas += ["", texto]
    for frase in no_encontrados:
        lineas += ["", f"No encontrado: {frase}"]
    if pedidos:
        lineas += ["", f"Se muestran {len(textos)} de {pedidos} puntos pedidos; el resto no entra en este pedido."]
    return "\n".join(lineas)
