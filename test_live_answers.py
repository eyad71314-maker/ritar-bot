# -*- coding: utf-8 -*-
"""إجابات الأرقام بلغتين: سؤال إنجليزي ميتلاقاش رد عربي، والعربي زي ما هو.

الملف بيفتح app.py من غير streamlit ولا الموديل (بيستبدلهم بستابات)، وبعدين
بيدّي كل مسار بيانات وهمية معروفة عشان الفحص ميلمسش النت.
"""
import os
import re
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
ARABIC = re.compile(r"[\u0600-\u06FF]")


class _Any:
    def __init__(self, *a, **k):
        pass

    def __call__(self, *a, **k):
        return _Any()

    def __getattr__(self, name):
        return _Any()

    def __getitem__(self, key):
        return _Any()

    def __setitem__(self, key, value):
        pass

    def __iter__(self):
        return iter(())

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def __bool__(self):
        return False

    def __str__(self):
        return ""


class _Module(types.ModuleType):
    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return _Any()


def _load_app():
    """app.py من غير streamlit: اللي بيتنادى منه بيرجّع ستّاب فاضي."""
    for name in ("streamlit", "streamlit.components", "streamlit.components.v1",
                 "google", "google.genai", "google.genai.types", "google.genai.errors",
                 "google.oauth2", "googleapiclient", "fitz", "docx", "pptx",
                 "openpyxl", "PIL", "PIL.Image", "reportlab", "reportlab.pdfgen",
                 "reportlab.lib", "reportlab.lib.pagesizes", "reportlab.pdfbase",
                 "reportlab.pdfbase.ttfonts", "reportlab.pdfbase.pdfmetrics",
                 "requests"):
        if name not in sys.modules:
            sys.modules[name] = _Module(name)
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    with open(os.path.join(HERE, "app.py"), encoding="utf-8") as handle:
        source = handle.read()
    namespace = {"__name__": "app_under_test", "__file__": os.path.join(HERE, "app.py")}
    exec(compile(source, "app.py", "exec"), namespace)
    return namespace


APP = _load_app()
# الدوال الحيّة نفسها بقت في live_answers.py، والفيكستures لازم تتحقن هناك
# مش في app.py، وإلا الفحص بيسيب الشبكة الحقيقية تشتغل من غير ما حد ياخد باله.
LIVE = sys.modules["live_answers"]


def _fake_sources():
    """بيانات وهمية لكل مصدر: نفس شكل اللي بترجعه الدوال الحقيقية."""
    return {
        "gold_quote": lambda: {"usd_oz": 3608.3},
        "egypt_gold_quote": lambda: {"k21": (5625, 5585), "k24": (6430, 6430),
                                     "k18": (4820, 4820), "pound": (45000, 45000),
                                     "stamp": "الأربعاء، 23 ديسمبر، 9:48 مساءً"},
        "silver_quote": lambda: 44.2,
        "fx_rates": lambda: {"EGP": 53.83, "EUR": 0.934, "SAR": 3.75},
        "crypto_quote": lambda: {"bitcoin": {"usd": 47051}, "ethereum": {"usd": 2100.5}},
        "weather_quote": lambda question: {"city": APP["pick_city"](question)[0],
                                           "current": {"temperature_2m": 22.5, "weather_code": 0},
                                           "daily": {"temperature_2m_max": [27.0, 27.0],
                                                     "temperature_2m_min": [14.0, 14.0]},
                                           "tomorrow": APP["wants_tomorrow"](question)},
        "sports_quote": lambda question: {"team": "الأهلي",
                                          "event": {"strHomeTeam": "Al Ahly",
                                                    "strAwayTeam": "Zamalek",
                                                    "intHomeScore": "2", "intAwayScore": "1",
                                                    "dateEvent": "2026-12-14",
                                                    "strLeague": "Egyptian Premier League"}},
        "league_table": lambda question: {"league": {"short": "الدوري المصري",
                                                     "source": "Egyptian Premier League"},
                                          "rows": [{"intRank": "1", "strTeam": "Al Ahly",
                                                    "intPoints": "30"}]},
        "cup_results": lambda question: [{"strHomeTeam": "Real Madrid",
                                          "strAwayTeam": "Bayern Munich",
                                          "intHomeScore": "2", "intAwayScore": "0",
                                          "dateEvent": "2026-12-10"}],
        "population_quote": lambda question: {"label": "مصر", "value": 114500000,
                                              "year": "2026"},
    }


