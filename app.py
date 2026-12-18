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

# 3. التحقق من وجود مفتاح API في Secrets
if "GEMINI_API_KEY" not in st.secrets:
    st.error("⚠️ مفتاح `GEMINI_API_KEY` غير موجود في Secrets! أضفه من إعدادات التطبيق في Streamlit Cloud.")
    st.stop()

client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])

# 4. إعدادات شخصية رفاعي والبحث في جوجل
SYSTEM_INSTRUCTION = """
أنت مساعد ذكي حصري ومتطور اسمك "رفاعي"، وقد أنشأك المالك "إياد عثمان سيد".
- تحدث بأسلوب ودود، ذكي، ومباشر باللهجة المصرية أو العربية الفصحى البسيطة حسب أسلوب المستخدم.
- إذا سألك أحد عن اسمك قل إنك "رفاعي"، وإذا سألك عن مالكك أو منشئك فاذكر بكل احترام وود أنه "إياد عثمان سيد".
- لديك إمكانية الوصول المباشر إلى بحث Google للتحقق من الأخبار، الأسعار، والمعلومات الحديثة بدقة.
- نظّم إجاباتك بنقاط واضحة وعناوين مرتبة عند الحاجة.
"""


# رسايل رفاعي لما يتعذر يجاوب
# بتظهر كرد عادي في المحادثة، مش كخطأ أحمر، ومش بنوري أي تفاصيل تقنية.
MSG_QUOTA = "معلش، إياد قافل البحث دلوقتي. أول ما يشتغل جرّب تاني."
MSG_FALLBACK = "معلش، مش قادر أجاوب دلوقتي. جرّب تاني بعد شوية."


def polite_error_text(error):
    """بتحوّل أي خطأ تقني لرسالة هادية عشان المستخدم ميشوفش كود أو تفاصيل."""
    text = str(error)
    if "429" in text or "RESOURCE_EXHAUSTED" in text:
        return MSG_QUOTA  # الطلبات خلصت
    return MSG_FALLBACK  # أي مشكلة تانية (الشبكة، المفتاح، السيرفر)


# 5. الرد على السؤال — الكاش بيوفر من حد الاستخدام
# الفكرة: لو نفس السؤال اتكرر بنفس المحادثة، الرد بييجي من الذاكرة
# من غير أي طلب جديد للـ API، فمش بنصرف من الـ 500 طلب اليومية.
# ttl = مدة حفظ الرد بالثواني (60*60 = ساعة). كبّرها لو عايز توفير أكتر،
# وصغّرها لو عايز الردود تبقى أحدث (مهم في الأخبار والأسعار).
@st.cache_data(show_spinner=False, ttl=60 * 60, max_entries=300)
def ask_rifai(question, history):
    """بترجع (الرد، المصادر) — وبتتنادى مرة واحدة بس لكل سؤال جديد."""
    contents = [
        types.Content(role=role, parts=[types.Part.from_text(text=text)])
        for role, text in history
    ]
    contents.append(
        types.Content(role="user", parts=[types.Part.from_text(text=question)])
    )

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            tools=[{"google_search": {}}],  # تفعيل بحث جوجل الحي
            temperature=0.7,
        )
    )

    answer = response.text or "لم أتمكن من صياغة رد، حاول مرة أخرى."

    # استخراج روابط المصادر إن وجدت
    sources = []
    if response.candidates and response.candidates[0].grounding_metadata:
        chunks = response.candidates[0].grounding_metadata.grounding_chunks or []
        seen_urls = set()
        for chunk in chunks:
            if chunk.web and chunk.web.uri and chunk.web.uri not in seen_urls:
                seen_urls.add(chunk.web.uri)
                sources.append((chunk.web.title or "مصدر من الويب", chunk.web.uri))

    return answer, tuple(sources)


# 6. الهيدر العلوي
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

# 7. تهيئة سجل المحادثة
if "messages" not in st.session_state:
    st.session_state.messages = []


# 8. دالة عرض رسالة واحدة
def show_message(msg):
    avatar = "🧑‍💻" if msg["role"] == "user" else "✨"
    with st.chat_message(msg["role"], avatar=avatar):
        # علامة مخفية بنستخدمها في الـ CSS عشان نفرّق شكل رسالتك عن رد رفاعي
        st.markdown(f'<div class="msg-{msg["role"]}"></div>', unsafe_allow_html=True)
        st.markdown(msg["content"])
        if msg.get("sources"):
            with st.expander("🌐 المصادر من بحث Google"):
                for title, uri in msg["sources"]:
                    st.markdown(f"- [{title}]({uri})")


# 9. شريط الاقتراحات + زر المسح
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

# 10. عرض الرسائل السابقة
for msg in st.session_state.messages:
    show_message(msg)

# 11. استقبال رسالة المستخدم (من الشات أو من الأزرار)
user_input = st.chat_input("اكتب رسالتك لرفاعي هنا...") or selected_prompt

if user_input:
    # نسجّل المحادثة القديمة الأول (من غير السؤال الجديد) عشان الكاش يشتغل صح
    history = tuple(
        ("user" if m["role"] == "user" else "model", m["content"])
        for m in st.session_state.messages
    )

    # نضيف رسالة المستخدم ونعرضها
    st.session_state.messages.append({"role": "user", "content": user_input})
    show_message({"role": "user", "content": user_input})

    # نجيب الرد (من الكاش لو السؤال مكرر) ونعرضه
    try:
        with st.spinner("رفاعي يبحث ويفكر..."):
            full_response, sources_list = ask_rifai(user_input, history)
    except Exception as e:
        # أي مشكلة في الـ API (حد الاستخدام، الشبكة، المفتاح) بتتحول لرد هادي
        # بدل ما نعرض الاستثناء الخام للمستخدم
        full_response, sources_list = polite_error_text(e), ()

    reply = {
        "role": "assistant",
        "content": full_response,
        "sources": list(sources_list)
    }
    show_message(reply)
    st.session_state.messages.append(reply)
