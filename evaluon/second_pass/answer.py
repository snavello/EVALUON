"""La respuesta del modelo externo, con sus citas, convertida en lo que se guarda como propuesta
(REQ-218; plan 030, «Segunda lectura externa»; ADR-0100, ADR-0095; constitución, P3; T-428).

**La respuesta nunca cambia el resultado vigente del punto**: es una propuesta aparte
(`second_pass_proposal`). Acá solo se interpreta y se decide qué se guarda.

- **Esquema cerrado** (`request.OUTPUT_SCHEMA`): `resultado`, `fundamento`, `citas` (`documento`: el
  número del archivo en el pedido; `texto`) y `falta`. Una respuesta cortada, que no es JSON o que no
  tiene exactamente esos campos es `sin_respuesta`: el punto queda como estaba.
- **Las citas se ubican en el documento** con `citations.locate_quote` (los niveles del ADR-0090), solo
  en el documento que el número nombra y solo en páginas cuyo texto salió. Lo que se guarda es el
  recorte del texto del documento, con su archivo, su página y el nivel, no lo que escribió el modelo.
  Se descarta, con su motivo, la que no se ubica, la de un número que no es de un archivo enviado, la
  que cae en una página que no se mandó, la repetida y la vacía.
- **Abstención** (P3): «cumple» o «no cumple» sin ninguna cita ubicada se muestra «no determinado»; lo
  que dijo el modelo queda en `outcome_model`. «No aplica» y «no determinado» no exigen cita.
- Se decide por el campo `resultado` y por si la cita se ubica; nunca por palabras del texto libre del
  modelo (ADR-0095).

**Forma de lo guardado** (la lee el escáner independiente, `medir_relectura`):

- `Proposal.citations`: lista de `{"documento": <id entero del Document>, "texto": <recorte del texto
  del documento>, "nivel": <nivel de ubicación>, "pagina": <n>, "archivo": <nombre del archivo>}`.
- `Proposal.discarded`: lista de dicts con un campo `tipo`. `tipo: "cita"` es una cita descartada
  (`numero`, `texto` recortado y `motivo`); los demás tipos son avisos del pedido y no son citas
  (ver `run.py`): `nota_subclausula`, `bloqueo`, `tope`, `sin_respuesta`.
"""

import json
import re
from dataclasses import dataclass, field

from evaluon.assessment import citations as citing
from evaluon.offers.models import Passage
from evaluon.second_pass.models import ProposalOutcome, ProposalStatus
from evaluon.second_pass.request import RESULTS

# Cómo terminó el mensaje del proveedor. Cualquier otro motivo (cortado por largo, rechazo, contexto
# desbordado) es una respuesta sin terminar.
COMPLETE_STOPS = (None, "end_turn", "stop_sequence")

# Tipos de aviso de `Proposal.discarded`.
KIND_CITATION = "cita"
KIND_NOTE = "nota_subclausula"
KIND_BLOCK = "bloqueo"
KIND_CAP = "tope"
KIND_NO_ANSWER = "sin_respuesta"

# Motivos de una cita descartada.
D_NO_DOCUMENT = "documento_no_enviado"
D_EMPTY = "cita_vacia"
D_NOT_FOUND = "no_ubicada"
D_AMBIGUOUS = "ambigua"
D_TOO_LONG = "demasiado_larga"
D_REPEATED = "repetida"
D_PAGE = "pagina_no_enviada"

# Motivos de `sin_respuesta` por la respuesta misma.
P_CUT = "cortada"
P_NOT_JSON = "no_es_json"
P_SCHEMA = "fuera_de_esquema"

QUOTE_KEEP_CHARS = 300

_DISCARD_BY_ANOMALY = {
    citing.ANOMALY_REPEATED: D_REPEATED, citing.ANOMALY_TOO_LONG: D_TOO_LONG,
    citing.ANOMALY_AMBIGUOUS: D_AMBIGUOUS}


# Lo que Postgres no acepta en un texto ni en un JSON: el carácter NUL y las mitades de un par
# sustituto sueltas (H-428-1). Se quitan al interpretar la respuesta.
_UNSAVABLE = re.compile("[\x00\ud800-\udfff]")


def clean(text):
    """El texto sin los caracteres que la base no guarda."""
    return _UNSAVABLE.sub("", text)


class InvalidAnswer(ValueError):
    """La respuesta no es el objeto pedido; el mensaje es el motivo (`P_*`)."""


@dataclass
class Interpreted:
    """Lo que sale de una respuesta: el estado de la propuesta, lo que dijo el modelo y lo que se
    muestra, el fundamento, lo que falta, las citas ubicadas y los avisos (`discarded`)."""

    status: str
    outcome_model: str = ""
    outcome: str = ""
    rationale: str = ""
    missing: str = ""
    citations: list = field(default_factory=list)
    discarded: list = field(default_factory=list)
    problem: str = ""

    @property
    def lost_for_no_citation(self):
        """El modelo dijo «cumple» o «no cumple» y sin cita ubicada se muestra «no determinado»."""
        return bool(self.outcome_model and self.outcome != self.outcome_model)


