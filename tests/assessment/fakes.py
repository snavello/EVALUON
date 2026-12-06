"""Doble del motor de lotes para la evaluación asistida (T-150): un guion que contesta los
pedidos de lectura de un grupo, de contraste y de reescritura, y deja anotado cada pedido.

Cada pedido de lectura llega al guion como un `Call`: el requisito (el bloque del final del
mensaje), los documentos del grupo (`{alias: texto}`), las respuestas de la Comisión y las
normas que trae. El guion devuelve lo que contestaría el modelo: un diccionario, un texto
(salida sin tocar) o `None` (por omisión, "no consta" un documento). Textos inventados (P4).
"""

import base64
import hashlib
import io
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from django.conf import settings
from PIL import Image, ImageDraw

from evaluon.ai import generation as generation_client
from evaluon.norms.reading import DocumentReading, Line, Page
from evaluon.norms.splitting.canonical import build_canonical_text
from evaluon.offers import models as om
from evaluon.offers import passages as passage_rules
from evaluon.offers.services import offers as offers_service

CASO_CHICO = Path(__file__).resolve().parent / "data" / "caso-chico"
VISION_DATA = Path(__file__).resolve().parent / "data" / "vision"

_DOCUMENT = re.compile(r"\[(D\d+)\]\n(.*?)\n\[/\1\]", re.DOTALL)
_ANSWER = re.compile(r"\[(R\d+)\] \(respondió (.*?) el (.*?)\)\n(.*?)\n\[/\1\]", re.DOTALL)
_NORM = re.compile(r"\[(N\d+)\]\n(.*?)\n\[/\1\]", re.DOTALL)
_PORTAL = re.compile(r"\[(P\d+)\]\n(.*?)\n\[/\1\]", re.DOTALL)
_CONDITION = re.compile(r"<<<(.*?)>>>", re.DOTALL)
_REQUIREMENT = re.compile(r"((?:Requisito|Renglón \d+) del pliego .*)", re.DOTALL)
_REASON = re.compile(r"Motivo por el que se propuso cumplido por defecto:\n(.*?)\n\n", re.DOTALL)
_REWRITE = re.compile(r"^Requisito del pliego:\n«(.*?)»\n", re.DOTALL)


@dataclass
class Call:
    """Un pedido de lectura de un grupo, ya desarmado."""

    number: int
    messages: list
    schema: dict
    kwargs: dict
    requirement: str = ""
    documents: dict = field(default_factory=dict)
    answers: dict = field(default_factory=dict)
    norms: dict = field(default_factory=dict)

    def alias_with(self, needle):
        """El alias del primer documento del grupo cuyo texto contiene `needle`."""
        needle = " ".join(needle.split())
        return next((alias for alias, text in self.documents.items()
                     if needle in " ".join(text.split())), None)

    def quote(self, needle):
        """Una cita `(alias, texto)` con `needle` tal como figura en el documento del grupo."""
        alias = self.alias_with(needle)
        return None if alias is None else (alias, needle)


@dataclass
class ConditionCall:
    """Un pedido de la condición del pliego (`condicion-v1`, T-394): la condición entre `<<<` y `>>>`,
    los documentos del grupo (`{alias: texto}`) y los datos del Portal (`{alias: texto}`)."""

    number: int
    messages: list
    schema: dict
    kwargs: dict
    condition: str = ""
    documents: dict = field(default_factory=dict)
    portal: dict = field(default_factory=dict)

    def quote(self, needle):
        """Una cita `(alias, texto)` con `needle` tal como figura en un documento del grupo."""
        needle = " ".join(needle.split())
        alias = next((a for a, t in self.documents.items() if needle in " ".join(t.split())), None)
        return None if alias is None else (alias, needle)


