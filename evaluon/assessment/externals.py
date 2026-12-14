"""Verificaciones externas: lo que no se resuelve con la oferta (REQ-063; plan 004, "Qué se
decide sin el modelo y en qué orden", regla 1; ADR-0043; T-166).

Un requisito es externo solo si su texto vigente del pliego coincide con el catálogo de abajo
(REQ-237); la marca `externo` del modelo queda como nota (`note`) y el punto sigue su lectura. El resultado es siempre el mismo: "no determinado" con el motivo
`externo`, que la pantalla rotula «Falta la hoja de compliance». Nunca es una "duda", ni "no se
encontró el documento", ni una pregunta a la Comisión: la acción es subir la hoja (decisión
literal del responsable: «eso lo integrará un documento que llamamos hoja de compliance»). El
sistema no infiere la consulta (P9).

Si la Comisión ya subió la hoja (una decisión `subsanar` sobre un resultado `externo` del mismo
par, o la hoja de compliance de la oferta, un documento de tipo `compliance`: T-189, REQ-073), la
regla no rige y el punto se evalúa por lectura, con su cita. Desde T-507 (REQ-258, REQ-259; ADR-0111), si
el texto del pliego casa con el catálogo y la hoja ya está leída, el punto se lee en pedidos cuyos únicos
documentos son las hojas (`sheet_pieces`, `hoja-v1`): lo que la hoja asienta lo resuelve y lo demás que
traiga la oferta no entra. Si la oferta tiene hoja y esa lectura no encontró en ella nada sobre este
chequeo, el resultado es «no determinado» con la explicación de que la hoja no lo trata (no «no se
encontró el documento»): `_sheet_gap` lo dice para `sin_documento` y, en un punto leído de la hoja
(`pair.sheet_read`), para `no_determinado` con `sin_dato`.

El catálogo es una lista de expresiones en código, versionada con `ASSESSMENT_RULES_VERSION`.
Sumar un tipo de verificación es un cambio de código con su prueba. Cada entrada es lo más
específica que se pudo, para no marcar como externo un requisito que se resuelve con la oferta
(un documento que el oferente debe acompañar sigue su camino: lo marca el modelo si corresponde).
"""

import re
import unicodedata
from dataclasses import dataclass, replace

from evaluon.assessment import combine
from evaluon.assessment.models import Action, Decision, Doubt
from evaluon.offers.models import Document, DocumentKind

RULE_CATALOG = "externo_catalogo"
RULE_SHEET_GAP = "externo_hoja_sin_chequeo"

SHEET_GAP = ("La hoja de compliance de la oferta no trata este chequeo{what}: no se puede "
             "determinar. Si la Comisión tiene una hoja que lo incluya, puede subirla.")

EXPLANATION = ("Falta la hoja de compliance: este requisito se verifica con una consulta fuera "
               "de la oferta{what}, y esa hoja no está cargada. Se resuelve subiendo la hoja "
               "(aunque informe que no cumple).")


def fold(text):
    """Minúsculas, sin acentos y con los espacios colapsados: lo que se compara con el catálogo."""
    plain = unicodedata.normalize("NFKD", text or "")
    plain = "".join(ch for ch in plain if not unicodedata.combining(ch))
    return " ".join(plain.lower().split())


# Verbos con que un pliego dice que algo se comprueba por una consulta de la Comisión.
_VERIFIED = r"(?:verific|consult|constat|comprob|control|valid)"

# Verbos con que un pliego dice que una póliza se comprueba (no «válida» como adjetivo).
_POLICY_VERB = r"(?:verific|consult|constat|comprob|validar|validacion|validen?\b)"


# T-370 (H-1): verbos de la entrada de condenas, mas estrictos que `_VERIFIED`: «valid» casaria con
# «valida» (adjetivo) y «control» con «controladas/controlantes» en una declaracion jurada.
_CONVICTION_VERB = r"(?:verific|consult|constat|comprob|validar|validacion|validen?\b|controlar)"


@dataclass(frozen=True)
class ExternalCheck:
    """Un tipo de verificación externa: clave estable, rótulo (qué consulta falta) y la
    expresión que lo reconoce en el texto del pliego (ya sin acentos y en minúsculas)."""

    key: str
    label: str
    pattern: re.Pattern

    def matches(self, folded):
        return self.pattern.search(folded) is not None


def _check(key, label, pattern):
    return ExternalCheck(key, label, re.compile(pattern))


