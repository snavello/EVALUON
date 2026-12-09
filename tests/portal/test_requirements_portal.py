"""T-463 (spec 032, REQ-233): lectura de «Requisitos mínimos de participación» de la página del
proceso y comando que completa los procedimientos ya cargados. HTML inventado en el test (P4)."""

import socket
from io import StringIO

import pytest
from django.core.management import call_command

from evaluon.audit.models import AuditEvent, EventType
from evaluon.portal.models import ItemKind, PortalProcedureData
from evaluon.portal.parsing import pagina
from evaluon.portal.services import approval
from evaluon.tenders import models as tm
from tests.portal.fakeportal import (  # noqa: F401
    explore_link,
    fake_portal_calco,
    portal_client,
    portal_settings,
)
from tests.tenders.conftest import evaluator_user, operator_user  # noqa: F401

P = "ctl00_CPH1_UCVistaPreviaPliego_UC_Requistos_"
ELECTRONICA = "Requiere adjuntar documentación electrónica"
MESA = "Requiere presentar en Mesa de Entrada"


def _part(title, rows, empty):
    if not rows:
        return (f'<div class="list-group-item"><h5><span id="{P}t">{title}</span></h5>'
                f'<strong><span id="{P}vacio">{empty}</span></strong></div>')
    body = "".join(
        f"<tr><td>{n}</td><td><span>{d}</span></td><td><span>{t}</span></td></tr>"
        for n, d, t in rows)
    return (f'<div class="list-group-item"><h5><span id="{P}t">{title}</span></h5>'
            f"<table><thead><tr><td>Nº de requisito</td><td>Descripción</td>"
            f"<td>Tipo de documento</td></tr></thead><tbody>{body}</tbody></table></div>")


def html(eco=(), tec=(), adm=(), omit=()):
    parts = {
        "eco": _part("I. Requisitos económicos y financieros", eco, "No se ingresaron requisitos."),
        "tec": _part("II. Requisitos técnicos", tec, "No se ingresaron requisitos."),
        "adm": _part("III. Requisitos administrativos", adm, "No se ingresaron requisitos."),
    }
    inner = "".join(v for k, v in parts.items() if k not in omit)
    return f"<html><body><div>{inner}</div></body></html>".encode()


def read(**kwargs):
    return pagina.parse_page(html(**kwargs))


def test_both_known_forms_are_read_with_their_section():
    """REQ-233: las dos formas conocidas salen con su sección, número y descripción."""
    page = read(tec=[(1, "Nota inventada", ELECTRONICA)],
                adm=[(1, "Otra nota inventada", MESA), (2, "Tercera", ELECTRONICA)])
    got = page.data["requisitos_participacion"]
    assert got["leida"] is True
    assert got["items"] == [
        {"seccion": "tecnicos", "numero": 1, "descripcion": "Nota inventada",
         "tipo_documento": ELECTRONICA, "forma": "documentacion_electronica"},
        {"seccion": "administrativos", "numero": 1, "descripcion": "Otra nota inventada",
         "tipo_documento": MESA, "forma": "mesa_de_entrada"},
        {"seccion": "administrativos", "numero": 2, "descripcion": "Tercera",
         "tipo_documento": ELECTRONICA, "forma": "documentacion_electronica"},
    ]


def test_the_two_labels_are_fixed_without_accents_or_case():
    """REQ-233: comparación exacta sin acentos ni mayúsculas con los dos rótulos."""
    assert pagina.requirement_form("REQUIERE ADJUNTAR DOCUMENTACION ELECTRONICA") == \
        "documentacion_electronica"
    assert pagina.requirement_form("requiere presentar en mesa de entrada") == "mesa_de_entrada"
    assert pagina.requirement_form("Requiere presentar en Mesa de Entrada y por mail") == "otra"


def test_an_unknown_label_is_other_and_keeps_its_text():
    """REQ-233: un rótulo desconocido es `otra` y conserva el texto original."""
    page = read(adm=[(1, "Algo", "Se presenta por correo postal")])
    (item,) = page.data["requisitos_participacion"]["items"]
    assert item["forma"] == "otra"
    assert item["tipo_documento"] == "Se presenta por correo postal"


def test_an_empty_part_is_read_and_has_no_items():
    """REQ-233: «No se ingresaron requisitos» es una parte leída y vacía."""
    page = read(tec=[(1, "x", ELECTRONICA)])
    got = page.data["requisitos_participacion"]
    assert got["leida"] is True
    assert {i["seccion"] for i in got["items"]} == {"tecnicos"}
    assert not [i for i in page.issues if i["seccion"] == "requisitos_participacion"]


def test_a_missing_section_is_not_read_and_is_reported():
    """REQ-233: sección ausente no es sección vacía: `leida` falso y `issues`."""
    page = pagina.parse_page(b"<html><body><p>nada</p></body></html>")
    assert page.data["requisitos_participacion"] == {"leida": False, "items": []}
    assert any(i["seccion"] == "requisitos_participacion" for i in page.issues)


def test_a_missing_part_is_reported_and_the_section_is_not_complete():
    """REQ-233: si falta una de las tres partes, no se da por leída."""
    page = read(tec=[(1, "x", ELECTRONICA)], omit=("adm",))
    assert page.data["requisitos_participacion"]["leida"] is False
    assert len([i for i in page.issues if i["seccion"] == "requisitos_participacion"]) == 1


