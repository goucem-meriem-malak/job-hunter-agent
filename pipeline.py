"""One monitoring cycle: fetch, analyse, deduplicate, store, notify."""
from __future__ import annotations

import datetime as dt
import hashlib
import logging
import time

from config import Settings
from notifications import formatter
from processing.analyzer import Announcement, analyze
from processing.classifier import parse_date
from processing.deduplication import is_duplicate
from scrapers.base import Fetcher
from scrapers.html_scraper import canonical_url, parse_article, parse_listing
from scrapers.pdf_scraper import extract_pdf
from scrapers.rss_scraper import parse_feed
from sources.registry import Source
from storage.database import Database

log = logging.getLogger("pipeline")
RECHECK_HOURS = 20


def list_links(source: Source, fetcher: Fetcher):
    body, _ = fetcher.get(source.url)
    return parse_feed(body) if source.kind == "rss" else parse_listing(body, source.url)


def read_announcement(link, source: Source, fetcher: Fetcher, settings: Settings) -> Announcement | None:
    """Fetch one page or PDF (plus attached PDFs) and analyse it."""
    body, ctype = fetcher.get(link.url)
    pdf_url, pdf_hash, used_ocr = "", "", False
    if "pdf" in ctype or body[:5] == b"%PDF-":
        text, method = extract_pdf(body, settings.ocr)
        title, published = link.title, ""
        pdf_url, pdf_hash, used_ocr = link.url, hashlib.sha256(body).hexdigest(), method == "ocr"
    else:
        art = parse_article(body, link.url)
        title, text, published = art.title or link.title, art.text, art.published
        pdf_failed = False
        for candidate in art.pdf_links:
            try:
                data, _ = fetcher.get(candidate)
            except Exception as exc:
                log.warning("PDF skipped (%s)", exc)
                pdf_failed = True
                continue
            extra, method = extract_pdf(data, settings.ocr)
            # Only PDFs that talk about the grade: sites also attach blank application forms.
            if analyze(title, extra, link.url, published):
                text += "\n" + extra
                pdf_url, pdf_hash = candidate, hashlib.sha256(data).hexdigest()
                used_ocr = method == "ocr"
                break
    ann = analyze(title, text, link.url, published)
    if ann is None and not (pdf_url or "pdf" in ctype) and pdf_failed:
        raise RuntimeError("attached PDF unavailable; will retry next run")
    if ann:
        ann.pdf_url, ann.pdf_hash, ann.used_ocr = pdf_url, pdf_hash, used_ocr
        ann.official, ann.links = source.official, [link.url]
    return ann


def _stale(ann: Announcement, settings: Settings, today: dt.date) -> bool:
    if ann.deadline and ann.deadline_kind == "stated" and ann.deadline < today.isoformat():
        return True
    pub = parse_date(ann.published)
    return bool(pub and (today - pub).days > settings.max_age_days)


def record(db: Database, ann: Announcement, key: str, settings: Settings, today: dt.date) -> str:
    """Store an analysed announcement. Returns new | duplicate | updated | unchanged."""
    data = {**ann.__dict__}
    known = db.url(key)
    if known and known["ann_id"]:
        ann_id = known["ann_id"]
        if known["fingerprint"] == ann.fingerprint():
            db.set_url(key, ann_id, ann.fingerprint())
            return "unchanged"
        old = db.get(ann_id)
        data["links"] = sorted(set(old.get("links", []) + ann.links))
        db.update(ann_id, data, pending="update")
        db.set_url(key, ann_id, ann.fingerprint())
        return "updated"
    for row, old in db.all():
        if is_duplicate(data, old):
            merged = dict(old)
            merged["links"] = list(dict.fromkeys(old.get("links", []) + ann.links))
            for name in ("deadline", "deadline_kind", "positions", "pdf_url", "pdf_hash", "published"):
                merged[name] = old.get(name) or data.get(name)
            pending = None
            if ann.official and not old.get("official"):
                merged.update({k: v for k, v in data.items() if v and k != "links"})
                if ann.fingerprint() != _fingerprint(old):
                    pending = "update"
            db.update(row["id"], merged, pending=pending)
            db.set_url(key, row["id"], ann.fingerprint())
            return "duplicate"
    ann_id = db.add(data, None if _stale(ann, settings, today) else "new")
    db.set_url(key, ann_id, ann.fingerprint())
    return "new"