@dataclass
class AbsenceCall:
    """Un pedido de la propuesta de ausencia (`ausencia-v1`, T-395): el requisito del pedido (el bloque
    del final), sin documentos."""

    number: int
    messages: list
    schema: dict
    kwargs: dict
    requirement: str = ""

    @property
    def sentence(self):
        return requirement_sentence(self.requirement)


@dataclass
class AbsenceReviewCall:
    """Un pedido de la revisión de la ausencia (`ausencia-revision-v1`, T-395): el requisito, el motivo
    de la propuesta, los documentos del grupo (`{alias: texto}`) y los datos del Portal."""

    number: int
    messages: list
    schema: dict
    kwargs: dict
    requirement: str = ""
    reason: str = ""
    documents: dict = field(default_factory=dict)
    portal: dict = field(default_factory=dict)

    def quote(self, needle):
        """Una cita `(alias, texto)` con `needle` tal como figura en un documento del grupo."""
        needle = " ".join(needle.split())
        alias = next((a for a, t in self.documents.items() if needle in " ".join(t.split())), None)
        return None if alias is None else (alias, needle)


def proposes(quote, reason="El requisito prohíbe algo a la oferta.", default="si"):
    """La salida de `ausencia-v1` como la devolvería el modelo: en el orden del esquema."""
    return {"motivo": reason, "cita": quote, "por_defecto": default}


def reviews(contradicts, *citations, explanation="Ningún texto lo contradice."):
    """La salida de `ausencia-revision-v1`: en el orden del esquema. `contradicts` es `si` o `no`;
    `citations`, `(alias, texto)`; las que valen `None` se descartan."""
    return {"citas": [{"documento": a, "texto": t} for a, t in citations if a],
            "contradice": contradicts, "explicacion": explanation}


def conditional(answer, *citations, reasoning="Razonamiento sintético del doble.",
                explanation="Porque lo dice el texto."):
    """La salida de `condicion-v1` como la devolvería el modelo: en el orden del esquema. `answer` es
    `si`, `no` o `no_consta`; `citations`, `(alias, texto)`; las que valen `None` se descartan."""
    return {"razonamiento": reasoning,
            "citas": [{"documento": a, "texto": t} for a, t in citations if a],
            "se_da": answer, "explicacion": explanation}


@dataclass
class Contrast:
    """Un pedido de contraste."""

    number: int
    messages: list
    user: str


class Raw(str):
    """Salida del modelo de visión tal cual, sin agregarle el marcador de fin."""


class Cut(str):
    """Salida del modelo de visión cortada en el tope de tokens: sin marcador y `length`."""


@dataclass
class Seen:
    """Un pedido de lectura con visión: la imagen que llegó (bytes PNG, huella y tamaño), los
    mensajes y los parámetros del pedido."""

    number: int
    messages: list
    kwargs: dict
    image: bytes = b""
    schema: dict | None = None

    @property
    def user_text(self):
        return next(part["text"] for part in self.messages[-1]["content"]
                    if part.get("type") == "text")

    @property
    def sha256(self):
        return hashlib.sha256(self.image).hexdigest()

    @property
    def size(self):
        return Image.open(io.BytesIO(self.image)).size


def first_user(messages):
    """El primer mensaje del usuario del pedido: el reintento deja intacto ese mensaje y suma dos
    turnos (la salida anterior y la corrección), así que el último no es siempre el del pedido."""
    return next(m["content"] for m in messages if m["role"] == "user")


def sees_message(messages):
    """Los bytes de la imagen del último mensaje, o `b""` si no trae."""
    content = messages[-1]["content"]
    if not isinstance(content, list):
        return b""
    for part in content:
        if part.get("type") == "image_url":
            return base64.b64decode(part["image_url"]["url"].split(",", 1)[1])
    return b""


def requirement_sentence(requirement):
    """La oración del requisito del pedido: la marcada entre <<< >>> o la primera entre « »."""
    marked = re.search(r"<<<(.*?)>>>", requirement or "", re.DOTALL)
    if marked:
        return " ".join(marked.group(1).split())
    quoted = re.search(r"«(.*?)»", requirement or "", re.DOTALL)
    return " ".join(quoted.group(1).split()) if quoted else "Lo que exige el requisito."


