"""PDF text extraction with Tesseract OCR fallback for scanned documents."""
from __future__ import annotations

import io
import logging
import shutil
import subprocess
import tempfile
import unicodedata
from pathlib import Path

import pdfplumber

log = logging.getLogger("pdf")
MAX_PAGES = 12


def ocr_available() -> bool:
    return bool(shutil.which("tesseract") and shutil.which("pdftoppm"))


def _ocr(data: bytes) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        pdf = Path(tmp, "in.pdf")
        pdf.write_bytes(data)
        subprocess.run(["pdftoppm", "-r", "200", "-l", "6", "-png", str(pdf), f"{tmp}/p"],
                       check=True, timeout=120, capture_output=True)
        pages = []
        for image in sorted(Path(tmp).glob("p*.png")):
            run = subprocess.run(["tesseract", str(image), "stdout", "-l", "ara+fra"],
                                 check=True, timeout=120, capture_output=True)
            pages.append(run.stdout.decode("utf-8", "replace"))
        return "\n".join(pages)


def _poppler_text(data: bytes) -> str:
    """pdftotext keeps Arabic in logical order far better than pdfplumber."""
    if not shutil.which("pdftotext"):
        return ""
    run = subprocess.run(["pdftotext", "-enc", "UTF-8", "-", "-"], input=data,
                         capture_output=True, timeout=60)
    return run.stdout.decode("utf-8", "replace") if run.returncode == 0 else ""


def extract_pdf(data: bytes, ocr: bool = True) -> tuple[str, str]:
    """Return (text, method) with method in {"text", "ocr", "none"}."""
    try:
        text = _poppler_text(data)
        if len(text.strip()) < 80:
            with pdfplumber.open(io.BytesIO(data)) as doc:
                text = "\n".join((p.extract_text() or "") for p in doc.pages[:MAX_PAGES])
        text = unicodedata.normalize("NFKC", text)
        if len(text.strip()) >= 80:
            return text, "text"
        if ocr and ocr_available():
            return _ocr(data), "ocr"
        return text, "none" if not text.strip() else "text"
    except Exception as exc:                      # a broken PDF must never stop the run
        log.warning("PDF extraction failed: %s", type(exc).__name__)
        return "", "none"
