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

def test_list_numbers_are_shielded_not_lost():
    text = "الخطوات:\n1. اقرأ الدرس\n2. لخّص في نقاط\n3. راجع بعد يوم"
    fixed = guard.fix_lists(text)
    assert "1\u200c." in fixed and "2\u200c." in fixed and "3\u200c." in fixed


def test_bullet_lines_are_kept():
    fixed = guard.fix_lists("أهم حاجة:\n• تنظيم الوقت\n- مراجعة أول بأول")
    assert fixed.count("•") == 2


def test_inline_bullets_go_on_their_own_line():
    text = "الفرق بينهم في طريقة التعامل مع الإلكترونات. * الرابطة الأيونية: انتقال كامل."
    fixed = guard.fix_lists(text)
    assert "\n\n\u200c• الرابطة الأيونية" in fixed


def test_inline_bullet_with_bold_label():
    text = "ده الجدول. * **الأحد:** المادة الأولى."
    fixed = guard.fix_lists(text)
    assert "\n\n\u200c• **الأحد:**" in fixed


def test_multiplication_is_not_turned_into_a_bullet():
    text = "احسب 3 * 4 = 12."
    assert guard.fix_lists(text) == text


def test_decimal_is_not_turned_into_a_list():
    text = "الطول 3.5 متر."
    assert guard.fix_lists(text) == text


def test_apply_guard_reports_lists():
    fixed, fired = guard.apply_guard("خطوات:\n1. اقرأ\n2. راجع", first_reply=True)
    assert "lists" in fired


def test_space_before_closing_bold_marker_is_moved_out():
    assert guard.fix_emphasis("**السبت: ** المادة الأولى") == "السبت: المادة الأولى"


def test_space_after_opening_bold_marker_is_moved_out():
    assert guard.fix_emphasis("** السبت:** المادة") == "السبت: المادة"


def test_clean_bold_loses_its_markers():
    assert guard.fix_emphasis("**السبت:** المادة") == "السبت: المادة"


def test_line_breaks_survive_repeated_sentence_check():
    text = "أول سطر.\n1. نقطة أولى\n2. نقطة تانية"
    assert guard.drop_repeated_sentences(text).count("\n") == 2


def test_duplicate_sentence_still_dropped_with_breaks():
    text = "جملة طويلة تتكرر هنا.\nجملة طويلة تتكرر هنا.\nبعدها كلام جديد."
    fixed = guard.drop_repeated_sentences(text)
    assert fixed.count("جملة طويلة تتكرر هنا") == 1
    assert "بعدها كلام جديد" in fixed

def test_spacing_does_not_break_bold_marker():
    assert guard.tidy_spacing("**السبت:** المادة") == "**السبت:** المادة"


def test_spacing_does_not_break_bullet_marker():
    assert guard.tidy_spacing("خطوات:\n• نقطة") == "خطوات:\n• نقطة"

def test_broken_table_becomes_readable_lines():
    text = "الجدول:\n| اليوم | الأولى |\n|: --- |: --- |\n| الأول | رياضة |"
    fixed = guard.flatten_tables(text)
    assert "|" not in fixed
    assert "• الأول: رياضة" in fixed


def test_healthy_table_is_flattened_too():
    # العرض بيحط سطر فاضي بين كل صف، فالجدول الصح بيتكسر برضه، فبنتعامل معاه زي البايظ.
    text = "| اليوم | المادة |\n| --- | --- |\n| الأول | رياضة |"
    out = guard.flatten_tables(text)
    assert "|" not in out and "اليوم: المادة" in out


def test_plain_text_without_table_is_unchanged():
    assert guard.flatten_tables("خطوات بسيطة من غير جداول.") == "خطوات بسيطة من غير جداول."

def test_known_misspelling_is_fixed():
    assert guard.fix_spelling("رئا يوفقك وتجيب أعلى مجموع.") == "ربنا يوفقك وتجيب أعلى مجموع."


def test_another_known_misspelling_is_fixed():
    assert guard.fix_spelling("بالتفيق في مذاكرتك!") == "بالتوفيق في مذاكرتك!"


def test_dialect_words_are_never_touched():
    text = "دلوقتي إنت محتاج تحدد حاجه مهمة، وخلاص كده تمام."
    assert guard.fix_spelling(text) == text


def test_words_that_only_look_similar_are_left_alone():
    text = "الأنباء الجديدة عن الشركة، وهذه النتيجة، ولكني مشغول."
    assert guard.fix_spelling(text) == text


def test_spelling_inside_a_longer_word_is_left_alone():
    assert guard.fix_spelling("الأنباء") == "الأنباء"


def test_apply_guard_reports_spelling():
    fixed, fired = guard.apply_guard("بالتفيق في الامتحان.", first_reply=True)
    assert "spelling" in fired
    assert "بالتوفيق" in fixed

def test_misspelling_with_prefix_is_fixed():
    assert guard.fix_spelling("وبالتفيق للجميع") == "وبالتوفيق للجميع"

def test_shark_before_a_study_word_becomes_sharh():
    assert guard.fix_spelling("الشرك الدرس بطريقة بسيطة") == "الشرح الدرس بطريقة بسيطة"


def test_shark_in_its_real_meaning_is_left_alone():
    text = "الشرك بالله أعظم الذنوب."
    assert guard.fix_spelling(text) == text


def test_known_typo_with_letter_swap_is_fixed():
    assert guard.fix_spelling("هاذا هو الحل الصحيح.") == "هذا هو الحل الصحيح."


def test_another_letter_swap_typo_is_fixed():
    assert guard.fix_spelling("لاكن المحاولة الأولى صعبة.") == "لكن المحاولة الأولى صعبة."


def test_insha_allah_is_written_correctly():
    assert guard.fix_spelling("إنشاء الله تنجح.") == "إن شاء الله تنجح."

def test_inline_dollar_math_is_stripped_to_plain_text():
    assert guard.fix_math_text("حيث $F$ هي القوة") == "حيث F هي القوة"


def test_stray_double_dollar_is_removed():
    assert guard.fix_math_text("العلاقة: $F = m$ \\times a$$") == "العلاقة: F = m × a"


def test_display_math_becomes_readable_text():
    # الرسم كان بيتكسر ويطلع الفقرة خام، فبنحوّل المعادلة لنص مقروء.
    fixed = guard.fix_math_text("$$F = m \\times a$$")
    assert "$" not in fixed
    assert "F = m × a" in fixed


def test_latex_commands_become_readable_symbols():
    assert guard.fix_math_text("\\sqrt{25} و\\frac{a}{b}") == "√(25) و(a)/(b)"


def test_plain_text_without_math_is_unchanged():
    assert guard.fix_math_text("كلام عادي من غير رياضة.") == "كلام عادي من غير رياضة."

def test_superscript_is_converted():
    assert guard.fix_math_text("م/ث^2") == "م/ث²"


def test_subscript_is_converted():
    assert guard.fix_math_text("H_2O") == "H₂O"


def test_latex_text_wrapper_is_removed():
    assert guard.fix_math_text("\\text{القوة} = m") == "القوة = m"


def test_inline_dash_bullet_goes_on_its_own_line():
    text = "الجلسة الأولى: 50 دقيقة. - الجلسة الثانية: 50 دقيقة."
    fixed = guard.fix_lists(text)
    assert "\n\n\u200c• الجلسة الثانية" in fixed

def test_reply_ending_with_emoji_is_not_truncated():
    assert guard.looks_truncated("خلاص كده تمام، ذاكر شوية وارتاح 🙂") is False


def test_reply_ending_mid_word_is_still_truncated():
    assert guard.looks_truncated("أشعة الشمس بتنزل على كوكب الأرض ومعاها ألوان الط") is True

