"""اختبارات حارس الردود: فحص لكل حالة، من غير أي شبكة ولا موديل.

طريقة التشغيل: python -m pytest test_reply_guard.py -v
"""

import reply_guard as guard


def test_cyrillic_inside_arabic_word_is_repaired():
    assert guard.fix_script_mixing("الМиتوزي") == "الميتوزي"


def test_cyrillic_inside_sentence_is_repaired():
    text = "الانقسام المتساوي (الМиتوزي - Mitosis)"
    assert guard.fix_script_mixing(text) == "الانقسام المتساوي (الميتوزي - Mitosis)"


def test_unknown_foreign_letters_are_dropped():
    assert guard.fix_script_mixing("الميتوزيΩة") == "الميتوزية"


def test_pure_english_word_is_kept():
    assert guard.fix_script_mixing("Mitosis") == "Mitosis"
    assert guard.fix_script_mixing("قيمة x = 5") == "قيمة x = 5"


def test_spacing_is_tidied():
    assert guard.tidy_spacing("كلام  فيه   مسافات") == "كلام فيه مسافات"
    assert guard.tidy_spacing("خلاص ، تمام") == "خلاص، تمام"


def test_unbalanced_bracket_is_closed():
    assert guard.tidy_spacing("الانقسام (الميتوزي") == "الانقسام (الميتوزي)"


def test_repeated_sentence_is_dropped():
    text = "الخلية بتتقسم عشان تعوض التالف. الخلية بتتقسم عشان تعوض التالف."
    assert guard.drop_repeated_sentences(text).count("عشان تعوض التالف") == 1


def test_repeated_word_is_dropped():
    assert guard.drop_repeated_sentences("الخلية الخلية بتتقسم.") == "الخلية بتتقسم."


def test_self_intro_stripped_after_first_reply():
    text = "أنا مساعدة ذكية، وجاهزة أساعدك في المذاكرة."
    assert guard.strip_self_intro(text, first_reply=False) == "جاهزة أساعدك في المذاكرة."


def test_self_intro_kept_on_first_reply():
    text = "أنا مساعدة ذكية، وجاهزة أساعدك."
    assert guard.strip_self_intro(text, first_reply=True) == text


def test_self_intro_kept_when_asked_about_her():
    text = "أنا مساعدة ذكية، ماليش سن بالسنوات."
    assert guard.strip_self_intro(text, first_reply=False, asked_about_self=True) == text


def test_wants_self_info():
    assert guard.wants_self_info("إنتي مين؟") is True
    assert guard.wants_self_info("مين اللي عملك؟") is False


def test_truncation_detection():
    assert guard.looks_truncated("أشعة الشمس بتنزل على كوكب الأرض ومعاها ألوان الط") is True
    assert guard.looks_truncated("ده شرح كامل للفكرة، وخلاص كده فهمت.") is False
    assert guard.looks_truncated("أيوه") is False


def test_apply_guard_reports_checks():
    text = "أنا مساعدة ذكية، وجاهزة.  الكلمة  دي Миتوزي."
    fixed, fired = guard.apply_guard(text, first_reply=False)
    assert "self_intro" in fired
    assert "spacing" in fired
    assert "script_mixing" in fired
    assert "Ми" not in fixed


def test_apply_guard_leaves_clean_text_alone():
    text = "قيمة س بتطلع 5، والخطوات واضحة."
    fixed, fired = guard.apply_guard(text, first_reply=True)
    assert fixed == text
    assert fired == []
