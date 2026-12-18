"""اختبارات AppTest بعميل Gemini وهمي وشبكة وهمية، من غير أي طلب حقيقي.

طريقة التشغيل: python -m pytest test_app.py -v
"""

import json
import urllib.error
from datetime import datetime
from unittest.mock import MagicMock, patch

import pytest
import streamlit as st
from google.genai import errors, types
from streamlit.runtime.caching import cache_utils
from streamlit.testing.v1 import AppTest

APP = "app.py"
UNAVAILABLE = "معلش، رفاعي مش قادر يجاوب دلوقتي. إياد هو اللي عمله وبيظبطه، جرّب تاني بعد شوية."
NEEDS_LIVE_INFO = "[[NEEDS_LIVE_INFO]]"
NO_SEARCH = "الإجابة دي من غير بحث على النت."
PAGE_URL = "https://example.com/gold-price"

# صفحة نتايج بحث شبه DuckDuckGo
SEARCH_HTML = """
<html><body>
<div class="result results_links">
  <h2><a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Fgold-price&rut=1">سعر الذهب اليوم في مصر</a></h2>
  <a class="result__snippet" href="#">سعر جرام الذهب عيار 21 اليوم في مصر.</a>
</div>
<div class="result results_links">
  <h2><a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Fother&rut=2">سعر الذهب عيار 24</a></h2>
  <a class="result__snippet" href="#">سعر الجرام عيار 24 النهاردة.</a>
</div>
</body></html>
"""

# صفحة موقع فيها سعر، بنعمل نفسها إنها طويلة عشان متحتاجش القارئ الخارجي
GOLD_HTML = """
<html><head><title>سعر الذهب اليوم في مصر</title>
<script>var hidden = "كود جافاسكريبت مش جزء من الصفحة";</script></head>
<body>
<nav>القائمة الرئيسية اتصل بنا</nav>
<p>آخر تحديث لأسعار الذهب الجمعة 18 ديسمبر 2026 الساعة 08:25 مساءً.</p>
<p>سعر جرام الذهب عيار 24 اليوم 6645 جنيه مصري للبيع، وسعر الشراء 6600 جنيه مصري.</p>
<p>سعر جرام الذهب عيار 21 اليوم 5795 جنيه مصري للبيع، وسعر الشراء 5775 جنيه مصري.</p>
<p>سعر جرام الذهب عيار 18 اليوم 4967 جنيه مصري، والجنيه الذهب 46360 جنيه مصري.</p>
<p>الأسعار بتتغير على مدار اليوم حسب حركة السوق العالمية، وآخر تحديث من الموقع الرسمي.</p>
</body></html>
"""


class FakeResponse:
    """بديل بسيط لرد urllib."""

    def __init__(self, status, body, charset="utf-8"):
        self.status = status
        self.body = body.encode("utf-8") if isinstance(body, str) else body
        self.headers = MagicMock()
        self.headers.get_content_charset.return_value = charset

    def read(self, size=None):
        return self.body if size is None else self.body[:size]

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def fake_web(pages=None):
    """شبكة وهمية: بترجع الصفحات اللي الاختبار حددها وترفض الباقي."""
    pages = pages or {}

    def urlopen(request, timeout=None):
        url = request.full_url if hasattr(request, "full_url") else str(request)
        for part, response in pages.items():
            if part in url:
                if isinstance(response, Exception):
                    raise response
                return FakeResponse(*response)
        raise urllib.error.HTTPError(url, 403, "Forbidden", None, None)

    return patch("urllib.request.urlopen", side_effect=urlopen)


def text_response(text):
    return types.GenerateContentResponse(candidates=[types.Candidate(
        content=types.Content(role="model", parts=[types.Part.from_text(text=text)])
    )])


def tool_response(name, **args):
    return types.GenerateContentResponse(candidates=[types.Candidate(
        content=types.Content(role="model", parts=[types.Part(
            function_call=types.FunctionCall(name=name, args=args))])
    )])


def fake_api(*results):
    """كل محاولة بترجع الرد أو الاستثناء اللي الاختبار محدده."""
    client = MagicMock()
    client.models.generate_content.side_effect = [
        text_response(result) if isinstance(result, str) else result
        for result in results
    ]
    return client.models.generate_content, patch("google.genai.Client", return_value=client)