def _fingerprint(data: dict) -> str:
    return Announcement(**data).fingerprint()


def _needs_fetch(db: Database, key: str, settings: Settings) -> bool:
    row = db.url(key)
    if row is None:
        return True
    age = dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(row["checked_at"])
    if not row["ann_id"] or age < dt.timedelta(hours=RECHECK_HOURS):
        return False
    first = parse_date(db.get(row["ann_id"]).get("published", ""))
    return first is None or (dt.date.today() - first).days <= settings.max_age_days


def scan(db: Database, sources: list[Source], fetcher: Fetcher, settings: Settings, notify) -> dict[str, int]:
    stats = {"new": 0, "duplicate": 0, "updated": 0, "unchanged": 0, "errors": 0}
    today = dt.date.today()
    stop_at = time.monotonic() + settings.time_budget
    for source in sources:
        try:
            links = list_links(source, fetcher)
        except Exception as exc:                  # one bad source never stops the others
            log.warning("source %s failed: %s", source.id, exc)
            row = db.source_result(source.id, error=str(exc)[:150] or type(exc).__name__)
            stats["errors"] += 1
            if row["failures"] >= settings.fail_alert_after and not row["alerted"]:
                if notify(f"🛠 المصدر {source.name} متعطل منذ {row['failures']} محاولات: {row['last_error']}"):
                    db.set_alerted(source.id, 1)
            continue
        row = db.source_result(source.id, links=len(links))
        if row["alerted"] and notify(f"🟢 عاد المصدر {source.name} إلى العمل"):
            db.set_alerted(source.id, 0)
        log.info("source %s: %d candidate links", source.id, len(links))
        budget = settings.max_items
        for link in links:
            key = canonical_url(link.url)
            if budget <= 0 or time.monotonic() > stop_at or not _needs_fetch(db, key, settings):
                continue
            budget -= 1
            try:
                ann = read_announcement(link, source, fetcher, settings)
                if ann is None:
                    known = db.url(key)
                    db.set_url(key, known["ann_id"] if known else None, known["fingerprint"] if known else "")
                    continue
                stats[record(db, ann, key, settings, today)] += 1
            except Exception as exc:
                log.warning("item failed in %s: %s: %s", source.id, type(exc).__name__, exc)
                stats["errors"] += 1
    db.set_meta("last_run", dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"))
    return stats


def flush(db: Database, notify, settings: Settings, today: dt.date | None = None) -> None:
    """Send pending notifications and deadline reminders. Unsent items stay pending."""
    today = today or dt.date.today()
    for row, data in reversed(db.all()):
        if row["pending"]:
            if notify(formatter.announcement(data, update=row["pending"] == "update" and bool(row["notified_at"]))):
                db.mark_sent(row["id"])
        elif row["notified_at"] and data.get("deadline") and data["eligibility"] != "NOT_ELIGIBLE":
            days = (dt.date.fromisoformat(data["deadline"]) - today).days
            done = set(row["reminded"].split(","))
            due = [d for d in settings.reminder_days if 0 <= days <= d and f"{data['deadline']}:{d}" not in done]
            if due and notify(formatter.reminder(data, days)):
                done |= {f"{data['deadline']}:{d}" for d in due}
                db.mark_reminded(row["id"], ",".join(sorted(done - {""})))


def daily_summary(db: Database, notify, force: bool = False) -> None:
    now = dt.datetime.now(dt.timezone.utc)
    if not force and (now.hour < 6 or db.meta("summary_day") == now.date().isoformat()):
        return
    since = (now - dt.timedelta(days=1)).isoformat()
    items = [d for r, d in db.all() if r["first_seen"] >= since]
    if notify(formatter.summary(items, db.sources(), db.meta("last_run"))):
        db.set_meta("summary_day", now.date().isoformat())
