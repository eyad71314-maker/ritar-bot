"""اختبارات AppTest بعميل Gemini وهمي وشبكة وهمية، من غير أي طلب حقيقي.

طريقة التشغيل: python -m pytest test_app.py -v
"""

import io
import json
import re
import socket
import time as _time
import urllib.error
from contextlib import contextmanager
from email.message import Message
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
import streamlit as st
from google.genai import errors, types
from streamlit.runtime.caching import cache_utils
from streamlit.testing.v1 import AppTest

APP = "app.py"
UNAVAILABLE = "معلش، إيما مش قادرة تجاوب دلوقتي. إياد هو اللي عملها وبيظبطها، جرّب تاني بعد شوية."
DAILY_QUOTA = (
    "معلش، البحث عندي متوقف دلوقتي. جرّب تسألني تاني بعد شوية وأنا هكون معاك."
)
NEEDS_LIVE_INFO = "[[NEEDS_LIVE_INFO]]"
NO_SEARCH = "الإجابة دي من غير بحث على النت."
PAGE_URL = "https://example.com/gold-price"

# ستريمنج Groq: نفس شكل OpenAI (سطور SSE بحتت الرد)، والرد اللي بيتجمّع منه
GROQ_ANSWER = "سعر جرام الذهب عيار 21 النهاردة 5795 جنيه من Groq."
GROQ_SSE = "".join(
    "data: " + json.dumps({"choices": [{"delta": {"content": piece}}]}) + "\n\n"
    for piece in ["سعر جرام الذهب ", "عيار 21 النهاردة ", "5795 جنيه ", "من Groq."]
) + "data: [DONE]\n\n"

# صفحة نتايج بحث شبه نسخة SearXNG (زي searxng.world)
SEARCH_HTML = """
<html><body>
<article class="result results_links web-result">
<h3 class="result__title"><a rel="nofollow" class="result__a result-link" href="https://example.com/gold-price">سعر الذهب اليوم في مصر</a></h3>
<a rel="nofollow" class="result__url url_header link-text" href="https://example.com/gold-price">https://example.com/gold-price</a>
<p class="result__snippet result-snippet content">سعر جرام الذهب عيار 21 اليوم في مصر.</p>
<span class="engine">mwmbl</span>
</article>
<article class="result results_links web-result">
<h3 class="result__title"><a rel="nofollow" class="result__a result-link" href="https://example.com/other">سعر الذهب عيار 24</a></h3>
<p class="result__snippet result-snippet content">سعر الجرام عيار 24 النهاردة.</p>
</article>
</body></html>
"""

# رد فهرس Mwmbl: العنوان والمقتطف أجزاء معلّمة
MWMBL_JSON = """[
 {"url": "https://example.com/mwmbl-gold",
  "title": [{"value": "سعر", "is_bold": true}, {"value": " الذهب اليوم", "is_bold": false}],
  "extract": [{"value": "سعر جرام الذهب عيار 21 النهاردة 5795 جنيه.", "is_bold": false}],
  "source": "mwmbl"}
]"""

# موجز أخبار RSS (جوجل نيوز / Bing News)
NEWS_RSS = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>أخبار</title>
<item>
  <title>سعر الذهب اليوم الجمعة 18 ديسمبر 2026</title>
  <link>https://news.example/gold-today</link>
  <description>سعر جرام الذهب عيار 21 استقر عند 5795 جنيه.</description>
  <source url="https://example.com">المصري اليوم</source>
</item>
<item>
  <title>خبر مالوش علاقة</title>
  <link>https://news.example/other</link>
  <description>كورة وبطولات.</description>
</item>
</channel></rss>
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

    def __iter__(self):
        # الستريمنج بيقرا الرد سطر سطر (SSE بتاع Groq)
        return iter(self.body.splitlines(keepends=True))

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


HOSTS = {}   # اسم موقع -> عنوان، الاختبارات بتزود عليه


def _is_ip(host):
    import ipaddress
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


def fake_dns(host, port, *args, **kwargs):
    ip = HOSTS.get(host, host if host.replace(".", "").replace(":", "").isalnum() and _is_ip(host) else "93.184.216.34")
    family = socket.AF_INET6 if ":" in ip else socket.AF_INET
    return [(family, socket.SOCK_STREAM, 6, "", (ip, port))]


class ExitStackPatch:
    """بيشغّل شبكة وهمية ودي إن إس وهمي مع بعض."""

    def __init__(self, net):
        self.net = net
        self.dns = patch("socket.getaddrinfo", side_effect=fake_dns)

    def __enter__(self):
        self.dns.start()
        self.mock = self.net.start()
        return self.mock

    def __exit__(self, *args):
        self.net.stop()
        self.dns.stop()
        return False

    def __getattr__(self, name):
        return getattr(self.net, name)


def fake_web(pages=None, sent=None):
    """شبكة وهمية: بترجع الصفحات اللي الاختبار حددها وترفض الباقي.

    لو اديت `sent`، كل طلب بيتسجل فيه عشان الاختبار يبص على اللي اتبعت فعلاً.
    """
    pages = pages or {}
    sent = sent if sent is not None else []

    def urlopen(request, timeout=None):
        sent.append(request)
        url = request.full_url if hasattr(request, "full_url") else str(request)
        for part, response in pages.items():
            if part in url:
                if isinstance(response, Exception):
                    raise response
                return FakeResponse(*response)
        raise urllib.error.HTTPError(url, 403, "Forbidden", None, None)

    return ExitStackPatch(patch("urllib.request.urlopen", side_effect=urlopen))


def text_response(text):
    return types.GenerateContentResponse(candidates=[types.Candidate(
        content=types.Content(role="model", parts=[types.Part.from_text(text=text)])
    )])


def chunks(response):
    """بيقسّم رد الموديل حتت صغيرة، زي ما الستريمنج بيوصل."""
    pieces = []
    for candidate in response.candidates or []:
        content = candidate.content
        for part in (content.parts if content else []) or []:
            call = getattr(part, "function_call", None)
            if call is not None:
                pieces.append(types.GenerateContentResponse(candidates=[types.Candidate(
                    content=types.Content(role="model", parts=[types.Part(function_call=call)]))]))
                continue
            text = getattr(part, "text", None)
            if not text:
                continue
            words = text.split(" ")
            for start in range(0, len(words), 3):
                piece = " ".join(words[start:start + 3])
                pieces.append(text_response(piece + (" " if start + 3 < len(words) else "")))
    return pieces


class FakeModel:
    """موديل وهمي: بيرجّع الردود أو الأخطاء بالترتيب، والستريمنج بيقسّم النص حتت."""

    def __init__(self, results):
        self.results = list(results)
        self.calls = []

    def _next(self, contents, config, stream):
        self.calls.append({"contents": contents, "config": config, "stream": stream})
        assert self.results, "الموديل الوهمي خلص ردوده"
        result = self.results.pop(0)
        if isinstance(result, Exception):
            raise result
        return text_response(result) if isinstance(result, str) else result

    def generate_content(self, model=None, contents=None, config=None):
        return self._next(contents, config, False)

    def generate_content_stream(self, model=None, contents=None, config=None):
        return iter(chunks(self._next(contents, config, True)))

    @property
    def call_count(self):
        return len(self.calls)

    @property
    def call_args_list(self):
        return [SimpleNamespace(kwargs=call) for call in self.calls]

    @property
    def call_args(self):
        return SimpleNamespace(kwargs=self.calls[-1])


def fake_api(*results):
    """كل محاولة بترجع الرد أو الاستثناء اللي الاختبار محدده."""
    model = FakeModel(results)
    client = MagicMock()
    client.models = model
    return model, patch("google.genai.Client", return_value=client)


def app_at(default_timeout=15):
    """AppTest جاهز على شاشة الشات.

    شاشتي الترحيب والأهداف بيظهروا مرة واحدة في أول زيارة، فبنبدأ منهم في
    اختباراتهم لوحدها (آخر الملف) وبنعدّيهم هنا عشان باقي الاختبارات تفضل
    بتختبر الشات زي ما هو.
    """
    at = AppTest.from_file(APP, default_timeout=default_timeout)
    # الاختبارات دي بتختبر التطبيق نفسه، فبنعدّي شاشة الصيانة زي لينك المعاينة
    at.session_state["preview"] = True
    at.session_state["view"] = "chat"
    return at


def start(question, groq=None):
    st.cache_data.clear()
    # الكاش بقى مشترك بين الجلسات، فبنفضيه قبل كل اختبار عشان ميتلوثش من اللي قبله
    st.cache_resource.clear()
    at = app_at()
    at.secrets["GEMINI_API_KEY"] = "test-key"
    if groq:
        at.secrets["GROQ_API_KEY"] = groq
    return at.run().chat_input[0].set_value(question).run()


def rate_limit():
    return errors.ClientError(429, {"error": {"code": 429, "message": "too many requests"}})


def hinted_rate_limit():
    return errors.ClientError(429, {"error": {
        "code": 429,
        "message": "Quota exceeded for metric: generate_content_free_tier_requests. Please retry in 7.9s.",
        "status": "RESOURCE_EXHAUSTED",
        "details": [
            {"violations": [{"quotaId": "GenerateRequestsPerMinutePerProjectPerModel-FreeTier"}]},
            {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "7s"},
        ],
    }})


def daily_quota():
    return errors.ClientError(429, {"error": {
        "code": 429,
        "message": "Quota exceeded for quota metric 'Generate requests per day' of value 200",
        "status": "RESOURCE_EXHAUSTED",
    }})


@contextmanager
def fast_sleep():
    """بنسرّع الاستنى بين المحاولات عشان الاختبار ميستناش سبع ثواني، وبنقدر نشوفه."""
    real = _time.sleep
    sleeps = MagicMock(side_effect=lambda seconds: real(min(seconds, 0.01)))
    with patch("time.sleep", sleeps):
        yield sleeps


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


def test_searches_reads_a_page_and_answers_in_one_call_without_tools():
    api, mock = fake_api("سعر جرام الذهب عيار 21 النهاردة 5795 جنيه.")
    web = fake_web({"searxng.world": (200, SEARCH_HTML), "example.com/gold-price": (200, GOLD_HTML)})
    with mock, web:
        at = start("سعر الذهب النهارده كام؟")

    check_no_error(at)
    # البحث وقراية الصفحة اتعملوا من التطبيق قبل النداء، فالرد طلع بنداء واحد للموديل.
    assert api.call_count == 1
    config = api.call_args.kwargs["config"]
    assert not config.tools
    contents = api.call_args.kwargs["contents"]
    assert PAGE_URL in contents[-1].parts[0].text
    assert "6645 جنيه" in contents[-1].parts[0].text
    assert "جافاسكريبت" not in contents[-1].parts[0].text

    assert at.chat_message[1].markdown[1].value == "سعر جرام الذهب عيار 21 النهاردة 5795 جنيه."
    assert at.expander[0].label == "🌐 المصادر من تصفّح إيما"
    assert PAGE_URL in at.expander[0].markdown[0].value
    assert not at.caption
    assert not dates_below_bubbles(at)


def test_no_google_search_grounding_is_left_anywhere():
    source = open(APP, encoding="utf-8").read()
    assert "google_search" not in source
    assert "grounding_metadata" not in source
    api, mock = fake_api("أهلاً! أنا إيما.")
    with mock, fake_web():
        at = start("اشرحلي الجاذبية")
    check_no_error(at)
    config = api.call_args_list[0].kwargs["config"]
    # مفيش أي أدوات بتروح للموديل: لا function declarations ولا غيرها
    assert not config.tools
    assert "إياد عثمان سيد" in config.system_instruction
    assert "مين المطوّر" in config.system_instruction
    assert "بطريقة دافئة ومبتكرة" in config.system_instruction
    assert "تاريخ النهاردة" in config.system_instruction
    # سؤال عام من غير بحث: مفيش ملاحظة
    assert not at.caption


def test_persona_is_in_every_system_prompt_and_the_old_tone_line_is_gone():
    import app as app_module

    persona = app_module.PERSONA.strip()
    assert persona
    # الشخصية بتروح للموديل في كل النداءات: العادي، التصفح، ومن غير نت
    assert persona in app_module.system_instruction()
    assert persona in app_module.browse_config().system_instruction
    assert persona in app_module.without_browsing_config().system_instruction
    # كل سطر في الشخصية واصل فعلًا، مش نص مختصر
    for line in persona.splitlines():
        assert line in app_module.system_instruction()
    # التعليمات الوظيفية فضلت زي ما هي
    for kept in ("إياد عثمان سيد", "مين المطوّر", "بتتصفحي النت بنفسك", "تاريخ النهاردة"):
        assert kept in app_module.system_instruction()
    # الأسلوب القديم اللي كان بيسمح بفصحى جافة اتشال
    assert "باللهجة المصرية أو العربية الفصحى البسيطة" not in app_module.system_instruction()


def test_persona_reaches_the_model_in_the_call_it_makes():
    import app as app_module

    api, mock = fake_api("أهلاً! أنا إيما.")
    web = fake_web({"searxng.world": (200, SEARCH_HTML)})
    with mock, web:
        at = start("اشرحلي الجاذبية")

    check_no_error(at)
    system = api.call_args_list[0].kwargs["config"].system_instruction
    assert app_module.PERSONA.strip() in system
    assert "متتكلميش بفصحى جافة ولا بأسلوب رسمي." in system
    assert "بما فيها الردود المحفوظة، سياق لفهم المعنى فقط" in system
    assert "ما تقلّديش لهجته أو ألقابه" in system


def test_proofreads_only_the_reported_model_mistakes_across_chunk_boundaries(emma):
    chunks = ['ربنا يكي', 'له العقل ويصلحه ', 'لك. كل ', 'جز', 'يذ بيجذب اللي', ' حواليه. H₂O']
    actual = ''.join(emma.polish_model_stream(iter(chunks)))
    assert actual == 'ده موقف صعب وطبيعي تحس بالتعب فيه. كل جزيء بيجذب اللي حواليه. H₂O'


def test_proofreading_does_not_change_other_openings_or_leave_partial_words(emma):
    chunks = ['خلّينا نبدأ بالمثال. ', 'تركيب الجزي', 'ء واضح.']
    assert ''.join(emma.polish_model_stream(iter(chunks))) == ''.join(chunks)
    assert ''.join(emma.polish_model_stream([emma.HEAVY_OPENING])) == emma.SIMPLE_OPENING


def test_answer_is_streamed_to_the_page_as_it_arrives():
    import app as app_module

    model = FakeModel(["كلمة " * 12])
    client = MagicMock()
    client.models = model
    result = {"sources": {}, "browsed": False, "tried": False}
    with patch.object(app_module.st, "secrets", {"GEMINI_API_KEY": "k"}), \
            patch("google.genai.Client", return_value=client):
        pieces = list(app_module.ask_emma("اشرحلي الجاذبية", (), result))

    # الرد بيوصل حتت مش مرة واحدة، والكلام الكامل هو نفسه
    assert len(pieces) > 1
    assert "".join(pieces).strip() == result["answer"]
    assert model.calls[0]["stream"] is True


