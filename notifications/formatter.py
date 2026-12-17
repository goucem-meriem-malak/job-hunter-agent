"""Arabic Telegram messages (plain text: no markup to break or inject)."""
from __future__ import annotations

U = "غير محدد"
STATUS = {"ELIGIBLE": "✅ مؤهلة (ELIGIBLE)", "POTENTIALLY_ELIGIBLE": "⚠️ مؤهلة محتملاً — تحتاج تحققاً",
          "NOT_ELIGIBLE": "❌ غير مؤهلة (NOT ELIGIBLE)"}


def deadline_text(a: dict) -> str:
    if a.get("deadline") and a.get("deadline_kind") == "stated":
        return a["deadline"]
    if a.get("deadline"):
        return f"{a['deadline']} (تقديري: محسوب من تاريخ نشر الموقع، تأكد من الإعلان)"
    if a.get("deadline_kind") == "relative":
        return f"{U} (مدة محسوبة من تاريخ الإشهار، راجع الإعلان)"
    return U


def announcement(a: dict, update: bool = False) -> str:
    local = a["location_status"] in ("assignment", "institution", "multi")
    head = ("🔄 تحديث في إعلان توظيف" if update else "🚨 إعلان توظيف جديد") + (" — ولاية تبسة" if local else " — يلزم التحقق من الولاية")
    if a["eligibility"] == "NOT_ELIGIBLE":
        head = "ℹ️ للعلم فقط — " + head
    rows = [
        head, "",
        f"🏛 المؤسسة: {a.get('institution') or U}", "",
        f"💼 الرتبة: {a.get('job_title') or U}", "",
        f"📍 مكان التعيين: {a.get('location') or U}", "",
        f"🎓 الشهادة المطلوبة (مقتطف): {a.get('qualification') or U}", "",
        f"📊 عدد المناصب: {a.get('positions') or U}", "",
        f"📅 تاريخ الإعلان: {a.get('published') or U}", "",
        f"⏳ آخر أجل لإيداع الملفات: {deadline_text(a)}", "",
        f"مدى توافق الشهادة: {STATUS[a['eligibility']]}", "",
        f"📝 شروط التوظيف: {' | '.join(a.get('conditions') or []) or U}", "",
        f"🔎 سبب التصنيف: {a.get('reason') or U}", "",
        f"🔗 المصدر ({'رسمي' if a.get('official') else 'ثانوي'}): {a['url']}",
    ]
    others = [l for l in a.get("links", []) if l != a["url"]][:3]
    rows += [f"🔗 مصدر آخر: {l}" for l in others]
    rows += ["", f"📄 ملف PDF: {a.get('pdf_url') or U}"]
    if a.get("used_ocr"):
        rows.append("⚠️ جزء من المعلومات مستخرج بالتعرف الضوئي وقد يحتوي أخطاء.")
    rows.append("المعلومات مستخرجة آلياً؛ الإعلان الرسمي هو المرجع.")
    return "\n".join(rows)


def reminder(a: dict, days: int) -> str:
    return (f"⏰ تذكير: بقي {days} يوم على آخر أجل\n🏛 {a.get('institution')}\n💼 {a.get('job_title')}\n"
            f"⏳ {deadline_text(a)}\n🔗 {a['url']}")


def summary(items: list[dict], sources: list, last_run: str) -> str:
    ok = sum(1 for s in sources if not s["failures"])
    rows = ["📋 الملخص اليومي", f"آخر فحص: {last_run or U}", f"المصادر العاملة: {ok}/{len(sources)}"]
    failing = [s["id"] for s in sources if s["failures"]]
    if failing:
        rows.append("مصادر متعطلة: " + ", ".join(failing))
    empty = [s["id"] for s in sources if not s["failures"] and not s["links"]]
    if empty:
        rows.append("مصادر بلا روابط (قد يكون تصميمها تغير): " + ", ".join(empty))
    rows.append(f"إعلانات في آخر 24 ساعة: {len(items)}")
    rows += [f"• [{STATUS[a['eligibility']]}] {a['title']}\n{a['url']}" for a in items[:8]]
    return "\n".join(rows)