def test_a_part_with_a_title_but_no_table_nor_notice_is_not_read():
    """REQ-233: sin tabla ni «No se ingresaron requisitos» no hay dato: no se da por leída."""
    raw = html(tec=[(1, "x", ELECTRONICA)]).decode().replace(
        f'<strong><span id="{P}vacio">No se ingresaron requisitos.</span></strong>', "", 1)
    page = pagina.parse_page(raw.encode())
    got = page.data["requisitos_participacion"]
    assert got["leida"] is False
    assert len([i for i in page.issues if i["seccion"] == "requisitos_participacion"]) == 1


def test_the_public_sample_page_is_read():
    """REQ-233: la página pública de ejemplo (portal-chico) trae dos requisitos electrónicos."""
    from pathlib import Path

    from django.conf import settings
    data = (Path(settings.BASE_DIR) / "tests/portal/data/portal-chico/proceso.html").read_bytes()
    got = pagina.parse_page(data).data["requisitos_participacion"]
    assert got["leida"] is True
    assert [(i["seccion"], i["forma"]) for i in got["items"]] == [
        ("tecnicos", "documentacion_electronica"), ("administrativos", "documentacion_electronica")]


# --- Importador y comando -----------------------------------------------------------------




@pytest.fixture
def loaded(evaluator_user, operator_user, explore_link):
    link, _ = explore_link(operator_user)
    from evaluon.portal.models import PortalItem
    item = PortalItem.objects.get(kind=ItemKind.PROCEDIMIENTO)
    from datetime import date
    approval.decide(evaluator_user, [item.pk], approval.APPROVE,
                    confirmations={item.pk: {"authorization_date": date(2025, 11, 14)}})
    return PortalProcedureData.objects.get()


def run(*args):
    out = StringIO()
    call_command("completar_requisitos_portal", *args, stdout=out)
    return out.getvalue()


def hechos():
    return AuditEvent.objects.filter(event_type=EventType.PORTAL_DECISION,
                                     detail__action="completar_requisitos_portal")


@pytest.mark.django_db
def test_the_importer_stores_the_requirements(loaded):
    """REQ-233: al aprobar el ítem, el dato queda en `requirements`."""
    assert loaded.requirements["leida"] is True
    assert len(loaded.requirements["items"]) == 2


@pytest.mark.django_db
def test_the_command_completes_a_loaded_procedure_without_the_network(loaded, monkeypatch):
    """REQ-233: completa desde la página guardada, sin conexión, con antes y después."""
    expected = loaded.requirements
    PortalProcedureData.objects.filter(pk=loaded.pk).update(requirements={})

    def no_network(*args, **kwargs):
        raise AssertionError("el comando no debe abrir conexiones")

    monkeypatch.setattr(socket.socket, "connect", no_network)
    monkeypatch.setattr(socket, "create_connection", no_network)
    text = run()
    loaded.refresh_from_db()
    assert loaded.requirements == expected
    (event,) = hechos()
    assert event.detail["before"] == {} and event.detail["after"] == expected
    assert event.detail["page_url"] == loaded.item.page.url
    assert loaded.procedure.number in text and "Completados: 1" in text


@pytest.mark.django_db
def test_the_command_is_idempotent(loaded):
    """REQ-233: una segunda corrida no cambia nada ni deja otro hecho."""
    PortalProcedureData.objects.filter(pk=loaded.pk).update(requirements={})
    run()
    text = run()
    assert hechos().count() == 1
    assert "Completados: 0" in text and "sin cambios" in text


@pytest.mark.django_db
def test_the_command_does_not_complete_a_procedure_without_a_saved_page(read_write_user):
    """REQ-233: un procedimiento cargado desde un documento del pliego se informa y no cambia."""
    procedure = tm.Procedure.objects.create(
        number="PROC-032-C-1", procedure_type="Licitación pública", subject="Objeto sintético",
        authorization_date="2025-11-14", created_by=read_write_user)
    document = tm.Document.objects.create(
        procedure=procedure, kind=tm.DocumentKind.PLIEGO, title="Pliego", file_name="p.pdf",
        file_format="pdf", file_size=1, file_sha256="c" * 64, loaded_by=read_write_user)
    data = PortalProcedureData.objects.create(procedure=procedure, document=document)
    text = run()
    data.refresh_from_db()
    assert data.requirements == {}
    assert not hechos().exists()
    assert "PROC-032-C-1" in text and "no se completa nada" in text


@pytest.mark.django_db
def test_an_update_without_the_key_keeps_the_requirements_and_records_the_update(
        loaded, evaluator_user):
    """REQ-233: un ítem anterior (sin `requisitos_participacion`) actualiza lo cargado sin
    pisar `requirements`, y el hecho de actualización deja el antes y el después."""
    from evaluon.portal.importers import procedure as importer
    before = loaded.requirements
    assert before["items"]
    item = loaded.item
    item.payload = {k: v for k, v in item.payload.items() if k != "requisitos_participacion"}
    importer.load(evaluator_user, item)
    loaded.refresh_from_db()
    assert loaded.requirements == before
    event = AuditEvent.objects.get(event_type=EventType.PORTAL_DECISION,
                                   detail__action="actualizar_cargado")
    assert "requirements" not in event.detail["before"]
    assert "requirements" not in event.detail["after"]
    assert event.detail["before"]["file_number"] == event.detail["after"]["file_number"]