def test_live_question_is_searched_and_answered_in_one_model_call():
    api, mock = fake_api("سعر الذهب النهاردة حوالي 5795 جنيه.")
    web = fake_web({"searxng.world": (200, SEARCH_HTML)})
    with mock, web:
        at = start("سعر الذهب النهارده كام؟")

    check_no_error(at)
    # البحث وقراية الصفحات اتعملوا من التطبيق قبل النداء، فالرد طلع بنداء واحد بس.
    assert api.call_count == 1
    # والرد نفسه وصل للصفحة ستريمنج حتة حتة
    assert api.call_args.kwargs["stream"] is True
    contents = api.call_args_list[0].kwargs["contents"]
    assert PAGE_URL in contents[-1].parts[0].text
    assert at.chat_message[1].markdown[1].value == "سعر الذهب النهاردة حوالي 5795 جنيه."
    assert PAGE_URL in at.expander[0].markdown[0].value
    assert not at.caption


def test_no_tools_or_function_calls_are_ever_sent_to_the_model():
    api, mock = fake_api("أهلاً! أنا إيما.", "تمام، تحت أمرك.")
    with mock, fake_web():
        at = start("اشرحلي الجاذبية")
        at = at.chat_input[0].set_value("وعامل إيه؟").run()

    check_no_error(at)
    assert api.call_count == 2
    # كل نداء من غير أدوات: ده اللي بيمنع 400 بتاع الـ function call
    for call in api.call_args_list:
        assert not call.kwargs["config"].tools
    source = open(APP, encoding="utf-8").read()
    assert "function_declarations" not in source
    assert "function_response" not in source
    assert "types.Tool(" not in source


def test_question_and_search_results_travel_as_one_user_turn():
    api, mock = fake_api("رد")
    web = fake_web({"searxng.world": (200, SEARCH_HTML), "example.com": (200, GOLD_HTML)})
    with mock, web:
        at = start("سعر الذهب النهارده كام؟")

    check_no_error(at)
    contents = api.call_args.kwargs["contents"]
    # دور واحد بس للمستخدم: السؤال ونتايج البحث مع بعض، مش رسالتين ورا بعض
    assert [c.role for c in contents] == ["user"]
    assert "سعر الذهب النهارده كام؟" in contents[-1].parts[0].text
    assert PAGE_URL in contents[-1].parts[0].text


def test_failed_search_is_answered_with_the_note():
    api, mock = fake_api("مش قادر أتأكد من سعر النهارده.")
    with mock, fake_web():   # كل المواقع بترفض
        at = start("سعر الذهب النهارده كام؟")

    check_no_error(at)
    assert api.call_count == 1
    # مفيش نتايج، فالسؤال لوحده هو اللي راح للموديل
    assert api.call_args.kwargs["contents"][-1].parts[0].text == "سعر الذهب النهارده كام؟"
    assert [note.value for note in at.chat_message[1].caption] == [NO_SEARCH]
    assert not at.expander


def test_page_that_refuses_to_open_still_leaves_the_search_snippets():
    api, mock = fake_api("مش قادر أتأكد من السعر، بس النتايج بتقول كذا.")
    with mock, fake_web({"searxng.world": (200, SEARCH_HTML)}):   # example.com بيرفض
        at = start("سعر الذهب اليوم في مصر")

    check_no_error(at)
    assert api.call_count == 1
    sent = api.call_args.kwargs["contents"][-1].parts[0].text
    assert "سعر جرام الذهب عيار 21 اليوم في مصر" in sent   # المقتطف
    assert at.chat_message[1].markdown[1].value == "مش قادر أتأكد من السعر، بس النتايج بتقول كذا."


def test_quota_error_retries_the_same_question_without_browsing():
    question = "اشرحلي الجاذبية"
    answer = "أهلاً! أنا إيما."
    # الحد في الدقيقة اتملى: بنستنى ونجرّب مرتين، وبعد كده بنحاول من غير تصفح.
    api, mock = fake_api(rate_limit(), rate_limit(), rate_limit(), answer)
    with mock, fast_sleep() as sleeps, fake_web():
        at = start(question)

    check_no_error(at)
    assert api.call_count == 4
    browsing, no_browsing = api.call_args_list[0].kwargs, api.call_args_list[-1].kwargs
    assert browsing["contents"] == no_browsing["contents"]
    assert no_browsing["contents"][-1].parts[0].text == question
    assert not browsing["config"].tools
    assert not no_browsing["config"].tools
    assert at.chat_message[1].markdown[1].value == answer
    assert [note.value for note in at.chat_message[1].caption] == [NO_SEARCH]
    assert 2 in [call.args[0] for call in sleeps.call_args_list]


def test_short_rate_limit_is_retried_and_the_answer_still_comes():
    question = "اشرحلي الجاذبية"
    answer = "أهلاً! أنا إيما."
    api, mock = fake_api(rate_limit(), answer)
    with mock, fast_sleep(), fake_web():
        at = start(question)

    check_no_error(at)
    # المحاولة التانية نجحت، فالمستخدم شاف الرد مش رسالة العطل.
    assert api.call_count == 2
    assert at.chat_message[1].markdown[1].value == answer
    assert at.chat_message[1].markdown[1].value != UNAVAILABLE
    assert not at.caption


def test_busy_model_is_retried_instead_of_showing_the_failure_line():
    busy = errors.ServerError(503, {"error": {"code": 503, "message": "The model is overloaded."}})
    api, mock = fake_api(busy, "أهلاً! أنا إيما.")
    with mock, fast_sleep(), fake_web():
        at = start("اشرحلي الجاذبية")

    check_no_error(at)
    assert api.call_count == 2
    assert at.chat_message[1].markdown[1].value == "أهلاً! أنا إيما."


def test_retry_waits_the_time_google_asks_for():
    api, mock = fake_api(hinted_rate_limit(), "أهلاً! أنا إيما.")
    with mock, fast_sleep() as sleeps, fake_web():
        at = start("اشرحلي الجاذبية")

    check_no_error(at)
    assert api.call_count == 2
    # جوجل قالت استنى 7 ثواني، فبنستنى رقمها مش الاستنى الافتراضي
    assert [call.args[0] for call in sleeps.call_args_list if call.args[0] >= 1] == [7]
    assert at.chat_message[1].markdown[1].value == "أهلاً! أنا إيما."


def test_retry_wait_is_capped_so_the_user_does_not_wait_long():
    api, mock = fake_api(hinted_rate_limit(), hinted_rate_limit(), "أهلاً! أنا إيما.")
    with mock, fast_sleep() as sleeps, fake_web():
        at = start("اشرحلي الجاذبية")

    check_no_error(at)
    # بعد سبع ثواني الاستنى الجاي هيعدّي الحد، فبنسيب التصفح ونحاول من غيره
    assert api.call_count == 3
    waits = [call.args[0] for call in sleeps.call_args_list if call.args[0] >= 1]
    assert waits == [7]
    assert at.chat_message[1].markdown[1].value == "أهلاً! أنا إيما."


def test_daily_quota_after_a_rejected_request_still_says_the_real_reason():
    broken_tools = RuntimeError("400 INVALID_ARGUMENT: function calling is not supported")
    api, mock = fake_api(broken_tools, daily_quota())
    web = fake_web({"searxng.world": (200, SEARCH_HTML)})
    with mock, web:
        at = start("سعر الذهب النهارده كام؟")

    check_no_error(at)
    assert api.call_count == 2
    assert at.chat_message[1].markdown[1].value == DAILY_QUOTA


def test_daily_quota_says_what_happened_and_what_to_do():
    api, mock = fake_api(daily_quota(), "مش المفروض توصل للرد ده")
    with mock, fast_sleep() as sleeps, fake_web():
        at = start("اشرحلي الجاذبية")

    check_no_error(at)
    # الحد اليومي مش بيرجع بالاستنى، فمفيش محاولات زيادة ولا نداء تاني.
    assert api.call_count == 1
    # مفيش استنى بين محاولات (سليب ستريمليت الداخلي مش بتاعنا)
    assert [call.args[0] for call in sleeps.call_args_list if call.args[0] >= 1] == []
    shown = at.chat_message[1].markdown[1].value
    assert shown == DAILY_QUOTA
    assert shown != UNAVAILABLE
    assert "جوجل" in shown and "بكرة" in shown
    assert "مش قادر يجاوب" not in shown


def test_daily_quota_is_answered_by_groq_with_the_same_question_and_results():
    api, mock = fake_api(daily_quota())
    sent = []
    web = fake_web({
        "searxng.world": (200, SEARCH_HTML),
        "example.com/gold-price": (200, GOLD_HTML),
        "api.groq.com": (200, GROQ_SSE),
    }, sent)
    with mock, web:
        at = start("سعر الذهب النهارده كام؟", groq="test-groq-key")

    check_no_error(at)
    # جوجل حاول مرة واحدة وخلاص، والباقي اتعمل على Groq
    assert api.call_count == 1
    shown = at.chat_message[1].markdown[1].value
    assert shown == GROQ_ANSWER
    assert shown not in (DAILY_QUOTA, UNAVAILABLE)

    # Groq أخد نفس السؤال ونفس نتايج البحث ونفس شخصية إيما
    calls = [request for request in sent if "api.groq.com" in request.full_url]
    assert len(calls) == 1
    body = json.loads(calls[0].data.decode("utf-8"))
    assert body["model"] == "openai/gpt-oss-120b"
    assert body["reasoning_format"] == "hidden"
    assert body["stream"] is True
    assert body["messages"][0]["role"] == "system"
    assert "إيما" in body["messages"][0]["content"]
    # ونفس الشخصية الجديدة بتروح لـ Groq كمان
    import app as app_module
    assert app_module.PERSONA.strip() in body["messages"][0]["content"]
    text = "\n".join(message["content"] for message in body["messages"])
    assert "سعر الذهب النهارده كام؟" in text
    assert PAGE_URL in text
    assert "6645 جنيه" in text
    assert calls[0].headers.get("Authorization") == "Bearer test-groq-key"

    # والمصادر بتتعرض زي الأول، ومن غير ملاحظة "من غير بحث"
    assert at.expander[0].label == "🌐 المصادر من تصفّح إيما"
    assert PAGE_URL in at.expander[0].markdown[0].value
    assert not at.caption


def test_quota_that_stays_after_retries_is_answered_by_groq():
    api, mock = fake_api(rate_limit(), rate_limit(), rate_limit())
    web = fake_web({"api.groq.com": (200, GROQ_SSE)})
    with mock, fast_sleep(), web:
        at = start("اشرحلي الجاذبية", groq="test-groq-key")

    check_no_error(at)
    assert api.call_count == 3
    assert at.chat_message[1].markdown[1].value == GROQ_ANSWER


def test_without_a_groq_key_the_daily_quota_line_is_unchanged():
    api, mock = fake_api(daily_quota())
    sent = []
    web = fake_web({"api.groq.com": (200, GROQ_SSE)}, sent)
    with mock, fast_sleep(), web:
        at = start("اشرحلي الجاذبية")

    check_no_error(at)
    assert api.call_count == 1
    assert at.chat_message[1].markdown[1].value == DAILY_QUOTA
    assert not [request for request in sent if "api.groq.com" in request.full_url]


@pytest.mark.parametrize("groq_reply", [
    urllib.error.HTTPError("https://api.groq.com/openai/v1/chat/completions", 500, "boom", None, None),
    (200, ""),
])
def test_when_groq_fails_too_the_existing_line_is_shown(groq_reply):
    api, mock = fake_api(daily_quota())
    web = fake_web({"api.groq.com": groq_reply})
    with mock, web:
        at = start("اشرحلي الجاذبية", groq="test-groq-key")

    check_no_error(at)
    assert api.call_count == 1
    assert at.chat_message[1].markdown[1].value == DAILY_QUOTA
    assert not dates_below_bubbles(at)


def groq_by_model(replies, sent=None):
    """شبكة وهمية بتفرّق بين موديلات Groq حسب الموديل اللي في جسم الطلب."""
    sent = sent if sent is not None else []

    def urlopen(request, timeout=None):
        sent.append(request)
        url = request.full_url
        if "api.groq.com" in url:
            model = json.loads(request.data.decode("utf-8"))["model"]
            reply = replies.get(model)
            if reply is None:
                raise urllib.error.HTTPError(url, 404, "model_not_found", None, None)
            if isinstance(reply, Exception):
                raise reply
            return FakeResponse(*reply)
        raise urllib.error.HTTPError(url, 403, "Forbidden", None, None)

    return ExitStackPatch(patch("urllib.request.urlopen", side_effect=urlopen))


def test_retired_groq_model_falls_through_to_the_next_one():
    api, mock = fake_api(daily_quota())
    retired = urllib.error.HTTPError(
        "https://api.groq.com/openai/v1/chat/completions", 400, "model_decommissioned", None, None)
    sent = []
    web = groq_by_model({"openai/gpt-oss-120b": retired,
                         "openai/gpt-oss-20b": (200, GROQ_SSE)}, sent)
    with mock, web:
        at = start("اشرحلي الجاذبية", groq="test-groq-key")

    check_no_error(at)
    # الموديل الأول اتشال من Groq، فالتاني رد بدل ما الرد يقع
    assert at.chat_message[1].markdown[1].value == GROQ_ANSWER
    models = [json.loads(request.data.decode("utf-8"))["model"] for request in sent]
    assert models == ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]


def test_bad_groq_key_is_not_retried_on_the_next_model():
    api, mock = fake_api(daily_quota())
    bad_key = urllib.error.HTTPError(
        "https://api.groq.com/openai/v1/chat/completions", 401, "invalid_api_key", None, None)
    sent = []
    web = groq_by_model({"openai/gpt-oss-120b": bad_key,
                         "openai/gpt-oss-20b": (200, GROQ_SSE)}, sent)
    with mock, web:
        at = start("اشرحلي الجاذبية", groq="test-groq-key")

    check_no_error(at)
    # مفتاح غلط مش مشكلة موديل: مفيش فايدة نجرب موديل تاني
    assert at.chat_message[1].markdown[1].value == DAILY_QUOTA
    assert len(sent) == 1


