"""PDF and OCR tests use files generated on the fly; HTML/RSS tests use samples."""
import io

import pytest

from pipeline import read_announcement
from processing.analyzer import analyze
from scrapers.base import Fetcher, FetchError
from scrapers.html_scraper import Link, canonical_url, parse_article, parse_listing
from scrapers.pdf_scraper import extract_pdf, ocr_available
from scrapers.rss_scraper import parse_feed
from sources.registry import Source
from tests.conftest import FakeFetcher, listing, page

FRENCH = ["Avis de recrutement - Wilaya de Tebessa", "Grade : Ingenieur d'Etat en informatique",
          "Titulaires d'un diplome de master en informatique.", "Nombre de postes : 2"]


def text_pdf(lines):
    canvas = pytest.importorskip("reportlab.pdfgen.canvas")
    buffer = io.BytesIO()
    doc = canvas.Canvas(buffer)
    for i, line in enumerate(lines):
        doc.drawString(50, 780 - 20 * i, line)
    doc.save()
    return buffer.getvalue()


def scanned_pdf(lines):
    image_mod = pytest.importorskip("PIL.Image")
    from PIL import ImageDraw, ImageFont
    image = image_mod.new("RGB", (1654, 800), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=40)
    for i, line in enumerate(lines):
        draw.text((80, 80 + 80 * i), line, fill="black", font=font)
    buffer = io.BytesIO()
    image.save(buffer, "PDF", resolution=200)
    return buffer.getvalue()


def test_listing_filters_noise():
    html = listing(("/a", "إعلان توظيف مهندس دولة بتبسة"), ("/b", "نتائج مسابقة التوظيف بتبسة"),
                   ("https://other.test/c", "إعلان توظيف خارج الموقع"), ("/category/x", "مسابقات التوظيف العمومي"))
    assert [l.url for l in parse_listing(html, "https://s.test/")] == ["https://s.test/a"]


def test_article_drops_menus_and_related():
    art = parse_article(page("عنوان", "متن الإعلان"), "https://s.test/a")
    assert art.text == "متن الإعلان"


def test_canonical_url():
    assert canonical_url("HTTPS://X.test/a/?utm_source=f#top") == "https://x.test/a"


def test_feed():
    feed = b"<rss><channel><item><title>T</title><link>https://s.test/1</link></item></channel></rss>"
    assert parse_feed(feed)[0].url == "https://s.test/1"
    with pytest.raises(ValueError):
        parse_feed(b"<!DOCTYPE rss><rss/>")


def test_pdf_text():
    text, method = extract_pdf(text_pdf(FRENCH))
    assert method == "text" and analyze("x", text, "u").eligibility == "ELIGIBLE"


@pytest.mark.skipif(not ocr_available(), reason="tesseract/poppler not installed")
def test_ocr_french_scan():
    text, method = extract_pdf(scanned_pdf(FRENCH))
    assert method == "ocr" and "informatique" in text.lower()


def test_broken_pdf_does_not_raise():
    assert extract_pdf(b"%PDF-garbage")[1] == "none"


def test_attached_pdf_is_read(settings):
    html = page("Avis de recrutement Tebessa", "Voir l'avis joint").replace(
        b"<p>", b'<a href="/avis.pdf">PDF</a><p>', 1)
    fetcher = FakeFetcher({"https://s.test/a": html, "https://s.test/avis.pdf": text_pdf(FRENCH)})
    source = Source("s", "s", "https://s.test/", "html", True, "tebessa", "fr", 1, "page-read")
    ann = read_announcement(Link("https://s.test/a", "t"), source, fetcher, settings)
    assert ann.pdf_url.endswith("avis.pdf") and ann.positions == "2"


class Reply:
    def __init__(self, status, text=""):
        self.status_code, self.text, self.headers = status, text, {}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def iter_content(self, _):
        yield self.text.encode()


class Web:
    def __init__(self, robots, replies=()):
        self.headers, self.robots, self.replies = {}, robots, list(replies)

    def get(self, url, **kwargs):
        return self.robots if url.endswith("robots.txt") else self.replies.pop(0)


def test_robots_respected():
    with pytest.raises(FetchError, match="disallowed"):
        Fetcher(delay=0, session=Web(Reply(200, "User-agent: *\nDisallow: /"))).get("https://s.test/a")
    with pytest.raises(FetchError, match="unreachable"):
        Fetcher(delay=0, session=Web(Reply(503))).get("https://s.test/a")


def test_retry_on_server_error():
    web = Web(Reply(404), [Reply(503), Reply(200, "ok")])
    assert Fetcher(delay=0, session=web).get("https://s.test/a")[0] == b"ok"


def test_failed_attachment_is_retried(settings):
    html = page("Avis", "Voir l'avis joint").replace(b"<p>", b'<a href="/x.pdf">PDF</a><p>', 1)
    source = Source("s", "s", "https://s.test/", "html", True, "tebessa", "fr", 1, "page-read")
    with pytest.raises(RuntimeError):
        read_announcement(Link("https://s.test/a", "t"), source, FakeFetcher({"https://s.test/a": html}), settings)


def test_page_builder_content_survives_noise_filter():
    html = ('<div class="entry-content"><div class="elementor-widget"><p>مهندس دولة في الإعلام الآلي بولاية تبسة</p>'
            '</div><div class="share">x</div></div>').encode()
    assert "مهندس" in parse_article(html, "https://s.test/a").text
