"""API tests.

Parity is checked against numbers that were produced by the NOTEBOOK model, not against
a re-implementation of the same logic:
  * the value printed by notebook cell 56 (raw 76.76 for the sample input), and
  * tests/fixtures/notebook_golden_cases.json (written by notebook/export_golden_cell.py).

There is deliberately NO fallback model: if models/productivity_linear_model.joblib is
missing, the tests fail instead of passing against something synthetic.
"""
import json
import sys
from pathlib import Path

import joblib
import pandas as pd
import pytest
from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.main import app  # noqa: E402
from app.model_service import ProductivityModelService, get_model_service  # noqa: E402
from app.transformers import register_custom_transformers  # noqa: E402
from app.utils import clip_and_round_score  # noqa: E402

MODEL_PATH = ROOT_DIR / "models" / "productivity_linear_model.joblib"
GOLDEN_PATH = ROOT_DIR / "tests" / "fixtures" / "notebook_golden_cases.json"

NOTEBOOK_CELL_56_INPUT = {
    "focus_level_1_5": 5, "phone_usage_hours": 2, "sleep_hours": 8,
    "stress_level": 3, "study_hours_per_day": 6,
}
NOTEBOOK_CELL_56_RAW_PRINTED = 76.76  # "Raw Predicted Score: 76.76" in the notebook output

VALID = {"sleep_hours": 7.5, "study_hours_per_day": 5.0, "stress_level": 2,
         "phone_usage_hours": 3.0, "focus_level_1_5": 4}


@pytest.fixture(scope="module")
def golden_cases():
    if not GOLDEN_PATH.is_file():
        pytest.fail(f"Missing {GOLDEN_PATH} - generate it with notebook/export_golden_cell.py")
    return json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))["cases"]


# ---------------------------------------------------------------- parity
def test_matches_value_printed_by_notebook(client):
    register_custom_transformers()
    raw = float(joblib.load(MODEL_PATH).predict(pd.DataFrame([NOTEBOOK_CELL_56_INPUT]))[0])
    assert round(raw, 2) == NOTEBOOK_CELL_56_RAW_PRINTED

    body = client.post("/predict", json=NOTEBOOK_CELL_56_INPUT).json()
    assert body == {"productivity_score": 77}  # round(76.76)


def test_model_file_reproduces_notebook_golden_cases(golden_cases):
    """Isolates the .joblib file from the API layer (catches an accidentally replaced model)."""
    register_custom_transformers()
    pipeline = joblib.load(MODEL_PATH)
    for i, case in enumerate(golden_cases):
        got = float(pipeline.predict(pd.DataFrame([case["input"]]))[0])
        assert got == pytest.approx(case["expected_raw_score"], abs=1e-9, rel=1e-9), (i, case["input"])


def test_api_matches_notebook_golden_cases(client, golden_cases):
    assert len(golden_cases) >= 20
    for i, case in enumerate(golden_cases):
        r = client.post("/predict", json=case["input"])
        assert r.status_code == 200, (i, r.text)
        body = r.json()
        assert list(body) == ["productivity_score"] and isinstance(body["productivity_score"], int)
        assert body["productivity_score"] == clip_and_round_score(case["expected_raw_score"]), (i, case["input"])


def test_request_key_order_does_not_matter(client, golden_cases):
    case = golden_cases[0]
    shuffled = dict(reversed(list(case["input"].items())))
    r = client.post("/predict", json=shuffled)
    assert r.json()["productivity_score"] == clip_and_round_score(case["expected_raw_score"])


# ---------------------------------------------------------------- health
def test_health_endpoint(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok" and r.json()["model_loaded"] is True


def test_health_is_503_when_model_missing(tmp_path):
    """Override the dependency with a broken model service instead of mutating global."""
    broken_service = ProductivityModelService(model_path=tmp_path / "nope.joblib")
    app.dependency_overrides[get_model_service] = lambda: broken_service
    try:
        with TestClient(app) as c:
            r = c.get("/health")
            assert r.status_code == 503 and r.json()["model_loaded"] is False
            assert c.post("/predict", json=VALID).status_code == 503
    finally:
        app.dependency_overrides.clear()


# ---------------------------------------------------------------- validation
@pytest.mark.parametrize("field", list(VALID))
def test_missing_field(client, field):
    payload = {k: v for k, v in VALID.items() if k != field}
    r = client.post("/predict", json=payload)
    assert r.status_code == 422
    assert [e["field"] for e in r.json()["errors"]] == [field]


@pytest.mark.parametrize("field", list(VALID))
@pytest.mark.parametrize("bad", [None, "7.5", "abc", True, [1], {"a": 1}])
def test_wrong_types(client, field, bad):
    r = client.post("/predict", json={**VALID, field: bad})
    assert r.status_code == 422
    assert r.json()["errors"][0]["field"] == field


@pytest.mark.parametrize("field,bad", [
    ("sleep_hours", -0.5), ("sleep_hours", 24.5), ("study_hours_per_day", -2), ("study_hours_per_day", 30),
    ("phone_usage_hours", -1), ("phone_usage_hours", 25),
    ("stress_level", 0), ("stress_level", 6), ("stress_level", 3.5),
    ("focus_level_1_5", 0), ("focus_level_1_5", 6), ("focus_level_1_5", 2.5),
])
def test_out_of_range(client, field, bad):
    r = client.post("/predict", json={**VALID, field: bad})
    assert r.status_code == 422
    assert r.json()["errors"][0]["field"] == field


def test_nan_rejected(client):
    raw = '{"sleep_hours": NaN, "study_hours_per_day": 5, "stress_level": 2, "phone_usage_hours": 3, "focus_level_1_5": 4}'
    assert client.post("/predict", content=raw, headers={"Content-Type": "application/json"}).status_code == 422


def test_extra_field_rejected(client):
    r = client.post("/predict", json={**VALID, "focus_score": 70})
    assert r.status_code == 422 and r.json()["errors"][0]["field"] == "focus_score"


def test_malformed_json_and_non_object_body(client):
    assert client.post("/predict", content="{oops", headers={"Content-Type": "application/json"}).status_code == 422
    assert client.post("/predict", json=[VALID]).status_code == 422


def test_whole_number_floats_accepted_for_int_fields(client):
    """Dart may serialise 3 as 3.0."""
    assert client.post("/predict", json={**VALID, "stress_level": 3.0, "focus_level_1_5": 4.0}).status_code == 200
