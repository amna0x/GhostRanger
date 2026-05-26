"""Top-level launcher. Real app: backend.main:app.

Run via:
    uvicorn backend.main:app --reload --port 8000
or:
    python main.py
"""
from __future__ import annotations

from backend.main import app  # noqa: F401  (re-export so `uvicorn main:app` also works)


def _serve() -> None:
    import os

    import uvicorn

    # Bind localhost by default — the admin API runs elevated and must not
    # face the LAN. Override with GHOSTRANGER_BIND=0.0.0.0 only for trusted
    # deployments behind an authenticating reverse proxy.
    host = os.getenv("GHOSTRANGER_BIND", "127.0.0.1")
    uvicorn.run("backend.main:app", host=host, port=8000, reload=False)


if __name__ == "__main__":
    _serve()
