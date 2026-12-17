"""Command line entry point."""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import pipeline
from config import Settings, load_settings
from notifications import formatter
from notifications.telegram_bot import Telegram, TelegramError
from processing.analyzer import analyze
from scrapers.base import Fetcher
from scrapers.pdf_scraper import extract_pdf
from sources.registry import SOURCES, enabled_sources
from storage.database import Database

log = logging.getLogger("main")
HELP = ("الأوامر:\n/status حالة المصادر\n/latest آخر الإعلانات\n/test رسالة تجريبية\n/help المساعدة\n"
        "الرد يصل مع الفحص المجدول التالي.")


def handle_commands(bot: Telegram, db: Database) -> None:
    """Answer commands queued since the last run, only from the configured chat."""
    for update in bot.updates(int(db.meta("offset", "0"))):
        db.set_meta("offset", str(update["update_id"] + 1))
        message = update.get("message", {})
        if str(message.get("chat", {}).get("id")) != bot.chat_id:
            continue
        command = (message.get("text") or "").split("@")[0].strip().lower()
        if command in ("/start", "/help"):
            bot.send(HELP)
        elif command == "/test":
            bot.send("✅ البوت يعمل")
        elif command == "/status":
            bot.send(formatter.summary([], db.sources(), db.meta("last_run")))
        elif command == "/latest":
            items = [d for _, d in db.all(5)]
            bot.send("\n\n".join(f"{formatter.STATUS[d['eligibility']]}\n{d['title']}\n{d['url']}" for d in items)
                     or "لا توجد إعلانات محفوظة بعد")


def run(settings: Settings, dry_run: bool) -> int:
    db = Database(":memory:" if dry_run else settings.db_path)
    bot = None
    if not dry_run:
        try:
            bot = Telegram(settings.token, settings.chat_id)
        except TelegramError as exc:
            log.error("%s", exc)
            return 2
    failures = []

    def notify(text: str) -> bool:
        if bot is None:
            print(text, end="\n" + "-" * 60 + "\n")
            return True
        try:
            bot.send(text)
            return True
        except TelegramError as exc:
            log.error("%s", exc)
            failures.append(exc)
            return False

    sources = enabled_sources()
    stats = pipeline.scan(db, sources, Fetcher(settings.timeout, settings.delay), settings, notify)
    pipeline.flush(db, notify, settings)
    if bot:
        try:
            handle_commands(bot, db)
        except TelegramError as exc:
            log.warning("%s", exc)
        pipeline.daily_summary(db, notify)
    healthy = sum(1 for s in db.sources() if not s["failures"])
    log.info("done: %s; sources ok %d/%d", stats, healthy, len(sources))
    db.close()
    return 1 if failures or healthy == 0 else 0


def probe(settings: Settings) -> int:
    """Really contact every automated source and report what works."""
    fetcher = Fetcher(settings.timeout, settings.delay, retries=2)
    working = 0
    for source in enabled_sources():
        try:
            count = len(pipeline.list_links(source, fetcher))
            working += bool(count)
            print(f"{'OK   ' if count else 'EMPTY'} {source.id}: {count} candidate links")
        except Exception as exc:
            print(f"FAIL  {source.id}: {exc}")
    print(f"{working}/{len(enabled_sources())} sources returned links")
    return 0 if working else 1


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):     # Arabic output on Windows consoles
            stream.reconfigure(encoding="utf-8", errors="replace")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    parser = argparse.ArgumentParser(description="Tébessa public-sector job monitor")
    sub = parser.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="one monitoring cycle")
    r.add_argument("--dry-run", action="store_true", help="print messages, save nothing, send nothing")
    for name in ("probe", "test-telegram", "status", "sources", "summary"):
        sub.add_parser(name)
    c = sub.add_parser("classify", help="analyse a local .txt or .pdf file")
    c.add_argument("file")
    args = parser.parse_args(argv)
    settings = load_settings()

    if args.cmd == "run":
        return run(settings, args.dry_run)
    if args.cmd == "probe":
        return probe(settings)
    if args.cmd == "sources":
        for s in SOURCES:
            print(f"{s.priority} {'on ' if s.enabled else 'off'} {s.id:20} {s.research_status:12} {s.url}")
    elif args.cmd == "classify":
        path = Path(args.file)
        text = extract_pdf(path.read_bytes(), settings.ocr)[0] if path.suffix.lower() == ".pdf" \
            else path.read_text(encoding="utf-8-sig")
        ann = analyze(text.strip().split("\n")[0], text, path.name)
        print(formatter.announcement(ann.__dict__) if ann else "Not relevant (no IT grade, or outside Tébessa).")
    elif args.cmd == "status":
        db = Database(settings.db_path)
        for s in db.sources():
            print(f"{s['id']:20} failures={s['failures']} links={s['links']} last_ok={s['last_success']} {s['last_error']}")
        print(f"announcements stored: {len(db.all())}, last run: {db.meta('last_run') or 'never'}")
    else:
        try:
            bot = Telegram(settings.token, settings.chat_id)
            if args.cmd == "test-telegram":
                sample = analyze("إعلان تجريبي - مديرية اختبارية بولاية تبسة",
                                 "مهندس دولة في الإعلام الآلي\nالحائزون على شهادة مهندس دولة أو ماستر في الإعلام الآلي.",
                                 "https://example.org/test")
                bot.send("🧪 رسالة تجريبية — ليست إعلاناً حقيقياً\n\n" + formatter.announcement(sample.__dict__))
                print("Test message sent.")
            else:
                db = Database(settings.db_path)
                pipeline.daily_summary(db, lambda t: (bot.send(t), True)[1], force=True)
                db.close()
                print("Summary sent.")
        except TelegramError as exc:
            print(f"Telegram error: {exc}")
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