def test_a_broken_check_never_breaks_the_reply():
    original = guard.fix_lists

    def explode(text):
        raise RuntimeError("boom")

    guard.fix_lists = explode
    try:
        fixed, fired = guard.apply_guard("كلام عادي تمامًا.", first_reply=True)
    finally:
        guard.fix_lists = original
    assert fixed == "كلام عادي تمامًا."
    assert "lists" not in fired

def test_banned_address_term_is_removed():
    fixed = guard.fix_address("يا هلا بيك يا غالي، من عيوني الاتنين")
    assert "يا غالي" not in fixed
    assert fixed.startswith("يا هلا بيك")


def test_another_banned_term_is_removed():
    assert "يا صاحبي" not in guard.fix_address("خلاص يا صاحبي كده تمام")


def test_a_name_that_looks_like_a_banned_term_is_kept():
    assert guard.fix_address("يا عمر، ذاكر كويس") == "يا عمر، ذاكر كويس"


def test_apply_guard_reports_address():
    fixed, fired = guard.apply_guard("تمام يا باشا، ذاكر.", first_reply=True)
    assert "address" in fired

def test_generic_bank_phrase_does_not_swallow_a_specific_question():
    asked = {"ازاي", "اعرب", "كلمه", "علم", "نور", "في", "جمله"}
    assert not guard.bank_key_fits(asked, {"ازاي", "اعرب", "كلمه"})


def test_bank_phrase_still_matches_its_own_question():
    assert guard.bank_key_fits({"ازاي", "اعرب", "كلمه"}, {"ازاي", "اعرب", "كلمه"})


def test_bank_phrase_allows_two_extra_words():
    asked = {"طيب", "ازاي", "اعرب", "كلمه"}
    assert guard.bank_key_fits(asked, {"ازاي", "اعرب", "كلمه"})


def test_bank_phrase_that_is_not_inside_the_question_does_not_fit():
    assert not guard.bank_key_fits({"ازاي", "اذاكر"}, {"ازاي", "اعرب", "كلمه"})

def test_vague_short_question_does_not_pull_a_long_bank_answer():
    asked = {"ايه", "فرق"}
    key = {"ايه", "فرق", "بين", "حراره", "درجه", "حراره"}
    assert not guard.bank_short_fits(asked, key)


def test_short_question_close_to_a_bank_phrase_still_matches():
    assert guard.bank_short_fits({"ازاي", "اذاكر"}, {"ازاي", "اذاكر", "صح"})


def test_one_word_question_never_pulls_a_bank_answer():
    assert not guard.bank_short_fits({"سؤال"}, {"سؤال", "صعب"})


def test_a_question_that_is_not_inside_the_phrase_does_not_fit_short():
    assert not guard.bank_short_fits({"ازاي", "اذاكر"}, {"ازاي", "اعرب", "كلمه"})

def test_latex_spacing_command_does_not_reach_the_student():
    text = "عدد المولات = (الكتلة \\ بالجرام)/(الكتلة \\ المولية)"
    fixed, _ = guard.apply_guard(text, first_reply=False)
    assert "\\" not in fixed
    assert "الكتلة بالجرام" in fixed


def test_quad_spacing_is_removed_too():
    fixed, _ = guard.apply_guard("س = ٥\\quad و ص = ٣", first_reply=False)
    assert "\\" not in fixed

def test_flattering_nickname_is_removed():
    fixed = guard.fix_address("إنت قدها وبكرة تكسر الدنيا، بالتوفيق يا بطل!")
    assert "يا بطل" not in fixed
    assert "بالتوفيق" in fixed

def test_dollar_block_math_is_converted_not_passed_through():
    fixed = guard.fix_math_text("$$n = \\frac{m}{M}$$")
    assert "$" not in fixed
    assert "\\frac" not in fixed
    assert "(m)/(M)" in fixed


def test_dollar_block_with_arabic_does_not_leak_raw_latex():
    fixed, _ = guard.apply_guard("الكثافة: $$rho = \\frac{m}{V}$$ حيث الكتلة", first_reply=False)
    assert "$" not in fixed
    assert "\\frac" not in fixed
    assert "(m)/(V)" in fixed

def test_decorative_math_letters_become_normal_letters():
    assert guard.fix_math_letters("𝑛 = 𝑚/𝑀") == "n = m/M"
    assert guard.fix_math_letters("𝑑 = 𝑚/𝑉") == "d = m/V"


def test_a_number_glued_to_an_arabic_word_gets_a_space():
    fixed = guard.fix_number_spacing("يعني الـ80جرام دول بيساووا2مول")
    assert "الـ 80 جرام" in fixed
    assert "بيساووا 2 مول" in fixed


def test_correct_number_spacing_is_left_alone():
    text = "عيار 21 النهارده وآية 5"
    assert guard.fix_number_spacing(text) == text


def test_display_text_cleans_the_streamed_text():
    fixed = guard.display_text("قانون: $$n = \\frac{80}{40}$$ يعني الـ80جرام")
    assert "$" not in fixed
    assert "\\frac" not in fixed
    assert "n = (80)/(40)" in fixed
    assert "الـ 80 جرام" in fixed

def test_a_latex_command_split_across_two_lines_is_rejoined():
    text = "x = \\\nfrac{-b ± √(b² - 4ac)}{2a}"
    fixed = guard.fix_math_text(text)
    assert "frac" not in fixed
    assert "\\" not in fixed
    assert "(-b ± √(b² - 4ac))/(2a)" in fixed


def test_a_latex_command_split_by_a_space_is_rejoined():
    assert guard.fix_math_text("x = \\ frac{a}{b}") == "x = (a)/(b)"

def test_a_fraction_with_a_root_inside_is_converted():
    text = "x = \\frac{-b \\pm \\sqrt{b^2 - 4ac}}{2a}"
    fixed = guard.fix_math_text(text)
    assert "frac" not in fixed
    assert "(-b ± √(b² - 4ac))/(2a)" in fixed

def test_isolate_wraps_a_latin_run_that_has_numbers():
    fixed = guard.isolate_formulas("قيمتها 120 m في 8 ثواني")
    assert "\u200e120 m\u200e" in fixed


def test_isolate_does_not_use_the_full_isolate_marks():
    # العزل الكامل كان بيخلّي الجزء المعزول ينزل سطر لوحده
    fixed = guard.isolate_formulas("قيمتها 120 m في 8 ثواني")
    assert "\u2066" not in fixed and "\u2069" not in fixed


def test_isolate_keeps_a_bullet_outside_the_marked_run():
    fixed = guard.isolate_formulas("• a = 1")
    assert fixed.startswith("• ") and "\u200ea = 1\u200e" in fixed


def test_isolate_keeps_parentheses_outside_the_marked_run():
    fixed = guard.isolate_formulas("• a = 1 (معامل x²)")
    assert "\u200ea = 1\u200e" in fixed
    assert "(معامل \u200ex²\u200e)" in fixed


def test_isolate_leaves_pure_arabic_alone():
    text = "اتنين زائد اتنين يساوي أربعة"
    assert guard.isolate_formulas(text) == text


def test_latex_arrow_does_not_reach_the_screen_as_the_word_arrow():
    fixed = guard.fix_math_text("CH₄ + 2O₂ \\rightarrow CO₂ + 2H₂O")
    assert "→" in fixed and "arrow" not in fixed


def test_latex_to_and_left_arrows_are_mapped():
    assert "→" in guard.fix_math_text("2H₂ + O₂ \\to 2H₂O")
    assert "←" in guard.fix_math_text("x \\leftarrow 5")
    assert "⇌" in guard.fix_math_text("A + B \\rightleftharpoons C")


def test_latex_greek_letters_are_mapped():
    fixed = guard.fix_math_text("\\alpha + \\beta = \\gamma")
    assert fixed == "α + β = γ"


def test_latex_degree_and_infinity_are_mapped():
    assert guard.fix_math_text("الزاوية 90\\degree") .endswith("90°")
    assert "∞" in guard.fix_math_text("المالانهاية \\infty")


