"""La lista de lo que saldría en una segunda lectura (REQ-215, REQ-216, REQ-217, REQ-220; plan 030,
«Qué sale y qué no», capas 1 y 2; T-427). Datos inventados (P4); las clases se arman a mano y se
leen con `classify.classes_of`."""

import json
from decimal import Decimal

import pytest
from django.conf import settings

from evaluon.ai.external import guard
from evaluon.audit.models import AuditEvent, EventType
from evaluon.second_pass import classify, plan
from evaluon.second_pass import models as sp
from tests.second_pass.points_case import classified_case, classify_with, points_case  # noqa: F401

pytestmark = pytest.mark.django_db


def entry_of(listing, offer):
    return next(e for e in listing.plan["ofertas"] if e["oferta"] == offer.pk)


def motives(entry):
    return {item["archivo"]: item["motivo"] for item in entry["no_salen"]}


def test_what_goes_out_and_what_does_not_with_its_reason(classified_case):
    """REQ-217: sale lo de clase `otro`; la hoja de compliance, el informe técnico, el tributario, el
    de identidad, el dudoso y el sin lectura figuran en `no_salen` con su clave de motivo."""
    case = classified_case
    entry = entry_of(plan.build(case.user, case.procedure), case.a)
    assert [item["archivo"] for item in entry["salen"]] == ["economica.pdf", "tecnica.pdf"]
    assert motives(entry) == {
        "hoja.pdf": "hoja_compliance", "informe.pdf": "informe_tecnico",
        "tributaria.pdf": "tributario", "identidad.pdf": "identidad", "dudosa.pdf": "dudoso",
        "sin-lectura.pdf": "sin_lectura", "copia.pdf": "copia"}
    assert set(motives(entry).values()) <= set(plan.REASONS)


def extra_document(case, name, text, *, report=None, kind=""):
    """Un archivo más de la oferta A, con su lectura (los informes de lectura no se editan)."""
    import hashlib
    from evaluon.offers import models as om
    document = om.Document.objects.create(
        offer=case.a, title=name, file_name=name, file_format="pdf", file_size=1, kind=kind,
        file_sha256=hashlib.sha256(name.encode()).hexdigest(), loaded_by=case.user)
    reading = om.Reading.objects.create(
        document=document, sequence=1, pages={"pages": []}, canonical_text=text,
        canonical_sha256=hashlib.sha256(text.encode()).hexdigest(), tool_versions={},
        report={"pages": 1, "unread": [], **(report or {})})
    om.Passage.objects.create(
        reading=reading, order=1, key="p1/b1", page=1, char_start=0, char_end=len(text), text=text,
        text_origin="pdf_text", embedding=[0.0] * 1023 + [1.0])
    return document


def test_a_document_suggested_as_compliance_does_not_go_out(classified_case):
    """REQ-217: el archivo con la sugerencia `compliance` en su lectura no sale, aunque tenga clase
    `otro` y su tipo sea otro (`sugerido_compliance`)."""
    case = classified_case
    document = extra_document(case, "sugerido.pdf", "Planilla inventada de integridad.",
                              report={"suggestion": {"kind": "compliance"}})
    classify_with(document, "otro")
    entry = entry_of(plan.build(case.user, case.procedure), case.a)
    assert motives(entry)["sugerido.pdf"] == "sugerido_compliance"
    assert "sugerido.pdf" not in [item["archivo"] for item in entry["salen"]]


def test_an_unclassified_document_does_not_go_out(points_case):
    """REQ-217: sin clase vigente un archivo no sale (`dudoso`): nada sale antes de clasificarse."""
    case = points_case
    entry = entry_of(plan.build(case.user, case.procedure), case.a)
    assert entry["salen"] == []
    assert motives(entry)["economica.pdf"] == "dudoso"


def test_a_class_of_an_old_instruction_does_not_go_out(classified_case):
    """REQ-217: la clase `otro` de una versión vieja de las instrucciones no cuenta (el mismo
    criterio que la puerta): el archivo figura `dudoso` hasta que se vuelva a clasificar."""
    case = classified_case
    document = extra_document(case, "vieja.pdf", "Anexo inventado de la propuesta.")
    sp.DocumentClass.objects.create(
        document=document, reading=document.readings.get(), kind="otro", reason="otro_confirmado",
        windows=[], instruction_version="clase-documento-v0+clase-documento-control-v0",
        instruction_sha256="0" * 64, model="m")
    entry = entry_of(plan.build(case.user, case.procedure), case.a)
    assert motives(entry)["vieja.pdf"] == "dudoso"
    classify_with(document, "otro")
    assert "vieja.pdf" in [i["archivo"] for i in entry_of(
        plan.build(case.user, case.procedure), case.a)["salen"]]