def test_repeated_question_is_answered_from_the_shared_cache_for_a_new_visitor():
    question = "احكيلي عن القمر"
    answer = "القمر هو التابع الطبيعي للأرض."
    api, mock = fake_api(answer)
    with mock, fake_web():
        first = start(question)
        assert api.call_count == 1
        # زائر تاني في جلسة جديدة: بياخد نفس الرد من غير أي نداء للموديل
        second = app_at()
        second.secrets["GEMINI_API_KEY"] = "test-key"
        second = second.run().chat_input[0].set_value(question).run()

    check_no_error(first)
    check_no_error(second)
    assert api.call_count == 1
    cached = second.session_state["messages"][1]
    assert cached["from_cache"]
    assert second.chat_message[1].markdown[1].value == answer
    assert dates_below_bubbles(second)


def test_if_the_model_rejects_the_request_it_still_answers_from_search_results():
    broken_tools = RuntimeError("400 INVALID_ARGUMENT: function calling is not supported")
    api, mock = fake_api(broken_tools, "سعر الذهب 5795 جنيه من الموقع.")
    web = fake_web({"searxng.world": (200, SEARCH_HTML)})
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
    api, mock = fake_api(rate_limit(), rate_limit(), rate_limit(), second_result)
    with mock, fast_sleep(), fake_web():
        at = start("سعر الذهب النهارده كام؟")

    check_no_error(at)
    assert api.call_count == 4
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
    results = [rate_limit(), rate_limit(), rate_limit(), answer] if use_fallback else [answer]
    api, mock = fake_api(*results)
    with mock, fast_sleep(), fake_web():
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
    # ثلاث محاولات للتصفح + ثلاث محاولات من غير تصفح، وبعدهم الرد في المرة التانية.
    api, mock = fake_api(*([rate_limit()] * 6), "رد جديد من التصفح")
    with mock, fast_sleep(), fake_web():
        at = start(question)
        assert at.chat_message[1].markdown[1].value == UNAVAILABLE
        at = repeat(at, question)

    check_no_error(at)
    assert api.call_count == 7
    assert at.chat_message[1].markdown[1].value == "رد جديد من التصفح"
    # السؤال محتاج معلومة حالية والبحث مرجّعش نتايج، فالملاحظة بتظهر مع الرد
    assert [note.value for note in at.caption] == [NO_SEARCH]


def test_cache_works_next_day_then_expires_after_two_days(emma):
    question = "إيه أخبار التكنولوجيا النهارده؟"
    api, mock = fake_api("الرد الأول", "رد جديد بعد انتهاء الكاش")
    with mock, fake_web():
        at = start(question)
        first_time = at.session_state["messages"][1]["generated_at"]
        store = at.session_state["reply_cache"]
        key = emma.cache_key(question, ())
        entry = store[key]

        # بعد يوم: الرد لسه محفوظ، فمفيش أي نداء جديد
        entry["expires_at"] = _time.time() + 24 * 60 * 60
        at = repeat(at, question)
        assert api.call_count == 1
        assert at.session_state["messages"][1]["generated_at"] == first_time
        assert dates_below_bubbles(at)

        # بعد يومين: الكاش خلص، فبيسأل الموديل تاني
        store[key]["expires_at"] = _time.time() - 1
        at = repeat(at, question)
        assert api.call_count == 2
        assert at.chat_message[1].markdown[1].value == "رد جديد بعد انتهاء الكاش"
        assert not dates_below_bubbles(at)

    check_no_error(at)


def test_old_register_cache_is_ignored_without_removing_history(emma):
    question = "سؤال عادي"
    old_key = (4, question, ())
    old_entry = {"answer": "يا صاحبي", "expires_at": _time.time() + 3600}
    cache = {"entries": {old_key: old_entry}, "lock": MagicMock()}
    with patch.object(emma, "reply_cache", return_value=cache):
        assert emma.cache_get(question, ()) is None
    assert cache["entries"][old_key] == old_entry


def test_confirmation_has_the_saved_timestamp_in_its_context():
    question = "إيه أخبار التكنولوجيا النهارده؟"
    api, mock = fake_api("رد محفوظ للتجربة", "خلي بالك ده كان رد محفوظ.")
    with mock, fake_web():
        at = start(question)
        at = repeat(at, question)
        first_time = at.session_state["messages"][1]["generated_at"]
        at = at.chat_input[0].set_value("طيب زودني تفاصيل اكتر").run()

    check_no_error(at)
    assert api.call_count == 2
    contents = api.call_args.kwargs["contents"]
    assert contents[-1].parts[0].text == "طيب زودني تفاصيل اكتر"
    previous = contents[-2].parts[0].text
    assert "تاريخ الرد المحفوظ" in previous
    assert f"{first_time.year}، {first_time.hour % 12 or 12}:{first_time.minute:02d}" in previous


def test_missing_key_uses_the_polite_message_without_exposing_configuration():
    st.cache_data.clear()
    with patch("google.genai.Client") as client, fake_web():
        at = app_at().run().chat_input[0].set_value("اشرحلي الجاذبية").run()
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


def test_searx_results_are_parsed_with_links_and_snippets():
    import app as app_module

    results = app_module.parse_searx(SEARCH_HTML)
    assert [item["url"] for item in results] == ["https://example.com/gold-price",
                                                 "https://example.com/other"]
    assert results[0]["title"] == "سعر الذهب اليوم في مصر"
    assert "5795" not in results[0]["snippet"]
    assert "عيار 21" in results[0]["snippet"]


def test_mwmbl_results_join_the_highlighted_pieces():
    import app as app_module

    with fake_web({"api.mwmbl.org": (200, MWMBL_JSON)}) as net:
        results = app_module.search_mwmbl("سعر الذهب النهارده")

    assert len(results) == 1
    assert results[0]["url"] == "https://example.com/mwmbl-gold"
    assert results[0]["title"] == "سعر الذهب اليوم"
    assert "5795" in results[0]["snippet"]


def test_news_rss_results_carry_the_publisher_and_are_not_fetched():
    import app as app_module

    results = app_module.parse_rss(NEWS_RSS)
    assert len(results) == 2
    assert results[0]["url"] == "https://news.example/gold-today"
    assert results[0]["snippet"].startswith("المصري اليوم")
    # لينك الخبر تحويل مش صفحة، فمش بنحاول نفتحه
    assert all(item["snippet_only"] for item in results)


def test_news_snippet_that_repeats_the_title_becomes_the_publisher_name():
    import app as app_module

    rss = """<rss><channel><item>
      <title>سعر الدولار اليوم الجمعة 18 ديسمبر 2026</title>
      <link>https://news.google.com/rss/articles/abc</link>
      <description>سعر الدولار اليوم الجمعة 18 ديسمبر 2026 سعر الدولار</description>
      <source url="https://example.com">اليوم السابع</source>
    </item></channel></rss>"""
    results = app_module.parse_rss(rss)
    assert results[0]["snippet"] == "اليوم السابع"

    fetched = []
    def counted(request, timeout=None):
        fetched.append(request.full_url)
        raise urllib.error.HTTPError(request.full_url, 403, "Forbidden", None, None)

    with patch("urllib.request.urlopen", side_effect=counted), \
            patch("socket.getaddrinfo", side_effect=fake_dns):
        pages = app_module.read_pages(results)
    assert pages == []
    assert not [url for url in fetched if "news.example" in url]


def test_blocked_source_falls_through_to_the_next_one():
    import app as app_module

    # نسخة SearXNG بترفض (403)، فبنجيب من فهرس Mwmbl بدلها
    pages = {"api.mwmbl.org": (200, MWMBL_JSON)}
    with fake_web(pages):
        results = app_module.web_search("سعر الذهب النهارده")

    assert results
    assert results[0]["url"] == "https://example.com/mwmbl-gold"


def test_every_source_blocked_returns_no_results_instead_of_raising():
    import app as app_module

    with fake_web():   # كل المصادر 403
        assert app_module.web_search("سعر الذهب النهارده") == []


def test_wikipedia_is_asked_with_its_own_user_agent():
    import app as app_module

    seen = {}

    body = json.dumps({"query": {"search": [
        {"title": "دولار أمريكي", "snippet": "عملة"}
    ]}}).encode("utf-8")

    def fake_get(url, data=None, timeout=None, user_agent=None):
        seen["url"] = url
        seen["ua"] = user_agent
        return 200, body, "utf-8"

    with patch.object(app_module, "http_get", side_effect=fake_get):
        results = app_module.search_wikipedia("دولار")

    assert results and results[0]["url"].startswith("https://ar.wikipedia.org/wiki/")
    assert seen["ua"] == app_module.WIKI_UA
    assert "wikipedia.org/w/api.php" in seen["url"]


def test_unrelated_search_results_are_thrown_away():
    import app as app_module

    junk = [{"title": "Zoë Yujnovich | National Grid", "url": "https://example.com/1", "snippet": "CEO"}]
    good = [{"title": "سعر الذهب اليوم في مصر", "url": "https://example.com/2", "snippet": "5795 جنيه"}]
    assert app_module.relevant_results(junk, "سعر الذهب النهاردة في مصر") == []
    assert app_module.relevant_results(junk + good, "سعر الذهب النهاردة في مصر") == good


def test_no_new_dependencies():
    # streamlit وgoogle-genai للتطبيق، وpypdf بتقرا نص PDF عندنا بدل ما نبعته
    # كله للموديل (بياكل من حد الاستخدام المجاني).
    # fpdf2 + uharfbuzz + fonttools لتصدير الإجابة PDF: fpdf2 بيرسم الملف،
    # uharfbuzz بيعمل تشكيل العربي، وfonttools بيضمّن الخط جوه الملف.
    # مفيش أي مكتبة تانية.
    lines = [line.strip() for line in open("requirements.txt", encoding="utf-8") if line.strip()]
    assert lines == [
        "streamlit>=1.42", "google-genai", "pypdf",
        "fpdf2", "uharfbuzz", "fonttools",
    ]


# ===== حفظ المحادثات =====
SUPABASE = "https://proj.supabase.co"


def start_saving(question, secrets=True, pages=None, answer="رد إيما"):
    st.cache_data.clear()
    st.cache_resource.clear()
    at = app_at()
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
    at = app_at().run()
    notes = [m.value for m in at.markdown if 'class="chat-note"' in m.value]
    assert len(notes) == 1
    assert "المحادثة بتتحفظ لمراجعة الأخطاء وتحسين الخدمة." in notes[0]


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
    assert row["answer"] == "رد إيما"
    assert datetime.fromisoformat(row["created_at"]).utcoffset() is not None
    assert at.chat_message[-1].markdown[-1].value == "رد إيما"


def test_missing_secrets_means_no_save_and_no_error():
    at, net = start_saving("سؤال", secrets=False)
    check_no_error(at)
    assert saved_requests(net) == []
    assert at.chat_message[-1].markdown[-1].value == "رد إيما"


def test_save_failure_is_silent():
    at, net = start_saving("سؤال", pages={"supabase.co": urllib.error.URLError("down")})
    check_no_error(at)
    assert at.chat_message[-1].markdown[-1].value == "رد إيما"
    assert UNAVAILABLE not in [m.value for m in at.markdown]


def test_non_https_url_is_ignored():
    st.cache_data.clear()
    at = app_at()
    at.secrets["GEMINI_API_KEY"] = "k"
    at.secrets["SUPABASE_URL"] = "http://proj.supabase.co"
    at.secrets["SUPABASE_KEY"] = "anon-key"
    api, patched = fake_api("رد")
    with patched, fake_web({"supabase.co": (201, "")}) as net:
        at.run()
        at.chat_input[0].set_value("س").run()
    assert saved_requests(net) == []


# ===== أمان فتح الصفحات =====
import importlib.util


@pytest.fixture(scope="module")
def emma():
    spec = importlib.util.spec_from_file_location("emma_app", APP)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def redirect(location):
    headers = Message()
    headers["Location"] = location
    return urllib.error.HTTPError("http://x", 302, "Found", headers, None)


@pytest.mark.parametrize("ip", [
    "127.0.0.1", "10.1.2.3", "172.16.0.9", "192.168.1.1", "169.254.169.254",
    "100.64.0.1", "0.0.0.0", "::1", "fe80::1", "fc00::1", "::ffff:127.0.0.1",
    "::ffff:169.254.169.254", "::ffff:10.0.0.1", "64:ff9b::a00:1", "2002:7f00:1::1",
    "224.0.0.1", "not-an-ip",
])
def test_private_addresses_are_refused(emma, ip):
    assert not emma.ip_is_public(ip)


@pytest.mark.parametrize("ip", ["93.184.216.34", "8.8.8.8", "2606:2800:220:1::1", "::ffff:8.8.8.8"])
def test_public_addresses_are_allowed(emma, ip):
    assert emma.ip_is_public(ip)


@pytest.mark.parametrize("url", [
    "file:///etc/passwd", "ftp://example.com/a", "gopher://example.com", "javascript:alert(1)",
    "http://localhost/admin", "http://127.0.0.1/", "http://[::1]/", "http://[::ffff:7f00:1]/",
    "http://169.254.169.254/latest/meta-data/", "http://metadata.google.internal/",
    "http://printer.local/", "http://intranet/", "http://user:pass@example.com/",
    "http://example.com:8080/", "http://2130706433/", "", "http:///nohost",
])
def test_unsafe_urls_are_refused(emma, url):
    with fake_web():
        assert not emma.is_public_url(url)


def test_hostname_that_resolves_to_private_is_refused(emma):
    HOSTS["sneaky.example"] = "10.0.0.5"
    HOSTS["mapped.example"] = "::ffff:127.0.0.1"
    HOSTS["mixed.example"] = "93.184.216.34"
    try:
        with fake_web():
            assert not emma.is_public_url("https://sneaky.example/")
            assert not emma.is_public_url("https://mapped.example/")
            assert emma.is_public_url("https://mixed.example/")
            assert emma.is_public_url("https://example.com/a")
            assert emma.is_public_url("http://example.com:80/a")
    finally:
        HOSTS.clear()


def test_redirect_to_private_address_is_not_followed(emma):
    pages = {"start.example": redirect("http://169.254.169.254/latest/meta-data/")}
    with fake_web(pages) as net:
        assert emma.http_get("https://start.example/")[0] == 0
    assert [c.args[0].full_url for c in net.call_args_list] == ["https://start.example/"]


def test_redirect_to_hostname_that_resolves_private_is_not_followed(emma):
    HOSTS["inner.example"] = "192.168.0.10"
    try:
        pages = {"start.example": redirect("https://inner.example/x")}
        with fake_web(pages) as net:
            assert emma.http_get("https://start.example/")[0] == 0
        assert len(net.call_args_list) == 1
    finally:
        HOSTS.clear()


def test_public_redirect_is_followed(emma):
    pages = {"/moved": (200, "ok"), "start.example": redirect("/moved")}
    with fake_web(pages):
        assert emma.http_get("https://start.example/")[:2] == (200, b"ok")


def test_redirect_loop_is_capped(emma):
    with fake_web({"loop.example": redirect("https://loop.example/again")}) as net:
        assert emma.http_get("https://loop.example/")[0] == 0
    assert len(net.call_args_list) == emma.MAX_REDIRECTS + 1


