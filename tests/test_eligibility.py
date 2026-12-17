import pytest

from processing.eligibility import evaluate

G = "مهندس دولة في الإعلام الآلي\n"


@pytest.mark.parametrize("text,expected", [
    (G + "شهادة مهندس دولة أو ماستر في الإعلام الآلي أو شهادة معادلة لها.", "ELIGIBLE"),
    (G + "شهادة ماستر تخصص نظم المعلومات.", "ELIGIBLE"),
    (G + "شهادة ماستر في الإعلام الآلي تخصص: شبكات وأنظمة موزعة.", "NOT_ELIGIBLE"),
    (G + "شهادة ماستر تخصص: الذكاء الاصطناعي، نظم المعلومات.", "ELIGIBLE"),
    (G + "الحائزين على شهادة مهندس دولة في الإعلام الآلي أو شهادة معادلة لها.", "POTENTIALLY_ELIGIBLE"),
    (G, "POTENTIALLY_ELIGIBLE"),
    ("Ingénieur en informatique\nMaster en informatique, spécialité : réseaux.", "NOT_ELIGIBLE"),
    ("Ingénieur en informatique\nMaster en systèmes d'information.", "ELIGIBLE"),
    ("مسابقة توظيف داخلي\n" + G + "شهادة ماستر في الإعلام الآلي.", "NOT_ELIGIBLE"),
    ("تقني سام في الإعلام الآلي\nالحائزون على شهادة تقني سام في الإعلام الآلي.", "NOT_ELIGIBLE"),
])
def test_eligibility(text, expected):
    assert evaluate(text).status == expected


def test_master_of_another_grade_is_not_borrowed():
    text = G + "شهادة مهندس دولة في الإعلام الآلي.\nرتبة متصرف\nشهادة ماستر في الحقوق."
    assert evaluate(text).status == "POTENTIALLY_ELIGIBLE"


def test_excerpt_quotes_original_wording():
    verdict = evaluate(G + "الحائزين على شهادة مهندس دولة أو ماستر في الإعلام الآلي.")
    assert "ماستر في الإعلام الآلي" in verdict.excerpt
