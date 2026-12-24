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


def test_safe_build_returns_the_file():
    data, error = P.build_answer_pdf_safe("سؤال", "الفترة 1990 - 2001 مهمة.")
    assert error is None
    assert data[:4] == b"%PDF"


def test_safe_build_swallows_a_failing_builder():
    # لو التوليد وقع، لازم يرجع العطل بدل ما يرمي ويخفي الزرار في صمت
    def boom(question, answer):
        raise RuntimeError("توليد واقع")

    data, error = P.build_answer_pdf_safe("سؤال", "إجابة", builder=boom)
    assert data is None
    assert isinstance(error, RuntimeError)


def _load_pdf_download():
    """بياخد دالة pdf_download من app.py نفسه، عشان الاختبار يشوف الكود اللي بيتشحن."""
    import sys as _sys
    import textwrap

    source = open("app.py", encoding="utf-8").read()
    start = source.index("    def pdf_download(question, answer, key):")
    stop = source.index('\n\n', source.index('mime="application/pdf"', start))
    block = textwrap.dedent(source[start:stop])
    seen = []

    class FakeSt:
        def caption(self, text):
            seen.append(("caption", text))

        def download_button(self, *args, **kwargs):
            seen.append(("button", args[0] if args else kwargs.get("label")))

    namespace = {
        "st": FakeSt(),
        "sys": _sys,
        "log_error": lambda tag, error: seen.append(("log", tag, str(error))),
        "PDF_FAILED_NOTE": "معلش، مقدرتش أجهّز الملف دلوقتي. جرّب تاني.",
        "answer_pdf_name": lambda question: "إجابة-إيما.pdf",
        "is_latin_text": _load_is_latin(),
    }
    exec(block, namespace)
    return namespace["pdf_download"], seen


def test_pdf_button_still_appears_when_building_works():
    def fine(question, answer):
        return b"%PDF-1.4 ok"

    download, seen = _load_pdf_download()
    download.__globals__["answer_pdf_bytes"] = fine
    download("سؤال", "إجابة", "k1")
    assert any(kind == "button" for kind, *_ in seen)
    assert not any(kind == "caption" for kind, *_ in seen)


def test_failed_build_shows_a_line_and_logs_the_question():
    def boom(question, answer):
        raise RuntimeError("توليد واقع")

    download, seen = _load_pdf_download()
    download.__globals__["answer_pdf_bytes"] = boom
    download("كام ساعة نوم محتاج المراهق؟", "إجابة", "k2")
    assert ("caption", "معلش، مقدرتش أجهّز الملف دلوقتي. جرّب تاني.") in seen
    assert any(kind == "log" for kind, *_ in seen)
    assert not any(kind == "button" for kind, *_ in seen)


def _load_needs_pdf(greeting=False, live=False):
    """بياخد answer_needs_pdf من app.py نفسه."""
    import textwrap

    source = open("app.py", encoding="utf-8").read()
    start = source.index("def answer_needs_pdf(question, answer):")
    stop = source.index("\n\n\n", start)
    block = textwrap.dedent(source[start:stop])
    namespace = {
        "_is_greeting": lambda question: greeting,
        "_is_live_ask": lambda question: live,
    }
    exec(block, namespace)
    return namespace["answer_needs_pdf"]


def test_short_answer_still_gets_a_button():
    needs = _load_needs_pdf()
    assert needs("الرياضة كل يوم", "٦٠ دقيقة حركة في اليوم.") is True
    assert needs("إيه عاصمة اليابان؟", "طوكيو.") is True


def test_greeting_and_live_ask_get_no_button():
    assert _load_needs_pdf(greeting=True)("أهلاً", "أهلاً بيك.") is False
    assert _load_needs_pdf(live=True)("سعر الذهب النهارده", "النهارده بكذا.") is False


def test_empty_answer_gets_no_button():
    needs = _load_needs_pdf()
    assert needs("سؤال", "") is False
    assert needs("سؤال", "   ") is False


