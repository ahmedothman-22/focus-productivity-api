"""Tests for the optional X-API-Key protection and the /health change.
Protection is controlled by the API_KEY environment variable (read on every request).
tests/conftest.py guarantees every test starts with API_KEY unset.
"""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.model_service import ProductivityModelService, get_model_service
from app.security import is_api_key_valid

ROOT_DIR = Path(__file__).resolve().parent.parent
MODEL_PATH = ROOT_DIR / "models" / "productivity_linear_model.joblib"

SAMPLE = {"sleep_hours": 8, "study_hours_per_day": 6, "stress_level": 3,
          "phone_usage_hours": 2, "focus_level_1_5": 5}
EXPECTED = {"productivity_score": 77}
SECRET = "s3cret-test-key"


@pytest.fixture()
def protected(monkeypatch):
    monkeypatch.setenv("API_KEY", SECRET)


# ------------------------------------------------ API_KEY not set -> protection off
def test_no_api_key_configured_predict_works_without_header(client):
    r = client.post("/predict", json=SAMPLE)
    assert r.status_code == 200 and r.json() == EXPECTED


def test_no_api_key_configured_header_is_ignored(client):
    r = client.post("/predict", json=SAMPLE, headers={"X-API-Key": "anything"})
    assert r.status_code == 200 and r.json() == EXPECTED


@pytest.mark.parametrize("value", ["", "   "])
def test_empty_api_key_means_protection_off(client, monkeypatch, value):
    monkeypatch.setenv("API_KEY", value)
    r = client.post("/predict", json=SAMPLE)
    assert r.status_code == 200 and r.json() == EXPECTED


# ------------------------------------------------ API_KEY set -> /predict protected
def test_missing_key_is_401(client, protected):
    r = client.post("/predict", json=SAMPLE)
    assert r.status_code == 401
    assert r.json() == {"detail": "Invalid or missing API key."}
    assert "productivity_score" not in r.text


def test_wrong_key_is_401(client, protected):
    r = client.post("/predict", json=SAMPLE, headers={"X-API-Key": "wrong"})
    assert r.status_code == 401
    assert r.json() == {"detail": "Invalid or missing API key."}


@pytest.mark.parametrize("bad", [SECRET.upper(), SECRET + "x", SECRET[:-1], ""])
def test_near_miss_keys_are_401(client, protected, bad):
    r = client.post("/predict", json=SAMPLE, headers={"X-API-Key": bad})
    assert r.status_code == 401


def test_correct_key_is_200_with_unchanged_response(client, protected):
    r = client.post("/predict", json=SAMPLE, headers={"X-API-Key": SECRET})
    assert r.status_code == 200
    assert r.json() == EXPECTED
    assert list(r.json()) == ["productivity_score"]


def test_header_name_is_case_insensitive(client, protected):
    r = client.post("/predict", json=SAMPLE, headers={"x-api-key": SECRET})
    assert r.status_code == 200


def test_auth_is_checked_before_body_validation(client, protected):
    """An unauthenticated caller gets 401, not a 422 that reveals the schema."""
    r = client.post("/predict", json={"sleep_hours": 99})
    assert r.status_code == 401


def test_valid_key_still_gets_normal_422_for_bad_body(client, protected):
    r = client.post("/predict", json={"sleep_hours": 99}, headers={"X-API-Key": SECRET})
    assert r.status_code == 422
    assert r.json()["detail"] == "Invalid or missing input features."


# ------------------------------------------------ /health stays open and hides model_path
def test_health_open_without_key_when_protected(client, protected):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok" and r.json()["model_loaded"] is True


def test_health_has_no_model_path(client, protected):
    body = client.get("/health").json()
    assert "model_path" not in body
    assert set(body) == {"status", "model_loaded", "expected_features", "message"}
    assert "productivity_linear_model" not in str(body)


def test_health_degraded_is_503_open_and_has_no_model_path_field(tmp_path, protected):
    """Override the dependency with a broken model service instead of mutating global."""
    broken_service = ProductivityModelService(model_path=tmp_path / "nope.joblib")
    app.dependency_overrides[get_model_service] = lambda: broken_service
    try:
        with TestClient(app) as c:
            r = c.get("/health")  # no key sent
            assert r.status_code == 503
            assert r.json()["model_loaded"] is False
            assert "model_path" not in r.json()
    finally:
        app.dependency_overrides.clear()


# ------------------------------------------------ CORS preflight must not need the key
def test_cors_preflight_passes_without_key_and_allows_header(client, protected):
    r = client.options(
        "/predict",
        headers={
            "Origin": "https://example.com",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "x-api-key,content-type",
        },
    )
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == "*"
    assert "x-api-key" in r.headers["access-control-allow-headers"].lower()


# ------------------------------------------------ Swagger "Authorize" button
def test_openapi_registers_api_key_scheme_on_predict_only(client):
    spec = client.get("/openapi.json").json()
    schemes = spec["components"]["securitySchemes"]
    assert any(s.get("type") == "apiKey" and s.get("in") == "header" and s.get("name") == "X-API-Key"
               for s in schemes.values())
    assert spec["paths"]["/predict"]["post"].get("security")
    assert not spec["paths"]["/health"]["get"].get("security")


# ------------------------------------------------ pure comparison helper
def test_is_api_key_valid_unit():
    assert is_api_key_valid("abc", "abc") is True
    assert is_api_key_valid("abd", "abc") is False
    assert is_api_key_valid(None, "abc") is False
    assert is_api_key_valid("", "abc") is False


def test_non_ascii_header_does_not_crash():
    """secrets.compare_digest raises TypeError on non-ASCII str; we compare bytes instead."""
    assert is_api_key_valid("مفتاح-غلط", "abc") is False
    assert is_api_key_valid("مفتاح", "مفتاح") is True
