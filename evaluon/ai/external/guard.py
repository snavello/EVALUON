"""Puerta de filtrado de lo reservado: el único lugar que arma un pedido externo (T-290; REQ-121;
ADR-0067; plan 016, "Un solo punto de filtrado de lo reservado"; constitución 1.6, P4 y P9).

Es el único módulo que llama a `ExternalPayload.from_guard`; el cliente rechaza todo lo que no sea
un pedido salido de acá (y uno copiado, rehecho o cambiado después: O-289-4, `payload.py`).

**Cada pieza de texto entra con el documento del que sale** (`Piece`), armada con estas funciones
y nunca como texto suelto:

- `instruction(texto)`: lo que escribe el código (la instrucción, los rótulos, el armado).
- `tender_document(documento, texto)`: texto de un documento del pliego (`tenders.Document`).
- `offer_document(documento, texto)`: texto de un documento de la oferta (`offers.Document`).
- `requirement(requisito, texto)`: el texto de un requisito de la matriz (`tenders.Requirement`).
- `portal(texto)`: un dato publicado en el Portal de Compras.
- `commission_answer(texto)` y `technical_report(texto)`: existen para que la etapa las declare;
  **nunca salen**.

Reglas (ADR-0067), todas en `build`; si alguna falla, el pedido entero no sale:

1. **Lista permitida por tipo**, con el tipo que dice la base (no el que diga quien llama): del
   pliego, `pliego`, `anexo`, `especificaciones`, las dos circulares y `respuesta_consulta`; de la
   oferta, `economica`, `tecnica`, `garantia`, `anexo_tecnico`, `otro` y sin clasificar. Todo otro
   tipo, también uno que se agregue mañana (y el `dictamen`), queda bloqueado. `compliance` nunca.
   Un documento tiene que ser del procedimiento del pedido y, si es de una oferta, de la oferta del
   pedido.
   **Ampliación (H-290-3, decisión del Coordinador del 2026-10-16, P4 y falla cerrada; el ADR-0067
   lo enmienda el Coordinador):** un documento de la oferta con la sugerencia `compliance` en el
   informe de alguna de sus lecturas (`report["suggestion"]["kind"] == "compliance"`, la que pone
   `offers/suggestions.py` a un informe de consultas, T-259) se trata como reservado aunque nadie
   la haya confirmado y su tipo sea otro: no sale (motivo `documento_compliance_sugerido`) y una
   celda que lo tenga en su grupo o su cita no sale.
2. **Exclusiones por contenido**: las respuestas de la Comisión, el informe técnico del área (como
   pieza o como documento de ese tipo), y en un pedido sobre una oferta, los requisitos que
   dependen de consultas externas (por el catálogo de `assessment/externals.py`, por la marca del
   modelo que trae la celda o por una marca ya guardada en un resultado del par), y toda celda cuyo
   grupo de lectura o cuya cita salga de un documento `compliance` (o con la sugerencia).
3. (Retirada el 2026-12-08, por decisión del responsable, ADR-0097: la comparación por huellas.
   Comparaba el pedido armado con los párrafos de las hojas `compliance` en secuencias de 8
   palabras y bloqueaba el pedido entero por una coincidencia. Bloqueaba por texto público que la
   hoja repite, como la razón social, el CUIT, la tabla de renglones del Portal y los rótulos de
   los formularios, y la hoja no trae datos trascendentes que no estén en otro lado. La hoja
   misma sigue sin salir por la regla 1 y la 2.)
4. **Al bloquear**: el pedido no sale, queda en el registro como `bloqueado` **sin texto**, con el
   motivo y lo que se comprobó (`ledger.record_blocked`), y `build` devuelve `Blocked` con la
   anomalía `externo_bloqueado` para que la etapa siga por el camino local, sin bajar la celda.

5. **Autorización del evaluador** (T-425; ADR-0100; T-480, ADR-0107 y ADR-0108; `puerta-v3`),
   **para las etapas `relectura` y `verificador`** (las demás no la miran): el pedido sale
   únicamente con una autorización (`second_pass.Authorization`, que se vuelve a leer de la base)
   **de la misma etapa** (`Authorization.stage`; una de la relectura no sirve para el verificador ni
   al revés), del mismo procedimiento y de la misma oferta, cuya lista incluya el punto de la celda;
   cada pieza de documento de la oferta tiene que estar entre los archivos que salen de esa oferta
   (y no entre los que quitó el evaluador), con la huella del archivo de la lista, vigente, y con la
   última clase de su lectura vigente en `otro` (sin clasificar, `dudoso` y las clases reservadas no
   salen); y la autorización no puede haber servido ya para ese punto. **Solo para el verificador**,
   además: la lista dice `"etapa": "verificador"`, el punto no figura entre los no enviados y cada
   documento del pedido es uno de los `documentos` de ESE punto (uno autorizado para otro punto no
   sale con este). Todo se decide con datos de la base, nunca con texto libre. Falla cerrada: ante
   cualquier duda (también una lista mal formada) el pedido se bloquea. Motivos: `sin_autorizacion`,
   `autorizacion_de_otra_etapa`, `autorizacion_de_otro_procedimiento`, `autorizacion_de_otra_oferta`,
   `punto_no_autorizado`, `documento_no_autorizado`, `clase_no_permitida` (con la clase),
   `documento_cambiado`, `autorizacion_usada`.
   Una autorización sirve una vez **por punto** (autorización, oferta y requisito), no por el
   `custom_id`; el libro lo vuelve a comprobar al mandar (`ledger._claim`), y por eso las dos etapas
   son solo de modo directo (`ledger.DIRECT_ONLY_STAGES`). Una etapa con `relectura` o `verificador`
   en el nombre pero de otro grupo (`matriz_relectura`, `matriz_verificador`) es `etapa_no_permitida`.
   La regla se suma a las demás: la hoja de compliance, el informe técnico y lo sugerido siguen
   bloqueados por las reglas 1 y 2 aunque figuren en la lista.

Lo admitido (`Admitted`) se manda con `ledger.send([...])`, que registra cada pedido.

Lo que la puerta guarda en el registro (`filtro`) son tipos, identificadores, motivos y cuentas:
nunca texto del reservado.
"""

