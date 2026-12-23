"""اختبارات بنك الإجابات: البدائل، وأرقام الصحة، والإجراءات الناقصة."""

import json
import os

BANK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "answer_bank.json")


def _entries():
    with open(BANK, encoding="utf-8") as handle:
        return json.load(handle)["entries"]


def _by_ask(first):
    for entry in _entries():
        if entry["ask"] and entry["ask"][0] == first:
            return entry
    raise AssertionError("مفيش مدخل اسمه " + first)


def test_variants_are_whole_answers():
    for entry in _entries():
        variants = entry.get("answers")
        if not variants:
            continue
        assert len(variants) >= 2, entry["ask"][0]
        assert all(isinstance(v, str) and v.strip() for v in variants), entry["ask"][0]
        assert entry["answer"].strip() == variants[0].strip(), entry["ask"][0]


def test_variants_are_distinct():
    # البدائل لازم تكون مختلفة عن بعضها، وإلا الدوران مالوش معنى
    for entry in _entries():
        variants = entry.get("answers") or []
        if len(variants) < 2:
            continue
        assert len(set(variants)) == len(variants), entry["ask"][0]


def test_daily_exercise_is_sixty_minutes():
    entry = _by_ask("الرياضة كل يوم")
    assert "٦٠ دقيقة" in entry["answer"]
    assert "٣٠ دقيقة" not in entry["answer"]


def test_balancing_and_speed_conversion_exist():
    balancing = _by_ask("إزاي أوازن معادلة كيميائية")
    assert "2H₂ + O₂ → 2H₂O" in balancing["answer"]
    speed = _by_ask("إزاي أحول من كم/ساعة إلى م/ث")
    assert "3.6" in speed["answer"]