def test_an_unknown_latex_command_is_dropped_not_spelled_out():
    fixed = guard.fix_math_text("\\foo{bar} + 3")
    assert "foo" not in fixed and "bar" in fixed


def test_a_formula_split_over_two_lines_is_joined():
    assert guard.join_split_formulas("Δ\n= b² - 4ac") == "Δ = b² - 4ac"


def test_a_formula_cut_after_a_root_is_joined_without_a_space():
    fixed = guard.join_split_formulas("x = (-b ± √\nΔ))/(2a)")
    assert fixed == "x = (-b ± √Δ))/(2a)"


def test_arabic_lines_are_never_joined():
    text = "• الحل الأول بالموجب:\nx = 3"
    assert guard.join_split_formulas(text) == text


def test_dialect_fixes_the_stiff_greeting():
    assert guard.fix_dialect("أهلاً بك.") == "أهلاً بيك."


def test_dialect_turns_walis_into_we_mish():
    assert guard.fix_dialect("وليس لها اتجاه") == "ومش لها اتجاه"


def test_dialect_turns_maan_into_ma_baad():
    assert guard.fix_dialect("المقدار والاتجاه معاً") == "المقدار والاتجاه مع بعض"


def test_dialect_turns_aydan_into_kaman():
    assert guard.fix_dialect("وهي أيضاً كمية متجهة") == "وهي كمان كمية متجهة"


def test_dialect_leaves_a_word_that_only_contains_the_phrase_alone():
    # «ليست» فيها «ليس» لكنها كلمة تانية، والجدول بيتطابق على الكلمة كاملة
    assert guard.fix_dialect("وهي ليست كذلك") == "وهي ليست كذلك"


def test_dialect_leaves_normal_egyptian_untouched():
    text = "بص يا صاحبي، دي حاجة سهلة ومش محتاجة تعقيد"
    assert guard.fix_dialect(text) == text


def test_dialect_does_not_rewrite_a_word_the_user_quoted():
    # الطالب سأل عن كلمة «أيضاً» بنفسه، فمينفعش الرد يقول كلمة «كمان» معناها
    text = 'كلمة "أيضاً" معناها في اللغة "كذلك"'
    assert guard.fix_dialect(text) == text


def test_dialect_still_fixes_outside_the_quotes():
    fixed = guard.fix_dialect('كلمة «أيضاً» بتعني زيادة، وفهمت الدرس أيضاً.')
    assert fixed == 'كلمة «أيضاً» بتعني زيادة، وفهمت الدرس كمان.'


def test_persian_yeh_inside_an_arabic_word_is_repaired():
    assert guard.fix_script_mixing("وب\u06ccنعكس الضوء") == "وبينعكس الضوء"


def test_persian_kaf_inside_an_arabic_word_is_repaired():
    assert guard.fix_script_mixing("كلمة \u06a9بيرة") == "كلمة كبيرة"


def test_urdu_heh_inside_an_arabic_word_is_repaired():
    assert guard.fix_script_mixing("\u06beنا") == "هنا"


def test_urdu_yeh_barree_is_repaired():
    assert guard.fix_script_mixing("جاء\u06d2") == "جاءي"


def test_persian_digits_become_arabic_digits():
    assert guard.fix_script_mixing("العدد ۱۲۳") == "العدد ١٢٣"


def test_correct_arabic_with_diacritics_is_untouched():
    text = "العلمُ نورٌ والجهلُ ظلامٌ"
    assert guard.fix_script_mixing(text) == text


def test_minus_after_an_exponent_stays_outside_the_superscript():
    # «b^2-4ac» كان بيتحوّل لـ «b²⁻⁴ac»: الناقص ٤ كان بيتحسب جزء من الأس.
    assert guard.fix_math_text("b^2-4ac") == "b²-4ac"


def test_quadratic_formula_from_latex_keeps_the_minus_four():
    fixed = guard.fix_math_text("\\frac{-b \\pm \\sqrt{b^2-4ac}}{2a}")
    assert "b²-4ac" in fixed
    assert "⁻" not in fixed


def test_braced_exponent_still_takes_several_symbols():
    assert guard.fix_math_text("x^{2n}") == "x²ⁿ"


def test_unbraced_exponent_keeps_a_sign_and_one_symbol():
    assert guard.fix_math_text("10^-8") == "10⁻⁸"
    assert guard.fix_math_text("3×10^8") == "3×10⁸"


def test_chemistry_subscripts_with_two_digits_are_untouched():
    # الأُسفل سايب زي ما هو: الصيغ الكيميائية بتتكتب من غير قوسين.
    assert guard.fix_math_text("C_6H_12O_6") == "C₆H₁₂O₆"


def test_a_link_survives_the_spacing_rules():
    text = "المصدر: https://www.britannica.com/science/photosynthesis"
    assert guard.apply_guard(text)[0] == text


def test_a_link_inside_a_sentence_is_not_spaced_out():
    text = "شوف https://example.com/a_b?x=1 هنا"
    assert guard.display_text(text) == text


def test_inline_code_is_left_alone():
    text = "الكود: `x = user_name` وبعدين print(x)"
    assert guard.apply_guard(text)[0] == text


def test_an_identifier_with_an_underscore_is_not_subscripted():
    text = "المتغير اسمه user_name في بايثون."
    assert guard.apply_guard(text)[0] == text


def test_a_file_name_keeps_its_dot():
    text = "شوف ملف reply_guard.py وبعده app.py"
    assert guard.apply_guard(text)[0] == text


def test_math_subscripts_still_work():
    assert guard.fix_math_text("a_1 + a_2") == "a₁ + a₂"
    assert guard.fix_math_text("H_2O") == "H₂O"


def test_an_answer_that_is_only_a_link_is_not_truncated():
    assert guard.looks_truncated("https://www.britannica.com/science/photosynthesis") is False


def test_an_answer_ending_with_a_link_is_not_truncated():
    assert guard.looks_truncated("شوف الشرح من هنا https://example.com/lesson-one") is False


def test_a_cut_off_sentence_is_still_detected():
    assert guard.looks_truncated("الجملة دي اتقطعت في النص وخلصت بكلمة ناقص") is True


def test_sine_keeps_its_name():
    # «\sin(30°)» كانت بتطلع «(30°)» - الدالة نفسها كانت بتتشال.
    assert guard.fix_math_text("\\sin(30°) = 0.5") == "sin(30°) = 0.5"


def test_log_keeps_its_name_and_subscript():
    assert guard.fix_math_text("\\log_{10} 100 = 2") == "log₁₀ 100 = 2"


def test_sinh_is_not_mistaken_for_sin():
    assert guard.fix_math_text("\\sinh x") == "sinh x"


def test_a_vector_keeps_its_letter():
    assert guard.fix_math_text("\\vec{F} = m\\vec{a}") == "F = ma"


def test_a_barred_letter_keeps_its_letter():
    assert guard.fix_math_text("\\bar{x} = 5") == "x = 5"


def test_lim_with_a_braced_subscript_reads_as_parentheses():
    assert guard.fix_math_text("\\lim_{x \\to 0} x") == "lim(x → 0) x"


def test_escaped_percent_becomes_a_percent():
    assert guard.fix_math_text("50\\% من الطلبة") == "50% من الطلبة"


def test_a_formula_broken_at_a_letter_is_joined_back():
    text = "log_b(x ·\ny) = log\n_b(x) + log_b(y)"
    assert guard.join_split_formulas(text) == "log_b(x · y) = log_b(x) + log_b(y)"


def test_a_formula_ending_in_an_operator_is_joined():
    text = "2x + 3 =\n7"
    assert guard.join_split_formulas(text) == "2x + 3 = 7"


def test_prose_after_a_formula_is_not_joined():
    text = "v = d/t\nVelocity هي السرعة"
    assert guard.join_split_formulas(text) == text


