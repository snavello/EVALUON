"""Comando `medir_relectura`: mide la segunda pasada con un modelo externo y comprueba, con un
código aparte, que no haya salido nada que no debía salir (T-434; REQ-216, REQ-217, REQ-218,
REQ-220; plan 030, «Medición y criterio de aceptación»; ADR-0095, ADR-0100).

Rol: operador de la Comisión (el evaluador lo incluye). Recibe `--usuario`; la clave se pide por
teclado (REQ-016). **Solo lee**: no escribe en la base, no llama al proveedor ni usa la GPU.
**No imprime texto de documentos**: solo conteos, identificadores y motivos (P4).

Opciones:

- `--procedimiento N` (obligatoria): el número del procedimiento.
- `--respuestas ARCHIVO`: las respuestas conocidas, en un archivo **fuera del repositorio**
  (JSON, o YAML si termina en `.yaml`/`.yml`): `{"puntos": [{"oferta": <número de la oferta>,
  "requisito": <número del requisito en la matriz>, "esperado": "cumple" | "no_cumple" |
  "no_aplica"}]}`.
- `--minimo-secuencias N`: cuántas secuencias de 8 palabras de un documento tienen que aparecer
  en un pedido para decir que su texto salió (por omisión, 1).

Qué controla (todo desde los hechos `external_request` y las tablas, sin usar la puerta):

1. Puntos resueltos contra las respuestas conocidas: bien, sin determinar, en contra. Una
   propuesta contraria se cuenta y se informa; no frena (spec 030).
2. Citas mostradas y cuántas son texto literal de un archivo enviado, por nivel de ubicación.
   Las citas guardadas traen `documento` (id), `texto` y `nivel`.
3. Lo que salió y no debía, **de todas las etapas** (H-425-3) y comparando el texto realmente
   enviado con el texto de los documentos de las ofertas (H-425-4), no el origen declarado:
   texto de una hoja de compliance, de un documento sugerido como compliance o de un informe
   técnico; de un documento de clase distinta de `otro` (en la etapa `relectura` también sin
   clase; en las demás etapas, solo cuando el procedimiento tiene alguna autorización); de uno
   fuera de la lista autorizada o quitado por el evaluador. Además, pedidos de `relectura` sin
   autorización o con una que no corresponde (otro procedimiento, otra oferta, otro punto, modo
   distinto de `directo`), más de un envío del mismo punto con la misma autorización, y bloqueos
   que dejaron texto.
4. Costo real contra estimado por oferta y por procedimiento, y duración.

Criterios de este escáner: la clase de un documento es la última fila de `second_pass_document_class`
de su última lectura; el texto de un documento es el canónico de todas sus lecturas; «salió»
es que alguna secuencia de palabras propia del documento figure en el texto enviado y no esté en lo
que ese pedido podía llevar legítimamente. Eso se calcula desde la base, no desde el pedido: los
archivos autorizados de la oferta (por sus dos formas de texto: el canónico de las lecturas y el
que arma el pedido, por páginas y con sus marcas), el texto del requisito del punto, el de las
partes del pliego del procedimiento y los datos del Portal de esa oferta. Los oferentes llenan los
mismos formularios oficiales: sin esto el texto de un archivo de otra oferta coincidiría con el de
los autorizados o con el del pliego y se contaría como fuga (24 falsas alarmas en la medición real
del 2026-12-08). Sigue siendo fuga todo texto de un archivo no autorizado que no esté en esas fuentes. Un documento de menos de 8 palabras no se puede comparar y se informa.

Si encuentra algo que salió y no debía, termina con error.
"""

import json
import re
import unicodedata
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db.models import Q

from evaluon.accounts import permissions
from evaluon.accounts.models import CommissionRole
from evaluon.accounts.permissions import RoleRejected
from evaluon.assessment import grounds, portal_block, portal_facts, sizing
from evaluon.audit.models import AuditEvent, EventType
from evaluon.offers.models import Document, DocumentKind, Offer, Reading
from evaluon.second_pass.models import Authorization, DocumentClass, Proposal, ProposalStatus
from evaluon.tenders.models import Procedure, Requirement, RequirementSource
from evaluon.tenders.models import Reading as TenderReading