def says(result, *citations, exigence="condicion", explanation="Porque lo dice el texto.",
         question="", external=False, supports=(), ilegible=None, datos=None, conditions=None,
         reasoning="Razonamiento sintético del doble."):
    """La salida de un grupo como la devolvería el modelo con `evaluacion-v6` (T-237): en el orden
    del esquema, con `razonamiento` y `condiciones`. Sin `conditions` hay una sola condición con el
    `result` pedido, apoyada en la primera cita (si hay). `conditions`: lista de
    `(condición, dato, número de cita, resultado)`. `ilegible` es el alias de un documento con una
    página «no se pudo leer»."""
    cites = [{"documento": a, "texto": t} for a, t in citations if a]
    if conditions is None:
        conditions = [("Lo que exige el requisito.", cites[0]["texto"] if cites else "",
                       1 if cites else 0, result)]
    return {"razonamiento": reasoning, "citas": cites, "fundamentos": list(supports),
            "externo": external, "ilegible": ilegible or "",
            "datos": [{"documento": a, "texto": t} for a, t in (datos or []) if a],
            "exigencia": exigence,
            "condiciones": [{"condicion": c, "dato": d, "cita": n, "resultado": r}
                            for c, d, n, r in conditions],
            "resultado": result, "explicacion": explanation, "pregunta": question}


