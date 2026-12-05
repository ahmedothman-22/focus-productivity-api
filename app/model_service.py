from pathlib import Path
from typing import Any

import joblib
import pandas as pd

from app.config import settings
from app.schemas import PredictionRequest, PredictionResponse
from app.transformers import register_custom_transformers, verify_transformer_registration
from app.utils import clip_and_round_score

FEATURE_COLUMNS = [
    "sleep_hours",
    "study_hours_per_day",
    "stress_level",
    "phone_usage_hours",
    "focus_level_1_5",
]

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_MODEL_PATH = BASE_DIR / settings.model_path


class ModelNotLoadedError(RuntimeError):
    """Raised when inference is requested before a valid joblib artifact is available."""


class ProductivityModelService:
    def __init__(self, model_path: str | Path | None = None) -> None:
        self.model_path = Path(model_path or DEFAULT_MODEL_PATH)
        self.pipeline: Any | None = None
        self.load_error: str | None = None

    def load(self) -> None:
        """
        Loads the pre-trained scikit-learn Pipeline (preprocessing + LinearRegression)
        once at startup. Never retrains on incoming requests.
        """
        register_custom_transformers()

        # Verify transformer registration for joblib deserialization
        if not verify_transformer_registration():
            import logging
            logging.getLogger("productivity_api").warning(
                "Custom transformer 'cap_and_dampen_study' may not be properly registered "
                "for joblib deserialization. Model loading might fail."
            )

        if not self.model_path.exists():
            self.pipeline = None
            self.load_error = (
                f"Model file not found at '{self.model_path}'. "
                "Place 'productivity_linear_model.joblib' inside the 'models/' directory."
            )
            return

        try:
            self.pipeline = joblib.load(self.model_path)
            self.load_error = None
        except Exception as exc:
            self.pipeline = None
            self.load_error = f"Failed to load joblib model: {exc}"

    @property
    def is_loaded(self) -> bool:
        return self.pipeline is not None

    def predict(self, payload: PredictionRequest) -> PredictionResponse:
        if not self.is_loaded:
            self.load()
        if not self.is_loaded:
            raise ModelNotLoadedError(self.load_error or "Model artifact is not loaded.")

        # At this point, pipeline is guaranteed to be loaded (not None)
        assert self.pipeline is not None

        row = {
            "sleep_hours": float(payload.sleep_hours),
            "study_hours_per_day": float(payload.study_hours_per_day),
            "stress_level": int(payload.stress_level),
            "phone_usage_hours": float(payload.phone_usage_hours),
            "focus_level_1_5": int(payload.focus_level_1_5),
        }
        input_df = pd.DataFrame([row], columns=FEATURE_COLUMNS)

        raw_pred = float(self.pipeline.predict(input_df)[0])
        clipped_score = clip_and_round_score(raw_pred)

        return PredictionResponse(productivity_score=clipped_score)


model_service = ProductivityModelService()


def get_model_service() -> ProductivityModelService:
    """
    FastAPI dependency provider for the model service.
    Returns the global singleton in production; tests can override this dependency.
    """
    return model_service