def test_a_numbered_list_is_not_joined():
    text = "1. الجهد\n2. التيار"
    assert guard.join_split_formulas(text) == text


def test_arabic_prose_with_an_operator_tail_is_not_joined():
    text = "المسافة = 120 ×\n5 = 600 متر"
    assert guard.join_split_formulas(text) == text


def test_a_formula_split_across_blank_lines_is_joined():
    text = "قانون اللوغاريتم:\n\nlog_b(x ·\n\ny) = log\n\n_b(x) + log_b(y)\n\nحيث b هو الأساس."
    fixed = guard.join_split_formulas(text)
    assert "log_b(x · y) = log_b(x) + log_b(y)" in fixed
    assert "\n\nحيث" in fixed


def test_several_inline_bullets_become_separate_bullets():
    fixed = guard.fix_lists("فيه 3 حاجات: * السرعة * المسافة * الزمن")
    assert fixed.count("•") == 3
    assert "*" not in fixed


def test_multiplication_with_stars_is_untouched():
    text = "الطول × العرض = 3 * 4 = 12"
    assert guard.fix_lists(text) == text


def test_arabic_digit_multiplication_is_untouched():
    text = "٢ * ٣ * ٤"
    assert guard.fix_lists(text) == text


def test_a_single_star_in_prose_is_untouched():
    text = "السرعة * الزمن = المسافة"
    assert guard.fix_lists(text) == text


def test_bank_numbered_list_keeps_its_numbers():
    text = "1. القصور الذاتي: الجسم الساكن يظل ساكن.\n2. القانون الثاني: ق = ك × ج."
    out = guard.expand_equations(text)
    assert out.count("\u200c.") == 2
    assert "1\u200c." in out and "2\u200c." in out


def test_bank_bullet_list_keeps_a_bullet():
    out = guard.expand_equations("- السرعة = 5 m/s\n- الوحدة متر لكل ثانية")
    assert out.count("\u200c\u2022") == 2


def test_number_marker_does_not_become_markdown_list():
    out = guard.expand_equations("3. المعادلة: x = 5")
    assert out.startswith("3\u200c.")


def test_already_shielded_list_is_not_shielded_twice():
    text = "1\u200c. القوة F = 20 N"
    assert guard.expand_equations(text) == text


def test_number_marker_survives_a_split_formula():
    out = guard.expand_equations("1. القوة = الكتلة × العجلة (ق = ك × ج)")
    assert out.startswith("1\u200c.")
    assert "ق = ك × ج" in out


def test_number_inside_the_line_is_not_a_marker():
    out = guard.expand_equations("الخطوة 1. القوة = 5 N")
    assert "\u200c" not in out.split("الخطوة")[0]


def test_display_flattens_a_broken_table():
    text = ("وده بيبان في الجدول ده:\n\n"
            "| وجه المقارنة | الحرارة | درجة الحرارة |\n"
            "|: --- |: --- |: --- |\n"
            "| التعريف | صورة من صور الطاقة. | مقياس لمتوسط الحركة. |")
    out = guard.display_text(text)
    assert "|" not in out
    assert "الحرارة — درجة الحرارة" in out


def test_display_flattens_a_valid_table():
    text = "الجدول:\n\n| وجه المقارنة | الحرارة |\n| --- | --- |\n| التعريف | طاقة. |"
    assert guard.display_text(text).count("|") == 0


def test_display_leaves_a_lone_pipe_alone():
    text = "س = 5 | ص = 7"
    assert guard.display_text(text) == text


def test_html_break_becomes_a_space():
    out = guard.display_text("العلاقة: <C = m × c<br>حيث m الكتلة")
    assert "<br>" not in out and "c حيث" in out


def test_html_break_inside_a_table_cell():
    text = "| الرمز | C | c |\n|: --- |: --- |: --- |\n| العلاقة | <C = m × c<br> | حيث m الكتلة |"
    out = guard.display_text(text)
    assert "|" not in out and "<br>" not in out


def test_hidden_direction_mark_does_not_hide_a_table():
    mark = "\u200f"
    text = ("مقارنة:\n\n"
            + mark + "| وجه المقارنة | الكتلة | الوزن |\n\n"
            + mark + "|: --- |: --- |: --- |\n\n"
            + mark + "| التعريف | مادة. | قوة. |")
    out = guard.display_text(text)
    assert "|" not in out
    assert "\u200f" not in out


def test_direction_mark_is_stripped_from_line_starts():
    assert guard.strip_bidi_marks("\u200fسطر\n\u202aسطر تاني") == "سطر\nسطر تاني"


def test_direction_mark_inside_a_line_is_kept():
    text = "قبل \u200f بعد"
    assert guard.strip_bidi_marks(text) == text


def test_zero_width_space_before_a_table_row():
    mark = "\u200b"
    text = ("مقارنة:\n\n" + mark + "| وجه | أ | ب |\n\n" + mark + "|: --- |: --- |: --- |\n\n"
            + mark + "| تعريف | س. | ص. |")
    assert "|" not in guard.display_text(text)


def test_zero_width_joiner_before_a_table_row():
    mark = "\u200c"
    text = ("مقارنة:\n\n" + mark + "| وجه | أ | ب |\n\n" + mark + "|: --- |: --- |: --- |\n\n"
            + mark + "| تعريف | س. | ص. |")
    assert "|" not in guard.display_text(text)


def test_well_formed_table_is_also_flattened():
    text = "مقارنة:\n\n| وجه | أ | ب |\n| --- | --- | --- |\n| تعريف | س. | ص. |"
    out = guard.expand_equations(guard.display_text(text))
    assert "|" not in out
    assert "وجه: أ — ب" in out


def test_list_number_inside_a_formula_line_starts_its_own_block():
    out = guard.expand_equations("V = 10 2. طبق في قانون الكثافة:")
    blocks = out.split("\n\n")
    assert "V = 10" in blocks
    assert any(b.startswith("2\u200c.") for b in blocks)
    assert "V = 10 2" not in out


def test_worked_example_keeps_its_steps_separate():
    text = ("1. حدد الكتلة والحجم:\n\nm = 78\n\nV = 10 2. طبق في قانون الكثافة:\n\n"
            "ρ = (78)/(10) 3. الناتج النهائي\n\nρ = 7.8 g/cm³")
    out = guard.expand_equations(guard.display_text(text))
    assert out.count("\u200c.") == 3
    assert "10 2" not in out and "10) 3" not in out


def test_two_arabic_labelled_equations_split_into_two_blocks():
    out = guard.expand_equations(guard.display_text("الطاقة = 20 × 5 الطاقة = 100 J"))
    assert out == "الطاقة = 20 × 5\n\nالطاقة = 100 J"


def test_equation_with_equals_is_not_glued_to_a_previous_number():
    out = guard.expand_equations(guard.display_text("الطاقة الحركية = 0.5 × 20 × 5^2 الطاقة الحركية = 250 J"))
    assert out.count("\n\n") == 1


def test_a_single_equation_chain_stays_on_one_line():
    text = "المسافة = 5 م/ث × 4 ث = 20 م"
    assert guard.expand_equations(guard.display_text(text)) == text


def test_a_sentence_is_not_split_inside_parentheses():
    text = "2. التعويض بالقيم المعطاة (الكتلة = 20 كجم، السرعة = 5 م/ث)"
    out = guard.expand_equations(guard.display_text(text))
    assert out.count("\n\n") == 0
    assert "= 20 كجم" in out


def test_three_latin_equations_split_after_a_superscript():
    text = "KE = (1)/(2) m v² KE = (1)/(2) × 20 × 5² KE = 10 × 25"
    out = guard.expand_equations(guard.display_text(text))
    assert out.count("\n\n") == 2