def test_reader_never_gets_private_or_odd_urls(emma):
    with fake_web({"jina.ai": (200, "Title: x\nMarkdown Content:\n" + "نص " * 100)}) as net:
        assert emma.read_with_reader("http://127.0.0.1/secret") == ("", "")
        assert emma.read_with_reader("file:///etc/passwd") == ("", "")
        assert emma.fetch_page("http://169.254.169.254/") is None
    assert net.call_args_list == []


def test_reader_is_used_for_public_pages_that_block_plain_fetch(emma):
    body = "Title: صفحة\nMarkdown Content:\n" + "كلام مفيد عن السعر " * 30
    pages = {"jina.ai": (200, body)}   # الموقع نفسه بيرجع 403
    with fake_web(pages):
        page = emma.fetch_page("https://blocked.example/p")
    assert page and "كلام مفيد" in page["text"]


def test_the_model_never_gets_tools_so_it_cannot_open_its_own_urls():
    at = app_at()
    at.secrets["GEMINI_API_KEY"] = "k"
    st.cache_data.clear()
    api, patched = fake_api("جاوبت من معرفتي")
    with patched, fake_web({"169.254": (200, "SECRET")}) as net:
        at.run()
        at.chat_input[0].set_value("اشرحلي حاجة").run()
    check_no_error(at)
    assert api.call_count == 1
    assert not api.call_args.kwargs["config"].tools
    assert net.call_args_list == []


# ===== جودة البحث والسرعة =====


def item(url, title="عنوان سعر"):
    return {"title": title, "url": url, "snippet": "سعر"}


def test_page_text_sent_to_the_model_is_kept_short(emma):
    long_page = {"title": "ت", "text": "معلومة مفيدة " * 400, "url": "https://a.example/1"}
    results = [{"title": "ت", "url": "https://a.example/1", "snippet": "مقتطف"}]
    with patch.object(emma, "web_search", return_value=results), \
            patch.object(emma, "read_pages", return_value=[long_page]):
        text, _, _ = emma.search_and_read("سعر الذهب")
    page_part = text.split("نص الصفحات اللي اتقرت", 1)[1]
    assert len(page_part) < emma.PER_PAGE_CHARS + 300
    assert emma.PER_PAGE_CHARS <= 1200
    assert emma.NET_TIMEOUT <= 8 and emma.READ_DEADLINE <= 6


def test_query_is_cleaned_and_dated(emma):
    query = emma.clean_query("ممكن تقولي كام سعر الدولار النهاردة؟")
    assert "ممكن" not in query and "؟" not in query
    assert "الدولار" in query and str(emma.datetime.now(emma.CAIRO).year) in query
    assert emma.clean_query("اشرح الجاذبية") == "اشرح الجاذبية"


def test_results_are_deduped_and_authoritative_first(emma):
    ddg = [item("https://www.blog.example/a"), item("https://news.example/x/"), item("https://blog.example/a#top")]
    bing = [item("https://ar.wikipedia.org/wiki/x"), item("https://news.example/x"), item("https://other.example/1")]
    merged = emma.merge_results([ddg, bing])
    urls = [m["url"] for m in merged]
    assert len({emma.url_key(u) for u in urls}) == len(urls)
    assert urls[0].startswith("https://ar.wikipedia.org")
    many = emma.merge_results([[item(f"https://same.example/{n}") for n in range(5)]])
    assert len(many) == 2   # أقصى نتيجتين من الموقع الواحد


def test_stalled_page_is_skipped_and_answer_starts_early(emma):
    good = {"title": "ت", "text": "كلام " * 100}

    def fake_read(url):
        if "slow" in url:
            _time.sleep(3)
            return None
        return dict(good, url=url)

    results = [item("https://a.example/1"), item("https://slow.example/2"), item("https://b.example/3")]
    with patch.object(emma, "read_page", side_effect=fake_read):
        started = _time.monotonic()
        pages = emma.read_pages(results)
    assert _time.monotonic() - started < 2
    assert [p["url"] for p in pages] == ["https://a.example/1", "https://b.example/3"]


def test_deadline_returns_what_is_ready(emma):
    with patch.object(emma, "read_page", side_effect=lambda url: _time.sleep(3)):
        started = _time.monotonic()
        assert emma.read_pages([item("https://slow.example/1")], deadline=0.3) == []
    assert _time.monotonic() - started < 2


def test_archive_is_second_way_to_read_blocked_pages(emma):
    snapshot = "https://web.archive.org/web/20261201000000/https://blocked.example/p"
    available = json.dumps({"archived_snapshots": {"closest": {"url": snapshot, "timestamp": "20261201000000"}}})
    body = "<html><body><p>" + "محتوى الصفحة المحفوظة عن الموضوع. " * 20 + "</p></body></html>"
    pages = {"web.archive.org/web/": (200, body), "archive.org/wayback/available": (200, available)}
    with fake_web(pages):   # القارئ الأول بيفشل (403) فبنروح للأرشيف
        page = emma.fetch_page("https://blocked.example/p")
    assert page and "محتوى الصفحة المحفوظة" in page["text"]
    assert "2026-12-01" in page["text"]


def test_search_result_text_includes_page_text_and_page_is_cached():
    st.cache_data.clear()
    api, mock = fake_api("عيار 21 بـ 5795 جنيه")
    pages = {"searxng.world": (200, SEARCH_HTML), "example.com": (200, GOLD_HTML)}
    at = app_at(default_timeout=20)
    at.secrets["GEMINI_API_KEY"] = "k"
    with mock, fake_web(pages) as net:
        at.run()
        at.chat_input[0].set_value("سعر الذهب").run()
        gold_fetches = [c for c in net.call_args_list if "example.com/gold-price" in c.args[0].full_url]
    check_no_error(at)
    sent = api.call_args_list[0].kwargs["contents"][-1].parts[0].text
    assert "6645 جنيه" in sent
    assert len(gold_fetches) == 1


# ===== الأعطال اللي مش المفروض تطلع رسالة العطل =====
def test_knowledge_answer_is_retried_before_the_polite_line():
    # الحد في الدقيقة اتملى: ثلاث محاولات للتصفح، وبعدها الرد من غير تصفح بيتجرّب
    # كمان بدل ما الرسالة الهادية تظهر على طول.
    api, mock = fake_api(
        rate_limit(), rate_limit(), rate_limit(), rate_limit(), "أهلاً! أنا إيما.",
    )
    with mock, fast_sleep(), fake_web():
        at = start("اشرحلي الجاذبية")

    check_no_error(at)
    assert api.call_count == 5
    assert at.chat_message[1].markdown[1].value == "أهلاً! أنا إيما."
    assert UNAVAILABLE not in [m.value for m in at.markdown]


def test_rejected_request_is_logged_with_its_full_message(capsys):
    message = ("Function call is missing a thought_signature in functionCall parts. "
               "This is required for models like gemini-3.5-flash.")
    rejected = errors.ClientError(400, {"error": {
        "code": 400, "message": message, "status": "INVALID_ARGUMENT"}})
    api, mock = fake_api(rejected, "سعر الذهب النهاردة 5795 جنيه من نتايج البحث.")
    with mock, fake_web({"searxng.world": (200, SEARCH_HTML)}):
        at = start("سعر الذهب النهارده كام؟")

    check_no_error(at)
    # الرد جه من نتايج البحث اللي التطبيق جمعه، واللوج فيه رسالة جوجل كاملة
    assert api.call_count == 2
    assert at.chat_message[1].markdown[1].value == "سعر الذهب النهاردة 5795 جنيه من نتايج البحث."
    err = capsys.readouterr().err
    assert "[emma:model_failed]" in err
    assert "thought_signature" in err
    assert "[emma:model_failed_message] " + message in err


def test_polite_line_keeps_the_real_error_in_the_log(capsys):
    api, mock = fake_api(RuntimeError("boom"))
    with mock, fake_web():
        at = start("سؤال للتجربة")

    check_no_error(at)
    assert at.chat_message[1].markdown[1].value == UNAVAILABLE
    assert "[emma:answer_failed] RuntimeError: boom" in capsys.readouterr().err


def test_page_that_crashes_is_skipped_instead_of_failing_the_answer():
    api, mock = fake_api("سعر الذهب النهارده 5795 جنيه.")
    pages = {"searxng.world": (200, SEARCH_HTML), "example.com": RuntimeError("boom")}
    with mock, fake_web(pages):
        at = start("سعر الذهب النهارده كام؟")

    check_no_error(at)
    assert api.call_count == 1
    assert at.chat_message[1].markdown[1].value == "سعر الذهب النهارده 5795 جنيه."
    assert UNAVAILABLE not in [m.value for m in at.markdown]


def test_save_failure_is_logged_and_not_shown(capsys):
    at, net = start_saving("سؤال", pages={"supabase.co": urllib.error.URLError("down")})
    check_no_error(at)
    assert at.chat_message[-1].markdown[-1].value == "رد إيما"
    assert "[emma:save_failed]" in capsys.readouterr().err


def test_crashing_search_returns_no_results_instead_of_raising(emma, capsys):
    with patch.object(emma, "web_search", side_effect=RuntimeError("dns down")):
        assert emma.search_and_read("سعر الدولار") == ("", [], [])
    assert "[emma:search_failed] RuntimeError: dns down" in capsys.readouterr().err


def test_crashing_page_fetch_returns_none_and_is_logged(emma, capsys):
    with fake_web({"example.com": RuntimeError("boom")}):
        assert emma.fetch_page("https://example.com/page") is None
    assert "[emma:page_failed]" in capsys.readouterr().err


def test_page_that_crashes_while_reading_is_skipped(emma, capsys):
    results = [item("https://a.example/1"), item("https://b.example/2")]
    good = {"title": "ب", "text": "كلام " * 100}

    def read(url):
        if "a.example" in url:
            raise RuntimeError("boom")
        return dict(good, url=url)

    with patch.object(emma, "read_page", side_effect=read):
        pages = emma.read_pages(results)
    assert [page["url"] for page in pages] == ["https://b.example/2"]
    assert "[emma:page_failed]" in capsys.readouterr().err


SEARCH_ROWS = [{"title": "سعر الدولار", "url": "https://a.example/1", "snippet": "مقتطف"}]


def test_live_check_marker_searches_again_and_answers_in_a_second_call(emma):
    model = FakeModel([NEEDS_LIVE_INFO, "سعر الدولار النهاردة 48.5 جنيه من الموقع."])
    client = MagicMock()
    client.models = model
    result = {"sources": {}, "browsed": False, "tried": False}
    contents = [types.Content(role="user", parts=[types.Part.from_text(text="سعر الدولار كام؟")])]
    with patch.object(emma, "search_and_read",
                      return_value=("نتايج البحث", list(SEARCH_ROWS), [])):
        text = "".join(emma.browse_answer(client, contents, "سعر الدولار كام؟", result))

    # العلامة مش بتظهر للمستخدم، والرد جه في نداء تاني بعد ما التطبيق دوّر
    assert text == "سعر الدولار النهاردة 48.5 جنيه من الموقع."
    assert NEEDS_LIVE_INFO not in text
    assert model.call_count == 2
    assert result["browsed"] is True
    assert result["sources"] == {"https://a.example/1": "سعر الدولار"}


def test_live_check_marker_with_no_search_results_uses_the_polite_message():
    api, mock = fake_api(NEEDS_LIVE_INFO, NEEDS_LIVE_INFO)
    with mock, fake_web():
        at = start("سعر الدولار النهارده كام؟")

    check_no_error(at)
    # مفيش نتايج، فالعلامة بتتقري كإنها "مش قادر يتأكد"، ومحاولة من غير نت برضه
    # مرجّعتش حاجة، وبعدها بس تظهر الرسالة الهادية.
    assert api.call_count == 2
    assert at.chat_message[1].markdown[1].value == UNAVAILABLE
    assert NEEDS_LIVE_INFO not in [m.value for m in at.markdown]


def test_marker_never_shows_up_while_the_answer_streams(emma):
    pieces = list(emma.visible_stream(iter(["سعر ", "الذهب ", NEEDS_LIVE_INFO])))
    assert "".join(pieces) == "سعر الذهب "
    assert NEEDS_LIVE_INFO not in "".join(pieces)


def test_ask_emma_answers_from_knowledge_when_search_crashes(emma, capsys):
    model = FakeModel(["مش متأكد من سعر النهارده، جرّب تسألني تاني."])
    client = MagicMock()
    client.models = model
    result = {"sources": {}, "browsed": False, "tried": False}
    with patch.object(emma, "st", SimpleNamespace(secrets={"GEMINI_API_KEY": "k"})), \
            patch("google.genai.Client", return_value=client), \
            patch.object(emma, "web_search", side_effect=RuntimeError("dns down")):
        text = "".join(emma.ask_emma("سعر الدولار النهارده كام؟", (), result))

    assert text == "مش متأكد من سعر النهارده، جرّب تسألني تاني."
    assert model.call_count == 1
    # الملاحظة اللي بتظهر للمستخدم: الإجابة من غير بحث
    assert result["without_search"] is True
    assert "[emma:search_failed] RuntimeError: dns down" in capsys.readouterr().err


# ===== الشاشات الأولى: الترحيب والأهداف =====
def first_visit(**secrets):
    """زيارة جديدة خالص: مفيش أي حالة محفوظة، فالشاشات لازم تظهر من الأول."""
    st.cache_data.clear()
    st.cache_resource.clear()
    at = AppTest.from_file(APP, default_timeout=15)
    at.secrets["GEMINI_API_KEY"] = "test-key"
    at.session_state["preview"] = True
    for name, value in secrets.items():
        at.secrets[name] = value
    return at.run()


def page_text(at):
    return " ".join(m.value for m in at.markdown)


def test_first_visit_opens_on_the_intro_screen():
    at = first_visit()
    check_no_error(at)
    assert at.session_state["view"] == "intro"
    assert len(at.chat_input) == 0
    assert [b.label for b in at.button] == ["ابدأ المحادثة"]
    page = page_text(at)
    assert "مساعدة ذكية للطلبة" in page
    assert "إيما" in page
    assert "مساعدة ذكية معاك في المذاكرة" in page
    assert "وبتدوّر في المواقع بنفسها" in page
    assert "إياد عثمان سيد" in page


def test_intro_button_moves_to_the_objectives_screen():
    at = first_visit()
    at.button[0].click().run()
    check_no_error(at)
    assert at.session_state["view"] == "goals"
    assert [b.label for b in at.button] == ["يلا نبدأ"]
    assert len(at.chat_input) == 0
    page = page_text(at)
    assert "الأهداف" in page
    assert "إيه اللي هتاخده" in page and "من إيما؟" in page
    assert "خمس حاجات بتفرق معاك في يومك الدراسي" in page
    for title in ("تفهم الدرس بسهولة", "ترتّب وقتك", "تاخد نصيحة صادقة",
                  "تلاقي المعلومة الجديدة", "تكمّل للأخر"):
        assert title in page