from dataclasses import dataclass

from django.conf import settings

from evaluon.ai.external import ledger
from evaluon.ai.external.payload import ExternalPayload, stage_group
from evaluon.offers.models import Document as OfferDocument
from evaluon.offers.models import Reading as OfferReading
from evaluon.tenders.models import Document as TenderDocument
from evaluon.tenders.models import Requirement

VERSION = "puerta-v3"
ANOMALY = "externo_bloqueado"

# Orígenes de una pieza de texto.
INSTRUCTION = "instruccion"
TENDER = "pliego"
OFFER = "oferta"
REQUIREMENT = "requisito"
PORTAL = "portal"
COMMISSION_ANSWER = "respuesta_comision"
TECHNICAL_REPORT = "informe_tecnico"

ALLOWED_SOURCES = frozenset({INSTRUCTION, TENDER, OFFER, REQUIREMENT, PORTAL})

# Lista permitida por tipo (regla 1). Escrita a mano y no derivada de los `DocumentKind`: un tipo
# nuevo de los modelos queda afuera hasta que alguien lo agregue acá, con su prueba.
TENDER_KINDS_ALLOWED = frozenset({
    "pliego", "anexo", "especificaciones", "circular_modificatoria", "circular_aclaratoria",
    "respuesta_consulta"})
OFFER_KINDS_ALLOWED = frozenset({"economica", "tecnica", "garantia", "anexo_tecnico", "otro", ""})
COMPLIANCE = "compliance"
# La regla 5 (autorización del evaluador) vale solo para esta etapa (ADR-0100) y solo deja salir
# documentos de esta clase (ADR-0101).
AUTHORIZED_STAGE = ledger.RELECTURA
# T-480 (ADR-0107, ADR-0108): la segunda lectura de los «Cumple» (`verificador`) pasa por la misma
# regla 5, con la autorización de su propia etapa.
VERIFIER_STAGE = ledger.VERIFICADOR
AUTHORIZED_STAGES = frozenset({AUTHORIZED_STAGE, VERIFIER_STAGE})
ALLOWED_CLASS = "otro"