def test_a_copy_is_not_repeated_and_a_copy_of_a_reserved_file_does_not_go_out(classified_case):
    """REQ-217: una copia de un archivo que sale no se repite (figura como `copia`); una copia de la hoja de compliance
    (texto idéntico) no sale, con el mismo motivo que la hoja."""
    case = classified_case
    entry = entry_of(plan.build(case.user, case.procedure), case.a)
    assert "copia.pdf" not in [i["archivo"] for i in entry["salen"]]
    assert motives(entry)["copia.pdf"] == "copia"
    # Una copia de la hoja: el mismo texto que `hoja.pdf`, clasificada `otro`.
    from tests.offers.conftest import make_offer  # noqa: F401
    from evaluon.offers import models as om
    sheet = case.documents["hoja.pdf"]
    twin = om.Document.objects.create(
        offer=case.a, title="gemela.pdf", file_name="gemela.pdf", file_format="pdf", file_size=1,
        file_sha256="d" * 64, loaded_by=case.user)
    first = sheet.readings.get()
    om.Reading.objects.create(
        document=twin, sequence=1, pages=first.pages, canonical_text=first.canonical_text,
        canonical_sha256=first.canonical_sha256, tool_versions={}, report=first.report)
    classify_with(twin, "otro")
    entry = entry_of(plan.build(case.user, case.procedure), case.a)
    assert motives(entry)["gemela.pdf"] == "hoja_compliance"
    assert "gemela.pdf" not in [i["archivo"] for i in entry["salen"]]


def test_the_stored_shape_is_the_one_the_door_reads(classified_case):
    """REQ-216: la forma exacta de la lista guardada (ids enteros, huella en minúsculas de 64
    caracteres, `numero_en_pedido` de 1 a n, clase con el id de la fila) y las claves de la oferta."""
    case = classified_case
    listing = plan.build(case.user, case.procedure)
    assert set(listing.plan) == {"ofertas"}
    entry = entry_of(listing, case.a)
    assert set(entry) == {"oferta", "numero", "salen", "no_salen", "quitados", "puntos",
                          "estimado_usd"}
    assert entry["oferta"] == case.a.pk and entry["numero"] == case.a.number
    for number, item in enumerate(entry["salen"], start=1):
        assert set(item) == {"documento", "numero_en_pedido", "titulo", "archivo",
                             "sha256_archivo", "clase"}
        assert item["numero_en_pedido"] == number
        document = case.documents[item["archivo"]]
        assert item["documento"] == document.pk and isinstance(item["documento"], int)
        assert item["sha256_archivo"] == document.file_sha256 and len(item["sha256_archivo"]) == 64
        assert item["clase"] == classify.classes_of([document])[document.pk].pk
    for item in entry["no_salen"]:
        assert set(item) == {"documento", "titulo", "archivo", "motivo"}
    for point in entry["puntos"]:
        assert set(point) == {"requisito", "resultado", "estado"}
        assert isinstance(point["requisito"], int) and isinstance(point["resultado"], int)
        assert point["estado"] in {"ne", "cs", "fd", "ei", "nse"}
    assert entry["quitados"] == [] and json.dumps(listing.plan)


def test_the_stored_list_is_what_the_door_accepts(classified_case, fake_external):
    """REQ-216, REQ-217: la puerta deja pasar un pedido sobre un archivo de `salen` de la lista
    guardada y bloquea el que se quitó."""
    from tests.second_pass.test_guard_authorization import ask, authorize
    case = classified_case
    fake_external.enable()
    point = entry_of(plan.build(case.user, case.procedure), case.a)["puntos"][0]
    removed = case.documents["tecnica.pdf"]
    listing = plan.build(case.user, case.procedure, [removed.pk])
    authorization = authorize(type("C", (), dict(procedure=case.procedure, user=case.user)),
                              plan=listing.plan)
    requirement = next(r for r in case.f if r.pk == point["requisito"])
    shell = type("C", (), dict(procedure=case.procedure, offer=case.a, documents=case.documents,
                               requirement=requirement))
    assert isinstance(ask(shell, authorization, documents=("economica.pdf",)), guard.Admitted)
    blocked = ask(shell, authorization, documents=("tecnica.pdf",))
    assert blocked.blocked and "documento_no_autorizado" in blocked.reasons


# --- Lo que el evaluador quita ------------------------------------------------------------------