def test_worked_steps_separated_by_arrows_become_blocks():
    text = "مثال: ٣ س - ٥ = ١٠ ← ٣ س = ١٥ ← س = ٥."
    out = guard.expand_equations(guard.display_text(text))
    assert out == "مثال: ٣ س - ٥ = ١٠\n\n٣ س = ١٥\n\nس = ٥."


def test_chemistry_arrow_is_not_a_step_split():
    text = "H₂ + O₂ → H₂O"
    assert guard.expand_equations(guard.display_text(text)) == text


def test_superscript_is_not_orphaned_from_its_letter():
    out = guard.expand_equations(guard.display_text("a^m × a ⁿ = a^(m+n)"))
    assert out.count("\n\n") == 0 and "ⁿ" in out


def test_english_word_glued_to_arabic_is_removed():
    assert guard.display_text("ركز على الاستنتاجand والقوانين.") == "ركز على الاستنتاج والقوانين."


def test_stray_english_and_becomes_waw():
    assert guard.display_text("افهم القوانين and التطبيقات.") == "افهم القوانين والتطبيقات."


def test_stray_english_or_becomes_aw():
    assert guard.display_text("ده صح or غلط؟") == "ده صح أو غلط؟"


def test_latin_word_next_to_arabic_gets_a_space():
    assert guard.display_text("بيدرس ExcelوPython") == "بيدرس Excel وPython"


def test_truncated_taala_becomes_taala():
    assert guard.display_text("تعل نتعرف على كل طريقة") == "تعالى نتعرف على كل طريقة"


def test_taala_phrase_keeps_its_prefix():
    assert guard.display_text("وتعل نتعرف على الفرق") == "وتعالى نتعرف على الفرق"


def test_value_in_brackets_stays_on_one_line():
    out = guard.expand_equations("• المقاومة (R = 5) أوم.")
    assert "\n\n" not in out and "R = 5" in out


def test_bracketed_value_keeps_its_full_stop():
    out = guard.expand_equations("• التيار (I = 3) أمبير.")
    assert out.rstrip().endswith("أمبير.")


def test_midline_numbered_step_still_splits():
    out = guard.expand_equations("V = 10 2. طبق في القانون")
    assert len(out.split("\n\n")) == 2


def test_underscore_subscript_becomes_real_subscript():
    assert guard.display_text("CaCO_3 → CaO + CO_2") == "CaCO₃ → CaO + CO₂"


def test_braced_subscript_and_guard_path():
    text, _fired = guard.apply_guard("H_2O و CO_{2}", first_reply=False)
    assert text == "H₂O و CO₂"


def test_subscript_at_the_end_of_a_formula_is_converted():
    assert guard.display_text("CaCO_3") == "CaCO₃"


def test_code_span_subscript_left_alone():
    assert guard.display_text("`code_1` و CaCO_3") == "`code_1` و CaCO₃"


def test_underscore_word_is_not_a_subscript():
    assert guard.display_text("snake_case_name") == "snake_case_name"


def test_heat_over_arrow_becomes_a_real_arrow():
    text, _ = guard.apply_guard(r"Cu(OH)_2 \xrightarrow{\Delta} CuO + H_2O", first_reply=False)
    assert text == "Cu(OH)₂ → (حرارة) CuO + H₂O"


def test_bare_brace_heat_becomes_a_real_arrow():
    text, _ = guard.apply_guard("CaCO₃ {Δ} CaO + CO₂", first_reply=False)
    assert text == "CaCO₃ → (حرارة) CaO + CO₂"


def test_curly_set_is_not_turned_into_an_arrow():
    text, _ = guard.apply_guard("مجموعة {1، 2، 3} أرقام", first_reply=False)
    assert text == "مجموعة {1، 2، 3} أرقام"


def test_braced_exponent_inside_a_fraction_still_divides():
    text, _ = guard.apply_guard(r"x = \frac{-b \pm \sqrt{b^{2} - 4ac}}{2a}", first_reply=False)
    assert text == "x = (-b ± √(b² - 4ac))/(2a)"


def test_sqrt_with_braced_exponent():
    text, _ = guard.apply_guard(r"\sqrt{x^{2}+y^{2}}", first_reply=False)
    assert text == "√(x²+y²)"


def test_colon_glued_to_a_word_is_spaced_in_the_saved_answer():
    text, _ = guard.apply_guard("4. البطين الأيمن:لما بينقبض", first_reply=False)
    assert "الأيمن: لما" in text


def test_a_time_is_not_split_after_its_colon():
    text, _ = guard.apply_guard("الساعة 12:30 دلوقتي", first_reply=False)
    assert "12:30" in text


def test_dash_bullets_are_not_glued_into_one_line():
    text, _ = guard.apply_guard("• لوغاريتم الواحد\n- log_b(1) = 0\n- log_b(b) = 1", first_reply=False)
    assert text.count("\n") == 2 and text.count("•") == 3


def test_a_real_continuation_line_still_joins():
    text, _ = guard.apply_guard("b²\n- 4ac", first_reply=False)
    assert text == "b² - 4ac"


def test_braced_exponent_with_a_function_becomes_readable():
    text, _ = guard.apply_guard("b^{log_b(x)} = x", first_reply=False)
    assert text == "b^(log_b(x)) = x"


def test_numeric_braced_exponent_still_becomes_a_superscript():
    text, _ = guard.apply_guard("10^{-3}", first_reply=False)
    assert text == "10⁻³"


def test_two_dash_bullets_in_a_row_stay_separate():
    text, _ = guard.apply_guard("- log_b(1) = 0\n- log_b(b) = 1", first_reply=False)
    assert text.count("\n") == 1 and text.count("•") == 2


def test_two_items_separated_by_a_dash_are_split():
    text, _ = guard.apply_guard(
        "• لوغاريتم الواحد دايمًا: log_b(1) = 0 - لوغاريتم العدد لنفس الأساس بيساوي واحد: log_b(b) = 1",
        first_reply=False)
    assert text.count("•") == 2 and "0\n" in text


def test_a_dash_between_two_arabic_words_is_left_alone():
    text, _ = guard.apply_guard("الطاقة - الكتلة", first_reply=False)
    assert text == "الطاقة - الكتلة"


def test_a_flattened_table_row_with_formulas_stays_one_line():
    text = "• المعادلة الأساسية: V = I × R — P = V × I"
    out = guard.expand_equations(guard.apply_guard(text, first_reply=False)[0])
    assert "\n\n" not in out and "—" in out


def test_ionic_charge_signs_become_superscripts():
    text, _ = guard.apply_guard("H^+ + Cl^-", first_reply=False)
    assert text == "H⁺ + Cl⁻"


def test_a_subscript_followed_by_a_superscript_still_converts():
    text, _ = guard.apply_guard("SO_4²⁻", first_reply=False)
    assert text == "SO₄²⁻"


def test_bold_markers_never_reach_the_screen():
    assert "**" not in guard.display_text("x - y = 2 **\n\nالخطوة الأولى:** هنجمع")


def test_bold_markers_are_removed_from_the_saved_answer():
    text, _ = guard.apply_guard("x - y = 2 **\n\nالخطوة الأولى:** هنجمع", first_reply=False)
    assert "**" not in text


def test_two_equations_with_a_lowercase_variable_split():
    out = guard.isolate_formulas(guard.expand_equations(guard.apply_guard("x = (9)/(3) x = 3", first_reply=False)[0]))
    assert out.count("\n\n") == 1


def test_a_system_of_two_equations_splits_even_with_a_minus_term():
    out = guard.isolate_formulas(guard.expand_equations(guard.apply_guard("2x + y = 7 x - y = 2", first_reply=False)[0]))
    assert out.count("\n\n") == 1


def test_chinese_characters_glued_to_an_arabic_word_are_removed():
    text, _ = guard.apply_guard("على المدى的长. عشان كده", first_reply=False)
    assert text == "على المدى. عشان كده"