def _ask(question, **patches):
    saved = {}
    for name, value in _fake_sources().items():
        saved[name] = getattr(LIVE, name)
        setattr(LIVE, name, value)
    for name, value in patches.items():
        saved[name] = getattr(LIVE, name)
        setattr(LIVE, name, value)
    try:
        return APP["live_numbers_answer"](question)
    finally:
        for name, value in saved.items():
            setattr(LIVE, name, value)


def _english(question):
    out = _ask(question)
    assert out, f"مفيش إجابة أرقام لـ {question}"
    return out[0]


def test_english_weather_has_no_arabic():
    text = _english("What is the weather in Cairo tomorrow?")
    assert not ARABIC.search(text), text
    assert "Weather in Cairo" in text or "Tomorrow" in text
    assert "27" in text and "14" in text


def test_english_gold_has_no_arabic_and_keeps_the_source_stamp():
    text = _english("What is the price of gold today?")
    assert not ARABIC.search(text), text
    assert "21K at 5,625 EGP" in text
    assert "Wednesday, 23 December, 9:48 PM" in text


def test_english_currencies_are_english_and_keep_the_numbers():
    text = _english("How much is the euro today?")
    assert not ARABIC.search(text), text
    assert "The dollar: 53.83 EGP" in text
    assert "The euro:" in text


def test_english_crypto_has_no_arabic():
    text = _english("What is the bitcoin price?")
    assert not ARABIC.search(text), text
    assert "Bitcoin:" in text


def test_english_lines_stay_english_for_every_kind():
    """كل نوع رقم بيتعرض إنجليزي لما السؤال لاتيني، حتى اللي بيتفتح بكلمة عربي.

    الأنواع بتتحقن على طول عشان الفحص يبقى على شكل السطر، مش على كلمات المفتاح:
    "عدد سكان" و"آخر ماتش" و"ترتيب" لسه عربي، فسؤال إنجليزي عادي مش بيوصلهم.
    """
    saved = LIVE.live_kinds
    cases = ((("population",), "What is the population of Egypt?", "Population of Egypt"),
             (("sports",), "What was the last Al Ahly match?", "Last match for Al Ahly"),
             (("table",), "Egyptian Premier League table", "table (top 5)"),
             (("cup",), "Champions League results", "Champions League results"))
    try:
        for kinds, question, expected in cases:
            LIVE.live_kinds = lambda q, k=kinds: set(k)
            text = _english(question)
            assert not ARABIC.search(text), (question, text)
            assert expected in text, (question, text)
    finally:
        LIVE.live_kinds = saved


def test_arabic_answers_stay_arabic_and_never_turn_english():
    for question in ("الطقس في القاهرة بكرة؟", "سعر الذهب النهارده", "عدد سكان مصر",
                     "آخر ماتش الأهلي", "ترتيب الدوري المصري", "كام الساعة"):
        out = _ask(question)
        assert out, question
        text = out[0]
        assert ARABIC.search(text), (question, text)
        assert not re.search(r"[A-Za-z]", text.replace("PDF", "")), (question, text)


def test_a_name_without_an_english_entry_stays_as_it_came():
    """الاستثناء الوحيد: اسم المصدر مش في الجدول، فبنسيبه زي ما جا بدل ما نخترع."""
    assert APP["en_or"]({"القاهرة": "Cairo"}, "مدينة مش معروفة") == "مدينة مش معروفة"
    assert APP["en_or"]({"القاهرة": "Cairo"}, "القاهرة") == "Cairo"


def test_the_arabic_stamp_keeps_its_own_wording():
    assert APP["en_stamp"]("منذ ٣ ساعات") == "3 hours ago"
    assert APP["en_stamp"]("الأربعاء، 23 ديسمبر، 9:48 مساءً") == "Wednesday, 23 December, 9:48 PM"