class ScriptedModel:
    """Guion del motor de lotes. `evaluates(función)` recibe un `Call`; `contrasts(función)`
    recibe un `Contrast` (por omisión contesta `si`). `calls`, `contrast_calls` y
    `rewrite_calls` guardan lo pedido."""

    def __init__(self, fake):
        self.fake = fake
        self.calls, self.contrast_calls, self.rewrite_calls = [], [], []
        self.clause_calls = []
        self.condition_calls = []
        self._condition = None
        self.absence_calls, self.review_calls = [], []
        self._absence = None
        self._review = None
        self.vision_calls = []
        self._vision = None
        self._evaluate = None
        self._contrast = None
        self._clauses = None
        self._rewrite = None

    def conditions(self, function):
        """Guion del paso de la condición (`condicion-v1`): recibe un `ConditionCall`; por omisión
        contesta «no_consta» sin citas."""
        self._condition = function

    def absences(self, function):
        """Guion de la propuesta de ausencia (`ausencia-v1`): recibe un `AbsenceCall`; por omisión
        contesta «no» (no se cumple por defecto)."""
        self._absence = function

    def absence_reviews(self, function):
        """Guion de la revisión de la ausencia (`ausencia-revision-v1`): recibe un `AbsenceReviewCall`;
        por omisión contesta que nada contradice."""
        self._review = function

    def clauses(self, function):
        """Guion del contraste por cláusula: recibe un `Contrast`; por omisión, todas
        coinciden."""
        self._clauses = function

    def evaluates(self, function):
        self._evaluate = function

    def sees(self, function):
        """Guion de la lectura con visión: recibe un `Seen`; devuelve la transcripción (texto,
        al que el doble le agrega el marcador de fin), `Raw(texto)` para una salida sin tocar
        o `Cut(texto)` para una salida cortada en el tope. Por omisión, una página sin texto."""
        self._vision = function

    def contrasts(self, function):
        self._contrast = function

    def rewrites(self, function):
        self._rewrite = function

    def respond(self, messages, schema, **kwargs):
        properties = schema["properties"]
        if "consulta" in properties:
            return self._respond_rewrite(messages, schema, **kwargs)
        if "clausulas" in properties:
            return self._respond_clauses(messages, schema, **kwargs)
        if "se_da" in properties:
            return self._respond_condition(messages, schema, **kwargs)
        if "por_defecto" in properties:
            return self._respond_absence(messages, schema, **kwargs)
        if "contradice" in properties:
            return self._respond_absence_review(messages, schema, **kwargs)
        if "respuesta" in properties:
            return self._respond_contrast(messages, schema, **kwargs)
        return self._respond_evaluation(messages, schema, **kwargs)

    def _answer(self, answer, messages, schema, kwargs):
        content = answer if isinstance(answer, str) else json.dumps(answer, ensure_ascii=False)
        self.fake.respond(content)
        return self.fake.generate(messages, schema, **kwargs)

    def _respond_evaluation(self, messages, schema, **kwargs):
        user = first_user(messages)
        match = _REQUIREMENT.search(user)
        call = Call(
            number=len(self.calls) + 1, messages=messages, schema=schema, kwargs=kwargs,
            requirement=match.group(1) if match else "",
            documents={a: t for a, t in _DOCUMENT.findall(user)},
            answers={a: (who, text) for a, who, _, text in _ANSWER.findall(user)},
            norms={a: t for a, t in _NORM.findall(user)})
        self.calls.append(call)
        answer = self._evaluate(call) if self._evaluate else None
        if answer is None:
            # T-257 (D-257-4): la regla mira también la condición única; la del doble por omisión es
            # la oración del requisito, como la escribiría el modelo.
            answer = says("no_consta", exigence="documento", conditions=[
                (requirement_sentence(call.requirement), "", 0, "no_consta")])
        return self._answer(answer, messages, schema, kwargs)

    def respond_text(self, messages, *, max_tokens, repeat_penalty, base_url=None, timeout=None):
        """El doble de `generation.generate_text`: la lectura con visión, en texto plano."""
        kwargs = {"max_tokens": max_tokens, "repeat_penalty": repeat_penalty,
                  "base_url": base_url, "timeout": timeout}
        call = Seen(number=len(self.vision_calls) + 1, messages=messages, kwargs=kwargs,
                    image=sees_message(messages))
        self.vision_calls.append(call)
        answer = self._vision(call) if self._vision else ""
        finish = "stop"
        if isinstance(answer, Cut):
            finish = "length"
        elif not isinstance(answer, Raw):
            answer = f"{answer}\n{settings.ASSESSMENT_VISION_END_MARKER}"
        content = str(answer)
        request = generation_client.build_text_request(
            messages, max_tokens, repeat_penalty, base_url)
        prompt_tokens = sum(len(str(m.get("content", "")).split()) for m in messages)
        completion_tokens = len(content.split())
        response = {"choices": [{"index": 0, "finish_reason": finish,
                                 "message": {"role": "assistant", "content": content}}],
                    "usage": {"prompt_tokens": prompt_tokens,
                              "completion_tokens": completion_tokens}}
        return generation_client.GenerationResult(
            content=content, finish_reason=finish, prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens, request=request, response=response)

    def _respond_condition(self, messages, schema, **kwargs):
        user = first_user(messages)
        match = _CONDITION.search(user)
        call = ConditionCall(
            number=len(self.condition_calls) + 1, messages=messages, schema=schema, kwargs=kwargs,
            condition=" ".join(match.group(1).split()) if match else "",
            documents={a: t for a, t in _DOCUMENT.findall(user)},
            portal={a: t for a, t in _PORTAL.findall(user)})
        self.condition_calls.append(call)
        answer = self._condition(call) if self._condition else None
        if answer is None:
            answer = conditional("no_consta")
        return self._answer(answer, messages, schema, kwargs)

    def _respond_absence(self, messages, schema, **kwargs):
        user = first_user(messages)
        match = _REQUIREMENT.search(user)
        call = AbsenceCall(number=len(self.absence_calls) + 1, messages=messages, schema=schema,
                           kwargs=kwargs, requirement=match.group(1) if match else "")
        self.absence_calls.append(call)
        answer = self._absence(call) if self._absence else None
        if answer is None:
            answer = proposes("", "No se cumple por defecto.", "no")
        return self._answer(answer, messages, schema, kwargs)

    def _respond_absence_review(self, messages, schema, **kwargs):
        user = first_user(messages)
        match = _REQUIREMENT.search(user)
        reason = _REASON.search(user)
        call = AbsenceReviewCall(
            number=len(self.review_calls) + 1, messages=messages, schema=schema, kwargs=kwargs,
            requirement=match.group(1) if match else "",
            reason=" ".join(reason.group(1).split()) if reason else "",
            documents={a: t for a, t in _DOCUMENT.findall(user)},
            portal={a: t for a, t in _PORTAL.findall(user)})
        self.review_calls.append(call)
        answer = self._review(call) if self._review else None
        if answer is None:
            answer = reviews("no")
        return self._answer(answer, messages, schema, kwargs)

    def _respond_contrast(self, messages, schema, **kwargs):
        call = Contrast(number=len(self.contrast_calls) + 1, messages=messages,
                        user=first_user(messages))
        self.contrast_calls.append(call)
        answer = self._contrast(call) if self._contrast else None
        if answer is None:
            answer = {"razonamiento": "El texto lo demuestra.", "respuesta": "si"}
        return self._answer(answer, messages, schema, kwargs)

    def _respond_clauses(self, messages, schema, **kwargs):
        call = Contrast(number=len(self.clause_calls) + 1, messages=messages,
                        user=first_user(messages))
        self.clause_calls.append(call)
        answer = self._clauses(call) if self._clauses else None
        if answer is None:
            answer = {"razonamiento": "Coinciden.",
                      "clausulas": [{"clausula": "x", "motivo": "", "estado": "coincide",
                                     "cita": ""}], "pregunta": ""}
        return self._answer(answer, messages, schema, kwargs)

    def _respond_rewrite(self, messages, schema, **kwargs):
        text = _REWRITE.match(messages[-1]["content"]).group(1)
        self.rewrite_calls.append(text)
        query = self._rewrite(text) if self._rewrite else text
        return self._answer({"consulta": query}, messages, schema, kwargs)


