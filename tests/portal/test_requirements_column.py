"""T-462 (spec 032, REQ-233): `portal_procedure_data.requirements`, JSON, por omisión `{}`
(significa «no se leyó»). Datos inventados (P4)."""

from datetime import date

import pytest

from evaluon.portal import models as p
from evaluon.tenders import models as tm

pytestmark = pytest.mark.django_db


@pytest.fixture
def procedure(read_write_user):
    return tm.Procedure.objects.create(
        number="PROC-032-B-1", procedure_type="Licitación pública",
        subject="Objeto sintético", authorization_date=date(2025, 11, 14),
        created_by=read_write_user)


def test_requirements_default_is_an_empty_object_meaning_not_read(procedure):
    """REQ-233: un procedimiento cargado sin el dato queda con `{}` (no se leyó)."""
    document = tm.Document.objects.create(
        procedure=procedure, kind=tm.DocumentKind.PLIEGO, title="Pliego", file_name="p.pdf",
        file_format="pdf", file_size=1, file_sha256="a" * 64, loaded_by=procedure.created_by)
    data = p.PortalProcedureData.objects.create(procedure=procedure, document=document)
    data.refresh_from_db()
    assert data.requirements == {}


def test_requirements_keeps_the_shape_agreed_for_the_reader(procedure):
    """REQ-233: guarda `{"leida", "items"}` tal cual."""
    document = tm.Document.objects.create(
        procedure=procedure, kind=tm.DocumentKind.PLIEGO, title="Pliego", file_name="p.pdf",
        file_format="pdf", file_size=1, file_sha256="b" * 64, loaded_by=procedure.created_by)
    value = {"leida": True, "items": [{
        "seccion": "administrativos", "numero": 1, "descripcion": "Nota inventada",
        "tipo_documento": "Nota", "forma": "documentacion_electronica"}]}
    data = p.PortalProcedureData.objects.create(
        procedure=procedure, document=document, requirements=value)
    data.refresh_from_db()
    assert data.requirements == value