def test_every_label_table_covers_the_arabic_it_replaced():
    """كل اسم عربي في الجداول القديمة لازم يقابله اسم إنجليزي، ومفيش قيمة عربية.

    الجداول دي اتقسمت من app.py لـ prompts.py، والفحص هنا بيمسك أي اسم ضاع في
    النقل أو اتكتب بالعربي بالغلط.
    """
    for arabic_table, english_table in (("CITY_COORDS", "EN_CITY"),
                                        ("CURRENCY_LABELS", "EN_CURRENCY"),
                                        ("WEATHER_TEXT", "EN_WEATHER"),
                                        ("SPORTS_TEAMS", "EN_TEAM"),
                                        ("POP_COUNTRIES", "EN_COUNTRY")):
        arabic = APP[arabic_table]
        if arabic_table == "POP_COUNTRIES":
            missing = {label for _, label in arabic.values()} - set(APP[english_table])
        elif arabic_table == "CURRENCY_LABELS":
            missing = set(arabic.values()) - set(APP[english_table])
        else:
            missing = set(arabic) - set(APP[english_table])
        assert not missing, (english_table, sorted(missing)[:5])
    assert len(APP["EN_MONTHS"]) == 12
    assert set(APP["EN_WEEKDAYS"]) == set(APP["EN_WEEKDAYS"])
    assert len(APP["EN_WEEKDAYS"]) == 7
    for name in ("EN_CITY", "EN_COUNTRY", "EN_CURRENCY", "EN_WEATHER", "EN_TEAM",
                 "EN_WEEKDAYS"):
        table = APP[name]
        for key, value in table.items():
            assert not ARABIC.search(str(value)), (name, key, value)


def test_a_sample_of_each_english_table():
    assert APP["EN_CITY"]["القاهرة"] == "Cairo"
    assert APP["EN_CITY"]["مرسى مطروح"] == "Marsa Matruh"
    assert APP["EN_COUNTRY"]["مصر"] == "Egypt"
    assert APP["EN_COUNTRY"]["العراق"] == "Iraq"
    assert APP["EN_CURRENCY"]["الدولار"] == "The dollar"
    assert APP["EN_CURRENCY"]["الدينار الأردني"] == "The Jordanian dinar"
    assert APP["EN_WEATHER"][0] == "clear sky"
    assert APP["EN_WEATHER"][99] == "severe thunderstorm"
    assert APP["EN_TEAM"]["الأهلي"] == "Al Ahly"
    assert APP["EN_WEEKDAYS"]["الأربعاء"] == "Wednesday"
    assert APP["EN_MONTHS"][11] == "December"


def test_the_pdf_button_is_not_offered_on_a_live_question_in_either_language():
    """السؤال اللحظي من غير زرار PDF، عربي كان أو إنجليزي.

    الاستثناء كان مكتوب بكلمات عربي بس، فسؤال إنجليزي عن الدولار كان بياخد زرار
    والأساس واحد: مفيش محتوى يتنزّل.
    """
    answer = "• The dollar: 53.83 EGP."
    for question in ("سعر الدولار النهارده", "How much is the dollar today?",
                     "What is the price of gold?", "سعر الذهب بكام؟",
                     "What is the weather in Cairo tomorrow?",
                     "Is it sunny in Alexandria today?",
                     "Is it cloudy in Giza today?",
                     "الجو مشمس في اسكندرية النهاردة؟"):
        assert APP["answer_needs_pdf"](question, answer) is False, question
    for question in ("اشرح لي عملية البناء الضوئي", "Explain photosynthesis to me"):
        assert APP["answer_needs_pdf"](question, answer) is True, question

def test_an_english_weather_question_reaches_the_live_layer():
    """«Is it going to rain…» سؤال طقس زي «هتمطر بكرة؟» بالظبط."""
    for question in ("Is it going to rain in Cairo tomorrow?",
                     "Will it rain tomorrow?", "Is it sunny in Giza today?"):
        assert "weather" in APP["live_kinds"](question), question