# Motivos de bloqueo (los guarda el registro y los recibe la etapa).
R_SOURCE = "origen_no_permitido"
R_COMMISSION = "respuesta_comision"
R_TECHNICAL = "informe_tecnico"
R_COMPLIANCE = "documento_compliance"
R_KIND = "tipo_no_permitido"
R_MISSING = "documento_inexistente"
R_OTHER_PROCEDURE = "documento_de_otro_procedimiento"
R_OTHER_OFFER = "documento_de_otra_oferta"
R_REQUIREMENT_MISSING = "requisito_inexistente"
R_REQUIREMENT_OTHER = "requisito_de_otro_procedimiento"
R_CATALOG = "requisito_externo_catalogo"
R_MODEL = "requisito_externo_modelo"
R_CELL = "celda_con_compliance"
R_SUGGESTED = "documento_compliance_sugerido"
# Regla 5 (autorización del evaluador).
R_NO_AUTHORIZATION = "sin_autorizacion"
R_AUTH_OTHER_PROCEDURE = "autorizacion_de_otro_procedimiento"
R_AUTH_OTHER_OFFER = "autorizacion_de_otra_oferta"
R_POINT = "punto_no_autorizado"
R_DOCUMENT_NOT_AUTHORIZED = "documento_no_autorizado"
R_CLASS = "clase_no_permitida"
R_DOCUMENT_CHANGED = "documento_cambiado"
R_AUTH_USED = "autorizacion_usada"
R_STAGE = "etapa_no_permitida"
R_AUTH_OTHER_STAGE = "autorizacion_de_otra_etapa"

EXCLUSIONS = (R_COMMISSION, R_TECHNICAL, R_CATALOG, R_MODEL, R_CELL)


# --- Piezas -----------------------------------------------------------------------------------


@dataclass(frozen=True)
class Piece:
    """Una pieza de texto del pedido con su origen: `source` (ver arriba), el documento del que
    sale (`document_id`) y, si es un requisito o una respuesta, su identificador (`ref`)."""

    text: str
    source: str
    document_id: int | None = None
    ref: int | str | None = None

    def __post_init__(self):
        if not isinstance(self.text, str):
            raise TypeError("Una pieza del pedido externo es un texto.")


def _pk(value):
    if value is None:
        return None
    value = getattr(value, "pk", value)
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise TypeError(f"Identificador inválido: {value!r}.")
    return int(value)


def instruction(text):
    """Texto que escribe el código: la instrucción, los rótulos y el armado del pedido."""
    return Piece(text, INSTRUCTION)


def tender_document(document, text):
    """Texto de un documento del pliego (`tenders.Document` o su id)."""
    return Piece(text, TENDER, document_id=_pk(document))


def offer_document(document, text):
    """Texto de un documento de la oferta (`offers.Document` o su id)."""
    return Piece(text, OFFER, document_id=_pk(document))


def requirement(requirement_or_id, text):
    """El texto de un requisito de la matriz (`tenders.Requirement` o su id)."""
    return Piece(text, REQUIREMENT, ref=_pk(requirement_or_id))


def portal(text, *, ref=None):
    """Un dato publicado en el Portal de Compras (público, ADR-0065)."""
    return Piece(text, PORTAL, ref=ref)


def commission_answer(text, *, ref=None):
    """Una respuesta de la Comisión: nunca sale (puede transcribir una consulta reservada)."""
    return Piece(text, COMMISSION_ANSWER, ref=ref)


def technical_report(text, *, document=None):
    """El informe técnico del área: nunca sale (el ADR-0065 no lo clasifica)."""
    return Piece(text, TECHNICAL_REPORT, document_id=_pk(document))


@dataclass(frozen=True)
class Cell:
    """La celda (oferta y requisito) de la que trata un pedido de la evaluación: el requisito, si
    el modelo local lo marcó `externo`, y los documentos de la oferta de su grupo de lectura y de
    su cita."""

    requirement: object
    external_flagged: bool = False
    group_documents: tuple = ()
    cited_documents: tuple = ()


