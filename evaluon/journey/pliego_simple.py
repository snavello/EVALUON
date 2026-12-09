"""«Pliego y matriz» en la vista simple del evaluador (feature 031, T-443; REQ-229, REQ-231, REQ-232).

Lo que dibuja `templates/journey/_pliego_simple.html`, armado desde `journey/cuenta.py` (la única
cuenta). Abre con (1) «Qué hay cargado» (los documentos del pliego), (2) «Requisitos» (el total de la
matriz vigente, cuántos se evalúan contra las ofertas y cuántos no, el desglose por tipo sobre el total,
la versión y si está validada) y (3) los accesos directos. Los detalles de siempre (documentos y matriz,
con todas sus acciones) siguen en la pantalla, dentro de un `<details>`, y lo operativo va en «Más
detalle» (REQ-232). Cada número es un enlace al listado que lo explica (REQ-231). Solo lee: nada de lo
que hay acá decide algo (P3).

`frase_documentos` es la única frase que dice qué documentos del pliego hay: la usan esta pantalla, el
resumen de la portada y el paso 1 del proceso, para que digan lo mismo.
"""

from dataclasses import dataclass

from django.urls import reverse

from evaluon.journey import cuenta as cuentas
from evaluon.journey.resumen_evaluador import Dato
from evaluon.tenders.models import DocumentKind, RequirementClass

DETALLE_DOCUMENTOS = "d-s2-documentos"
DETALLE_MATRIZ = "d-s2-matriz"
# Los detalles que tienen su acceso directo; el resto va en «Más detalle».
PROPIOS = (DETALLE_DOCUMENTOS, DETALLE_MATRIZ)
TIPOS = ((RequirementClass.FORMAL, "Formales"), (RequirementClass.ECONOMICO, "Económicos"),
         (RequirementClass.TECNICO, "Técnicos"))


def _plural(n, uno, varios):
    return f"{n} {uno if n == 1 else varios}"


def frase_faltan(listados, faltan):
    """Lo que lista el Portal y todavía no está cargado, o vacío si no falta nada."""
    return f"el Portal lista {listados}: faltan {faltan}" if faltan else ""


def frase_normativa(n, faltan=0):
    """Lo que lista el Portal del pliego general y su disposición aprobatoria: no son del caso y ya están
    en la normativa del sistema (T-460). Con `faltan`, sigue a lo que falta de verdad."""
    if not n:
        return ""
    cuales = ("el pliego general y su disposición" if n == 2
              else "el pliego general o su disposición" if n == 1 else "documentos del pliego general")
    if faltan:
        return f"{cuales} {'ya está' if n == 1 else 'ya están'} en la normativa del sistema"
    return (f"el Portal lista {n} más, {cuales}, {'que ya está' if n == 1 else 'que ya están'} en la "
            "normativa del sistema")


def frase_documentos(d):
    """«Pliego, 1 anexo, 2 circulares; el Portal lista 3: faltan 2» (lo último solo si falta algo). Sin
    pliego cargado dice «Sin pliego cargado». Si el Portal lista además el pliego general y su disposición,
    que ya están en la normativa, lo dice (T-460)."""
    if d.pliego:
        base = ", ".join(("Pliego", _plural(d.anexos, "anexo", "anexos"),
                          _plural(d.circulares, "circular", "circulares")))
    else:
        base = "Sin pliego cargado"
    return base + frase_extra(d)


def frase_extra(d):
    """Lo que sigue a la cuenta de documentos: lo que falta y lo que está en la normativa."""
    faltan = frase_faltan(d.listados, d.faltan)
    normativa = frase_normativa(d.normativa, d.faltan)
    return "".join(f"; {parte}" for parte in (faltan, normativa) if parte)


@dataclass(frozen=True)
class Requisitos:
    hay_matriz: bool
    total: Dato
    se_evaluan: Dato
    no_se_evaluan: Dato
    tipos: tuple  # Dato de cada tipo, sobre el total de la matriz
    tipos_titulo: str
    version: str  # «Versión 2»
    estado: str  # «Validada el 12/12/2026 por …» o «En revisión»
    vacio: str  # lo que se dice sin matriz

    @property
    def principales(self):
        return (self.total, self.se_evaluan, self.no_se_evaluan)


@dataclass(frozen=True)
class Acceso:
    nombre: str
    url: str


@dataclass(frozen=True)
class Pliego:
    documentos: Dato
    faltan: bool
    faltan_url: str
    tomar_url: str
    puede_cargar: bool
    requisitos: Requisitos
    accesos: tuple


def _dia(momento):
    from django.utils import timezone
    return f"{timezone.localtime(momento):%d/%m/%Y}"


