"""Red y clave del servicio de la segunda pasada (REQ-216, REQ-221; ADR-0099; T-430).

Lee `docker-compose.yml` y `docker-compose.segunda-pasada.yml` (sin `docker compose config`, que
imprime secretos) y comprueba que, con el complemento, solo `segunda_pasada_worker` recibe la
clave del proveedor y, junto con `portal_worker`, la red `egress`. Se salta si el complemento no
está montado en el contenedor.
"""

from pathlib import Path

import pytest
import yaml
from django.conf import settings

BASE_FILE = Path(settings.BASE_DIR) / "docker-compose.yml"
OVERLAY_FILE = Path(settings.BASE_DIR) / "docker-compose.segunda-pasada.yml"
SERVICE = "segunda_pasada_worker"

pytestmark = pytest.mark.skipif(
    not (BASE_FILE.is_file() and OVERLAY_FILE.is_file()),
    reason="docker-compose.segunda-pasada.yml no está montado")


@pytest.fixture(scope="module")
def base():
    return yaml.safe_load(BASE_FILE.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def overlay():
    return yaml.safe_load(OVERLAY_FILE.read_text(encoding="utf-8"))


def networks_of(compose, name):
    networks = compose["services"][name].get("networks", [])
    return set(networks if isinstance(networks, list) else networks)


def merged(base, overlay):
    """Los servicios con el complemento encima: las redes se suman, el resto lo del complemento
    pisa; el servicio que usa `extends` hereda lo del servicio que nombra (no `depends_on`)."""
    out = {}
    for name, service in base["services"].items():
        out[name] = {"networks": networks_of(base, name), "service": service}
    for name, service in overlay["services"].items():
        parent = {}
        if "extends" in service:
            parent = base["services"][service["extends"]["service"]]
        networks = networks_of(overlay, name) | (networks_of(base, name) if name in base["services"] else set())
        out[name] = {"networks": networks, "service": {**parent, **service}}
    return out


def has_key(service):
    text = yaml.safe_dump(service)
    return "ANTHROPIC_API_KEY" in text or "env_file" in service


def test_the_overlay_defines_only_the_new_service(overlay):
    """El complemento no redefine ningún servicio del compose base ni agrega otra cosa que el suyo."""
    assert set(overlay["services"]) == {SERVICE}
    assert set(overlay) <= {"services"}


def test_only_the_new_service_has_the_key(base, overlay):
    """P4, ADR-0099: la clave (por nombre o por archivo de entorno) llega a un solo servicio, y
    ninguno del compose base la tiene: `app` y `worker` incluidos."""
    everything = merged(base, overlay)
    with_key = {name for name, item in everything.items() if has_key(item["service"])}
    assert with_key == {SERVICE}
    assert not any(has_key(service) for service in base["services"].values())
    assert "ANTHROPIC_API_KEY" not in BASE_FILE.read_text(encoding="utf-8")


def test_egress_only_for_the_portal_worker_and_the_new_service(base, overlay):
    """P4, ADR-0099: con el complemento `egress` llega solo a `portal_worker` y al servicio nuevo;
    `app` queda en `internal` y `web`, `worker` solo en `internal`."""
    everything = merged(base, overlay)
    using = {name for name, item in everything.items() if "egress" in item["networks"]}
    assert using == {"portal_worker", SERVICE}
    assert everything["worker"]["networks"] == {"internal"}
    assert everything["app"]["networks"] == {"internal", "web"}
    assert everything[SERVICE]["networks"] == {"internal", "egress"}
    assert "egress" not in networks_of(base, "worker")


def test_the_key_comes_from_a_file_outside_the_repository_with_no_default(overlay):
    """P4: el archivo de entorno se nombra con una variable obligatoria, sin valor por omisión y con
    mensaje claro; el complemento no trae ningún valor de clave."""
    service = overlay["services"][SERVICE]
    assert len(service["env_file"]) == 1
    path = service["env_file"][0]
    assert path.startswith("${SEGUNDA_PASADA_ENV_FILE:?") and path.endswith("}")
    text = OVERLAY_FILE.read_text(encoding="utf-8")
    assert "sk-ant" not in text and "SEGUNDA_PASADA_ENV_FILE:-" not in text
    assert "environment" not in service  # los interruptores salen del compose base


def test_the_new_service_runs_its_own_command_with_the_same_image(base, overlay):
    """ADR-0099: misma imagen y montajes que el `portal_worker` (por `extends`), comando propio,
    base y migración como dependencias, sin GPU."""
    service = overlay["services"][SERVICE]
    assert service["extends"] == {"file": "docker-compose.yml", "service": "portal_worker"}
    assert service["command"] == ["python", "manage.py", "procesar_segunda_pasada"]
    assert set(service["depends_on"]) == {"db", "migrate"}
    assert "deploy" not in service and "deploy" not in base["services"]["portal_worker"]


def test_the_base_compose_does_not_change_without_the_overlay(base):
    """El compose base sin el complemento sigue como era: sin el servicio nuevo, sin clave y con
    `egress` solo en `portal_worker`."""
    assert SERVICE not in base["services"]
    using = {name for name in base["services"] if "egress" in networks_of(base, name)}
    assert using == {"portal_worker"}
    assert "segunda" not in " ".join(base["services"])