def test_a_standalone_foreign_script_word_is_removed_too():
    # القاعدة القديمة كانت بتسيب CJK الواقف لوحده؛ اتغيّرت بعد ما الموديل كتب
    # كلمة عبرية («בדיוק») واقفة وسط جملة عربية وطلعت على الشاشة.
    text, _ = guard.apply_guard("كلمة 中文 عربية", first_reply=False)
    assert "中文" not in text
    assert "كلمة" in text and "عربية" in text


def test_a_coefficient_term_after_a_number_starts_a_new_equation():
    out = guard.isolate_formulas(guard.expand_equations(guard.apply_guard("(2x + x) + (y - y) = 7 + 2 3x = 9", first_reply=False)[0]))
    assert out.count("\n\n") == 1 and "3x = 9" in out


# ===== تعريف إيما بنفسها بعد قرار إياد (٢٣ ديسمبر) =====
# «أنا مساعدة ذكية» ممنوعة، والتعريف بيبقى «أنا إيما» في أول رد بس.


def test_banned_intro_becomes_ana_ema_on_first_reply():
    text = "أنا مساعدة ذكية، وجاهزة أساعدك. خلينا نبدأ بالمعادلة."
    fixed, _fired = guard.apply_guard(text, first_reply=True)
    assert fixed.startswith("أنا إيما، مساعدتك في المذاكرة.")
    assert "مساعدة ذكية" not in fixed
    assert "خلينا نبدأ بالمعادلة" in fixed


def test_named_intro_kept_on_first_reply():
    text = "أنا إيما، مساعدتك في المذاكرة. خلينا نمسكها من الأول."
    fixed, _fired = guard.apply_guard(text, first_reply=True)
    assert fixed.startswith("أنا إيما")
    assert "خلينا نمسكها من الأول" in fixed


def test_named_intro_stripped_after_first_reply():
    text = "أنا إيما، مساعدتك في المذاكرة. خلينا نمسكها من الأول."
    fixed, _fired = guard.apply_guard(text, first_reply=False)
    assert not fixed.startswith("أنا إيما")
    assert fixed.startswith("خلينا نمسكها من الأول")


def test_named_intro_kept_when_asked_about_herself():
    text = "أنا إيما، مساعدتك في المذاكرة. اتعملت عشان أساعدك."
    fixed, _fired = guard.apply_guard(text, first_reply=False, asked_about_self=True)
    assert fixed.startswith("أنا إيما")


# جملة التعريف في أول رد ثابتة من التطبيق، مش من الموديل
def test_first_reply_intro_is_canonical():
    text = "أنا إيما، مساعدتك في والمذاكرة. إنت بتسأل سؤال مهم."
    fixed, _fired = guard.apply_guard(text, first_reply=True)
    assert fixed.startswith("أنا إيما، مساعدتك في المذاكرة.")
    assert "إنت بتسأل سؤال مهم" in fixed


def test_first_reply_intro_untouched_when_already_canonical():
    text = "أنا إيما، مساعدتك في المذاكرة. إنت بتسأل سؤال مهم."
    fixed, _fired = guard.apply_guard(text, first_reply=True)
    assert fixed == text


def test_intro_is_not_injected_when_the_model_skipped_it():
    # لو الموديل مدخلش تعريف، مش بنلزق تعريف في نص الإجابة
    text = "بتحصل لخبطة في الأول، بس الفكرة إننا بنوازن عشان قانون بقاء الكتلة."
    fixed, _fired = guard.apply_guard(text, first_reply=True)
    assert "أنا إيما" not in fixed


# التعريف مسموح في أول رسالة بس، وبس لو كانت تحية أو سؤال عنها
def test_no_intro_when_the_first_message_is_a_direct_question():
    answer = "أنا إيما، مساعدتك في المذاكرة. بنوازن عشان قانون حفظ الكتلة."
    fixed, _fired = guard.guard_answer([answer], (), "مش فاهم ليه بنوازن المعادلة؟")
    assert not fixed.startswith("أنا إيما")
    assert "بنوازن عشان قانون حفظ الكتلة" in fixed


def test_intro_kept_when_the_first_message_is_a_greeting():
    answer = "أنا إيما، مساعدتك في المذاكرة. أهلاً بيك، نبدأ منين؟"
    fixed, _fired = guard.guard_answer([answer], (), "السلام عليكم")
    assert fixed.startswith("أنا إيما")


def test_intro_kept_when_the_first_message_asks_who_she_is():
    answer = "أنا إيما، مساعدتك في المذاكرة. اتعملت عشان أساعدك."
    fixed, _fired = guard.guard_answer([answer], (), "انتي مين؟")
    assert fixed.startswith("أنا إيما")


def test_greeting_detector():
    assert guard.wants_greeting("السلام عليكم")
    assert guard.wants_greeting("إزيك يا إيما")
    assert guard.wants_greeting("هاي")
    assert not guard.wants_greeting("مش فاهم ليه بنوازن المعادلة؟")


# حروف من خط عبري/أرمني وسط كلام عربي بتتشال (شوفنا «בדיוק» في رد حقيقي)
def test_hebrew_word_inside_arabic_is_removed():
    text = "الذرات لازم تطلع زي ما هي בדיוק في النواتج."
    fixed = guard.fix_script_mixing(text)
    assert "בדיוק" not in fixed
    assert "زي ما هي" in fixed and "في النواتج" in fixed


def test_pure_arabic_is_untouched_by_the_script_rule():
    text = "الذرات لازم تطلع زي ما هي في النواتج، من غير ما يضيع منها حاجة."
    assert guard.fix_script_mixing(text) == text


def test_cjk_still_removed_next_to_arabic():
    fixed = guard.fix_script_mixing("الكلمة دي 中文 جوه جملة عربية")
    assert "中文" not in fixed


def test_up_down_slip_fixed_in_the_speed_sentence():
    text = "وطالما السرعة مش بتزيد ولا بتقتل، يبقى التسارع صفر."
    fixed = guard.fix_spelling(text)
    assert "ولا بتقل" in fixed
    assert "بتقتل" not in fixed


def test_the_word_kill_is_left_alone_elsewhere():
    text = "القطة بتقتل الفار."
    assert guard.fix_spelling(text) == text


# التعريف بيتحط من التطبيق نفسه لو الموديل نساه في أول رد على تحية
def test_intro_is_added_when_the_model_skips_it_on_a_greeting():
    fixed, fired = guard.guard_answer(["مساء النور. تحب نراجع حاجة؟"], (), "مساء الخير")
    assert fixed == "مساء النور. أنا إيما، مساعدتك في المذاكرة. تحب نراجع حاجة؟"
    assert "intro_ensure" in fired


def test_intro_goes_after_the_greeting_back_not_before_it():
    fixed, _fired = guard.guard_answer(["صباح النور. لو عندك سؤال دراسي أنا معاك."], (), "صباح الخير")
    assert fixed.startswith("صباح النور. أنا إيما")
    assert fixed.count("أنا إيما") == 1


def test_intro_added_when_the_reply_is_only_a_greeting_back():
    fixed, _fired = guard.guard_answer(["صباح النور"], (), "صباح الخير")
    assert fixed == "صباح النور. أنا إيما، مساعدتك في المذاكرة."


def test_no_second_intro_when_the_model_already_wrote_it():
    answer = "أنا إيما، مساعدتك في المذاكرة. أهلاً بيك، نبدأ منين؟"
    fixed, _fired = guard.guard_answer([answer], (), "السلام عليكم")
    assert fixed.count("أنا إيما") == 1


def test_no_intro_added_on_a_direct_question():
    fixed, _fired = guard.guard_answer(["بنوازن عشان قانون حفظ الكتلة."], (), "مش فاهم ليه بنوازن المعادلة؟")
    assert fixed == "بنوازن عشان قانون حفظ الكتلة."