CATALOG = (
    _check("registro_proveedores", "Registro de Proveedores",
           r"(?:(?:estar|encontrarse|hallarse|figurar)\s+inscript[oa]s?\b.{0,60}"
           r"registro de proveedores"
           rf"|registro de proveedores.{{0,80}}{_VERIFIED}"
           rf"|{_VERIFIED}\w*.{{0,80}}registro de proveedores"
           r"|tramite de inscripcion.{0,60}registro de proveedores"
           r"|estado de (?:la )?inscripcion.{0,60}registro de proveedores)"),
    # T-370 (REQ-178): REPSAL y las sanciones de ARCA son dos consultas distintas, cada una con su
    # rótulo; un texto que nombra las dos las muestra las dos.
    _check("repsal", "REPSAL",
           r"\brepsal\b|registro publico de empleadores con sanciones laborales"),
    _check("sanciones_arca", "sanciones de ARCA",
           r"registro de sancionados|\bsancionad[oa]s?\b"
           r"|\b(?:suspendid|inhabilitad)[oa]s?\b.{0,60}\b(?:arca|afip)\b"),
    # T-370 (REQ-176, REQ-177): las condenas por delitos dolosos (art. 18 inc. h, Disp. 247/2022)
    # se consultan fuera de la oferta. Solo se reconoce el pliego que dice que la Comisión las
    # verifica o consulta; la declaración jurada en que el oferente dice no
    # tener condenas es un documento de la oferta (mismo criterio que `habilidad_contratar`).
    _check("condenas_dolosas", "condenas por delitos dolosos",
           # T-374: el sistema de la consulta (Atenea) es interno de ARCA y los pliegos no lo
           # nombran: no se reconoce por nombre.
           rf"(?:condenas?|antecedentes penales|delitos? dolosos?).{{0,100}}{_CONVICTION_VERB}"
           rf"|{_CONVICTION_VERB}\w*.{{0,100}}(?:condenas?|antecedentes penales|delitos? dolosos?)"),
    _check("deuda", "situación de deuda del oferente",
           r"deuda exigible|existencia de deuda|deuda (?:tributaria|previsional|fiscal)"
           r"|situacion (?:fiscal|previsional)"),
    _check("seguros", "Superintendencia de Seguros de la Nación",
           # T-172 (H-C): la mención de la Superintendencia, o un verbo de verificación sobre la
           # póliza. Una póliza que el oferente presenta no es externa.
           r"superintendencia de seguros|\bssn\b"
           # T-175: la Resolución 219/2018 de la Superintendencia de Seguros de la Nación (y sus
           # modificatorias) fija los requisitos de la póliza de caución electrónica y rige en
           # todos los pliegos de la AFIP/ARCA (normativa nacional, no un dato de un caso): quien
           # la nombra pide que la Comisión valide la póliza ante la Superintendencia. Una póliza
           # que el oferente presenta, sin esa norma, sigue siendo un documento de la oferta.
           r"|\bresolucion\s*(?:(?:n|no|nro|ssn)\b\W{0,3}\s*)*219\s*/\s*(?:20)?18\b"
           r"|validacion de (?:la |las )?polizas?|validez de (?:la |las )?polizas?"
           rf"|polizas?.{{0,80}}{_POLICY_VERB}|{_POLICY_VERB}\w*.{{0,80}}polizas?"),
    # T-231 (E-6): la declaración jurada de habilidad que el oferente completa, suscribe y adjunta
    # a su oferta es un documento de la oferta, no una verificación externa. Lo externo es la
    # consulta que hace la Comisión (al Registro de Proveedores, a los sancionados, a la deuda):
    # solo se reconoce el pliego que dice que la habilidad para contratar se verifica.
    _check("habilidad_contratar", "habilidad para contratar",
           rf"habilidad para contratar.{{0,120}}{_VERIFIED}"
           rf"|{_VERIFIED}\w*.{{0,120}}habilidad para contratar"),
)


def match(text):
    """Las entradas del catálogo que reconocen el texto del requisito (lista, quizá vacía)."""
    folded = fold(text)
    return [check for check in CATALOG if check.matches(folded)]


def has_sheet(offer):
    """La oferta tiene su hoja de compliance (T-189, REQ-073): rige para todos sus requisitos
    externos."""
    return Document.objects.filter(offer=offer, kind=DocumentKind.COMPLIANCE).exists()


def sheet_documents(offer_text):
    """Las hojas de compliance vigentes de la oferta (`DocumentText`), sin las copias de otro documento,
    con lectura o sin ella (T-507)."""
    return [entry for entry in offer_text.documents
            if entry.document.kind == DocumentKind.COMPLIANCE and entry.copy_of is None]