def start(question):
    st.cache_data.clear()
    at = AppTest.from_file(APP, default_timeout=15)
    at.secrets["GEMINI_API_KEY"] = "test-key"
    return at.run().chat_input[0].set_value(question).run()


def repeat(at, question):
    # بعد المسح، السؤال بيتكرر بنفس السياق الفاضي.
    at.button[0].click().run()
    return at.chat_input[0].set_value(question).run()


def dates_below_bubbles(at):
    return [m.value for m in at.markdown if 'class="cache-date"' in m.value]


def check_no_error(at):
    assert not at.exception
    assert not at.error
    assert not at.warning


def search_tool(config):
    return config.tools[0].function_declarations[0]


def test_searches_opens_a_page_and_answers_from_it():
    api, mock = fake_api(
        tool_response("search_web", query="سعر الذهب اليوم في مصر"),
        tool_response("open_page", url=PAGE_URL),
        "سعر جرام الذهب عيار 21 النهاردة 5795 جنيه.",
    )
    web = fake_web({"html.duckduckgo.com": (200, SEARCH_HTML), "example.com/gold-price": (200, GOLD_HTML)})
    with mock, web:
        at = start("سعر الذهب النهارده كام؟")

    check_no_error(at)
    assert api.call_count == 3
    assert search_tool(api.call_args_list[0].kwargs["config"]).name == "search_web"
    assert api.call_args_list[0].kwargs["config"].tools[0].google_search is None

    # المحادثة اللي راحت للموديل: سؤال، طلب بحث، نتيجة بحث، طلب فتح صفحة، نص الصفحة
    contents = api.call_args_list[-1].kwargs["contents"]
    search_result = contents[2].parts[0].function_response
    assert search_result.name == "search_web"
    assert PAGE_URL in search_result.response["result"]

    page_result = contents[4].parts[0].function_response
    assert page_result.name == "open_page"
    assert "5795" in page_result.response["result"]
    assert "جافاسكريبت" not in page_result.response["result"]

    assert at.chat_message[1].markdown[1].value == "سعر جرام الذهب عيار 21 النهاردة 5795 جنيه."
    assert at.expander[0].label == "🌐 المصادر من تصفّح رفاعي"
    assert PAGE_URL in at.expander[0].markdown[0].value
    assert not at.caption
    assert not dates_below_bubbles(at)


def test_no_google_search_grounding_is_left_anywhere():
    source = open(APP, encoding="utf-8").read()
    assert "google_search" not in source
    assert "grounding_metadata" not in source
    api, mock = fake_api("أهلاً! أنا رفاعي.")
    with mock, fake_web():
        at = start("مين انت؟")
    check_no_error(at)
    config = api.call_args_list[0].kwargs["config"]
    assert [d.name for d in config.tools[0].function_declarations] == ["search_web", "open_page"]
    assert "إياد عثمان سيد" in config.system_instruction
    assert "مين المطوّر" in config.system_instruction
    assert "بطريقة دافئة ومبتكرة" in config.system_instruction
    assert "تاريخ النهاردة" in config.system_instruction
    # سؤال عام من غير بحث: مفيش ملاحظة
    assert not at.caption


def test_live_question_gets_its_own_search_when_the_model_skips_it():
    api, mock = fake_api("سعر الذهب النهاردة حوالي 5795 جنيه.", "السعر 5795 جنيه حسب الموقع.")
    web = fake_web({"html.duckduckgo.com": (200, SEARCH_HTML)})
    with mock, web:
        at = start("سعر الذهب النهارده كام؟")

    check_no_error(at)
    assert api.call_count == 2
    # البحث اتعمل من التطبيق نفسه، والنتايج راحت للموديل
    contents = api.call_args_list[1].kwargs["contents"]
    assert PAGE_URL in contents[-1].parts[0].text
    assert at.chat_message[1].markdown[1].value == "السعر 5795 جنيه حسب الموقع."
    assert PAGE_URL in at.expander[0].markdown[0].value
    assert not at.caption