def test_no_intro_added_after_the_first_message():
    fixed, _fired = guard.guard_answer(["مساء النور. تحب نراجع حاجة؟"], ("مساء الخير",), "مساء الخير")
    assert "أنا إيما" not in fixed


def test_intro_added_for_a_self_question_when_the_model_skipped_it():
    fixed, _fired = guard.guard_answer(["اتعملت عشان أساعدك في المذاكرة."], (), "انتي مين؟")
    assert fixed.startswith("أنا إيما، مساعدتك في المذاكرة.")


# لفّ البدائل: نفس السؤال المحفوظ ما ياخدش نفس الصياغة كل مرة
def test_variant_rotation_walks_all_options_then_wraps():
    slot = "test:rotate:a"
    got = [guard.next_variant(slot, ("one", "two", "three")) for _ in range(4)]
    assert got == ["one", "two", "three", "one"]


def test_single_option_never_rotates():
    assert guard.next_variant("test:rotate:b", ("only",)) == "only"
    assert guard.next_variant("test:rotate:b", ()) == ""


def test_tied_bank_answers_alternate():
    slot = "test:rotate:c"
    items = ["first answer", "second answer"]
    got = [guard.rotate_tied(slot, items) for _ in range(3)]
    assert got == ["first answer", "second answer", "first answer"]


def test_rotate_tied_with_no_items():
    assert guard.rotate_tied("test:rotate:d", []) is None


# التكرار المقصود في المصري مايتشالش («خطوة خطوة» مش غلطة كتابة)
def test_deliberate_repetition_survives():
    for text in ("خطوة خطوة هتوصل.", "شوية شوية والدنيا تحلو.", "جزء جزء من الدرس."):
        assert guard.drop_repeated_sentences(text) == text


def test_accidental_repetition_still_dropped():
    assert guard.drop_repeated_sentences("الانقسام الانقسام بيحصل في الخلية.") == \
        "الانقسام بيحصل في الخلية."


# «يا إنت» نداء ممنوع (إياد طلبه) وكان بيرجع من الموديل رغم تعليمات النص
def test_bare_vocative_is_removed():
    text = "سلامتك ألف سلامة يا إنت، واضح إن اليوم كان طويل وصعب عليك."
    assert guard.fix_address(text) == "سلامتك ألف سلامة، واضح إن اليوم كان طويل وصعب عليك."


def test_feminine_address_to_her_is_kept():
    assert guard.fix_address("يا إنتي فهمتي؟") == "يا إنتي فهمتي؟"


# نداء بالاسم في أول الرد ممنوع، حتى لو المستخدم قال اسمه
def test_leading_vocative_is_stripped():
    text = "يا كريم، عشان تحل المعادلة دي هدفنا نخلي الرمز لوحده."
    assert guard.strip_leading_vocative(text) == "عشان تحل المعادلة دي هدفنا نخلي الرمز لوحده."


def test_vocative_anywhere_is_stripped():
    assert guard.strip_leading_vocative("خلاص يا كريم، هنكمل بكرة.") == "خلاص، هنكمل بكرة."
    assert guard.strip_leading_vocative("شكراً يا كريم") == "شكراً"


def test_ya_rab_is_left_alone():
    assert guard.strip_leading_vocative("يا رب، ساعدني.") == "يا رب، ساعدني."


def test_ya_tara_is_not_mistaken_for_a_vocative():
    text = "يا ترى إيه السبب في كده؟"
    assert guard.strip_leading_vocative(text) == text


# التعريف كان بيفضل في نص الرد لما يجي بعد أول جملة
def test_intro_in_the_middle_is_stripped_when_not_allowed():
    text = "أهلاً بيك. أنا إيما، مساعدتك في المذاكرة. نورتني، تحب نبدأ بإيه؟"
    fixed, fired = guard.guard_answer([text], (), "أنا اسمي مصطفى")
    assert "أنا إيما" not in fixed
    assert fixed.startswith("أهلاً بيك. نورتني")


def test_intro_in_the_middle_is_kept_on_a_greeting():
    text = "أهلاً بيك. أنا إيما، مساعدتك في المذاكرة. نورتني، تحب نبدأ بإيه؟"
    fixed, _fired = guard.guard_answer([text], (), "السلام عليكم")
    assert "أنا إيما، مساعدتك في المذاكرة." in fixed


def test_heat_arrow_is_written_in_words():
    # شرط الحرارة يتكتب «→ (حرارة)» بدل «→Δ»
    assert guard.fix_math_text("A \\xrightarrow{\\Delta} B") == "A → (حرارة) B"
    assert guard.fix_math_text("{\\Delta}") == "→ (حرارة)"
    # السهم العادي من غير شرط زي ما هو
    assert "→" in guard.fix_math_text("A \\xrightarrow{حرارة} B")


def test_english_reply_gets_no_arabic_intro():
    english = "Hiccups happen when your diaphragm gets irritated."
    assert guard.ensure_intro(english, first_reply=True) == english
    arabic = "صباح الخير."
    assert guard.INTRO_LINE in guard.ensure_intro(arabic, first_reply=True)


def test_the_split_hamza_typo_in_ieh_is_repaired():
    """«قد إأيه» ظهرت في رد فيزياء حقيقي، والصح «قد إيه»."""
    assert guard.fix_spelling("بسرعة قد إأيه وفي أي اتجاه") == "بسرعة قد إيه وفي أي اتجاه"
    assert guard.fix_spelling("إأيه رأيك؟") == "إيه رأيك؟"


def test_the_correct_ieh_is_never_touched():
    for text in ("الكلمة إيه دي", "يعني إيه كده", "قول لي إيه اللي حصل"):
        assert guard.fix_spelling(text) == text


def test_hadhaaker_is_repaired_and_haadha_is_not():
    """«هاذاكر» ظهرت في رد مذاكرة حقيقي، والصح «هذاكر»."""
    assert guard.fix_spelling("بدل «هاذاكر رياضة»") == "بدل «هذاكر رياضة»"
    assert guard.fix_spelling("هذاكر النهاردة") == "هذاكر النهاردة"


def test_no_space_is_added_before_a_closing_quote_or_bracket():
    """«كده؟» مش «كده؟ »: قاعدة المسافة بعد الترقيم مكانتش بتستثني الأقفال."""
    assert guard.tidy_spacing("«لماذا لا تذهب؟»، وبعدها كلام") == "«لماذا لا تذهب؟»، وبعدها كلام"
    assert guard.tidy_spacing("(كده؟)") == "(كده؟)"
    assert guard.tidy_spacing("[إيه؟]") == "[إيه؟]"


def test_a_space_is_still_added_after_punctuation_before_a_word():
    assert guard.tidy_spacing("السؤال: إيه ده؟ نعم") == "السؤال: إيه ده؟ نعم"
    assert guard.tidy_spacing("انتهى.خلاص") == "انتهى. خلاص"


def test_punctuation_runs_are_not_pulled_apart():
    """«...» و«؟!» و«!!» علامة واحدة: القاعدة كانت بتحطّ مسافة بين كل علامتين."""
    assert guard.tidy_spacing("حلو...") == "حلو..."
    assert guard.tidy_spacing("إيه ده؟!") == "إيه ده؟!"
    assert guard.tidy_spacing("أيوه!! عندك حق") == "أيوه!! عندك حق"
    assert guard.tidy_spacing("بص، الفكرة في كام خطوة... وإنت هتفهمها.") == "بص، الفكرة في كام خطوة... وإنت هتفهمها."
    # ولسه بيحطّ مسافة لما اللي بعد العلامة كلام
    assert guard.tidy_spacing("انتهى.خلاص") == "انتهى. خلاص"
    assert guard.tidy_spacing("3.5 كيلو") == "3.5 كيلو"
    assert guard.tidy_spacing("test .") == "test."


