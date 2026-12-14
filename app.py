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
    border
