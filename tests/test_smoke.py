"""Smoke test: the application builds and answers its health check.

No live database is needed — SQLAlchemy creates the engine lazily and the
health endpoint never touches it. This test catches application assembly
errors: broken imports, undefined container providers, unwired routers.
"""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture(scope="module")
def client() -> Iterator[TestClient]:
    """Client that runs the application lifespan (startup and shutdown)."""
    with TestClient(create_app()) as test_client:
        yield test_client


def test_health_endpoint_responds(client: TestClient) -> None:
    response = client.get("/api/system/health")

    assert response.status_code == 200
    assert response.json()["data"]["status"] == "healthy"


def test_openapi_schema_builds(client: TestClient) -> None:
    """A building schema means every wired router is valid."""
    response = client.get("/api/openapi.json")

    assert response.status_code == 200
    assert response.json()["info"]["title"]


def test_unknown_module_name_stops_startup(monkeypatch: pytest.MonkeyPatch) -> None:
    """A typo in MODULES__ENABLED must fail loudly, not disable half the app."""
    monkeypatch.setenv("MODULES__ENABLED", '["nope"]')

    with pytest.raises(ValueError, match="nope"):
        create_app()


@pytest.mark.parametrize(
    ("path", "marker"),
    [
        ("/", "<!doctype html>"),
        ("/client.js", "new WebSocket"),
        ("/capture.js", "registerProcessor"),
    ],
)
def test_audio_static_files(client, path, marker):
    response = client.get(path)
    assert response.status_code == 200
    assert marker in response.text
