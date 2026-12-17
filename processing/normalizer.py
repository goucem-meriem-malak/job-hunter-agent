"""Arabic and French text normalisation."""
from __future__ import annotations

import re
import unicodedata

_AR_MARKS = re.compile(r"[ؐ-ًؚ-ٰٟـ‌-‏]")
_AR_MAP = str.maketrans("أإآٱىةؤئ", "ااااي" + "هوي")
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def normalize(text: str) -> str:
    """Lower-case, strip accents/diacritics and unify Arabic letter variants."""
    text = unicodedata.normalize("NFKC", text or "")
    text = _AR_MARKS.sub("", text).translate(_AR_MAP).translate(_DIGITS)
    text = "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")
    text = text.lower().replace("’", "'")
    return re.sub(r"[ \t\xa0]+", " ", text).strip()
