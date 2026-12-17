"""Turn a title + text into a structured announcement."""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass, field

from processing import classifier as c
from processing import eligibility as e


@dataclass
class Announcement:
    title: str
    url: str
    institution: str
    job_title: str
    location: str
    location_status: str
    eligibility: str
    reason: str
    qualification: str
    positions: str = ""
    published: str = ""
    deadline: str = ""
    deadline_kind: str = ""
    conditions: list[str] = field(default_factory=list)
    documents: list[str] = field(default_factory=list)
    pdf_url: str = ""
    pdf_hash: str = ""
    used_ocr: bool = False
    official: bool = False
    links: list[str] = field(default_factory=list)

    def fingerprint(self) -> str:
        """Changes only when something material changes."""
        key = [self.deadline, self.positions, self.eligibility, self.location_status, self.pdf_hash]
        return hashlib.sha256(json.dumps(key).encode()).hexdigest()[:16]

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False)


def _lines(text: str, pattern: str, limit: int) -> list[str]:
    hits = [l.strip()[:160] for l in text.split("\n") if re.search(pattern, c.prepare(l))]
    return list(dict.fromkeys(hits))[:limit]


def analyze(title: str, text: str, url: str, published: str = "") -> Announcement | None:
    """Return None when there is no IT grade or the job is clearly outside Tébessa."""
    full = f"{title}\n{text}"
    norm = c.prepare(full)
    matches, kind = c.grade_matches(norm)
    verdict = e.evaluate(full)
    if kind == "none" or verdict is None:
        return None
    place = c.locate(title, text)
    if not place.relevant:
        return None
    pub = c.parse_date(published)
    end, end_kind = c.deadline(text, pub)
    job = next((l.strip() for l in full.split("\n")[1:] if c.grade_matches(c.prepare(l))[0]), title)
    if not c.grade_matches(c.prepare(job))[0]:
        job = matches[0].group(0)
    return Announcement(
        title=title, url=url, institution=c.institution(title), job_title=job[:160],
        location=place.label, location_status=place.status,
        eligibility=verdict.status, reason=verdict.reason, qualification=verdict.excerpt,
        positions=c.positions(verdict.segment), published=pub.isoformat() if pub else "",
        deadline=end, deadline_kind=end_kind,
        conditions=_lines(text, r"خبره|experience|يقيم|الاقامه|residence|السن|age limite|الخدمه الوطنيه", 3),
        documents=_lines(text, r"طلب خطي|نسخه من|شهاده ميلاد|استماره|demande manuscrite|copie", 8),
    )
