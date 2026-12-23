"""اختبارات ترتيب القطع في الـPDF.

التعبير الرقمي اللي جوّه جملة عربي (٧-٨، 2 × 5 = 10، 1990 - 2001) لازم يتكتب
كوحدة واحدة من الشمال لليمين في مكانه، مش كل قطعة لوحدها من اليمين.
الاختبارات بتشوف ترتيب القطع على الورق من الشمال لليمين.
"""

import pdf_export as P


def test_number_range_is_one_left_to_right_unit():
    # ٧-٨ ساعات: ٧ على الشمال و ٨ على اليمين
    assert P.visual_atoms("اشرب مياه ونام ٧-٨ ساعات.") == [
        "ساعات.", "٧", "-", "٨", "اشرب مياه ونام",
    ]


def test_arithmetic_group_keeps_its_order():
    assert P.visual_atoms("الجهد 2 × 5 = 10 فولت.") == [
        "فولت.", "2", "×", "5", "=", "10", "الجهد",
    ]


def test_spaced_range_is_one_unit():
    assert P.visual_atoms("الفترة 1990 - 2001 مهمة.") == [
        "مهمة.", "1990", "-", "2001", "الفترة",
    ]


def test_dates_inside_parentheses():
    assert P.visual_atoms("ملكة لمصر البطلمية (٦٩-٣٠ قبل الميلاد).") == [
        "قبل الميلاد).", "٦٩", "-", "٣٠", "ملكة لمصر البطلمية (",
    ]


def test_single_number_is_left_alone():
    # رقم لوحده مش تعبير رقمي: السطر بيفضل وحدة واحدة زي الأول
    assert P.visual_atoms("عندي 3 كتب.") == ["عندي 3 كتب."]


def test_latin_word_and_decimal_untouched():
    assert P.visual_atoms("باستخدم Python و 3.14") == ["باستخدم Python و 3.14"]


def test_plain_sentence_has_no_numeric_block():
    assert P.line_blocks("ذاكر كل يوم ساعة.") == [("ذاكر كل يوم ساعة.", False)]


def test_pdf_renders_with_a_number_run():
    data = P.build_answer_pdf("سؤال", "الفترة 1990 - 2001 مهمة.")
    assert data[:4] == b"%PDF"
    assert len(data) > 1000
