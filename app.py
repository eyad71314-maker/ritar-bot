import re
from datetime import datetime
from uuid import uuid4
from zoneinfo import ZoneInfo

import streamlit as st
from google import genai
from google.genai import types

# 1. إعدادات الصفحة
st.set_page_config(
    page_title="رفاعي | المساعد الذكي",
    page_icon="✨",
    layout="centered",
    initial_sidebar_state="collapsed"
)

# 2. التصميم: عربي RTL، ألوان هادية، وحركة ناعمة
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700;800&display=swap');

/* ===== الأساس: الخط، الاتجاه، والخلفية ===== */
html, body {
    direction: rtl;
    text-align: right;
    font-family: 'Cairo', sans-serif;
    background: #070a11;
}
.stApp {
    background:
        radial-gradient(900px 480px at 88% -8%, rgba(56, 189, 248, 0.18), transparent 62%),
        radial-gradient(760px 440px at 8% 2%, rgba(168, 85, 247, 0.16), transparent 58%),
        linear-gradient(180deg, #0b1120 0%, #0a0e18 58%, #070a11 100%);
    color: #e6edf3;
}

/* نحصر الكلام في عمود مريح للقراءة بدل ما يتفرد على الشاشة */
.block-container, [data-testid="stMainBlockContainer"] {
    max-width: 860px;
    padding-top: 1.8rem;
    padding-bottom: 7rem;
}

/* نشيل الشريط العلوي الملون وزحمة أدوات ستريمليت */
[data-testid="stDecoration"], [data-testid="stToolbar"], footer { display: none !important; }
header[data-testid="stHeader"] { background: transparent; }

/* ألوان النصوص واللينكات + خط القاهرة في كل الكلام */
[data-testid="stMarkdownContainer"] {
    color: #e6edf3;
    line-height: 1.85;
    font-family: 'Cairo', sans-serif;
}
[data-testid="stMarkdownContainer"] *:not(code):not(pre) { font-family: inherit; }
/* ستريمليت بتحط العناوين والقوايم شمال، وعلى الموبايل في النص —
   نرجّعها يمين للعربي، و !important عشان نغلب ستايل ستريمليت الداخلي */
[data-testid="stMarkdownContainer"] p,
[data-testid="stMarkdownContainer"] li,
[data-testid="stMarkdownContainer"] ul,
[data-testid="stMarkdownContainer"] ol,
[data-testid="stMarkdownContainer"] h1,
[data-testid="stMarkdownContainer"] h2,
[data-testid="stMarkdownContainer"] h3,
[data-testid="stMarkdownContainer"] h4,
[data-testid="stMarkdownContainer"] h5,
[data-testid="stMarkdownContainer"] h6 {
    text-align: right !important;
}
/* نشيل أيقونة اللينك اللي بتظهر جنب العناوين */
[data-testid="stHeaderActionElements"] { display: none; }
[data-testid="stMarkdownContainer"] [data-testid="stHeadingWithActionElements"] {
    display: block;
    text-align: right !important;
}
[data-testid="stMarkdownContainer"] a { color: #7dd3fc; text-decoration: none; }
[data-testid="stMarkdownContainer"] a:hover { text-decoration: underline; }
::selection { background: rgba(56, 189, 248, 0.3); }

/* سكرول أنعم */
::-webkit-scrollbar { width: 10px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: rgba(148, 163, 184, 0.22); border-radius: 10px; }
::-webkit-scrollbar-thumb:hover { background: rgba(148, 163, 184, 0.4); }

/* ===== الهيدر ===== */
.hero-box {
    position: relative;
    overflow: hidden;
    background: linear-gradient(135deg, rgba(56, 189, 248, 0.12), rgba(168, 85, 247, 0.12));
    border: 1px solid rgba(255, 255, 255, 0.1);
    border-radius: 22px;
    padding: 22px 24px;
    margin-bottom: 12px;
    backdrop-filter: blur(14px);
    box-shadow: 0 18px 40px rgba(2, 6, 23, 0.45);
}
/* لمعة خفيفة في الكورنر */
.hero-box::after {
    content: "";
    position: absolute;
    top: -120px;
    left: -60px;
    width: 260px;
    height: 260px;
    background: radial-gradient(circle, rgba(56, 189, 248, 0.22), transparent 70%);
    pointer-events: none;
}
.hero-title {
    font-size: 1.9rem;
    font-weight: 800;
    margin: 0;
    background: linear-gradient(90deg, #7dd3fc, #c084fc);
    -webkit-background-clip: text;
    background-clip: text;
    -webkit-text-fill-color: transparent;
}
.hero-sub {
    font-size: 0.92rem;
    color: #9fb0c7;
    margin-top: 8px;
    line-height: 1.7;
}

/* ===== كارت التعريف ===== */
.owner-box {
    background: rgba(255, 255, 255, 0.035);
    border: 1px solid rgba(255, 255, 255, 0.07);
    border-right: 3px solid #38bdf8;
    border-radius: 16px;
    padding: 14px 18px;
    margin-bottom: 22px;
    font-size: 0.9rem;
    line-height: 1.8;
    color: #c3d0e0;
}
.owner-name { color: #7dd3fc; font-weight: 700; }

/* ===== عنوان الاقتراحات ===== */
.suggest-title {
    font-size: 0.88rem;
    color: #9fb0c7;
    margin: 4px 2px 10px;
}

/* ===== رسائل المحادثة ===== */
[data-testid="stChatMessage"] {
    width: fit-content;
    max-width: 88%;
    background: rgba(255, 255, 255, 0.035);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 20px;
    padding: 14px 18px;
    margin-bottom: 14px;
    backdrop-filter: blur(10px);
    animation: rise 0.35s ease both;
    transition: border-color 0.25s ease, background 0.25s ease;
}
[data-testid="stChatMessage"]:hover {
    border-color: rgba(56, 189, 248, 0.25);
}
/* رسالتك: على اليمين بلون أزرق خفيف */
[data-testid="stChatMessage"]:has(.msg-user) {
    margin-left: auto;
    margin-right: 0;
    background: linear-gradient(135deg, rgba(56, 189, 248, 0.16), rgba(56, 189, 248, 0.07));
    border-color: rgba(56, 189, 248, 0.3);
    border-bottom-left-radius: 8px;
}
/* رد رفاعي: على الشمال بلون رمادي هادي */
[data-testid="stChatMessage"]:has(.msg-assistant) {
    margin-right: auto;
    margin-left: 0;
    border-bottom-right-radius: 8px;
}
/* الأفاتار */
[data-testid="stChatMessageAvatarCustom"] {
    background: rgba(255, 255, 255, 0.06);
    border-radius: 12px;
}
/* عناوين أصغر جوّه الفقاعة عشان الشكل يبقى مرتب */
[data-testid="stChatMessage"] h1 { font-size: 1.25rem; margin: 0 0 8px; }
[data-testid="stChatMessage"] h2 { font-size: 1.15rem; margin: 0 0 8px; }
[data-testid="stChatMessage"] h3 { font-size: 1.05rem; margin: 0 0 8px; }
[data-testid="stChatMessage"] h4 { font-size: 0.98rem; margin: 0 0 6px; }
[data-testid="stChatMessage"] p { margin: 0 0 8px; }
[data-testid="stChatMessage"] p:last-child { margin-bottom: 0; }
[data-testid="stChatMessage"] ul, [data-testid="stChatMessage"] ol { margin: 0 0 8px; padding-right: 20px; }
[data-testid="stChatMessage"] [data-testid="stCaptionContainer"] { opacity: 1; }
[data-testid="stChatMessage"] [data-testid="stCaptionContainer"] p {
    color: #9fb0c7;
    font-family: 'Cairo', sans-serif;
    text-align: right;
}
[data-testid="stChatMessage"]:has([data-testid="stCaptionContainer"]) { padding-bottom: 16px; }
.cache-date {
    width: fit-content;
    max-width: 88%;
    margin: -0.5rem auto 0.65rem 0;
    padding-inline: 1.15rem;
    color: #9fb0c7;
    font-size: 0.78rem;
    text-align: right;
}

/* حركة ظهور ناعمة للرسالة */
@keyframes rise {
    from { opacity: 0; transform: translateY(8px); }
    to   { opacity: 1; transform: translateY(0); }
}

/* ===== المصادر ===== */
[data-testid="stExpander"] {
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 14px;
    background: rgba(255, 255, 255, 0.03);
    margin-top: 10px;
    overflow: hidden;
}
[data-testid="stExpander"] summary {
    font-size: 0.85rem;
    color: #9fb0c7;
    transition: color 0.2s ease;
}
[data-testid="stExpander"] summary:hover { color: #7dd3fc; }

/* ===== الأزرار (الاقتراحات + المسح) ===== */
.stButton button,
[data-testid="stBaseButton-secondary"] {
    width: 100%;
    border-radius: 14px;
    border: 1px solid rgba(56, 189, 248, 0.25);
    background: rgba(56, 189, 248, 0.07);
    color: #dbe7f3;
    font-family: 'Cairo', sans-serif;
    font-size: 0.85rem;
    font-weight: 600;
    padding: 10px 14px;
    transition: transform 0.2s ease, background 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease;
}
.stButton button:hover,
[data-testid="stBaseButton-secondary"]:hover {
    background: rgba(56, 189, 248, 0.18);
    border-color: rgba(56, 189, 248, 0.6);
    color: #ffffff;
    transform: translateY(-2px);
    box-shadow: 0 8px 20px rgba(56, 189, 248, 0.12);
}
.stButton button:active,
[data-testid="stBaseButton-secondary"]:active { transform: translateY(0); }
.stButton button:focus,
[data-testid="stBaseButton-secondary"]:focus { box-shadow: 0 0 0 3px rgba(56, 189, 248, 0.18); }

/* ===== صندوق الكتابة ===== */
/* الشريط السفلي وصندوق الإدخال جايين فاتحين من ستريمليت — نغيّرهم للغامق */
[data-testid="stBottom"] > div,
[data-testid="stChatInput"] > div {
    background: transparent;
}
[data-testid="stChatInput"] {
    background: rgba(255, 255, 255, 0.05);
    border: 1px solid rgba(255, 255, 255, 0.12);
    border-radius: 20px;
    transition: border-color 0.25s ease, box-shadow 0.25s ease, background 0.25s ease;
}
[data-testid="stChatInput"]:focus-within {
    border-color: rgba(56, 189, 248, 0.6);
    background: rgba(255, 255, 255, 0.07);
    box-shadow: 0 0 0 3px rgba(56, 189, 248, 0.12);
}
[data-testid="stChatInput"] textarea {
    direction: rtl;
    text-align: right;
    font-family: 'Cairo', sans-serif;
    color: #e6edf3;
    font-size: 0.95rem;
}
[data-testid="stChatInput"] textarea::placeholder { color: #7b8aa3; }
/* زر الإرسال */
[data-testid="stChatInput"] button {
    border-radius: 12px;
    color: #7dd3fc;
    background: rgba(56, 189, 248, 0.12);
    transition: background 0.2s ease, transform 0.2s ease;
}
[data-testid="stChatInput"] button:hover {
    background: rgba(56, 189, 248, 0.25);
    transform: scale(1.05);
}
</style>
""", unsafe_allow_html=True)

# 3. إعدادات شخصية رفاعي والبحث في جوجل
SYSTEM_INSTRUCTION = """
أنت مساعد ذكي حصري ومتطور اسمك "رفاعي"، وقد أنشأك المالك "إياد عثمان سيد".
- تحدث بأسلوب ودود، ذكي، ومباشر باللهجة المصرية أو العربية الفصحى البسيطة حسب أسلوب المستخدم.
- لو حد سألك عن اسمك قل إنك "رفاعي". ولو سألك مين عملك أو مين المالك أو مين المطوّر، قل بوضوح إن "إياد عثمان سيد" هو اللي عملك وصاحب المشروع. جاوب بطريقة دافئة ومبتكرة تناسب الكلام، مش مجرد اسم أو جملة محفوظة، ومن غير اختراع تفاصيل عنه.
- لو المستخدم سأل عن تاريخ رد محفوظ أو طلب تتأكد منه، اذكر تاريخ الرد السابق لو موجود في سياق المحادثة. وضّح الفرق بين وقت كتابة الرد القديم وأي تحقق جديد، وما تخمّنش أي تاريخ.
- نظّم إجاباتك بنقاط واضحة وعناوين مرتبة عند الحاجة.
"""


# لو مفيش إجابة، نعرض رسالة هادية من غير تفاصيل عن سبب العطل.
MSG_UNAVAILABLE = "معلش، رفاعي مش قادر يجاوب دلوقتي. إياد هو اللي عمله وبيظبطه، جرّب تاني بعد شوية."
NEEDS_LIVE_INFO = "[[NEEDS_LIVE_INFO]]"
NOTE_NO_SEARCH = "الإجابة دي من غير بحث على النت."
MONTHS = (
    "يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
    "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر",
)
CAIRO = ZoneInfo("Africa/Cairo")


def is_quota_error(error):
    return (
        getattr(error, "code", None) == 429
        or getattr(error, "status", None) == "RESOURCE_EXHAUSTED"
        or bool(re.search(r"\b(429|RESOURCE_EXHAUSTED)\b", str(error)))
    )


def format_reply_time(generated_at, include_year=False):
    day = f"{generated_at.day} {MONTHS[generated_at.month - 1]}"
    if include_year:
        day += f" {generated_at.year}"
    hour = generated_at.hour % 12 or 12
    period = "صباحًا" if generated_at.hour < 12 else "مساءً"
    return f"{day}، {hour}:{generated_at.minute:02d} {period}"


def history_text(msg):
    # تاريخ الرد المحفوظ يروح للسياق عشان رفاعي يعرفه لو حد طلب التأكد.
    if msg.get("from_cache"):
        date = format_reply_time(msg["generated_at"], include_year=True)
        return f'{msg["content"]}\n\n[تاريخ الرد المحفوظ: {date} بتوقيت القاهرة]'
    return msg["content"]


def generate_reply(client, contents, use_search):
    if use_search:
        instruction = "استخدم بحث Google للتحقق من الأخبار والأسعار الحالية. لا تعتمد على ردود قديمة للحقائق المتغيرة."
        tools = [{"google_search": {}}]
    else:
        instruction = (
            "بحث الويب غير متاح. رد عادي على الأسئلة العامة من معرفتك. "
            "لا تخمّن أخبار أو أسعار حالية ولا تعرض معلومة قديمة على إنها جديدة. "
            f"لو الإجابة محتاجة تحقق مباشر ومش ممكن تجاوب من غيره، اكتب العلامة دي فقط: {NEEDS_LIVE_INFO}"
        )
        tools = None

    return client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION + "\n" + instruction,
            tools=tools,
            temperature=0.7,
        ),
    )


# 4. الكاش بيحفظ الردود الناجحة يومين لنفس السؤال ونفس سياق المحادثة.
# معرّف الطلب مش جزء من مفتاح الكاش، وبنرجعه عشان نعرف الرد جديد ولا محفوظ.
@st.cache_data(show_spinner=False, ttl=48 * 60 * 60, max_entries=300)
def ask_rifai(question, history, _request_id):
    client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
    contents = [
        types.Content(role=role, parts=[types.Part.from_text(text=text)])
        for role, text in history
    ]
    contents.append(
        types.Content(role="user", parts=[types.Part.from_text(text=question)])
    )

    used_search = True
    try:
        response = generate_reply(client, contents, use_search=True)
    except Exception as error:
        if not is_quota_error(error):
            raise
        # لو البحث وقف بسبب الحد، نحاول مرة واحدة من غيره.
        used_search = False
        response = generate_reply(client, contents, use_search=False)

    answer = (response.text or "").strip()
    if not answer or NEEDS_LIVE_INFO in answer:
        raise ValueError("No answer from Gemini")

    generated_at = datetime.now(CAIRO)

    # استخراج روابط المصادر من رد البحث لو موجودة
    sources = []
    if used_search and response.candidates and response.candidates[0].grounding_metadata:
        chunks = response.candidates[0].grounding_metadata.grounding_chunks or []
        seen_urls = set()
        for chunk in chunks:
            if chunk.web and chunk.web.uri and chunk.web.uri not in seen_urls:
                seen_urls.add(chunk.web.uri)
                sources.append((chunk.web.title or "مصدر من الويب", chunk.web.uri))

    return answer, tuple(sources), used_search, generated_at, _request_id


# 5. الهيدر العلوي
st.markdown("""
    <div class="hero-box">
        <div class="hero-title">✨ رفاعي</div>
        <div class="hero-sub">مساعدك الذكي المتصل مباشرة ببحث Google • اسأل في أي وقت</div>
    </div>
    """, unsafe_allow_html=True)

st.markdown("""
<div class="owner-box">
    أهلاً بك في مساحة <span class="owner-name">رفاعي</span>، مساعدك الذكي المصمم بروح مبتكرة ولمسة ودودة.<br>
    هذا المشروع مملوك ومطوّر بإشراف <span class="owner-name">إياد عثمان سيد</span> ليجمع بين سرعة البحث الذكي ومتعة الحوار اليومي.
</div>
""", unsafe_allow_html=True)

# 6. تهيئة سجل المحادثة
if "messages" not in st.session_state:
    st.session_state.messages = []


# 7. دالة عرض رسالة واحدة
def show_message(msg):
    avatar = "🧑‍💻" if msg["role"] == "user" else "✨"
    with st.chat_message(msg["role"], avatar=avatar):
        # علامة مخفية بنستخدمها في الـ CSS عشان نفرّق شكل رسالتك عن رد رفاعي
        st.markdown(f'<div class="msg-{msg["role"]}"></div>', unsafe_allow_html=True)
        st.markdown(msg["content"])
        if msg.get("without_search"):
            st.caption(NOTE_NO_SEARCH)
        if msg.get("sources"):
            with st.expander("🌐 المصادر من بحث Google"):
                for title, uri in msg["sources"]:
                    st.markdown(f"- [{title}]({uri})")
    if msg.get("from_cache"):
        date = format_reply_time(msg["generated_at"])
        st.markdown(
            f'<div class="cache-date" dir="rtl" title="وقت إنشاء الرد بتوقيت القاهرة">{date}</div>',
            unsafe_allow_html=True,
        )


# 8. شريط الاقتراحات + زر المسح
selected_prompt = None
col_title, col_clear = st.columns([5, 1], vertical_alignment="center")

with col_title:
    if len(st.session_state.messages) == 0:
        st.markdown('<div class="suggest-title">💡 جرب تسأل رفاعي عن:</div>', unsafe_allow_html=True)

with col_clear:
    if st.button("🗑️ مسح", help="بدء محادثة جديدة"):
        st.session_state.messages = []
        st.rerun()

if len(st.session_state.messages) == 0:
    c1, c2, c3 = st.columns(3)
    with c1:
        if st.button("📰 أهم أخبار التكنولوجيا النهاردة"):
            selected_prompt = "إيه أهم أخبار التكنولوجيا والذكاء الاصطناعي النهاردة؟"
    with c2:
        if st.button("💱 سعر الدولار والذهب الآن"):
            selected_prompt = "كام سعر الدولار والذهب في مصر النهاردة؟"
    with c3:
        if st.button("🚀 اقترح لي فكرة مشروع ذكي"):
            selected_prompt = "اقترح لي 3 أفكار مشاريع ذكية أقدر أبدأها أونلاين"

# 9. عرض الرسائل السابقة
for msg in st.session_state.messages:
    show_message(msg)

# 10. استقبال رسالة المستخدم (من الشات أو من الأزرار)
user_input = st.chat_input("اكتب رسالتك لرفاعي هنا...") or selected_prompt

if user_input:
    # نسجّل المحادثة القديمة الأول (من غير السؤال الجديد) عشان الكاش يشتغل صح
    history = tuple(
        ("user" if m["role"] == "user" else "model", history_text(m))
        for m in st.session_state.messages
    )

    # نضيف رسالة المستخدم ونعرضها
    st.session_state.messages.append({"role": "user", "content": user_input})
    show_message({"role": "user", "content": user_input})

    # نجيب الرد (من الكاش لو السؤال مكرر) ونعرضه
    reply = {"role": "assistant"}
    try:
        request_id = uuid4().hex
        with st.spinner("رفاعي يبحث ويفكر..."):
            answer, sources, used_search, generated_at, saved_id = ask_rifai(
                user_input, history, request_id
            )
        reply.update(
            content=answer,
            sources=sources,
            without_search=not used_search,
            generated_at=generated_at,
            from_cache=saved_id != request_id,
        )
    except Exception:
        # منعرضش تفاصيل الأخطاء التقنية في الشات.
        reply["content"] = MSG_UNAVAILABLE

    show_message(reply)
    st.session_state.messages.append(reply)
