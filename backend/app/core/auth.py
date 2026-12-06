"""Local operator-token authentication for administrative API endpoints."""

import hmac

from fastapi import Depends, Header, HTTPException, status

from backend.app.core.config import Settings, settings as default_settings

_PLACEHOLDER_ADMIN_TOKENS = {
    "",
    "your_admin_operator_token_here",
}


def get_app_settings() -> Settings:
    """FastAPI dependency returning application settings (overridable in tests)."""
    return default_settings


def _extract_token(
    authorization: str | None,
    x_admin_token: str | None,
) -> str | None:
    """Extract bearer or X-Admin-Token header value."""
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    if x_admin_token:
        return x_admin_token.strip()
    return None


def require_admin_token(
    authorization: str | None = Header(default=None),
    x_admin_token: str | None = Header(default=None),
    app_settings: Settings = Depends(get_app_settings),
) -> str:
    """Enforce constant-time operator token authentication on admin routes."""
    expected = app_settings.admin_token.strip()
    if expected in _PLACEHOLDER_ADMIN_TOKENS:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Administrative authentication is not configured on the server.",
        )

    provided = _extract_token(authorization, x_admin_token)
    if not provided or not hmac.compare_digest(provided, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing operator authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return provided
