"""Relevance (job title), location and field extraction. Deterministic, no AI."""
from __future__ import annotations

import datetime as dt
import difflib
import re
from dataclasses import dataclass

from processing import geography as geo
from processing.normalizer import normalize

IT = r"(?:(?:ال|لل)?اعلام (?:ال)?الي|معلوماتيه|نظم (?:ال)?معلومات|informatique|systemes? d'information)"
TARGET = re.compile(
    rf"(?:مهندس(?:ين|ا)?(?: (?!مساعد)[^\s\n]+){{0,4}}? (?:في |ل)?{IT})"
    rf"|(?:ingenieur(?:\(e\)|e)?s?(?: [^\s\n]+){{0,4}}? (?:en |de |des )?{IT})")
RELATED = re.compile(
    rf"(?:(?:مساعد مهندس|تقني(?:ين)? سامي?(?:ين)?|تقني|معاون تقني|عون تقني)[^\n.]{{0,40}}?{IT})"
    rf"|(?:(?:assistant ingenieur|technicien(?: superieur)?|analyste|developpeur|administrateur)[^\n.]{{0,40}}?{IT})"
    rf"|(?:مطور|محلل|مسؤول)[^\n.]{{0,30}}?{IT}")
# Other grade titles that list computer science as an accepted specialty of a degree.
SPECIALTY = re.compile(
    rf"(?:تخصص(?:ات)?|specialites?|(?<!\w)(?:و|ال)?ماستر|master)[^\n.]{{0,100}}?{IT}")


def fuzzy_fix(norm: str) -> str:
    """Repair small typos in the key French words."""
    keys = ("informatique", "ingenieur", "information", "recrutement")
    def fix(match: re.Match) -> str:
        word = match.group(0)
        close = difflib.get_close_matches(word, keys, 1, 0.85)
        return close[0] if close and word not in ("informaticien",) else word
    return re.sub(r"[a-z]{8,14}", fix, norm)


def prepare(text: str) -> str:
    return fuzzy_fix(normalize(text))


def grade_matches(norm: str) -> tuple[list[re.Match], str]:
    """Return matches and kind: "target", "related" or "none"."""
    related = list(RELATED.finditer(norm))
    target = [m for m in TARGET.finditer(norm)
              if not any(r.start() <= m.start() < r.end() for r in related)]
    if target:
        return target, "target"
    if related:
        return related, "related"
    listed = list(SPECIALTY.finditer(norm))
    if listed and re.search(r"مهندس|ماستر|ingenieur|master|ليسانس|licence|تقني", norm):
        return listed, "specialty"
    return [], "none"


@dataclass
class Location:
    status: str          # assignment | institution | multi | national | elsewhere
    label: str

    @property
    def relevant(self) -> bool:
        return self.status != "elsewhere"


ASSIGN = re.compile(r"(?:مكان (?:العمل|التعيين)|مقر (?:العمل|التعيين)|lieu (?:d'affectation|de travail))\s*:?\s*([^\n]{0,200}(?:\n[^\n]{0,120})?)")


def locate(title: str, text: str) -> Location:
    head, body = prepare(title), prepare(text)
    both = head + "\n" + body
    local, others = geo.tebessa_mentions(both), geo.other_wilayas(both)
    if assign := ASSIGN.search(body):
        place = assign.group(1).split("\n")[0]
        if len(place) < 4:
            place = assign.group(1)
        if geo.tebessa_mentions(place):
            return Location("assignment", "ولاية تبسة (مكان العمل مذكور في الإعلان)")
        if geo.other_wilayas(place):
            return Location("elsewhere", "مكان التعيين خارج ولاية تبسة")
    if local:
        if len(others) >= 2:
            return Location("multi", "إعلان متعدد الولايات يذكر تبسة — تحقق من توزيع المناصب")
        if geo.tebessa_mentions(head):
            return Location("assignment", "ولاية تبسة (حسب عنوان الإعلان، يرجى التأكد)")
        return Location("institution", "تبسة مذكورة في الإعلان — مكان التعيين غير مؤكد")
    if geo.other_wilayas(head) or 1 <= len(others) <= 2:
        return Location("elsewhere", "ولاية أخرى")
    if re.search(r"وطني|مختلف الولايات|عبر الولايات|المصالح المركزيه|national", both) or len(others) > 2:
        return Location("national", "مسابقة وطنية / عدة ولايات — لم تُذكر تبسة، تحقق من توزيع المناصب")
    if re.search(r"(?:^|\s)(?:وزاره|المديريه العامه|الديوان الوطني|المحافظه الساميه)|ministere|office national", head):
        return Location("national", "هيئة وطنية — مكان التعيين غير محدد")
    return Location("national", "الولاية غير مذكورة — يلزم التحقق")