@pytest.fixture
def model(fake_ai, monkeypatch):
    """El doble del motor de lotes con guion (ver `ScriptedModel`). Reemplaza
    `generation.generate`; el contador de tokens es el del doble (una palabra, un token)."""
    script = ScriptedModel(fake_ai.generation)
    monkeypatch.setattr(generation_client, "generate", script.respond)
    monkeypatch.setattr(generation_client, "generate_text", script.respond_text)
    return script


# --- Documentos con lectura para la lectura con visión (T-160) -------------------------------


def pdf_of(pages):
    """Un PDF de `pages` páginas, cada una una imagen con un texto inventado (nada real, P4):
    sirve para que pypdfium2 dibuje la página."""
    images = []
    for number in range(1, pages + 1):
        image = Image.new("RGB", (595, 842), "white")
        ImageDraw.Draw(image).text((60, 80), f"Página inventada {number}", fill="black")
        images.append(image)
    out = io.BytesIO()
    images[0].save(out, format="PDF", save_all=True, append_images=images[1:])
    return out.getvalue()


def make_read_document(offer, user, name, pages, *, file_format="pdf", content=None):
    """Un documento de `offer` con su primera lectura armada como la de la 008 (texto
    canónico, pasajes con vector e informe). `pages` es una lista de `(estado, texto)`: `legible`
    (texto de un PDF), `dudosa` (reconocimiento de baja confianza), `ilegible` (sin texto) y
    `en_blanco`; un texto con varias líneas se separa por salto de línea. `content` es el original (por
    omisión un PDF de imagen con tantas páginas)."""
    content = content or pdf_of(len(pages))
    sha = hashlib.sha256(content).hexdigest()
    document = om.Document.objects.create(
        offer=offer, title=name, file_name=name, file_format=file_format,
        file_size=len(content), file_sha256=sha, loaded_by=user)
    om.DocumentFile.objects.create(document=document, content=content)
    reading_pages = []
    for number, (status, text) in enumerate(pages, start=1):
        ocr = status == "dudosa"
        lines = []
        if status in ("legible", "dudosa"):
            lines = [Line(text=line, x0=72.0, top=100.0 + 20 * i, x1=540.0,
                          bottom=112.0 + 20 * i, origin="ocr" if ocr else "pdf_text",
                          confidence=65.0 if ocr else None)
                     for i, line in enumerate(text.split(chr(10))) if line]
        reading_pages.append(Page(
            number=number, width=612.0, height=792.0, status=status, lines=lines,
            origin="ocr" if ocr or status == "ilegible" else (
                "pdf_text" if lines else None),
            confidence={"dudosa": 65.0, "ilegible": 20.0}.get(status),
            classification="escaneada" if status in ("dudosa", "ilegible") else "con_texto"))
    reading = DocumentReading(file_format="pdf", pages=reading_pages,
                              tool_versions={"pdf_text": "sintetico"})
    canonical = build_canonical_text(reading)
    specs = passage_rules.build_passages(canonical)
    vectors = offers_service._vectors(specs)
    saved = om.Reading.objects.create(
        document=document, sequence=1, pages=reading.as_json(),
        canonical_text=canonical.text,
        canonical_sha256=hashlib.sha256(canonical.text.encode()).hexdigest(),
        tool_versions=reading.tool_versions,
        report=offers_service.read_report(document, reading, specs))
    om.Passage.objects.bulk_create(
        om.Passage(reading=saved, order=spec.order, key=spec.key, page=spec.page,
                   char_start=spec.char_start, char_end=spec.char_end, text=spec.text,
                   text_origin=spec.text_origin, ocr_confidence_min=spec.ocr_confidence_min,
                   ocr_confidence_avg=spec.ocr_confidence_avg, embedding=vector)
        for spec, vector in zip(specs, vectors, strict=True))
    return document