def test_an_english_city_name_is_not_answered_with_cairo():
    """لو السؤال قال Alexandria، الإجابة لازم تقول Alexandria مش القاهرة."""
    city, coords = APP["pick_city"]("Is it going to rain in Alexandria tomorrow?")
    assert coords == APP["CITY_COORDS"]["الإسكندرية"], city
    text = _english("Is it sunny in Alexandria today?")
    assert "Weather in Alexandria" in text, text
    assert "Weather in Cairo" not in text, text
    assert not ARABIC.search(text), text


def test_an_arabic_weather_question_still_picks_the_arabic_city():
"""إجابات الأرقام بلغتين: سؤال إنجليزي ميتلاقاش رد عربي، والعربي زي ما هو.

الملف بيفتح app.py من غير streamlit ولا الموديل (بيستبدلهم بستابات)، وبعدين
بيدّي كل مسار بيانات وهمية معروفة عشان الفحص ميلمسش النت.
"""
import os
import re
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
ARABIC = re.compile(r"[\u0600-\u06FF]")


class _Any:
    def __init__(self, *a, **k):
        pass

    def __call__(self, *a, **k):
        return _Any()

    def __getattr__(self, name):
        return _Any()

    def __getitem__(self, key):
        return _Any()

    def __setitem__(self, key, value):
        pass

    def __iter__(self):
        return iter(())

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def __bool__(self):
        return False

    def __str__(self):
        return ""


class _Module(types.ModuleType):
    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return _Any()


def _load_app():
    """app.py من غير streamlit: اللي بيتنادى منه بيرجّع ستّاب فاضي."""
    for name in ("streamlit", "streamlit.components", "streamlit.components.v1",
                 "google", "google.genai", "google.genai.types", "google.genai.errors",
                 "google.oauth2", "googleapiclient", "fitz", "docx", "pptx",
                 "openpyxl", "PIL", "PIL.Image", "reportlab", "reportlab.pdfgen",
                 "reportlab.lib", "reportlab.lib.pagesizes", "reportlab.pdfbase",
                 "reportlab.pdfbase.ttfonts", "reportlab.pdfbase.pdfmetrics",
                 "requests"):
        if name not in sys.modules:
            sys.modules[name] = _Module(name)
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    with open(os.path.join(HERE, "app.py"), encoding="utf-8") as handle:
        source = handle.read()
    namespace = {"__name__": "app_under_test", "__file__": os.path.join(HERE, "app.py")}
    exec(compile(source, "app.py", "exec"), namespace)
    return namespace


APP = _load_app()
# الدوال الحيّة نفسها بقت في live_answers.py، والفيكستures لازم تتحقن هناك
# مش في app.py، وإلا الفحص بيسيب الشبكة الحقيقية تشتغل من غير ما حد ياخد باله.
LIVE = sys.modules["live_answers"]


def _fake_sources():
    """بيانات وهمية لكل مصدر: نفس شكل اللي بترجعه الدوال الحقيقية."""
    return {
        "gold_quote": lambda: {"usd_oz": 3608.3},
        "egypt_gold_quote": lambda: {"k21": (5625, 5585), "k24": (6430, 6430),
                                     "k18": (4820, 4820), "pound": (45000, 45000),
                                     "stamp": "الأربعاء، 23 ديسمبر، 9:48 مساءً"},
        "silver_quote": lambda: 44.2,
        "fx_rates": lambda: {"EGP": 53.83, "EUR": 0.934, "SAR": 3.75},
        "crypto_quote": lambda: {"bitcoin": {"usd": 47051}, "ethereum": {"usd": 2100.5}},
        "weather_quote": lambda question: {"city": APP["pick_city"](question)[0],
                                           "current": {"temperature_2m": 22.5, "weather_code": 0},
                                           "daily": {"temperature_2m_max": [27.0, 27.0],
                                                     "temperature_2m_min": [14.0, 14.0]},
                                           "tomorrow": APP["wants_tomorrow"](question)},
        "sports_quote": lambda question: {"team": "الأهلي",
                                          "event": {"strHomeTeam": "Al Ahly",
                                                    "strAwayTeam": "Zamalek",
                                                    "intHomeScore": "2", "intAwayScore": "1",
                                                    "dateEvent": "2026-12-14",
                                                    "strLeague": "Egyptian Premier League"}},
        "league_table": lambda question: {"league": {"short": "الدوري المصري",
                                                     "source": "Egyptian Premier League"},
                                          "rows": [{"intRank": "1", "strTeam": "Al Ahly",
                                                    "intPoints": "30"}]},
        "cup_results": lambda question: [{"strHomeTeam": "Real Madrid",
                                          "strAwayTeam": "Bayern Munich",
                                          "intHomeScore": "2", "intAwayScore": "0",
                                          "dateEvent": "2026-12-10"}],
        "population_quote": lambda question: {"label": "مصر", "value": 114500000,
                                              "year": "2026"},
    }


