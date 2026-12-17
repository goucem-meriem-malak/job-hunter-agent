"""Shared fakes. All announcements here are invented samples, not real ones."""
import pytest

from config import Settings
from scrapers.base import FetchError

AR_TITLE = "إعلان عن مسابقة توظيف بمديرية اختبارية لولاية تبسة"
AR_TEXT = """تعلن المديرية عن فتح مسابقة توظيف على أساس الشهادة.
رتبة مهندس دولة في الإعلام الآلي
من بين المترشحين الحائزين على شهادة مهندس دولة أو ماستر في الإعلام الآلي أو شهادة معادلة لها.
عدد المناصب: 02
ملف الترشح
طلب خطي
آخر أجل لإيداع الملفات 30/12/2099
"""


def page(title: str, body: str, published: str = "") -> bytes:
    meta = f'<meta property="article:published_time" content="{published}">' if published else ""
    paragraphs = "".join(f"<p>{line}</p>" for line in body.split("\n"))
    return (f"<html><head>{meta}</head><body><nav>تبسة</nav><h1>{title}</h1>"
            f'<div class="entry-content">{paragraphs}<div class="related">مقالات تبسة</div></div>'
            "</body></html>").encode()


def listing(*items: tuple[str, str]) -> bytes:
    links = "".join(f'<a href="{url}">{title}</a>' for url, title in items)
    return f"<html><body>{links}</body></html>".encode()


class FakeFetcher:
    def __init__(self, pages: dict[str, bytes]):
        self.pages = pages

    def get(self, url):
        if url not in self.pages:
            raise FetchError("HTTP 404")
        body = self.pages[url]
        return body, "application/pdf" if body.startswith(b"%PDF-") else "text/html; charset=utf-8"


@pytest.fixture
def settings():
    return Settings(ocr=True, delay=0)