# Las filas técnicas de la lista esperada traen el dictamen y no citas (la regla técnica deja el
# resultado en espera del informe del área). El modelo simulado necesita un texto donde apoyar su
# opinión: estas son las frases de los documentos del caso chico, por oferente y requisito.
TECHNICAL_ANCHORS = {
    ("A", "M-008"): "Gramaje 75 g/m²",
    ("A", "M-009"): "Cartucho de tóner negro compatible con la impresora láser del organismo.",
    ("A", "M-010"): "Archivador de palanca de lomo ancho, tamaño oficio.",
    ("B", "M-008"): "Gramaje 75 g/m²",
    ("B", "M-009"): "Cartucho de tóner negro, modelo compatible con impresoras láser del organismo.",
    ("B", "M-010"): "Archivador de palanca, lomo ancho, tamaño oficio.",
    ("C", "M-008"): "Gramaje 70 g/m²",
    ("C", "M-009"): "Cartucho de tóner negro compatible con la impresora láser del organismo.",
    ("C", "M-010"): "Archivador de palanca con lomo ancho y tamaño oficio.",
}


def model_view(bidder, entry):
    """La entrada de la lista como la contesta el modelo simulado: una fila técnica contesta su
    dictamen apoyado en la frase del documento; el resto, tal cual."""
    if entry.get("base") != "tecnica" or not entry.get("dictamen"):
        return entry
    anchor = TECHNICAL_ANCHORS[(bidder.split()[1], entry["requisito"])]
    return {**entry, "resultado": entry["dictamen"], "citas": [{"ancla": anchor}]}

# La frase de la página legible del documento mixto de la oferta B: con ella el modelo simulado
# señala el documento que tiene una página «no se pudo leer» (campo `ilegible`, T-166).
ILEGIBLE_NEEDLE = "Se adjunta la copia del documento de identidad del representante legal."
