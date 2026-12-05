"""Application configuration using Pydantic Settings.

Provides typed, validated configuration with environment variable support.
"""
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Model configuration
    model_path: str = Field(
        default="models/productivity_linear_model.joblib",
        description="Path to the joblib model file",
    )

    # API Key for /predict endpoint protection
    api_key: str = Field(
        default="",
        description="API key for protecting /predict endpoint. Empty = protection disabled.",
    )

    # CORS configuration
    cors_origins: list[str] = Field(
        default_factory=lambda: ["*"],
        description="Allowed CORS origins. Use specific origins in production.",
    )

    # Vercel detection (set automatically by Vercel)
    vercel: str = Field(
        default="",
        description="Set to '1' when running on Vercel (auto-detected)",
    )


# Global settings instance
settings = Settings()