# --- Resultado de la puerta -------------------------------------------------------------------


@dataclass(frozen=True)
class Admitted:
    """Un pedido que puede salir: el `ExternalPayload` y lo que comprobó la puerta (`filter`)."""

    payload: ExternalPayload
    filter: dict
    blocked = False

    @property
    def custom_id(self):
        return self.payload.custom_id


@dataclass(frozen=True)
class Blocked:
    """Un pedido que no sale. `reason` es el primer motivo, `reasons` todos; `event_id` es el
    hecho `bloqueado` del registro; `anomaly` (`externo_bloqueado`) es lo que la etapa registra
    al seguir por el camino local."""

    custom_id: str
    stage: str
    reason: str
    reasons: tuple
    filter: dict
    event_id: int
    anomaly: str = ANOMALY
    blocked = True


# --- Lo sugerido como reservado ---------------------------------------------------------------


def suggested_compliance(procedure_id):
    """Los documentos de las ofertas del procedimiento con la sugerencia `compliance` en el informe
    de alguna de sus lecturas (H-290-3): reservados aunque nadie la haya confirmado."""
    return set(OfferReading.objects.filter(
        document__offer__procedure_id=procedure_id,
        report__suggestion__kind=COMPLIANCE).values_list("document_id", flat=True))


# --- Comprobaciones ---------------------------------------------------------------------------


def _external_requirement(requirement_id, offer_id, flagged):
    """Los motivos por los que el requisito depende de una consulta externa (P9)."""
    from evaluon.assessment import externals, grounds
    from evaluon.assessment.models import Doubt, Result

    found = []
    requirement = Requirement.objects.filter(pk=requirement_id).first()
    if requirement is not None:
        checks = externals.match(grounds.requirement_text(requirement).context)
        if checks:
            found.append({"motivo": R_CATALOG, "requisito": requirement_id,
                          "consultas": [check.key for check in checks]})
    marked = Result.objects.filter(offer_id=offer_id, requirement_id=requirement_id).filter(
        doubt=Doubt.EXTERNO).exists() or Result.objects.filter(
        offer_id=offer_id, requirement_id=requirement_id, facts__has_key="externo").exists()
    if flagged or marked:
        found.append({"motivo": R_MODEL, "requisito": requirement_id,
                      "marca": "celda" if flagged else "resultado_guardado"})
    return found