def test_continue_button_opens_the_chat_with_the_notice():
    at = first_visit()
    at.button[0].click().run()
    at.button[0].click().run()
    check_no_error(at)
    assert at.session_state["view"] == "chat"
    assert len(at.chat_input) == 1
    notes = [m.value for m in at.markdown if 'class="chat-note"' in m.value]
    assert len(notes) == 1 and "المحادثة بتتحفظ لمراجعة الأخطاء وتحسين الخدمة." in notes[0]
    assert "🗑️ مسح" in [b.label for b in at.button]
    # عنوان "جرب تسأل إيما عن" اتشال في تصميم الأورورا، ومكانه بقى السؤالين
    pool = set(chip_pool())
    chips = [b.label for b in at.button if b.label in pool]
    assert len(chips) == 2 and chips[0] != chips[1]


def test_brand_header_has_no_stray_markup_on_the_chat_screen():
    # ماركداون بيقفل بلوك الـHTML عند أول سطر فاضي، وأي وسم بعده بيطلع على
    # الشاشة كنص بايت (زي </div>). الهيدر لازم يبقى سطر واحد من غير فراغات جواه.
    import app as app_module
    for show_owner in (True, False):
        html = app_module.brand_header_html(show_owner)
        # مفيش سطر فاضي جوه البلوك (ده اللي بيقطع الـHTML ويطلّع وسم بايت)
        assert not re.search(r"\n[ \t]*\n", html)
        assert html.count("<div") == html.count("</div>")
        assert ("owner-line" in html) is show_owner
        assert "إيما" in html


def test_screens_show_once_per_visit():
    at = first_visit()
    at.button[0].click().run()
    at.button[0].click().run()
    at.run().run()
    assert at.session_state["view"] == "chat"
    assert len(at.chat_input) == 1
    assert "مساعدة ذكية للطلبة" not in page_text(at)
    assert "إيه اللي هتاخده" not in page_text(at)


def test_buttons_switch_the_screen_without_an_extra_rerun():
    # on_click بتحط الحالة قبل الرسم، فالشاشة الجديدة بتيجي في نفس النداء
    at = first_visit()
    at.button[0].click().run()
    assert at.session_state["view"] == "goals"
    assert len(at.button) == 1
    assert at.button[0].label == "يلا نبدأ"


def test_chat_still_answers_after_the_screens():
    api, patched = fake_api("أهلاً يا صاحبي، أنا إيما.")
    at = first_visit()
    with patched:
        at.button[0].click().run()
        at.button[0].click().run()
        at.chat_input[0].set_value("اشرحلي الجاذبية").run()
    check_no_error(at)
    assert at.session_state["view"] == "chat"
    assert at.chat_message[-1].markdown[-1].value == "أهلاً يا صاحبي، أنا إيما."


# ===== الملفات اللي الطالب بيبعتها =====
# التطبيق بيقرا الملفات عندنا (نص PDF وWord والتكست)، والصور والـ PDF الممسوح
# بس هي اللي بتتبعت للموديل كصور. الاختبارات دي بتتأكد من الحدود والرسايل
# اللي بتظهر للطالب، وإن الملفات مش بتتبعت للموديل كبايتات على الفاضي.
import io
import zipfile

FILE_ANSWER = "الملف بيتكلم عن الخلية وإنها وحدة بناء الكائن الحي."


class FakeUpload:
    """ملف مرفوع وهمي، بنفس اللي st.chat_input بيرجعه."""

    def __init__(self, name, data):
        self.name = name
        self.type = ""
        self.size = len(data)
        self._data = data

    def getvalue(self):
        return self._data


def pdf_bytes(pages=1, text="Chapter one: the cell is the unit of life"):
    """PDF حقيقي بسيط فيه نص، عشان نتأكد إننا بنقرا النص عندنا."""
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    writer = PdfWriter()
    font = writer._add_object(DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
    }))
    for _ in range(pages):
        page = writer.add_blank_page(width=595, height=842)
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): font}),
        })
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 40 780 Td ({text}) Tj ET".encode("latin-1"))
        page[NameObject("/Contents")] = writer._add_object(stream)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def docx_bytes(text="الفصل الأول: الخلية وحدة بناء الكائن الحي"):
    """DOCX حقيقي بسيط: زيب فيه document.xml زي اللي Word بيعمله."""
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:body></w:document>"
    )
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as book:
        book.writestr("word/document.xml", xml)
    return out.getvalue()


def attachment(name, data=None, text="", scanned=False):
    ext = name.rsplit(".", 1)[-1].lower()
    mime = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg",
            "webp": "image/webp", "pdf": "application/pdf"}.get(ext, "")
    return {
        "name": name, "ext": ext,
        "size": len(data if data is not None else text.encode()),
        "pages": 1, "mime": mime, "text": text, "data": data, "scanned": scanned,
    }


def file_app(attachments, groq=None):
    """تطبيق جاهز على الشات وفيه ملفات مرفقة، بمنوديل وهمي."""
    st.cache_data.clear()
    st.cache_resource.clear()
    at = app_at()
    at.secrets["GEMINI_API_KEY"] = "test-key"
    if groq:
        at.secrets["GROQ_API_KEY"] = groq
    at.session_state["attachments"] = list(attachments)
    return at


def file_parts(api):
    return api.call_args.kwargs["contents"][-1].parts


def test_the_chat_input_takes_files():
    at = app_at().run()
    proto = at.chat_input[0].proto
    assert proto.accept_file
    assert ".pdf" in list(proto.file_type)
    # سقف ستريمليت أعلى من سقفنا: إحنا اللي بنرفض الملف الكبير برسالة عربي
    assert proto.max_upload_size_mb > 10


def test_a_text_file_is_read_here_and_sent_as_text():
    text = "الفصل الأول: الخلية هي وحدة بناء الكائن الحي."
    at = file_app([attachment("lesson.txt", text=text)])
    api, mock = fake_api(FILE_ANSWER)
    with mock:
        at.run()
        at.chat_input[0].set_value("لخصلي الملف").run()

    check_no_error(at)
    parts = file_parts(api)
    assert text in "\n".join(part.text or "" for part in parts)
    # الملف النصي بيتقرا عندنا، فمفيش بايتات رايحة للموديل
    assert not [part for part in parts if getattr(part, "inline_data", None)]
    assert at.chat_message[-1].markdown[-1].value == FILE_ANSWER
    # مفيش أي شرح تحت الرد: الرد نفسه بس
    assert not at.caption
    # اسم الملف بيبان في رسالة الطالب
    bubbles = [m.value for m in at.markdown if 'class="bubble-file"' in m.value]
    assert any("lesson.txt" in bubble for bubble in bubbles)
    # وزرار التنزيل بيظهر مع الرد
    assert [b for b in at.get("download_button") if "نزّل الرد" in b.label]


def test_a_text_pdf_is_read_here_instead_of_being_uploaded(emma):
    data = pdf_bytes(text="Chapter one: the cell is the unit of life. "
                          "Cells are the building blocks of every living thing.")
    item, error = emma.read_upload(FakeUpload("notes.pdf", data))
    assert error is None
    assert "Chapter one" in item["text"]
    # مش بنحتفظ ببايتات الملف لما نقدر نقرا نصه
    assert item["data"] is None
    assert item["scanned"] is False


def test_a_word_file_is_read_here(emma):
    item, error = emma.read_upload(FakeUpload("lesson.docx", docx_bytes()))
    assert error is None
    assert "الخلية وحدة بناء الكائن الحي" in item["text"]
    assert item["data"] is None


def test_a_photo_is_sent_to_the_model_as_a_picture():
    photo = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
    at = file_app([attachment("homework.png", data=photo)])
    api, mock = fake_api("السؤال الأول إجابته كذا.")
    with mock:
        at.run()
        at.chat_input[0].set_value("حل الصورة").run()

    check_no_error(at)
    inline = [part for part in file_parts(api) if getattr(part, "inline_data", None)]
    assert len(inline) == 1
    assert inline[0].inline_data.mime_type == "image/png"
    assert inline[0].inline_data.data == photo


def test_a_scanned_pdf_goes_as_pictures(emma):
    data = pdf_bytes(pages=2, text="")
    item, error = emma.read_upload(FakeUpload("scan.pdf", data))
    assert error is None
    assert item["scanned"] is True
    assert item["data"] == data


@pytest.mark.parametrize("name, message", [
    ("slides.pptx", "MSG_FILE_TYPE"),
    ("sheet.xlsx", "MSG_FILE_TYPE"),
    ("old.doc", "MSG_FILE_OLD_WORD"),
    ("photo.heic", "MSG_FILE_HEIC"),
])
def test_unsupported_files_get_a_clear_message(emma, name, message):
    item, error = emma.read_upload(FakeUpload(name, b"x" * 100))
    assert item is None
    assert error == getattr(emma, message)
    # والرسالة بتقول للطالب يبعت إيه بدل كده
    if message == "MSG_FILE_TYPE":
        assert "PDF" in error


def test_a_file_over_ten_megabytes_is_refused(emma):
    item, error = emma.read_upload(FakeUpload("big.pdf", b"x" * (11 * 1024 * 1024)))
    assert item is None
    assert error == emma.MSG_FILE_BIG


def test_a_pdf_over_fifty_pages_is_refused(emma):
    item, error = emma.read_upload(FakeUpload("book.pdf", pdf_bytes(pages=51)))
    assert item is None
    assert error == emma.MSG_FILE_PAGES


def test_a_password_protected_pdf_asks_to_remove_the_password(emma):
    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.encrypt("secret")
    out = io.BytesIO()
    writer.write(out)

    item, error = emma.read_upload(FakeUpload("locked.pdf", out.getvalue()))
    assert item is None
    assert error == emma.MSG_FILE_LOCKED


def test_more_than_three_files_is_refused(emma):
    files, errors = emma.collect_files(
        [FakeUpload(f"note{index}.txt", b"hello") for index in range(4)], [])
    assert len(files) == 3
    assert errors == [emma.MSG_FILE_MANY]


def test_a_file_turn_does_not_search_the_web():
    at = file_app([attachment("lesson.txt", text="الملف مش بيتكلم عن الأسعار.")])
    api, mock = fake_api(FILE_ANSWER)
    sent = []
    with mock, fake_web({}, sent):
        at.run()
        at.chat_input[0].set_value("كام سعر الذهب النهاردة؟").run()

    check_no_error(at)
    assert api.call_count == 1
    assert sent == []      # مفيش أي طلب نت خالص
    assert at.chat_message[-1].markdown[-1].value == FILE_ANSWER


def test_a_file_turn_is_never_answered_from_the_cache():
    at = file_app([attachment("lesson.txt", text="نص الملف")])
    api, mock = fake_api(FILE_ANSWER, FILE_ANSWER)
    with mock:
        at.run()
        at.chat_input[0].set_value("لخصلي").run()
        # نفس السؤال بنفس السياق الفاضي تاني، المفروض ميجيش من الكاش
        at.session_state["messages"] = []
        at.session_state["attachments"] = [attachment("lesson.txt", text="نص الملف")]
        at.run()
        at.chat_input[0].set_value("لخصلي").run()

    assert api.call_count == 2


def test_a_file_turn_never_falls_back_to_groq():
    at = file_app([attachment("lesson.txt", text="نص الملف")], groq="test-groq-key")
    api, mock = fake_api(rate_limit(), rate_limit(), rate_limit())
    sent = []
    with mock, fast_sleep(), fake_web({"api.groq.com": (200, GROQ_SSE)}, sent):
        at.run()
        at.chat_input[0].set_value("لخصلي").run()

    import app as app_module
    assert not [request for request in sent if "api.groq.com" in request.full_url]
    assert at.chat_message[-1].markdown[-1].value == app_module.MSG_FILE_BUSY


def test_the_attached_file_shows_above_the_input_and_can_be_removed():
    at = file_app([attachment("lesson.txt", text="نص")])
    at.run()
    chips = [m.value for m in at.markdown if 'class="attach-chip"' in m.value]
    assert len(chips) == 1
    assert "lesson.txt" in chips[0]

    drop = [button for button in at.button if button.label == "✕"]
    assert len(drop) == 1
    drop[0].click().run()
    assert at.session_state["attachments"] == []


def test_clearing_the_chat_clears_the_files_too():
    at = file_app([attachment("lesson.txt", text="نص")])
    at.run()
    clear = [button for button in at.button if "مسح" in button.label][0]
    clear.click().run()
    assert at.session_state["attachments"] == []


# ===== وضع الصيانة =====
def test_the_app_is_closed_for_visitors_by_default():
    st.cache_data.clear()
    st.cache_resource.clear()
    at = AppTest.from_file(APP, default_timeout=15)
    at.secrets["GEMINI_API_KEY"] = "test-key"
    at.run()

    text = page_text(at)
    assert "إيما مش متاح دلوقتي" in text
    assert "إياد بيظبط فيه" in text
    assert "٨ بالليل" in text
    assert len(at.chat_input) == 0
    assert "ابدأ المحادثة" not in text


def test_the_preview_token_is_the_only_way_in(emma):
    assert emma.MAINTENANCE is True
    assert emma.token_matches(emma.PREVIEW_TOKEN)
    assert not emma.token_matches("")
    assert not emma.token_matches("wrong")
    assert not emma.token_matches(None)


def test_the_preview_session_gets_past_the_maintenance_screen():
    st.cache_data.clear()
    st.cache_resource.clear()
    at = AppTest.from_file(APP, default_timeout=15)
    at.secrets["GEMINI_API_KEY"] = "test-key"
    at.session_state["preview"] = True
    at.session_state["view"] = "chat"
    at.run()

    assert len(at.chat_input) == 1
    assert "إيما مش متاح دلوقتي" not in page_text(at)


# ===== بنك الإجابات المحلي =====
def bank_file():
    return json.load(open("answer_bank.json", encoding="utf-8"))


def test_bank_is_valid_data_with_answers_and_questions():
    entries = bank_file()["entries"]
    assert len(entries) >= 150
    for entry in entries:
        assert entry["ask"] and entry["answer"].strip()
        assert entry["topic"]


def test_bank_variants_are_distinct_when_present():
    # أي إجابة ليها بدائل: البدائل كلها مختلفة عن بعضها وعن الإجابة الأصلية
    for entry in bank_file()["entries"]:
        if "answers" not in entry:
            continue
        options = entry["answers"]
        assert len(options) >= 2, entry["topic"]
        assert len(set(options)) == len(options), entry["topic"]
        for option in options:
            assert len(option.strip()) >= 40, (entry["topic"], option[:30])


