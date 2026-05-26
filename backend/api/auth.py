"""Bearer-token guard for privileged routes.

The admin endpoints in `backend.api.routes.admin` shell out to `net user` /
psutil; the WebSocket in `backend.api.routes.websocket` streams the entire
live dashboard. Both must require a token in production.

Behavior:
- `GHOSTRANGER_ADMIN_TOKEN` env var holds the shared secret.
- If unset, `require_admin_token` rejects every call with HTTP 503 so the
  service fails closed instead of silently allowing anonymous access.
- WebSocket clients pass the token via the `token` query parameter (browser
  WebSocket API can't set custom headers).
"""
from __future__ import annotations

import hmac
import os

from fastapi import Header, HTTPException, status

_ENV_VAR = "GHOSTRANGER_ADMIN_TOKEN"


def _expected_token() -> str | None:
    raw = os.getenv(_ENV_VAR)
    return raw.strip() if raw and raw.strip() else None


def _check(provided: str | None) -> None:
    expected = _expected_token()
    if expected is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                f"{_ENV_VAR} is not configured. Privileged routes are disabled "
                "until an admin token is set in backend/.env."
            ),
        )
    if not provided or not hmac.compare_digest(provided, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing admin token.",
        )


def require_admin_token(authorization: str | None = Header(default=None)) -> None:
    """FastAPI dependency — call as `Depends(require_admin_token)`."""
    token: str | None = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(None, 1)[1].strip()
    _check(token)


def verify_ws_token(token: str | None) -> bool:
    """WebSocket helper — return True iff the token matches.

    Raises 503 if the env var is unset so the failure mode is identical to
    the HTTP guard above.
    """
    expected = _expected_token()
    if expected is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"{_ENV_VAR} is not configured.",
        )
    return bool(token) and hmac.compare_digest(token, expected)