def test_failed_search_is_reported_and_answered_with_the_note():
    api, mock = fake_api(
        tool_response("search_web", query="سعر الذهب النهارده"),
        "مش قادر أتأكد من سعر النهارده.",
    )
    with mock, fake_web():
        at = start("سعر الذهب النهارده كام؟")

    check_no_error(at)
    assert api.call_count == 2
    tool_result = api.call_args_list[1].kwargs["contents"][-1].parts[0].function_response
    assert "مفيش نتايج" in tool_result.response["result"]
    assert [note.value for note in at.chat_message[1].caption] == [NO_SEARCH]
    assert not at.expander


def test_page_that_refuses_to_open_is_reported_to_the_model():
    api, mock = fake_api(
        tool_response("open_page", url=PAGE_URL),
        "الصفحة مش مفتوحة، مش قادر أتأكد.",
    )
    with mock, fake_web():
        at = start("افتح صفحة الأخبار دي")

    check_no_error(at)
    tool_result = api.call_args_list[1].kwargs["contents"][-1].parts[0].function_response
    assert "مش راضية تفتح" in tool_result.response["result"]
    assert [note.value for note in at.chat_message[1].caption] == [NO_SEARCH]


def test_quota_error_retries_the_same_question_without_browsing():
    rate_limit = errors.ClientError(429, {"error": {"code": 429, "message": "too many requests"}})
    question = "مين انت؟"
    answer = "أهلاً! أنا رفاعي."
    api, mock = fake_api(rate_limit, answer)
    with mock, fake_web():
        at = start(question)

    check_no_error(at)
    assert api.call_count == 2
    browsing, no_browsing = [call.kwargs for call in api.call_args_list]
    assert browsing["contents"] == no_browsing["contents"]
    assert no_browsing["contents"][-1].parts[0].text == question
    assert browsing["config"].tools[0].function_declarations
    assert not no_browsing["config"].tools
    assert at.chat_message[1].markdown[1].value == answer
    assert [note.value for note in at.chat_message[1].caption] == [NO_SEARCH]


def test_if_browsing_tools_are_rejected_it_still_searches_and_answers():
    broken_tools = RuntimeError("400 INVALID_ARGUMENT: function calling is not supported")
    api, mock = fake_api(broken_tools, "سعر الذهب 5795 جنيه من الموقع.")
    web = fake_web({"html.duckduckgo.com": (200, SEARCH_HTML)})
    with mock, web:
        at = start("سعر الذهب النهارده كام؟")

    check_no_error(at)
    assert api.call_count == 2
    assert not api.call_args_list[1].kwargs["config"].tools
    assert PAGE_URL in api.call_args_list[1].kwargs["contents"][-1].parts[0].text
    assert at.chat_message[1].markdown[1].value == "سعر الذهب 5795 جنيه من الموقع."
    assert not at.caption


@pytest.mark.parametrize("second_result", [RuntimeError("Connection reset"), "", NEEDS_LIVE_INFO])
def test_if_neither_attempt_can_answer_use_the_polite_message(second_result):
    api, mock = fake_api(RuntimeError("RESOURCE_EXHAUSTED"), second_result)
    with mock, fake_web():
        at = start("سعر الذهب النهارده كام؟")

    check_no_error(at)
    assert api.call_count == 2
    assert at.chat_message[1].markdown[1].value == UNAVAILABLE
    assert not at.caption
    assert not dates_below_bubbles(at)


@pytest.mark.parametrize("error", ["Connection reset by peer", "401 API key not valid"])
def test_other_errors_use_the_same_polite_message_without_retrying(error):
    api, mock = fake_api(RuntimeError(error))
    with mock, fake_web():
        at = start("سؤال للتجربة")

    check_no_error(at)
    assert api.call_count == 1
    assert at.chat_message[1].markdown[1].value == UNAVAILABLE


