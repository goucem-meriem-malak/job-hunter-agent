"""Official Telegram Bot API over HTTPS. The token is never logged."""
from __future__ import annotations

import logging
import time

import requests

log = logging.getLogger("telegram")


class TelegramError(Exception):
    pass


class Telegram:
    def __init__(self, token: str, chat_id: str, session: requests.Session | None = None) -> None:
        if not token or not chat_id:
            raise TelegramError("TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID must both be set")
        self._token, self.chat_id = token, str(chat_id)
        self.session = session or requests.Session()

    def _call(self, method: str, payload: dict) -> dict:
        error = "unknown"
        for attempt in range(4):
            wait = 2 ** attempt
            try:
                r = self.session.post(f"https://api.telegram.org/bot{self._token}/{method}",
                                      json=payload, timeout=30)
                data = r.json()
                if data.get("ok"):
                    return data
                error = f"HTTP {r.status_code}: {data.get('description', '')}"
                if r.status_code == 429:
                    wait = data.get("parameters", {}).get("retry_after", wait)
                elif r.status_code < 500:
                    break
            except (requests.RequestException, ValueError) as exc:
                error = type(exc).__name__          # str(exc) would contain the token
            if attempt < 3:
                time.sleep(min(wait, 60))
        raise TelegramError(f"{method} failed: {error}")

    def send(self, text: str) -> None:
        while text:
            cut = len(text) if len(text) <= 4000 else (text.rfind("\n", 0, 4000) + 1 or 4000)
            self._call("sendMessage", {"chat_id": self.chat_id, "text": text[:cut],
                                       "disable_web_page_preview": True})
            text = text[cut:]

    def updates(self, offset: int) -> list[dict]:
        return self._call("getUpdates", {"offset": offset, "timeout": 0}).get("result", [])
