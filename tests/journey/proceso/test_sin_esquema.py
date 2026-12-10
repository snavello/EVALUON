"""Guarda de esquema de la 018: la feature no toca la base (REQ-145; T-342)."""

from io import StringIO
from pathlib import Path

import pytest
from django.core.management import call_command

import evaluon

# La última migración de cada app y cuántas hay. Una nueva rompe el test. T-386 (spec 028) agregó
# la 0012 de `tenders` y la 0006 de `assessment`: la 018 no agregó ninguna. T-423 (spec 030) agregó
# la 0010 de `audit`, la 0013 de `tenders` y la 0001 de la app nueva `second_pass`.
# T-462 (spec 032) agregó la 0005 de `portal` y la 0014 de `tenders`.
# T-479 (spec 033) agregó la 0002 de `second_pass` y la 0015 de `tenders`.
ULTIMAS = {
    "accounts": ("0003_tema_y_fotos", 3),
    "assessment": ("0007_requisito_de_participacion_del_portal", 7),
    "audit": ("0010_segunda_pasada", 10),
    "norms": ("0008_normas_subidas", 8),
    "offers": ("0007_historial_y_alta_desde_los_archivos", 7),
    "portal": ("0005_requisitos_de_participacion", 5),
    "queries": ("0002_insert_only", 2),
    "second_pass": ("0002_etapa_de_la_autorizacion", 2),
    "tenders": ("0015_segunda_lectura", 15),
}


@pytest.mark.django_db
def test_los_modelos_coinciden_con_las_migraciones():
    """REQ-145: `makemigrations --check --dry-run` no detecta nada."""
    call_command("makemigrations", "--check", "--dry-run", stdout=StringIO())


def test_no_hay_migraciones_nuevas():
    """REQ-145: ninguna app tiene una migración más que al empezar la 018."""
    base = Path(evaluon.__file__).parent
    found = {}
    for folder in sorted(base.glob("*/migrations")):
        names = sorted(p.stem for p in folder.glob("[0-9][0-9][0-9][0-9]_*.py"))
        found[folder.parent.name] = (names[-1], len(names))
    assert found == ULTIMAS