def _ask(question, **patches):
    saved = {}
    for name, value in _fake_sources().items():
        saved[name] = getattr(LIVE, name)
        setattr(LIVE, name, value)
    for name, value in patches.items():
        saved[name] = getattr(LIVE, name)
        setattr(LIVE, name, value)
    try:
        return APP["live_numbers_answer"](question)
    finally:
        for name, value in saved.items():
            setattr(LIVE, name, value)


def _english(question):
    out = _ask(question)
    assert out, f"مفيش إجابة أرقام لـ {question}"
    return out[0]


def test_english_weather_has_no_arabic():
    text = _english("What is the weather in Cairo tomorrow?")
    assert not ARABIC.search(text), text
    assert "Weather in Cairo" in text or "Tomorrow" in text
    assert "27" in text and "14" in text


def test_english_gold_has_no_arabic_and_keeps_the_source_stamp():
    text = _english("What is the price of gold today?")
    assert not ARABIC.search(text), text
    assert "21K at 5,625 EGP" in text
    assert "Wednesday, 23 December, 9:48 PM" in text


def test_english_currencies_are_english_and_keep_the_numbers():
    text = _english("How much is the euro today?")
    assert not ARABIC.search(text), text
    assert "The dollar: 53.83 EGP" in text
    assert "The euro:" in text


def test_english_crypto_has_no_arabic():
    text = _english("What is the bitcoin price?")
    assert not ARABIC.search(text), text
    assert "Bitcoin:" in text


def test_english_lines_stay_english_for_every_kind():
    """كل نوع رقم بيتعرض إنجليزي لما السؤال لاتيني، حتى اللي بيتفتح بكلمة عربي.

    الأنواع بتتحقن على طول عشان الفحص يبقى على شكل السطر، مش على كلمات المفتاح:
    "عدد سكان" و"آخر ماتش" و"ترتيب" لسه عربي، فسؤال إنجليزي عادي مش بيوصلهم.
    """
    saved = LIVE.live_kinds
    cases = ((("population",), "What is the population of Egypt?", "Population of Egypt"),
             (("sports",), "What was the last Al Ahly match?", "Last match for Al Ahly"),
             (("table",), "Egyptian Premier League table", "table (top 5)"),
             (("cup",), "Champions League results", "Champions League results"))
    try:
        for kinds, question, expected in cases:
            LIVE.live_kinds = lambda q, k=kinds: set(k)
            text = _english(question)
            assert not ARABIC.search(text), (question, text)
            assert expected in text, (question, text)
    finally:
        LIVE.live_kinds = saved


def test_arabic_answers_stay_arabic_and_never_turn_english():
    for question in ("الطقس في القاهرة بكرة؟", "سعر الذهب النهارده", "عدد سكان مصر",
                     "آخر ماتش الأهلي", "ترتيب الدوري المصري", "كام الساعة"):
        out = _ask(question)
        assert out, question
        text = out[0]
        assert ARABIC.search(text), (question, text)
        assert not re.search(r"[A-Za-z]", text.replace("PDF", "")), (question, text)


