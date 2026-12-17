"""Runtime settings, read from environment variables (and a local .env file)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def load_dotenv(path: str = ".env") -> None:
    """Load KEY=VALUE lines without overriding variables that are already set."""
    file = Path(path)
    if not file.exists():
        return
    for line in file.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


@dataclass
class Settings:
    token: str = ""
    chat_id: str = ""
    db_path: str = "data/state.db"
    reminder_days: list[int] = field(default_factory=lambda: [3, 1])
    max_age_days: int = 60
    max_items: int = 30
    ocr: bool = True
    timeout: int = 25
    delay: float = 2.0
    fail_alert_after: int = 4
    time_budget: int = 600      # seconds of article fetching per run; the rest waits


def load_settings() -> Settings:
    load_dotenv()
    env = os.environ.get
    return Settings(
        token=env("TELEGRAM_BOT_TOKEN", ""),
        chat_id=env("TELEGRAM_CHAT_ID", ""),
        db_path=env("DB_PATH") or "data/state.db",
        reminder_days=[int(x) for x in (env("REMINDER_DAYS") or "3,1").split(",") if x.strip()],
        max_age_days=int(env("MAX_AGE_DAYS") or 60),
        max_items=int(env("MAX_ITEMS_PER_SOURCE") or 30),
        ocr=(env("OCR_ENABLED") or "true").lower() == "true",
    )