def test_front_questions_have_ten_distinct_answers():
    wanted = {"إزاي تذاكر أقل وتفتكر أكتر؟", "ليه الأهرامات لسه واقفة لحد دلوقتي؟"}
    found = {}
    for entry in bank_file()["entries"]:
        if wanted & set(entry["ask"]):
            found[entry["topic"]] = entry.get("answers") or [entry["answer"]]
    assert len(found) == 2
    for topic, options in found.items():
        assert len(options) >= 10, (topic, len(options))
        assert len(set(options)) == len(options), topic


def test_bank_has_no_dated_or_live_content():
    # الأسعار والتواريخ ممنوعة في السؤال والجواب. "دلوقتي" ممنوعة في الجواب بس،
    # لأن السؤال ممكن يقول "لحد دلوقتي" في سؤال تاريخي عام، وده مش محتوى بيتقادم.
    banned = ("سعر الذهب", "سعر الدولار", "النهارده", "النهاردة")
    for entry in bank_file()["entries"]:
        answers = list(entry.get("answers") or [entry["answer"]])
        joined = " ".join(entry["ask"]) + " " + " ".join(answers)
        for word in banned:
            assert word not in joined, (entry["topic"], word)
        for answer in answers:
            assert "دلوقتي" not in answer, entry["topic"]


def test_bank_question_is_answered_locally_without_the_model():
    api, mock = fake_api()   # مفيش ردود: أي نداء للموديل يفشل الاختبار
    with mock, fake_web():
        at = start("ازيك يا إيما")
    check_no_error(at)
    assert api.call_count == 0
    assert "الحمد لله" in at.chat_message[1].markdown[1].value


def test_front_question_gives_a_different_answer_each_time():
    api, mock = fake_api()   # مفيش ردود: أي نداء للموديل يفشل الاختبار
    question = "إزاي تذاكر أقل وتفتكر أكتر؟"
    with mock, fake_web():
        at = start(question)
        first = at.chat_message[1].markdown[1].value
        at = repeat(at, question)
        second = at.chat_message[1].markdown[1].value
    check_no_error(at)
    assert api.call_count == 0
    assert first and second and first != second


def test_bank_answer_is_not_cached_and_has_no_date_below_it():
    api, mock = fake_api()
    with mock, fake_web():
        at = start("ازيك يا إيما")
        at = repeat(at, "ازيك يا إيما")
    check_no_error(at)
    assert api.call_count == 0
    assert not at.session_state["messages"][1]["from_cache"]
    assert not dates_below_bubbles(at)


def test_typing_indicator_is_css_only_and_cleared_in_every_path():
    source = open(APP, encoding="utf-8").read()
    # مؤشر بيكتب: تلات نقط بـ CSS بس، ومفيش سبينر ستريمليت اللي كان بيظهر وقت الانتظار
    assert "t-dot" in source and "إيما بيكتب" in source
    assert "st.spinner(" not in source
    # بيتشال في كل مسار (البحث الحي، المنصب، الموديل، وفي الآخر قبل حفظ الرد)
    assert source.count("clear_typing(typing)") >= 4
    api, mock = fake_api("الإجابة من الموديل.")
    with mock, fake_web():
        at = start("اشرحلي الجاذبية")
    assert at.chat_message[1].markdown[1].value == "الإجابة من الموديل."


def test_bank_matches_without_hamza_or_diacritics():
    api, mock = fake_api()
    with mock, fake_web():
        at = start("ازاى احفظ الدرس بسرعه")
    assert api.call_count == 0
    assert "الحفظ" in at.chat_message[1].markdown[1].value


# ===== أسئلة الشريط اللي بتدور =====
def chip_pool():
    return json.load(open("chip_questions.json", encoding="utf-8"))["questions"]


def chip_buttons(at):
    pool = set(chip_pool())
    return [b for b in at.button if b.label in pool]


def test_chip_pool_is_a_big_list_of_clean_distinct_questions():
    pool = chip_pool()
    assert 180 <= len(pool) <= 260
    assert len(set(pool)) == len(pool)
    for question in pool:
        assert question == question.strip()
        assert 6 <= len(question) <= 45, question


def test_every_chip_question_is_answered_from_its_own_bank_entry():
    # كل سؤال في الشريط عنده إجابة في البنك، وإجابة واحدة بس: مفيش سؤال
    # بيروح للموديل، ومفيش سؤال بيتقاسمه إدخالين في البنك.
    import app as app_module
    entries = bank_file()["entries"]
    app_module.load_answer_bank.clear()
    for question in chip_pool():
        owners = [e for e in entries if question in (e.get("ask") or [])]
        assert len(owners) == 1, question
        options = owners[0].get("answers") or [owners[0]["answer"]]
        matched = app_module.bank_match(question)
        assert matched is not None, question
        assert matched["answer"] in options, question


def test_chip_click_is_answered_from_the_bank_without_the_model():
    api, mock = fake_api()   # مفيش ردود: أي نداء للموديل يفشل الاختبار
    st.cache_data.clear()
    st.cache_resource.clear()
    with mock, fake_web():
        at = app_at()
        at.secrets["GEMINI_API_KEY"] = "test-key"
        at = at.run()
        chips = chip_buttons(at)
        assert len(chips) == 2
        question = chips[0].label
        chips[0].click().run()
    check_no_error(at)
    assert api.call_count == 0
    assert len(at.chat_message) == 2
    entry = next(e for e in bank_file()["entries"] if question in (e.get("ask") or []))
    options = entry.get("answers") or [entry["answer"]]
    # الشاشة بتحط علامات عزل حوالين الرموز الرياضية، فبنشيلها قبل المقارنة
    shown = at.chat_message[1].markdown[1].value.replace("\u2066", "").replace("\u2069", "")
    assert shown in [option.replace("\u2066", "").replace("\u2069", "")
                     for option in options]


def test_chips_stay_the_same_two_while_the_visitor_is_on_the_screen():
    st.cache_data.clear()
    st.cache_resource.clear()
    at = app_at()
    at.secrets["GEMINI_API_KEY"] = "test-key"
    at = at.run()
    first = [b.label for b in chip_buttons(at)]
    at = at.run()
    assert [b.label for b in chip_buttons(at)] == first


def test_chip_pairs_change_between_visits_and_never_repeat_in_a_row():
    import app as app_module
    pool = app_module.load_chip_pool()
    assert len(pool) >= 180
    app_module.chip_recent_pairs.clear()
    draws = [app_module.new_chip_pair(pool) for _ in range(60)]
    assert all(len(set(pair)) == 2 for pair in draws)
    assert len({frozenset(pair) for pair in draws}) == len(draws)
    for before, after in zip(draws, draws[1:]):
        assert set(before) != set(after)


def test_clearing_the_chat_brings_new_chips():
    st.cache_data.clear()
    st.cache_resource.clear()
    at = app_at()
    at.secrets["GEMINI_API_KEY"] = "test-key"
    at = at.run()
    before = frozenset(b.label for b in chip_buttons(at))
    at.button[0].click().run()   # زرار المسح
    after = frozenset(b.label for b in chip_buttons(at))
    assert len(after) == 2
    assert after != before


def test_out_of_bank_question_still_goes_to_the_model():
    api, mock = fake_api("الإجابة من الموديل.")
    with mock, fake_web():
        at = start("اشرحلي الجاذبية")
    assert api.call_count == 1
    assert at.chat_message[1].markdown[1].value == "الإجابة من الموديل."


def test_one_generic_word_does_not_pull_a_canned_answer():
    api, mock = fake_api("رد الموديل.")
    with mock, fake_web():
        at = start("سؤال")
    assert api.call_count == 1


SPORTS_JSON = json.dumps({"results": [{
    "strHomeTeam": "Al Ahly", "strAwayTeam": "Asyut Petroleum",
    "intHomeScore": "4", "intAwayScore": "1", "dateEvent": "2026-12-14",
    "strLeague": "Egyptian Premier League"}]})
TABLE_JSON = json.dumps({"table": [
    {"intRank": "1", "strTeam": "Pyramids", "intPoints": "33"},
    {"intRank": "2", "strTeam": "Al Ahly", "intPoints": "26"}]})


def test_match_result_comes_from_the_results_source():
    api, mock = fake_api()
    web = fake_web({"thesportsdb.com/api/v1/json/123/eventslast": (200, SPORTS_JSON)})
    with mock, web:
        at = start("نتيجة مباراة الأهلي النهارده؟")
    check_no_error(at)
    assert api.call_count == 0
    answer = at.chat_message[1].markdown[1].value
    assert "الأهلي 4 - 1 بترول أسيوط" in answer
    assert "14 ديسمبر" in answer


def test_league_table_comes_from_the_standings_source():
    api, mock = fake_api()
    web = fake_web({"lookuptable": (200, TABLE_JSON)})
    with mock, web:
        at = start("ترتيب الدوري المصري النهارده؟")
    check_no_error(at)
    assert api.call_count == 0
    answer = at.chat_message[1].markdown[1].value
    assert "بيراميدز" in answer and "33" in answer


# ===== المسؤولون الحاليون =====
CABINET_HTML = (
    '<div class="row"><h6>السيد الدكتور/ محمد عبد اللطيف</h6>'
    '<a href="/Hierarchy/Profile/23"><p>وزير التربية والتعليم والتعليم الفني</p></a></div>'
)


def officials_file():
    return json.load(open("officials.json", encoding="utf-8"))


def officials_module():
    import app as app_module
    st.cache_resource.clear()
    return app_module


def test_officials_file_carries_a_source_and_a_fetch_date():
    data = officials_file()
    assert data["source"].startswith("https://cabinet.gov.eg")
    datetime.strptime(data["updated"], "%Y-%m-%d")


def test_every_official_has_a_position_a_name_and_a_source():
    entries = officials_file()["entries"]
    assert len(entries) >= 25
    for entry in entries:
        assert entry["position"].strip()
        assert entry["name"].strip()
        assert entry["source"].startswith(("https://cabinet.gov.eg", "https://www.presidency.eg"))


def test_the_cabinet_page_is_parsed_with_names_and_profile_links():
    app_module = officials_module()
    assert app_module.parse_cabinet(CABINET_HTML) == [{
        "position": "وزير التربية والتعليم والتعليم الفني",
        "name": "محمد عبد اللطيف",
        "source": "https://cabinet.gov.eg/Hierarchy/Profile/23",
    }]