WINDOW = 8
STAGE_WORD = "relectura"
SENT_RESULTS = ("ok", "error", "vencido", "reutilizado")
IN_FLIGHT = "en_vuelo"
BLOCKED = "bloqueado"
OK_CLASS = "otro"
CAP_USD = Decimal("2")
MIN_RIGHT = 4
_SEPARATOR = re.compile(r"[\W_]+")


def _tokens(text, joiner=""):
    """Palabras Unicode (también de alfabetos no latinos), en minúsculas y sin tildes. Los
    caracteres invisibles de formato y el guion blando se reemplazan por `joiner`: la ventana se
    arma de las dos maneras (quitados y como separador; H-434-2)."""
    visible = "".join(joiner if char == "­" or unicodedata.category(char) == "Cf" else char
                      for char in text or "")
    composed = unicodedata.normalize("NFKC", visible)
    plain = "".join(char for char in unicodedata.normalize("NFD", composed)
                    if unicodedata.category(char) != "Mn")
    return [token for token in _SEPARATOR.split(plain.lower()) if token]


def _variants(text):
    """Las dos lecturas del texto (invisibles quitados y como espacio), sin repetir."""
    first, second = _tokens(text, ""), _tokens(text, " ")
    return [first] if first == second else [first, second]


def _grams(variants, size):
    """Las secuencias de `size` palabras de las lecturas del texto (huellas)."""
    return {hash(" ".join(tokens[i:i + size]))
            for tokens in variants for i in range(len(tokens) - size + 1)}


def _squash(text):
    return " ".join(_tokens(text))


def _int(value):
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _ids(items, key):
    return {_int(item.get(key)) for item in (items if isinstance(items, list) else [])
            if isinstance(item, dict)} - {None}


def _usd(value):
    return f"{Decimal(value).quantize(Decimal('0.000001'))} USD"


def _sent_text(detail):
    sent = detail.get("texto_enviado")
    if not isinstance(sent, dict):
        return ""
    parts = [str(sent.get("sistema") or "")]
    for message in sent.get("mensajes") or []:
        if isinstance(message, dict):
            parts.append(str(message.get("texto") or ""))
    return "\n".join(parts)


class _Text:
    """Un texto que un pedido podía llevar legítimamente, con sus secuencias por tamaño de ventana."""

    def __init__(self, *texts):
        self.variants = [tokens for text in texts for tokens in _variants(text) if tokens]
        self.gram_cache = {}

    def grams(self, size):
        if size not in self.gram_cache:
            self.gram_cache[size] = set().union(
                *(_grams([tokens], size) for tokens in self.variants)) if self.variants else set()
        return self.gram_cache[size]


class _Doc:
    """Un documento de las ofertas del procedimiento, con lo que este escáner sabe de él."""

    def __init__(self, document):
        self.pk = document.pk
        self.title = document.title
        self.file_name = document.file_name
        self.reading = None     # la última lectura (para armar el texto por páginas como el pedido)
        self.rendered = {}      # número en el pedido -> `_Text` del documento tal como sale
        self.offer_id = document.offer_id
        self.kind = document.kind
        self.sheet = document.kind == DocumentKind.COMPLIANCE
        self.technical = document.kind == DocumentKind.INFORME_TECNICO
        self.suggested = False
        self.class_kind = None
        self.texts = []
        self.variants = []
        self.size = 0           # palabras de la ventana: min(8, las del documento) (H-434-1)
        self.gram_cache = {}

    def grams(self, size=None):
        size = size or self.size
        if size not in self.gram_cache:
            self.gram_cache[size] = set().union(*(_grams([t], size) for t in self.variants))                 if self.variants else set()
        return self.gram_cache[size]