def sheet_pieces(offer_text, pair):
    """T-507 (REQ-258, REQ-259; ADR-0111): las piezas de las hojas de compliance vigentes de la oferta
    con las que se lee el punto, o `None` si el punto sigue su camino de siempre: el texto del pliego no
    casa con el catálogo (`_found`) o la oferta no tiene ninguna hoja con lectura. Decide el texto del
    pliego y los documentos de la oferta, nunca lo que escribe el modelo (ADR-0095)."""
    if not _found(pair):
        return None
    read = {entry.document.pk for entry in sheet_documents(offer_text) if entry.reading is not None}
    pieces = [piece for piece in offer_text.pieces if piece.doc.document.pk in read]
    return pieces or None


def remedied(offer, requirement):
    """La Comisión ya subió la hoja para este par: la hoja de compliance de la oferta o una
    decisión `subsanar` sobre un resultado `externo` del par (`remedy.py`)."""
    return has_sheet(offer) or Decision.objects.filter(
        action=Action.SUBSANAR, result__offer=offer, result__requirement=requirement,
        result__doubt=Doubt.EXTERNO).exists()


def _found(pair):
    """Las consultas del catálogo que nombra el texto vigente del pliego. T-175: se mira el título
    del tramo además del texto de la cita."""
    return match(getattr(pair.text, "context", None) or pair.text.text)


def note(pair):
    """REQ-237: la marca del modelo («se verifica afuera») cuando el catálogo no conoce el
    requisito: una nota, nunca una regla. Devuelve `{}` si no corresponde."""
    if getattr(pair, "external_flagged", False) and not _found(pair):
        return {"externo_nota": {"marcado_por_el_modelo": True}}
    return {}


def rule(pair, ctx):
    """La regla 4 de `rules.py` (REQ-237): el requisito es externo solo si el texto del pliego
    nombra una consulta del catálogo, y entonces rige igual para todas las ofertas. Devuelve el
    resultado nuevo del par (`Combined`) o `None` si no es externo o ya se subió la hoja."""
    combined = pair.combined
    found = _found(pair)
    if not found:
        return None
    if remedied(ctx.offer, pair.requirement):
        return _sheet_gap(pair, ctx, found)
    what = f" ({'; '.join(c.label for c in found)})"
    facts = {**combined.facts, "regla": RULE_CATALOG,
             "externo": {"tipos": [c.key for c in found],
                         "consultas": [c.label for c in found]}}
    return replace(combined, outcome=combine.OUT_NO_DETERMINADO, doubt=combine.EXTERNAL,
                   question="", explanation=EXPLANATION.format(what=what), facts=facts)


def _sheet_says_nothing(pair):
    """T-509 (H-1): la lectura concluyó que la hoja no trata el chequeo: todas las condiciones leídas
    tienen el resultado cerrado «no_consta» del modelo y ninguna apuntó a una cita que no se ubicó.
    Una condición con cita sin ubicar (o con otro resultado) es un dato que la hoja sí trata."""
    records = [r for group in (getattr(pair, "conditions", None) or {}).values() for r in group]
    return all(r.get("resultado_modelo") == "no_consta" and not r.get("cita_no_ubicada")
               for r in records)


def _sheet_gap(pair, ctx, found):
    """La hoja ya está: el requisito se evalúa por lectura. Si la lectura no encontró nada sobre
    el chequeo (el modelo dijo "no consta" y quedó «no se encontró el documento»), la hoja no lo
    trata: «no determinado», no «no se encontró el documento». Lo mismo (T-507, REQ-260) en un punto
    leído de la hoja (`pair.sheet_read`) que quedó «no determinado» con `sin_dato`: ninguna condición
    tiene su línea. No toca «Cumple», «No cumple», la contradicción, la lectura incompleta, `sin_cita` ni
    `sin_corroborar`. Si no, `None` (sigue el flujo)."""
    combined = pair.combined
    without_line = (getattr(pair, "sheet_read", False)
                    and combined.outcome == combine.OUT_NO_DETERMINADO
                    and combined.doubt == combine.NO_DATA
                    and _sheet_says_nothing(pair))
    if not has_sheet(ctx.offer) or not (combined.outcome == combine.OUT_SIN_DOCUMENTO
                                         or without_line):
        return None
    what = f" ({'; '.join(c.label for c in found)})" if found else ""
    facts = {**combined.facts, "regla": RULE_SHEET_GAP,
             "externo": {"tipos": [c.key for c in found],
                         "consultas": [c.label for c in found]}}
    return replace(combined, outcome=combine.OUT_NO_DETERMINADO, doubt=combine.DOUBT,
                   question="", explanation=SHEET_GAP.format(what=what), facts=facts)