def test_a_name_without_an_english_entry_stays_as_it_came():
    """الاستثناء الوحيد: اسم المصدر مش في الجدول، فبنسيبه زي ما جا بدل ما نخترع."""
    assert APP["en_or"]({"القاهرة": "Cairo"}, "مدينة مش معروفة") == "مدينة مش معروفة"
    assert APP["en_or"]({"القاهرة": "Cairo"}, "القاهرة") == "Cairo"


def test_the_arabic_stamp_keeps_its_own_wording():
    assert APP["en_stamp"]("منذ ٣ ساعات") == "3 hours ago"
    assert APP["en_stamp"]("الأربعاء، 23 ديسمبر، 9:48 مساءً") == "Wednesday, 23 December, 9:48 PM"

def test_every_label_table_covers_the_arabic_it_replaced():
    """كل اسم عربي في الجداول القديمة لازم يقابله اسم إنجليزي، ومفيش قيمة عربية.

    الجداول دي اتقسمت من app.py لـ prompts.py، والفحص هنا بيمسك أي اسم ضاع في
    النقل أو اتكتب بالعربي بالغلط.
    """
    for arabic_table, english_table in (("CITY_COORDS", "EN_CITY"),
                                        ("CURRENCY_LABELS", "EN_CURRENCY"),
                                        ("WEATHER_TEXT", "EN_WEATHER"),
                                        ("SPORTS_TEAMS", "EN_TEAM"),
                                        ("POP_COUNTRIES", "EN_COUNTRY")):
        arabic = APP[arabic_table]
        if arabic_table == "POP_COUNTRIES":
            missing = {label for _, label in arabic.values()} - set(APP[english_table])
        elif arabic_table == "CURRENCY_LABELS":
            missing = set(arabic.values()) - set(APP[english_table])
        else:
            missing = set(arabic) - set(APP[english_table])
        assert not missing, (english_table, sorted(missing)[:5])
    assert len(APP["EN_MONTHS"]) == 12
    assert set(APP["EN_WEEKDAYS"]) == set(APP["EN_WEEKDAYS"])
    assert len(APP["EN_WEEKDAYS"]) == 7
    for name in ("EN_CITY", "EN_COUNTRY", "EN_CURRENCY", "EN_WEATHER", "EN_TEAM",
                 "EN_WEEKDAYS"):
        table = APP[name]
        for key, value in table.items():
            assert not ARABIC.search(str(value)), (name, key, value)


def test_a_sample_of_each_english_table():
    assert APP["EN_CITY"]["القاهرة"] == "Cairo"
    assert APP["EN_CITY"]["مرسى مطروح"] == "Marsa Matruh"
    assert APP["EN_COUNTRY"]["مصر"] == "Egypt"
    assert APP["EN_COUNTRY"]["العراق"] == "Iraq"
    assert APP["EN_CURRENCY"]["الدولار"] == "The dollar"
    assert APP["EN_CURRENCY"]["الدينار الأردني"] == "The Jordanian dinar"
    assert APP["EN_WEATHER"][0] == "clear sky"
    assert APP["EN_WEATHER"][99] == "severe thunderstorm"
    assert APP["EN_TEAM"]["الأهلي"] == "Al Ahly"
    assert APP["EN_WEEKDAYS"]["الأربعاء"] == "Wednesday"
    assert APP["EN_MONTHS"][11] == "December"


def test_the_pdf_button_is_not_offered_on_a_live_question_in_either_language():
    """السؤال اللحظي من غير زرار PDF، عربي كان أو إنجليزي.

    الاستثناء كان مكتوب بكلمات عربي بس، فسؤال إنجليزي عن الدولار كان بياخد زرار
    والأساس واحد: مفيش محتوى يتنزّل.
    """
    answer = "• The dollar: 53.83 EGP."
    for question in ("سعر الدولار النهارده", "How much is the dollar today?",
                     "What is the price of gold?", "سعر الذهب بكام؟",
                     "What is the weather in Cairo tomorrow?",
                     "Is it sunny in Alexandria today?",
                     "Is it cloudy in Giza today?",
                     "الجو مشمس في اسكندرية النهاردة؟"):
        assert APP["answer_needs_pdf"](question, answer) is False, question
    for question in ("اشرح لي عملية البناء الضوئي", "Explain photosynthesis to me"):
        assert APP["answer_needs_pdf"](question, answer) is True, question