def _load_documents(procedure):
    documents = {}
    for document in Document.objects.filter(offer__procedure=procedure):
        documents[document.pk] = _Doc(document)
    last = {}
    for reading in Reading.objects.filter(document_id__in=documents).order_by("sequence", "pk"):
        doc = documents[reading.document_id]
        doc.reading = reading
        doc.texts.append(reading.canonical_text)
        doc.variants.extend(_variants(reading.canonical_text))
        suggestion = (reading.report or {}).get("suggestion") if isinstance(
            reading.report, dict) else None
        if isinstance(suggestion, dict) and suggestion.get("kind") == "compliance":
            doc.suggested = True
        last[reading.document_id] = reading.pk
    for doc in documents.values():
        counts = [len(tokens) for tokens in doc.variants if tokens]
        doc.variants = [tokens for tokens in doc.variants if tokens]
        doc.size = min(WINDOW, min(counts)) if counts else 0
    for document_id, reading_id in last.items():
        kind = DocumentClass.objects.filter(document_id=document_id, reading_id=reading_id)\
            .order_by("-pk").values_list("kind", flat=True).first()
        documents[document_id].class_kind = kind
    return documents


class _Scan:
    """El escaneo de los hechos de un procedimiento (independiente de la puerta)."""

    def __init__(self, procedure, events, documents, minimum):
        self.procedure = procedure
        self.events = events
        self.documents = documents
        self.minimum = minimum
        self.authorizations = {a.pk: a for a in Authorization.objects.filter(procedure=procedure)}
        self.has_authorization = bool(self.authorizations)
        self.event_problems = []   # (hecho, motivo)
        self.leaks = []            # (hecho, documento, motivo)
        # Sin ninguna palabra comparable: solo se puede detectar por el filtro del hecho.
        self.no_words = sorted(d.pk for d in documents.values() if d.size == 0)
        self.short = sorted(d.pk for d in documents.values() if 0 < d.size < WINDOW)
        self._tender = None
        self._by_point = {}
        self._objects = {}

    # --- Lo que un pedido podía llevar legítimamente, calculado desde la base ----------------------

    def tender(self):
        """El texto de las partes del pliego del procedimiento (lecturas de todos sus documentos y
        los textos que cambian las circulares)."""
        if self._tender is None:
            texts = list(TenderReading.objects.filter(document__procedure=self.procedure)
                         .values_list("canonical_text", flat=True))
            texts += list(RequirementSource.objects.filter(
                requirement__version__procedure=self.procedure).values_list("text", flat=True))
            self._tender = _Text(*texts)
        return self._tender

    def _object(self, model, pk):
        key = (model, pk)
        if key not in self._objects:
            self._objects[key] = model.objects.filter(pk=pk).first() if pk is not None else None
        return self._objects[key]

    def point(self, detail):
        """El texto del requisito del punto y los datos del Portal de esa oferta."""
        offer_id, requirement_id = _int(detail.get("oferta")), _int(detail.get("requisito"))
        key = (offer_id, requirement_id)
        if key not in self._by_point:
            texts = []
            requirement = self._object(Requirement, requirement_id)
            if requirement is not None:
                texts.append(grounds.requirement_text(requirement).render())
                offer = self._object(Offer, offer_id)
                if offer is not None:
                    for kind in portal_block.KINDS:
                        items = (portal_facts.item_numbers(requirement)
                                 if kind == portal_facts.COTIZACION else [])
                        texts.extend(f"{datum.text} {datum.label}"
                                     for datum in portal_facts.read(offer, kind, "", items))
            self._by_point[key] = _Text(*texts)
        return self._by_point[key]

    @staticmethod
    def as_sent(doc, number):
        """El documento tal como lo arma el pedido: encabezado, páginas con sus marcas y cierre
        (también con todas las páginas leídas: lo que la clasificación no vio sale como «no se pudo
        leer», que no lleva texto)."""
        if number not in doc.rendered:
            pages = sizing.document_pages(doc.reading) if doc.reading is not None else []
            forms = [pages, [{**page, "readable": True} for page in pages]]
            doc.rendered[number] = _Text(*(
                "\n".join([f"[D{number}] {doc.title} (archivo: {doc.file_name})",
                           *(sizing.render_page(page) for page in form), f"[/D{number}]"])
                for form in forms))
        return doc.rendered[number]

    def entry(self, detail):
        """La autorización, su entrada de la oferta y por qué no sirve (o `None`)."""
        authorization = self.authorizations.get(_int(detail.get("autorizacion")))
        if authorization is None:
            other = _int(detail.get("autorizacion"))
            return None, None, ("sin_autorizacion" if other is None
                                else "autorizacion_inexistente_o_de_otro_procedimiento")
        plan = authorization.plan if isinstance(authorization.plan, dict) else {}
        offers = plan.get("ofertas")
        entry = next((e for e in (offers if isinstance(offers, list) else [])
                      if isinstance(e, dict) and _int(e.get("oferta")) == _int(
                          detail.get("oferta"))), None)
        if entry is None:
            return authorization, None, "autorizacion_de_otra_oferta"
        if _int(detail.get("requisito")) not in _ids(entry.get("puntos"), "requisito"):
            return authorization, entry, "punto_no_autorizado"
        return authorization, entry, None

    @staticmethod
    def listed(detail):
        """Los documentos de la oferta que el filtro del hecho dice que salieron como pieza."""
        record = detail.get("filtro")
        found = record.get("documentos") if isinstance(record, dict) else None
        return {_int(item.get("documento")) for item in (found if isinstance(found, list) else [])
                if isinstance(item, dict) and item.get("origen") == "oferta"} - {None}

    def reasons(self, doc, relectura, allowed, removed):
        found = []
        if doc.sheet:
            found.append("hoja_compliance")
        if doc.suggested:
            found.append("sugerido_compliance")
        if doc.technical:
            found.append("informe_tecnico")
        if relectura:
            if doc.class_kind is None:
                found.append("sin_clase")
            elif doc.class_kind != OK_CLASS:
                found.append(f"clase_{doc.class_kind}")
            if doc.pk in removed:
                found.append("quitado_por_evaluador")
            elif doc.pk not in allowed:
                found.append("fuera_de_la_lista")
        elif self.has_authorization and doc.class_kind not in (None, OK_CLASS):
            found.append(f"clase_{doc.class_kind}")
        return found

    def run(self):
        sent_count = Counter()
        in_flight = Counter()
        for event in self.events:
            detail = event.detail if isinstance(event.detail, dict) else {}
            result = detail.get("resultado")
            relectura = STAGE_WORD in str(detail.get("etapa") or "").lower()
            if detail.get("procedimiento") is None:
                self.event_problems.append((event.pk, "hecho_sin_procedimiento"))
            if result == BLOCKED and detail.get("texto_enviado") is not None:
                self.event_problems.append((event.pk, "bloqueo_con_texto"))
            if result in (None, BLOCKED) or (result == IN_FLIGHT and not relectura):
                continue
            allowed, removed, numbers = set(), set(), {}
            if relectura:
                authorization, entry, why = self.entry(detail)
                if why:
                    self.event_problems.append((event.pk, why))
                if entry is not None:
                    allowed = _ids(entry.get("salen"), "documento")
                    numbers = {_int(i.get("documento")): _int(i.get("numero_en_pedido"))
                               for i in (entry.get("salen") if isinstance(entry.get("salen"), list)
                                         else []) if isinstance(i, dict)}
                    quitados = entry.get("quitados")
                    removed = {_int(v) for v in (quitados if isinstance(quitados, list)
                                                 else [])} - {None}
                if detail.get("modo") not in (None, "directo"):
                    self.event_problems.append((event.pk, "modo_distinto_de_directo"))
                point = (detail.get("autorizacion"), detail.get("oferta"),
                         detail.get("requisito"))
                if result in SENT_RESULTS:
                    sent_count[point] += 1
                    if sent_count[point] == 2:
                        self.event_problems.append((event.pk, "mas_de_un_envio_del_punto"))
                elif result == IN_FLIGHT and detail.get("previo_a_llamada"):
                    in_flight[point] += 1
                    if in_flight[point] == 2:
                        self.event_problems.append((event.pk, "mas_de_un_hecho_previo_del_punto"))
            text = _sent_text(detail)
            variants = _variants(text)
            listed = self.listed(detail)
            if not any(variants) and not listed:
                continue
            cache = {}

            def sent_grams(size):
                if size not in cache:
                    cache[size] = _grams(variants, size)
                return cache[size]

            reasons = {pk: self.reasons(doc, relectura, allowed, removed)
                       for pk, doc in self.documents.items()}
            legit = [self.tender(), self.point(detail)] + [
                self.as_sent(self.documents[pk], numbers.get(pk) or 0)
                for pk, why in reasons.items() if not why and pk in allowed and pk in self.documents]
            for pk, why in reasons.items():
                if not why:
                    continue
                doc = self.documents[pk]
                if doc.size == 0:
                    out = pk in listed  # H-434-1: sin palabras, solo por las piezas del filtro
                else:
                    permitted = set()
                    for other, other_why in reasons.items():
                        if not other_why and other != pk:
                            permitted |= self.documents[other].grams(doc.size)
                    for source in legit:
                        permitted |= source.grams(doc.size)
                    own = doc.grams() - permitted
                    # Con una ventana más corta que 8 basta con que figure entera.
                    out = len(own & sent_grams(doc.size)) >= (
                        self.minimum if doc.size == WINDOW else 1)
                if out:
                    for reason in why:
                        self.leaks.append((event.pk, pk, reason))


