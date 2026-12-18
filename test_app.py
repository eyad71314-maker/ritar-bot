"""
اختبارات بسيطة للتطبيق — من غير أي اتصال حقيقي بالـ API.

بنستخدم AppTest من Streamlit (بيشغّل app.py زي ما المستخدم بيشغّله)
وبنستبدل عميل Gemini بعميل وهمي (mock) عشان نتأكد إن:
1. لما الطلبات تخلص (429): رسالة هادية واحدة في فقاعة المحادثة، مش خطأ أحمر.
2. أي مشكلة تانية: رسالة قصيرة هادية برضه.
3. الردود العادية لسه شغالة.

طريقة التشغيل:
    pip install streamlit google-genai pytest
    python -m pytest test_app.py -v
"""

from unittest.mock import MagicMock, patch

import streamlit as st
from streamlit.testing.v1 import AppTest

APP = "app.py"

# الرسالة اللي لازم تظهر بالحرف لما الطلبات تخلص
QUOTA = "معلش، إياد قافل البحث دلوقتي. أول ما يشتغل جرّب تاني."
FALLBACK = "معلش، مش قادر أجاوب دلوقتي. جرّب تاني بعد شوية."


def all_text(at):
    """بنلم كل الكلام اللي ظهر على الصفحة عشان ندوّر فيه."""
    return " ".join(m.value for m in at.markdown)


def fake_api(text="أهلاً! أنا رفاعي، اسأل براحتك.", error=None):
    """عميل وهمي بدل Gemini: بيرجّع رد ثابت أو بيرمي الخطأ اللي إحنا عايزينه."""
    client = MagicMock()
    if error is not None:
        client.models.generate_content.side_effect = error
    else:
        response = MagicMock()
        response.text = text
        response.candidates = []
        client.models.generate_content.return_value = response
    return client


def start(client, question):
    """بنشغّل التطبيق بالعميل الوهمي وبنسأل سؤال واحد."""
    st.cache_data.clear()  # نفضّي الكاش عشان الاختبارات متأثرش على بعض
    at = AppTest.from_file(APP, default_timeout=60)
    at.secrets["GEMINI_API_KEY"] = "test-key"
    at.run()
    at.chat_input[0].set_value(question).run()
    return at


def test_quota_error_shows_the_calm_message():
    """الطلبات خلصت (429): الرسالة المتفق عليها بالحرف، من غير أي تفاصيل تقنية."""
    client = fake_api(error=RuntimeError("429 RESOURCE_EXHAUSTED: quota exceeded"))
    with patch("google.genai.Client", return_value=client):
        at = start(client, "إيه أهم أخبار التكنولوجيا النهاردة؟")

    assert not at.exception
    text = all_text(at)
    assert QUOTA in text
    assert "RESOURCE_EXHAUSTED" not in text  # مفيش استثناء خام
    assert "429" not in text
    assert len(at.error) == 0  # مفيش خطأ أحمر
    assert len(at.warning) == 0


def test_quota_message_is_in_the_chat_bubble():
    """الرسالة بتظهر كرد عادي في المحادثة (اتسجلت كرسالة مساعد)."""
    client = fake_api(error=RuntimeError("RESOURCE_EXHAUSTED"))
    with patch("google.genai.Client", return_value=client):
        at = start(client, "سؤال بعد ما خلص الحد")

    roles = [m["role"] for m in at.session_state["messages"]]
    assert roles == ["user", "assistant"]
    assert at.session_state["messages"][1]["content"] == QUOTA


def test_other_api_error_shows_short_polite_line():
    """خطأ شبكة أو مفتاح: رسالة قصيرة هادية برضه، مش استثناء."""
    client = fake_api(error=RuntimeError("Connection reset by peer"))
    with patch("google.genai.Client", return_value=client):
        at = start(client, "سؤال بيطلع خطأ في الشبكة")

    assert not at.exception
    text = all_text(at)
    assert FALLBACK in text
    assert "Connection reset" not in text
    assert len(at.error) == 0
    assert len(at.warning) == 0


def test_auth_error_does_not_mention_quota():
    """خطأ مفتاح مش حد استخدام: منعرضش رسالة الطلبات."""
    client = fake_api(error=RuntimeError("401 API key not valid"))
    with patch("google.genai.Client", return_value=client):
        at = start(client, "سؤال بمفتاح غلط")

    assert not at.exception
    text = all_text(at)
    assert FALLBACK in text
    assert QUOTA not in text


def test_normal_answer_still_works():
    """الرد العادي لسه بيشتغل وبيتعرض في المحادثة."""
    client = fake_api(text="أهلاً إياد! أنا رفاعي، تحت أمرك.")
    with patch("google.genai.Client", return_value=client):
        at = start(client, "مين انت؟")

    assert not at.exception
    assert client.models.generate_content.call_count == 1
    assert "أنا رفاعي، تحت أمرك" in all_text(at)
    assert len(at.error) == 0
