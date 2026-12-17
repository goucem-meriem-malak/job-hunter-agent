"""Eligibility for a Master's degree in Computer Science - Information Systems.

No equivalence is ever assumed: when the text does not name a Master, the result is at
most POTENTIALLY_ELIGIBLE.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from processing.classifier import IT, grade_matches, prepare

ELIGIBLE, POTENTIAL, NOT = "ELIGIBLE", "POTENTIALLY_ELIGIBLE", "NOT_ELIGIBLE"
RANK = {ELIGIBLE: 2, POTENTIAL: 1, NOT: 0}
SI = r"نظم (?:ال)?معلومات|انظمه (?:ال)?معلومات|systemes? d'information|information systems?"
MASTER = r"(?<!\w)(?:(?:و|او )?(?:شهاده )?(?:ال)?ماستر|master)(?!\w)"


@dataclass
class Verdict:
    status: str
    reason: str
    excerpt: str
    segment: str


def segments(norm: str) -> list[str]:
    """Text belonging to each IT grade: from its mention to the next grade heading."""
    matches, _ = grade_matches(norm)
    stop = re.compile(r"\n[^\n]{0,15}(?:رتبه|منصب|متصرف|ملحق|مهندس|تقني|منشط|عون|محاسب|وثائقي|مساعد|ingenieur|"
                      r"technicien|administrateur|attache)|ملف الترشح|يتكون ملف|dossier de candidature")
    out = []
    if grade_matches(norm)[1] == "specialty":
        # The diploma condition usually precedes the specialty list, so take both sides.
        for m in matches:
            before = norm[max(0, m.start() - 350): m.start()]
            start = max(before.rfind("\nرتبه"), 0)
            out.append(before[start:] + norm[m.start(): m.end() + 250])
        return out
    for m in matches:
        before = norm.rfind("\n", 0, m.start()) + 1
        tail = norm[m.end(): m.end() + 700]
        cut = None
        for s in stop.finditer(tail):
            # a line that repeats an IT field belongs to the same grade
            if not re.search(IT, tail[s.start(): s.start() + 120]):
                cut = s.start()
                break
        out.append(norm[before: m.end() + (cut if cut is not None else len(tail))])
    return out


def _assess(seg: str, kind: str, whole: str) -> tuple[str, str]:
    if re.search(r"(?:توظيف|مسابقه|امتحان)[^\n]{0,20}(?:داخلي|مهني)|concours interne|examen professionnel", whole):
        return NOT, "مسابقة داخلية/مهنية مخصصة للموظفين الحاليين"
    master = re.search(MASTER, seg)
    if master:
        after = seg[master.start(): master.start() + 260].split(".")[0]
        if re.search(SI, after):
            return ELIGIBLE, "الإعلان يقبل صراحة الماستر في نظم المعلومات"
        spec = re.search(r"(?:تخصص(?:ات)?|specialites?|option)\s*:?\s*([^\n.]{3,160})", after)
        if spec and not re.fullmatch(rf"[\s(]*{IT}[\s)]*", spec.group(1)):
            if re.search(r"كل التخصصات|جميع التخصصات|toutes", spec.group(1)):
                return ELIGIBLE, "الإعلان يقبل الماستر في جميع تخصصات الإعلام الآلي"
            return NOT, "الماستر مقبول فقط في تخصصات محددة لا تشمل نظم المعلومات"
        if re.search(IT, after):
            return ELIGIBLE, "الإعلان يقبل صراحة الماستر في الإعلام الآلي (شهادتك ضمن هذا الفرع)"
        return POTENTIAL, "الإعلان يذكر الماستر دون تحديد واضح للتخصص"
    technician = kind == "related" and re.search(r"تقني سام|technicien|شهاده (?:ال)?تقني|deua|الدراسات الجامعيه التطبيقيه", seg)
    if technician:
        return NOT, "الرتبة تشترط شهادة تقني محددة ولا تذكر الماستر"
    if re.search(r"(?:شهاده|diplome)[^\n.]{0,40}(?:مهندس|ingenieur)", seg):
        if re.search(r"معادل|equivalent", seg):
            return POTENTIAL, "يشترط شهادة مهندس دولة أو شهادة معادلة، دون ذكر الماستر — يلزم التأكد من المعادلة"
        return POTENTIAL, "يذكر شهادة مهندس فقط دون الماستر — اتصل بالمؤسسة قبل إيداع الملف"
    return POTENTIAL, "شروط الشهادة غير واضحة أو غير متوفرة في النص المستخرج"


def evaluate(text: str) -> Verdict | None:
    """Best verdict over all IT grades in the announcement, or None if there is no IT grade."""
    norm = prepare(text)
    _, kind = grade_matches(norm)
    if kind == "none":
        return None
    best: Verdict | None = None
    for seg in segments(norm):
        status, reason = _assess(seg, kind, norm)
        if best is None or RANK[status] > RANK[best.status]:
            best = Verdict(status, reason, _original_excerpt(text, seg), seg)
    return best


def _original_excerpt(text: str, seg: str) -> str:
    """Quote the original (unnormalised) lines that support the decision."""
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    wanted = [l for l in seg.split("\n") if l.strip()]
    for i, line in enumerate(lines):
        if wanted and wanted[0].strip()[:60] in prepare(line):
            picked = lines[i:i + 4]
            chosen = [l for l in picked if re.search(r"شهاده|ماستر|diplome|master", prepare(l))] or picked[:1]
            return " / ".join(chosen)[:300]
    return (wanted[0] if wanted else "")[:300]