def test_an_entry_without_a_source_is_dropped(monkeypatch, tmp_path):
    app_module = officials_module()
    broken = tmp_path / "officials.json"
    broken.write_text(json.dumps({"updated": "2026-12-19", "source": "https://cabinet.gov.eg",
                                  "entries": [{"position": "وزير الصحة", "name": "حد"}]},
                                 ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(app_module, "OFFICIALS_PATH", str(broken))
    assert app_module.bundled_officials() == []


def test_officials_fall_back_to_the_file_when_the_site_fails():
    app_module = officials_module()

    def broken(*args, **kwargs):
        raise OSError("الشبكة وقعت")

    with patch.object(app_module, "http_get", side_effect=broken):
        rows = app_module.cabinet_officials()
    assert any(row["position"] == "رئيس مجلس الوزراء" for row in rows)
    assert any(row["position"] == "وزير التربية والتعليم والتعليم الفني" for row in rows)


def test_a_minister_question_is_answered_without_a_date_in_the_sentence():
    app_module = officials_module()
    with patch.object(app_module, "cabinet_officials", return_value=app_module.bundled_officials()):
        text, sources = app_module.officials_answer("مين وزير التعليم")
    assert "محمد عبد اللطيف" in text
    assert not any(char.isdigit() for char in text)
    assert "تحديث" not in text and "آخر" not in text
    assert sources[0][1].startswith("https://cabinet.gov.eg/Hierarchy/Profile/")


def test_an_unknown_position_is_not_guessed():
    app_module = officials_module()
    with patch.object(app_module, "cabinet_officials", return_value=app_module.bundled_officials()):
        assert app_module.officials_answer("مين رئيس مجلس النواب") is None


def test_a_general_question_is_not_taken_as_an_official_question():
    app_module = officials_module()
    with patch.object(app_module, "cabinet_officials", return_value=app_module.bundled_officials()):
        assert app_module.officials_answer("سعر الذهب النهارده كام؟") is None


def test_a_minister_question_is_answered_locally_without_the_model():
    api, mock = fake_api()
    with mock, fake_web():
        at = start("مين وزير التربية والتعليم")
    check_no_error(at)
    assert api.call_count == 0
    assert "محمد عبد اللطيف" in at.chat_message[1].markdown[1].value


def test_a_question_about_another_country_is_not_answered_with_an_egyptian_minister():
    app_module = officials_module()
    with patch.object(app_module, "cabinet_officials", return_value=app_module.bundled_officials()):
        assert app_module.officials_answer("مين رئيس وزراء بريطانيا") is None


# ===== الدوريات الأوروبية ودوري أبطال أوروبا =====
EPL_TABLE_JSON = json.dumps({"table": [
    {"intRank": "1", "strTeam": "Arsenal", "intPoints": "34"},
    {"intRank": "2", "strTeam": "Manchester City", "intPoints": "31"},
    {"intRank": "3", "strTeam": "Liverpool", "intPoints": "30"},
]})

CUP_JSON = json.dumps({"events": [
    {"strHomeTeam": "Real Madrid", "strAwayTeam": "Manchester City",
     "intHomeScore": "2", "intAwayScore": "1", "dateEvent": "2026-12-10"},
    {"strHomeTeam": "Bayern Munich", "strAwayTeam": "Paris Saint-Germain",
     "intHomeScore": "3", "intAwayScore": "0", "dateEvent": "2026-12-09"},
]})


def test_each_big_league_asks_the_source_for_its_own_id():
    import app as app_module
    seen = []

    def fake_json(url, **kwargs):
        seen.append(url)
        return {"table": [{"intRank": "1", "strTeam": "Arsenal", "intPoints": "1"}]}

    with patch.object(app_module, "http_json", side_effect=fake_json):
        for question in ("ترتيب البريميرليج", "ترتيب الليجا", "ترتيب الكالتشيو",
                         "ترتيب البوندسليجا", "ترتيب الليج 1", "ترتيب الدوري"):
            app_module.league_table(question)
    assert [url.split("l=")[1].split("&")[0] for url in seen] == [
        "4328", "4335", "4332", "4331", "4334", "4829"]


def test_the_english_league_table_is_answered_locally():
    api, mock = fake_api()
    with mock, fake_web({"lookuptable.php?l=4328": (200, EPL_TABLE_JSON)}):
        at = start("ترتيب الدوري الإنجليزي النهارده؟")
    check_no_error(at)
    assert api.call_count == 0
    answer = at.chat_message[1].markdown[1].value
    assert "أرسنال" in answer and "الدوري الإنجليزي" in answer


def test_the_champions_league_results_come_from_the_source():
    api, mock = fake_api()
    with mock, fake_web({"eventspastleague.php?id=4480": (200, CUP_JSON)}):
        at = start("نتايج ماتشات دوري أبطال أوروبا")
    check_no_error(at)
    assert api.call_count == 0
    answer = at.chat_message[1].markdown[1].value
    assert "ريال مدريد" in answer and "دوري أبطال أوروبا" in answer


def test_the_champions_league_table_is_never_invented():
    import app as app_module
    with patch.object(app_module, "http_json") as fake:
        assert app_module.league_table("ترتيب دوري أبطال أوروبا") is None
        assert fake.call_count == 0


# ===== المعادلات وسط الكلام العربي =====
# التطبيق RTL، فالمعادلة اللاتيني وسط جملة عربية بتطلع بالعكس (2H₂O + ₂CO → ₂2O + ₄CH)
# إلا لو اتلفّت في عزل LTR. الاختبارات دي بتقفل الباب على الرجوع للمشكلة دي.
def test_chemistry_equation_is_isolated_so_it_does_not_reverse():
    import app as app_module
    line = "• معادلة الاحتراق: 2CH₄ + 2O₂ → CO₂ + 2H₂O"
    fixed = app_module.isolate_formulas(line)

    assert fixed.startswith("• ")                       # النقطة فضلت برة العزل
    assert "\u20662CH₄ + 2O₂ → CO₂ + 2H₂O\u2069" in fixed
    # الكلام العربي والنقطتين قبل المعادلة ما اتغيروش
    assert fixed.startswith("• معادلة الاحتراق: \u2066")


def test_physics_equation_mid_sentence_is_isolated():
    import app as app_module
    line = "السرعة النهائية: v = u + a t = 0 + 3 × 5 = 15 m/s"
    fixed = app_module.isolate_formulas(line)

    assert "\u2066v = u + a t = 0 + 3 × 5 = 15 m/s\u2069" in fixed
    assert fixed.startswith("السرعة النهائية: ")


def test_arabic_text_and_plain_numbers_are_left_alone():
    import app as app_module
    for text in ("عيار 21 بـ 5,810 جنيه للبيع", "احتراق الميثان بيطلع مية وطاقة", ""):
        assert app_module.isolate_formulas(text) == text


def test_links_and_code_are_never_wrapped():
    import app as app_module
    for text in ("- [سعر الذهب](https://example.com/gold-price)",
                 "اكتب `pip install x` في التيرمنال",
                 "شوف https://example.com/a?b=2"):
        assert app_module.isolate_formulas(text) == text


def test_page_shows_the_equation_isolated():
    # من غير العزل ده، اللي بيظهر للطالب في الصفحة بتبقى معادلة متقلبة
    api, mock = fake_api("• معادلة الاحتراق: 2CH₄ + 2O₂ → CO₂ + 2H₂O")
    with mock, fake_web():
        at = start("اكتب معادلة احتراق الميثان")

    check_no_error(at)
    shown = at.chat_message[1].markdown[1].value
    assert "\u20662CH₄ + 2O₂ → CO₂ + 2H₂O\u2069" in shown


def test_the_page_css_forces_equations_ltr():
    # المعادلة اللي بتترسم بمكتبة الرياضة بتورث اتجاه الصفحة العربي، فبتتقلب.
    # القاعدة دي هي اللي بتثبتها LTR، ومينفعش تتشال.
    source = open("app.py", encoding="utf-8").read()
    assert '[data-testid="stMarkdownContainer"] .katex,' in source
    assert "unicode-bidi: isolate !important;" in source


# ===== تصدير الإجابة PDF =====
def test_answer_gets_a_pdf_download_button():
    long_answer = " ".join(["المذاكرة بالاستدعاء النشط أحسن من القراية المتكررة."] * 12)
    api, mock = fake_api(long_answer)
    with mock, fake_web():
        at = start("إزاي أذاكر صح؟")

    check_no_error(at)
    assert [b for b in at.get("download_button") if "PDF" in b.label]


def test_short_answer_has_no_pdf_button():
    api, mock = fake_api("أهلاً! أنا إيما.")
    with mock, fake_web():
        at = start("السلام عليكم")

    check_no_error(at)
    assert not [b for b in at.get("download_button") if "PDF" in b.label]


def test_pdf_export_makes_a_real_pdf_with_the_font_inside():
    import pdf_export

    data = pdf_export.build_answer_pdf("إزاي أذاكر أقل؟", "الفكرة إنك تستدعي من دماغك. " * 30)

    assert data.startswith(b"%PDF")
    assert len(data) > 5000
    # الخط العربي لازم يبقى مضمّن جوه الملف نفسه مش متسند على خط الجهاز
    assert b"FontFile2" in data


def test_pdf_text_converts_latex_and_drops_emoji():
    import pdf_export

    assert pdf_export._clean_latex(
        r"$\text{CH}_4 + 2\text{O}_2 \rightarrow \text{CO}_2 + 2\text{H}_2\text{O}$"
    ) == "CH₄ + 2O₂ → CO₂ + 2H₂O"
    assert pdf_export._clean_latex(r"s = \frac{1}{2} a t^2") == "s = 1/2 a t²"


def test_pdf_fractions_never_glue_their_digits():
    import pdf_export

    assert pdf_export._clean_latex(r"\frac{1}{2}") == "1/2"
    assert pdf_export._clean_latex(r"\frac{3}{4}") == "3/4"
    assert pdf_export._clean_latex(r"\frac{a}{b}") == "a/b"
    # الكسور المركبة واللي جوه أقواس
    assert pdf_export._clean_latex(r"\frac{a+b}{c+d}") == "(a+b)/(c+d)"
    assert pdf_export._clean_latex(r"\frac{\frac{1}{2}}{3}") == "(1/2)/3"
    assert pdf_export._clean_latex(r"\frac12") == "1/2"
    assert pdf_export._clean_latex(r"\frac{v_0}{a}") == "v₀/a"


def test_pdf_roots_exponents_and_symbols():
    import pdf_export

    assert pdf_export._clean_latex(r"\sqrt{x}") == "√x"
    assert pdf_export._clean_latex(r"\sqrt{2gh}") == "√2gh"
    assert pdf_export._clean_latex(r"\sqrt{a+b}") == "√(a+b)"
    assert pdf_export._clean_latex(r"\sqrt[3]{V}") == "∛V"
    assert pdf_export._clean_latex(r"10^{-3}") == "10⁻³"
    assert pdf_export._clean_latex(r"x_{12}") == "x₁₂"
    assert pdf_export._clean_latex(r"30^\circ") == "30°"
    assert pdf_export._clean_latex(r"\Delta T") == "Δ T"
    assert pdf_export._clean_latex(r"x \leq 5") == "x ≤ 5"
    assert pdf_export._clean_latex(r"\pi r^2") == "π r²"
    assert pdf_export._clean_latex(r"\sin \theta") == "sin θ"


def test_pdf_keeps_the_symbols_in_the_embedded_font():
    import pdf_export

    covered = pdf_export._coverage()
    for char in "√∛≤≥≠≈±×÷·°ΔπθΣ∞∑∫∂∇∈⇒→←⁺⁻₀₁₂ⁿ":
        assert ord(char) in covered, f"الخط مش فيه {char}"


def test_pdf_formula_line_keeps_its_order():
    import pdf_export

    # العربي بيتقري من اليمين واللاتيني من الشمال، والسطر بيتقسم لوحدات اتجاه
    segments = pdf_export.direction_segments("(a+b)/(c+d) و 1/2")
    assert segments[0] == ("(a+b)/(c+d) ", False)
    assert segments[1] == ("و", True)
    assert segments[2] == (" 1/2", False)
    assert pdf_export.clean_text("خطة المذاكرة ✨ والنجاح ✅").strip() == "خطة المذاكرة والنجاح"


def test_pdf_filename_comes_from_the_question():
    import pdf_export

    name = pdf_export.pdf_filename("إزاي تذاكر أقل وتفتكر أكتر؟")
    assert name.startswith("إيما - ") and name.endswith(".pdf")
    assert "/" not in pdf_export.pdf_filename("سؤال/ فيه شرطة / ورموز")


def test_pdf_table_rows_are_readable_and_separators_dropped():
    import pdf_export

    assert pdf_export.table_row("| الطريقة | الوقت |") == ["الطريقة", "الوقت"]
    assert pdf_export.table_row("|---|---|") is None
    assert pdf_export.table_row("|:---|---:|") is None
    data = pdf_export.build_answer_pdf("جدول", "| أ | ب |\n|---|---|\n| 1 | 2 |\n" * 4)
    assert data.startswith(b"%PDF")


def test_pdf_button_only_for_content_worth_keeping():
    import app as app_module

    bank = json.load(open("answer_bank.json", encoding="utf-8"))["entries"]
    study = next(e for e in bank if "تذاكر" in (e.get("ask") or [""])[0])
    pyramids = next(
        e for e in bank if "لسه واقفه" in " ".join(app_module.normalize_ar(e["ask"][0]))
    )

    # إجابات البنك اللي فيها محتوى مذاكرة: الزرار بيظهر
    assert app_module.answer_needs_pdf(study["ask"][0], study["answer"]) is True
    assert app_module.answer_needs_pdf(pyramids["ask"][0], pyramids["answer"]) is True


def test_pdf_button_stays_off_for_greetings_and_small_talk():
    import app as app_module

    greeting = (
        "وعليكم السلام ورحمة الله وبركاته يا صاحبي 🌟 أنا إيما، موجود معاك. "
        "اسألني في أي حاجة في المذاكرة أو في يومك وأنا هساعدك على قد ما أقدر."
    )
    assert app_module.answer_needs_pdf("السلام عليكم", greeting) is False
    assert app_module.answer_needs_pdf("عامل ايه يا إيما", greeting) is False
    assert app_module.answer_needs_pdf("ازيك", "أنا تمام، الحمد لله. إنت عامل إيه؟") is False
    # سؤال فيه كلمة "عامل" جوه "اتعامل" مش تحية
    assert app_module._is_greeting("ازاي اتعامل مع اهلي") is False


def test_pdf_button_stays_off_for_live_prices_and_weather():
    import app as app_module

    long_live = (
        "سعر الذهب بيتغير على مدار اليوم، وأفضل حاجة تشوفه من موقع البورصة أو محل "
        "الذهب اللي جنبك قبل ما تشتري أو تبيع. الفرق بين عيار 21 وعيار 24 بيفرق في "
        "السعر، وكمان المصنعية بتتغير من محل لمحل. "
    ) * 4
    for question in (
        "سعر الذهب النهاردة كام؟",
        "الدولار بكام النهاردة",
        "الجو النهاردة في القاهرة",
        "نتيجة مباراة الأهلي امبارح",
    ):
        assert app_module.answer_needs_pdf(question, long_live) is False
    # لكن سؤال شرح فيه كلمة من نفس العيلة بيتعامل كمذاكرة
    assert app_module._is_live_ask("اشرح قوانين الحرارة") is False


def test_pdf_button_needs_real_structure_not_just_length():
    import app as app_module

    chatty = "أيوة طبعًا، الكلام ده سهل. " * 20
    assert app_module.answer_needs_pdf("قولي حاجة حلوة", chatty) is False
    lesson = (
        "## قانون نيوتن التاني\n\n"
        "القانون بيقول إن القوة = الكتلة × العجلة.\n\n"
        "1) لو الكتلة ثابتة، القوة بتزيد العجلة.\n"
        "2) لو القوة ثابتة، الكتلة الكبيرة عجلتها أقل.\n"
        "3) الوحدة: نيوتن = كجم × م/ث².\n\n"
        "مثال: عربية كتلتها 1000 كجم وعجلتها 2 م/ث²، تبقى القوة 2000 نيوتن.\n"
        "والقانون ده أساس معظم مسائل الميكانيكا في الثانوية العامة.\n"
    )
    assert app_module.answer_needs_pdf("اشرحلي قانون نيوتن التاني", lesson) is True


def test_pdf_button_shows_for_every_variant_of_a_study_question():
    import app as app_module

    bank = json.load(open("answer_bank.json", encoding="utf-8"))["entries"]
    study = next(e for e in bank if "تذاكر اقل" in " ".join(app_module.normalize_ar(e["ask"][0])))
    variants = study.get("answers") or [study["answer"]]
    assert len(variants) > 3
    # الدوران بيطلع نسخ مختلفة الطول، والزرار لازم يظهر مع كلها مش مع الطويلة بس
    for variant in variants:
        assert app_module.answer_needs_pdf(study["ask"][0], variant) is True, len(variant)


# ===== الصوت والصورة =====
class FakeVoice:
    """تسجيل صوتي وهمي بنفس شكل الملف اللي بيوصل من صندوق الكتابة."""

    def __init__(self, data=b"RIFF0000WAVEfmt 0000data0000", mime="audio/wav"):
        self._data = data
        self.name = "voice.wav"
        self.type = mime

    def getvalue(self):
        return self._data


class FakeHTTP:
    """رد HTTP بسيط بنقرا منه البايتات زي urllib."""

    def __init__(self, body):
        self.body = body

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


@contextmanager
def secrets_with(key="test-key"):
    """أسرار التطبيق في اختبار بينادي الدوال مباشرة (من غير AppTest)."""
    import app as app_module
    with patch.object(app_module.st, "secrets", {"GEMINI_API_KEY": key}):
        yield


def groq_ok(text):
    return FakeHTTP(json.dumps({"text": text}).encode("utf-8"))


def test_voice_note_is_transcribed_by_groq_so_gemini_never_pays_for_audio():
    import app as app_module

    sent = {}

    def fake_urlopen(request, timeout=None):
        sent["url"] = request.full_url
        sent["body"] = request.data
        sent["auth"] = request.headers.get("Authorization")
        return groq_ok("إزاي أفرق بين الخلية النباتية والخلية الحيوانية؟")

    with patch.object(app_module.urllib.request, "urlopen", fake_urlopen), \
            patch.object(app_module, "groq_key", return_value="groq-key"), \
            patch("google.genai.Client") as client:
        said = app_module.transcribe_voice(FakeVoice())

    assert said == "إزاي أفرق بين الخلية النباتية والخلية الحيوانية؟"
    assert sent["url"] == app_module.GROQ_WHISPER_URL
    assert sent["auth"] == "Bearer groq-key"
    assert app_module.GROQ_WHISPER_MODEL.encode() in sent["body"]
    assert b'name="language"' in sent["body"] and b"ar" in sent["body"]
    assert b"RIFF0000WAVE" in sent["body"]          # الصوت نفسه اتبعت
    client.assert_not_called()                      # جوجل مدفعش حاجة في الصوت


def test_groq_quota_falls_back_to_gemini_transcription():
    import app as app_module

    def failing_urlopen(request, timeout=None):
        raise urllib.error.HTTPError(request.full_url, 429, "rate limited", {}, None)

    api, mock = fake_api("إزاي أفرق بين الخلية النباتية والخلية الحيوانية؟")
    with patch.object(app_module.urllib.request, "urlopen", failing_urlopen), \
            patch.object(app_module, "groq_key", return_value="groq-key"), \
            patch.object(app_module, "GROQ_WHISPER_RETRIES", 0), \
            secrets_with(), mock:
        said = app_module.transcribe_voice(FakeVoice())

    assert said == "إزاي أفرق بين الخلية النباتية والخلية الحيوانية؟"
    # الصوت اتبعت لجوجل كجزء صوتي، مش نص
    parts = api.calls[0]["contents"][0].parts
    assert any(getattr(part, "inline_data", None) for part in parts)


def test_voice_note_without_speech_asks_the_student_to_record_again():
    import app as app_module

    api, mock = fake_api("فاضي")
    with patch.object(app_module.urllib.request, "urlopen",
                      lambda request, timeout=None: groq_ok("")), \
            patch.object(app_module, "groq_key", return_value="groq-key"), \
            secrets_with(), mock:
        with pytest.raises(app_module.FileProblem) as problem:
            app_module.transcribe_voice(FakeVoice())

    assert str(problem.value) == app_module.MSG_VOICE_EMPTY


def test_when_both_transcribers_fail_the_student_is_told_to_type():
    import app as app_module

    app_module.VOICE_STATE["down_until"] = 0.0
    api, mock = fake_api(daily_quota())
    with patch.object(app_module, "groq_key", return_value=""), \
            secrets_with(), mock:
        with pytest.raises(app_module.FileProblem) as problem:
            app_module.transcribe_voice(FakeVoice())

    assert str(problem.value) == app_module.MSG_VOICE_OFF
    # الريكورد بيتقفل شوية عشان الطالب اللي بعده ميعيدش نفس المحاولات
    assert app_module.voice_down_until() > 0
    app_module.VOICE_STATE["down_until"] = 0.0


def test_transcript_is_cleaned_from_the_model_prefix():
    import app as app_module

    assert app_module.clean_transcript("النص: سؤال الطالب") == "سؤال الطالب"
    assert app_module.clean_transcript('  "سؤال الطالب"  ') == "سؤال الطالب"
    assert app_module.clean_transcript("سؤال\n الطالب") == "سؤال الطالب"


def test_phone_photo_is_shrunk_before_it_reaches_the_model():
    import app as app_module
    from PIL import Image

    source = io.BytesIO()
    Image.new("RGB", (2400, 1800), (250, 250, 250)).save(source, format="PNG")
    big = source.getvalue()

    shrunk, mime = app_module.shrink_image(big, "png")

    assert mime == "image/jpeg"
    assert len(shrunk) < len(big)
    with Image.open(io.BytesIO(shrunk)) as image:
        assert max(image.size) == app_module.MAX_IMAGE_SIDE
        assert image.format == "JPEG"


def test_image_inside_the_limit_is_not_blown_up():
    import app as app_module
    from PIL import Image

    source = io.BytesIO()
    Image.new("RGB", (400, 300), (255, 255, 255)).save(source, format="JPEG", quality=95)
    small = source.getvalue()

    kept, mime = app_module.shrink_image(small, "jpg")

    with Image.open(io.BytesIO(kept)) as image:
        assert max(image.size) == 400


def test_voice_question_shows_a_voice_mark_and_never_the_transcript():
    at = app_at()
    at.session_state["messages"] = [
        {"role": "user", "content": "إزاي أفرق بين الخلية النباتية والخلية الحيوانية؟",
         "voice": True},
        {"role": "assistant", "content": "الخلية النباتية فيها جدار خلوي وبلاستيدات."},
    ]
    at.run()
    check_no_error(at)
    shown = " ".join(item.value for item in at.markdown)
    assert "🎙️ رسالة صوتية" in shown
    # نص اللي اتقال مبيتعرضش على الشاشة خالص
    assert "إزاي أفرق بين الخلية النباتية والخلية الحيوانية؟" not in shown


def test_voice_mark_does_not_change_the_question_the_cache_sees():
    import app as app_module

    st.cache_data.clear()
    st.cache_resource.clear()
    plain = {"role": "user", "content": "إزاي أفرق بين الخلية والخلية؟"}
    voice = dict(plain, voice=True)
    assert app_module.history_text(plain) == app_module.history_text(voice)
    app_module.cache_put("إزاي أفرق بين الخلية والخلية؟", (), {
        "content": "رد محفوظ", "sources": (), "without_search": False,
        "generated_at": datetime.now(),
    })
    hit = app_module.cache_get("إزاي أفرق بين الخلية والخلية؟", ())
    assert hit and hit["answer"] == "رد محفوظ"


def test_conversational_question_is_answered_from_the_bank_without_the_model():
    # fake_api بمن غير أي رد: لو الموديل اتنادى، الاختبار بيقع
    api, mock = fake_api()
    with mock:
        at = start("عامل إيه")
    check_no_error(at)
    assert api.call_count == 0
    shown = " ".join(item.value for item in at.markdown)
    assert "أنا تمام، وإنت عامل إيه؟" in shown


def test_the_owner_question_is_answered_from_the_bank_without_the_model():
    api, mock = fake_api()
    with mock:
        at = start("مين عاملك")
    check_no_error(at)
    assert api.call_count == 0
    shown = " ".join(item.value for item in at.markdown)
    assert "إياد عثمان سيد" in shown


def test_the_file_chip_is_drawn_once_in_his_bubble():
    at = app_at()
    at.session_state["messages"] = [
        {"role": "user", "content": "حل المسألة اللي في الصورة", "files": ("textbook.png",)},
        {"role": "assistant", "content": "حل السؤال التاني كذا.", "files": ("textbook.png",),
         "question": "حل المسألة اللي في الصورة"},
    ]
    at.run()
    check_no_error(at)
    chips = [m.value for m in at.markdown if "bubble-file" in m.value and "📎" in m.value]
    assert len(chips) == 1


def test_a_follow_up_that_is_in_the_bank_goes_to_the_model_mid_chat():
    # «مش فاهم» ليها إجابة جاهزة في البنك، بس بعد ما المحادثة بدأت لازم تروح
    # للموديل وهو شايف اللي قبلها، وإلا الكلام بيرجع لأول نقطة كل مرة.
    api, mock = fake_api("نبدأ بأول باب في الفيزيا.", "أوضحلك الجزء اللي مش واضح.")
    with mock, fast_sleep(), fake_web():
        at = start("عايز أذاكر فيزيا")
        at = at.chat_input[0].set_value("مش فاهم").run()

    check_no_error(at)
    assert api.call_count == 2
    assert "أوضحلك" in " ".join(m.value for m in at.markdown)


def test_the_bank_still_answers_a_greeting_after_the_chat_started():
    api, mock = fake_api("نبدأ بأول باب في الفيزيا.")
    with mock, fast_sleep(), fake_web():
        at = start("عايز أذاكر فيزيا")
        at = at.chat_input[0].set_value("شكراً").run()

    check_no_error(at)
    assert api.call_count == 1
    assert "العفو" in " ".join(m.value for m in at.markdown)


# ===== سطر من غير منصب على صفحة مجلس الوزراء =====
CABINET_ROW_WITHOUT_POSITION = (
    '<h6>السيد/ ضياء يوسف رشوان احمد</h6><a href="/Hierarchy/Profile/50"></a>'
    '<h6>السيد الدكتور/ محمد عبد اللطيف</h6>'
    '<a href="/Hierarchy/Profile/23"><p>وزير التربية والتعليم</p></a>'
)


def test_a_row_with_a_name_and_no_position_is_kept():
    app_module = officials_module()
    rows = app_module.parse_cabinet(CABINET_ROW_WITHOUT_POSITION)
    assert [row["name"] for row in rows] == ["ضياء يوسف رشوان احمد", "محمد عبد اللطيف"]
    assert rows[0]["position"] == ""


def test_a_position_missing_from_the_page_comes_from_the_file():
    app_module = officials_module()
    st.cache_resource.clear()

    def fake_get(*args, **kwargs):
        return 200, CABINET_ROW_WITHOUT_POSITION.encode("utf-8"), "utf-8"

    with patch.object(app_module, "http_get", side_effect=fake_get):
        rows = app_module.cabinet_officials()
    positions = {row["position"]: row["name"] for row in rows}
    assert positions["وزير الدولة للإعلام"] == "ضياء يوسف رشوان احمد"
    assert positions["وزير التربية والتعليم"] == "محمد عبد اللطيف"
    assert "رئيس مجلس الوزراء" in positions
    assert all(row["position"] for row in rows)


def test_the_captured_page_keeps_the_three_awkward_ministers():
    app_module = officials_module()
    import os as _os
    fixture = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)),
                            "cabinet_hierarchy_20270101.html")
    html_text = open(fixture, encoding="utf-8").read()
    rows = app_module.parse_cabinet(html_text)
    assert len(rows) >= 25
    positions = {row["position"]: row["name"] for row in rows}
    assert positions["وزير الأوقاف"] == "أسامة السيد محمود الأزهري"
    assert positions["وزير العمل"] == "حسن رداد إبراهيم السيد"
    assert positions["وزير الدولة للإعلام"] == "ضياء يوسف رشوان احمد"


