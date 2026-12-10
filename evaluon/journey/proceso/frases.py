"""Las frases de los pasos 4 y 6 de la portada, armadas desde `journey/cuenta.py` (feature 031, T-450;
REQ-225, REQ-226, REQ-231): los mismos siete estados, con los mismos nombres y los mismos números que el
resumen del evaluador. Ningún número se recalcula por otro camino. Solo lee."""

from collections import Counter

from evaluon.journey import cuenta as cuentas
from evaluon.journey import por_hacer

_VERBOS = {cuentas.CUMPLE: ("cumple", "cumplen"), cuentas.NO_CUMPLE: ("no cumple", "no cumplen"),
           cuentas.PROB_CUMPLE: ("probablemente cumple", "probablemente cumplen"),
           cuentas.PROB_NO_CUMPLE: ("probablemente no cumple", "probablemente no cumplen"),
           cuentas.NO_APLICA: ("no aplica", "no aplican"),
           cuentas.REVISAR: ("para revisar", "para revisar"),
           cuentas.ESPERA: ("espera un documento", "esperan un documento")}


def _de(estado, n):
    uno, varios = _VERBOS[estado]
    return f"{n} {uno if n == 1 else varios}"


def renglon_paso4(cuenta):
    """«28 cumplen · 0 no cumplen · 21 no aplican · 20 para revisar · 27 esperan un documento». Los dos
    probables («10 probablemente cumplen») se nombran solo cuando hay alguno: sin ellos es la línea de siempre."""
    return " · ".join(_de(e, cuenta.totales[e]) for e in cuentas.ESTADOS
                      if cuenta.totales[e] or e not in cuentas.PROBABLES_ESTADOS)


def renglon_paso6(cuenta):
    """«15 para revisar · 10 probables a verificar · 49 propuestos sin confirmar · 26 esperan un documento»
    (solo lo que no es cero)."""
    partes = []
    if cuenta.totales[cuentas.REVISAR]:
        partes.append(_de(cuentas.REVISAR, cuenta.totales[cuentas.REVISAR]))
    if cuenta.probables:
        n = cuenta.probables
        partes.append(f"{n} {'probable' if n == 1 else 'probables'} a verificar")
    if cuenta.propuestos:
        n = cuenta.propuestos
        partes.append(f"{n} {'propuesto' if n == 1 else 'propuestos'} sin confirmar")
    if cuenta.totales[cuentas.ESPERA]:
        partes.append(_de(cuentas.ESPERA, cuenta.totales[cuentas.ESPERA]))
    return " · ".join(partes) or "Nada para revisar ni para confirmar"


def _enumerar(partes):
    return partes[0] if len(partes) == 1 else ", ".join(partes[:-1]) + " y " + partes[-1]


def _causas_de_revisar(cuenta):
    causas = Counter(p.causa for p in cuenta.puntos if p.estado == cuentas.REVISAR)
    partes = [por_hacer.cuenta(c, causas[c]) for c in por_hacer.SIN_DETERMINAR
              if causas[c] and c not in (por_hacer.PC, por_hacer.PN)]
    if causas[por_hacer.PE]:
        partes.append(f"{causas[por_hacer.PE]} sin resultado")
    return partes


def nota_paso4(cuenta):
    """La oración larga del paso 4: de cuántos puntos se habla, dónde cae cada uno y, una sola vez, de qué
    se componen los que esperan un documento y los que hay que revisar. Cada número es el de la cuenta y
    las partes suman el total que la encabeza. Vacía sin evaluación."""
    if cuenta is None or not cuenta.ofertas_evaluadas:
        return ""
    t = cuenta.totales
    total = sum(t.values())
    ofertas = cuenta.ofertas_evaluadas
    reparto = [_de(e, t[e]) for e in cuentas.ESTADOS if t[e] or e == cuentas.CUMPLE]
    esperan = Counter(p.causa for p in cuenta.puntos if p.estado == cuentas.ESPERA)
    if t[cuentas.ESPERA]:
        reparto[-1] += (f" ({esperan[por_hacer.ESP]} el informe técnico, "
                        f"{esperan[por_hacer.DF]} la hoja de compliance)")
    frase = (f"De {por_hacer.puntos(total)} ({cuenta.requisitos.se_evaluan} "
             f"requisito{'' if cuenta.requisitos.se_evaluan == 1 else 's'} × {ofertas} "
             f"oferta{'' if ofertas == 1 else 's'} evaluada{'' if ofertas == 1 else 's'}): "
             f"{_enumerar(reparto)}.")
    causa = nota_revisar(cuenta)
    return f"{frase} {causa}" if causa else frase


def nota_revisar(cuenta):
    """«Los 20 para revisar son 10 sin dato suficiente para decidir, …»: de qué se componen, una sola vez
    y sumando el total. Vacía si no hay ninguno."""
    causas = _causas_de_revisar(cuenta) if cuenta is not None else []
    if not causas:
        return ""
    return f"Los {cuenta.totales[cuentas.REVISAR]} para revisar son {_enumerar(causas)}."


def nota_paso6(cuenta):
    """La nota del paso 6: de qué se componen los propuestos sin confirmar."""
    if cuenta is None or not cuenta.propuestos:
        return ""
    partes = [f"{cuenta.propuestos_por_estado[e]} «{cuentas.NOMBRES[e].lower()}»"
              for e in (cuentas.NO_CUMPLE, cuentas.CUMPLE, cuentas.NO_APLICA)
              if cuenta.propuestos_por_estado[e]]
    return f"Propuestos por el sistema, sin confirmar: {_enumerar(partes)}."
