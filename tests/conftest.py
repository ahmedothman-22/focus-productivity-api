import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.main import app  # noqa: E402
from app.model_service import ProductivityModelService, get_model_service  # noqa: E402

MODEL_PATH = ROOT_DIR / "models" / "productivity_linear_model.joblib"


@pytest.fixture(autouse=True)
def _api_key_off_by_default(monkeypatch):
    """Every test starts with API protection OFF, even if API_KEY is set in the developer's shell
    or CI environment. Tests that need protection call monkeypatch.setenv("API_KEY", ...)."""
    monkeypatch.delenv("API_KEY", raising=False)


@pytest.fixture()
def model_service():
    """Create a fresh ProductivityModelService instance for each test."""
    service = ProductivityModelService(model_path=MODEL_PATH)
    service.load()
    assert service.is_loaded, f"Model failed to load: {service.load_error}"
    return service


@pytest.fixture()
def client(model_service):
    """TestClient with the model_service dependency overridden."""
    app.dependency_overrides[get_model_service] = lambda: model_service
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
