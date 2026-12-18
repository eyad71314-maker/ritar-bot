"""اختبارات AppTest بعميل Gemini وهمي، من غير أي طلب حقيقي للـ API.

طريقة التشغيل: python -m pytest test_app.py -v
"""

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


def fake_api(*results):
    """كل محاولة بترجع النص أو الاستثناء اللي الاختبار محدده."""
    client = MagicMock()
    client.models.generate_content.side_effect = [
        types.GenerateContentResponse(
            candidates=[types.Candidate(content=types.Content(
                role="model", parts=[types.Part.from_text(text=result)]
            ))]
        ) if isinstance(result, str) else result
        for result in results
    ]
    return client.models.generate_content, patch("google.genai.Client", return_value=client)


def start(question):
    st.cache_data.clear()
    at = AppTest.from_file(APP, default_timeout=10)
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


def test_normal_answer_uses_search_and_keeps_sources():
    response = types.GenerateContentResponse(candidates=[types.Candidate(
        content=types.Content(role="model", parts=[types.Part.from_text(text="رد من البحث")]),
        grounding_metadata=types.GroundingMetadata(grounding_chunks=[types.GroundingChunk(
            web=types.GroundingChunkWeb(title="مصدر تجريبي", uri="https://example.com/")
        )]),
    )])
    api, mock = fake_api(response)
    with mock:
        at = start("إيه أخبار التكنولوجيا النهارده؟")

    check_no_error(at)
    assert api.call_count == 1
    assert api.call_args.kwargs["config"].tools[0].google_search is not None
    assert at.chat_message[1].markdown[1].value == "رد من البحث"
    assert at.expander[0].label == "🌐 المصادر من بحث Google"
    assert "https://example.com/" in at.expander[0].markdown[0].value
    assert not at.caption
    assert not dates_below_bubbles(at)
    instruction = api.call_args.kwargs["config"].system_instruction
    assert "إياد عثمان سيد" in instruction
    assert "مين المطوّر" in instruction
    assert "بطريقة دافئة ومبتكرة" in instruction


def test_429_retries_the_same_question_without_search():
    rate_limit = errors.ClientError(429, {"error": {"code": 429, "message": "too many requests"}})
    question = "مين انت؟"
    answer = "أهلاً! أنا رفاعي."
    api, mock = fake_api(rate_limit, answer)
    with mock:
        at = start(question)

    check_no_error(at)
    assert api.call_count == 2
    search, no_search = [call.kwargs for call in api.call_args_list]
    assert search["contents"] == no_search["contents"]
    assert no_search["contents"][-1].parts[0].text == question
    assert search["config"].tools[0].google_search is not None
    assert not no_search["config"].tools
    assert at.chat_message[1].markdown[1].value == answer
    assert [note.value for note in at.chat_message[1].caption] == [NO_SEARCH]
    assert not at.expander


@pytest.mark.parametrize("second_result", [RuntimeError("Connection reset"), "", NEEDS_LIVE_INFO])
def test_if_neither_attempt_can_answer_use_the_polite_message(second_result):
    api, mock = fake_api(RuntimeError("RESOURCE_EXHAUSTED"), second_result)
    with mock:
        at = start("سعر الذهب النهارده كام؟")

    check_no_error(at)
    assert api.call_count == 2
    assert at.chat_message[1].markdown[1].value == UNAVAILABLE
    assert not at.caption
    assert not dates_below_bubbles(at)


@pytest.mark.parametrize("error", ["Connection reset by peer", "401 API key not valid"])
def test_other_errors_use_the_same_polite_message_without_retrying(error):
    api, mock = fake_api(RuntimeError(error))
    with mock:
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
    with mock:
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
    api, mock = fake_api(RuntimeError("429"), RuntimeError("429"), "رد جديد من البحث")
    with mock:
        at = start(question)
        assert at.chat_message[1].markdown[1].value == UNAVAILABLE
        at = repeat(at, question)

    check_no_error(at)
    assert api.call_count == 3
    assert at.chat_message[1].markdown[1].value == "رد جديد من البحث"
    assert not at.caption


def test_cache_works_next_day_then_expires_after_two_days():
    question = "إيه أخبار التكنولوجيا النهارده؟"
    api, mock = fake_api("الرد الأول", "رد جديد بعد انتهاء الكاش")
    with mock, patch.object(cache_utils, "TTLCACHE_TIMER", return_value=0) as timer:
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
    with mock:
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
    with patch("google.genai.Client") as client:
        at = AppTest.from_file(APP).run().chat_input[0].set_value("مين انت؟").run()
    check_no_error(at)
    client.assert_not_called()
    assert at.chat_message[1].markdown[1].value == UNAVAILABLE
