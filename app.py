import random
import streamlit as st

st.set_page_config(page_title="رفاعي - مساعد إياد الذكي", page_icon="🤖")

# ضبط اتجاه الموقع للعربي
st.markdown(
    """
<style>
    .stApp { direction: rtl; text-align: right; }
    .stChatMessage { text-align: right; }
</style>
""",
    unsafe_allow_html=True,
)

# تهيئة الذاكرة في الموقع
if "messages" not in st.session_state:
    st.session_state.messages = [
        {
            "role": "assistant",
            "content": (
                "أهلاً بيك! أنا **(رفاعي)**، صديقك ومساعدك الذكي للدراسة والدردشة. 🤖\n\n"
                "✨ مبرمجي ومالكي هو المبدع: **إياد عثمان سيد**، طالب شغوف بالبرمجة والذكاء الاصطناعي صممني لمساعدتكم في المدرسة."
            ),
        }
    ]

if "questions" not in st.session_state:
    st.session_state.questions = [
        {"q": "ما هي عاصمة مصر؟", "a": "القاهرة"},
        {"q": "كم عدد كواكب المجموعة الشمسية؟", "a": "8"},
        {"q": "ما هو الرمز الكيميائي للماء؟", "a": "H2O"},
    ]

if "mode" not in st.session_state:
    st.session_state.mode = "chat"
if "current_q" not in st.session_state:
    st.session_state.current_q = None
if "temp_q" not in st.session_state:
    st.session_state.temp_q = ""

st.title("🤖 رفاعي - المساعد الذكي")

# أزرار سريعة
col1, col2, col3 = st.columns(3)
with col1:
    if st.button("🎯 تحدي أسئلة", use_container_width=True):
        st.session_state.current_q = random.choice(st.session_state.questions)
        st.session_state.mode = "quiz"
        st.session_state.messages.append({
            "role": "assistant",
            "content": f"سؤال التحدي: **{st.session_state.current_q['q']}**",
        })

with col2:
    if st.button("➕ ضيف سؤال", use_container_width=True):
        st.session_state.mode = "add_q"
        st.session_state.messages.append({
            "role": "assistant",
            "content": "اكتب السؤال الجديد اللي عايز تحفظه:",
        })

with col3:
    if st.button("💡 نصيحة", use_container_width=True):
        tips = [
            "ذاكر 25 دقيقة بتركيز وارتاح 5 دقايق، هتنجز ضعف اللي بتعمله!",
            "اشرح الدرس لنفسك بصوت عالي كأنك مدرس، المعلومة هتثبت فوراً.",
        ]
        st.session_state.messages.append(
            {"role": "assistant", "content": random.choice(tips)}
        )

# عرض المحادثة
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# استقبال رسالة المستخدم
if prompt := st.chat_input("اكتب رسالتك لرفاعي هنا..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    msg = prompt.strip().lower()
    reply = ""

    if st.session_state.mode == "quiz":
        if msg == st.session_state.current_q["a"].strip().lower():
            reply = "عاش يا بطل! إجابة صح 100% 🎉"
        else:
            reply = (
                f"قريبة جداً! الإجابة الصح هي: **{st.session_state.current_q['a']}**"
            )
        st.session_state.mode = "chat"

    elif st.session_state.mode == "add_q":
        st.session_state.temp_q = prompt
        st.session_state.mode = "add_a"
        reply = "تمام، اكتبلي دلوقتي الإجابة النموذجية للسؤال ده:"

    elif st.session_state.mode == "add_a":
        st.session_state.questions.append(
            {"q": st.session_state.temp_q, "a": prompt}
        )
        st.session_state.mode = "chat"
        reply = "حفظت السؤال في ذاكرتي! تقدر تختبر نفسك فيه في أي وقت 💾"

    else:
        if any(w in msg for w in ["ازيك", "عامل ايه", "سلام", "اهلا", "هاي"]):
            reply = (
                "أهلاً يا صديقي! أنا رفاعي، جاهز نذاكر أو ندردش سوا. إنت عامل إيه؟"
            )
        elif any(w in msg for w in ["زهقان", "تعبان", "ملل", "مخنوق"]):
            reply = "ولا يهمك من الزهق! خد نفس عميق، إيه رأيك تضغط على زرار **(تحدي أسئلة)** ننشط دماغنا؟"
        elif any(w in msg for w in ["نكتة", "ضحكني"]):
            jokes = [
                "مرة واحد مبرمج دخل مطعم، طلب منيو يكون Open Source! 😂",
                "ليه الكتاب دايماً بردان؟ عشان مليان ورق! 😄",
            ]
            reply = random.choice(jokes)
        elif any(w in msg for w in ["مين عملك", "اياد", "مالكك", "المبرمج"]):
            reply = "اللي برمجني وصممني هو المبدع **إياد عثمان سيد**، عشان أكون رفيقكم الذكي في المدرسة!"
        else:
            reply = "معاك يا بطل! تقدر تقولي (نكتة) أو (مين عملك) أو تستخدم الأزرار اللي فوق للمذاكرة."

    st.session_state.messages.append({"role": "assistant", "content": reply})
    with st.chat_message("assistant"):
        st.markdown(reply)

