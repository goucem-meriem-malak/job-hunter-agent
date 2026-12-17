import datetime as dt

import pytest

from processing import classifier as c
from processing.analyzer import analyze
from processing.normalizer import normalize
from tests.conftest import AR_TEXT, AR_TITLE


@pytest.mark.parametrize("title", [
    "مهندس دولة في الإعلام الآلي", "مهندس دولة للإعلام الآلي", "مهندسين دولة في الاعلام الالي",
    "مُهَنْدِس دولة في الإعلام الآلي", "Ingénieur d'État en informatique", "INGENIEUR D'ETAT EN INFORMATIQUE DE GESTION",
    "Ingénieur en informatique", "Ingénieur d'État en systèmes d'information", "Ingenieur d'Etat en informatque",
])
def test_title_variations(title):
    assert c.grade_matches(c.prepare(title))[1] == "target"


@pytest.mark.parametrize("title", ["مساعد مهندس في الإعلام الآلي", "تقني سامي في الإعلام الآلي",
                                   "Technicien supérieur en informatique"])
def test_related_grades(title):
    assert c.grade_matches(c.prepare(title))[1] == "related"


@pytest.mark.parametrize("title", ["مهندس دولة في الهندسة المدنية", "متصرف إقليمي", "Ingénieur en génie civil"])
def test_unrelated_title_rejected(title):
    assert analyze("توظيف بولاية تبسة", title, "u") is None


def test_normalisation():
    assert normalize("إعلامُ آلِيّ ١٢") == "اعلام الي 12"
    assert normalize("Tébessa") == "tebessa"


def test_matching_tebessa_announcement():
    ann = analyze(AR_TITLE, AR_TEXT, "u")
    assert ann.location_status == "assignment"
    assert (ann.positions, ann.deadline, ann.deadline_kind) == ("2", "2099-12-30", "stated")
    assert "طلب خطي" in ann.documents[0]


def test_french_announcement():
    ann = analyze("Avis de recrutement - Université de Tébessa",
                  "Grade : Ingénieur d'État en informatique\nTitulaires d'un diplôme d'ingénieur d'État ou master "
                  "en informatique.\nNombre de postes : 3\nDate limite : 15/01/2099", "u")
    assert (ann.eligibility, ann.positions, ann.deadline) == ("ELIGIBLE", "3", "2099-01-15")


def test_other_wilaya_rejected():
    assert analyze("مسابقة توظيف بمديرية الخدمات الجامعية بولاية باتنة", AR_TEXT, "u") is None


def test_hq_in_tebessa_but_job_elsewhere_rejected():
    assert analyze("توظيف بمؤسسة مقرها تبسة", AR_TEXT + "\nمكان العمل: ولاية ورقلة", "u") is None


def test_municipality_and_ambiguous_word():
    assert analyze("توظيف ببلدية الشريعة", AR_TEXT, "u").location_status == "assignment"
    assert analyze("توظيف بكلية الشريعة بولاية باتنة", AR_TEXT, "u") is None


def test_multi_wilaya_and_national():
    multi = analyze("مسابقة توظيف وطنية", AR_TEXT + "\nالولايات: تبسة، باتنة، عنابة", "u")
    national = analyze("وزارة اختبارية تعلن عن توظيف", AR_TEXT, "u")
    assert (multi.location_status, national.location_status) == ("multi", "national")


def test_no_deadline_and_no_positions():
    ann = analyze(AR_TITLE, "مهندس دولة في الإعلام الآلي", "u")
    assert (ann.deadline, ann.positions) == ("", "")


def test_estimated_deadline_skips_friday_saturday():
    assert c.add_working_days(dt.date(2026, 12, 17), 1) == dt.date(2026, 12, 20)
    ann = analyze(AR_TITLE, "مهندس دولة في الإعلام الآلي\nفي أجل 15 يوم عمل من أول إشهار", "u", "2026-11-09")
    assert (ann.deadline, ann.deadline_kind) == ("2026-11-30", "estimated")


def test_it_listed_only_as_specialty_of_another_grade():
    """Shape of a real national notice (grade title without "informatics"), with invented wording."""
    text = ("رتبة مفتش تقني\nللمترشحين الحائزين شهادة مهندس دولة أو ما يعادلها\n"
            "التخصصات: الاتصالات السلكية واللاسلكية - الإعلام الآلي\n"
            "مقرات التعيين: بئر العاتر، ورقلة، بسكرة")
    ann = analyze("وزارة اختبارية تعلن عن مسابقة توظيف", text, "u")
    assert (ann.eligibility, ann.location_status) == ("POTENTIALLY_ELIGIBLE", "multi")


def test_specialty_list_without_it_is_ignored():
    assert analyze("توظيف بولاية تبسة", "شهادة مهندس دولة\nالتخصصات: الهندسة المدنية", "u") is None
