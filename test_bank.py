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


def _norm_words(text):
    import re
    import reply_guard as rg
    return [w for w in rg._norm_ar_words(text) if len(w) >= 2] if hasattr(rg, "_norm_ar_words") else None


def test_english_question_never_matches_an_arabic_entry():
    # «الإنجليزي محتاج أذاكر منه إيه؟» ممنوع ترجع إجابة عن العربي.
    import re
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import reply_guard as rg

    tashkeel = re.compile(r"[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]")

    def words_of(text):
        text = tashkeel.sub("", (text or "").lower())
        for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ى", "ي"), ("ة", "ه"),
                     ("ؤ", "و"), ("ئ", "ي")):
            text = text.replace(a, b)
        out = []
        for w in re.split(r"\W+", text):
            if not w:
                continue
            if w.startswith("ال") and len(w) > 3:
                w = w[2:]
            out.append(w)
        return out

    question = "الإنجليزي محتاج أذاكر منه إيه؟"
    asked = set(words_of(question))
    for entry in _entries():
        answer = entry.get("answer") or ""
        if "العربية" not in answer and "العربي" not in answer:
            continue
        for phrase in entry.get("ask") or []:
            key = set(w for w in words_of(phrase) if len(w) >= 2)
            if not key:
                continue
            common = len(asked & key)
            if not common:
                continue
            score = common / max(len(asked), len(key))
            if rg.bank_key_fits(asked, key) or rg.bank_short_fits(asked, key):
                score = 0.9
            assert score < 0.75, "سؤال الإنجليزي بيطابق مدخل عربي: " + phrase
