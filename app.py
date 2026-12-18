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

# 2. تصميم حصري وعصري مع دعم كامل للعربية (RTL)
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700&display=swap');

html, body, [class*="css"] {
    font-family: 'Cairo', sans-serif;
    direction: rtl;
    text-align: right;
}

/* خلفية متدرجة أنيقة */
.stApp {
    background: radial-gradient(circle at top right, #1a1f35 0%, #0d1117 60%, #090c10 100%);
    color: #e6edf3;
}

/* الهيدر الرئيسي */
.hero-box {
    background: linear-gradient(135deg, rgba(56, 189, 248, 0.14), rgba(168, 85, 247, 0.14));
    border: 1px solid rgba(255, 255, 255, 0.12);
    border-radius: 20px;
    padding: 20px 24px;
    margin-bottom: 14px;
    backdrop-filter: blur(12px);
    box-shadow: 0 8px 32px rgba(0, 0, 0, 0.35);
}
.hero-title {
    font-size: 1.75rem;
    font-weight: 700;
    background: linear-gradient(90deg, #38bdf8, #c084fc);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    margin: 0;
}
.hero-sub {
    font-size: 0.92rem;
    color: #94a3b8;
    margin-top: 6px;
}

/* كارت تعريف المالك (سطرين) */
.owner-box {
    background: rgba(255, 255, 255, 0.04);
    border-right: 4px solid #38bdf8;
    border-top: 1px solid rgba(255, 255, 255, 0.07);
    border-bottom: 1px solid rgba(255, 255, 255, 0.07);
    border-left: 1px solid rgba(255, 255, 255, 0.07);
    border-radius: 14px;
    padding: 12px 18px;
    margin-bottom: 20px;
    font-size: 0.92rem;
    line-height: 1.65;
    color: #cbd5e1;
}
.owner-name {
    color: #38bdf8;
    font-weight: 700;
}

/* تنسيق رسائل الشات */
[data-testid="stChatMessage"] {
    background: rgba(255, 255, 255, 0.03);
    border: 1px solid rgba(255, 255, 255, 0.07);
    border-radius: 16px;
    padding: 14px 18px;
    margin-bottom: 12px;
    backdrop-filter: blur(8px);
}

/* أزرار الاقتراحات السريعة */
.stButton > button {
    width: 100%;
    border-radius: 12px;
    border: 1px solid rgba(56, 189, 248, 0.3);
    background: rgba(56, 189, 248, 0.08);
    color: #e2e8f0;
    font-family: 'Cairo', sans-serif;
    font-size: 0.85rem;
    padding: 8px 12px;
    transition: all 0.25s ease;
}
.stButton > button:hover {
    background: rgba(56, 189, 248, 0.22);
    border-color: #38bdf8;
    transform: translateY(-2px);
}

/* صندوق الإدخال */
[data-testid="stChatInput"] textarea {
    direction: rtl;
    text-align: right;
    font-family: 'Cairo', sans-serif;
}

/* إخفاء شريط Streamlit العلوي الزائد */
header[data-testid="stHeader"] {
    background: transparent;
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

# 5. الهيدر العلوي + مقدمة المالك اللطيفة (سطرين)
col_head, col_clear = st.columns([5, 1])
with col_head:
    st.markdown("""
    <div class="hero-box">
        <div class="hero-title">✨ رفاعي</div>
        <div class="hero-sub">مساعدك الذكي المتصل مباشرة ببحث Google • اسأل في أي وقت</div>
    </div>
    """, unsafe_allow_html=True)

with col_clear:
    st.write("")
    st.write("")
    if st.button("🗑️ مسح", help="بدء محادثة جديدة"):
        st.session_state.messages = []
        st.rerun()

st.markdown("""
<div class="owner-box">
    أهلاً بك في مساحة <span class="owner-name">رفاعي</span>، مساعدك الذكي المصمم بروح مبتكرة ولمسة ودودة.<br>
    هذا المشروع مملوك ومطوّر بإشراف <span class="owner-name">إياد عثمان سيد</span> ليجمع بين سرعة البحث الذكي ومتعة الحوار اليومي.
</div>
""", unsafe_allow_html=True)

# 6. تهيئة سجل المحادثة
if "messages" not in st.session_state:
    st.session_state.messages = []

# 7. اقتراحات سريعة في بداية المحادثة
selected_prompt = None
if len(st.session_state.messages) == 0:
    st.markdown("##### 💡 جرب تسأل رفاعي عن:")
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

# 8. عرض الرسائل السابقة
for msg in st.session_state.messages:
    avatar = "🧑‍💻" if msg["role"] == "user" else "✨"
    with st.chat_message(msg["role"], avatar=avatar):
        st.markdown(msg["content"])
        if msg.get("sources"):
            with st.expander("🌐 المصادر من بحث Google"):
                for title, uri in msg["sources"]:
                    st.markdown(f"- [{title}]({uri})")

# 9. استقبال رسالة المستخدم (من الشات أو من الأزرار)
user_input = st.chat_input("اكتب رسالتك لرفاعي هنا...") or selected_prompt

if user_input:
    # إضافة رسالة المستخدم وعرضها
    st.session_state.messages.append({"role": "user", "content": user_input})
    with st.chat_message("user", avatar="🧑‍💻"):
        st.markdown(user_input)

    # تجهيز سجل المحادثة بالكامل ليفهم السياق
    conversation_history = []
    for m in st.session_state.messages:
        api_role = "user" if m["role"] == "user" else "model"
        conversation_history.append(
            types.Content(
                role=api_role,
                parts=[types.Part.from_text(text=m["content"])]
            )
        )

    # توليد الرد مع تفعيل البحث في جوجل
    with st.chat_message("assistant", avatar="✨"):
        response_placeholder = st.empty()
        full_response = ""
        sources_list = []

        try:
            with st.spinner("رفاعي يبحث ويفكر..."):
                response = client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=conversation_history,
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_INSTRUCTION,
                        tools=[{"google_search": {}}],  # تفعيل بحث جوجل الحي
                        temperature=0.7,
                    )
                )

            full_response = response.text or "لم أتمكن من صياغة رد، حاول مرة أخرى."
            response_placeholder.markdown(full_response)

            # استخراج روابط المصادر إن وجدت
            if response.candidates and response.candidates[0].grounding_metadata:
                chunks = response.candidates[0].grounding_metadata.grounding_chunks or []
                seen_urls = set()
                for chunk in chunks:
                    if chunk.web and chunk.web.uri and chunk.web.uri not in seen_urls:
                        seen_urls.add(chunk.web.uri)
                        sources_list.append((chunk.web.title or "مصدر من الويب", chunk.web.uri))

            if sources_list:
                with st.expander("🌐 المصادر من بحث Google"):
                    for title, uri in sources_list:
                        st.markdown(f"- [{title}]({uri})")

            st.session_state.messages.append({
                "role": "assistant",
                "content": full_response,
                "sources": sources_list
            })

        except Exception as e:
            st.error(f"حدث خطأ أثناء الاتصال: {e}")
