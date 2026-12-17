"""Wilaya and municipality detection. Edit TEBESSA_COMMUNES to tune."""
from __future__ import annotations

import re

from processing.normalizer import normalize

# (Arabic, French). `strict` names are also common words: they need "بلدية" / "commune de" before them.
TEBESSA_COMMUNES = [
    ("عين الزرقاء", "ain zerga"), ("بجن", "bedjene"), ("بكارية", "bekkaria"), ("بئر الذهب", "bir dheheb"),
    ("بئر العاتر", "bir el ater"), ("بئر مقدم", "bir mokadem"), ("بوخضرة", "boukhadra"),
    ("بولحاف الدير", "boulhaf dir"), ("الشريعة", "cheria"), ("العوينات", "el aouinet"), ("الكويف", "el kouif"),
    ("الماء الأبيض", "el ma el abiod"), ("المريج", "el meridj"), ("المزرعة", "el mezeraa"), ("العقلة", "el ogla"),
    ("العقلة المالحة", "el ogla malha"), ("فركان", "ferkane"), ("قريقر", "guorriguer"), ("الحمامات", "hammamet"),
    ("الحويجبات", "lahouidjbet"), ("مرسط", "morsott"), ("نقرين", "negrine"), ("الونزة", "ouenza"),
    ("أم علي", "oum ali"), ("صفصاف الوسرى", "safsaf el ouesra"), ("سطح قنطيس", "stah guentis"),
    ("ثليجان", "tlidjen"),
]
STRICT = {"الشريعة", "المزرعة", "العقلة", "الحمامات", "أم علي", "المريج", "فركان", "بجن"}
OTHER_WILAYAS = [normalize(w) for w in (
    "أدرار الشلف الأغواط باتنة بجاية بسكرة بشار البليدة البويرة تمنراست تلمسان تيارت الجلفة جيجل سطيف سعيدة "
    "سكيكدة عنابة قالمة قسنطينة المدية مستغانم المسيلة معسكر ورقلة وهران البيض إليزي بومرداس الطارف تندوف "
    "تيسمسيلت خنشلة تيبازة ميلة النعامة غرداية غليزان تيميمون جانت المغير المنيعة توقرت").split()
] + [normalize(w) for w in (
    "تيزي وزو", "سيدي بلعباس", "برج بوعريريج", "الوادي", "سوق أهراس", "أم البواقي", "عين الدفلى",
    "عين تموشنت", "أولاد جلال", "بني عباس", "عين صالح", "عين قزام", "برج باجي مختار",
    "adrar", "chlef", "laghouat", "oum el bouaghi", "batna", "bejaia", "biskra", "bechar", "blida", "bouira",
    "tamanrasset", "tlemcen", "tiaret", "tizi ouzou", "djelfa", "jijel", "setif", "saida", "skikda",
    "sidi bel abbes", "annaba", "guelma", "constantine", "medea", "mostaganem", "msila", "mascara", "ouargla",
    "oran", "boumerdes", "khenchela", "souk ahras", "tipaza", "mila", "ghardaia", "relizane", "el oued")]
ALGIERS = [normalize(w) for w in ("ولاية الجزائر", "الجزائر العاصمة", "wilaya d'alger", "a alger")]


def _has(text: str, term: str) -> bool:
    return re.search(rf"(?<!\w)(?:[وبل]|لل)?{re.escape(term)}(?!\w)", text) is not None


def tebessa_mentions(norm: str) -> list[str]:
    hits = [w for w in ("تبسه", "tebessa") if _has(norm, w)]
    for arabic, french in TEBESSA_COMMUNES:
        ar = normalize(arabic)
        if arabic in STRICT:
            if re.search(rf"(بلديه|دايره) {ar}(?!\w)|(commune|daira) (de |d')?{french}(?!\w)", norm):
                hits.append(ar)
        elif _has(norm, ar) or _has(norm, french):
            hits.append(ar)
    return hits


def other_wilayas(norm: str) -> set[str]:
    found = {w for w in OTHER_WILAYAS if _has(norm, w)}
    if any(_has(norm, w) for w in ALGIERS):
        found.add("alger")
    return found
