import os
import logging
from pathlib import Path

try:
    from dotenv import load_dotenv
    _HAS_DOTENV = True
except ImportError:
    _HAS_DOTENV = False

log = logging.getLogger("ghostranger.env")

def load_env_files() -> list[str]:
    """Load .env from project root + backend/.env + cwd if present. Return loaded paths."""
    if not _HAS_DOTENV:
        return []
    loaded = []
    candidates = [
        Path.cwd() / ".env",
        Path(__file__).parent.parent.parent.parent / ".env",  # project root (up from backend/services/providers)
        Path(__file__).parent.parent.parent / ".env",  # backend/.env
    ]
    for p in candidates:
        try:
            if p.exists() and str(p) not in loaded:
                load_dotenv(dotenv_path=p, override=False)
                loaded.append(str(p))
                log.info(f"Loaded env file: {p}")
        except Exception as e:
            log.warning(f"Failed to load env file {p}: {e}")
            continue
    return loaded
