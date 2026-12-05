from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class PredictionRequest(BaseModel):
    """
    Input schema matching the exact 5 features used to train `final_model` in the notebook:
    ["sleep_hours", "study_hours_per_day", "stress_level", "phone_usage_hours", "focus_level_1_5"]
    """

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "example": {
                "sleep_hours": 8.0,
                "study_hours_per_day": 6.0,
                "stress_level": 3,
                "phone_usage_hours": 2.0,
                "focus_level_1_5": 5,
            }
        },
    )

    sleep_hours: float = Field(
        ...,
        ge=0.0,
        le=24.0,
        allow_inf_nan=False,
        description="Daily sleep duration in hours (0 to 24).",
    )
    study_hours_per_day: float = Field(
        ...,
        ge=0.0,
        le=24.0,
        allow_inf_nan=False,
        description="Daily study duration in hours (0 to 24).",
    )
    stress_level: int = Field(
        ...,
        ge=1,
        le=5,
        description="Stress level on the 1-5 scale used in model training.",
    )
    phone_usage_hours: float = Field(
        ...,
        ge=0.0,
        le=24.0,
        allow_inf_nan=False,
        description="Daily phone usage duration in hours (0 to 24).",
    )
    focus_level_1_5: int = Field(
        ...,
        ge=1,
        le=5,
        description="Focus level bucket on the 1-5 scale used in model training.",
    )

    @field_validator(
        "sleep_hours", "study_hours_per_day", "stress_level",
        "phone_usage_hours", "focus_level_1_5", mode="before",
    )
    @classmethod
    def _reject_strings_and_booleans(cls, value: Any) -> Any:
        # Pydantic's lax mode would silently turn "7.5" or true into numbers.
        if isinstance(value, bool | str):
            raise ValueError("must be a JSON number (not a string or boolean)")
        return value


class PredictionResponse(BaseModel):
    productivity_score: int = Field(
        ...,
        ge=0,
        le=100,
        description="Final productivity score clipped to [0, 100] and rounded to the nearest integer.",
    )


class HealthResponse(BaseModel):
    status: str
    model_loaded: bool
    expected_features: list[str]
    message: str | None = None
