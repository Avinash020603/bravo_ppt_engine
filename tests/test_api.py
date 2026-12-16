"""API tests: endpoints, authentication, size limits, temp-file cleanup."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import create_app
from app.services.file_output import PPTX_MEDIA_TYPE
from tests.conftest import deck_from_bytes

KEY = "test-key-not-a-secret"


def client_for(**settings_kw) -> TestClient:
    settings = Settings(_env_file=None, **settings_kw)
    app = create_app(settings)
    app.dependency_overrides[get_settings] = lambda: settings
    return TestClient(app)


@pytest.fixture
def dev_client():
    return client_for(env="development")


@pytest.fixture
def secured_client():
    return client_for(env="production", api_key=KEY)


def test_health(dev_client):
    r = dev_client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_capabilities(dev_client):
    body = dev_client.get("/api/v1/capabilities").json()
    assert body["audiences"] == ["cxo", "domain_head"]
    assert body["schema_version"] == "1.1.0"
    assert body["external_network_calls"] is False
    assert len(body["slide_profiles"][0]["slides"]) == 9


def test_validate_ok(dev_client, cxo):
    r = dev_client.post("/api/v1/presentations/validate", json=cxo)
    assert r.status_code == 200
    body = r.json()
    assert body["valid"] and len(body["planned_slides"]) == 9


def test_validate_returns_field_errors(dev_client, cxo):
    cxo["concentration"]["recipient_gini"] = 3
    r = dev_client.post("/api/v1/presentations/validate", json=cxo)
    assert r.status_code == 422
    assert any(e["path"] == "concentration.recipient_gini" for e in r.json()["errors"])


def test_nan_literal_rejected(dev_client, cxo):
    raw = json.dumps(cxo).replace('"qoq_change_pct": 15.0', '"qoq_change_pct": NaN')
    r = dev_client.post("/api/v1/presentations/validate", content=raw,
                        headers={"content-type": "application/json"})
    assert r.status_code == 422 and r.json()["errors"][0]["code"] == "invalid_json"


@pytest.mark.parametrize("fixture", ["cxo", "dh"])
def test_generate_returns_pptx(dev_client, request, fixture):
    r = dev_client.post("/api/v1/presentations/generate", json=request.getfixturevalue(fixture))
    assert r.status_code == 200
    assert r.headers["content-type"] == PPTX_MEDIA_TYPE
    assert "attachment" in r.headers["content-disposition"]
    assert len(deck_from_bytes(r.content).slides) == 9


def test_generate_invalid_returns_422(dev_client, cxo):
    cxo["scope"]["level"] = "domain"
    r = dev_client.post("/api/v1/presentations/generate", json=cxo)
    assert r.status_code == 422 and not r.json()["valid"]


def test_temp_files_removed_after_response(dev_client, cxo):
    tmp = Path(tempfile.gettempdir())
    before = set(tmp.glob("bravo-ppt-*"))
    r = dev_client.post("/api/v1/presentations/generate", json=cxo)
    assert r.status_code == 200
    assert set(tmp.glob("bravo-ppt-*")) - before == set()


def test_auth_required_when_configured(secured_client, cxo):
    assert secured_client.get("/api/v1/capabilities").status_code == 401
    assert secured_client.get("/api/v1/capabilities", headers={"X-Engine-API-Key": "wrong"}).status_code == 401
    ok = secured_client.get("/api/v1/capabilities", headers={"X-Engine-API-Key": KEY})
    assert ok.status_code == 200
    assert secured_client.get("/health").status_code == 200  # liveness stays open


def test_production_without_key_fails_closed():
    with pytest.raises(RuntimeError):
        create_app(Settings(_env_file=None, env="production", api_key=None))


def test_docs_disabled_in_production(secured_client):
    assert secured_client.get("/docs").status_code == 404


def test_docs_available_in_development(dev_client):
    assert dev_client.get("/docs").status_code == 200
    spec = dev_client.get("/openapi.json").json()
    assert "PresentationRequest" in spec["components"]["schemas"]


def test_request_size_limit():
    client = client_for(env="development", max_request_bytes=2048)
    r = client.post("/api/v1/presentations/validate", content=b"{" + b" " * 5000 + b"}",
                    headers={"content-type": "application/json"})
    assert r.status_code == 413