def test_no_space_before_a_closing_straight_quote():
    """«هنا؟ "» مش «هنا؟ " »: علامة الاقتباس القافلة مكانتش في استثناء المسافة."""
    assert guard.tidy_spacing('واسأل نفسك: "إيه المطلوب؟" وسجل.') == 'واسأل نفسك: "إيه المطلوب؟" وسجل.'
    assert guard.tidy_spacing('واسأل نفسك: "إيه المطلوب؟ " وسجل.') == 'واسأل نفسك: "إيه المطلوب؟" وسجل.'
    assert guard.tidy_spacing('He said "done." then left.') == 'He said "done." then left.'
    assert guard.tidy_spacing('قال: "خلاص" وخرج.') == 'قال: "خلاص" وخرج.'


def test_fabricated_news_answer_is_replaced_whole():
    bad = ("بالنسبة للي بيحصل النهاردة في مصر، الأخبار بتشير لإن الحكومة "
           "أطلقت برنامج التحول الاقتصادي، ده غير إن فيه عزاء للفنان الراحل "
           "محمد منير في مسجد الشرطة.")
    out = guard.refuse_live_event(bad)
    assert "منير" not in out
    assert "التحول الاقتصادي" not in out
    assert "مش هألف" in out


def test_official_decision_today_is_replaced():
    bad = "أعلنت الحكومة النهاردة إجازة رسمية للموظفين يوم الأحد."
    assert "مش هألف" in guard.refuse_live_event(bad)


def test_history_fact_without_today_word_is_kept():
    good = "توفي الملك فاروق سنة 1965 في روما، وده جزء من درس التاريخ."
    assert guard.refuse_live_event(good) == good


def test_sourced_price_answer_is_kept():
    good = ("سعر الدولار النهاردة 53.90 جنيه (آخر تحديث 6:59 صباحًا "
            "بتوقيت القاهرة).")
    assert guard.refuse_live_event(good) == good


def test_plain_study_answer_is_kept():
    good = "العدد الأولي لا يقبل القسمة إلا على نفسه وعلى 1."
    assert guard.refuse_live_event(good) == good


def test_guard_answer_returns_the_refusal_not_the_invention():
    bad = "فيه جنازة النهاردة للفنان الراحل فلان في مسجد الشرطة."
    text, fired = guard.guard_answer([bad], [], "إيه اللي حصل النهاردة؟")
    assert "live_event" in fired
    assert "فلان" not in text


def test_egyptian_register_death_words_are_caught():
    for bad in ("منير مات النهاردة", "الفنان اتوفى امبارح", "وفّاه الأجل"):
        assert "مش هألف" in guard.refuse_live_event(bad), bad


def test_alive_or_dead_question_is_refused_without_a_today_word():
    # مفيش كلمة «النهاردة» هنا، وكانت بتعدّي من الحارس القديم
    bad = "محمد منير توفي وهو عايش في القاهرة."
    assert "مش هألف" in guard.refuse_live_event(bad)


def test_year_keeps_a_history_fact_alive():
    good = "توفي الملك فاروق سنة 1965 في روما."
    assert guard.refuse_live_event(good) == good


def test_matsh_is_not_read_as_maat():
    good = "الطالب ماتش التمرين بسبب الغياب."
    assert guard.refuse_live_event(good) == good


def test_owner_name_is_never_used_as_address_mid_sentence():
    out, _ = guard.apply_guard("خلينا نحل المعادلة دي يا إياد خطوة خطوة.")
    assert "إياد" not in out
    assert "خطوة خطوة" in out


def test_owner_name_is_never_used_as_address_at_the_start():
    out, _ = guard.apply_guard("إزيك يا إياد، تحب نبدأ بإيه؟")
    assert "إياد" not in out


def test_owner_full_name_as_address_is_stripped():
    out, _ = guard.apply_guard("يا إياد عثمان، الدرس جاهز")
    assert "إياد" not in out


def test_english_spelling_of_the_owner_name_is_stripped():
    out, _ = guard.apply_guard("قول لي يا Eyad إيه رأيك")
    assert "Eyad" not in out


def test_other_names_still_follow_the_punctuation_rule():
    # «يا كريم» من غير ترقيم مش نداء للمستخدم، وسيبناها زي ما هي عن قصد
    out, _ = guard.apply_guard("الدرس ده يا كريم محتاج تركيز.")
    assert out == "الدرس ده يا كريم محتاج تركيز."


def test_bank_history_answer_with_arabic_digits_is_not_refused():
    # إجابة كليوباترا في البنك: فيها «وفاتها» وسنة بالأرقام العربية الهندية
    good = ("كليوباترا السابعة كانت آخر ملكة لمصر البطلمية (٦٩-٣٠ قبل الميلاد). "
            "ارتبط اسمها بيوليوس قيصر ومارك أنطوني، وبعد وفاتها دخلت مصر "
            "تحت الحكم الروماني.")
    assert guard.refuse_live_event(good) == good


def test_no_bank_answer_is_swallowed_by_the_live_event_guard():
    import json
    import os
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "answer_bank.json")
    if not os.path.exists(path):
        return
    bank = json.load(open(path, encoding="utf-8"))

    def walk(x):
        if isinstance(x, dict):
            for v in x.values():
                yield from walk(v)
        elif isinstance(x, list):
            for v in x:
                yield from walk(v)
        elif isinstance(x, str):
            yield x

    swallowed = [t for t in walk(bank) if guard.refuse_live_event(t) != t]
    assert swallowed == [], swallowed[:2]


def test_force_word_slip_is_repaired_only_in_the_physics_phrase():
    # «القوة المرتزقة على الجسم» طلعت في شرح قانون نيوتن التاني
    bad = "قانون نيوتن الثاني بيربط بين القوة المرتزقة على الجسم وكتلته."
    out = guard.fix_spelling(bad)
    assert "القوة المؤثرة على الجسم" in out
    assert "المرتزقة" not in out


def test_real_mercenaries_are_left_alone():
    good = "المرتزقة على الحدود كانوا مسلحين."
    assert guard.fix_spelling(good) == good


def test_a_short_bank_phrase_does_not_swallow_a_longer_question():
    # سؤال كورة («انت شايف مين هيكسب») كان بياخد تعريف إيما بنفسها من مفتاح
    # «انت مين»، لأن المفتاح كان مسموح يزود كلمتين مهما كان قصير.
    asked = {"انت", "شايف", "مين", "هيكسب"}
    assert not guard.bank_key_fits(asked, {"انت", "مين"})


def test_a_longer_bank_phrase_still_allows_one_extra_word():
    assert guard.bank_key_fits({"طيب", "ازاي", "اذاكر", "صح"},
                               {"ازاي", "اذاكر", "صح"})


def test_the_bank_is_limited_to_social_turns_once_a_chat_is_running():
    assert guard.bank_allowed("تحية", True)
    assert guard.bank_allowed("شكر", True)
    assert guard.bank_allowed("اعتذار", True)
    assert guard.bank_allowed("نكتة", True)
    assert guard.bank_allowed("من أنت", True)
    assert not guard.bank_allowed("تكنولوجيا", True)
    assert not guard.bank_allowed("مذاكرة", True)


def test_the_bank_still_answers_the_first_message_of_a_chat():
    assert guard.bank_allowed("تكنولوجيا", False)
    assert guard.bank_allowed("مذاكرة", False)


def test_a_prediction_is_an_opinion_not_a_live_event():
    # «مين هيكسب» رأي، مش واقعة: الرد اللي فيه توقع مايتحولش لرد الأخبار
    good = "أنا شايف الأهلي هيكسب النهاردة، لأن شكله أحسن في آخر ماتشات."
    assert guard.refuse_live_event(good) == good


def test_the_live_refusal_does_not_describe_herself_as_a_news_filter():
    out = guard.refuse_live_event("أعلنت الحكومة النهاردة إجازة رسمية للموظفين.")
    assert "مش هألف" in out
    assert "مش بتابع الأخبار" not in out