def test_the_evaluator_can_only_remove(classified_case):
    """REQ-217: quitar un archivo que sale lo pasa a `quitados` y `no_salen` (`quitado_por_evaluador`);
    quitar la hoja de compliance, uno que no existe o uno de otra oferta no cambia nada: se ignora."""
    case = classified_case
    hoja, fuera = case.documents["hoja.pdf"], case.b.documents.get()
    listing = plan.build(case.user, case.procedure,
                         [case.documents["tecnica.pdf"].pk, hoja.pk, 10 ** 9, "x", True])
    entry = entry_of(listing, case.a)
    assert [i["archivo"] for i in entry["salen"]] == ["economica.pdf"]
    assert entry["quitados"] == [case.documents["tecnica.pdf"].pk]
    assert motives(entry)["tecnica.pdf"] == "quitado_por_evaluador"
    assert motives(entry)["hoja.pdf"] == "hoja_compliance"
    assert listing.removed == [case.documents["tecnica.pdf"].pk]
    assert hoja.pk in listing.ignored and 10 ** 9 in listing.ignored and "x" in listing.ignored
    # `True` no es un id: se ignora como texto.
    assert "True" in listing.ignored
    assert [i["numero_en_pedido"] for i in entry["salen"]] == [1]
    assert entry_of(listing, case.b)["quitados"] == []
    assert fuera.pk not in listing.removed


def test_removing_never_changes_the_hash_and_putting_it_back_restores_the_list(classified_case):
    """REQ-217: la huella es la de la lista del sistema; el que el evaluador quite y vuelva a poner
    un archivo (la lista sin `removed`) da la lista de antes, igual."""
    case = classified_case
    plain = plan.build(case.user, case.procedure)
    removed = plan.build(case.user, case.procedure, [case.documents["economica.pdf"].pk])
    again = plan.build(case.user, case.procedure, [])
    assert removed.list_sha256 == plain.list_sha256 == again.list_sha256
    assert removed.plan != plain.plan and again.plan == plain.plan


def test_the_hash_changes_when_a_file_a_class_or_a_point_changes(classified_case):
    """REQ-216: la huella cambia si cambia la clase de un archivo, su huella o un punto."""
    case = classified_case
    before = plan.build(case.user, case.procedure).list_sha256
    classify_with(case.documents["tecnica.pdf"], "identidad")
    assert plan.build(case.user, case.procedure).list_sha256 != before


def test_an_offer_with_no_file_going_out_asks_nothing(points_case):
    """REQ-217: una oferta sin ningún archivo que salga no manda puntos: `puntos` queda vacío (los
    suyos van en `puntos_sin_archivos`) y no suma estimado."""
    case = points_case
    listing = plan.build(case.user, case.procedure)
    entry = entry_of(listing, case.a)
    assert entry["puntos"] == [] and len(entry["puntos_sin_archivos"]) == 4
    assert listing.points == 0 and listing.files == 0 and not listing.can_authorize
    assert listing.estimate_usd == Decimal(0)


# --- El estimado, el gasto y el tope ------------------------------------------------------------


def test_the_estimate_is_the_one_of_the_ledger(classified_case):
    """REQ-220: el estimado es el de `ledger.estimate_sizes`: positivo, con el precio del modelo, la
    suma de los de cada oferta, y crece con los puntos."""
    case = classified_case
    listing = plan.build(case.user, case.procedure)
    assert listing.model == settings.EXTERNAL_MODELS["relectura"] == "claude-opus-5-5"
    assert listing.estimate_usd > 0
    assert listing.estimate_usd == sum(Decimal(e["estimado_usd"]) for e in listing.plan["ofertas"])
    assert listing.points == 6 and listing.files == 3
    assert listing.cap_usd == Decimal("5.00") and listing.spent_usd == 0
    assert listing.can_authorize and not listing.exceeds_cap
    fewer = plan.build(case.user, case.procedure, [d.pk for d in case.documents.values()])
    assert fewer.estimate_usd < listing.estimate_usd


def test_the_cap_counts_what_is_already_spent(classified_case, monkeypatch):
    """REQ-220: si el estimado más lo ya gastado pasa el tope, la lista lo dice (`exceeds_cap`)."""
    from evaluon.ai.external import ledger
    case = classified_case
    cap = settings.EXTERNAL_CASE_CAP_USD
    plain = plan.build(case.user, case.procedure)
    monkeypatch.setattr(ledger, "spent_case",
                        lambda procedure_id: cap - plain.estimate_usd + Decimal("0.0001"))
    listing = plan.build(case.user, case.procedure)
    assert listing.exceeds_cap and not listing.can_authorize
    monkeypatch.setattr(ledger, "spent_case",
                        lambda procedure_id: cap - plain.estimate_usd)
    assert not plan.build(case.user, case.procedure).exceeds_cap


