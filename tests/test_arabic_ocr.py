"""Arabic scan -> Tesseract -> classification. Skipped without Tesseract `ara` and Arabic shaping."""
import io
import shutil
import subprocess

import pytest

from processing.analyzer import analyze
from scrapers.pdf_scraper import extract_pdf, ocr_available

LINES = ["إعلان توظيف بولاية تبسة", "رتبة مهندس دولة في الإعلام الآلي",
         "شهادة مهندس دولة أو ماستر في الإعلام الآلي", "عدد المناصب: 02"]


def arabic_font():
    if not (ocr_available() and shutil.which("fc-list")):
        return None
    langs = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True).stdout.split()
    fonts = subprocess.run(["fc-list", ":lang=ar", "file"], capture_output=True, text=True).stdout.split("\n")
    return fonts[0].split(":")[0].strip() if "ara" in langs and fonts[0] else None


def test_arabic_scanned_announcement():
    font_path = arabic_font()
    features = pytest.importorskip("PIL.features")
    if not font_path or not features.check("raqm"):
        pytest.skip("Arabic OCR prerequisites not available")
    from PIL import Image, ImageDraw, ImageFont
    image = Image.new("RGB", (1654, 800), "white")
    draw, font = ImageDraw.Draw(image), ImageFont.truetype(font_path, 44)
    for i, line in enumerate(LINES):
        draw.text((1550, 60 + 100 * i), line, font=font, fill="black", anchor="ra", direction="rtl")
    buffer = io.BytesIO()
    image.save(buffer, "PDF", resolution=200)
    text, method = extract_pdf(buffer.getvalue())
    ann = analyze("x", text, "u")
    assert method == "ocr" and ann.eligibility == "ELIGIBLE" and ann.positions == "2"
