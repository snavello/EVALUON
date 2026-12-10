"""Lo que repiten los detalles de «Evaluación y dictamen» con las palabras de la cuenta única (feature 031,
T-453; REQ-225, REQ-226, REQ-231): la tabla «Resultado por oferta» (los mismos siete estados del resumen,
con su desglose por causa agrupado bajo el estado) y los números del orden económico. Todo sale de
`journey/cuenta.py`; nada se recalcula por otro camino. Solo lee."""

from collections import Counter
from dataclasses import dataclass

from evaluon.journey import cuenta as cuentas
from evaluon.journey import por_hacer, resumen_evaluador

# Cómo se nombra cada causa dentro de su estado (las claves son `por_hacer.RESULTADOS`).
_CAUSAS_ESPERA = ((por_hacer.ESP, "el informe técnico"), (por_hacer.DF, "la hoja de compliance"))


@dataclass(frozen=True)
class Aclaracion:
    """«Para revisar 8: 4 sin dato suficiente, 1 …»: un estado de una oferta con sus causas."""

    estado: str
    nombre: str
    n: int
    causas: tuple  # textos «N …» que suman `n`


@dataclass(frozen=True)
class DeOferta:
    numero: int
    oferente: str
    aclaraciones: tuple


def causas(puntos, estado):
    """Los textos «N causa» de los `puntos` de `estado`; suman la cantidad de esos puntos."""
    hallados = Counter(p.causa for p in puntos if p.estado == estado)
    if estado == cuentas.ESPERA:
        return tuple(f"{hallados[c]} {texto}" for c, texto in _CAUSAS_ESPERA if hallados[c])
    partes = [por_hacer.cuenta(c, hallados[c]) for c in por_hacer.SIN_DETERMINAR
              if c not in (por_hacer.DF, por_hacer.PC, por_hacer.PN) and hallados[c]]
    if hallados[por_hacer.PE]:
        partes.append(f"{hallados[por_hacer.PE]} sin resultado")
    return tuple(partes)


def aclaraciones(cuenta):
    """Por oferta evaluada, el desglose de «Para revisar» y de «Espera un documento» por causa."""
    resultado = []
    for o in cuenta.ofertas:
        if not o.evaluada:
            continue
        mias = tuple(Aclaracion(e, cuentas.NOMBRES[e], o.n(e), causas(o.puntos, e))
                     for e in (cuentas.REVISAR, cuentas.ESPERA) if o.n(e))
        if mias:
            resultado.append(DeOferta(o.numero, o.oferta.bidder, mias))
    return tuple(resultado)


def resultado_por_oferta(cuenta, procedure):
    """El contexto de la tabla «Resultado por oferta»: `filas`, `totales`, `leyenda` (como el resumen),
    `requisitos` y las `aclaraciones` por causa."""
    filas, totales, leyenda = resumen_evaluador.tabla(cuenta, procedure)
    return {"filas": filas, "totales": totales, "leyenda": leyenda,
            "requisitos": cuenta.requisitos.se_evaluan, "aclaraciones": aclaraciones(cuenta),
            "confirmacion": resumen_evaluador.confirmacion(cuenta, procedure)}