AR_MONTHS = {"جانفي": 1, "يناير": 1, "فيفري": 2, "فبراير": 2, "مارس": 3, "افريل": 4, "ابريل": 4, "ماي": 5,
             "مايو": 5, "جوان": 6, "يونيو": 6, "جويليه": 7, "يوليو": 7, "اوت": 8, "اغسطس": 8, "سبتمبر": 9,
             "اكتوبر": 10, "نوفمبر": 11, "ديسمبر": 12, "janvier": 1, "fevrier": 2, "mars": 3, "avril": 4,
             "mai": 5, "juin": 6, "juillet": 7, "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11,
             "decembre": 12}
DATE = rf"(\d{{4}}-\d{{1,2}}-\d{{1,2}}|\d{{1,2}}[/.\-]\d{{1,2}}[/.\-]\d{{4}}|\d{{1,2}} (?:{'|'.join(AR_MONTHS)}) \d{{4}})"


def parse_date(value: str) -> dt.date | None:
    try:
        if m := re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", value):
            return dt.date(int(m[1]), int(m[2]), int(m[3]))
        if m := re.fullmatch(r"(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})", value):
            return dt.date(int(m[3]), int(m[2]), int(m[1]))
        if m := re.fullmatch(r"(\d{1,2}) (\S+) (\d{4})", value):
            return dt.date(int(m[3]), AR_MONTHS[m[2]], int(m[1]))
    except (ValueError, KeyError):
        return None
    return None


def add_working_days(start: dt.date, days: int) -> dt.date:
    """Algerian week: Friday and Saturday are off. Public holidays are not counted."""
    while days > 0:
        start += dt.timedelta(1)
        if start.weekday() not in (4, 5):
            days -= 1
    return start


def deadline(text: str, published: dt.date | None) -> tuple[str, str]:
    """Return (ISO date or "", "stated" | "estimated" | "relative" | "")."""
    norm = prepare(text)
    cue = r"(?:اخر اجل|اخر ميعاد|تنتهي|الي غايه|قبل تاريخ|dernier delai|date limite|jusqu'au|avant le)"
    if m := re.search(cue + r"[^\n]{0,80}?" + DATE, norm):
        if found := parse_date(m.group(1)):
            return found.isoformat(), "stated"
    if m := re.search(r"(\d{1,2}) ?(?:\([^)]*\) ?)?(?:يوم|jours)( عمل| ouvrables?)?", norm):
        days = int(m.group(1))
        if 5 <= days <= 60:
            if published:
                end = add_working_days(published, days) if m.group(2) else published + dt.timedelta(days)
                return end.isoformat(), "estimated"
            return "", "relative"
    return "", ""


def positions(segment: str) -> str:
    for pattern in (r"(?:عدد (?:ال)?مناصب(?: المفتوحه)?|nombre de postes?)\D{0,20}(\d{1,4})",
                    r"(\d{1,4}) ?(?:\) )?(?:مناصب|منصب|postes?)"):
        if m := re.search(pattern, segment):
            return str(int(m.group(1)))
    return "1" if re.search(r"منصب (?:مالي )?واحد|\bun \(?0?1?\)? ?poste", segment) else ""


def institution(title: str) -> str:
    title = title.split(" - مدونه")[0]
    m = re.search(r"(?:ب|ل|في |لدى )?((?:مديرية|المديرية|جامعة|بجامعة|وزارة|المؤسسة|مؤسسة|المعهد|معهد|الديوان|ديوان|"
                  r"المحافظة|المندوبية|المدرسة|مركز|المركز|الوكالة|مستشفى)[^\-–|:]*)", title)
    name = m.group(1) if m else title
    return re.split(r"\s+(?:تعلن|يعلن|تفتح|يفتح|لسنة|بعنوان|20\d\d)", name)[0].strip()[:120]