# ===== ملف صوتي مرفوع بيمشي طريق الريكورد =====
def test_audio_uploads_are_accepted_and_routed_to_transcription():
    import os as _os
    import app as app_module
    source = open(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "app.py"),
                  encoding="utf-8").read()
    for ext in ("m4a", "mp3", "wav", "ogg"):
        assert ext in app_module.VOICE_EXTS
    # الصندوق لازم يقبلهم، وإلا ستريمليت بيرد برسالة إنجليزي قبل ما التطبيق يشوف الملف
    assert "file_type=list(FILE_EXTS) + list(VOICE_EXTS)" in source
    # والملف الصوتي بيتحول لـvoice قبل ما يوصل لمسار المستندات
    assert "voice = audio_uploads[0]" in source
    assert "uploaded = [item for item in uploaded if item not in audio_uploads]" in source


def test_an_audio_file_is_not_treated_as_a_document():
    import app as app_module
    for ext in app_module.VOICE_EXTS:
        assert ext not in app_module.FILE_EXTS


def test_voice_cooldown_is_short_enough_for_a_live_demo():
    import app as app_module
    assert app_module.VOICE_COOLDOWN_SECONDS <= 180


# ===== مدخل بنك من غير مادة وإجابة عن مادة تانية =====
CHEM_ANSWER = "مذاكرة الكيمياء محتاجة فهم وحفظ مع بعض: المعادلات والجدول الدوري"


def test_a_physics_question_does_not_take_a_chemistry_bank_answer():
    import app as app_module
    assert app_module.bank_answer_fits_question("إزاي أحفظ معادلات الفيزيا؟", CHEM_ANSWER) is False


def test_the_same_bank_answer_still_serves_a_chemistry_question():
    import app as app_module
    assert app_module.bank_answer_fits_question("إزاي أحفظ المعادلات في الكيميا؟", CHEM_ANSWER) is True


def test_a_subject_free_question_keeps_the_bank_answer():
    import app as app_module
    assert app_module.bank_answer_fits_question("إزاي أحفظ المعادلات؟", CHEM_ANSWER) is True


def test_subjects_in_finds_the_subject_he_named():
    import app as app_module
    assert app_module.subjects_in("إزاي أحفظ معادلات الفيزيا؟") == {"فيزيا"}
    assert app_module.subjects_in("اللغة العربية صعبة") == {"عربي"}


# ===== دقة كشف المادة =====
def test_an_adjective_is_not_a_subject():
    import app as app_module
    assert app_module.subjects_in("القاهرة هي عاصمة مصر وأكبر مدينة عربية من حيث السكان.",
                                  head_only=True) == set()


def test_a_subject_inside_an_example_does_not_count():
    import app as app_module
    plan = "جرّب الطريقة دي لمذاكرة هادئة: بدل «هاذاكر رياضة» قول «هحل ١٠ مسائل»."
    assert app_module.subjects_in(plan, head_only=True) == set()
    assert app_module.bank_answer_fits_question("إزاي أذاكر الفيزيا؟", plan) is True


def test_the_definite_article_does_not_hide_the_subject():
    import app as app_module
    assert app_module.subjects_in("الرياضة صعبة") == {"رياضة"}
    assert app_module.subjects_in("إيه هو الجبر") == {"رياضة"}


def test_the_chemistry_equations_key_no_longer_claims_any_subject():
    import app as app_module
    data = json.load(open("answer_bank.json", encoding="utf-8"))
    for entry in data["entries"]:
        if "إزاي أحفظ المعادلات" in (entry.get("ask") or []):
            raise AssertionError("المفتاح العام لسه موجود في البنك")

# ===== النصوص اللي الطالب بيشوفها على أسوأ يوم =====
# الرسايل الثابتة دي مبتعدّيش على reply_guard خالص: بتتطبع زي ما هي في app.py
# (bank_rescue ثم st.markdown). فحرف لاتيني غلط جوّاها بيفضل ظاهر للطالب،
# ومحدش بيمسكه. الاختبار ده بيمسكه وقت البناء بدل ما يتلقط بالعين.
LATIN_ALLOWED = {
    "PDF", "JPG", "PNG", "DOCX", "TXT", "HEIC", "Word", "doc",
    "Formats", "Most", "Compatible",
}


def _module_string_constants(path, names):
    import ast
    tree = ast.parse(io.open(path, encoding="utf-8").read())
    found = {}
    for node in tree.body:
        if not (isinstance(node, ast.Assign) and len(node.targets) == 1):
            continue
        target = node.targets[0]
        if not isinstance(target, ast.Name) or target.id not in names:
            continue
        try:
            value = ast.literal_eval(node.value)
        except Exception:
            continue
        if isinstance(value, str):
            found[target.id] = value
    return found


def test_the_fixed_student_facing_messages_have_no_latin_letters():
    import ast
    tree = ast.parse(io.open(APP, encoding="utf-8").read())
    names = {"CHAT_NOTE"}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name) and target.id.startswith("MSG_"):
                names.add(target.id)
    constants = _module_string_constants(APP, names)
    guard_constants = _module_string_constants("reply_guard.py", {"MSG_STREAM_BROKEN"})
    constants.update(guard_constants)
    assert len(constants) >= 18, sorted(constants)
    bad = {}
    for name, value in constants.items():
        stray = [run for run in re.findall(r"[A-Za-z]+", value) if run not in LATIN_ALLOWED]
        if stray:
            bad[name] = stray
    assert not bad, bad