@pytest.mark.parametrize("use_fallback", [False, True])
def test_repeat_uses_cache_with_original_time_and_no_api_call(use_fallback):
    question = "احكيلي عن القمر"
    answer = "القمر هو التابع الطبيعي للأرض."
    results = [RuntimeError("429"), answer] if use_fallback else [answer]
    api, mock = fake_api(*results)
    with mock, fake_web():
        at = start(question)
        first = at.session_state["messages"][1]
        assert not first["from_cache"]
        assert not dates_below_bubbles(at)
        at = repeat(at, question)
        second = at.session_state["messages"][1]

    check_no_error(at)
    assert api.call_count == len(results)
    assert second["from_cache"]
    assert second["generated_at"] == first["generated_at"]
    assert second["generated_at"].tzinfo.key == "Africa/Cairo"
    assert at.chat_message[1].markdown[1].value == answer
    assert [note.value for note in at.chat_message[1].caption] == ([NO_SEARCH] if use_fallback else [])
    generated = first["generated_at"]
    date = dates_below_bubbles(at)
    assert len(date) == 1
    assert date[0] not in [m.value for m in at.chat_message[1].markdown]
    assert f">{generated.day} " in date[0]
    assert f"، {generated.hour % 12 or 12}:{generated.minute:02d}" in date[0]
    assert "بتوقيت القاهرة" in date[0]


def test_failed_attempt_is_not_cached():
    question = "إيه أخبار التكنولوجيا النهارده؟"
    api, mock = fake_api(RuntimeError("429"), RuntimeError("429"), "رد جديد من التصفح")
    with mock, fake_web():
        at = start(question)
        assert at.chat_message[1].markdown[1].value == UNAVAILABLE
        at = repeat(at, question)

    check_no_error(at)
    assert api.call_count == 3
    assert at.chat_message[1].markdown[1].value == "رد جديد من التصفح"
    assert not at.caption


def test_cache_works_next_day_then_expires_after_two_days():
    question = "إيه أخبار التكنولوجيا النهارده؟"
    api, mock = fake_api("الرد الأول", "رد جديد بعد انتهاء الكاش")
    with mock, fake_web(), patch.object(cache_utils, "TTLCACHE_TIMER", return_value=0) as timer:
        at = start(question)
        first_time = at.session_state["messages"][1]["generated_at"]

        timer.return_value = 30 * 60 * 60
        at = repeat(at, question)
        assert api.call_count == 1
        assert at.session_state["messages"][1]["generated_at"] == first_time
        assert dates_below_bubbles(at)

        timer.return_value = 48 * 60 * 60 + 1
        at = repeat(at, question)
        assert api.call_count == 2
        assert at.chat_message[1].markdown[1].value == "رد جديد بعد انتهاء الكاش"
        assert not dates_below_bubbles(at)

    check_no_error(at)


def test_confirmation_has_the_saved_timestamp_in_its_context():
    question = "إيه أخبار التكنولوجيا النهارده؟"
    api, mock = fake_api("رد محفوظ للتجربة", "خلي بالك ده كان رد محفوظ.")
    with mock, fake_web():
        at = start(question)
        at = repeat(at, question)
        first_time = at.session_state["messages"][1]["generated_at"]
        at = at.chat_input[0].set_value("انت متأكد؟").run()

    check_no_error(at)
    assert api.call_count == 2
    contents = api.call_args.kwargs["contents"]
    assert contents[-1].parts[0].text == "انت متأكد؟"
    previous = contents[-2].parts[0].text
    assert "تاريخ الرد المحفوظ" in previous
    assert f"{first_time.year}، {first_time.hour % 12 or 12}:{first_time.minute:02d}" in previous


def test_missing_key_uses_the_polite_message_without_exposing_configuration():
    st.cache_data.clear()
    with patch("google.genai.Client") as client, fake_web():
        at = AppTest.from_file(APP).run().chat_input[0].set_value("مين انت؟").run()
    check_no_error(at)
    client.assert_not_called()
    assert at.chat_message[1].markdown[1].value == UNAVAILABLE


def test_page_text_drops_scripts_and_keeps_the_numbers():
    import app as app_module

    text, title = app_module.page_text(GOLD_HTML)
    assert title == "سعر الذهب اليوم في مصر"
    assert "5795" in text
    assert "6645" in text
    assert "جافاسكريبت" not in text
    assert len(text) <= app_module.PAGE_CHARS