def _int(value):
    """El entero de un id guardado en la lista de una autorización, o `None` si no lo es."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.isascii() and value.isdigit():
        try:
            return int(value)
        except ValueError:  # más de 4.300 dígitos
            return None
    return None


def _ids(entries, key):
    """Los ids que traen las entradas de una lista (las que no son un dict o no lo traen, no
    cuentan: ante una lista mal formada, falla cerrada)."""
    if not isinstance(entries, list):
        return set()
    return {found for entry in entries if isinstance(entry, dict)
            for found in (_int(entry.get(key)),) if found is not None}


def _current_class(document_id):
    """La clase vigente del documento, o `None`: la de `classify.classes_of` (T-427; H-426-2), que es
    la última fila de su lectura vigente y de las instrucciones vigentes (versión y huella). Una clase
    de una instrucción vieja o de una lectura anterior no vale. Es un solo criterio, el estricto, para
    la lista del evaluador y para la puerta."""
    from evaluon.second_pass import classify

    row = classify.classes_of([document_id])[document_id]
    return None if row is None else row.kind


class _Check:
    """Las comprobaciones de un pedido: junta todos los motivos y lo que se miró."""

    def __init__(self, procedure_id, offer_id):
        self.procedure_id = procedure_id
        self.offer_id = offer_id
        self.reasons = []
        self.documents = {}
        self.sources = {}
        # Las exclusiones por pieza se comprueban siempre; las del requisito y la celda, cuando
        # el pedido es sobre una oferta o una celda.
        self.exclusions = {R_COMMISSION, R_TECHNICAL}
        self.suggested = suggested_compliance(procedure_id)
        self.authorization_id = None
        self.authorization_checked = False

    def fail(self, reason, **data):
        entry = {"motivo": reason, **data}
        if entry not in self.reasons:
            self.reasons.append(entry)

    def pieces(self, pieces):
        tender_ids = {p.document_id for p in pieces if p.source == TENDER}
        offer_ids = {p.document_id for p in pieces if p.source == OFFER}
        tenders = {row["pk"]: row for row in TenderDocument.objects.filter(
            pk__in=tender_ids).values("pk", "kind", "procedure_id")}
        offers = {row["pk"]: row for row in OfferDocument.objects.filter(
            pk__in=offer_ids).values("pk", "kind", "offer_id", "offer__procedure_id")}
        requirement_ids = {p.ref for p in pieces if p.source == REQUIREMENT}
        requirements = dict(Requirement.objects.filter(pk__in=requirement_ids)
                            .values_list("pk", "version__procedure_id"))
        for piece in pieces:
            self.sources[piece.source] = self.sources.get(piece.source, 0) + 1
            if piece.source == COMMISSION_ANSWER:
                self.fail(R_COMMISSION, origen=piece.source, ref=piece.ref)
            elif piece.source == TECHNICAL_REPORT:
                self.fail(R_TECHNICAL, origen=piece.source, documento=piece.document_id)
            elif piece.source not in ALLOWED_SOURCES:
                self.fail(R_SOURCE, origen=piece.source)
            elif piece.source == TENDER:
                self._tender(piece, tenders.get(piece.document_id))
            elif piece.source == OFFER:
                self._offer(piece, offers.get(piece.document_id))
            elif piece.source == REQUIREMENT:
                self._requirement(piece.ref, requirements.get(piece.ref))

    def _note(self, source, document_id, kind):
        self.documents[(source, document_id)] = {"origen": source, "documento": document_id,
                                                 "tipo": kind}

    def _tender(self, piece, row):
        if row is None:
            self.fail(R_MISSING, origen=TENDER, documento=piece.document_id)
            return
        self._note(TENDER, row["pk"], row["kind"])
        if row["procedure_id"] != self.procedure_id:
            self.fail(R_OTHER_PROCEDURE, origen=TENDER, documento=row["pk"])
        if row["kind"] not in TENDER_KINDS_ALLOWED:
            reason = R_COMPLIANCE if row["kind"] == COMPLIANCE else R_KIND
            self.fail(reason, origen=TENDER, documento=row["pk"], tipo=row["kind"])

    def _offer(self, piece, row):
        if row is None:
            self.fail(R_MISSING, origen=OFFER, documento=piece.document_id)
            return
        kind = row["kind"] or ""
        self._note(OFFER, row["pk"], kind)
        if row["offer__procedure_id"] != self.procedure_id:
            self.fail(R_OTHER_PROCEDURE, origen=OFFER, documento=row["pk"])
        if self.offer_id is None or row["offer_id"] != self.offer_id:
            self.fail(R_OTHER_OFFER, origen=OFFER, documento=row["pk"])
        if row["pk"] in self.suggested and kind != COMPLIANCE:
            self.fail(R_SUGGESTED, origen=OFFER, documento=row["pk"], tipo=kind)
        if kind not in OFFER_KINDS_ALLOWED:
            if kind == COMPLIANCE:
                reason = R_COMPLIANCE
            elif kind == TECHNICAL_REPORT:
                reason = R_TECHNICAL
            else:
                reason = R_KIND
            self.fail(reason, origen=OFFER, documento=row["pk"], tipo=kind)

    def _requirement(self, requirement_id, procedure_id):
        if procedure_id is None:
            self.fail(R_REQUIREMENT_MISSING, requisito=requirement_id)
        elif procedure_id != self.procedure_id:
            self.fail(R_REQUIREMENT_OTHER, requisito=requirement_id)
        elif self.offer_id is not None:
            self.external(requirement_id, flagged=False)

    def external(self, requirement_id, *, flagged):
        self.exclusions.update((R_CATALOG, R_MODEL))
        for entry in _external_requirement(requirement_id, self.offer_id, flagged):
            self.fail(entry.pop("motivo"), **entry)

    def cell(self, cell):
        self.exclusions.add(R_CELL)
        requirement_id = _pk(cell.requirement)
        self._requirement_of_cell(requirement_id)
        self.external(requirement_id, flagged=bool(cell.external_flagged))
        ids = {_pk(d) for d in (*cell.group_documents, *cell.cited_documents)}
        rows = {row["pk"]: row for row in OfferDocument.objects.filter(pk__in=ids).values(
            "pk", "kind", "offer_id")}
        for document_id in sorted(ids):
            row = rows.get(document_id)
            if row is None:
                self.fail(R_MISSING, origen="celda", documento=document_id)
            elif row["kind"] == COMPLIANCE or document_id in self.suggested:
                self.fail(R_CELL, documento=document_id)
            elif row["offer_id"] != self.offer_id:
                self.fail(R_OTHER_OFFER, origen="celda", documento=document_id)

    def _requirement_of_cell(self, requirement_id):
        procedure_id = Requirement.objects.filter(pk=requirement_id).values_list(
            "version__procedure_id", flat=True).first()
        if procedure_id is None:
            self.fail(R_REQUIREMENT_MISSING, requisito=requirement_id)
        elif procedure_id != self.procedure_id:
            self.fail(R_REQUIREMENT_OTHER, requisito=requirement_id)

    def authorization(self, pieces, authorization_id, requirement_id, group=AUTHORIZED_STAGE):
        """La regla 5 (T-425; ADR-0100; T-480, ADR-0108): todo se vuelve a leer de la base; la
        autorización que llega es solo un número. `group` es la etapa del pedido: la autorización
        tiene que ser de esa etapa (una de la relectura no sirve para el verificador ni al revés)."""
        from evaluon.offers.services import document_history
        from evaluon.second_pass.models import Authorization

        self.authorization_id = authorization_id
        self.authorization_checked = True
        row = (Authorization.objects.filter(pk=authorization_id).first()
               if isinstance(authorization_id, int) and 0 < authorization_id < 2 ** 63 else None)
        if row is None:
            self.fail(R_NO_AUTHORIZATION, autorizacion=authorization_id)
            return
        if row.stage != group:
            self.fail(R_AUTH_OTHER_STAGE, autorizacion=row.pk, etapa=group)
            return
        if row.procedure_id != self.procedure_id:
            self.fail(R_AUTH_OTHER_PROCEDURE, autorizacion=row.pk)
            return
        plan = row.plan if isinstance(row.plan, dict) else {}
        if group == VERIFIER_STAGE and plan.get("etapa") != VERIFIER_STAGE:
            # La lista de esta etapa dice de qué etapa es; sin eso, no vale (falla cerrada).
            self.fail(R_AUTH_OTHER_STAGE, autorizacion=row.pk, etapa=group)
            return
        offers = plan.get("ofertas")
        entry = next((e for e in (offers if isinstance(offers, list) else [])
                      if isinstance(e, dict) and self.offer_id is not None
                      and _int(e.get("oferta")) == self.offer_id), None)
        if entry is None:
            self.fail(R_AUTH_OTHER_OFFER, autorizacion=row.pk, oferta=self.offer_id)
            return
        if requirement_id is None or requirement_id not in _ids(entry.get("puntos"), "requisito"):
            self.fail(R_POINT, autorizacion=row.pk, requisito=requirement_id)
        # Solo el verificador: el punto no puede figurar además entre los no enviados.
        if group == VERIFIER_STAGE and requirement_id in _ids(
                entry.get("puntos_no_enviados"), "requisito"):
            self.fail(R_POINT, autorizacion=row.pk, requisito=requirement_id)
        # Solo el verificador: los documentos del pedido son los que cita ESE punto.
        point_documents = (self._point_documents(entry, requirement_id)
                           if group == VERIFIER_STAGE else None)
        if requirement_id is not None and ledger.authorization_used(
                row.pk, self.offer_id, requirement_id):
            self.fail(R_AUTH_USED, autorizacion=row.pk)
        salen = {}
        for item in entry.get("salen") if isinstance(entry.get("salen"), list) else []:
            if isinstance(item, dict) and _int(item.get("documento")) is not None:
                salen[_int(item["documento"])] = item
        quitados = entry.get("quitados")
        removed = {_int(value) for value in (quitados if isinstance(quitados, list) else [])}
        document_ids = sorted({p.document_id for p in pieces
                               if p.source == OFFER and p.document_id is not None})
        rows = {d.pk: d for d in OfferDocument.objects.filter(pk__in=document_ids)}
        for document_id in document_ids:
            item = salen.get(document_id)
            if item is None or document_id in removed or (
                    point_documents is not None and document_id not in point_documents):
                self.fail(R_DOCUMENT_NOT_AUTHORIZED, documento=document_id)
                continue
            document = rows.get(document_id)
            if document is None:
                continue  # `documento_inexistente`, de la regla 1
            sha = item.get("sha256_archivo")
            if (not isinstance(sha, str) or not sha or document.file_sha256 != sha
                    or document_history.state(document) != document_history.STATE_CURRENT):
                self.fail(R_DOCUMENT_CHANGED, documento=document_id)
            kind = _current_class(document_id)
            if kind != ALLOWED_CLASS:
                self.fail(R_CLASS, documento=document_id, clase=kind)

    @staticmethod
    def _point_documents(entry, requirement_id):
        """Los ids de `documentos` del punto del pedido (si el punto figura más de una vez, solo los
        que están en todas). Sin punto o con una lista mal formada, vacío: nada sale."""
        points = entry.get("puntos")
        found = None
        for point in points if isinstance(points, list) else []:
            if not isinstance(point, dict) or _int(point.get("requisito")) != requirement_id:
                continue
            listed = point.get("documentos")
            ids = {_int(value) for value in (listed if isinstance(listed, list) else [])} - {None}
            found = ids if found is None else found & ids
        return found or set()

    def record(self):
        record = {"version": VERSION, "documentos": list(self.documents.values()),
                  "piezas": dict(sorted(self.sources.items())),
                  "exclusiones": sorted(self.exclusions),
                  "documentos_sugeridos": sorted(self.suggested), "motivos": self.reasons}
        if self.authorization_checked:
            record["autorizacion"] = self.authorization_id
        return record


# --- Armado -----------------------------------------------------------------------------------


def _pieces(value, what):
    if isinstance(value, Piece):
        return [value]
    if isinstance(value, str):
        raise TypeError(f"{what}: cada texto entra con su origen (guard.instruction, "
                        "guard.offer_document...), nunca suelto.")
    pieces = list(value)
    for piece in pieces:
        if not isinstance(piece, Piece):
            raise TypeError(f"{what}: cada texto entra con su origen (guard.instruction, "
                            "guard.offer_document...), nunca suelto.")
    return pieces


def _messages(messages):
    out = []
    for message in messages:
        if isinstance(message, dict):
            role, content = message["role"], message["content"]
        else:
            role, content = message
        out.append((role, _pieces(content, "Un mensaje")))
    if not out:
        raise ValueError("Un pedido externo necesita al menos un mensaje.")
    return out


def build(*, stage, custom_id, procedure, system, messages, max_tokens, offer=None, cell=None,
          output_schema=None, model=None, effort=None, thinking=None, cache_system_ttl="1h",
          run_kind=None, run_id=None, instruction_name="", instruction_version="",
          instruction_sha256="", definitions_version="", definitions_sha256="",
          measurement=None, channel=None, user=None, authorization=None):
    """Arma un pedido externo pasando por todas las reglas. Devuelve `Admitted` (con el
    `ExternalPayload`) o `Blocked` (ya registrado como `bloqueado`, sin texto).

    `system`: una pieza o una lista de piezas; `messages`: lista de `(rol, piezas)` o de
    `{"role": ..., "content": piezas}`. Las piezas de cada parte se juntan tal cual, en orden.
    `procedure` (obligatorio), `offer` y `cell`: el procedimiento, la oferta y la celda del pedido
    (objetos o ids). `model`, `effort` y `thinking`, por omisión los de la etapa
    (`EXTERNAL_MODELS`, `EXTERNAL_EFFORT`, `EXTERNAL_THINKING`). `measurement`, `channel` y `user`
    van al registro del bloqueo. `authorization`: la autorización del evaluador (objeto o id);
    la regla 5 la mira para las etapas `relectura` y `verificador` y para las demás se ignora. Un dato mal
    formado (texto suelto, rol desconocido) es
    `TypeError` o `ValueError`: no es un bloqueo, es un error de quien llama.
    """
    procedure_id = _pk(procedure)
    if procedure_id is None:
        raise ValueError("Un pedido externo es siempre de un procedimiento.")
    offer_id = _pk(offer)
    if cell is not None and offer_id is None:
        raise ValueError("Una celda es de una oferta: falta `offer`.")
    group = stage_group(stage)
    model = model or settings.EXTERNAL_MODELS.get(group)
    effort = effort or settings.EXTERNAL_EFFORT.get(group)
    thinking = thinking or settings.EXTERNAL_THINKING.get(group, "off")
    requirement_id = _pk(cell.requirement) if cell is not None else None
    needs_authorization = group in AUTHORIZED_STAGES
    authorization_id = None
    if needs_authorization and authorization is not None:
        try:
            authorization_id = _pk(authorization)
        except (TypeError, ValueError):  # un tipo raro o un objeto sin guardar: bloquea (H-425-5)
            authorization_id = None

    system_pieces = _pieces(system, "El sistema")
    message_pieces = _messages(messages)
    every = system_pieces + [p for _, pieces in message_pieces for p in pieces]

    check = _Check(procedure_id, offer_id)
    if any(name in str(stage).lower() and group != name for name in AUTHORIZED_STAGES):
        # Un nombre que contiene `relectura` o `verificador` pero es de otro grupo esquivaría la
        # regla 5 (`stage_group` corta en el primer guion bajo): no sale (H-425-3; T-480).
        check.fail(R_STAGE, etapa=str(stage))
    check.pieces(every)
    if cell is not None:
        check.cell(cell)
    if needs_authorization:
        check.authorization(every, authorization_id, requirement_id, group)
    system_text = "".join(p.text for p in system_pieces)
    texts = [(role, "".join(p.text for p in pieces)) for role, pieces in message_pieces]
    filter_record = check.record()

    ids = {"procedure_id": procedure_id, "offer_id": offer_id, "requirement_id": requirement_id,
           "run_kind": run_kind, "run_id": run_id, "authorization_id": authorization_id,
           "instruction_name": instruction_name,
           "instruction_version": instruction_version, "instruction_sha256": instruction_sha256,
           "definitions_version": definitions_version,
           "definitions_sha256": definitions_sha256}
    if check.reasons:
        reasons = tuple(entry["motivo"] for entry in check.reasons)
        event = ledger.record_blocked(
            stage=stage, custom_id=custom_id, reason=reasons[0], reasons=reasons,
            filter=filter_record, procedure_id=procedure_id, offer_id=offer_id,
            requirement_id=requirement_id, run_kind=run_kind, run_id=run_id, model=model or "",
            parameters={"effort": effort, "thinking": thinking, "max_tokens": max_tokens},
            instruction={"nombre": instruction_name, "version": instruction_version,
                         "sha256": instruction_sha256},
            definitions=({"version": definitions_version, "sha256": definitions_sha256}
                         if definitions_version or definitions_sha256 else None),
            measurement=measurement, channel=channel, user=user,
            authorization_id=authorization_id)
        return Blocked(custom_id=custom_id, stage=stage, reason=reasons[0], reasons=reasons,
                       filter=filter_record, event_id=event.pk)

    payload = ExternalPayload.from_guard(
        stage=stage, model=model, max_tokens=max_tokens, system=system_text,
        messages=[{"role": role, "content": text} for role, text in texts],
        custom_id=custom_id, effort=effort, thinking=thinking, output_schema=output_schema,
        cache_system_ttl=cache_system_ttl, **ids)
    return Admitted(payload=payload, filter=filter_record)