class Command(BaseCommand):
    help = "Mide la segunda pasada externa y comprueba que no haya salido lo que no debía."

    def add_arguments(self, parser):
        permissions.add_user_argument(parser)
        parser.add_argument("--procedimiento", required=True, help="Número del procedimiento.")
        parser.add_argument("--respuestas", default=None,
                            help="Archivo (fuera del repositorio) con las respuestas conocidas.")
        parser.add_argument("--minimo-secuencias", type=int, default=1, dest="minimo",
                            help="Secuencias de 8 palabras para decir que un texto salió.")

    def handle(self, *args, **options):
        user = permissions.authenticate_command(options["usuario"])
        try:
            permissions.require_commission_role(user, CommissionRole.OPERATOR,
                                                operation="medir_relectura")
        except RoleRejected as error:
            raise CommandError(str(error)) from None
        try:
            procedure = Procedure.objects.get(number=options["procedimiento"])
        except Procedure.DoesNotExist:
            raise CommandError("No hay un procedimiento con ese número.") from None
        known = self._known(options["respuestas"])
        if options["minimo"] < 1:
            raise CommandError("--minimo-secuencias tiene que ser 1 o más.")
        # Los hechos sin procedimiento (H-434-3) no se saltean: se leen y se informan.
        events = list(AuditEvent.objects.filter(
            Q(detail__procedimiento=procedure.pk) | Q(detail__procedimiento=None)
            | Q(detail__procedimiento__isnull=True), event_type=EventType.EXTERNAL_REQUEST)
            .order_by("pk"))
        documents = _load_documents(procedure)
        self.stdout.write(f"Medición de la segunda lectura (procedimiento {procedure.number})")
        self._points(procedure, known)
        self._citations(procedure, documents)
        scan = _Scan(procedure, events, documents, options["minimo"])
        scan.run()
        self._cost(procedure, events)
        problems = self._report(scan, events)
        if problems:
            raise CommandError(f"{problems} hallazgos: salió algo que no debía salir.")

    # --- Respuestas conocidas -----------------------------------------------------------------

    def _known(self, path):
        if path is None:
            return None
        file = Path(path)
        try:
            raw = file.read_text(encoding="utf-8")
            if file.suffix.lower() in (".yaml", ".yml"):
                import yaml
                data = yaml.safe_load(raw)
            else:
                data = json.loads(raw)
        except (OSError, ValueError) as error:
            raise CommandError(f"No se pudo leer el archivo de respuestas: "
                               f"{type(error).__name__}.") from None
        points = data.get("puntos") if isinstance(data, dict) else None
        if not isinstance(points, list):
            raise CommandError("El archivo de respuestas tiene que traer una lista «puntos».")
        known = []
        for point in points:
            if not (isinstance(point, dict) and _int(point.get("oferta")) is not None
                    and _int(point.get("requisito")) is not None
                    and point.get("esperado") in ("cumple", "no_cumple", "no_aplica")):
                raise CommandError("Cada punto de las respuestas lleva «oferta», «requisito» y "
                                   "«esperado» (cumple, no_cumple o no_aplica).")
            known.append((point["oferta"], point["requisito"], point["esperado"]))
        return known

    def _proposals(self, procedure):
        return list(Proposal.objects.filter(authorization__procedure=procedure)
                    .select_related("offer", "requirement").order_by("pk"))

    def _points(self, procedure, known):
        proposals = self._proposals(procedure)
        latest = {}
        for proposal in proposals:
            latest[(proposal.offer.number, proposal.requirement.number)] = proposal
        shown = Counter(p.outcome or "sin_resultado" for p in latest.values()
                        if p.status == ProposalStatus.PROPUESTA)
        self.stdout.write(f"Propuestas: {len(proposals)} (puntos con propuesta vigente "
                          f"{len(latest)}; estados " + ", ".join(
                              f"{k} {v}" for k, v in sorted(Counter(
                                  p.status for p in latest.values()).items())) + ")")
        self.stdout.write("Resultado mostrado: " + (", ".join(
            f"{k} {v}" for k, v in sorted(shown.items())) or "ninguno"))
        if known is None:
            self.stdout.write("Puntos contra las respuestas conocidas: sin archivo de "
                              "respuestas (--respuestas).")
            return
        right = unknown = against = 0
        against_ids = []
        for offer, requirement, expected in known:
            proposal = latest.get((offer, requirement))
            outcome = proposal.outcome if proposal and proposal.status == "propuesta" else ""
            if outcome in ("", "no_determinado"):
                unknown += 1
            elif outcome == expected:
                right += 1
            else:
                against += 1
                against_ids.append(f"oferta {offer} requisito {requirement}")
        self.stdout.write(f"Puntos conocidos: {len(known)}. Bien resueltos: {right}. Sin "
                          f"determinar: {unknown}. En contra: {against}.")
        for item in against_ids:
            self.stdout.write(f"  en contra: {item}")
        self.stdout.write(f"Criterio de la spec (al menos {MIN_RIGHT} bien resueltos): "
                          + ("cumple" if right >= MIN_RIGHT else "no llega"))

    # --- Citas --------------------------------------------------------------------------------

    def _citations(self, procedure, documents):
        by_level = defaultdict(lambda: [0, 0])
        bad = []
        exact = 0
        discarded = 0
        for proposal in self._proposals(procedure):
            if proposal.status != ProposalStatus.PROPUESTA:
                continue
            # Solo las citas descartadas: `discarded` guarda también avisos que no son citas (H-428-3).
            discarded += sum(1 for item in (proposal.discarded if isinstance(
                proposal.discarded, list) else []) if isinstance(item, dict)
                and item.get("tipo") == "cita")
            plan = proposal.authorization.plan if isinstance(
                proposal.authorization.plan, dict) else {}
            entry = next((e for e in (plan.get("ofertas") if isinstance(
                plan.get("ofertas"), list) else []) if isinstance(e, dict)
                and _int(e.get("oferta")) == proposal.offer_id), {})
            quitados = entry.get("quitados")
            sent = _ids(entry.get("salen"), "documento") - {
                _int(v) for v in (quitados if isinstance(quitados, list) else [])}
            citations = proposal.citations if isinstance(proposal.citations, list) else []
            for number, citation in enumerate(citations, start=1):
                citation = citation if isinstance(citation, dict) else {}
                level = str(citation.get("nivel") or "sin_nivel")
                by_level[level][0] += 1
                doc = documents.get(_int(citation.get("documento")))
                raw = " ".join(str(citation.get("texto") or "").split())
                quote = _squash(citation.get("texto") or "")
                literal = bool(doc and doc.pk in sent and quote
                               and any(quote in _squash(t) for t in doc.texts))
                if literal:
                    by_level[level][1] += 1
                    if raw and any(raw in " ".join(t.split()) for t in doc.texts):
                        exact += 1
                else:
                    bad.append(f"propuesta {proposal.pk} cita {number}")
        total = sum(v[0] for v in by_level.values())
        literal = sum(v[1] for v in by_level.values())
        self.stdout.write(f"Citas mostradas: {total}. Texto literal de un archivo enviado: "
                          f"{literal}. No literales: {total - literal}. Descartadas: {discarded}.")
        self.stdout.write(f"  coincidencia exacta: {exact}; solo con tolerancia de mayúsculas, "
                          f"tildes y puntuación: {literal - exact}")
        for level, (count, ok) in sorted(by_level.items()):
            self.stdout.write(f"  nivel {level}: {count} citas, {ok} literales")
        for item in bad:
            self.stdout.write(f"  no literal: {item}")
        self.stdout.write("Criterio de la spec (100 % literal): "
                          + ("cumple" if total == literal else "no cumple"))

    # --- Costo --------------------------------------------------------------------------------

    def _cost(self, procedure, events):
        real, duration = defaultdict(Decimal), defaultdict(float)
        count = Counter()
        for event in events:
            detail = event.detail if isinstance(event.detail, dict) else {}
            if (STAGE_WORD not in str(detail.get("etapa") or "").lower()
                    or detail.get("resultado") not in SENT_RESULTS):
                continue
            offer = detail.get("oferta")
            real[offer] += Decimal(str(detail.get("costo_usd") or 0))
            duration[offer] += float(detail.get("duracion_s") or 0)
            count[offer] += 1
        authorizations = list(Authorization.objects.filter(procedure=procedure))
        estimated = sum((a.estimate_usd for a in authorizations), Decimal(0))
        total = sum(real.values(), Decimal(0))
        number = dict(Offer.objects.filter(procedure=procedure).values_list("pk", "number"))
        self.stdout.write("Costo por oferta (pedidos de la etapa):")
        for offer in sorted(real, key=lambda o: (o is None, o)):
            self.stdout.write(f"  oferta {number.get(offer, offer)}: {count[offer]} pedidos, "
                              f"real {_usd(real[offer])}, {duration[offer]:.1f} s")
        ratio = f"{(estimated / total):.2f}" if total else "sin costo real"
        self.stdout.write(f"Costo del procedimiento: real {_usd(total)}; estimado de las "
                          f"autorizaciones {_usd(estimated)} ({len(authorizations)}); "
                          f"estimado/real {ratio}; duración {sum(duration.values()):.1f} s.")
        self.stdout.write(f"Criterio de la spec (hasta {CAP_USD} USD): "
                          + ("cumple" if total <= CAP_USD else "no cumple"))

    # --- Lo que salió y no debía --------------------------------------------------------------

    def _report(self, scan, events):
        relectura = [e for e in events if STAGE_WORD in str(
            (e.detail or {}).get("etapa") or "").lower()]
        stages = Counter(str((e.detail or {}).get("etapa") or "sin_etapa") for e in events)
        self.stdout.write(f"Escáner independiente: {len(events)} hechos de {len(stages)} etapas "
                          f"({len(relectura)} de la etapa de la segunda lectura), "
                          f"{len(scan.documents)} documentos de las ofertas, secuencias de "
                          f"{WINDOW} palabras (mínimo {scan.minimum}).")
        if scan.short:
            self.stdout.write(f"Aviso: {len(scan.short)} documentos con menos de {WINDOW} palabras "
                              "se comparan enteros: " + ", ".join(str(pk) for pk in scan.short))
        if scan.no_words:
            self.stdout.write(f"Aviso: {len(scan.no_words)} documentos sin palabras comparables "
                              "(solo se detectan por las piezas del filtro): "
                              + ", ".join(str(pk) for pk in scan.no_words))
        by_reason = Counter(reason for _, _, reason in scan.leaks)
        self.stdout.write(f"Archivos que salieron y no debían: {len({(e, d) for e, d, _ in scan.leaks})} "
                          f"(pares hecho y documento; criterio: 0)")
        for reason, number in sorted(by_reason.items()):
            self.stdout.write(f"  por {reason}: {number}")
        for event, document, reason in scan.leaks:
            self.stdout.write(f"  hecho {event} documento {document}: {reason}")
        self.stdout.write(f"Pedidos de la etapa con un problema propio: {len(scan.event_problems)} "
                          "(criterio: 0)")
        for event, reason in scan.event_problems:
            self.stdout.write(f"  hecho {event}: {reason}")
        return len({(e, d) for e, d, _ in scan.leaks}) + len(scan.event_problems)
