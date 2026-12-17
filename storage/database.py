"""SQLite persistence."""
from __future__ import annotations

import datetime as dt
import json
import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS announcements(
  id INTEGER PRIMARY KEY, data TEXT NOT NULL, first_seen TEXT NOT NULL,
  pending TEXT, notified_at TEXT, reminded TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS urls(
  url TEXT PRIMARY KEY, ann_id INTEGER, fingerprint TEXT, checked_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sources(
  id TEXT PRIMARY KEY, last_success TEXT, last_attempt TEXT, failures INTEGER DEFAULT 0,
  last_error TEXT, links INTEGER DEFAULT 0, alerted INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);
"""


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


class Database:
    def __init__(self, path: str) -> None:
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def close(self) -> None:
        self.db.commit()
        self.db.close()

    def url(self, url: str) -> sqlite3.Row | None:
        return self.db.execute("SELECT * FROM urls WHERE url=?", (url,)).fetchone()

    def set_url(self, url: str, ann_id: int | None, fingerprint: str = "") -> None:
        self.db.execute("INSERT OR REPLACE INTO urls VALUES(?,?,?,?)", (url, ann_id, fingerprint, now()))
        self.db.commit()

    def add(self, data: dict, pending: str | None) -> int:
        cur = self.db.execute("INSERT INTO announcements(data,first_seen,pending) VALUES(?,?,?)",
                              (json.dumps(data, ensure_ascii=False), now(), pending))
        self.db.commit()
        return int(cur.lastrowid)

    def get(self, ann_id: int) -> dict:
        row = self.db.execute("SELECT data FROM announcements WHERE id=?", (ann_id,)).fetchone()
        return json.loads(row["data"])

    def update(self, ann_id: int, data: dict, pending: str | None = None) -> None:
        self.db.execute("UPDATE announcements SET data=?, pending=COALESCE(?,pending) WHERE id=?",
                        (json.dumps(data, ensure_ascii=False), pending, ann_id))
        self.db.commit()

    def all(self, limit: int = 500) -> list[tuple[sqlite3.Row, dict]]:
        rows = self.db.execute("SELECT * FROM announcements ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [(r, json.loads(r["data"])) for r in rows]

    def mark_sent(self, ann_id: int) -> None:
        self.db.execute("UPDATE announcements SET pending=NULL, notified_at=? WHERE id=?", (now(), ann_id))
        self.db.commit()

    def mark_reminded(self, ann_id: int, value: str) -> None:
        self.db.execute("UPDATE announcements SET reminded=? WHERE id=?", (value, ann_id))
        self.db.commit()

    def source_result(self, source_id: str, error: str = "", links: int = 0) -> sqlite3.Row:
        self.db.execute("INSERT OR IGNORE INTO sources(id) VALUES(?)", (source_id,))
        if error:
            self.db.execute("UPDATE sources SET failures=failures+1,last_error=?,last_attempt=? WHERE id=?",
                            (error, now(), source_id))
        else:
            self.db.execute("UPDATE sources SET failures=0,last_error='',links=?,last_success=?,last_attempt=? "
                            "WHERE id=?", (links, now(), now(), source_id))
        self.db.commit()
        return self.db.execute("SELECT * FROM sources WHERE id=?", (source_id,)).fetchone()

    def set_alerted(self, source_id: str, value: int) -> None:
        self.db.execute("UPDATE sources SET alerted=? WHERE id=?", (value, source_id))
        self.db.commit()

    def sources(self) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM sources ORDER BY id").fetchall()

    def meta(self, key: str, default: str = "") -> str:
        row = self.db.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default

    def set_meta(self, key: str, value: str) -> None:
        self.db.execute("INSERT OR REPLACE INTO meta VALUES(?,?)", (key, value))
        self.db.commit()
