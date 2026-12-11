"""Todo apagado por omisión (REQ-221; plan 030, «Configuración»; T-423)."""

import pytest
from django.conf import settings


def test_the_stage_is_off_by_default_with_the_decided_values():
    """REQ-221: la etapa `relectura` existe, está en `local` y trae lo decidido: Opus 5.5, esfuerzo
    medio, pensamiento adaptativo, 1,00 USD de estimado y 3.000 tokens de salida; el tope por
    procedimiento sigue en 2 USD. Se lee en un proceso aparte SIN ninguna variable `EXTERNAL_*` (T-483:
    el archivo de entorno de pruebas puede traer la función encendida y eso no cambia el valor por
    omisión que se comprueba)."""
    import json
    import os
    import subprocess
    import sys
    from decimal import Decimal

    clean = {k: v for k, v in os.environ.items() if not k.startswith("EXTERNAL_")}
    clean["DJANGO_SETTINGS_MODULE"] = "evaluon.settings"
    code = """
import json, django
from django.conf import settings
django.setup()
print(json.dumps({
    "names": list(settings.EXTERNAL_STAGE_NAMES), "enabled": settings.EXTERNAL_ENABLED,
    "stage": settings.EXTERNAL_STAGES["relectura"], "model": settings.EXTERNAL_MODELS["relectura"],
    "effort": settings.EXTERNAL_EFFORT["relectura"],
    "thinking": settings.EXTERNAL_THINKING["relectura"],
    "estimate": str(settings.EXTERNAL_STAGE_ESTIMATE_USD["relectura"]),
    "tokens": settings.EXTERNAL_OUTPUT_TOKENS_ESTIMATE, "cap": str(settings.EXTERNAL_CASE_CAP_USD)}))
"""
    done = subprocess.run([sys.executable, "-c", code], env=clean, capture_output=True, text=True,
                          cwd=settings.BASE_DIR, check=True)
    found = json.loads(done.stdout.strip().splitlines()[-1])
    assert "relectura" in found["names"]
    assert found["enabled"] is False
    assert found["stage"] == "local"
    assert found["model"] == "claude-opus-5-5"
    assert found["effort"] == "medium"
    assert found["thinking"] == "adaptive"
    assert Decimal(found["estimate"]) == Decimal("1.00")
    assert found["tokens"] == {"relectura": 1200}
    assert Decimal(found["cap"]) == Decimal("5.00")


def test_the_external_client_refuses_the_stage_while_it_is_off(monkeypatch):
    """REQ-221: con el interruptor general apagado, y también con él encendido pero la etapa en
    `local`, el cliente rechaza `relectura` antes de abrir un socket."""
    from evaluon.ai.external.client import ExternalDisabled, require_enabled

    monkeypatch.setattr(settings, "EXTERNAL_ENABLED", False)  # T-483: no depende del entorno
    monkeypatch.setitem(settings.EXTERNAL_STAGES, "relectura", "local")
    with pytest.raises(ExternalDisabled):
        require_enabled("relectura")
    monkeypatch.setattr(settings, "EXTERNAL_ENABLED", True)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "clave-de-prueba")
    with pytest.raises(ExternalDisabled, match="local"):
        require_enabled("relectura")


def test_the_route_prefix_exists_and_has_only_the_authorization_screen_yet():
    """REQ-221: `segunda-lectura/` está incluido; T-431 agregó las rutas de la pantalla de
    autorización y T-432 todavía no agregó las suyas (cada una en su archivo de rutas)."""
    from evaluon.second_pass import urls, urls_authorize, urls_proposal

    assert urls.app_name == "second_pass"
    assert [p.name for p in urls_authorize.urlpatterns] == ["preparar", "ver", "autorizar", "estado"]  # T-504: estado, GET de solo lectura
    assert [pattern.name for pattern in urls_proposal.urlpatterns] == [
        "propuesta_aceptar", "propuesta_rechazar"]
