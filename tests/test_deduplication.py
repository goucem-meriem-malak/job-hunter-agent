"""Mock integration tests: full pipeline with fake HTTP and fake Telegram."""
from pipeline import flush, scan
from sources.registry import Source
from storage.database import Database
from tests.conftest import AR_TEXT, AR_TITLE, FakeFetcher, listing, page


def src(name):
    return Source(name, name, f"https://{name}.test/", "html", False, "tebessa", "ar", 1, "page-read")


A, B = "https://a.test/post-1", "https://b.test/post-9"


def pages(text_a=AR_TEXT):
    return {"https://a.test/": listing((A, AR_TITLE)), "https://b.test/": listing((B, AR_TITLE)),
            A: page(AR_TITLE, text_a), B: page(AR_TITLE, AR_TEXT)}


def cycle(db, fetched, settings, sent, sources=("a", "b")):
    notify = lambda t: sent.append(t) or True
    stats = scan(db, [src(s) for s in sources], FakeFetcher(fetched), settings, notify)
    flush(db, notify, settings)
    return stats


def test_same_announcement_from_two_sites_sent_once(settings):
    db, sent = Database(":memory:"), []
    stats = cycle(db, pages(), settings, sent)
    cycle(db, pages(), settings, sent)
    assert (stats["new"], stats["duplicate"], len(sent)) == (1, 1, 1)
    assert B in db.all()[0][1]["links"]


def test_update_is_notified(settings):
    db, sent = Database(":memory:"), []
    cycle(db, pages(), settings, sent, ("a",))
    db.db.execute("UPDATE urls SET checked_at='2000-01-01T00:00:00+00:00'")
    cycle(db, pages(AR_TEXT.replace("30/12/2099", "15/01/2100")), settings, sent, ("a",))
    assert len(sent) == 2 and "تحديث" in sent[1] and "2100-01-15" in sent[1]


def test_failed_source_does_not_stop_the_run(settings):
    db, sent = Database(":memory:"), []
    stats = cycle(db, pages(), settings, sent, ("broken", "a"))
    assert (stats["errors"], stats["new"], len(sent)) == (1, 1, 1)


def test_source_alert_once_then_recovery(settings):
    db, sent = Database(":memory:"), []
    for _ in range(6):
        cycle(db, {}, settings, sent, ("a",))
    cycle(db, pages(), settings, sent, ("a",))
    assert sum("متعطل" in m for m in sent) == 1 and sum("عاد المصدر" in m for m in sent) == 1


def test_failed_delivery_is_retried(settings):
    db, sent = Database(":memory:"), []
    scan(db, [src("a")], FakeFetcher(pages()), settings, lambda t: True)
    flush(db, lambda t: False, settings)
    flush(db, lambda t: sent.append(t) or True, settings)
    assert len(sent) == 1


def test_old_announcement_stored_silently(settings):
    db, sent = Database(":memory:"), []
    fetched = pages()
    fetched[A] = page(AR_TITLE, AR_TEXT, "2020-01-01T00:00:00")
    cycle(db, fetched, settings, sent, ("a",))
    assert sent == [] and len(db.all()) == 1


def test_state_persists_between_runs(settings, tmp_path):
    path, sent = str(tmp_path / "state.db"), []
    for _ in range(2):
        db = Database(path)
        cycle(db, pages(), settings, sent)
        db.close()
    assert len(sent) == 1
