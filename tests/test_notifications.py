import datetime as dt

import pytest
import requests

from notifications import formatter, telegram_bot
from pipeline import flush
from processing.analyzer import analyze
from storage.database import Database
from tests.conftest import AR_TEXT, AR_TITLE


class Response:
    def __init__(self, status, data):
        self.status_code, self._data = status, data

    def json(self):
        return self._data


class Session:
    def __init__(self, *replies):
        self.replies, self.calls = list(replies), []

    def post(self, url, json, timeout):
        self.calls.append((url, json))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


def test_message_format():
    text = formatter.announcement(analyze(AR_TITLE, AR_TEXT, "https://x.test/a").__dict__)
    for part in ("إعلان توظيف جديد — ولاية تبسة", "المؤسسة", "عدد المناصب: 2", "2099-12-30", "https://x.test/a"):
        assert part in text
    empty = formatter.announcement(analyze(AR_TITLE, "مهندس دولة في الإعلام الآلي", "u").__dict__)
    assert "عدد المناصب: غير محدد" in empty and "الملفات: غير محدد" in empty


def test_retry_then_success(monkeypatch):
    monkeypatch.setattr(telegram_bot.time, "sleep", lambda _: None)
    session = Session(requests.ConnectionError(), Response(200, {"ok": True}))
    telegram_bot.Telegram("T", "1", session).send("hello")
    assert len(session.calls) == 2


def test_token_never_in_error(monkeypatch):
    monkeypatch.setattr(telegram_bot.time, "sleep", lambda _: None)
    session = Session(*[requests.ConnectionError("https://api.telegram.org/botSECRET123/x")] * 4)
    with pytest.raises(telegram_bot.TelegramError) as error:
        telegram_bot.Telegram("SECRET123", "1", session).send("hello")
    assert "SECRET123" not in str(error.value)


def test_long_message_is_split():
    session = Session(*[Response(200, {"ok": True})] * 3)
    telegram_bot.Telegram("T", "1", session).send("x" * 9000)
    assert [len(c[1]["text"]) for c in session.calls] == [4000, 4000, 1000]


def test_deadline_reminder_sent_once(settings):
    db, sent = Database(":memory:"), []
    ann = analyze(AR_TITLE, AR_TEXT, "u")
    ann.deadline = (dt.date.today() + dt.timedelta(2)).isoformat()
    db.mark_sent(db.add(ann.__dict__, "new"))
    for _ in range(2):
        flush(db, lambda t: sent.append(t) or True, settings)
    assert len(sent) == 1 and "تذكير" in sent[0]


def test_commands_only_from_owner():
    import main
    updates = {"ok": True, "result": [{"update_id": 1, "message": {"chat": {"id": 999}, "text": "/test"}},
                                      {"update_id": 2, "message": {"chat": {"id": 1}, "text": "/test"}}]}
    session = Session(Response(200, updates), Response(200, {"ok": True}))
    db = Database(":memory:")
    main.handle_commands(telegram_bot.Telegram("T", "1", session), db)
    assert len(session.calls) == 2 and db.meta("offset") == "3"