def _load_is_latin():
    import textwrap

    source = open("app.py", encoding="utf-8").read()
    start = source.index("def is_latin_text(text):")
    stop = source.index("\n\n\ndef language_note", start)
    namespace = {}
    exec(textwrap.dedent(source[start:stop]), namespace)
    return namespace["is_latin_text"]


def _load_language_note():
    import textwrap

    source = open("app.py", encoding="utf-8").read()
    start = source.index("def is_latin_text(text):")
    stop = source.index("\n\n\ndef ask_emma", start)
    namespace = {}
    exec(textwrap.dedent(source[start:stop]), namespace)
    return namespace["language_note"]


def test_english_question_gets_an_english_instruction():
    note = _load_language_note()
    assert note("What is photosynthesis?").startswith("IMPORTANT")
    assert note("Explain gravity in one short sentence.").startswith("IMPORTANT")


def test_arabic_question_gets_no_instruction():
    note = _load_language_note()
    assert note("إيه هو قانون أوم؟") == ""
    assert note("اشرح لي الجاذبية") == ""


def test_mixed_question_follows_the_majority():
    note = _load_language_note()
    assert note("اشرح لي photosynthesis بالتفصيل") == ""
    assert note("What is الجاذبية and why does it work like that") != ""


def test_latin_answer_marks_the_bubble_and_arabic_does_not():
    source = open("app.py", encoding="utf-8").read()
    is_latin = _load_is_latin()
    assert is_latin("Vaccines teach your immune system how to fight disease.") is True
    assert is_latin("المراهق يحتاج ٨-١٠ ساعات نوم كل يوم.") is False
    # قاعدة الاتجاه موجودة، والعلامة بتتحط بس لما الرد لاتيني
    assert '[data-testid="stChatMessage"]:has(.msg-latin)' in source
    assert 'if is_latin_text(user_input):' in source
    assert 'if msg["role"] == "assistant" and is_latin_text(msg.get("content")):' in source


def test_pdf_button_label_follows_the_answer_language():
    def fine(question, answer):
        return b"%PDF-1.4 ok"

    download, seen = _load_pdf_download()
    download.__globals__["answer_pdf_bytes"] = fine
    download("What is photosynthesis?", "Photosynthesis converts light into chemical energy.", "k3")
    buttons = [item[1] for item in seen if item[0] == "button"]
    assert buttons, seen
    assert "Download answer as PDF" in buttons[-1]


def _pdf_text(data):
    """نص الصفحة الأولى من ملف PDF لو pdftotext موجود، وإلا None."""
    import shutil
    import subprocess
    import tempfile

    if not shutil.which("pdftotext"):
        return None
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as handle:
        handle.write(data)
        path = handle.name
    try:
        out = subprocess.run(["pdftotext", "-f", "1", "-l", "1", path, "-"],
                             capture_output=True, check=True)
        return out.stdout.decode("utf-8", "replace")
    finally:
        import os
        os.unlink(path)


def test_an_english_answer_gets_an_english_page():
    """إجابة إنجليزي: ترويسة إنجليزي، والسؤال والجواب من الشمال لليمين."""
    assert P.is_english_text("Here are the numbers right now") is True
    assert P.is_english_text("دي الأرقام دلوقتي") is False
    data = P.build_answer_pdf("How much is the dollar today?",
                              "Here are the numbers right now:\n\n• The dollar: 53.83 EGP.")
    assert data and data.startswith(b"%PDF")
    text = _pdf_text(data)
    if text is not None:
        assert "Question" in text
        assert "السؤال" not in text


def test_an_arabic_answer_keeps_its_arabic_page():
    data = P.build_answer_pdf("سعر الدولار النهارده", "دي الأرقام دلوقتي:\n\n• الدولار: 53.83 جنيه.")
    assert data and data.startswith(b"%PDF")
    text = _pdf_text(data)
    if text is not None:
        assert "السؤال" in text
        assert "Question" not in text
