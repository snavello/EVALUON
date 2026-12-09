"""T-457 (feature 031, REQ-228, REQ-205): textos de pantalla. Datos INVENTADOS (P4)."""

import re
from types import SimpleNamespace

import pytest

from evaluon.journey.temas import s2_documentos, s3_ofertas
from evaluon.offers.services import offers as offers_service
from tests.journey.test_por_hacer import caso  # noqa: F401 - procedimiento inventado
from tests.journey.test_t455_revision_usuario import pagina, tarjetas_de, texto  # noqa: F401

pytestmark = pytest.mark.django_db

CON = "Falta su decisión: confirmar, corregir o rechazar la propuesta."
SIN = "Falta su decisión: el sistema no propone un resultado para este punto."


def test_req228_un_punto_sin_propuesta_no_pide_confirmar_una_propuesta(client, caso):  # noqa: F811
    """REQ-228: la tarjeta «Para revisar» dice que el sistema no propone resultado."""
    tarjetas = [t for t in tarjetas_de(pagina(client, caso, "evaluacion", "?estado=revisar"))
                if "Decisión de la Comisión" in t and "Falta su decisión" in t]
    assert tarjetas, "el caso tiene puntos para revisar por decidir"
    for t in tarjetas:
        assert SIN in texto(t) and CON not in texto(t)


def test_req228_un_punto_con_propuesta_sigue_pidiendo_su_decision(client, caso):  # noqa: F811
    """REQ-228: con propuesta, la frase de siempre."""
    tarjetas = tarjetas_de(pagina(client, caso, "evaluacion", "?estado=propuestos"))
    assert tarjetas and all(CON in texto(t) and SIN not in texto(t) for t in tarjetas)


def test_req205_la_lectura_de_la_oferta_explica_las_paginas_dudosas(monkeypatch):
    """REQ-205: «Leído; 2 de baja confianza» pasa a una frase llana (singular y plural)."""
    for n, frase in ((1, "1 página leída con dudas para volver a mirar en el original"),
                     (2, "2 páginas leídas con dudas para volver a mirar en el original")):
        fila = SimpleNamespace(state=offers_service.STATE_READ, unread=[],
                               low_confidence=[{"page": i} for i in range(n)], reading=None)
        monkeypatch.setattr(s3_ofertas.offers_service, "document_row", lambda d, fila=fila: fila)
        monkeypatch.setattr(s3_ofertas.offers_service, "suggestion_of", lambda d: None)
        documento = SimpleNamespace(kind="", loaded_at=None, loaded_by_id=None)
        fila_doc = s3_ofertas._doc_row(documento)
        assert fila_doc.reading_text == "Leído; " + frase
        assert "baja confianza" not in fila_doc.reading_text


def test_req205_el_resumen_de_documentos_no_dice_tramos():
    """REQ-205: «N con tramos a revisar» pasa a «N con partes para volver a mirar en el original»."""
    filas = [SimpleNamespace(icon="nodet")]
    assert s2_documentos._read_line(filas) == "1 con parte para volver a mirar en el original"
    filas = [SimpleNamespace(icon="nodet")] * 3 + [SimpleNamespace(icon="cumple")]
    linea = s2_documentos._read_line(filas)
    assert linea == "1 leído · 3 con partes para volver a mirar en el original"
    assert not re.search(r"tramos", linea)
