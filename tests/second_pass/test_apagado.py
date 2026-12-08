"""Todo apagado por omisión (REQ-221; plan 030, «Configuración»; T-423)."""

import pytest
from django.conf import settings


def test_the_stage_is_off_by_default_with_the_decided_values():
    """REQ-221: la etapa `relectura` existe, está en `local` y trae lo decidido: Opus 5.5, esfuerzo
    medio, pensamiento adaptativo, 1,00 USD de estimado y 3.000 tokens de salida; el tope por
    procedimiento sigue en 2 USD."""
    from decimal import Decimal
    assert "relectura" in settings.EXTERNAL_STAGE_NAMES
    assert settings.EXTERNAL_ENABLED is False
    assert settings.EXTERNAL_STAGES["relectura"] == "local"
    assert settings.EXTERNAL_MODELS["relectura"] == "claude-opus-5-5"
    assert settings.EXTERNAL_EFFORT["relectura"] == "medium"
    assert settings.EXTERNAL_THINKING["relectura"] == "adaptive"
    assert settings.EXTERNAL_STAGE_ESTIMATE_USD["relectura"] == Decimal("1.00")
    assert settings.EXTERNAL_OUTPUT_TOKENS_ESTIMATE == {"relectura": 3000}
    assert settings.EXTERNAL_CASE_CAP_USD == Decimal("2.00")


def test_the_external_client_refuses_the_stage_while_it_is_off(monkeypatch):
    """REQ-221: con el interruptor general apagado, y también con él encendido pero la etapa en
    `local`, el cliente rechaza `relectura` antes de abrir un socket."""
    from evaluon.ai.external.client import ExternalDisabled, require_enabled

    with pytest.raises(ExternalDisabled):
        require_enabled("relectura")
    monkeypatch.setattr(settings, "EXTERNAL_ENABLED", True)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "clave-de-prueba")
    with pytest.raises(ExternalDisabled, match="local"):
        require_enabled("relectura")


def test_the_route_prefix_exists_and_has_no_screens_yet():
    """REQ-221: `segunda-lectura/` está incluido y todavía no tiene pantallas (T-431 y T-432
    las agregan, cada una en su archivo de rutas)."""
    from evaluon.second_pass import urls, urls_authorize, urls_proposal

    assert urls.app_name == "second_pass"
    assert urls_authorize.urlpatterns == []
    # T-432: las rutas de la propuesta (aceptar y rechazar) ya están.
    assert [pattern.name for pattern in urls_proposal.urlpatterns] == [
        "propuesta_aceptar", "propuesta_rechazar"]