def _requisitos(procedure, cuenta, url):
    from evaluon.journey.temas import s2_documentos, s2_matriz
    from evaluon.tenders.models import VersionStatus
    r = cuenta.requisitos
    if r.version is None:
        vacio = ("Todavía no hay una matriz de requisitos: falta el pliego" if
                 not s2_documentos.documents_of(procedure)
                 else "Todavía no hay una matriz de requisitos: se pide la propuesta desde la matriz")
        cero = Dato(0, "requisitos", "", url(DETALLE_MATRIZ))
        return Requisitos(False, cero, cero, cero, (), "", "", "", vacio)
    base = reverse("expedientes:pliego", args=[procedure.pk])

    def matriz(query):
        return f"{base}?{query}#s2-matriz"

    sin = r.no_se_evaluan
    total = Dato(r.total, "requisito en la matriz" if r.total == 1 else "requisitos en la matriz",
                 "Todos los de la versión vigente", url(DETALLE_MATRIZ))
    evalua = Dato(r.se_evaluan, "se evalúa contra las ofertas" if r.se_evaluan == 1
                  else "se evalúan contra las ofertas", "Los que se leen en cada oferta",
                  matriz("clase=evalua"))
    no_evalua = Dato(sin, "no se evalúa contra las ofertas" if sin == 1
                     else "no se evalúan contra las ofertas",
                     ("Es posterior a la adjudicación o de la Administración" if sin == 1
                      else "Son posteriores a la adjudicación o de la Administración") if sin
                     else "Todos se evalúan", matriz("clase=no_evalua") if sin else "")
    tipos = tuple(Dato(r.por_tipo_total.get(RequirementClass(c).label, 0), nombre, "",
                       matriz(f"tipo={c.value}")) for c, nombre in TIPOS)
    version = r.version
    if r.validada:
        quien = getattr(version.validated_by, "username", "") if version.validated_by_id else ""
        estado = "Validada" + (f" el {_dia(version.validated_at)}" if version.validated_at else "")
        estado += f" por {quien}" if quien else ""
    else:
        estado = "En revisión: todavía no está validada"
    ultima = s2_matriz.latest_version(procedure)
    if ultima is not None and ultima.number != version.number:
        estado += (f" · Hay una versión {ultima.number} "
                   f"{'en revisión' if ultima.status == VersionStatus.DRAFT else 'más nueva'}: "
                   "todavía no se usa para evaluar")
    return Requisitos(True, total, evalua, no_evalua, tipos,
                      f"Por tipo, sobre los {r.total} de la matriz", f"Versión {version.number}",
                      estado, "")


def build(user, procedure, cuenta, contexto_matriz=None):
    """El `Pliego` que dibuja la plantilla. `contexto_matriz` es el contexto del tema de la matriz (para
    saber qué acciones puede hacer el usuario)."""
    from evaluon.journey.temas import s2_documentos

    pliego_url = reverse("expedientes:pliego", args=[procedure.pk])
    ofertas_url = reverse("expedientes:ofertas", args=[procedure.pk])

    def url(detalle):
        return f"{pliego_url}#{detalle}"

    d = cuenta.docs_pliego
    puede_cargar = s2_documentos.can_load(user)
    documentos = Dato(d.total, "documento del pliego" if d.total == 1 else "documentos del pliego",
                      frase_documentos(d), url(DETALLE_DOCUMENTOS))
    requisitos = _requisitos(procedure, cuenta, url)
    matriz = contexto_matriz or {}
    accesos = []
    original = next((x for x in s2_documentos.documents_of(procedure)
                     if x.kind == DocumentKind.PLIEGO), None)
    if original is not None:
        accesos.append(Acceso("Ver el pliego", reverse("tenders:document_original",
                                                       args=[original.pk])))
    accesos.append(Acceso("Ver la matriz", url(DETALLE_MATRIZ)))
    accesos.append(Acceso("Documentos", url(DETALLE_DOCUMENTOS)))
    if puede_cargar:
        accesos.append(Acceso("Subir archivo", f"{pliego_url}#s2-subir"))
    accesos.append(Acceso("Tomar del Portal", s2_documentos.portal_url(procedure)))
    if puede_cargar:
        accesos.append(Acceso("Subir una circular", f"{ofertas_url}#s3-subir"))
    if matriz.get("version") is None:
        if matriz.get("can_propose"):
            accesos.append(Acceso("Pedir la propuesta de la matriz", f"{pliego_url}#proponer"))
    else:
        if matriz.get("is_draft") and matriz.get("can_review"):
            accesos.append(Acceso("Validar la matriz", f"{pliego_url}#validar"))
        elif matriz.get("can_open_new") and matriz.get("is_evaluator"):
            accesos.append(Acceso("Abrir una versión nueva", f"{pliego_url}#nueva-version"))
        accesos.append(Acceso("Versiones de la matriz", f"{pliego_url}#s2-versiones"))
    accesos.append(Acceso("Cuadro de cumplimiento", reverse("expedientes:cuadro",
                                                            args=[procedure.pk])))
    accesos.append(Acceso("Más detalle", "#mas-detalle"))
    return Pliego(documentos=documentos, faltan=bool(d.faltan), faltan_url=url(DETALLE_DOCUMENTOS),
                  tomar_url=s2_documentos.portal_url(procedure), puede_cargar=puede_cargar,
                  requisitos=requisitos, accesos=tuple(accesos))


def context(request, overview, context, contexts):
    """Lo que la pestaña agrega al contexto de la sección: el `Pliego` y los detalles de siempre, unos
    con su acceso y el resto en «Más detalle»."""
    from evaluon.journey import cuenta
    procedure = overview.procedure
    abre = context.get("abre") or ""
    return {
        "pliego": build(request.user, procedure, cuenta.of_procedure(request.user, procedure),
                        contexts.get("s2_matriz")),
        "details": [d for d in context["details"] if d["id"] in PROPIOS],
        "mas_detalle": [d for d in context["details"] if d["id"] not in PROPIOS],
        "abre_mas": bool(abre) and abre not in PROPIOS,
    }