def parse(text):
    """`(resultado, fundamento, citas, falta)` de la respuesta. Lanza `InvalidAnswer` si no tiene
    exactamente los campos del esquema con su tipo."""
    try:
        data = json.loads(text)
    except (TypeError, ValueError) as error:
        raise InvalidAnswer(P_NOT_JSON) from error
    if (not isinstance(data, dict)
            or set(data) != {"resultado", "fundamento", "citas", "falta"}
            or data["resultado"] not in RESULTS
            or not isinstance(data["fundamento"], str) or not isinstance(data["falta"], str)
            or not isinstance(data["citas"], list)):
        raise InvalidAnswer(P_SCHEMA)
    quotes = []
    data["fundamento"], data["falta"] = clean(data["fundamento"]), clean(data["falta"])
    for item in data["citas"]:
        if (not isinstance(item, dict) or set(item) != {"documento", "texto"}
                or isinstance(item["documento"], bool) or not isinstance(item["documento"], int)
                or not isinstance(item["texto"], str)):
            raise InvalidAnswer(P_SCHEMA)
        quotes.append((item["documento"], clean(item["texto"])))
    return data["resultado"], data["fundamento"], quotes, data["falta"]


def _discard(number, quote, reason):
    return {"tipo": KIND_CITATION, "numero": number, "texto": (quote or "")[:QUOTE_KEEP_CHARS],
            "motivo": reason}


def _reason_of(anomalies):
    for entry in reversed(anomalies):
        if entry.get("type") in _DISCARD_BY_ANOMALY:
            return _DISCARD_BY_ANOMALY[entry["type"]]
    return D_NOT_FOUND


def locate(quotes, documents, finder=None):
    """`(citas ubicadas, descartadas)` de las citas `[(número, texto)]` del modelo. `documents` es
    `{número en el pedido: request.SentDocument}`: solo se ubica en el documento nombrado y en las
    páginas cuyo texto salió."""
    finder = finder or citing.PageFinder()
    kept, dropped, used = [], [], set()
    passages = {}
    for number, quote in quotes:
        sent = documents.get(number)
        if sent is None or sent.text is None or sent.refused:
            dropped.append(_discard(number, quote, D_NO_DOCUMENT))
            continue
        if not (quote or "").strip():
            dropped.append(_discard(number, quote, D_EMPTY))
            continue
        anomalies = []
        found = citing.locate_quote(sent.text, quote, finder, used=used, anomalies=anomalies,
                                    others=())
        if found is None:
            dropped.append(_discard(number, quote, _reason_of(anomalies)))
        elif not _inside_sent_pages(found, sent, passages):
            dropped.append(_discard(number, quote, D_PAGE))
        else:
            used.add(found.span)
            kept.append({"documento": sent.document.pk, "texto": found.text, "nivel": found.level,
                         "pagina": found.page, "archivo": sent.document.file_name})
    return kept, dropped


def _inside_sent_pages(found, sent, cache):
    """Toda la cita cae en páginas cuyo texto salió: la de su comienzo y las que cubre hasta su fin
    (H-428-2). Las páginas salen de los pasajes de la lectura, que no cruzan una página."""
    if found.page not in sent.pages:
        return False
    if sent.document.pk not in cache:
        cache[sent.document.pk] = list(Passage.objects.filter(reading=found.reading).values_list(
            "page", "char_start", "char_end"))
    covered = {page for page, start, end in cache[sent.document.pk]
               if start < found.char_end and end > found.char_start}
    return covered <= set(sent.pages)


def interpret(text, stop_reason, documents, finder=None):
    """Interpreta la respuesta del modelo (`text`, `stop_reason`) con los archivos enviados
    (`documents`, ver `locate`). Nunca lanza por una respuesta mala: la deja `sin_respuesta`."""
    if stop_reason not in COMPLETE_STOPS:
        return Interpreted(status=ProposalStatus.SIN_RESPUESTA, problem=P_CUT)
    try:
        result, rationale, quotes, missing = parse(text)
    except InvalidAnswer as error:
        return Interpreted(status=ProposalStatus.SIN_RESPUESTA, problem=str(error))
    kept, dropped = locate(quotes, documents, finder)
    outcome = result
    if result in (ProposalOutcome.CUMPLE, ProposalOutcome.NO_CUMPLE) and not kept:
        outcome = ProposalOutcome.NO_DETERMINADO
    return Interpreted(status=ProposalStatus.PROPUESTA, outcome_model=result, outcome=outcome,
                       rationale=rationale, missing=missing, citations=kept, discarded=dropped)
