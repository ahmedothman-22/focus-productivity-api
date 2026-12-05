"""Optional API-key protection for the prediction endpoint.
* The key is read from the `API_KEY` environment variable on EVERY request (not at import time),
  so changing the env var / test monkeypatching takes effect immediately.
* If `API_KEY` is unset or empty, protection is OFF (local runs and tests need no header).
* Clients send the key in the `X-API-Key` header.
* Call `validate_api_key_config()` at startup to fail fast if API_KEY is missing in production.
"""
import os
import secrets

from fastapi import HTTPException, Security, status
from fastapi.security import APIKeyHeader

# auto_error=False -> we raise our own 401 (same JSON shape as the other HTTPException errors),
# while Swagger UI still shows the "Authorize" button because the scheme is registered.
api_key_header = APIKeyHeader(
    name="X-API-Key",
    auto_error=False,
    description="API key. Only enforced when the API_KEY environment variable is set on the server.",
)


def is_api_key_valid(provided: str | None, expected: str) -> bool:
    """Constant-time comparison. Compares bytes because secrets.compare_digest raises
    TypeError for non-ASCII `str`, which would turn a bad header into a 500."""
    if provided is None:
        return False
    return secrets.compare_digest(provided.encode("utf-8"), expected.encode("utf-8"))


def require_api_key(provided: str | None = Security(api_key_header)) -> None:
    """FastAPI dependency: passes when protection is off or the header matches API_KEY."""
    expected = os.getenv("API_KEY", "").strip()
    if not expected:
        return  # protection disabled (unset or empty API_KEY)
    if not is_api_key_valid(provided, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key.",
            headers={"WWW-Authenticate": "ApiKey"},
        )


def validate_api_key_config(require_in_production: bool = True) -> None:
    """
    Validate API_KEY configuration at startup.

    Args:
        require_in_production: If True, raise an error when API_KEY is not set
            and we appear to be in a production environment (VERCEL env var set).
            If False, only warn (current behavior).

    Raises:
        RuntimeError: If API_KEY is required but not configured.
    """
    api_key = os.getenv("API_KEY", "").strip()
    is_vercel = os.getenv("VERCEL") == "1"

    if not api_key and require_in_production and is_vercel:
        raise RuntimeError(
            "API_KEY environment variable is not set. "
            "In production (Vercel), API_KEY must be configured to protect the /predict endpoint. "
            "Set API_KEY in Vercel Project Settings -> Environment Variables and redeploy."
        )
    elif not api_key and is_vercel:
        # Log warning but don't fail - for backward compatibility
        import logging
        logging.getLogger("productivity_api").warning(
            "API_KEY not set on Vercel - /predict endpoint is UNPROTECTED. "
            "Set API_KEY in Vercel Environment Variables to enable protection."
        )