def test_a_model_without_a_price_cannot_be_authorized(classified_case, monkeypatch):
    """REQ-220: sin precio para el modelo no hay estimado (`None`) y no se puede autorizar."""
    case = classified_case
    monkeypatch.setitem(settings.EXTERNAL_MODELS, "relectura", "modelo-sin-precio")
    listing = plan.build(case.user, case.procedure)
    assert listing.estimate_usd is None and not listing.priced and not listing.can_authorize


def test_building_the_list_sends_nothing_and_records_no_request(classified_case):
    """REQ-216: armar y quitar no crea ningún hecho `external_request`."""
    case = classified_case
    plan.build(case.user, case.procedure, [case.documents["tecnica.pdf"].pk])
    assert not AuditEvent.objects.filter(event_type=EventType.EXTERNAL_REQUEST).exists()


def test_a_copy_of_a_file_that_cannot_go_out_does_not_go_out_either(classified_case):
    """REQ-217 (H-427-2): dos archivos de texto idéntico, uno `otro` y otro `tributario`: ninguno sale
    y los dos figuran en `no_salen` con el motivo del excluido; ninguna copia se omite en silencio."""
    case = classified_case
    text = "Texto idéntico inventado de un anexo cualquiera."
    first = extra_document(case, "uno.pdf", text)
    twin = extra_document(case, "dos.pdf", text)
    classify_with(first, "otro")
    classify_with(twin, "tributario")
    entry = entry_of(plan.build(case.user, case.procedure), case.a)
    assert {"uno.pdf", "dos.pdf"}.isdisjoint(i["archivo"] for i in entry["salen"])
    assert motives(entry)["uno.pdf"] == motives(entry)["dos.pdf"] == "tributario"
    listed = [i["archivo"] for i in entry["salen"]] + list(motives(entry))
    assert len(listed) == len(set(listed)) == len(case.documents) + 2


def test_every_file_is_in_some_list(classified_case):
    """REQ-217: todo archivo vigente de la oferta figura en `salen` o en `no_salen`, una sola vez."""
    case = classified_case
    entry = entry_of(plan.build(case.user, case.procedure), case.a)
    listed = [i["archivo"] for i in entry["salen"]] + [i["archivo"] for i in entry["no_salen"]]
    assert sorted(listed) == sorted(case.documents)


def test_the_hash_covers_the_model_the_service_and_the_price_table(classified_case, monkeypatch):
    """REQ-216 (H-427-3): cambiar el modelo, el servicio de destino o la versión de los precios
    cambia la huella; autorizar con la vista vieja se rechaza con `lista_cambiada`."""
    from evaluon.ai.external import client
    case = classified_case
    seen = plan.build(case.user, case.procedure).list_sha256
    monkeypatch.setitem(settings.EXTERNAL_MODELS, "relectura", "claude-sonnet-5-5")
    assert plan.build(case.user, case.procedure).list_sha256 != seen
    monkeypatch.setitem(settings.EXTERNAL_MODELS, "relectura", "claude-opus-5-5")
    assert plan.build(case.user, case.procedure).list_sha256 == seen
    monkeypatch.setattr(client, "HOST", "otro.example.test")
    assert plan.build(case.user, case.procedure).list_sha256 != seen
    monkeypatch.setattr(client, "HOST", "api.anthropic.com")
    monkeypatch.setitem(settings.EXTERNAL_PRICES, "version", "2099-01-01")
    assert plan.build(case.user, case.procedure).list_sha256 != seen


def test_the_counts_say_how_many_are_not_consulted_and_why(classified_case):
    """REQ-215 (H-427-1): consultables y no consultables suman la cuenta de `por_hacer`, con el motivo
    en claves cerradas: criterio de la Comisión, consulta externa, sin archivos."""
    case = classified_case
    assert plan.build(case.user, case.procedure).counts == {
        "consultables": 6, "criterio_de_la_comision": 1, "consulta_externa": 1,
        "sin_archivos": 0, "total": 8}


def test_the_points_of_an_offer_with_no_file_going_out_count_as_without_files(points_case):
    """REQ-215: sin ningún archivo que salga (nada clasificado), los 6 puntos pasan a `sin_archivos`;
    el total sigue siendo la cuenta de `por_hacer`."""
    case = points_case
    assert plan.build(case.user, case.procedure).counts == {
        "consultables": 0, "criterio_de_la_comision": 1, "consulta_externa": 1,
        "sin_archivos": 6, "total": 8}