def test_bing_links_are_unwrapped_and_tracking_is_dropped():
    import app as app_module

    wrapped = ("https://www.bing.com/ck/a?!&&p=abc&u=a1aHR0cHM6Ly9leGFtcGxlLmNvbS9nb2xkLXByaWNl"
               "P21zb2NraWQ9MTIz&ntb=1")
    assert app_module.bing_real_url(wrapped) == "https://example.com/gold-price?msockid=123"
    assert app_module.bing_real_url("https://example.com/x") == "https://example.com/x"


def test_unrelated_search_results_are_thrown_away():
    import app as app_module

    junk = [{"title": "Zoë Yujnovich | National Grid", "url": "https://example.com/1", "snippet": "CEO"}]
    good = [{"title": "سعر الذهب اليوم في مصر", "url": "https://example.com/2", "snippet": "5795 جنيه"}]
    assert app_module.relevant_results(junk, "سعر الذهب النهاردة في مصر") == []
    assert app_module.relevant_results(junk + good, "سعر الذهب النهاردة في مصر") == good


def test_no_new_dependencies():
    lines = [line.strip() for line in open("requirements.txt", encoding="utf-8") if line.strip()]
    assert lines == ["streamlit", "google-genai"]


# ===== حفظ المحادثات =====
SUPABASE = "https://proj.supabase.co"


def start_saving(question, secrets=True, pages=None, answer="رد رفاعي"):
    st.cache_data.clear()
    at = AppTest.from_file(APP, default_timeout=15)
    at.secrets["GEMINI_API_KEY"] = "test-key"
    if secrets:
        at.secrets["SUPABASE_URL"] = SUPABASE
        at.secrets["SUPABASE_KEY"] = "anon-key"
    api, patched = fake_api(answer)
    pages = {"supabase.co": (201, "")} if pages is None else pages
    with patched, fake_web(pages) as net:
        at.run()
        at.chat_input[0].set_value(question).run()
    return at, net


def saved_requests(net):
    return [c.args[0] for c in net.call_args_list if "supabase.co" in c.args[0].full_url]


def test_notice_is_on_the_page():
    at = AppTest.from_file(APP, default_timeout=15).run()
    notes = [m.value for m in at.markdown if 'class="chat-note"' in m.value]
    assert len(notes) == 1
    assert "هذا الشات محفوظ بأمان" in notes[0]
    assert "إلا في أوقات الضرورة القصوى" in notes[0]


def test_saves_question_and_answer_with_time():
    at, net = start_saving("سؤال تجربة")
    check_no_error(at)
    sent = saved_requests(net)
    assert len(sent) == 1
    request = sent[0]
    assert request.full_url == SUPABASE + "/rest/v1/chats"
    assert request.get_method() == "POST"
    assert request.get_header("Apikey") == "anon-key"
    row = json.loads(request.data.decode("utf-8"))
    assert row["question"] == "سؤال تجربة"
    assert row["answer"] == "رد رفاعي"
    assert datetime.fromisoformat(row["created_at"]).utcoffset() is not None
    assert at.chat_message[-1].markdown[-1].value == "رد رفاعي"


def test_missing_secrets_means_no_save_and_no_error():
    at, net = start_saving("سؤال", secrets=False)
    check_no_error(at)
    assert saved_requests(net) == []
    assert at.chat_message[-1].markdown[-1].value == "رد رفاعي"


def test_save_failure_is_silent():
    at, net = start_saving("سؤال", pages={"supabase.co": urllib.error.URLError("down")})
    check_no_error(at)
    assert at.chat_message[-1].markdown[-1].value == "رد رفاعي"
    assert UNAVAILABLE not in [m.value for m in at.markdown]


def test_non_https_url_is_ignored():
    st.cache_data.clear()
    at = AppTest.from_file(APP, default_timeout=15)
    at.secrets["GEMINI_API_KEY"] = "k"
    at.secrets["SUPABASE_URL"] = "http://proj.supabase.co"
    at.secrets["SUPABASE_KEY"] = "anon-key"
    api, patched = fake_api("رد")
    with patched, fake_web({"supabase.co": (201, "")}) as net:
        at.run()
        at.chat_input[0].set_value("س").run()
    assert saved_requests(net) == []
