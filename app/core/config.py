"""Settings, read from environment variables with safe defaults for local use."""
from __future__ import annotations

import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
INSTANCE_DIR = ROOT / "instance"
MODELS_DIR = ROOT / "models"


def _secret() -> str:
    """JWT secret: env var, else a random one persisted in instance/ (never committed)."""
    if os.environ.get("SECRETARY_SECRET_KEY"):
        return os.environ["SECRETARY_SECRET_KEY"]
    INSTANCE_DIR.mkdir(exist_ok=True)
    path = INSTANCE_DIR / "secret_key"
    if not path.exists():
        path.write_text(secrets.token_urlsafe(48), encoding="utf-8")
    return path.read_text(encoding="utf-8").strip()


@dataclass(frozen=True)
class Settings:
    database_url: str = field(
        default_factory=lambda: os.environ.get(
            "SECRETARY_DATABASE_URL", f"sqlite:///{(INSTANCE_DIR / 'secretary.db').as_posix()}"
        )
    )
    clinic_file: Path = field(
        default_factory=lambda: Path(os.environ.get("SECRETARY_CLINIC_FILE", DATA_DIR / "clinic.yaml"))
    )
    secret_key: str = field(default_factory=_secret)
    token_minutes: int = 8 * 60
    api_url: str = field(default_factory=lambda: os.environ.get("SECRETARY_API_URL", "http://127.0.0.1:8000"))


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        INSTANCE_DIR.mkdir(exist_ok=True)
        _settings = Settings()
    return _settings