def test_an_english_weather_question_reaches_the_live_layer():
    """«Is it going to rain…» سؤال طقس زي «هتمطر بكرة؟» بالظبط."""
    for question in ("Is it going to rain in Cairo tomorrow?",
                     "Will it rain tomorrow?", "Is it sunny in Giza today?"):
        assert "weather" in APP["live_kinds"](question), question


def test_an_english_city_name_is_not_answered_with_cairo():
    """لو السؤال قال Alexandria، الإجابة لازم تقول Alexandria مش القاهرة."""
    city, coords = APP["pick_city"]("Is it going to rain in Alexandria tomorrow?")
    assert coords == APP["CITY_COORDS"]["الإسكندرية"], city
    text = _english("Is it sunny in Alexandria today?")
    assert "Weather in Alexandria" in text, text
    assert "Weather in Cairo" not in text, text
    assert not ARABIC.search(text), text


def test_an_arabic_weather_question_still_picks_the_arabic_city():
    city, coords = APP["pick_city"]("الطقس في اسكندرية بكرة؟")
    assert coords == APP["CITY_COORDS"]["الإسكندرية"], city

def test_the_live_module_keeps_the_same_helpers_as_the_app():
    """النسخة اللي في live_answers.py لازم تطابق اللي في app.py، وإلا الاتنين يفرقوا.

    الدوال دي صغيرة ومتكررة في الملفين عشان الموديول يبقى مستقل؛ الفحص ده بيمسك
    أي اختلاف بينهم قبل ما يبان في رد.
    """
    import datetime
    when = datetime.datetime(2026, 12, 23, 21, 45)
    assert LIVE.format_reply_time(when) == APP["format_reply_time"](when)
    assert LIVE.format_reply_time(when, include_year=True) == APP["format_reply_time"](
        when, include_year=True)
    for text in ("hello", "ازيك", "PDF إنجليزي", ""):
        assert LIVE.is_latin_text(text) == APP["is_latin_text"](text), text

def test_a_study_question_keeps_its_button_in_either_language():
    """سؤال شرح عن حاجة لحظية ليه زرار في العربي، فلازم يبقى ليه زرار في الإنجليزي كمان.

    كلمات المذاكرة كانت عربي بس، فسؤال زي "Explain why gold is expensive today"
    كان بيفقد الزرار لمجرد إن فيه كلمة gold. وكمان المقارنة كانت حساسة لحالة الحرف،
    فـ "Explain" بحرف كبير مكانتش بتتطابق أصلاً.
    """
    answer = "• The dollar: 53.83 EGP."
    for question in ("Explain why gold is expensive today",
                     "Compare gold and silver prices",
                     "اشرح ليه الدهب غالي النهارده",
                     "قارن بين الدهب والفضة"):
        assert APP["answer_needs_pdf"](question, answer) is True, question


def test_a_latin_team_name_does_not_steal_the_score():
    # الاسم اللاتيني جنب النتيجة كان بيلزق في نفس المقطع، فالنتيجة كانت تطلع
    # على شماله وتتقري على إنها نتيجة الفريق التاني. علامة RLM بعد النتيجة
    # بتقفل المقطع، فتبقى النتيجة بين اسم الفريقين.
    saved = LIVE.live_kinds
    try:
        LIVE.live_kinds = lambda q: {"sports"}
        out = _ask("مين كسب ماتش الأهلي امبارح؟",
                   sports_quote=lambda question: {"team": "الأهلي",
                       "event": {"strHomeTeam": "Al Ahly",
                                 "strAwayTeam": "Tala'ea El Gaish",
                                 "intHomeScore": "1", "intAwayScore": "0",
                                 "dateEvent": "2026-12-23",
                                 "strLeague": "Egyptian Premier League"}})
    finally:
        LIVE.live_kinds = saved
    text = out[0] if isinstance(out, tuple) else str(out)
    assert "1 - 0\u200f" in text, text
    assert text.index("1 - 0\u200f") < text.index("Tala'ea"), text
