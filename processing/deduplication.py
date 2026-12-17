"""Recognise the same announcement republished by several sites."""
from __future__ import annotations

import datetime as dt
import difflib
import re

from processing.classifier import prepare

_GENERIC = r"اعلان|عن|مسابقه|توظيف|فتح|باب|علي|اساس|الشهاده|الشهادات|الاختبار|لسنه|بعنوان|avis|de|recrutement|concours|20\d\d|مدونه.*"


def key_words(title: str) -> str:
    return " ".join(sorted(w for w in re.sub(r"[^\w ]", " ", prepare(title)).split()
                           if not re.fullmatch(_GENERIC, w)))


def _close_in_time(a: str, b: str) -> bool:
    if not a or not b:
        return True
    return abs((dt.date.fromisoformat(a) - dt.date.fromisoformat(b)).days) <= 30


def is_duplicate(new: dict, old: dict) -> bool:
    if new.get("pdf_hash") and new["pdf_hash"] == old.get("pdf_hash"):
        return True
    if not _close_in_time(new.get("published", ""), old.get("published", "")):
        return False
    for field in ("deadline", "positions"):
        if new.get(field) and old.get(field) and new[field] != old[field] and new.get("deadline_kind") == "stated":
            return False
    a, b = key_words(new["institution"]), key_words(old["institution"])
    title = difflib.SequenceMatcher(None, key_words(new["title"]), key_words(old["title"])).ratio()
    inst = difflib.SequenceMatcher(None, a, b).ratio()
    return title >= 0.85 or (inst >= 0.85 and title >= 0.6)
