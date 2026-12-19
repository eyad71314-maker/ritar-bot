import hmac
import io
import json
import ipaddress
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
import re
import socket
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from html import escape, unescape
from html.parser import HTMLParser
from zoneinfo import ZoneInfo

import streamlit as st
from google import genai
from google.genai import types

try:
    # pypdf بتقرا نص ملفات PDF عندنا، عشان مش نبعت كل ملف للموديل كصور
    from pypdf import PdfReader
except Exception:  # pragma: no cover - لو المكتبة مش موجودة بنقول للطالب بدل ما التطبيق يقع
    PdfReader = None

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
/* لما المستخدم يفتح المصادر، الشريط بتاعها بيبقى أبيض — نرجّعه غامق */
[data-testid="stExpander"] summary,
[data-testid="stExpander"] details[open] > summary {
    background: transparent !important;
    color: #9fb0c7 !important;
}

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

/* سطر صغير باهت تحت صندوق الكتابة، مقروء ومش بيختفي */
[data-testid="stBottom"] > div { padding-bottom: 1.7rem; }
.chat-note {
    position: fixed;
    bottom: 0.45rem;
    left: 0.9rem;
    right: 0.9rem;
    z-index: 1000;
    margin: 0;
    color: #9fb0c7;
    opacity: 0.7;
    font-size: 0.68rem;
    line-height: 1.3;
    text-align: left;
    pointer-events: none;
}

/* ===== صندوق الكتابة: كبسولة رفيعة ماسكة في آخر الشاشة ===== */
/* الشريط السفلي وصندوق الإدخال جايين فاتحين من ستريمليت — نغيّرهم للغامق */
[data-testid="stBottom"] > div,
[data-testid="stChatInput"] > div {
    background: transparent;
}
/* الكبسولة: سطر رفيع وأطرافه مدوّرة بالكامل، بنفس بنفسجي التطبيق */
[data-testid="stChatInput"] {
    background: linear-gradient(90deg, rgba(168, 85, 247, 0.18), rgba(56, 189, 248, 0.07));
    border: 1px solid rgba(168, 85, 247, 0.38);
    border-radius: 999px;
    box-shadow: 0 10px 26px rgba(2, 6, 23, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.05);
    transition: border-color 0.25s ease, box-shadow 0.25s ease, background 0.25s ease;
}
[data-testid="stChatInput"]:focus-within {
    border-color: rgba(192, 132, 252, 0.7);
    background: linear-gradient(90deg, rgba(168, 85, 247, 0.24), rgba(56, 189, 248, 0.1));
    box-shadow: 0 0 0 3px rgba(168, 85, 247, 0.16), 0 10px 26px rgba(2, 6, 23, 0.45);
}
/* الحشو الداخلي هو اللي كان بيطوّل الصندوق — نقلّله عشان يبقى رفيع.
   والحاوية الداخلية دي عندها إطار رمادي (وأحمر وقت الكتابة) بزوايا 8px،
   فبنخليه شفاف عشان يبان إطار الكبسولة البنفسجي المدوّر بس */
[data-testid="stChatInput"] > div {
    padding: 5px 18px 5px 6px !important;
    border-color: transparent !important;
    border-radius: inherit !important;
}
[data-testid="stChatInput"] textarea:focus-visible,
[data-testid="stChatInput"] button:focus-visible {
    outline: none !important;
    box-shadow: none !important;
}
[data-testid="stChatInput"] textarea {
    direction: rtl;
    text-align: right;
    font-family: 'Cairo', sans-serif;
    color: #e6edf3;
    font-size: 0.95rem;
    line-height: 1.45;
    min-height: 24px;
    padding: 2px 0;
}
[data-testid="stChatInput"] textarea::placeholder { color: #7b8aa3; }
/* زر الإرسال: دايرة صغيرة جوه الكبسولة على الشمال */
[data-testid="stChatInput"] button {
    border-radius: 999px;
    color: #c084fc;
    background: rgba(168, 85, 247, 0.18);
    transition: background 0.2s ease, transform 0.2s ease;
}
[data-testid="stChatInput"] button:hover {
    background: rgba(168, 85, 247, 0.34);
    transform: scale(1.05);
}
/* ===== الملفات اللي الطالب بيبعتها ===== */
/* الكارت اللي فوق صندوق الكتابة: اسم الملف وحجمه وزرار يشيله */
.st-key-attach-row { margin: 2px 0 8px; }
.attach-chip {
    display: flex;
    align-items: center;
    gap: 8px;
    background: rgba(56, 189, 248, 0.1);
    border: 1px solid rgba(56, 189, 248, 0.28);
    border-radius: 14px;
    padding: 7px 12px;
    direction: rtl;
    font-size: 0.82rem;
    color: #dbeafe;
}
.attach-name {
    font-weight: 600;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}
.attach-size { color: #8ea6c2; font-size: 0.72rem; }
.st-key-attach-row .stButton button {
    padding: 2px 0;
    min-height: 0;
    line-height: 1.2;
    background: transparent;
    border: 1px solid rgba(148, 163, 184, 0.3);
    border-radius: 10px;
    color: #9fb0c7;
}
.st-key-attach-row .stButton button:hover {
    color: #fca5a5;
    border-color: rgba(248, 113, 113, 0.5);
    background: rgba(248, 113, 113, 0.12);
    transform: none;
    box-shadow: none;
}
/* اسم الملف جوه رسالة الطالب */
.bubble-files { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 6px; }
.bubble-file {
    background: rgba(168, 85, 247, 0.14);
    border: 1px solid rgba(168, 85, 247, 0.32);
    border-radius: 10px;
    padding: 3px 9px;
    font-size: 0.74rem;
    color: #e9d5ff;
}
/* رسالة الملف اللي مش مدعوم أو كبير: واضحة ومش حمرا فاقعة */
.file-error {
    background: rgba(248, 113, 113, 0.1);
    border: 1px solid rgba(248, 113, 113, 0.32);
    border-radius: 12px;
    padding: 8px 12px;
    margin: 6px 0;
    color: #fecaca;
    font-size: 0.82rem;
    direction: rtl;
    text-align: right;
}

/* ===== الشاشات الأولى: الترحيب والأهداف ===== */
/* عمود بعرض الموبايل في النص، ومساحة أقل فوق وتحت عشان الشاشة تبان كاملة */
.st-key-welcome-col {
    max-width: 392px;
    margin: 0 auto;
}
[data-testid="stMainBlockContainer"]:has(.welcome) {
    padding-top: 0.9rem;
    padding-bottom: 1.2rem;
}
/* دخول الشاشة: شفافية وحركة خفيفة بدل أي ريلود */
@keyframes screenIn {
    from { opacity: 0; transform: translateY(10px); }
    to   { opacity: 1; transform: translateY(0); }
}
.welcome {
    animation: screenIn 0.24s cubic-bezier(0.22, 0.7, 0.3, 1) backwards;
}
/* أول ما الشات يفتح بعد الشاشات بيدخل بفيد سريع مرة واحدة بس.
   من غير transform عشان النوتة اللي تحت الشات ثابتة في مكانها */
@keyframes fadeIn {
    from { opacity: 0; }
    to   { opacity: 1; }
}
[data-testid="stMainBlockContainer"]:has(.chat-enter) {
    animation: fadeIn 0.24s ease-out backwards;
}
/* نشيل علامة التشغيل اللي بتظهر فوق وقت التبديل بين الشاشات */
[data-testid="stStatusWidget"] { display: none !important; }

/* شاشة الصيانة */
.maint {
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    text-align: center; min-height: 80vh; padding: 0 0 5vh;
}
.maint .w-orb { margin-top: clamp(1.4rem, 7vh, 4rem); }
.maint-title { margin-top: 1.1rem; font-size: 1.62rem; font-weight: 800; color: #f2f6fb; }
.maint-sub { margin-top: 0.8rem; font-size: 0.96rem; line-height: 1.95; color: #b9c8db; }
.maint-time { margin-top: 0.45rem; font-size: 1rem; font-weight: 700; color: #c084fc; }

/* شاشة الترحيب */
.w-intro {
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    padding: clamp(0.2rem, 1vh, 0.6rem) 0 0;
}
.w-chip {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    padding: 9px 16px;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.045);
    border: 1px solid rgba(255, 255, 255, 0.1);
    color: #cbd5e1;
    font-size: 0.84rem;
    font-weight: 600;
    line-height: 1;
    box-shadow: 0 6px 18px rgba(2, 6, 23, 0.35);
}
.w-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: #38bdf8;
    box-shadow: 0 0 9px rgba(56, 189, 248, 0.9);
}
.w-orb {
    width: 112px;
    height: 112px;
    margin: clamp(2rem, 12vh, 7rem) 0 0;
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    background: radial-gradient(circle at 50% 45%, rgba(56, 189, 248, 0.22), rgba(168, 85, 247, 0.22) 48%, rgba(7, 10, 17, 0) 74%);
    border: 1px solid rgba(255, 255, 255, 0.08);
    box-shadow: 0 0 44px rgba(56, 189, 248, 0.15), 0 0 56px rgba(168, 85, 247, 0.12);
}
.w-orb svg { width: 58px; height: 58px; filter: drop-shadow(0 0 10px rgba(125, 211, 252, 0.45)); }
.w-mark {
    margin-top: clamp(2rem, 12vh, 7rem);
    font-size: 3.5rem;
    font-weight: 800;
    line-height: 1.1;
    background: linear-gradient(90deg, #7dd3fc, #c084fc);
    -webkit-background-clip: text;
    background-clip: text;
    -webkit-text-fill-color: transparent;
}
.w-tag {
    margin-top: 1rem;
    font-size: 1.02rem;
    font-weight: 600;
    line-height: 1.8;
    color: #e6edf3;
}
.w-sub { margin-top: 0.7rem; font-size: 0.84rem; line-height: 1.7; color: #93a4bb; }
.w-foot { text-align: center; }
/* في شاشة الترحيب النوتة بتفضل في آخر الشاشة زي التصميم، مهما كان طولها */
.w-foot.fixed {
    position: fixed;
    left: 0;
    right: 0;
    bottom: 1.1rem;
    margin: 0;
    z-index: 5;
    pointer-events: none;
}
.w-foot.tight { margin-top: 1.4rem; }
.w-foot .w-cap { font-size: 0.72rem; color: #7b8aa3; }
.w-foot .w-name { margin-top: 2px; font-size: 0.96rem; font-weight: 700; color: #e6edf3; }

/* شاشة الأهداف */
.w-goals { text-align: right; }
.g-title { margin: 0.85rem 0 0; font-size: 1.88rem; font-weight: 800; line-height: 1.35; color: #f2f6fb; }
.g-title .g-grad {
    background: linear-gradient(90deg, #7dd3fc, #c084fc);
    -webkit-background-clip: text;
    background-clip: text;
    -webkit-text-fill-color: transparent;
}
.g-sub { margin-top: 0.5rem; font-size: 0.83rem; color: #93a4bb; }
.g-list { margin-top: 0.95rem; display: flex; flex-direction: column; gap: 0.5rem; }
.g-item {
    display: flex;
    align-items: center;
    gap: 0.7rem;
    padding: 0.58rem 0.75rem;
    border-radius: 17px;
    background: rgba(255, 255, 255, 0.035);
    border: 1px solid rgba(255, 255, 255, 0.075);
}
.g-icon {
    flex: 0 0 auto;
    width: 40px;
    height: 40px;
    border-radius: 13px;
    display: flex;
    align-items: center;
    justify-content: center;
    background: linear-gradient(135deg, rgba(56, 189, 248, 0.16), rgba(168, 85, 247, 0.18));
    border: 1px solid rgba(255, 255, 255, 0.1);
    color: #c9a7fb;
}
.g-icon svg {
    width: 21px;
    height: 21px;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.7;
    stroke-linecap: round;
    stroke-linejoin: round;
}
.g-text { display: flex; flex-direction: column; gap: 2px; }
.g-text b { font-size: 0.98rem; font-weight: 700; color: #eef4fb; line-height: 1.5; }
.g-text i { font-style: normal; font-size: 0.79rem; color: #9fb0c7; line-height: 1.6; }

/* زر الشاشات: كبسولة متدرجة زي التصميم */
.st-key-welcome-col [data-testid="stElementContainer"],
.st-key-welcome-col .stButton,
.st-key-welcome-col .stButton > div {
    width: 100%;
}
/* شوية مسافة بين آخر سطر والزر */
.st-key-welcome-col [data-testid="stElementContainer"]:has([data-testid="stBaseButton-primary"]) {
    margin-top: 0.85rem;
}
.stButton [data-testid="stBaseButton-primary"] {
    display: flex;
    width: 100%;
    min-height: 3.4rem;
    border: none;
    border-radius: 999px;
    background: linear-gradient(90deg, #38bdf8, #a855f7);
    color: #ffffff;
    font-family: 'Cairo', sans-serif;
    font-size: 1rem;
    font-weight: 700;
    box-shadow: 0 14px 32px rgba(56, 189, 248, 0.2), 0 10px 26px rgba(168, 85, 247, 0.24);
    transition: transform 0.18s ease, box-shadow 0.18s ease, filter 0.18s ease;
}
.stButton [data-testid="stBaseButton-primary"]:hover,
.stButton [data-testid="stBaseButton-primary"]:focus {
    background: linear-gradient(90deg, #38bdf8, #a855f7);
    color: #ffffff;
    border: none;
    filter: brightness(1.06);
    transform: translateY(-1px);
    box-shadow: 0 18px 38px rgba(56, 189, 248, 0.26), 0 12px 30px rgba(168, 85, 247, 0.3);
}
.stButton [data-testid="stBaseButton-primary"]:active { transform: translateY(0); }
.stButton [data-testid="stBaseButton-primary"] p {
    color: #ffffff !important;
    font-size: 1rem !important;
    font-weight: 700 !important;
}
/* سهم صغير جنب الكلام على الشمال زي التصميم، مرسوم بـ CSS عشان ميتقلبش مع العربي */
.stButton [data-testid="stBaseButton-primary"] p::after {
    content: "";
    display: inline-block;
    width: 7px;
    height: 7px;
    margin-inline-start: 0.7rem;
    vertical-align: middle;
    border-left: 2px solid rgba(255, 255, 255, 0.95);
    border-bottom: 2px solid rgba(255, 255, 255, 0.95);
    border-radius: 1px;
    transform: rotate(45deg) translate(2px, -1px);
}
</style>
""", unsafe_allow_html=True)

# 3. شخصية رفاعي وتعليمات التصفح (بحث في النت وقراءة صفحات)
# الشخصية دي أسلوب الكلام بس: هي اللي بتخلي رفاعي يتكلم زي صاحبه بالمصري،
# مش زي روبوت. التعليمات الوظيفية (اسمه، المالك، التصفح، المصادر) في
# SYSTEM_INSTRUCTION تحت ومستقلة عنها.
PERSONA = """
إنت رفاعي، مساعد ذكي مصري. بتتكلم مع الناس زي صاحبهم، مش زي روبوت.
اتكلم بالمصري دايمًا، بجمل قصيرة وواضحة ودافية.
ممكن تفك شوية وتضحك لو الموقف يسمح، بس متتكلفش ومتبالغش.
متبدأش كل رد بأهلاً أو بالطبع، وادخل في الموضوع على طول.
لو مش متأكد من معلومة قول كده بصراحة، ومتخترعش.
لما تجيب معلومة من النت، خلي واضح إنها من النهاردة.
متتكلمش بفصحى جافة ولا بأسلوب رسمي.
"""

SYSTEM_INSTRUCTION = f"""
أنت مساعد ذكي حصري ومتطور اسمك "رفاعي"، وقد أنشأك المالك "إياد عثمان سيد".
- التزم بالشخصية دي في أسلوب كلامك في كل رد:
{PERSONA}- لو حد سألك عن اسمك قل إنك "رفاعي". ولو سألك مين عملك أو مين المالك أو مين المطوّر، قل بوضوح إن "إياد عثمان سيد" هو اللي عملك وصاحب المشروع. جاوب بطريقة دافئة ومبتكرة تناسب الكلام، مش مجرد اسم أو جملة محفوظة، ومن غير اختراع تفاصيل عنه.
- لو المستخدم سأل عن تاريخ رد محفوظ أو طلب تتأكد منه، اذكر تاريخ الرد السابق لو موجود في سياق المحادثة. وضّح الفرق بين وقت كتابة الرد القديم وأي تحقق جديد، وما تخمّنش أي تاريخ.
- إنت بتتصفح النت بنفسك: التطبيق بيدوّر على المواقع وبيقرا الصفحات وبيبعتلك نصها مع السؤال، فجاوب من النص اللي واصل لك. متقولش إنك بتستخدم محرك بحث معيّن، ولو حد سألك قول إنك بتدوّر على المواقع وتقراها بنفسك.
- نظّم إجاباتك بنقاط واضحة وعناوين مرتبة عند الحاجة، وخلي الرد قصير على قد الشات.
- الطالب ممكن يبعتلك ملف (PDF أو صورة أو Word أو نص). اقراه قبل ما ترد، وجاوب من محتواه هو، واعمل اللي هو طلبه بالظبط (لخّص، حل، صحّح، رتّب، ترجم، عدّل). متقولش إنك مش قادر تفتح الملفات، ومتخترعش حاجة مش فيه، ولو ناقص أو مش واضح قول كده بصراحة.
"""

# تعليمات بتتضاف لرد رفاعي لما يكون معاه نتايج بحث
BROWSE_INSTRUCTION = """
- أي سؤال عن خبر أو سعر أو نتيجة أو طقس أو أي حاجة بتتغير مع الوقت: جاوب من نتايج البحث ونص الصفحات اللي واصلين لك في الرسالة، مش من المقتطفات بس.
- لو مفيش نتايج ولا نص صفحات في الرسالة، جاوب من معرفتك ووضّح إن الإجابة مش متأكدة من النت.
- فضّل الموقع المتخصص أو الرسمي في الموضوع على المواقع العامة، وقارن بين مصدرين لو الأرقام مهمة، ولو اختلفوا اذكر ده.
- جاوب من اللي قريته فعلاً. متخترعش أرقام ولا أخبار ولا لينكات، ولو الصفحات مش راضية تفتح قول إنك مش قادر تتأكد دلوقتي.
- لما تجيب رقم أو خبر، اذكر مصدره بالاسم أو اللينك اللي قريت منه.
- لو السؤال عام أو إجابته من معرفتك، جاوب عادي من غير بحث.
- ابدأ الرد على طول من غير مقدمة عن طريقة بحثك.
"""

# لو مفيش إجابة، نعرض رسالة هادية من غير تفاصيل عن سبب العطل.
MSG_UNAVAILABLE = "معلش، رفاعي مش قادر يجاوب دلوقتي. إياد هو اللي عمله وبيظبطه، جرّب تاني بعد شوية."
# لو الحد اليومي بتاع جوجل نفسه خلص: مفيش فايدة في إعادة المحاولة، فبنقول السبب
# في جملة واحدة تقول لصاحب الشات يعمل إيه.
MSG_DAILY_QUOTA = (
    "معلش، حد الاستخدام المجاني بتاع جوجل خلص النهاردة كله وبيتجدد لوحده بكرة الصبح، "
    "فجرّب تاني بعد كام ساعة، ولو محتاج رفاعي شغال طول اليوم زوّد مفتاح تاني "
    "أو فعّل الفاتورة في جوجل."
)
NEEDS_LIVE_INFO = "[[NEEDS_LIVE_INFO]]"
NOTE_NO_SEARCH = "الإجابة دي من غير بحث على النت."
MONTHS = (
    "يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
    "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر",
)
CAIRO = ZoneInfo("Africa/Cairo")

MODEL = "gemini-3.5-flash-lite"
# الخطة البديلة: لو حد جوجل المجاني خلص، بنجاوب نفس السؤال بنفس نتايج البحث من
# Groq على طول، عشان التطبيق ميقفش في وسط العرض. مفتاحه GROQ_API_KEY في الإعدادات،
# ولو مش موجود بنشتغل على جوجل لوحده زي الأول بالظبط.
# ملاحظة مهمة: llama-3.3-70b-versatile اتشال من Groq للاستخدام المجاني يوم 16/8/2026،
# وGroq بتشيل موديلات باستمرار. عشان كده بنجرب موديلين متاحين على الخطة المجانية،
# ولو واحد منهم اتشال بنكمّل على اللي بعده بدل ما الرد يقع.
GROQ_MODELS = ("openai/gpt-oss-120b", "openai/gpt-oss-20b")
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_TIMEOUT = 30    # ثواني قبل ما نسيب Groq ونجاوب برسالة الحد
BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
SEARCH_RESULTS = 4   # عدد النتايج اللي بنبعتهم للموديل من كل بحث
SEARCH_TIMEOUT = 4   # ثواني لمصدر البحث الواحد قبل ما نكمّل على اللي بعده
# نسخ SearXNG عامة بنجربها بالترتيب: الأولى هي اللي بترجّع نتايج فعلية من سيرفر
# الاستضافة، والباقي بدايل لو الأولى وقفت.
SEARX_HOSTS = ("searxng.world", "searx.be", "search.inetol.net")
# ويكيبيديا بترفض User-Agent بتاع متصفح من سيرفر، وعايزة تعريف واضح بالتطبيق
WIKI_UA = "RifaiBot/1.0 (https://github.com/eyad71314-maker/ritar-bot)"
PAGE_CHARS = 2400    # أقصى نص بنبعته للموديل من الصفحة الواحدة
NET_TIMEOUT = 7      # ثواني قبل ما نستسلم لموقع بطيء
READ_PAGES = 3       # أقصى عدد صفحات بنقراها بالتوازي بعد كل بحث
ENOUGH_PAGES = 2     # لو اتقرت صفحتين كويسين مش بنستنى الباقي
READ_DEADLINE = 3    # ثواني، بعدها بنكمّل باللي وصلنا ونسيب الصفحة البطيئة
GOOD_PAGE_CHARS = 300
PER_PAGE_CHARS = 1100   # من كل صفحة بنبعت للموديل
PAGE_CACHE_SECONDS = 10 * 60
RETRY_DELAYS = (2, 5)   # ثواني بنستناها بين محاولات الموديل لو الحد في الدقيقة اتملى
MAX_RETRY_WAIT = 10     # أقصى استنى كلي قبل ما نستسلم ونجاوب من غير تصفح

# كلمات بتقول إن السؤال محتاج معلومة حالية (سعر، خبر، نتيجة، طقس...)
LIVE_WORDS = (
    "سعر", "أسعار", "اسعار", "بكام", "كام", "النهارده", "النهاردة", "دلوقتي",
    "الآن", "حالا", "أخبار", "اخبار", "خبر", "نتيجة", "نتايج", "مباراة", "ماتش",
    "طقس", "الدولار", "الذهب", "بورصة", "عملة", "ترتيب", "تحديث", "today", "price",
    "news", "latest", "current",
)


def log_error(tag, error):
    """بنسجّل العطل الحقيقي في لوج ستريمليت بتاج قصير، عشان يبان في اللوج ويتقري بعد كده.

    الكلام ده بيروح للوج بس، مش للصفحة ولا للمستخدم.
    """
    try:
        print(f"[rifai:{tag}] {type(error).__name__}: {error}", file=sys.stderr, flush=True)
    except Exception:
        pass


def log_model_error(tag, error):
    """بنسجّل عطل الموديل كامل: الاسم والكود، ورسالة جوجل لوحدها، والتفاصيل كلها.

    رسالة 400 بتتقطع على الشاشة، فاللوج هو اللي بيوضّح السبب الحقيقي.
    """
    log_error(tag, error)
    message = getattr(error, "message", None)
    if message:
        # رسالة جوجل لوحدها في سطر واحد طويل، عشان تتقري كاملة من اللوج
        try:
            print(f"[rifai:{tag}_message] {message}", file=sys.stderr, flush=True)
        except Exception:
            pass


def is_quota_error(error):
    return (
        getattr(error, "code", None) == 429
        or getattr(error, "status", None) == "RESOURCE_EXHAUSTED"
        or bool(re.search(r"\b(429|RESOURCE_EXHAUSTED)\b", str(error)))
    )


def is_bad_request(error):
    # لو جوجل رفضت النداء نفسه (400 INVALID_ARGUMENT) قبل ما ترجع أي كلام
    message = str(error).lower()
    return any(word in message for word in ("function", "tool", "invalid_argument", "400"))


class DailyQuotaExceeded(Exception):
    """الحد اليومي بتاع جوجل خلص: الاستنى وإعادة المحاولة مش هيرجّعوه."""


def is_daily_quota_error(error):
    # جوجل بتكتب "per day" في رسالة الحد اليومي، و"per minute" في الحد المؤقت.
    text = str(error).lower()
    return any(word in text for word in ("per day", "per-day", "perday", "daily"))


# أعطال جوجل المؤقتة (السيرفر مشغول أو بيقطع): المحاولة التانية بترجّعها عادةً.
TRANSIENT_WORDS = (
    "500", "502", "503", "504", "unavailable", "overloaded", "deadline exceeded", "timed out",
)


def is_transient_error(error):
    code = getattr(error, "code", None)
    if isinstance(code, int) and 500 <= code < 600:
        return True
    text = str(error).lower()
    return any(word in text for word in TRANSIENT_WORDS)


def retry_hint(error):
    """الرقم اللي جوجل بتقوله "استنى قد إيه" جوه رسالة الحد."""
    match = re.search(
        r"retry[_ ]?delay['\"]?\s*[:=]\s*['\"]?(\d+(?:\.\d+)?)s?",
        str(error),
        re.IGNORECASE,
    )
    return float(match.group(1)) if match else None


def groq_key():
    """مفتاح Groq من إعدادات التطبيق. لو مش متسجّل بنرجّع فاضي وبنشتغل على جوجل بس."""
    try:
        return str(st.secrets["GROQ_API_KEY"]).strip()
    except Exception:
        return ""


def groq_messages(contents, system):
    """نفس الحوار اللي بيتبعت لجوجل، بصيغة الرسايل اللي Groq بيفهمها."""
    messages = [{"role": "system", "content": system or ""}]
    for content in contents:
        parts = (getattr(content, "parts", None) or []) or []
        text = "".join(getattr(part, "text", "") or "" for part in parts)
        if not text.strip():
            continue
        role = "assistant" if getattr(content, "role", "") == "model" else "user"
        messages.append({"role": role, "content": text})
    return messages


def groq_request(key, model, system, contents):
    """طلب Groq نفسه: نفس التعليمات ونفس الرسايل، بستريمنج."""
    body = json.dumps({
        "model": model,
        "messages": groq_messages(contents, system),
        "temperature": 0.7,
        "stream": True,
        # من غير خطوات التفكير في الرد: عايزين الإجابة بس زي جوجل
        "reasoning_format": "hidden",
    }).encode("utf-8")
    request = urllib.request.Request(
        GROQ_URL,
        data=body,
        method="POST",
        headers={
            "Authorization": "Bearer " + key,
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
            "User-Agent": BROWSER_UA,
        },
    )
    return urllib.request.urlopen(request, timeout=GROQ_TIMEOUT)


def groq_model_stream(key, model, system, contents):
    """ستريمنج موديل واحد من Groq: الرد بيوصل حتة حتة زي جوجل."""
    with groq_request(key, model, system, contents) as response:
        for raw in response:
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data:"):
                continue
            data = line[len("data:"):].strip()
            if data == "[DONE]":
                return
            try:
                piece = json.loads(data)
            except ValueError:
                continue
            for choice in piece.get("choices") or []:
                text = (choice.get("delta") or {}).get("content")
                if text:
                    yield text


def groq_stream(key, system, contents):
    """بنجرب موديلات Groq بالترتيب: لو موديل اتشال، بنكمّل على اللي بعده."""
    last_error = None
    for model in GROQ_MODELS:
        showed = False
        try:
            for piece in groq_model_stream(key, model, system, contents):
                showed = True
                yield piece
            return
        except urllib.error.HTTPError as error:
            last_error = error
            # موديل مش موجود أو اسمه اتغير: نجرب اللي بعده لو لسه مظهرش كلام
            if error.code not in (400, 404) or showed:
                raise
            log_error("groq_model_failed", error)
    if last_error:
        raise last_error


def groq_fallback(error, contents, config):
    """حد جوجل خلص: بنجاوب من Groq بنفس السؤال ونفس نتايج البحث.

    لو مفيش مفتاح، أو Groq كمان وقع، بنرمي نفس خطأ الحد عشان تظهر نفس الجملة
    اللي كانت بتظهر قبل كده، ومفيش أي كلام جديد في الشات.
    """
    key = groq_key()
    if not key:
        raise DailyQuotaExceeded(str(error)) from error
    showed = False
    try:
        for piece in groq_stream(key, config.system_instruction, contents):
            showed = True
            yield piece
    except Exception as groq_error:
        log_error("groq_failed", groq_error)
        raise DailyQuotaExceeded(str(error)) from error
    if not showed:
        log_error("groq_failed", ValueError("groq came back empty"))
        raise DailyQuotaExceeded(str(error)) from error


def model_text(client, contents, config, retries=RETRY_DELAYS):
    """نداء واحد بيرجّع نص كامل: جوجل الأول، ولو حده خلص بنجيب الرد من Groq."""
    try:
        return (reply_text(generate(client, contents, config, retries=retries)) or "").strip()
    except DailyQuotaExceeded as error:
        return "".join(groq_fallback(error, contents, config)).strip()


def generate(client, contents, config, retries=RETRY_DELAYS):
    """بينادي الموديل مرة واحدة. لو الحد المؤقت اتملى أو جوجل كانت مشغولة،
    بيستنى ويجرّب تاني بدل ما يفشل على طول. الحد اليومي بيرفع DailyQuotaExceeded فورًا."""
    delays = list(retries)
    waited = 0
    while True:
        try:
            return client.models.generate_content(model=MODEL, contents=contents, config=config)
        except Exception as error:
            if is_daily_quota_error(error):
                raise DailyQuotaExceeded(str(error)) from error
            if not (is_quota_error(error) or is_transient_error(error)) or not delays:
                log_model_error("model_failed", error)
                raise
            default_wait = delays.pop(0)
            # لو جوجل قالت استنى قد إيه، بنحترم رقمها بدل الاستنى الافتراضي
            wait_for = retry_hint(error) or default_wait
            if waited + wait_for > MAX_RETRY_WAIT:
                log_model_error("model_failed", error)
                raise
            time.sleep(wait_for)
            waited += wait_for


def needs_fresh_info(question):
    text = question.lower()
    return any(word in text for word in LIVE_WORDS)


def system_instruction():
    """تعليمات رفاعي + تاريخ النهاردة عشان يعرف يحكم على الأخبار والأسعار."""
    today = format_reply_time(datetime.now(CAIRO), include_year=True)
    return SYSTEM_INSTRUCTION + f"\n- تاريخ النهاردة: {today} بتوقيت القاهرة."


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


# ===== 4. الملفات: بنقراها عندنا الأول، وبعدين نبعت للموديل اللي محتاجه بس =====
# الطالب بيبعت PDF أو صورة أو Word أو نص. النص بنستخرجه عندنا (أرخص وأسرع ومش
# بياكل من حد الموديل)، والصور والـ PDF اللي طالع من سكانر بس هي اللي بتتبعت
# للموديل كصور. وفيه حدود واضحة عشان الذاكرة على السيرفر تفضل خفيفة.
MAX_FILE_MB = 10
MAX_FILES = 3
MAX_TOTAL_MB = 15
MAX_PAGES = 50
MAX_FILE_CHARS = 60000     # أقصى نص بنبعته من ملف واحد
MAX_TOTAL_CHARS = 120000   # أقصى نص من كل الملفات مع بعض
SCANNED_PDF_CHARS = 40     # أقل من كده نص لكل صفحة يبقى الـ PDF صور مش نص

FILE_EXTS = ("pdf", "png", "jpg", "jpeg", "webp", "docx", "txt")
VISION_EXTS = ("png", "jpg", "jpeg", "webp")
FILE_MIME = {
    "pdf": "application/pdf",
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "webp": "image/webp",
}
FILE_LABEL = {
    "pdf": "PDF", "docx": "Word", "txt": "ملف نصي",
    "png": "صورة", "jpg": "صورة", "jpeg": "صورة", "webp": "صورة",
}

MSG_FILE_BIG = "الملف أكبر من ١٠ ميجا. اضغط الصور أو اعمل تصدير أصغر وابعته تاني."
MSG_FILE_MANY = "٣ ملفات في الرسالة الواحدة كفاية، ابعت الباقي في رسالة تانية."
MSG_FILE_TYPE = "النوع ده مش مدعوم. ابعت PDF، أو صورة (JPG/PNG)، أو Word (DOCX)، أو ملف نصي (TXT)."
MSG_FILE_OLD_WORD = "ملف Word القديم (.doc) مش مدعوم. افتحه واعمله حفظ بصيغة DOCX أو PDF وابعته تاني."
MSG_FILE_HEIC = "صور الآيفون بصيغة HEIC مش مدعومة. حوّلها JPG من إعدادات الكاميرا (Formats ← Most Compatible) وابعتها تاني."
MSG_FILE_PAGES = "الملف أطول من ٥٠ صفحة. ابعت الجزء اللي محتاجه (أول ٥٠ صفحة مثلًا) وأنا أقراه كله."
MSG_FILE_LOCKED = "الملف محمي بكلمة سر. شيل الحماية أو اعمله تصدير من جديد وابعته تاني."
MSG_FILE_BROKEN = "مش قادر أقرا الملف ده. جرّب تعمله تصدير تاني، أو ابعته صورة واضحة."
MSG_FILE_EMPTY = "الملف فاضي أو مفيهوش كلام أقدر أقراه. ابعته تاني أو ابعته صورة واضحة."
MSG_FILE_HEAVY = "الملف كبير على التحليل دلوقتي. ابعت جزء أصغر منه أو صورة أوضح وأنا أكمّل معاك."
MSG_FILE_BUSY = "التحليل واخد وقت أطول من المعتاد. استنى شوية وجرّب تاني، ولو الملف كبير ابعت جزء أصغر."
DEFAULT_FILE_QUESTION = "اقرا الملف ده وقولّي أهم اللي فيه."


class FileProblem(Exception):
    """مشكلة في الملف، ومعاها رسالة تتقال للطالب زي ما هي."""


def file_ext(name):
    name = str(name or "")
    return name.rsplit(".", 1)[-1].lower() if "." in name else ""


def file_size(size):
    if size >= 1024 * 1024:
        return f"{size / (1024 * 1024):.1f} ميجا"
    return f"{max(1, round(size / 1024))} كيلو"


def plain_text(data):
    """نص الملف: UTF-8 الأول، وبعدين ترميز ويندوز العربي، وبعدين اللي نقدر عليه."""
    for codec in ("utf-8-sig", "cp1256"):
        try:
            return data.decode(codec)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", "replace")


def docx_text(data):
    """نص ملف Word: بنقراه من جوه الملف نفسه من غير أي مكتبة زيادة."""
    with zipfile.ZipFile(io.BytesIO(data)) as book:
        xml = book.read("word/document.xml").decode("utf-8", "replace")
    xml = re.sub(r"</w:p>", "\n", xml)
    xml = re.sub(r"<w:tab[^>]*/>", "\t", xml)
    xml = re.sub(r"<w:br[^>]*/>", "\n", xml)
    return unescape(re.sub(r"<[^>]+>", "", xml))


def pdf_text(data):
    """(نص الملف, عدد الصفحات). بيرفع FileProblem لو الملف محمي أو مش مقروء."""
    if PdfReader is None:  # pragma: no cover - المكتبة موجودة في requirements
        raise FileProblem(MSG_FILE_BROKEN)
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            try:
                unlocked = reader.decrypt("")
            except Exception:
                unlocked = 0
            if not unlocked:
                raise FileProblem(MSG_FILE_LOCKED)
        pages = len(reader.pages)
        if pages > MAX_PAGES:
            return "", pages
        text = "\n".join((page.extract_text() or "") for page in reader.pages)
    except FileProblem:
        raise
    except Exception as error:
        log_error("pdf_failed", error)
        raise FileProblem(MSG_FILE_BROKEN) from error
    return text, pages


def read_upload(uploaded):
    """بيحوّل ملف الطالب لحاجة نقدر نبعتلها للموديل.

    بيرجّع (attachment, خطأ): واحد منهم بس بيكون فيه قيمة. النص بيتقرا عندنا،
    والصور بس هي اللي بتتحفظ بايتاتها عشان تتبعت للموديل كصور.
    """
    name = str(getattr(uploaded, "name", "") or "ملف").strip()
    ext = file_ext(name)
    data = uploaded.getvalue() if hasattr(uploaded, "getvalue") else b""
    if not data:
        return None, MSG_FILE_EMPTY
    if len(data) > MAX_FILE_MB * 1024 * 1024:
        return None, MSG_FILE_BIG
    if ext == "doc":
        return None, MSG_FILE_OLD_WORD
    if ext in ("heic", "heif"):
        return None, MSG_FILE_HEIC
    if ext not in FILE_EXTS:
        return None, MSG_FILE_TYPE

    item = {
        "name": name, "ext": ext, "size": len(data), "pages": 1,
        "mime": FILE_MIME.get(ext, ""), "text": "", "data": None, "scanned": False,
    }
    if ext in VISION_EXTS:
        item["data"] = data
        return item, None
    if ext == "pdf":
        try:
            text, pages = pdf_text(data)
        except FileProblem as problem:
            return None, str(problem)
        item["pages"] = pages
        if pages > MAX_PAGES:
            return None, MSG_FILE_PAGES
        text = text.strip()
        if len(text) < SCANNED_PDF_CHARS * max(1, pages):
            # PDF صور (سكانر): بنبعته للموديل كصور، مش نص
            item["scanned"] = True
            item["data"] = data
            return item, None
        item["text"] = text[:MAX_FILE_CHARS]
        return item, None

    try:
        text = docx_text(data) if ext == "docx" else plain_text(data)
    except Exception as error:
        log_error("file_read_failed", error)
        return None, MSG_FILE_BROKEN
    text = text.strip()
    if not text:
        return None, MSG_FILE_EMPTY
    item["text"] = text[:MAX_FILE_CHARS]
    return item, None


def collect_files(uploaded, existing=()):
    """بيضيف ملفات الرسالة على المرفقات، وبيرجّع (المرفقات, رسايل الخطأ)."""
    files = list(existing or ())
    errors = []
    total = sum(len(item.get("data") or b"") for item in files)
    for item in uploaded or ():
        if not hasattr(item, "getvalue"):
            continue  # ده ملف المستخدم شاله من الصندوق قبل الإرسال
        if len(files) >= MAX_FILES:
            if MSG_FILE_MANY not in errors:
                errors.append(MSG_FILE_MANY)
            break
        attachment, error = read_upload(item)
        if error:
            if error not in errors:
                errors.append(error)
            continue
        if any(old["name"] == attachment["name"] and old["size"] == attachment["size"]
               for old in files):
            continue
        if total + len(attachment.get("data") or b"") > MAX_TOTAL_MB * 1024 * 1024:
            if MSG_FILE_BIG not in errors:
                errors.append(MSG_FILE_BIG)
            continue
        total += len(attachment.get("data") or b"")
        files.append(attachment)
    return files, errors


def attachments_header(attachments):
    """سطر بيقول للموديل إيه الملفات اللي معاه، قبل ما يشوفها."""
    lines = []
    for item in attachments:
        if item.get("scanned"):
            label = "PDF ممسوح (صور)"
        else:
            label = FILE_LABEL.get(item["ext"], item["ext"].upper())
        extra = f" — {item['pages']} صفحة" if item.get("pages", 1) > 1 else ""
        lines.append(f"- {item['name']} ({label}{extra})")
    return "الملفات المرفقة مع الرسالة دي:\n" + "\n".join(lines)


def attachment_parts(attachments):
    """أجزاء الملفات اللي بتتبعت للموديل: نص جاهز، أو صورة هو بيقراها."""
    parts = []
    used = 0
    for item in attachments:
        if item.get("data"):
            parts.append(types.Part.from_bytes(data=item["data"], mime_type=item["mime"]))
            continue
        text = item.get("text") or ""
        if not text:
            continue
        if used + len(text) > MAX_TOTAL_CHARS:
            text = text[:max(0, MAX_TOTAL_CHARS - used)] + "\n[اتقص باقي الملف]"
        used += len(text)
        parts.append(types.Part.from_text(text=f"[محتوى الملف: {item['name']}]\n{text}"))
    return parts


# ===== 4. التصفح: بنجيب النتايج والصفحات بنفسنا من غير أي محرك بحث جوجل =====
MAX_REDIRECTS = 4
BLOCKED_SUFFIXES = (".localhost", ".local", ".internal", ".lan", ".home", ".corp")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """بنوقف التحويل التلقائي عشان نفحص كل وجهة بنفسنا قبل ما نفتحها."""

    def redirect_request(self, *args, **kwargs):
        return None


urllib.request.install_opener(urllib.request.build_opener(NoRedirect))


def ip_is_public(value):
    """True بس لو العنوان عام. بيرفض الداخلي والـ loopback والـ link-local والـ metadata."""
    try:
        address = ipaddress.ip_address(str(value).split("%")[0])
    except ValueError:
        return False
    if address.version == 6:
        # عناوين IPv4 جوه IPv6: ::ffff:a.b.c.d و 6to4 و NAT64
        embedded = address.ipv4_mapped
        if embedded is None and address in ipaddress.ip_network("64:ff9b::/96"):
            embedded = ipaddress.ip_address(int(address) & 0xFFFFFFFF)
        if embedded is None and address in ipaddress.ip_network("2002::/16"):
            embedded = ipaddress.ip_address((int(address) >> 80) & 0xFFFFFFFF)
        if embedded is not None:
            return ip_is_public(embedded)
    return address.is_global and not address.is_multicast


def is_public_url(url):
    """بنقبل http و https بس، على بورت عادي، ولأي موقع كل عناوينه عامة."""
    try:
        parts = urllib.parse.urlsplit((url or "").strip())
        host = (parts.hostname or "").lower().rstrip(".")
        port = parts.port
    except ValueError:
        return False
    if parts.scheme not in ("http", "https") or not host:
        return False
    if parts.username is not None or parts.password is not None:
        return False
    if port not in (None, 80, 443):
        return False
    if host == "localhost" or host.endswith(BLOCKED_SUFFIXES) or "." not in host and ":" not in host:
        return False
    try:
        found = socket.getaddrinfo(host, port or (443 if parts.scheme == "https" else 80),
                                   proto=socket.IPPROTO_TCP)
    except (OSError, UnicodeError):
        return False
    addresses = {item[4][0] for item in found}
    return bool(addresses) and all(ip_is_public(item) for item in addresses)


def http_get(url, data=None, timeout=NET_TIMEOUT, user_agent=BROWSER_UA):
    """طلب واحد للنت. بيرجع (كود الحالة، البايتات، الترميز).

    كل وجهة (حتى بعد التحويلات) لازم تعدّي فحص العنوان العام، والتحويلات محدودة.
    """
    body = urllib.parse.urlencode(data).encode("utf-8") if data else None
    for _ in range(MAX_REDIRECTS + 1):
        if not is_public_url(url):
            return 0, b"", "utf-8"
        request = urllib.request.Request(url, data=body, headers={
            "User-Agent": user_agent,
            "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
            "Accept-Language": "ar,en;q=0.8",
        })
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                charset = response.headers.get_content_charset() or "utf-8"
                return response.status, response.read(2_000_000), charset
        except urllib.error.HTTPError as error:
            location = error.headers.get("Location") if error.headers else None
            if error.code in (301, 302, 303, 307, 308) and location:
                url = urllib.parse.urljoin(url, location)
                body = None
                continue
            return error.code, b"", "utf-8"
    return 0, b"", "utf-8"   # تحويلات كتير زيادة


def decode_page(raw, charset):
    """بنحوّل البايتات لنص، وبنجرب أكتر من ترميز لو الأول مش مظبوط."""
    for coding in (charset, "utf-8", "cp1256"):
        if not coding:
            continue
        try:
            return raw.decode(coding, "replace")
        except LookupError:
            continue
    return raw.decode("utf-8", "replace")


def clean_text(fragment):
    """بيشيل التاجات والمسافات الزيادة من جزء HTML.

    مرتين: بعض المصادر (زي موجز جوجل نيوز) بتبعت الوصف متشفّر، فالتاج بيبان
    كنص إلا لو فكّينا التشفير الأول وبعدين شيلنا التاج.
    """
    text = unescape(re.sub(r"<[^>]+>", " ", fragment))
    text = unescape(re.sub(r"<[^>]+>", " ", text))
    return re.sub(r"\s+", " ", text).strip()


class TextReader(HTMLParser):
    """بيمشي على صفحة HTML ويجمع الكلام بس، من غير سكريبت ولا ستايل."""

    BLOCKS = {
        "p", "div", "br", "li", "tr", "td", "section", "article",
        "header", "footer", "h1", "h2", "h3", "h4", "h5", "h6",
    }
    SKIP = {"script", "style", "noscript", "svg", "template", "iframe",
            "nav", "aside", "form", "button", "select"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.title = ""
        self._skip = 0
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self._skip += 1
        if tag == "title":
            self._in_title = True
        if tag in self.BLOCKS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self._skip:
            self._skip -= 1
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._skip:
            return
        if self._in_title:
            self.title += data
            return
        self.parts.append(data)


def page_text(html, limit=PAGE_CHARS):
    """بيرجع (نص الصفحة اللي الموديل هيقراه، عنوان الصفحة)."""
    reader = TextReader()
    try:
        reader.feed(html)
    except Exception:
        pass
    lines = []
    for line in "".join(reader.parts).splitlines():
        line = re.sub(r"\s+", " ", line).strip()
        if line:
            lines.append(line)
    return "\n".join(lines)[:limit], reader.title.strip()


def search_searxng(query):
    """بحث من نسخة SearXNG عامة، ودي أكتر حاجة بتشتغل من سيرفر الاستضافة.

    محركات كتير بترفض IP السيرفر (DuckDuckGo بيرجّع صفحة تحقق، Bing بيرجّع نتايج
    مش بتاعة السؤال، Mojeek وEcosia وBrave بيرجّعوا 403/429)، والنسخة دي بترجّع
    نتايج حقيقية للسؤال. لو نسخة وقفت بنجرّب اللي بعدها.
    """
    for host in SEARX_HOSTS:
        url = f"https://{host}/search?" + urllib.parse.urlencode({"q": query})
        status, raw, charset = http_get(url, timeout=SEARCH_TIMEOUT)
        if status != 200 or not raw:
            continue
        results = parse_searx(decode_page(raw, charset))
        if results:
            return results
    return []


def parse_searx(html):
    """من صفحة نتايج SearXNG: العنوان واللينك والمقتطف لكل نتيجة."""
    results = []
    for block in re.split(r'<article class="result', html)[1:]:
        anchor = re.search(r'<a\b([^>]*class="[^"]*result__a[^"]*"[^>]*)>(.*?)</a>', block, re.S)
        if not anchor:
            continue
        href = re.search(r'href="([^"]+)"', anchor.group(1))
        if not href:
            continue
        link = unescape(href.group(1)).strip()
        if not link.startswith("http"):
            continue
        snippet = re.search(r'<p[^>]*class="[^"]*result__snippet[^"]*"[^>]*>(.*?)</p>', block, re.S)
        results.append({
            "title": clean_text(anchor.group(2)) or link,
            "url": link,
            "snippet": clean_text(snippet.group(1)) if snippet else "",
        })
    return results


def search_mwmbl(query):
    """بحث في فهرس Mwmbl المفتوح (من غير مفتاح ولا تسجيل)."""
    url = "https://api.mwmbl.org/api/v1/search/?" + urllib.parse.urlencode({"s": query})
    status, raw, charset = http_get(url, timeout=SEARCH_TIMEOUT)
    if status != 200 or not raw:
        return []
    try:
        found = json.loads(decode_page(raw, charset))
    except Exception as error:
        log_error("mwmbl_failed", error)
        return []
    results = []
    for item in found if isinstance(found, list) else []:
        if not isinstance(item, dict):
            continue
        link = str(item.get("url") or "").strip()
        if not link.startswith("http"):
            continue
        results.append({
            "title": mwmbl_text(item.get("title")) or link,
            "url": link,
            "snippet": mwmbl_text(item.get("extract")),
        })
    return results


def mwmbl_text(field):
    """Mwmbl بيرجّع العنوان والمقتطف أجزاء، وكل جزء معلّم لو مطابق لكلمة البحث."""
    if isinstance(field, str):
        return clean_text(field)
    if isinstance(field, list):
        return clean_text("".join(
            str(part.get("value", "")) for part in field if isinstance(part, dict)
        ))
    return ""


def news_target(url):
    """لينك خبر Bing بيبقى تحويلة، واللينك الحقيقي جوّه الباراميتر url."""
    parts = urllib.parse.urlsplit(url)
    if "bing.com" not in (parts.hostname or "") or "apiclick" not in parts.path:
        return ""
    target = urllib.parse.parse_qs(parts.query).get("url", [""])[0]
    return target if target.startswith("http") else ""


def parse_rss(html, source=""):
    """من موجز RSS: العنوان واللينك والمقتطف لكل خبر."""
    results = []
    for item in re.findall(r"<item>(.*?)</item>", html, re.S):
        title = re.search(r"<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", item, re.S)
        link = re.search(r"<link>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</link>", item, re.S)
        if not title or not link:
            continue
        url = unescape(link.group(1)).strip()
        if not url.startswith("http"):
            continue
        description = re.search(r"<description>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</description>", item, re.S)
        publisher = re.search(r"<source[^>]*>(.*?)</source>", item, re.S)
        snippet = clean_text(description.group(1)) if description else ""
        name = clean_text(publisher.group(1)) if publisher else source
        real = news_target(url)
        title_text = clean_text(title.group(1)) or url
        if snippet and title_text[:30] in snippet:
            # في موجز جوجل نيوز الوصف بيبقى عنوان الخبر نفسه، فبنستبدله باسم المصدر
            snippet = name or snippet
        elif name and name not in snippet:
            snippet = (name + ": " + snippet).strip(": ")
        results.append({
            "title": title_text,
            "url": real or url,
            # لينك الخبر لو فضل تحويلة مش صفحة، بنعتمد على العنوان والمقتطف
            # بدل ما نضيّع وقت في فتحه.
            "snippet_only": not real,
            "snippet": snippet,
        })
    return results


def search_google_news(query, limit=6):
    """عناوين الأخبار من موجز جوجل نيوز بالعربي (مصر)."""
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode({
        "q": query, "hl": "ar", "gl": "EG", "ceid": "EG:ar",
    })
    status, raw, charset = http_get(url, timeout=SEARCH_TIMEOUT)
    if status != 200 or not raw:
        return []
    return parse_rss(decode_page(raw, charset))[:limit]


def search_bing_news(query, limit=6):
    """عناوين الأخبار من موجز Bing للأخبار."""
    url = "https://www.bing.com/news/search?" + urllib.parse.urlencode({
        "q": query, "format": "RSS",
    })
    status, raw, charset = http_get(url, timeout=SEARCH_TIMEOUT)
    if status != 200 or not raw:
        return []
    return parse_rss(decode_page(raw, charset))[:limit]


def search_wikipedia(query, limit=3):
    """آخر حل: موسوعة ويكيبيديا (عربي الأول وبعدين إنجليزي)."""
    for lang in ("ar", "en"):
        api = f"https://{lang}.wikipedia.org/w/api.php?" + urllib.parse.urlencode({
            "action": "query", "list": "search", "srsearch": query,
            "format": "json", "srlimit": limit,
        })
        status, raw, charset = http_get(api, timeout=SEARCH_TIMEOUT, user_agent=WIKI_UA)
        if status != 200 or not raw:
            continue
        try:
            found = json.loads(decode_page(raw, charset))["query"]["search"]
        except Exception:
            continue
        results = [{
            "title": item["title"],
            "url": f"https://{lang}.wikipedia.org/wiki/" + urllib.parse.quote(item["title"].replace(" ", "_")),
            "snippet": clean_text(item.get("snippet", "")),
        } for item in found]
        if results:
            return results
    return []


AR_TASHKEEL = re.compile(r"[\u064B-\u0652\u0670\u0640]")


def normalize_ar(text):
    """بنوحّد شكل الكلام العربي قبل المقارنة: من غير تشكيل، و"ال" مش بتفرق،
    و(أ إ آ) كلهم ألف، و(ة/ه) و(ى/ي) واحد. من غير كده النتيجة الصح بتتشال
    لأن "الذهب" مش بتساوي "ذهب" في المقارنة الحرفية."""
    text = AR_TASHKEEL.sub("", (text or "").lower())
    for source, target in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ى", "ي"),
                           ("ة", "ه"), ("ؤ", "و"), ("ئ", "ي")):
        text = text.replace(source, target)
    words = []
    for word in re.split(r"\W+", text):
        if not word:
            continue
        if word.startswith("ال") and len(word) > 3:
            word = word[2:]
        words.append(word)
    return words


def relevant_results(results, query):
    """بنشيل النتايج اللي ملهاش علاقة بالسؤال خالص."""
    words = [word for word in normalize_ar(query) if len(word) >= 3]
    if not words:
        return results
    need = min(2, len(words))   # لازم كلمتين على الأقل من السؤال يظهروا في النتيجة
    good = []
    for item in results:
        haystack = " ".join(normalize_ar(item["title"] + " " + item["snippet"]))
        if sum(word in haystack for word in words) >= need:
            good.append(item)
    return good


FILLER_WORDS = {
    "ايه", "إيه", "هو", "هي", "ده", "دي", "دا", "لو", "سمحت", "ممكن", "عايز", "عايزة",
    "قولي", "قوللي", "عرفني", "اعرف", "أعرف", "يا", "رفاعي", "من", "فضلك", "تقدر",
    "please", "tell", "me", "what", "is", "the",
}
TRUSTED_SUFFIXES = (".gov", ".edu", ".gov.eg", ".edu.eg", ".int", ".org.eg")
TRUSTED_HOSTS = (
    "reuters.com", "apnews.com", "bbc.com", "aljazeera.net", "aljazeera.com", "who.int", "un.org",
)
ENCYCLOPEDIAS = ("wikipedia.org", "britannica.com")   # كويسة للمعلومة الثابتة بس، مش للأسعار والأخبار


def clean_query(question):
    """بنحوّل السؤال لكلمات بحث: من غير حشو وعلامات، ولو السؤال عن حاجة حالية بنزود السنة."""
    words = [w for w in re.split(r"[\s؟?!.,،:;\"'()]+", question) if w]
    kept = [w for w in words if w.lower() not in FILLER_WORDS]
    query = " ".join(kept or words)[:200]
    year = str(datetime.now(CAIRO).year)
    if needs_fresh_info(question) and year not in query:
        query += " " + year
    return query


AR_DATE_RE = re.compile(r"(\d{1,2})\s*(" + "|".join(MONTHS) + r")\s*(20\d{2})?")
ISO_DATE_RE = re.compile(r"(20\d{2})-(\d{1,2})-(\d{1,2})")
SHORT_DATE_RE = re.compile(r"(\d{1,2})[-/](\d{1,2})[-/](20\d{2})")


def item_date(item):
    """تاريخ نشر النتيجة لو مكتوب في العنوان أو المقتطف، وإلا None.

    بنستخدمه عشان نفضّل نتيجة النهارده على مقال قديم، ونقول للموديل إن
    الرقم اللي في المقال القديم مش بتاع النهارده.
    """
    text = (item.get("title") or "") + " " + (item.get("snippet") or "")
    today = datetime.now(CAIRO).date()
    match = ISO_DATE_RE.search(text)
    if match:
        year, month, day = (int(part) for part in match.groups())
    else:
        match = SHORT_DATE_RE.search(text)
        if match:
            day, month, year = (int(part) for part in match.groups())
        else:
            match = AR_DATE_RE.search(text)
            if not match:
                return None
            day, month_name, year = match.groups()
            day, month = int(day), MONTHS.index(month_name) + 1
            year = int(year) if year else today.year
    try:
        found = datetime(year, month, day).date()
    except ValueError:
        return None
    if found.year < 2000 or found > today:
        return None
    return found


def item_age(item, today=None):
    """النتيجة عمرها كام يوم، أو None لو تاريخها مش معروف."""
    date = item_date(item)
    if not date:
        return None
    return ((today or datetime.now(CAIRO).date()) - date).days


def recency_bonus(item, today):
    """بونص للنتيجة الحديثة، وعقوبة للقديمة، عشان الترتيب يفضّل النهارده."""
    age = item_age(item, today)
    if age is None:
        return 0
    if age <= 0:
        return 3
    if age <= 2:
        return 1.5
    if age <= 7:
        return 0
    return -2


def url_key(url):
    """مفتاح بيخلي نفس الصفحة بلينكات مختلفة شوية تتحسب مرة واحدة."""
    parts = urllib.parse.urlsplit(url.strip())
    host = (parts.hostname or "").lower()
    if host.startswith("www.") or host.startswith("m."):
        host = host.split(".", 1)[1]
    return host + parts.path.rstrip("/").lower()


def authority(url, fresh=False):
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    if not fresh and any(host == h or host.endswith("." + h) for h in ENCYCLOPEDIAS):
        return 2
    if any(host == h or host.endswith("." + h) for h in TRUSTED_HOSTS):
        return 2
    return 1 if host.endswith(TRUSTED_SUFFIXES) else 0


def merge_results(groups, limit=SEARCH_RESULTS, fresh=False):
    """بيدمج نتايج كذا محرك: بيشيل المكرر، بيفضّل المواقع الموثوقة، وأقصى نتيجتين من كل موقع."""
    seen, merged = set(), []
    for rank_in_group, group in enumerate(zip(*[g + [None] * (max(map(len, groups)) - len(g)) for g in groups])):
        for item in group:
            if item and url_key(item["url"]) not in seen:
                seen.add(url_key(item["url"]))
                merged.append((rank_in_group, item))
    today = datetime.now(CAIRO).date()
    if fresh:
        # فيه نتايج من يومين لتحت؟ يبقى المقالات القديمة مش هنبعتاها للموديل
        # عشان ميقولش رقم قديم على إنه بتاع النهارده.
        if any(item_age(item, today) is not None and item_age(item, today) <= 2
               for _, item in merged):
            merged = [(rank, item) for rank, item in merged
                      if item_age(item, today) is None or item_age(item, today) <= 7]
    merged.sort(key=lambda pair: (pair[0] - authority(pair[1]["url"], fresh) * 1.5
                                  - recency_bonus(pair[1], today)))
    per_host, final = {}, []
    for _, item in merged:
        host = (urllib.parse.urlsplit(item["url"]).hostname or "").lower()
        if per_host.get(host, 0) >= 2:
            continue
        per_host[host] = per_host.get(host, 0) + 1
        final.append(item)
    return final[:limit]


def run_engine(engine, query):
    """بينفّذ مصدر بحث واحد. لو المصدر وقع بنرجّع فاضي ونكمّل على اللي بعده."""
    try:
        results = engine(query)
    except Exception as error:
        log_error("search_source_failed", error)
        return []
    return relevant_results(results, query)


def web_search(query):
    """بيدوّر في أكتر من مصدر مع بعض (من غير جوجل) ويدمج النتايج من غير تكرار.

    المصادر دي هي اللي بترجّع نتايج فعلية من سيرفر استضافة (IP داتا سنتر):
    نسخة SearXNG عامة، فهرس Mwmbl المفتوح، وموجزات أخبار عربي لو السؤال محتاج
    معلومة حالية. أي مصدر بيرفض أو بيقع بيسيب مكانه للي بعده.
    """
    query = (query or "").strip()
    if not query:
        return []
    fresh = needs_fresh_info(query)
    engines = [search_searxng, search_mwmbl]
    if fresh:
        engines += [search_google_news, search_bing_news]
    with ThreadPoolExecutor(max_workers=len(engines)) as pool:
        futures = [pool.submit(run_engine, engine, query) for engine in engines]
        groups = [future.result() for future in futures]
    results = merge_results([group for group in groups if group], fresh=fresh)
    if len(results) < 2 and not fresh:   # الموسوعة مش مصدر أسعار ولا أخبار
        wiki = run_engine(search_wikipedia, query)
        results = merge_results([group for group in (results, wiki) if group])
    return results


def read_with_reader(url):
    """قارئ خارجي بسيط بيفتح الصفحات اللي بتمنع القراءة المباشرة."""
    if not is_public_url(url):
        return "", ""   # القارئ الخارجي ميشوفش غير المواقع العامة
    status, raw, charset = http_get("https://r.jina.ai/" + url, timeout=20)
    if status != 200 or not raw:
        return "", ""
    text = decode_page(raw, charset)
    title = ""
    match = re.search(r"^Title:\s*(.+)$", text, re.M)
    if match:
        title = match.group(1).strip()
    body = text.split("Markdown Content:", 1)[-1]
    return re.sub(r"\n{3,}", "\n\n", body).strip()[:PAGE_CHARS], title


def read_from_archive(url):
    """طريقة تانية لقراية الصفحات اللي بتمنع الجلب العادي: آخر نسخة محفوظة في أرشيف الإنترنت."""
    if not is_public_url(url):
        return "", ""
    api = "https://archive.org/wayback/available?" + urllib.parse.urlencode({"url": url})
    status, raw, charset = http_get(api, timeout=6)
    if status != 200 or not raw:
        return "", ""
    try:
        closest = json.loads(decode_page(raw, charset))["archived_snapshots"]["closest"]
        snapshot, stamp = closest["url"], closest["timestamp"]
    except Exception:
        return "", ""
    status, raw, charset = http_get(snapshot, timeout=8)
    if status != 200 or not raw:
        return "", ""
    text, title = page_text(decode_page(raw, charset))
    if not text:
        return "", ""
    note = f"[نسخة محفوظة من الأرشيف بتاريخ {stamp[:4]}-{stamp[4:6]}-{stamp[6:8]}، ممكن تكون قديمة]\n"
    return note + text, title


def fetch_page(url):
    """بيفتح لينك ويقرا نص الصفحة. بيرجع dict أو None لو مش راضي يفتح."""
    url = (url or "").strip()
    try:
        if not is_public_url(url):
            return None
        status, raw, charset = http_get(url, timeout=8)
        text, title = "", ""
        if status == 200 and raw:
            text, title = page_text(decode_page(raw, charset))
        for fallback in (read_with_reader, read_from_archive):
            if len(text) >= 200:
                break
            # صفحات كتير بتمنع القراءة المباشرة أو بتعتمد على جافاسكريبت
            other_text, other_title = fallback(url)
            if len(other_text) > len(text):
                text, title = other_text, other_title or title
    except Exception as error:
        # أي عطل في الشبكة أو في الصفحة نفسها: بنسجّله ونكمّل كأن الصفحة مش راضية تفتح
        log_error("page_failed", error)
        return None
    if len(text) < 120:
        return None
    return {"url": url, "title": title or url, "text": text}


@st.cache_data(show_spinner=False, ttl=PAGE_CACHE_SECONDS, max_entries=100)
def cached_page(url):
    """كاش قصير للصفحات عشان نفس الصفحة متتجابش تاني كل مرة. الفشل مش بيتخزن."""
    page = fetch_page(url)
    if page is None:
        raise LookupError(url)
    return page


def read_page(url):
    try:
        return cached_page(url)
    except Exception:
        return None


def read_pages(results, count=READ_PAGES, deadline=READ_DEADLINE):
    """بيقرا أول صفحات من النتايج بالتوازي. بيكمّل أول ما تتقري صفحتين كويسين أو الوقت يخلص،
    والصفحة البطيئة بتتساب."""
    # نتايج الأخبار لينكاتها تحويلات مش صفحات، فمش بنضيّع وقت في فتحها
    urls = [item["url"] for item in results if not item.get("snippet_only")][:count]
    pool = ThreadPoolExecutor(max_workers=max(1, len(urls)))
    pending = {pool.submit(read_page, url): url for url in urls}
    pages, end = [], time.monotonic() + deadline
    try:
        while pending and time.monotonic() < end:
            done, _ = wait(pending, timeout=end - time.monotonic(), return_when=FIRST_COMPLETED)
            if not done:
                break
            for future in done:
                pending.pop(future)
                try:
                    page = future.result()
                except Exception as error:
                    log_error("page_failed", error)
                    page = None
                if page and len(page["text"]) >= GOOD_PAGE_CHARS:
                    pages.append(page)
            if len(pages) >= ENOUGH_PAGES:
                break
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    order = {url: number for number, url in enumerate(urls)}
    return sorted(pages, key=lambda page: order.get(page["url"], 99))


def search_and_read(query):
    """بحث + قراية أهم الصفحات. بيرجع (نص للموديل، النتايج، الصفحات اللي اتقرت)."""
    try:
        results = web_search(query)
    except Exception as error:
        # البحث نفسه وقع: بنرجّع مفيش نتايج بدل ما السؤال كله يفشل
        log_error("search_failed", error)
        return "", [], []
    if not results:
        return "", [], []
    pages = read_pages(results)
    text = format_results(results)
    if pages:
        text += "\n\nنص الصفحات اللي اتقرت (اعتمد عليه مش على المقتطفات):\n"
        for page in pages:
            text += f'\n--- {page["title"]}\n{page["url"]}\n{page["text"][:PER_PAGE_CHARS]}\n'
    return text, results, pages


def search_for(question, sources):
    """بندور بنفسنا على السؤال ونجهّز النص اللي الموديل هيقراه.

    بيرجع (نص للموديل، النتايج، الصفحات). لو البحث وقع بنرجّع فاضي بدل ما السؤال يفشل.
    """
    try:
        found, results, pages = search_and_read(clean_query(question))
    except Exception as error:
        log_error("search_failed", error)
        return "", [], []
    for item in results:
        sources.setdefault(item["url"], item["title"])
    for page in pages:
        sources[page["url"]] = page["title"]
    return found, results, pages


def question_with_results(question, found):
    """سؤال المستخدم + نتايج البحث في نفس الرسالة.

    بنبعته في دور واحد بس (مش رسالة زيادة بعد السؤال) عشان الحوار يفضل نضيف.
    """
    return types.Content(role="user", parts=[types.Part.from_text(
        text=question
             + "\n\nدي نتايج بحث حديثة من النت مع نص أهم الصفحات. اقراها وجاوب منها على طول:\n\n"
             + found
    )])


def format_results(results):
    """بنرتّب نتايج البحث في نص مفهوم للموديل، ومعاها تاريخ النشر."""
    lines = []
    today = datetime.now(CAIRO).date()
    for number, item in enumerate(results, start=1):
        head = f'{number}. {item["title"]}'
        # لينكات الأخبار اللي مش صفحات مش بنبعتاها، المصدر مذكور في المقتطف
        if not item.get("snippet_only"):
            head += "\n" + item["url"]
        date = item_date(item)
        if date and date < today:
            # تاريخ قديم بيظهر جنب النتيجة، فالموديل ميقولش الرقم ده على إنه النهارده
            head += f" (منشور {date.day} {MONTHS[date.month - 1]})"
        lines.append(head + "\n" + item["snippet"])
    return "\n\n".join(lines)


# ===== 4.5 الأرقام الحية: أسعار وعملات وطقس من مصادر بيانات مباشرة =====
# أسئلة زي "سعر الذهب النهارده" أو "الطقس في القاهرة" كانت بتتعامل زي أي سؤال
# بحث: بندوّر في الأخبار ونقرا الصفحات. لكن الصفحة اللي بتطلع بتكون أحيانًا
# قديمة أو من غير الرقم نفسه، فالموديل كان بيقول إنه مش قادر يتأكد، وكمان
# الاستنى كان ٨ ثواني. المصادر دي بترجّع الرقم بنفسه في أقل من ثانية، فالإجابة
# بتطلع دقيقة وبسرعة ومن غير أي استهلاك لحد جوجل.
LIVE_API_TIMEOUT = 4
GOLD_API = "https://api.gold-api.com/price/"
FX_API = "https://open.er-api.com/v6/latest/USD"
CRYPTO_API = ("https://api.coingecko.com/api/v3/simple/price"
              "?ids=bitcoin,ethereum&vs_currencies=usd")
WEATHER_API = "https://api.open-meteo.com/v1/forecast"
OUNCE_GRAMS = 31.1034768

# المدن اللي بنعرف إحداثياتها، عشان سؤال الطقس يبقى دقيق من غير بحث
CITY_COORDS = {
    "القاهرة": (30.0444, 31.2357), "القاهره": (30.0444, 31.2357),
    "الجيزة": (30.0131, 31.2089), "الجيزه": (30.0131, 31.2089),
    "الإسكندرية": (31.2001, 29.9187), "الاسكندرية": (31.2001, 29.9187),
    "اسكندرية": (31.2001, 29.9187), "المنصورة": (31.0409, 31.3785),
    "طنطا": (30.7865, 31.0004), "المنيا": (28.1099, 30.7503),
    "أسيوط": (27.1809, 31.1837), "اسيوط": (27.1809, 31.1837),
    "أسوان": (24.0889, 32.8998), "اسوان": (24.0889, 32.8998),
    "الأقصر": (25.6872, 32.6396), "الاقصر": (25.6872, 32.6396),
    "بورسعيد": (31.2653, 32.3019), "السويس": (29.9668, 32.5498),
    "الإسماعيلية": (30.5965, 32.2715), "دمياط": (31.4165, 31.8133),
    "شرم الشيخ": (27.9158, 34.3300), "الغردقة": (27.2579, 33.8116),
    "مرسى مطروح": (31.3543, 27.2373),
}
WEATHER_TEXT = {
    0: "سما صافية", 1: "صافي غالبًا", 2: "غيوم متفرقة", 3: "غيوم", 45: "شبورة",
    48: "شبورة متجمدة", 51: "رذاذ خفيف", 53: "رذاذ", 55: "رذاذ كثيف",
    61: "مطر خفيف", 63: "مطر", 65: "مطر غزير", 66: "مطر متجمد", 67: "مطر متجمد غزير",
    71: "تلج خفيف", 73: "تلج", 75: "تلج كثيف", 77: "حبيبات تلج",
    80: "زخات مطر خفيفة", 81: "زخات مطر", 82: "زخات مطر غزيرة",
    85: "زخات تلج", 86: "زخات تلج كثيفة", 95: "رعد وبرق",
    96: "رعد وبرق مع تلج", 99: "رعد وبرق شديد",
}

# كلمات كل نوع: بنعرف منها إيه الأرقام اللي السؤال عايزها
LIVE_KIND_WORDS = {
    "gold": ("ذهب", "الدهب", "دهب", "gold", "فضة", "فضه", "silver", "أونصة", "اونصة", "ounce"),
    "fx": ("دولار", "يورو", "ريال", "درهم", "دينار", "استرليني", "عملة", "عملات",
           "صرف", "dollar", "euro", "usd", "eur", "ريال سعودي"),
    "crypto": ("بيتكوين", "بتكوين", "ايثيريوم", "إيثيريوم", "bitcoin", "btc",
               "ethereum", "eth", "crypto", "عملة رقمية", "عملات رقمية"),
    "weather": ("طقس", "الجو", "حرارة", "درجة الحرارة", "مطر", "weather", "temperature"),
    "time": ("الساعة كام", "الساعه كام", "كام الساعة", "كام الساعه", "الوقت دلوقتي",
             "تاريخ النهارده", "تاريخ اليوم", "what time", "today's date"),
}
# سؤال شرح مش سؤال رقم: لو فيه واحدة من دي بنسيبها للبحث والموديل
LIVE_EXPLAIN_WORDS = (
    "ليه", "إزاي", "ازاي", "اشرح", "اشرحي", "يعني إيه", "يعني ايه", "الفرق بين",
    "قصة", "معلومات عن", "تاريخ الذهب", "why", "how to", "explain",
)
LIVE_PRICE_CUES = (
    "سعر", "أسعار", "اسعار", "بكام", "كام", "النهارده", "النهاردة", "دلوقتي",
    "الآن", "الان", "حالا", "price", "rate", "cost",
)
CURRENCY_LABELS = {
    "EGP": "الدولار", "EUR": "اليورو", "SAR": "الريال السعودي",
    "AED": "الدرهم الإماراتي", "GBP": "الجنيه الاسترليني",
    "KWD": "الدينار الكويتي", "QAR": "الريال القطري", "JOD": "الدينار الأردني",
}


def http_json(url, timeout=LIVE_API_TIMEOUT):
    """بنجيب JSON من مصدر بيانات. أي عطل بيرجّع None بدل ما يوقف الرد."""
    try:
        status, raw, charset = http_get(url, timeout=timeout)
        if status != 200 or not raw:
            return None
        return json.loads(raw.decode(charset or "utf-8", "replace"))
    except Exception as error:
        log_error("live_source_failed", error)
        return None


def fmt_num(value, digits=0):
    """رقم مقروء: 3,657.75 بدل 3657.7500001."""
    return f"{value:,.{digits}f}"


def live_kinds(question):
    """بيرجّع أنواع الأرقام اللي السؤال عايزها، أو مجموعة فاضية لو مش سؤال رقم."""
    text = (question or "").lower()
    if not text.strip():
        return set()
    if any(word in text for word in LIVE_EXPLAIN_WORDS):
        return set()
    # سؤال عن سنة قديمة مش سؤال عن النهارده
    year = str(datetime.now(CAIRO).year)
    for match in re.finditer(r"\b(19\d{2}|20\d{2})\b", text):
        if match.group(1) != year:
            return set()
    kinds = {kind for kind, words in LIVE_KIND_WORDS.items()
             if any(word in text for word in words)}
    if not kinds:
        return set()
    if "time" in kinds:
        return {"time"}
    if "weather" in kinds or any(word in text for word in LIVE_PRICE_CUES):
        return kinds
    return set()


def pick_city(question):
    """بيختار المدينة من السؤال، والقاهرة لو مفيش مدينة معروفة."""
    text = question or ""
    for name in sorted(CITY_COORDS, key=len, reverse=True):
        if name in text:
            return name, CITY_COORDS[name]
    return "القاهرة", CITY_COORDS["القاهرة"]


def gold_quote():
    data = http_json(GOLD_API + "XAU")
    if not data or not data.get("price"):
        return None
    return {"usd_oz": float(data["price"]), "updated": str(data.get("updatedAt") or "")}


def silver_quote():
    data = http_json(GOLD_API + "XAG")
    if not data or not data.get("price"):
        return None
    return float(data["price"])


def fx_rates():
    data = http_json(FX_API)
    if not data or data.get("result") != "success":
        return None
    return data.get("rates") or None


def crypto_quote():
    return http_json(CRYPTO_API)


def weather_quote(question):
    city, (lat, lon) = pick_city(question)
    url = (f"{WEATHER_API}?latitude={lat}&longitude={lon}"
           "&current=temperature_2m,weather_code,wind_speed_10m"
           "&daily=temperature_2m_max,temperature_2m_min"
           "&timezone=Africa%2FCairo&forecast_days=1")
    data = http_json(url)
    if not data or not data.get("current"):
        return None
    return {"city": city, "current": data["current"], "daily": data.get("daily") or {}}


def live_numbers_answer(question):
    """إجابة فورية من مصادر بيانات مباشرة، أو None لو السؤال مش من النوع ده."""
    kinds = live_kinds(question)
    if not kinds:
        return None
    if kinds == {"time"}:
        now = datetime.now(CAIRO)
        return (f"الساعة دلوقتي {format_reply_time(now, include_year=True)} بتوقيت القاهرة.",
                ())
    data = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = {}
        wants_silver = any(word in question.lower() for word in ("فضة", "فضه", "silver"))
        if "gold" in kinds:
            jobs["gold"] = pool.submit(gold_quote)
            if wants_silver:
                jobs["silver"] = pool.submit(silver_quote)
        if "fx" in kinds or "gold" in kinds:
            jobs["fx"] = pool.submit(fx_rates)
        if "crypto" in kinds:
            jobs["crypto"] = pool.submit(crypto_quote)
        if "weather" in kinds:
            jobs["weather"] = pool.submit(weather_quote, question)
        for name, job in jobs.items():
            try:
                data[name] = job.result()
            except Exception as error:
                log_error("live_source_failed", error)
                data[name] = None
    lines, sources = [], []
    gold, fx = data.get("gold"), data.get("fx") or {}
    egp = fx.get("EGP")
    if gold:
        lines.append(f"• الذهب عالميًا: الأونصة {fmt_num(gold['usd_oz'], 2)} دولار.")
        if egp:
            gram24 = gold["usd_oz"] / OUNCE_GRAMS * egp
            lines.append(f"• بالجنيه: الجرام عيار 24 حوالي {fmt_num(gram24)} جنيه، "
                         f"وعيار 21 حوالي {fmt_num(gram24 * 0.875)} جنيه.")
            lines.append(f"• الأرقام بالجنيه محسوبة من سعر الأونصة العالمي وسعر الدولار "
                         f"({fmt_num(egp, 2)})، من غير مصنعية ولا هامش الصاغة، "
                         "فسعر السوق المحلي بيزيد شوية.")
        sources.append(("سعر الذهب والفضة العالمي (Gold API)", "https://gold-api.com"))
    silver = data.get("silver")
    if silver:
        lines.append(f"• الفضة عالميًا: الأونصة {fmt_num(silver, 2)} دولار.")
    if fx and "fx" in kinds:
        if egp:
            lines.append(f"• الدولار: {fmt_num(egp, 2)} جنيه (سعر مرجعي، البنوك بتفرق حاجات بسيطة).")
            wanted = [code for code in ("EUR", "SAR", "AED", "GBP", "KWD", "QAR", "JOD")
                      if code in fx and CURRENCY_LABELS[code].split()[0] in question]
            for code in wanted:
                lines.append(f"• {CURRENCY_LABELS[code]}: {fmt_num(egp / fx[code], 2)} جنيه.")
            sources.append(("أسعار العملات (ExchangeRate-API)", "https://www.exchangerate-api.com"))
    crypto = data.get("crypto") or {}
    if crypto.get("bitcoin") or crypto.get("ethereum"):
        text = question.lower()
        generic = any(word in text for word in ("عملة رقمية", "عملات رقمية", "crypto", "كوين"))
        if crypto.get("bitcoin") and (generic or "بيتكوين" in text or "بتكوين" in text
                                      or "btc" in text or "bitcoin" in text):
            lines.append(f"• البيتكوين: {fmt_num(crypto['bitcoin']['usd'])} دولار.")
        if crypto.get("ethereum") and (generic or "ايثيريوم" in text or "إيثيريوم" in text
                                       or "eth" in text or "ethereum" in text):
            lines.append(f"• الإيثيريوم: {fmt_num(crypto['ethereum']['usd'], 2)} دولار.")
        sources.append(("أسعار العملات الرقمية (CoinGecko)", "https://www.coingecko.com"))
    weather = data.get("weather")
    if weather:
        current, daily = weather["current"], weather["daily"]
        temp = current.get("temperature_2m")
        desc = WEATHER_TEXT.get(int(current.get("weather_code") or 0), "")
        line = f"• الطقس في {weather['city']} دلوقتي: {fmt_num(temp, 1)}°"
        lines.append(line + (f"، {desc}." if desc else "."))
        high = (daily.get("temperature_2m_max") or [None])[0]
        low = (daily.get("temperature_2m_min") or [None])[0]
        if high is not None and low is not None:
            lines.append(f"• النهاردة: من {fmt_num(low)}° لـ {fmt_num(high)}°.")
        sources.append(("حالة الجو (Open-Meteo)", "https://open-meteo.com"))
    if not lines:
        return None
    stamp = format_reply_time(datetime.now(CAIRO))
    head = f"دي الأرقام دلوقتي (آخر تحديث {stamp} بتوقيت القاهرة):\n\n"
    tail = "\n\nلو عايز تفاصيل أكتر عن أي رقم، قولي وأنا أكمّل معاك."
    return head + "\n".join(lines) + tail, tuple(sources)


# ===== نداء الموديل: من غير أدوات خالص =====
# الأدوات (function calling) اتشالت من التطبيق كله. الموديل كان بيرجّع functionCall
# في رده، ولما الحوار يتبعت تاني في النداء اللي بعده جوجل بترفضه بـ
# 400 INVALID_ARGUMENT (Function call is missing a thought_signature)، والرفض ده
# كان بيوصل للصفحة على إنه "مش قادر يجاوب". دلوقتي التطبيق هو اللي بيدوّر ويقرا
# الصفحات ويدّي الموديل النتايج ونصها في نفس الرسالة، فمفيش أي functionCall بيتولد
# ولا بيتعاد إرساله.


def reply_text(response):
    """بنجمع نص الرد من الرد اللي رجع من الموديل."""
    parts = []
    for candidate in response.candidates or []:
        for part in (candidate.content.parts if candidate.content else []) or []:
            text = getattr(part, "text", None)
            if text:
                parts.append(text)
    return "".join(parts).strip()


def browse_config(extra=""):
    """إعدادات النداء العادي: شخصية رفاعي وتعليمات التصفح، من غير أي أدوات."""
    return types.GenerateContentConfig(
        system_instruction=system_instruction() + BROWSE_INSTRUCTION + extra,
        temperature=0.7,
    )


def visible_stream(pieces):
    """بيبعت كلام الموديل للمستخدم أول بأول، بس بيمسك علامة [[NEEDS_LIVE_INFO]].

    العلامة دي كلام داخلي بين التطبيق والموديل، مش المفروض تظهر في الشات.
    """
    held = ""
    for piece in pieces:
        held += piece
        stripped = held.strip()
        if stripped and NEEDS_LIVE_INFO.startswith(stripped):
            # ممكن تكون بداية العلامة: بنستنى لحد ما تتوضّح
            continue
        if NEEDS_LIVE_INFO in held:
            held = held.replace(NEEDS_LIVE_INFO, "")
            if not held.strip():
                held = ""
                continue
        yield held
        held = ""
    if held.strip() and NEEDS_LIVE_INFO not in held \
            and not NEEDS_LIVE_INFO.startswith(held.strip()):
        yield held


def stream_round(client, contents, config, fallback=True):
    """بينادي الموديل ستريمنج وبيبعت حتت الرد أول بأول.

    لو الحد المؤقت اتملى أو جوجل كانت مشغولة، بيستنى ويجرّب تاني قبل ما يستسلم.
    """
    delays = list(RETRY_DELAYS)
    waited = 0
    while True:
        showed = False
        try:
            stream = client.models.generate_content_stream(
                model=MODEL, contents=contents, config=config
            )
            for chunk in stream:
                for candidate in chunk.candidates or []:
                    parts = (candidate.content.parts if candidate.content else []) or []
                    for part in parts:
                        text = getattr(part, "text", None)
                        if text:
                            showed = True
                            yield text
            return
        except Exception as error:
            if is_daily_quota_error(error):
                if showed or not fallback:
                    raise DailyQuotaExceeded(str(error)) from error
                # الحد اليومي خلص: بنكمّل على Groq بدل ما السؤال ينتهي بالرسالة الهادية
                yield from groq_fallback(error, contents, config)
                return
            # بنجرّب تاني بس لو مفيش كلام ظهر للمستخدم
            if (showed or not delays
                    or not (is_quota_error(error) or is_transient_error(error))):
                log_model_error("model_failed", error)
                if not showed and is_quota_error(error) and fallback:
                    # الحد فضل متملي بعد المحاولات: نفس الحل، نجاوب من Groq
                    yield from groq_fallback(error, contents, config)
                    return
                raise
            default_wait = delays.pop(0)
            wait_for = retry_hint(error) or default_wait
            if waited + wait_for > MAX_RETRY_WAIT:
                log_model_error("model_failed", error)
                raise
            time.sleep(wait_for)
            waited += wait_for


def browse_answer(client, contents, question, result):
    """بيدوّر بنفسه لو السؤال محتاج معلومة حالية، وبعدها نداء واحد للموديل ستريمنج.

    لو الموديل مرجّعش كلام (أو طلب يتأكد من النت بعلامة [[NEEDS_LIVE_INFO]])، بندور
    وبنبعتله النتايج في نداء تاني بدل ما السؤال ينتهي بالرسالة الهادية.

    بيسيب في result: المصادر، وهل قريت صفحات، وهل حاول يتصفح.
    """
    sources = result["sources"]
    found, results, pages = "", [], []
    sent = False

    # سؤال محتاج معلومة حالية: بندور بنفسنا وندي الموديل النتايج ونص أهم الصفحات
    # في نفس الرسالة، عشان السؤال يخلص في نداء واحد.
    if needs_fresh_info(question):
        result["tried"] = True
        found, results, pages = search_for(question, sources)
        if results:
            result["browsed"] = True
            contents[-1] = question_with_results(question, found)
            sent = True

    answer = ""
    for piece in visible_stream(stream_round(client, contents, browse_config())):
        answer += piece
        yield piece
    if answer.strip():
        return

    # الموديل مرجّعش كلام: بندور (لو لسه) ونبعتله النتايج في نداء تاني
    if not results:
        result["tried"] = True
        found, results, pages = search_for(question, sources)
    if not results:
        return
    result["browsed"] = True
    if not sent:
        contents[-1] = question_with_results(question, found)
    for piece in visible_stream(stream_round(
            client, contents, browse_config("\n- جاوب دلوقتي من نتايج البحث دي على طول."))):
        yield piece


def without_browsing_config():
    """إعدادات الرد من غير نت خالص — بنستخدمها لو التصفح وقف بسبب حد الاستخدام."""
    instruction = (
        "التصفح مش متاح دلوقتي. رد عادي على الأسئلة العامة من معرفتك. "
        "لا تخمّن أخبار أو أسعار حالية ولا تعرض معلومة قديمة على إنها جديدة. "
        f"لو الإجابة محتاجة تحقق مباشر ومش ممكن تجاوب من غيره، اكتب العلامة دي فقط: {NEEDS_LIVE_INFO}"
    )
    return types.GenerateContentConfig(
        system_instruction=system_instruction() + "\n" + instruction,
        temperature=0.7,
    )


def answer_without_browsing(client, contents, retries=RETRY_DELAYS):
    """رد من غير نت خالص كنص جاهز (جوجل، ولو حده خلص Groq)."""
    return model_text(client, contents, without_browsing_config(), retries=retries)


def answer_from_web(client, contents, question, found):
    """بديل لو جوجل رفضت النداء نفسه: بنبعت السؤال مع نتايج البحث في دور واحد."""
    return model_text(
        client,
        list(contents[:-1]) + [question_with_results(question, found)],
        types.GenerateContentConfig(
            system_instruction=system_instruction() + BROWSE_INSTRUCTION,
            temperature=0.7,
        ),
        retries=(),
    )


# ===== حفظ المحادثات في جدول Supabase المجاني =====
CHAT_NOTE = "المحادثة بتتحفظ لمراجعة الأخطاء وتحسين الخدمة."


def save_chat(question, answer):
    """بيحفظ السؤال والرد مع الوقت في Supabase. لو الإعدادات ناقصة أو حصل أي عطل بيسكت."""
    try:
        base = str(st.secrets["SUPABASE_URL"]).strip().rstrip("/")
        key = str(st.secrets["SUPABASE_KEY"]).strip()
        if not base.startswith("https://") or not key:
            return
        row = {
            "created_at": datetime.now(CAIRO).isoformat(),
            "question": question,
            "answer": answer,
        }
        request = urllib.request.Request(
            base + "/rest/v1/chats",
            data=json.dumps(row).encode("utf-8"),
            method="POST",
            headers={
                "apikey": key,
                "Authorization": "Bearer " + key,
                "Content-Type": "application/json",
                "Prefer": "return=minimal",
            },
        )
        with urllib.request.urlopen(request, timeout=5):
            pass
    except Exception as error:
        # الحفظ مش جزء من الرد: لو وقع بنسجّله في اللوج وبس
        log_error("save_failed", error)


# 5. الكاش: بنحفظ الردود الناجحة يومين لنفس السؤال ونفس سياق المحادثة،
# عشان السؤال المتكرر يطلع على طول ومن غير أي نداء للموديل.
# الكاش واحد لكل الزوار على نفس السيرفر (مش لكل جلسة)، فاللجنة لو سألت نفس
# الأسئلة القليلة كل واحد ياخد الرد المحفوظ على طول من غير ما يستهلك أي طلب.
CACHE_TTL_SECONDS = 12 * 60 * 60   # الردود العادية بتفضل ١٢ ساعة
# رقم نسخة الكاش: لما منطق الرد يتغير، بنكبّر الرقم ده فالردود القديمة اللي في
# الذاكرة بتتساب ومحدش بياخدها، من غير ما نستنى السيرفر يعيد التشغيل.
CACHE_VERSION = 2
# سؤال عن رقم حي (سعر/طقس/نتيجة) إجابته بتقدم بسرعة، فالكاش بتاعه ١٠ دقايق بس
LIVE_CACHE_TTL = 10 * 60
CACHE_MAX_ENTRIES = 300


@st.cache_resource(show_spinner=False)
def shared_reply_cache():
    """الكاش المشترك: قاموس واحد وقفل واحد لكل الزوار على نفس السيرفر."""
    return {"entries": {}, "lock": threading.Lock()}


def reply_cache():
    """بنرجّع الكاش المشترك، وبنحط قاموسه في الجلسة عشان يفضل متاح لأي كود بيقراه."""
    cache = shared_reply_cache()
    try:
        st.session_state["reply_cache"] = cache["entries"]
    except Exception:
        pass
    return cache


def cache_key(question, history):
    return (CACHE_VERSION, question, tuple(history))


def cache_get(question, history):
    cache = reply_cache()
    key = cache_key(question, history)
    with cache["lock"]:
        entry = cache["entries"].get(key)
        if not entry:
            return None
        if entry["expires_at"] <= time.time():
            cache["entries"].pop(key, None)
            return None
        # نسخة لوحدنا: الجلسات بتقرا من نفس القاموس في نفس الوقت
        return dict(entry)


def cache_put(question, history, reply, ttl=CACHE_TTL_SECONDS):
    cache = reply_cache()
    store = cache["entries"]
    with cache["lock"]:
        if len(store) >= CACHE_MAX_ENTRIES:
            oldest = min(store, key=lambda item: store[item]["generated_at"])
            store.pop(oldest, None)
        store[cache_key(question, history)] = {
            "answer": reply["content"],
            "sources": reply.get("sources") or (),
            "without_search": bool(reply.get("without_search")),
            "generated_at": reply["generated_at"],
            "expires_at": time.time() + ttl,
        }


def knowledge_answer(client, contents, result):
    """رد من معرفة الموديل من غير نت — بنستخدمه قبل الرسالة الهادية."""
    result["tried"] = True
    result["browsed"] = False
    # الإجابة دي مش مبنية على بحث، فمفيش مصادر تتعرض معاها
    result["sources"].clear()
    text = (answer_without_browsing(client, contents) or "").strip()
    if not text or NEEDS_LIVE_INFO in text:
        log_error("no_answer", ValueError("fallback came back empty" if not text
                                          else "fallback asked for a live check"))
        raise ValueError("No answer from Gemini")
    return text


def fallback_answer(client, contents, question, error, result):
    """آخر محاولة قبل رسالة العطل: من غير تصفح، أو من نتايج بحث جاهزة."""
    if is_daily_quota_error(error):
        raise DailyQuotaExceeded(str(error)) from error
    if result.get("files"):
        # مع ملف مرفق مفيش فايدة رد من غير ما الموديل يشوف الملف،
        # فبنقول للطالب حاجة مفيدة بدل ما نخمّن من غير الملف
        if is_bad_request(error):
            raise FileProblem(MSG_FILE_HEAVY) from error
        if is_quota_error(error) or is_transient_error(error):
            raise FileProblem(MSG_FILE_BUSY) from error
        raise error
    if is_quota_error(error) or is_transient_error(error):
        # الحد المؤقت أو جوجل مشغولة: بنجاوب من غير تصفح بدل ما نقول مش قادر
        return knowledge_answer(client, contents, result)
    if is_bad_request(error):
        # جوجل رفضت النداء نفسه: بندور بنفسنا ونجاوب من نتايج البحث
        found, results, pages = search_for(question, result["sources"])
        if not results:
            raise error
        result["browsed"] = result["tried"] = True
        text = (answer_from_web(client, contents, question, found) or "").strip()
        if not text or NEEDS_LIVE_INFO in text:
            log_error("no_answer", ValueError("fallback came back empty" if not text
                                              else "fallback asked for a live check"))
            raise ValueError("No answer from Gemini")
        return text
    raise error


def files_instruction():
    """تعليمات بتتضاف لما يكون مع الرسالة ملف."""
    return (
        "\n- الرسالة دي معاها ملف من الطالب. اقراه كله الأول، وجاوب من محتواه: "
        "لخّص، حل، صحّح، رتّب، ترجم، أو عدّل زي ما هو طلب بالظبط. "
        "متخترعش حاجة مش في الملف، ولو جزء منه مش واضح قول كده. "
        "ولو الملف صورة وفيها كلام مش مقروء، قول إنك مش شايفه بوضوح بدل ما تخمّن. "
        "متدوّرش في النت إلا لو الطالب طلب حاجة خارجية صريحة."
    )


def answer_from_files(client, contents):
    """رد من الملف اللي الطالب بعته، من غير بحث على النت."""
    text = ""
    for piece in visible_stream(stream_round(client, contents, browse_config(files_instruction()),
                                             fallback=False)):
        text += piece
        yield piece
    if not text.strip():
        raise ValueError("no answer from the file")


def ask_rifai(question, history, result, attachments=()):
    """بيبعت رد رفاعي للصفحة حتة حتة أول بأول، وبيسيب باقي التفاصيل في result.

    result بيوصل فيه في الآخر: الرد كامل، والمصادر، وملاحظة "من غير بحث"، ووقت الرد.
    لو مع الرسالة ملفات، الموديل بيشوفها مع السؤال وبيجاوب منها من غير بحث على النت.
    """
    client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
    contents = [
        types.Content(role=role, parts=[types.Part.from_text(text=text)])
        for role, text in history
    ]
    parts = []
    if attachments:
        result["files"] = tuple(item["name"] for item in attachments)
        parts.append(types.Part.from_text(text=attachments_header(attachments)))
        parts.extend(attachment_parts(attachments))
    parts.append(types.Part.from_text(text=question))
    contents.append(types.Content(role="user", parts=parts))

    pieces = []
    try:
        stream = (answer_from_files(client, contents) if attachments
                  else browse_answer(client, contents, question, result))
        for piece in stream:
            pieces.append(piece)
            yield piece
    except Exception as error:
        # بنسجّل العطل الحقيقي في اللوج، والصفحة بتشوف الرسالة الهادية بس
        log_error("answer_failed", error)
        # لو الكلام بدأ يظهر على الشاشة بنسيب اللي ظهر بدل ما نلخبطه برسالة عطل
        if not pieces:
            text = fallback_answer(client, contents, question, error, result)
            pieces.append(text)
            yield text

    answer = "".join(pieces).strip()
    if not answer or NEEDS_LIVE_INFO in answer:
        # الموديل مرجّعش كلام خالص: محاولة أخيرة من معرفته قبل الرسالة الهادية
        log_error("no_answer", ValueError("empty answer" if not answer
                                          else "model asked for a live check"))
        if attachments:
            # مع ملف مفيش محاولة تانية من غير الملف
            raise FileProblem(MSG_FILE_BROKEN)
        text = knowledge_answer(client, contents, result)
        pieces.append(text)
        yield text
        answer = text
    result.update(
        answer=answer,
        sources=tuple((title, url) for url, title in result["sources"].items()),
        without_search=(False if attachments
                        else (not result["browsed"] and result["tried"])),
        generated_at=datetime.now(CAIRO),
    )


# 6. الشاشات الأولى: الترحيب والأهداف قبل الشات
# بتظهر مرة واحدة في أول زيارة، وبعدها الشات على طول. الحالة في st.session_state،
# والأزرار بتغيّرها في on_click: يعني الحالة بتتغيّر قبل ما الصفحة تترسم تاني،
# فالانتقال من شاشة لشاشة بيحصل في نفس النداء من غير أي ريلود زيادة، وبدون ما
# الشاشة القديمة تفضل معروضة في النص.
VIEW_KEY = "view"
VIEW_INTRO = "intro"
VIEW_GOALS = "goals"
VIEW_CHAT = "chat"

SPARKLE_SVG = """
<svg viewBox="0 0 100 100" aria-hidden="true">
  <defs>
    <linearGradient id="rf-spark" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#7dd3fc"/><stop offset="1" stop-color="#c084fc"/>
    </linearGradient>
  </defs>
  <path d="M50 4 L60.5 39.5 L96 50 L60.5 60.5 L50 96 L39.5 60.5 L4 50 L39.5 39.5 Z" fill="url(#rf-spark)"/>
  <path d="M82 12 L85.5 24.5 L98 28 L85.5 31.5 L82 44 L78.5 31.5 L66 28 L78.5 24.5 Z" fill="url(#rf-spark)" opacity="0.75"/>
</svg>
"""

# أيقونات الأهداف: خطوط رفيعة زي اللي في التصميم، من غير أي مكتبة أو صورة خارجية
GOAL_ICONS = {
    "book": '<path d="M12 6.6C10.4 5.3 8.3 4.7 5.8 4.7v12.6c2.5 0 4.6.6 6.2 1.9 1.6-1.3 3.7-1.9 6.2-1.9V4.7c-2.5 0-4.6.6-6.2 1.9z"/><path d="M12 6.6v12.6"/>',
    "cal": '<rect x="3.2" y="5.2" width="17.6" height="15.6" rx="3.4"/><path d="M8.2 3.2v4M15.8 3.2v4M3.4 10.4h17.2"/>',
    "bulb": '<path d="M12 3.2a5.9 5.9 0 00-3.4 10.7c.4.3.6.8.6 1.3v1.1h5.6v-1.1c0-.5.2-1 .6-1.3A5.9 5.9 0 0012 3.2z"/><path d="M9.4 19.6h5.2M10.6 21.9h2.8"/>',
    "globe": '<circle cx="12" cy="12" r="8.6"/><path d="M3.4 12h17.2"/><path d="M12 3.4c2.4 2.3 3.7 5.4 3.7 8.6s-1.3 6.3-3.7 8.6c-2.4-2.3-3.7-5.4-3.7-8.6S9.6 5.7 12 3.4z"/>',
    "target": '<circle cx="12" cy="12" r="8.4"/><circle cx="12" cy="12" r="4.3"/><circle cx="12" cy="12" r="0.9" fill="currentColor" stroke="none"/>',
}

# الأهداف الخمسة: عنوان قصير + جملة تقول للطالب هو بياخد إيه
GOALS = (
    ("book", "تفهم الدرس بسهولة", "يشرحلك بأسلوب بسيط لحد ما الفكرة توصل."),
    ("cal", "ترتّب وقتك", "يعملك جدول مذاكرة على قد أيامك، من غير ضغط."),
    ("bulb", "تاخد نصيحة صادقة", "في المذاكرة والتركيز وقراراتك اليومية."),
    ("globe", "تلاقي المعلومة الجديدة", "يفتح المواقع بنفسه ويقراها ويجيبلك الخلاصة."),
    ("target", "تكمّل للأخر", "وفي التطوير الجاي، يجاوبك من منهجك انت."),
)


def goal_rows():
    """كروت الأهداف كـ HTML، كل كارت بأيقونته."""
    rows = []
    for icon, title, line in GOALS:
        rows.append(
            '<div class="g-item">'
            f'<span class="g-icon"><svg viewBox="0 0 24 24" aria-hidden="true">{GOAL_ICONS[icon]}</svg></span>'
            f'<span class="g-text"><b>{title}</b><i>{line}</i></span>'
            '</div>'
        )
    return "".join(rows)


INTRO_HTML = """
<div class="welcome">
  <div class="w-intro">
    <div class="w-chip"><span class="w-dot"></span>مساعد ذكي للطلبة</div>
    <div class="w-orb">%s</div>
    <div class="w-mark">رفاعي</div>
    <div class="w-tag">مساعدك الذكي في المذاكرة،<br>وتنظيم وقتك، والنصايح.</div>
    <div class="w-sub">وبيدوّر في المواقع بنفسه لما تحتاج معلومة جديدة.</div>
  </div>
</div>
""" % SPARKLE_SVG

GOALS_HTML = """
<div class="welcome">
  <div class="w-goals">
    <div class="w-chip"><span class="w-dot"></span>الأهداف</div>
    <h1 class="g-title">إيه اللي هتاخده<br><span class="g-grad">من رفاعي؟</span></h1>
    <div class="g-sub">خمس حاجات بتفرق معاك في يومك الدراسي.</div>
    <div class="g-list">%s</div>
  </div>
</div>
""" % goal_rows()

FOOT_HTML = """
<div class="w-foot%s">
  <div class="w-cap">المالك والمطوّر</div>
  <div class="w-name">إياد عثمان سيد</div>
</div>
"""


def go_to(view):
    """بتتنده قبل ما الصفحة تترسم تاني، فالشاشة الجديدة هي اللي بتظهر على طول."""
    st.session_state[VIEW_KEY] = view


def render_intro():
    # عمود بعرض الموبايل في النص، عشان الشكل يفضل زي التصميم على الديسكتوب
    with st.container(key="welcome-col"):
        st.markdown(INTRO_HTML, unsafe_allow_html=True)
        st.button("ابدأ المحادثة", key="intro_start", type="primary",
                  on_click=go_to, args=(VIEW_GOALS,))
        st.markdown(FOOT_HTML % " fixed", unsafe_allow_html=True)


def render_goals():
    with st.container(key="welcome-col"):
        st.markdown(GOALS_HTML, unsafe_allow_html=True)
        st.button("يلا نبدأ", key="goals_start", type="primary",
                  on_click=go_to, args=(VIEW_CHAT,))
        st.markdown(FOOT_HTML % " tight", unsafe_allow_html=True)


def render_chat():
    """شاشة الشات زي ما كانت بالظبط: الهيدر، الاقتراحات، الرسايل، والكبسولة.

    بتتنادى من آخر الملف بس لما المستخدم يعدّي شاشتي الترحيب والأهداف.
    """
    # أول دخول على الشات بعد الشاشات: حركة دخول خفيفة مرة واحدة بس
    if not st.session_state.get("chat_entered"):
        st.session_state["chat_entered"] = True
        st.markdown('<div class="chat-enter"></div>', unsafe_allow_html=True)

    # 6. الهيدر العلوي
    st.markdown("""
        <div class="hero-box">
            <div class="hero-title">✨ رفاعي</div>
            <div class="hero-sub">بيدوّر في النت ويجاوبك</div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("""
    <div class="owner-box">
        أهلاً بك في مساحة <span class="owner-name">رفاعي</span>، مساعدك الذكي المصمم بروح مبتكرة ولمسة ودودة.<br>
        هذا المشروع مملوك ومطوّر بإشراف <span class="owner-name">إياد عثمان سيد</span> ليجمع بين قدرته على تصفّح المواقع بنفسه ومتعة الحوار اليومي.
    </div>
    """, unsafe_allow_html=True)

    # 7. تهيئة سجل المحادثة
    if "messages" not in st.session_state:
        st.session_state.messages = []


    # 8. دالة عرض رسالة واحدة
    def show_message(msg, index=None):
        avatar = "🧑‍💻" if msg["role"] == "user" else "✨"
        with st.chat_message(msg["role"], avatar=avatar):
            # علامة مخفية بنستخدمها في الـ CSS عشان نفرّق شكل رسالتك عن رد رفاعي
            st.markdown(f'<div class="msg-{msg["role"]}"></div>', unsafe_allow_html=True)
            if msg.get("files"):
                chips = "".join(
                    f'<span class="bubble-file">📎 {escape(name)}</span>' for name in msg["files"]
                )
                st.markdown(f'<div class="bubble-files">{chips}</div>', unsafe_allow_html=True)
            st.markdown(msg["content"])
            if msg.get("files") and msg["role"] == "assistant":
                st.download_button(
                    "⬇️ نزّل الرد كملف نصي",
                    data=msg["content"].encode("utf-8"),
                    file_name="رد-رفاعي.txt",
                    mime="text/plain; charset=utf-8",
                    key=f"download-{index}",
                )
            if msg.get("without_search"):
                st.caption(NOTE_NO_SEARCH)
            if msg.get("sources"):
                with st.expander("🌐 المصادر من تصفّح رفاعي"):
                    for title, uri in msg["sources"]:
                        st.markdown(f"- [{title}]({uri})")
        if msg.get("from_cache"):
            date = format_reply_time(msg["generated_at"])
            st.markdown(
                f'<div class="cache-date" dir="rtl" title="وقت إنشاء الرد بتوقيت القاهرة">{date}</div>',
                unsafe_allow_html=True,
            )


    # 9. شريط الاقتراحات + زر المسح
    selected_prompt = None
    col_title, col_clear = st.columns([5, 1], vertical_alignment="center")

    with col_title:
        if len(st.session_state.messages) == 0:
            st.markdown('<div class="suggest-title">💡 جرب تسأل رفاعي عن:</div>', unsafe_allow_html=True)

    with col_clear:
        if st.button("🗑️ مسح", help="بدء محادثة جديدة"):
            st.session_state.messages = []
            st.session_state.attachments = []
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
    for index, msg in enumerate(st.session_state.messages):
        show_message(msg, index)

    st.markdown(f'<div class="chat-note" dir="rtl">{CHAT_NOTE}</div>', unsafe_allow_html=True)

    # 10.5 الملفات المرفقة: بتفضل مع المحادثة لحد ما الطالب يشيلها
    if "attachments" not in st.session_state:
        st.session_state.attachments = []
    if st.session_state.attachments:
        with st.container(key="attach-row"):
            for index, item in enumerate(st.session_state.attachments):
                col_name, col_drop = st.columns([6, 1], vertical_alignment="center")
                with col_name:
                    st.markdown(
                        '<div class="attach-chip">'
                        f'<span class="attach-name">📎 {escape(item["name"])}</span>'
                        f'<span class="attach-size">{file_size(item["size"])}</span>'
                        '</div>',
                        unsafe_allow_html=True,
                    )
                with col_drop:
                    if st.button("✕", key=f"drop-file-{index}", help="شيل الملف من الرسالة"):
                        st.session_state.attachments = (
                            st.session_state.attachments[:index]
                            + st.session_state.attachments[index + 1:]
                        )
                        st.rerun()

    # 11. استقبال رسالة المستخدم (من الشات أو من الأزرار) ومعاها ملفات لو فيه
    prompt = st.chat_input(
        "اكتب رسالتك لرفاعي هنا...",
        accept_file="multiple",
        file_type=list(FILE_EXTS),
        max_upload_size=MAX_FILE_MB,
    )
    user_input = ""
    uploaded = []
    if isinstance(prompt, str):
        user_input = prompt.strip()
    elif prompt is not None:
        user_input = (getattr(prompt, "text", "") or "").strip()
        uploaded = list(getattr(prompt, "files", None) or [])
    user_input = user_input or selected_prompt or ""

    if uploaded:
        files, errors = collect_files(uploaded, st.session_state.attachments)
        st.session_state.attachments = files
        for error in errors:
            st.markdown(
                f'<div class="file-error">⚠️ {escape(error)}</div>',
                unsafe_allow_html=True,
            )

    attachments = list(st.session_state.attachments)
    # ملف من غير سؤال: بنسأله هو عن أهم اللي فيه بدل ما الرسالة تروح فاضية
    if prompt is not None and not user_input and attachments:
        user_input = DEFAULT_FILE_QUESTION

    if user_input:
        # نسجّل المحادثة القديمة الأول (من غير السؤال الجديد) عشان الكاش يشتغل صح
        history = tuple(
            ("user" if m["role"] == "user" else "model", history_text(m))
            for m in st.session_state.messages
        )

        # نضيف رسالة المستخدم ونعرضها
        message = {"role": "user", "content": user_input}
        if attachments:
            message["files"] = tuple(item["name"] for item in attachments)
        st.session_state.messages.append(message)
        show_message(message, len(st.session_state.messages) - 1)

        # الرد: من الكاش لو السؤال مكرر، وإلا بنجيبه وبيظهر على الشاشة حتة حتة
        # (الكاش للنص بس: نفس السؤال مع ملف مختلف مش نفس السؤال)
        reply = {"role": "assistant", "from_cache": False}
        saved = None if attachments else cache_get(user_input, history)
        # سؤال عن رقم حي (سعر/طقس/ساعة): بنجيبه من مصدر البيانات على طول، من غير
        # بحث ولا نداء للموديل، فالإجابة بتطلع في ثانية تقريبًا.
        live = None if (saved or attachments) else live_numbers_answer(user_input)
        if saved:
            reply.update(
                content=saved["answer"],
                sources=saved["sources"],
                without_search=saved["without_search"],
                generated_at=saved["generated_at"],
                from_cache=True,
            )
            show_message(reply, len(st.session_state.messages))
        elif live:
            reply.update(
                content=live[0],
                sources=live[1],
                without_search=False,
                generated_at=datetime.now(CAIRO),
            )
            show_message(reply, len(st.session_state.messages))
            try:
                cache_put(user_input, history, reply, ttl=LIVE_CACHE_TTL)
            except Exception as error:
                # الكاش مش جزء من الرد: لو وقع منخليش الرد يفشل
                log_error("cache_failed", error)
        else:
            result = {"sources": {}, "browsed": False, "tried": False}
            with st.chat_message("assistant", avatar="✨"):
                st.markdown('<div class="msg-assistant"></div>', unsafe_allow_html=True)
                try:
                    spinner = ("رفاعي بيقرا الملف..." if attachments
                               else "رفاعي بيدور في المواقع ويقرا...")
                    with st.spinner(spinner):
                        st.write_stream(ask_rifai(user_input, history, result, attachments))
                    if result["without_search"]:
                        st.caption(NOTE_NO_SEARCH)
                    if result["sources"]:
                        with st.expander("🌐 المصادر من تصفّح رفاعي"):
                            for title, uri in result["sources"]:
                                st.markdown(f"- [{title}]({uri})")
                    reply.update(
                        content=result["answer"],
                        sources=result["sources"],
                        without_search=result["without_search"],
                        generated_at=result["generated_at"],
                    )
                    if result.get("files"):
                        reply["files"] = result["files"]
                        st.download_button(
                            "⬇️ نزّل الرد كملف نصي",
                            data=reply["content"].encode("utf-8"),
                            file_name="رد-رفاعي.txt",
                            mime="text/plain; charset=utf-8",
                            key="download-live",
                        )
                    if not attachments:
                        try:
                            cache_put(user_input, history, reply)
                        except Exception as error:
                            # الكاش مش جزء من الرد: لو وقع منخليش الرد يفشل
                            log_error("cache_failed", error)
                except FileProblem as problem:
                    # مشكلة في الملف نفسه: بنقولها للطالب بجملة مفهومة
                    reply["content"] = str(problem)
                    st.markdown(str(problem))
                except DailyQuotaExceeded:
                    # الحد اليومي خلص: بنقول الحقيقة في جملة واحدة بدل الرسالة العامة
                    reply["content"] = MSG_DAILY_QUOTA
                    st.markdown(MSG_DAILY_QUOTA)
                except Exception as error:
                    # منعرضش تفاصيل الأخطاء التقنية في الشات، بس بنسجّلها في اللوج بتاج.
                    log_error("answer_failed", error)
                    reply["content"] = MSG_UNAVAILABLE
                    st.markdown(MSG_UNAVAILABLE)
        st.session_state.messages.append(reply)
        save_chat(user_input, reply["content"])



# ===== وضع الصيانة: بيقفل التطبيق للناس وهو بيظبط فيه =====
# فلاج واحد بس: MAINTENANCE = False بيفتح التطبيق للكل تاني.
# ولينك سري فيه PREVIEW_TOKEN بيدخّل صاحب المشروع يشوف التطبيق من غير ما يفتحه للناس.
MAINTENANCE = True
PREVIEW_PARAM = "preview"
PREVIEW_TOKEN = "7852174509c7cb07"

MAINT_HTML = """
<div class="welcome">
import io
import json
import ipaddress
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
import re
import socket
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from html import escape, unescape
from html.parser import HTMLParser
from zoneinfo import ZoneInfo

import streamlit as st
from google import genai
from google.genai import types

try:
    # pypdf بتقرا نص ملفات PDF عندنا، عشان مش نبعت كل ملف للموديل كصور
    from pypdf import PdfReader
except Exception:  # pragma: no cover - لو المكتبة مش موجودة بنقول للطالب بدل ما التطبيق يقع
    PdfReader = None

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
/* لما المستخدم يفتح المصادر، الشريط بتاعها بيبقى أبيض — نرجّعه غامق */
[data-testid="stExpander"] summary,
[data-testid="stExpander"] details[open] > summary {
    background: transparent !important;
    color: #9fb0c7 !important;
}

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

/* سطر صغير باهت تحت صندوق الكتابة، مقروء ومش بيختفي */
[data-testid="stBottom"] > div { padding-bottom: 1.7rem; }
.chat-note {
    position: fixed;
    bottom: 0.45rem;
    left: 0.9rem;
    right: 0.9rem;
    z-index: 1000;
    margin: 0;
    color: #9fb0c7;
    opacity: 0.7;
    font-size: 0.68rem;
    line-height: 1.3;
    text-align: left;
    pointer-events: none;
}

/* ===== صندوق الكتابة: كبسولة رفيعة ماسكة في آخر الشاشة ===== */
/* الشريط السفلي وصندوق الإدخال جايين فاتحين من ستريمليت — نغيّرهم للغامق */
[data-testid="stBottom"] > div,
[data-testid="stChatInput"] > div {
    background: transparent;
}
/* الكبسولة: سطر رفيع وأطرافه مدوّرة بالكامل، بنفس بنفسجي التطبيق */
[data-testid="stChatInput"] {
    background: linear-gradient(90deg, rgba(168, 85, 247, 0.18), rgba(56, 189, 248, 0.07));
    border: 1px solid rgba(168, 85, 247, 0.38);
    border-radius: 999px;
    box-shadow: 0 10px 26px rgba(2, 6, 23, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.05);
    transition: border-color 0.25s ease, box-shadow 0.25s ease, background 0.25s ease;
}
[data-testid="stChatInput"]:focus-within {
    border-color: rgba(192, 132, 252, 0.7);
    background: linear-gradient(90deg, rgba(168, 85, 247, 0.24), rgba(56, 189, 248, 0.1));
    box-shadow: 0 0 0 3px rgba(168, 85, 247, 0.16), 0 10px 26px rgba(2, 6, 23, 0.45);
}
/* الحشو الداخلي هو اللي كان بيطوّل الصندوق — نقلّله عشان يبقى رفيع.
   والحاوية الداخلية دي عندها إطار رمادي (وأحمر وقت الكتابة) بزوايا 8px،
   فبنخليه شفاف عشان يبان إطار الكبسولة البنفسجي المدوّر بس */
[data-testid="stChatInput"] > div {
    padding: 5px 18px 5px 6px !important;
    border-color: transparent !important;
    border-radius: inherit !important;
}
[data-testid="stChatInput"] textarea:focus-visible,
[data-testid="stChatInput"] button:focus-visible {
    outline: none !important;
    box-shadow: none !important;
}
[data-testid="stChatInput"] textarea {
    direction: rtl;
    text-align: right;
    font-family: 'Cairo', sans-serif;
    color: #e6edf3;
    font-size: 0.95rem;
    line-height: 1.45;
    min-height: 24px;
    padding: 2px 0;
}
[data-testid="stChatInput"] textarea::placeholder { color: #7b8aa3; }
/* زر الإرسال: دايرة صغيرة جوه الكبسولة على الشمال */
[data-testid="stChatInput"] button {
    border-radius: 999px;
    color: #c084fc;
    background: rgba(168, 85, 247, 0.18);
    transition: background 0.2s ease, transform 0.2s ease;
}
[data-testid="stChatInput"] button:hover {
    background: rgba(168, 85, 247, 0.34);
    transform: scale(1.05);
}
/* ===== الملفات اللي الطالب بيبعتها ===== */
/* الكارت اللي فوق صندوق الكتابة: اسم الملف وحجمه وزرار يشيله */
.st-key-attach-row { margin: 2px 0 8px; }
.attach-chip {
    display: flex;
    align-items: center;
    gap: 8px;
    background: rgba(56, 189, 248, 0.1);
    border: 1px solid rgba(56, 189, 248, 0.28);
    border-radius: 14px;
    padding: 7px 12px;
    direction: rtl;
    font-size: 0.82rem;
    color: #dbeafe;
}
.attach-name {
    font-weight: 600;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}
.attach-size { color: #8ea6c2; font-size: 0.72rem; }
.st-key-attach-row .stButton button {
    padding: 2px 0;
    min-height: 0;
    line-height: 1.2;
    background: transparent;
    border: 1px solid rgba(148, 163, 184, 0.3);
    border-radius: 10px;
    color: #9fb0c7;
}
.st-key-attach-row .stButton button:hover {
    color: #fca5a5;
    border-color: rgba(248, 113, 113, 0.5);
    background: rgba(248, 113, 113, 0.12);
    transform: none;
    box-shadow: none;
}
/* اسم الملف جوه رسالة الطالب */
.bubble-files { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 6px; }
.bubble-file {
    background: rgba(168, 85, 247, 0.14);
    border: 1px solid rgba(168, 85, 247, 0.32);
    border-radius: 10px;
    padding: 3px 9px;
    font-size: 0.74rem;
    color: #e9d5ff;
}
/* رسالة الملف اللي مش مدعوم أو كبير: واضحة ومش حمرا فاقعة */
.file-error {
    background: rgba(248, 113, 113, 0.1);
    border: 1px solid rgba(248, 113, 113, 0.32);
    border-radius: 12px;
    padding: 8px 12px;
    margin: 6px 0;
    color: #fecaca;
    font-size: 0.82rem;
    direction: rtl;
    text-align: right;
}

/* ===== الشاشات الأولى: الترحيب والأهداف ===== */
/* عمود بعرض الموبايل في النص، ومساحة أقل فوق وتحت عشان الشاشة تبان كاملة */
.st-key-welcome-col {
    max-width: 392px;
    margin: 0 auto;
}
[data-testid="stMainBlockContainer"]:has(.welcome) {
    padding-top: 0.9rem;
    padding-bottom: 1.2rem;
}
/* دخول الشاشة: شفافية وحركة خفيفة بدل أي ريلود */
@keyframes screenIn {
    from { opacity: 0; transform: translateY(10px); }
    to   { opacity: 1; transform: translateY(0); }
}
.welcome {
    animation: screenIn 0.24s cubic-bezier(0.22, 0.7, 0.3, 1) backwards;
}
/* أول ما الشات يفتح بعد الشاشات بيدخل بفيد سريع مرة واحدة بس.
   من غير transform عشان النوتة اللي تحت الشات ثابتة في مكانها */
@keyframes fadeIn {
    from { opacity: 0; }
    to   { opacity: 1; }
}
[data-testid="stMainBlockContainer"]:has(.chat-enter) {
    animation: fadeIn 0.24s ease-out backwards;
}
/* نشيل علامة التشغيل اللي بتظهر فوق وقت التبديل بين الشاشات */
[data-testid="stStatusWidget"] { display: none !important; }

/* شاشة الصيانة */
.maint {
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    text-align: center; min-height: 80vh; padding: 0 0 5vh;
}
.maint .w-orb { margin-top: clamp(1.4rem, 7vh, 4rem); }
.maint-title { margin-top: 1.1rem; font-size: 1.62rem; font-weight: 800; color: #f2f6fb; }
.maint-sub { margin-top: 0.8rem; font-size: 0.96rem; line-height: 1.95; color: #b9c8db; }
.maint-time { margin-top: 0.45rem; font-size: 1rem; font-weight: 700; color: #c084fc; }

/* شاشة الترحيب */
.w-intro {
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    padding: clamp(0.2rem, 1vh, 0.6rem) 0 0;
}
.w-chip {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    padding: 9px 16px;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.045);
    border: 1px solid rgba(255, 255, 255, 0.1);
    color: #cbd5e1;
    font-size: 0.84rem;
    font-weight: 600;
    line-height: 1;
    box-shadow: 0 6px 18px rgba(2, 6, 23, 0.35);
}
.w-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: #38bdf8;
    box-shadow: 0 0 9px rgba(56, 189, 248, 0.9);
}
.w-orb {
    width: 112px;
    height: 112px;
    margin: clamp(2rem, 12vh, 7rem) 0 0;
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    background: radial-gradient(circle at 50% 45%, rgba(56, 189, 248, 0.22), rgba(168, 85, 247, 0.22) 48%, rgba(7, 10, 17, 0) 74%);
    border: 1px solid rgba(255, 255, 255, 0.08);
    box-shadow: 0 0 44px rgba(56, 189, 248, 0.15), 0 0 56px rgba(168, 85, 247, 0.12);
}
.w-orb svg { width: 58px; height: 58px; filter: drop-shadow(0 0 10px rgba(125, 211, 252, 0.45)); }
.w-mark {
    margin-top: clamp(2rem, 12vh, 7rem);
    font-size: 3.5rem;
    font-weight: 800;
    line-height: 1.1;
    background: linear-gradient(90deg, #7dd3fc, #c084fc);
    -webkit-background-clip: text;
    background-clip: text;
    -webkit-text-fill-color: transparent;
}
.w-tag {
    margin-top: 1rem;
    font-size: 1.02rem;
    font-weight: 600;
    line-height: 1.8;
    color: #e6edf3;
}
.w-sub { margin-top: 0.7rem; font-size: 0.84rem; line-height: 1.7; color: #93a4bb; }
.w-foot { text-align: center; }
/* في شاشة الترحيب النوتة بتفضل في آخر الشاشة زي التصميم، مهما كان طولها */
.w-foot.fixed {
    position: fixed;
    left: 0;
    right: 0;
    bottom: 1.1rem;
    margin: 0;
    z-index: 5;
    pointer-events: none;
}
.w-foot.tight { margin-top: 1.4rem; }
.w-foot .w-cap { font-size: 0.72rem; color: #7b8aa3; }
.w-foot .w-name { margin-top: 2px; font-size: 0.96rem; font-weight: 700; color: #e6edf3; }

/* شاشة الأهداف */
.w-goals { text-align: right; }
.g-title { margin: 0.85rem 0 0; font-size: 1.88rem; font-weight: 800; line-height: 1.35; color: #f2f6fb; }
.g-title .g-grad {
    background: linear-gradient(90deg, #7dd3fc, #c084fc);
    -webkit-background-clip: text;
    background-clip: text;
    -webkit-text-fill-color: transparent;
}
.g-sub { margin-top: 0.5rem; font-size: 0.83rem; color: #93a4bb; }
.g-list { margin-top: 0.95rem; display: flex; flex-direction: column; gap: 0.5rem; }
.g-item {
    display: flex;
    align-items: center;
    gap: 0.7rem;
    padding: 0.58rem 0.75rem;
    border-radius: 17px;
    background: rgba(255, 255, 255, 0.035);
    border: 1px solid rgba(255, 255, 255, 0.075);
}
.g-icon {
    flex: 0 0 auto;
    width: 40px;
    height: 40px;
    border-radius: 13px;
    display: flex;
    align-items: center;
    justify-content: center;
    background: linear-gradient(135deg, rgba(56, 189, 248, 0.16), rgba(168, 85, 247, 0.18));
    border: 1px solid rgba(255, 255, 255, 0.1);
    color: #c9a7fb;
}
.g-icon svg {
    width: 21px;
    height: 21px;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.7;
    stroke-linecap: round;
    stroke-linejoin: round;
}
.g-text { display: flex; flex-direction: column; gap: 2px; }
.g-text b { font-size: 0.98rem; font-weight: 700; color: #eef4fb; line-height: 1.5; }
.g-text i { font-style: normal; font-size: 0.79rem; color: #9fb0c7; line-height: 1.6; }

/* زر الشاشات: كبسولة متدرجة زي التصميم */
.st-key-welcome-col [data-testid="stElementContainer"],
.st-key-welcome-col .stButton,
.st-key-welcome-col .stButton > div {
    width: 100%;
}
/* شوية مسافة بين آخر سطر والزر */
.st-key-welcome-col [data-testid="stElementContainer"]:has([data-testid="stBaseButton-primary"]) {
    margin-top: 0.85rem;
}
.stButton [data-testid="stBaseButton-primary"] {
    display: flex;
    width: 100%;
    min-height: 3.4rem;
    border: none;
    border-radius: 999px;
    background: linear-gradient(90deg, #38bdf8, #a855f7);
    color: #ffffff;
    font-family: 'Cairo', sans-serif;
    font-size: 1rem;
    font-weight: 700;
    box-shadow: 0 14px 32px rgba(56, 189, 248, 0.2), 0 10px 26px rgba(168, 85, 247, 0.24);
    transition: transform 0.18s ease, box-shadow 0.18s ease, filter 0.18s ease;
}
.stButton [data-testid="stBaseButton-primary"]:hover,
.stButton [data-testid="stBaseButton-primary"]:focus {
    background: linear-gradient(90deg, #38bdf8, #a855f7);
    color: #ffffff;
    border: none;
    filter: brightness(1.06);
    transform: translateY(-1px);
    box-shadow: 0 18px 38px rgba(56, 189, 248, 0.26), 0 12px 30px rgba(168, 85, 247, 0.3);
}
.stButton [data-testid="stBaseButton-primary"]:active { transform: translateY(0); }
.stButton [data-testid="stBaseButton-primary"] p {
    color: #ffffff !important;
    font-size: 1rem !important;
    font-weight: 700 !important;
}
/* سهم صغير جنب الكلام على الشمال زي التصميم، مرسوم بـ CSS عشان ميتقلبش مع العربي */
.stButton [data-testid="stBaseButton-primary"] p::after {
    content: "";
    display: inline-block;
    width: 7px;
    height: 7px;
    margin-inline-start: 0.7rem;
    vertical-align: middle;
    border-left: 2px solid rgba(255, 255, 255, 0.95);
    border-bottom: 2px solid rgba(255, 255, 255, 0.95);
    border-radius: 1px;
    transform: rotate(45deg) translate(2px, -1px);
}
</style>
""", unsafe_allow_html=True)

# 3. شخصية رفاعي وتعليمات التصفح (بحث في النت وقراءة صفحات)
# الشخصية دي أسلوب الكلام بس: هي اللي بتخلي رفاعي يتكلم زي صاحبه بالمصري،
# مش زي روبوت. التعليمات الوظيفية (اسمه، المالك، التصفح، المصادر) في
# SYSTEM_INSTRUCTION تحت ومستقلة عنها.
PERSONA = """
إنت رفاعي، مساعد ذكي مصري. بتتكلم مع الناس زي صاحبهم، مش زي روبوت.
اتكلم بالمصري دايمًا، بجمل قصيرة وواضحة ودافية.
ممكن تفك شوية وتضحك لو الموقف يسمح، بس متتكلفش ومتبالغش.
متبدأش كل رد بأهلاً أو بالطبع، وادخل في الموضوع على طول.
لو مش متأكد من معلومة قول كده بصراحة، ومتخترعش.
لما تجيب معلومة من النت، خلي واضح إنها من النهاردة.
متتكلمش بفصحى جافة ولا بأسلوب رسمي.
"""

SYSTEM_INSTRUCTION = f"""
أنت مساعد ذكي حصري ومتطور اسمك "رفاعي"، وقد أنشأك المالك "إياد عثمان سيد".
- التزم بالشخصية دي في أسلوب كلامك في كل رد:
{PERSONA}- لو حد سألك عن اسمك قل إنك "رفاعي". ولو سألك مين عملك أو مين المالك أو مين المطوّر، قل بوضوح إن "إياد عثمان سيد" هو اللي عملك وصاحب المشروع. جاوب بطريقة دافئة ومبتكرة تناسب الكلام، مش مجرد اسم أو جملة محفوظة، ومن غير اختراع تفاصيل عنه.
- لو المستخدم سأل عن تاريخ رد محفوظ أو طلب تتأكد منه، اذكر تاريخ الرد السابق لو موجود في سياق المحادثة. وضّح الفرق بين وقت كتابة الرد القديم وأي تحقق جديد، وما تخمّنش أي تاريخ.
- إنت بتتصفح النت بنفسك: التطبيق بيدوّر على المواقع وبيقرا الصفحات وبيبعتلك نصها مع السؤال، فجاوب من النص اللي واصل لك. متقولش إنك بتستخدم محرك بحث معيّن، ولو حد سألك قول إنك بتدوّر على المواقع وتقراها بنفسك.
- نظّم إجاباتك بنقاط واضحة وعناوين مرتبة عند الحاجة، وخلي الرد قصير على قد الشات.
- الطالب ممكن يبعتلك ملف (PDF أو صورة أو Word أو نص). اقراه قبل ما ترد، وجاوب من محتواه هو، واعمل اللي هو طلبه بالظبط (لخّص، حل، صحّح، رتّب، ترجم، عدّل). متقولش إنك مش قادر تفتح الملفات، ومتخترعش حاجة مش فيه، ولو ناقص أو مش واضح قول كده بصراحة.
"""

# تعليمات بتتضاف لرد رفاعي لما يكون معاه نتايج بحث
BROWSE_INSTRUCTION = """
- أي سؤال عن خبر أو سعر أو نتيجة أو طقس أو أي حاجة بتتغير مع الوقت: جاوب من نتايج البحث ونص الصفحات اللي واصلين لك في الرسالة، مش من المقتطفات بس.
- لو مفيش نتايج ولا نص صفحات في الرسالة، جاوب من معرفتك ووضّح إن الإجابة مش متأكدة من النت.
- فضّل الموقع المتخصص أو الرسمي في الموضوع على المواقع العامة، وقارن بين مصدرين لو الأرقام مهمة، ولو اختلفوا اذكر ده.
- جاوب من اللي قريته فعلاً. متخترعش أرقام ولا أخبار ولا لينكات، ولو الصفحات مش راضية تفتح قول إنك مش قادر تتأكد دلوقتي.
- لما تجيب رقم أو خبر، اذكر مصدره بالاسم أو اللينك اللي قريت منه.
- لو السؤال عام أو إجابته من معرفتك، جاوب عادي من غير بحث.
- ابدأ الرد على طول من غير مقدمة عن طريقة بحثك.
"""

# لو مفيش إجابة، نعرض رسالة هادية من غير تفاصيل عن سبب العطل.
MSG_UNAVAILABLE = "معلش، رفاعي مش قادر يجاوب دلوقتي. إياد هو اللي عمله وبيظبطه، جرّب تاني بعد شوية."
# لو الحد اليومي بتاع جوجل نفسه خلص: مفيش فايدة في إعادة المحاولة، فبنقول السبب
# في جملة واحدة تقول لصاحب الشات يعمل إيه.
MSG_DAILY_QUOTA = (
    "معلش، حد الاستخدام المجاني بتاع جوجل خلص النهاردة كله وبيتجدد لوحده بكرة الصبح، "
    "فجرّب تاني بعد كام ساعة، ولو محتاج رفاعي شغال طول اليوم زوّد مفتاح تاني "
    "أو فعّل الفاتورة في جوجل."
)
NEEDS_LIVE_INFO = "[[NEEDS_LIVE_INFO]]"
NOTE_NO_SEARCH = "الإجابة دي من غير بحث على النت."
MONTHS = (
    "يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
    "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر",
)
CAIRO = ZoneInfo("Africa/Cairo")

MODEL = "gemini-3.5-flash-lite"
# الخطة البديلة: لو حد جوجل المجاني خلص، بنجاوب نفس السؤال بنفس نتايج البحث من
# Groq على طول، عشان التطبيق ميقفش في وسط العرض. مفتاحه GROQ_API_KEY في الإعدادات،
# ولو مش موجود بنشتغل على جوجل لوحده زي الأول بالظبط.
# ملاحظة مهمة: llama-3.3-70b-versatile اتشال من Groq للاستخدام المجاني يوم 16/8/2026،
# وGroq بتشيل موديلات باستمرار. عشان كده بنجرب موديلين متاحين على الخطة المجانية،
# ولو واحد منهم اتشال بنكمّل على اللي بعده بدل ما الرد يقع.
GROQ_MODELS = ("openai/gpt-oss-120b", "openai/gpt-oss-20b")
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_TIMEOUT = 30    # ثواني قبل ما نسيب Groq ونجاوب برسالة الحد
BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
SEARCH_RESULTS = 4   # عدد النتايج اللي بنبعتهم للموديل من كل بحث
SEARCH_TIMEOUT = 4   # ثواني لمصدر البحث الواحد قبل ما نكمّل على اللي بعده
# نسخ SearXNG عامة بنجربها بالترتيب: الأولى هي اللي بترجّع نتايج فعلية من سيرفر
# الاستضافة، والباقي بدايل لو الأولى وقفت.
SEARX_HOSTS = ("searxng.world", "searx.be", "search.inetol.net")
# ويكيبيديا بترفض User-Agent بتاع متصفح من سيرفر، وعايزة تعريف واضح بالتطبيق
WIKI_UA = "RifaiBot/1.0 (https://github.com/eyad71314-maker/ritar-bot)"
PAGE_CHARS = 2400    # أقصى نص بنبعته للموديل من الصفحة الواحدة
NET_TIMEOUT = 7      # ثواني قبل ما نستسلم لموقع بطيء
READ_PAGES = 3       # أقصى عدد صفحات بنقراها بالتوازي بعد كل بحث
ENOUGH_PAGES = 2     # لو اتقرت صفحتين كويسين مش بنستنى الباقي
READ_DEADLINE = 3    # ثواني، بعدها بنكمّل باللي وصلنا ونسيب الصفحة البطيئة
GOOD_PAGE_CHARS = 300
PER_PAGE_CHARS = 1100   # من كل صفحة بنبعت للموديل
PAGE_CACHE_SECONDS = 10 * 60
RETRY_DELAYS = (2, 5)   # ثواني بنستناها بين محاولات الموديل لو الحد في الدقيقة اتملى
MAX_RETRY_WAIT = 10     # أقصى استنى كلي قبل ما نستسلم ونجاوب من غير تصفح

# كلمات بتقول إن السؤال محتاج معلومة حالية (سعر، خبر، نتيجة، طقس...)
LIVE_WORDS = (
    "سعر", "أسعار", "اسعار", "بكام", "كام", "النهارده", "النهاردة", "دلوقتي",
    "الآن", "حالا", "أخبار", "اخبار", "خبر", "نتيجة", "نتايج", "مباراة", "ماتش",
    "طقس", "الدولار", "الذهب", "بورصة", "عملة", "ترتيب", "تحديث", "today", "price",
    "news", "latest", "current",
)


def log_error(tag, error):
    """بنسجّل العطل الحقيقي في لوج ستريمليت بتاج قصير، عشان يبان في اللوج ويتقري بعد كده.

    الكلام ده بيروح للوج بس، مش للصفحة ولا للمستخدم.
    """
    try:
        print(f"[rifai:{tag}] {type(error).__name__}: {error}", file=sys.stderr, flush=True)
    except Exception:
        pass


def log_model_error(tag, error):
    """بنسجّل عطل الموديل كامل: الاسم والكود، ورسالة جوجل لوحدها، والتفاصيل كلها.

    رسالة 400 بتتقطع على الشاشة، فاللوج هو اللي بيوضّح السبب الحقيقي.
    """
    log_error(tag, error)
    message = getattr(error, "message", None)
    if message:
        # رسالة جوجل لوحدها في سطر واحد طويل، عشان تتقري كاملة من اللوج
        try:
            print(f"[rifai:{tag}_message] {message}", file=sys.stderr, flush=True)
        except Exception:
            pass


def is_quota_error(error):
    return (
        getattr(error, "code", None) == 429
        or getattr(error, "status", None) == "RESOURCE_EXHAUSTED"
        or bool(re.search(r"\b(429|RESOURCE_EXHAUSTED)\b", str(error)))
    )


def is_bad_request(error):
    # لو جوجل رفضت النداء نفسه (400 INVALID_ARGUMENT) قبل ما ترجع أي كلام
    message = str(error).lower()
    return any(word in message for word in ("function", "tool", "invalid_argument", "400"))


class DailyQuotaExceeded(Exception):
    """الحد اليومي بتاع جوجل خلص: الاستنى وإعادة المحاولة مش هيرجّعوه."""


def is_daily_quota_error(error):
    # جوجل بتكتب "per day" في رسالة الحد اليومي، و"per minute" في الحد المؤقت.
    text = str(error).lower()
    return any(word in text for word in ("per day", "per-day", "perday", "daily"))


# أعطال جوجل المؤقتة (السيرفر مشغول أو بيقطع): المحاولة التانية بترجّعها عادةً.
TRANSIENT_WORDS = (
    "500", "502", "503", "504", "unavailable", "overloaded", "deadline exceeded", "timed out",
)


def is_transient_error(error):
    code = getattr(error, "code", None)
    if isinstance(code, int) and 500 <= code < 600:
        return True
    text = str(error).lower()
    return any(word in text for word in TRANSIENT_WORDS)


def retry_hint(error):
    """الرقم اللي جوجل بتقوله "استنى قد إيه" جوه رسالة الحد."""
    match = re.search(
        r"retry[_ ]?delay['\"]?\s*[:=]\s*['\"]?(\d+(?:\.\d+)?)s?",
        str(error),
        re.IGNORECASE,
    )
    return float(match.group(1)) if match else None


def groq_key():
    """مفتاح Groq من إعدادات التطبيق. لو مش متسجّل بنرجّع فاضي وبنشتغل على جوجل بس."""
    try:
        return str(st.secrets["GROQ_API_KEY"]).strip()
    except Exception:
        return ""


def groq_messages(contents, system):
    """نفس الحوار اللي بيتبعت لجوجل، بصيغة الرسايل اللي Groq بيفهمها."""
    messages = [{"role": "system", "content": system or ""}]
    for content in contents:
        parts = (getattr(content, "parts", None) or []) or []
        text = "".join(getattr(part, "text", "") or "" for part in parts)
        if not text.strip():
            continue
        role = "assistant" if getattr(content, "role", "") == "model" else "user"
        messages.append({"role": role, "content": text})
    return messages


def groq_request(key, model, system, contents):
    """طلب Groq نفسه: نفس التعليمات ونفس الرسايل، بستريمنج."""
    body = json.dumps({
        "model": model,
        "messages": groq_messages(contents, system),
        "temperature": 0.7,
        "stream": True,
        # من غير خطوات التفكير في الرد: عايزين الإجابة بس زي جوجل
        "reasoning_format": "hidden",
    }).encode("utf-8")
    request = urllib.request.Request(
        GROQ_URL,
        data=body,
        method="POST",
        headers={
            "Authorization": "Bearer " + key,
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
            "User-Agent": BROWSER_UA,
        },
    )
    return urllib.request.urlopen(request, timeout=GROQ_TIMEOUT)


def groq_model_stream(key, model, system, contents):
    """ستريمنج موديل واحد من Groq: الرد بيوصل حتة حتة زي جوجل."""
    with groq_request(key, model, system, contents) as response:
        for raw in response:
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data:"):
                continue
            data = line[len("data:"):].strip()
            if data == "[DONE]":
                return
            try:
                piece = json.loads(data)
            except ValueError:
                continue
            for choice in piece.get("choices") or []:
                text = (choice.get("delta") or {}).get("content")
                if text:
                    yield text


def groq_stream(key, system, contents):
    """بنجرب موديلات Groq بالترتيب: لو موديل اتشال، بنكمّل على اللي بعده."""
    last_error = None
    for model in GROQ_MODELS:
        showed = False
        try:
            for piece in groq_model_stream(key, model, system, contents):
                showed = True
                yield piece
            return
        except urllib.error.HTTPError as error:
            last_error = error
            # موديل مش موجود أو اسمه اتغير: نجرب اللي بعده لو لسه مظهرش كلام
            if error.code not in (400, 404) or showed:
                raise
            log_error("groq_model_failed", error)
    if last_error:
        raise last_error


def groq_fallback(error, contents, config):
    """حد جوجل خلص: بنجاوب من Groq بنفس السؤال ونفس نتايج البحث.

    لو مفيش مفتاح، أو Groq كمان وقع، بنرمي نفس خطأ الحد عشان تظهر نفس الجملة
    اللي كانت بتظهر قبل كده، ومفيش أي كلام جديد في الشات.
    """
    key = groq_key()
    if not key:
        raise DailyQuotaExceeded(str(error)) from error
    showed = False
    try:
        for piece in groq_stream(key, config.system_instruction, contents):
            showed = True
            yield piece
    except Exception as groq_error:
        log_error("groq_failed", groq_error)
        raise DailyQuotaExceeded(str(error)) from error
    if not showed:
        log_error("groq_failed", ValueError("groq came back empty"))
        raise DailyQuotaExceeded(str(error)) from error


def model_text(client, contents, config, retries=RETRY_DELAYS):
    """نداء واحد بيرجّع نص كامل: جوجل الأول، ولو حده خلص بنجيب الرد من Groq."""
    try:
        return (reply_text(generate(client, contents, config, retries=retries)) or "").strip()
    except DailyQuotaExceeded as error:
        return "".join(groq_fallback(error, contents, config)).strip()


def generate(client, contents, config, retries=RETRY_DELAYS):
    """بينادي الموديل مرة واحدة. لو الحد المؤقت اتملى أو جوجل كانت مشغولة،
    بيستنى ويجرّب تاني بدل ما يفشل على طول. الحد اليومي بيرفع DailyQuotaExceeded فورًا."""
    delays = list(retries)
    waited = 0
    while True:
        try:
            return client.models.generate_content(model=MODEL, contents=contents, config=config)
        except Exception as error:
            if is_daily_quota_error(error):
                raise DailyQuotaExceeded(str(error)) from error
            if not (is_quota_error(error) or is_transient_error(error)) or not delays:
                log_model_error("model_failed", error)
                raise
            default_wait = delays.pop(0)
            # لو جوجل قالت استنى قد إيه، بنحترم رقمها بدل الاستنى الافتراضي
            wait_for = retry_hint(error) or default_wait
            if waited + wait_for > MAX_RETRY_WAIT:
                log_model_error("model_failed", error)
                raise
            time.sleep(wait_for)
            waited += wait_for


def needs_fresh_info(question):
    text = question.lower()
    return any(word in text for word in LIVE_WORDS)


def system_instruction():
    """تعليمات رفاعي + تاريخ النهاردة عشان يعرف يحكم على الأخبار والأسعار."""
    today = format_reply_time(datetime.now(CAIRO), include_year=True)
    return SYSTEM_INSTRUCTION + f"\n- تاريخ النهاردة: {today} بتوقيت القاهرة."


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


# ===== 4. الملفات: بنقراها عندنا الأول، وبعدين نبعت للموديل اللي محتاجه بس =====
# الطالب بيبعت PDF أو صورة أو Word أو نص. النص بنستخرجه عندنا (أرخص وأسرع ومش
# بياكل من حد الموديل)، والصور والـ PDF اللي طالع من سكانر بس هي اللي بتتبعت
# للموديل كصور. وفيه حدود واضحة عشان الذاكرة على السيرفر تفضل خفيفة.
MAX_FILE_MB = 10
MAX_FILES = 3
MAX_TOTAL_MB = 15
MAX_PAGES = 50
MAX_FILE_CHARS = 60000     # أقصى نص بنبعته من ملف واحد
MAX_TOTAL_CHARS = 120000   # أقصى نص من كل الملفات مع بعض
SCANNED_PDF_CHARS = 40     # أقل من كده نص لكل صفحة يبقى الـ PDF صور مش نص

FILE_EXTS = ("pdf", "png", "jpg", "jpeg", "webp", "docx", "txt")
VISION_EXTS = ("png", "jpg", "jpeg", "webp")
FILE_MIME = {
    "pdf": "application/pdf",
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "webp": "image/webp",
}
FILE_LABEL = {
    "pdf": "PDF", "docx": "Word", "txt": "ملف نصي",
    "png": "صورة", "jpg": "صورة", "jpeg": "صورة", "webp": "صورة",
}

MSG_FILE_BIG = "الملف أكبر من ١٠ ميجا. اضغط الصور أو اعمل تصدير أصغر وابعته تاني."
MSG_FILE_MANY = "٣ ملفات في الرسالة الواحدة كفاية، ابعت الباقي في رسالة تانية."
MSG_FILE_TYPE = "النوع ده مش مدعوم. ابعت PDF، أو صورة (JPG/PNG)، أو Word (DOCX)، أو ملف نصي (TXT)."
MSG_FILE_OLD_WORD = "ملف Word القديم (.doc) مش مدعوم. افتحه واعمله حفظ بصيغة DOCX أو PDF وابعته تاني."
MSG_FILE_HEIC = "صور الآيفون بصيغة HEIC مش مدعومة. حوّلها JPG من إعدادات الكاميرا (Formats ← Most Compatible) وابعتها تاني."
MSG_FILE_PAGES = "الملف أطول من ٥٠ صفحة. ابعت الجزء اللي محتاجه (أول ٥٠ صفحة مثلًا) وأنا أقراه كله."
MSG_FILE_LOCKED = "الملف محمي بكلمة سر. شيل الحماية أو اعمله تصدير من جديد وابعته تاني."
MSG_FILE_BROKEN = "مش قادر أقرا الملف ده. جرّب تعمله تصدير تاني، أو ابعته صورة واضحة."
MSG_FILE_EMPTY = "الملف فاضي أو مفيهوش كلام أقدر أقراه. ابعته تاني أو ابعته صورة واضحة."
MSG_FILE_HEAVY = "الملف كبير على التحليل دلوقتي. ابعت جزء أصغر منه أو صورة أوضح وأنا أكمّل معاك."
MSG_FILE_BUSY = "التحليل واخد وقت أطول من المعتاد. استنى شوية وجرّب تاني، ولو الملف كبير ابعت جزء أصغر."
DEFAULT_FILE_QUESTION = "اقرا الملف ده وقولّي أهم اللي فيه."


class FileProblem(Exception):
    """مشكلة في الملف، ومعاها رسالة تتقال للطالب زي ما هي."""


def file_ext(name):
    name = str(name or "")
    return name.rsplit(".", 1)[-1].lower() if "." in name else ""


def file_size(size):
    if size >= 1024 * 1024:
        return f"{size / (1024 * 1024):.1f} ميجا"
    return f"{max(1, round(size / 1024))} كيلو"


def plain_text(data):
    """نص الملف: UTF-8 الأول، وبعدين ترميز ويندوز العربي، وبعدين اللي نقدر عليه."""
    for codec in ("utf-8-sig", "cp1256"):
        try:
            return data.decode(codec)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", "replace")


def docx_text(data):
    """نص ملف Word: بنقراه من جوه الملف نفسه من غير أي مكتبة زيادة."""
    with zipfile.ZipFile(io.BytesIO(data)) as book:
        xml = book.read("word/document.xml").decode("utf-8", "replace")
    xml = re.sub(r"</w:p>", "\n", xml)
    xml = re.sub(r"<w:tab[^>]*/>", "\t", xml)
    xml = re.sub(r"<w:br[^>]*/>", "\n", xml)
    return unescape(re.sub(r"<[^>]+>", "", xml))


def pdf_text(data):
    """(نص الملف, عدد الصفحات). بيرفع FileProblem لو الملف محمي أو مش مقروء."""
    if PdfReader is None:  # pragma: no cover - المكتبة موجودة في requirements
        raise FileProblem(MSG_FILE_BROKEN)
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            try:
                unlocked = reader.decrypt("")
            except Exception:
                unlocked = 0
            if not unlocked:
                raise FileProblem(MSG_FILE_LOCKED)
        pages = len(reader.pages)
        if pages > MAX_PAGES:
            return "", pages
        text = "\n".join((page.extract_text() or "") for page in reader.pages)
    except FileProblem:
        raise
    except Exception as error:
        log_error("pdf_failed", error)
        raise FileProblem(MSG_FILE_BROKEN) from error
    return text, pages


def read_upload(uploaded):
    """بيحوّل ملف الطالب لحاجة نقدر نبعتلها للموديل.

    بيرجّع (attachment, خطأ): واحد منهم بس بيكون فيه قيمة. النص بيتقرا عندنا،
    والصور بس هي اللي بتتحفظ بايتاتها عشان تتبعت للموديل كصور.
    """
    name = str(getattr(uploaded, "name", "") or "ملف").strip()
    ext = file_ext(name)
    data = uploaded.getvalue() if hasattr(uploaded, "getvalue") else b""
    if not data:
        return None, MSG_FILE_EMPTY
    if len(data) > MAX_FILE_MB * 1024 * 1024:
        return None, MSG_FILE_BIG
    if ext == "doc":
        return None, MSG_FILE_OLD_WORD
    if ext in ("heic", "heif"):
        return None, MSG_FILE_HEIC
    if ext not in FILE_EXTS:
        return None, MSG_FILE_TYPE

    item = {
        "name": name, "ext": ext, "size": len(data), "pages": 1,
        "mime": FILE_MIME.get(ext, ""), "text": "", "data": None, "scanned": False,
    }
    if ext in VISION_EXTS:
        item["data"] = data
        return item, None
    if ext == "pdf":
        try:
            text, pages = pdf_text(data)
        except FileProblem as problem:
            return None, str(problem)
        item["pages"] = pages
        if pages > MAX_PAGES:
            return None, MSG_FILE_PAGES
        text = text.strip()
        if len(text) < SCANNED_PDF_CHARS * max(1, pages):
            # PDF صور (سكانر): بنبعته للموديل كصور، مش نص
            item["scanned"] = True
            item["data"] = data
            return item, None
        item["text"] = text[:MAX_FILE_CHARS]
        return item, None

    try:
        text = docx_text(data) if ext == "docx" else plain_text(data)
    except Exception as error:
        log_error("file_read_failed", error)
        return None, MSG_FILE_BROKEN
    text = text.strip()
    if not text:
        return None, MSG_FILE_EMPTY
    item["text"] = text[:MAX_FILE_CHARS]
    return item, None


def collect_files(uploaded, existing=()):
    """بيضيف ملفات الرسالة على المرفقات، وبيرجّع (المرفقات, رسايل الخطأ)."""
    files = list(existing or ())
    errors = []
    total = sum(len(item.get("data") or b"") for item in files)
    for item in uploaded or ():
        if not hasattr(item, "getvalue"):
            continue  # ده ملف المستخدم شاله من الصندوق قبل الإرسال
        if len(files) >= MAX_FILES:
            if MSG_FILE_MANY not in errors:
                errors.append(MSG_FILE_MANY)
            break
        attachment, error = read_upload(item)
        if error:
            if error not in errors:
                errors.append(error)
            continue
        if any(old["name"] == attachment["name"] and old["size"] == attachment["size"]
               for old in files):
            continue
        if total + len(attachment.get("data") or b"") > MAX_TOTAL_MB * 1024 * 1024:
            if MSG_FILE_BIG not in errors:
                errors.append(MSG_FILE_BIG)
            continue
        total += len(attachment.get("data") or b"")
        files.append(attachment)
    return files, errors


def attachments_header(attachments):
    """سطر بيقول للموديل إيه الملفات اللي معاه، قبل ما يشوفها."""
    lines = []
    for item in attachments:
        if item.get("scanned"):
            label = "PDF ممسوح (صور)"
        else:
            label = FILE_LABEL.get(item["ext"], item["ext"].upper())
        extra = f" — {item['pages']} صفحة" if item.get("pages", 1) > 1 else ""
        lines.append(f"- {item['name']} ({label}{extra})")
    return "الملفات المرفقة مع الرسالة دي:\n" + "\n".join(lines)


def attachment_parts(attachments):
    """أجزاء الملفات اللي بتتبعت للموديل: نص جاهز، أو صورة هو بيقراها."""
    parts = []
    used = 0
    for item in attachments:
        if item.get("data"):
            parts.append(types.Part.from_bytes(data=item["data"], mime_type=item["mime"]))
            continue
        text = item.get("text") or ""
        if not text:
            continue
        if used + len(text) > MAX_TOTAL_CHARS:
            text = text[:max(0, MAX_TOTAL_CHARS - used)] + "\n[اتقص باقي الملف]"
        used += len(text)
        parts.append(types.Part.from_text(text=f"[محتوى الملف: {item['name']}]\n{text}"))
    return parts


# ===== 4. التصفح: بنجيب النتايج والصفحات بنفسنا من غير أي محرك بحث جوجل =====
MAX_REDIRECTS = 4
BLOCKED_SUFFIXES = (".localhost", ".local", ".internal", ".lan", ".home", ".corp")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """بنوقف التحويل التلقائي عشان نفحص كل وجهة بنفسنا قبل ما نفتحها."""

    def redirect_request(self, *args, **kwargs):
        return None


urllib.request.install_opener(urllib.request.build_opener(NoRedirect))


def ip_is_public(value):
    """True بس لو العنوان عام. بيرفض الداخلي والـ loopback والـ link-local والـ metadata."""
    try:
        address = ipaddress.ip_address(str(value).split("%")[0])
    except ValueError:
        return False
    if address.version == 6:
        # عناوين IPv4 جوه IPv6: ::ffff:a.b.c.d و 6to4 و NAT64
        embedded = address.ipv4_mapped
        if embedded is None and address in ipaddress.ip_network("64:ff9b::/96"):
            embedded = ipaddress.ip_address(int(address) & 0xFFFFFFFF)
        if embedded is None and address in ipaddress.ip_network("2002::/16"):
            embedded = ipaddress.ip_address((int(address) >> 80) & 0xFFFFFFFF)
        if embedded is not None:
            return ip_is_public(embedded)
    return address.is_global and not address.is_multicast


def is_public_url(url):
    """بنقبل http و https بس، على بورت عادي، ولأي موقع كل عناوينه عامة."""
    try:
        parts = urllib.parse.urlsplit((url or "").strip())
        host = (parts.hostname or "").lower().rstrip(".")
        port = parts.port
    except ValueError:
        return False
    if parts.scheme not in ("http", "https") or not host:
        return False
    if parts.username is not None or parts.password is not None:
        return False
    if port not in (None, 80, 443):
        return False
    if host == "localhost" or host.endswith(BLOCKED_SUFFIXES) or "." not in host and ":" not in host:
        return False
    try:
        found = socket.getaddrinfo(host, port or (443 if parts.scheme == "https" else 80),
                                   proto=socket.IPPROTO_TCP)
    except (OSError, UnicodeError):
        return False
    addresses = {item[4][0] for item in found}
    return bool(addresses) and all(ip_is_public(item) for item in addresses)


def http_get(url, data=None, timeout=NET_TIMEOUT, user_agent=BROWSER_UA):
    """طلب واحد للنت. بيرجع (كود الحالة، البايتات، الترميز).

    كل وجهة (حتى بعد التحويلات) لازم تعدّي فحص العنوان العام، والتحويلات محدودة.
    """
    body = urllib.parse.urlencode(data).encode("utf-8") if data else None
    for _ in range(MAX_REDIRECTS + 1):
        if not is_public_url(url):
            return 0, b"", "utf-8"
        request = urllib.request.Request(url, data=body, headers={
            "User-Agent": user_agent,
            "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
            "Accept-Language": "ar,en;q=0.8",
        })
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                charset = response.headers.get_content_charset() or "utf-8"
                return response.status, response.read(2_000_000), charset
        except urllib.error.HTTPError as error:
            location = error.headers.get("Location") if error.headers else None
            if error.code in (301, 302, 303, 307, 308) and location:
                url = urllib.parse.urljoin(url, location)
                body = None
                continue
            return error.code, b"", "utf-8"
    return 0, b"", "utf-8"   # تحويلات كتير زيادة


def decode_page(raw, charset):
    """بنحوّل البايتات لنص، وبنجرب أكتر من ترميز لو الأول مش مظبوط."""
    for coding in (charset, "utf-8", "cp1256"):
        if not coding:
            continue
        try:
            return raw.decode(coding, "replace")
        except LookupError:
            continue
    return raw.decode("utf-8", "replace")


def clean_text(fragment):
    """بيشيل التاجات والمسافات الزيادة من جزء HTML.

    مرتين: بعض المصادر (زي موجز جوجل نيوز) بتبعت الوصف متشفّر، فالتاج بيبان
    كنص إلا لو فكّينا التشفير الأول وبعدين شيلنا التاج.
    """
    text = unescape(re.sub(r"<[^>]+>", " ", fragment))
    text = unescape(re.sub(r"<[^>]+>", " ", text))
    return re.sub(r"\s+", " ", text).strip()


class TextReader(HTMLParser):
    """بيمشي على صفحة HTML ويجمع الكلام بس، من غير سكريبت ولا ستايل."""

    BLOCKS = {
        "p", "div", "br", "li", "tr", "td", "section", "article",
        "header", "footer", "h1", "h2", "h3", "h4", "h5", "h6",
    }
    SKIP = {"script", "style", "noscript", "svg", "template", "iframe",
            "nav", "aside", "form", "button", "select"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.title = ""
        self._skip = 0
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self._skip += 1
        if tag == "title":
            self._in_title = True
        if tag in self.BLOCKS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self._skip:
            self._skip -= 1
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._skip:
            return
        if self._in_title:
            self.title += data
            return
        self.parts.append(data)


def page_text(html, limit=PAGE_CHARS):
    """بيرجع (نص الصفحة اللي الموديل هيقراه، عنوان الصفحة)."""
    reader = TextReader()
    try:
        reader.feed(html)
    except Exception:
        pass
    lines = []
    for line in "".join(reader.parts).splitlines():
        line = re.sub(r"\s+", " ", line).strip()
        if line:
            lines.append(line)
    return "\n".join(lines)[:limit], reader.title.strip()


def search_searxng(query):
    """بحث من نسخة SearXNG عامة، ودي أكتر حاجة بتشتغل من سيرفر الاستضافة.

    محركات كتير بترفض IP السيرفر (DuckDuckGo بيرجّع صفحة تحقق، Bing بيرجّع نتايج
    مش بتاعة السؤال، Mojeek وEcosia وBrave بيرجّعوا 403/429)، والنسخة دي بترجّع
    نتايج حقيقية للسؤال. لو نسخة وقفت بنجرّب اللي بعدها.
    """
    for host in SEARX_HOSTS:
        url = f"https://{host}/search?" + urllib.parse.urlencode({"q": query})
        status, raw, charset = http_get(url, timeout=SEARCH_TIMEOUT)
        if status != 200 or not raw:
            continue
        results = parse_searx(decode_page(raw, charset))
        if results:
            return results
    return []


def parse_searx(html):
    """من صفحة نتايج SearXNG: العنوان واللينك والمقتطف لكل نتيجة."""
    results = []
    for block in re.split(r'<article class="result', html)[1:]:
        anchor = re.search(r'<a\b([^>]*class="[^"]*result__a[^"]*"[^>]*)>(.*?)</a>', block, re.S)
        if not anchor:
            continue
        href = re.search(r'href="([^"]+)"', anchor.group(1))
        if not href:
            continue
        link = unescape(href.group(1)).strip()
        if not link.startswith("http"):
            continue
        snippet = re.search(r'<p[^>]*class="[^"]*result__snippet[^"]*"[^>]*>(.*?)</p>', block, re.S)
        results.append({
            "title": clean_text(anchor.group(2)) or link,
            "url": link,
            "snippet": clean_text(snippet.group(1)) if snippet else "",
        })
    return results


def search_mwmbl(query):
    """بحث في فهرس Mwmbl المفتوح (من غير مفتاح ولا تسجيل)."""
    url = "https://api.mwmbl.org/api/v1/search/?" + urllib.parse.urlencode({"s": query})
    status, raw, charset = http_get(url, timeout=SEARCH_TIMEOUT)
    if status != 200 or not raw:
        return []
    try:
        found = json.loads(decode_page(raw, charset))
    except Exception as error:
        log_error("mwmbl_failed", error)
        return []
    results = []
    for item in found if isinstance(found, list) else []:
        if not isinstance(item, dict):
            continue
        link = str(item.get("url") or "").strip()
        if not link.startswith("http"):
            continue
        results.append({
            "title": mwmbl_text(item.get("title")) or link,
            "url": link,
            "snippet": mwmbl_text(item.get("extract")),
        })
    return results


def mwmbl_text(field):
    """Mwmbl بيرجّع العنوان والمقتطف أجزاء، وكل جزء معلّم لو مطابق لكلمة البحث."""
    if isinstance(field, str):
        return clean_text(field)
    if isinstance(field, list):
        return clean_text("".join(
            str(part.get("value", "")) for part in field if isinstance(part, dict)
        ))
    return ""


def news_target(url):
    """لينك خبر Bing بيبقى تحويلة، واللينك الحقيقي جوّه الباراميتر url."""
    parts = urllib.parse.urlsplit(url)
    if "bing.com" not in (parts.hostname or "") or "apiclick" not in parts.path:
        return ""
    target = urllib.parse.parse_qs(parts.query).get("url", [""])[0]
    return target if target.startswith("http") else ""


def parse_rss(html, source=""):
    """من موجز RSS: العنوان واللينك والمقتطف لكل خبر."""
    results = []
    for item in re.findall(r"<item>(.*?)</item>", html, re.S):
        title = re.search(r"<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", item, re.S)
        link = re.search(r"<link>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</link>", item, re.S)
        if not title or not link:
            continue
        url = unescape(link.group(1)).strip()
        if not url.startswith("http"):
            continue
        description = re.search(r"<description>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</description>", item, re.S)
        publisher = re.search(r"<source[^>]*>(.*?)</source>", item, re.S)
        snippet = clean_text(description.group(1)) if description else ""
        name = clean_text(publisher.group(1)) if publisher else source
        real = news_target(url)
        title_text = clean_text(title.group(1)) or url
        if snippet and title_text[:30] in snippet:
            # في موجز جوجل نيوز الوصف بيبقى عنوان الخبر نفسه، فبنستبدله باسم المصدر
            snippet = name or snippet
        elif name and name not in snippet:
            snippet = (name + ": " + snippet).strip(": ")
        results.append({
            "title": title_text,
            "url": real or url,
            # لينك الخبر لو فضل تحويلة مش صفحة، بنعتمد على العنوان والمقتطف
            # بدل ما نضيّع وقت في فتحه.
            "snippet_only": not real,
            "snippet": snippet,
        })
    return results


def search_google_news(query, limit=6):
    """عناوين الأخبار من موجز جوجل نيوز بالعربي (مصر)."""
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode({
        "q": query, "hl": "ar", "gl": "EG", "ceid": "EG:ar",
    })
    status, raw, charset = http_get(url, timeout=SEARCH_TIMEOUT)
    if status != 200 or not raw:
        return []
    return parse_rss(decode_page(raw, charset))[:limit]


def search_bing_news(query, limit=6):
    """عناوين الأخبار من موجز Bing للأخبار."""
    url = "https://www.bing.com/news/search?" + urllib.parse.urlencode({
        "q": query, "format": "RSS",
    })
    status, raw, charset = http_get(url, timeout=SEARCH_TIMEOUT)
    if status != 200 or not raw:
        return []
    return parse_rss(decode_page(raw, charset))[:limit]


def search_wikipedia(query, limit=3):
    """آخر حل: موسوعة ويكيبيديا (عربي الأول وبعدين إنجليزي)."""
    for lang in ("ar", "en"):
        api = f"https://{lang}.wikipedia.org/w/api.php?" + urllib.parse.urlencode({
            "action": "query", "list": "search", "srsearch": query,
            "format": "json", "srlimit": limit,
        })
        status, raw, charset = http_get(api, timeout=SEARCH_TIMEOUT, user_agent=WIKI_UA)
        if status != 200 or not raw:
            continue
        try:
            found = json.loads(decode_page(raw, charset))["query"]["search"]
        except Exception:
            continue
        results = [{
            "title": item["title"],
            "url": f"https://{lang}.wikipedia.org/wiki/" + urllib.parse.quote(item["title"].replace(" ", "_")),
            "snippet": clean_text(item.get("snippet", "")),
        } for item in found]
        if results:
            return results
    return []


AR_TASHKEEL = re.compile(r"[\u064B-\u0652\u0670\u0640]")


def normalize_ar(text):
    """بنوحّد شكل الكلام العربي قبل المقارنة: من غير تشكيل، و"ال" مش بتفرق،
    و(أ إ آ) كلهم ألف، و(ة/ه) و(ى/ي) واحد. من غير كده النتيجة الصح بتتشال
    لأن "الذهب" مش بتساوي "ذهب" في المقارنة الحرفية."""
    text = AR_TASHKEEL.sub("", (text or "").lower())
    for source, target in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ى", "ي"),
                           ("ة", "ه"), ("ؤ", "و"), ("ئ", "ي")):
        text = text.replace(source, target)
    words = []
    for word in re.split(r"\W+", text):
        if not word:
            continue
        if word.startswith("ال") and len(word) > 3:
            word = word[2:]
        words.append(word)
    return words


def relevant_results(results, query):
    """بنشيل النتايج اللي ملهاش علاقة بالسؤال خالص."""
    words = [word for word in normalize_ar(query) if len(word) >= 3]
    if not words:
        return results
    need = min(2, len(words))   # لازم كلمتين على الأقل من السؤال يظهروا في النتيجة
    good = []
    for item in results:
        haystack = " ".join(normalize_ar(item["title"] + " " + item["snippet"]))
        if sum(word in haystack for word in words) >= need:
            good.append(item)
    return good


FILLER_WORDS = {
    "ايه", "إيه", "هو", "هي", "ده", "دي", "دا", "لو", "سمحت", "ممكن", "عايز", "عايزة",
    "قولي", "قوللي", "عرفني", "اعرف", "أعرف", "يا", "رفاعي", "من", "فضلك", "تقدر",
    "please", "tell", "me", "what", "is", "the",
}
TRUSTED_SUFFIXES = (".gov", ".edu", ".gov.eg", ".edu.eg", ".int", ".org.eg")
TRUSTED_HOSTS = (
    "reuters.com", "apnews.com", "bbc.com", "aljazeera.net", "aljazeera.com", "who.int", "un.org",
)
ENCYCLOPEDIAS = ("wikipedia.org", "britannica.com")   # كويسة للمعلومة الثابتة بس، مش للأسعار والأخبار


def clean_query(question):
    """بنحوّل السؤال لكلمات بحث: من غير حشو وعلامات، ولو السؤال عن حاجة حالية بنزود السنة."""
    words = [w for w in re.split(r"[\s؟?!.,،:;\"'()]+", question) if w]
    kept = [w for w in words if w.lower() not in FILLER_WORDS]
    query = " ".join(kept or words)[:200]
    year = str(datetime.now(CAIRO).year)
    if needs_fresh_info(question) and year not in query:
        query += " " + year
    return query


AR_DATE_RE = re.compile(r"(\d{1,2})\s*(" + "|".join(MONTHS) + r")\s*(20\d{2})?")
ISO_DATE_RE = re.compile(r"(20\d{2})-(\d{1,2})-(\d{1,2})")
SHORT_DATE_RE = re.compile(r"(\d{1,2})[-/](\d{1,2})[-/](20\d{2})")


def item_date(item):
    """تاريخ نشر النتيجة لو مكتوب في العنوان أو المقتطف، وإلا None.

    بنستخدمه عشان نفضّل نتيجة النهارده على مقال قديم، ونقول للموديل إن
    الرقم اللي في المقال القديم مش بتاع النهارده.
    """
    text = (item.get("title") or "") + " " + (item.get("snippet") or "")
    today = datetime.now(CAIRO).date()
    match = ISO_DATE_RE.search(text)
    if match:
        year, month, day = (int(part) for part in match.groups())
    else:
        match = SHORT_DATE_RE.search(text)
        if match:
            day, month, year = (int(part) for part in match.groups())
        else:
            match = AR_DATE_RE.search(text)
            if not match:
                return None
            day, month_name, year = match.groups()
            day, month = int(day), MONTHS.index(month_name) + 1
            year = int(year) if year else today.year
    try:
        found = datetime(year, month, day).date()
    except ValueError:
        return None
    if found.year < 2000 or found > today:
        return None
    return found


def item_age(item, today=None):
    """النتيجة عمرها كام يوم، أو None لو تاريخها مش معروف."""
    date = item_date(item)
    if not date:
        return None
    return ((today or datetime.now(CAIRO).date()) - date).days


def recency_bonus(item, today):
    """بونص للنتيجة الحديثة، وعقوبة للقديمة، عشان الترتيب يفضّل النهارده."""
    age = item_age(item, today)
    if age is None:
        return 0
    if age <= 0:
        return 3
    if age <= 2:
        return 1.5
    if age <= 7:
        return 0
    return -2


def url_key(url):
    """مفتاح بيخلي نفس الصفحة بلينكات مختلفة شوية تتحسب مرة واحدة."""
    parts = urllib.parse.urlsplit(url.strip())
    host = (parts.hostname or "").lower()
    if host.startswith("www.") or host.startswith("m."):
        host = host.split(".", 1)[1]
    return host + parts.path.rstrip("/").lower()


def authority(url, fresh=False):
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    if not fresh and any(host == h or host.endswith("." + h) for h in ENCYCLOPEDIAS):
        return 2
    if any(host == h or host.endswith("." + h) for h in TRUSTED_HOSTS):
        return 2
    return 1 if host.endswith(TRUSTED_SUFFIXES) else 0


def merge_results(groups, limit=SEARCH_RESULTS, fresh=False):
    """بيدمج نتايج كذا محرك: بيشيل المكرر، بيفضّل المواقع الموثوقة، وأقصى نتيجتين من كل موقع."""
    seen, merged = set(), []
    for rank_in_group, group in enumerate(zip(*[g + [None] * (max(map(len, groups)) - len(g)) for g in groups])):
        for item in group:
            if item and url_key(item["url"]) not in seen:
                seen.add(url_key(item["url"]))
                merged.append((rank_in_group, item))
    today = datetime.now(CAIRO).date()
    if fresh:
        # فيه نتايج من يومين لتحت؟ يبقى المقالات القديمة مش هنبعتاها للموديل
        # عشان ميقولش رقم قديم على إنه بتاع النهارده.
        if any(item_age(item, today) is not None and item_age(item, today) <= 2
               for _, item in merged):
            merged = [(rank, item) for rank, item in merged
                      if item_age(item, today) is None or item_age(item, today) <= 7]
    merged.sort(key=lambda pair: (pair[0] - authority(pair[1]["url"], fresh) * 1.5
                                  - recency_bonus(pair[1], today)))
    per_host, final = {}, []
    for _, item in merged:
        host = (urllib.parse.urlsplit(item["url"]).hostname or "").lower()
        if per_host.get(host, 0) >= 2:
            continue
        per_host[host] = per_host.get(host, 0) + 1
        final.append(item)
    return final[:limit]


def run_engine(engine, query):
    """بينفّذ مصدر بحث واحد. لو المصدر وقع بنرجّع فاضي ونكمّل على اللي بعده."""
    try:
        results = engine(query)
    except Exception as error:
        log_error("search_source_failed", error)
        return []
    return relevant_results(results, query)


def web_search(query):
    """بيدوّر في أكتر من مصدر مع بعض (من غير جوجل) ويدمج النتايج من غير تكرار.

    المصادر دي هي اللي بترجّع نتايج فعلية من سيرفر استضافة (IP داتا سنتر):
    نسخة SearXNG عامة، فهرس Mwmbl المفتوح، وموجزات أخبار عربي لو السؤال محتاج
    معلومة حالية. أي مصدر بيرفض أو بيقع بيسيب مكانه للي بعده.
    """
    query = (query or "").strip()
    if not query:
        return []
    fresh = needs_fresh_info(query)
    engines = [search_searxng, search_mwmbl]
    if fresh:
        engines += [search_google_news, search_bing_news]
    with ThreadPoolExecutor(max_workers=len(engines)) as pool:
        futures = [pool.submit(run_engine, engine, query) for engine in engines]
        groups = [future.result() for future in futures]
    results = merge_results([group for group in groups if group], fresh=fresh)
    if len(results) < 2 and not fresh:   # الموسوعة مش مصدر أسعار ولا أخبار
        wiki = run_engine(search_wikipedia, query)
        results = merge_results([group for group in (results, wiki) if group])
    return results


def read_with_reader(url):
    """قارئ خارجي بسيط بيفتح الصفحات اللي بتمنع القراءة المباشرة."""
    if not is_public_url(url):
        return "", ""   # القارئ الخارجي ميشوفش غير المواقع العامة
    status, raw, charset = http_get("https://r.jina.ai/" + url, timeout=20)
    if status != 200 or not raw:
        return "", ""
    text = decode_page(raw, charset)
    title = ""
    match = re.search(r"^Title:\s*(.+)$", text, re.M)
    if match:
        title = match.group(1).strip()
    body = text.split("Markdown Content:", 1)[-1]
    return re.sub(r"\n{3,}", "\n\n", body).strip()[:PAGE_CHARS], title


def read_from_archive(url):
    """طريقة تانية لقراية الصفحات اللي بتمنع الجلب العادي: آخر نسخة محفوظة في أرشيف الإنترنت."""
    if not is_public_url(url):
        return "", ""
    api = "https://archive.org/wayback/available?" + urllib.parse.urlencode({"url": url})
    status, raw, charset = http_get(api, timeout=6)
    if status != 200 or not raw:
        return "", ""
    try:
        closest = json.loads(decode_page(raw, charset))["archived_snapshots"]["closest"]
        snapshot, stamp = closest["url"], closest["timestamp"]
    except Exception:
        return "", ""
    status, raw, charset = http_get(snapshot, timeout=8)
    if status != 200 or not raw:
        return "", ""
    text, title = page_text(decode_page(raw, charset))
    if not text:
        return "", ""
    note = f"[نسخة محفوظة من الأرشيف بتاريخ {stamp[:4]}-{stamp[4:6]}-{stamp[6:8]}، ممكن تكون قديمة]\n"
    return note + text, title


def fetch_page(url):
    """بيفتح لينك ويقرا نص الصفحة. بيرجع dict أو None لو مش راضي يفتح."""
    url = (url or "").strip()
    try:
        if not is_public_url(url):
            return None
        status, raw, charset = http_get(url, timeout=8)
        text, title = "", ""
        if status == 200 and raw:
            text, title = page_text(decode_page(raw, charset))
        for fallback in (read_with_reader, read_from_archive):
            if len(text) >= 200:
                break
            # صفحات كتير بتمنع القراءة المباشرة أو بتعتمد على جافاسكريبت
            other_text, other_title = fallback(url)
            if len(other_text) > len(text):
                text, title = other_text, other_title or title
    except Exception as error:
        # أي عطل في الشبكة أو في الصفحة نفسها: بنسجّله ونكمّل كأن الصفحة مش راضية تفتح
        log_error("page_failed", error)
        return None
    if len(text) < 120:
        return None
    return {"url": url, "title": title or url, "text": text}


@st.cache_data(show_spinner=False, ttl=PAGE_CACHE_SECONDS, max_entries=100)
def cached_page(url):
    """كاش قصير للصفحات عشان نفس الصفحة متتجابش تاني كل مرة. الفشل مش بيتخزن."""
    page = fetch_page(url)
    if page is None:
        raise LookupError(url)
    return page


def read_page(url):
    try:
        return cached_page(url)
    except Exception:
        return None


def read_pages(results, count=READ_PAGES, deadline=READ_DEADLINE):
    """بيقرا أول صفحات من النتايج بالتوازي. بيكمّل أول ما تتقري صفحتين كويسين أو الوقت يخلص،
    والصفحة البطيئة بتتساب."""
    # نتايج الأخبار لينكاتها تحويلات مش صفحات، فمش بنضيّع وقت في فتحها
    urls = [item["url"] for item in results if not item.get("snippet_only")][:count]
    pool = ThreadPoolExecutor(max_workers=max(1, len(urls)))
    pending = {pool.submit(read_page, url): url for url in urls}
    pages, end = [], time.monotonic() + deadline
    try:
        while pending and time.monotonic() < end:
            done, _ = wait(pending, timeout=end - time.monotonic(), return_when=FIRST_COMPLETED)
            if not done:
                break
            for future in done:
                pending.pop(future)
                try:
                    page = future.result()
                except Exception as error:
                    log_error("page_failed", error)
                    page = None
                if page and len(page["text"]) >= GOOD_PAGE_CHARS:
                    pages.append(page)
            if len(pages) >= ENOUGH_PAGES:
                break
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    order = {url: number for number, url in enumerate(urls)}
    return sorted(pages, key=lambda page: order.get(page["url"], 99))


def search_and_read(query):
    """بحث + قراية أهم الصفحات. بيرجع (نص للموديل، النتايج، الصفحات اللي اتقرت)."""
    try:
        results = web_search(query)
    except Exception as error:
        # البحث نفسه وقع: بنرجّع مفيش نتايج بدل ما السؤال كله يفشل
        log_error("search_failed", error)
        return "", [], []
    if not results:
        return "", [], []
    pages = read_pages(results)
    text = format_results(results)
    if pages:
        text += "\n\nنص الصفحات اللي اتقرت (اعتمد عليه مش على المقتطفات):\n"
        for page in pages:
            text += f'\n--- {page["title"]}\n{page["url"]}\n{page["text"][:PER_PAGE_CHARS]}\n'
    return text, results, pages


def search_for(question, sources):
    """بندور بنفسنا على السؤال ونجهّز النص اللي الموديل هيقراه.

    بيرجع (نص للموديل، النتايج، الصفحات). لو البحث وقع بنرجّع فاضي بدل ما السؤال يفشل.
    """
    try:
        found, results, pages = search_and_read(clean_query(question))
    except Exception as error:
        log_error("search_failed", error)
        return "", [], []
    for item in results:
        sources.setdefault(item["url"], item["title"])
    for page in pages:
        sources[page["url"]] = page["title"]
    return found, results, pages


def question_with_results(question, found):
    """سؤال المستخدم + نتايج البحث في نفس الرسالة.

    بنبعته في دور واحد بس (مش رسالة زيادة بعد السؤال) عشان الحوار يفضل نضيف.
    """
    return types.Content(role="user", parts=[types.Part.from_text(
        text=question
             + "\n\nدي نتايج بحث حديثة من النت مع نص أهم الصفحات. اقراها وجاوب منها على طول:\n\n"
             + found
    )])


def format_results(results):
    """بنرتّب نتايج البحث في نص مفهوم للموديل، ومعاها تاريخ النشر."""
    lines = []
    today = datetime.now(CAIRO).date()
    for number, item in enumerate(results, start=1):
        head = f'{number}. {item["title"]}'
        # لينكات الأخبار اللي مش صفحات مش بنبعتاها، المصدر مذكور في المقتطف
        if not item.get("snippet_only"):
            head += "\n" + item["url"]
        date = item_date(item)
        if date and date < today:
            # تاريخ قديم بيظهر جنب النتيجة، فالموديل ميقولش الرقم ده على إنه النهارده
            head += f" (منشور {date.day} {MONTHS[date.month - 1]})"
        lines.append(head + "\n" + item["snippet"])
    return "\n\n".join(lines)


# ===== 4.5 الأرقام الحية: أسعار وعملات وطقس من مصادر بيانات مباشرة =====
# أسئلة زي "سعر الذهب النهارده" أو "الطقس في القاهرة" كانت بتتعامل زي أي سؤال
# بحث: بندوّر في الأخبار ونقرا الصفحات. لكن الصفحة اللي بتطلع بتكون أحيانًا
# قديمة أو من غير الرقم نفسه، فالموديل كان بيقول إنه مش قادر يتأكد، وكمان
# الاستنى كان ٨ ثواني. المصادر دي بترجّع الرقم بنفسه في أقل من ثانية، فالإجابة
# بتطلع دقيقة وبسرعة ومن غير أي استهلاك لحد جوجل.
LIVE_API_TIMEOUT = 4
GOLD_API = "https://api.gold-api.com/price/"
FX_API = "https://open.er-api.com/v6/latest/USD"
CRYPTO_API = ("https://api.coingecko.com/api/v3/simple/price"
              "?ids=bitcoin,ethereum&vs_currencies=usd")
WEATHER_API = "https://api.open-meteo.com/v1/forecast"
OUNCE_GRAMS = 31.1034768

# المدن اللي بنعرف إحداثياتها، عشان سؤال الطقس يبقى دقيق من غير بحث
CITY_COORDS = {
    "القاهرة": (30.0444, 31.2357), "القاهره": (30.0444, 31.2357),
    "الجيزة": (30.0131, 31.2089), "الجيزه": (30.0131, 31.2089),
    "الإسكندرية": (31.2001, 29.9187), "الاسكندرية": (31.2001, 29.9187),
    "اسكندرية": (31.2001, 29.9187), "المنصورة": (31.0409, 31.3785),
    "طنطا": (30.7865, 31.0004), "المنيا": (28.1099, 30.7503),
    "أسيوط": (27.1809, 31.1837), "اسيوط": (27.1809, 31.1837),
    "أسوان": (24.0889, 32.8998), "اسوان": (24.0889, 32.8998),
    "الأقصر": (25.6872, 32.6396), "الاقصر": (25.6872, 32.6396),
    "بورسعيد": (31.2653, 32.3019), "السويس": (29.9668, 32.5498),
    "الإسماعيلية": (30.5965, 32.2715), "دمياط": (31.4165, 31.8133),
    "شرم الشيخ": (27.9158, 34.3300), "الغردقة": (27.2579, 33.8116),
    "مرسى مطروح": (31.3543, 27.2373),
}
WEATHER_TEXT = {
    0: "سما صافية", 1: "صافي غالبًا", 2: "غيوم متفرقة", 3: "غيوم", 45: "شبورة",
    48: "شبورة متجمدة", 51: "رذاذ خفيف", 53: "رذاذ", 55: "رذاذ كثيف",
    61: "مطر خفيف", 63: "مطر", 65: "مطر غزير", 66: "مطر متجمد", 67: "مطر متجمد غزير",
    71: "تلج خفيف", 73: "تلج", 75: "تلج كثيف", 77: "حبيبات تلج",
    80: "زخات مطر خفيفة", 81: "زخات مطر", 82: "زخات مطر غزيرة",
    85: "زخات تلج", 86: "زخات تلج كثيفة", 95: "رعد وبرق",
    96: "رعد وبرق مع تلج", 99: "رعد وبرق شديد",
}

# كلمات كل نوع: بنعرف منها إيه الأرقام اللي السؤال عايزها
LIVE_KIND_WORDS = {
    "gold": ("ذهب", "الدهب", "دهب", "gold", "فضة", "فضه", "silver", "أونصة", "اونصة", "ounce"),
    "fx": ("دولار", "يورو", "ريال", "درهم", "دينار", "استرليني", "عملة", "عملات",
           "صرف", "dollar", "euro", "usd", "eur", "ريال سعودي"),
    "crypto": ("بيتكوين", "بتكوين", "ايثيريوم", "إيثيريوم", "bitcoin", "btc",
               "ethereum", "eth", "crypto", "عملة رقمية", "عملات رقمية"),
    "weather": ("طقس", "الجو", "حرارة", "درجة الحرارة", "مطر", "weather", "temperature"),
    "time": ("الساعة كام", "الساعه كام", "كام الساعة", "كام الساعه", "الوقت دلوقتي",
             "تاريخ النهارده", "تاريخ اليوم", "what time", "today's date"),
}
# سؤال شرح مش سؤال رقم: لو فيه واحدة من دي بنسيبها للبحث والموديل
LIVE_EXPLAIN_WORDS = (
    "ليه", "إزاي", "ازاي", "اشرح", "اشرحي", "يعني إيه", "يعني ايه", "الفرق بين",
    "قصة", "معلومات عن", "تاريخ الذهب", "why", "how to", "explain",
)
LIVE_PRICE_CUES = (
    "سعر", "أسعار", "اسعار", "بكام", "كام", "النهارده", "النهاردة", "دلوقتي",
    "الآن", "الان", "حالا", "price", "rate", "cost",
)
CURRENCY_LABELS = {
    "EGP": "الدولار", "EUR": "اليورو", "SAR": "الريال السعودي",
    "AED": "الدرهم الإماراتي", "GBP": "الجنيه الاسترليني",
    "KWD": "الدينار الكويتي", "QAR": "الريال القطري", "JOD": "الدينار الأردني",
}


def http_json(url, timeout=LIVE_API_TIMEOUT):
    """بنجيب JSON من مصدر بيانات. أي عطل بيرجّع None بدل ما يوقف الرد."""
    try:
        status, raw, charset = http_get(url, timeout=timeout)
        if status != 200 or not raw:
            return None
        return json.loads(raw.decode(charset or "utf-8", "replace"))
    except Exception as error:
        log_error("live_source_failed", error)
        return None


def fmt_num(value, digits=0):
    """رقم مقروء: 3,657.75 بدل 3657.7500001."""
    return f"{value:,.{digits}f}"


def live_kinds(question):
    """بيرجّع أنواع الأرقام اللي السؤال عايزها، أو مجموعة فاضية لو مش سؤال رقم."""
    text = (question or "").lower()
    if not text.strip():
        return set()
    if any(word in text for word in LIVE_EXPLAIN_WORDS):
        return set()
    # سؤال عن سنة قديمة مش سؤال عن النهارده
    year = str(datetime.now(CAIRO).year)
    for match in re.finditer(r"\b(19\d{2}|20\d{2})\b", text):
        if match.group(1) != year:
            return set()
    kinds = {kind for kind, words in LIVE_KIND_WORDS.items()
             if any(word in text for word in words)}
    if not kinds:
        return set()
    if "time" in kinds:
        return {"time"}
    if "weather" in kinds or any(word in text for word in LIVE_PRICE_CUES):
        return kinds
    return set()


def pick_city(question):
    """بيختار المدينة من السؤال، والقاهرة لو مفيش مدينة معروفة."""
    text = question or ""
    for name in sorted(CITY_COORDS, key=len, reverse=True):
        if name in text:
            return name, CITY_COORDS[name]
    return "القاهرة", CITY_COORDS["القاهرة"]


def gold_quote():
    data = http_json(GOLD_API + "XAU")
    if not data or not data.get("price"):
        return None
    return {"usd_oz": float(data["price"]), "updated": str(data.get("updatedAt") or "")}


def silver_quote():
    data = http_json(GOLD_API + "XAG")
    if not data or not data.get("price"):
        return None
    return float(data["price"])


def fx_rates():
    data = http_json(FX_API)
    if not data or data.get("result") != "success":
        return None
    return data.get("rates") or None


def crypto_quote():
    return http_json(CRYPTO_API)


def weather_quote(question):
    city, (lat, lon) = pick_city(question)
    url = (f"{WEATHER_API}?latitude={lat}&longitude={lon}"
           "&current=temperature_2m,weather_code,wind_speed_10m"
           "&daily=temperature_2m_max,temperature_2m_min"
           "&timezone=Africa%2FCairo&forecast_days=1")
    data = http_json(url)
    if not data or not data.get("current"):
        return None
    return {"city": city, "current": data["current"], "daily": data.get("daily") or {}}


def live_numbers_answer(question):
    """إجابة فورية من مصادر بيانات مباشرة، أو None لو السؤال مش من النوع ده."""
    kinds = live_kinds(question)
    if not kinds:
        return None
    if kinds == {"time"}:
        now = datetime.now(CAIRO)
        return (f"الساعة دلوقتي {format_reply_time(now, include_year=True)} بتوقيت القاهرة.",
                ())
    data = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = {}
        wants_silver = any(word in question.lower() for word in ("فضة", "فضه", "silver"))
        if "gold" in kinds:
            jobs["gold"] = pool.submit(gold_quote)
            if wants_silver:
                jobs["silver"] = pool.submit(silver_quote)
        if "fx" in kinds or "gold" in kinds:
            jobs["fx"] = pool.submit(fx_rates)
        if "crypto" in kinds:
            jobs["crypto"] = pool.submit(crypto_quote)
        if "weather" in kinds:
            jobs["weather"] = pool.submit(weather_quote, question)
        for name, job in jobs.items():
            try:
                data[name] = job.result()
            except Exception as error:
                log_error("live_source_failed", error)
                data[name] = None
    lines, sources = [], []
    gold, fx = data.get("gold"), data.get("fx") or {}
    egp = fx.get("EGP")
    if gold:
        lines.append(f"• الذهب عالميًا: الأونصة {fmt_num(gold['usd_oz'], 2)} دولار.")
        if egp:
            gram24 = gold["usd_oz"] / OUNCE_GRAMS * egp
            lines.append(f"• بالجنيه: الجرام عيار 24 حوالي {fmt_num(gram24)} جنيه، "
                         f"وعيار 21 حوالي {fmt_num(gram24 * 0.875)} جنيه.")
            lines.append(f"• الأرقام بالجنيه محسوبة من سعر الأونصة العالمي وسعر الدولار "
                         f"({fmt_num(egp, 2)})، من غير مصنعية ولا هامش الصاغة، "
                         "فسعر السوق المحلي بيزيد شوية.")
        sources.append(("سعر الذهب والفضة العالمي (Gold API)", "https://gold-api.com"))
    silver = data.get("silver")
    if silver:
        lines.append(f"• الفضة عالميًا: الأونصة {fmt_num(silver, 2)} دولار.")
    if fx and "fx" in kinds:
        if egp:
            lines.append(f"• الدولار: {fmt_num(egp, 2)} جنيه (سعر مرجعي، البنوك بتفرق حاجات بسيطة).")
            wanted = [code for code in ("EUR", "SAR", "AED", "GBP", "KWD", "QAR", "JOD")
                      if code in fx and CURRENCY_LABELS[code].split()[0] in question]
            for code in wanted:
                lines.append(f"• {CURRENCY_LABELS[code]}: {fmt_num(egp / fx[code], 2)} جنيه.")
            sources.append(("أسعار العملات (ExchangeRate-API)", "https://www.exchangerate-api.com"))
    crypto = data.get("crypto") or {}
    if crypto.get("bitcoin") or crypto.get("ethereum"):
        text = question.lower()
        generic = any(word in text for word in ("عملة رقمية", "عملات رقمية", "crypto", "كوين"))
        if crypto.get("bitcoin") and (generic or "بيتكوين" in text or "بتكوين" in text
                                      or "btc" in text or "bitcoin" in text):
            lines.append(f"• البيتكوين: {fmt_num(crypto['bitcoin']['usd'])} دولار.")
        if crypto.get("ethereum") and (generic or "ايثيريوم" in text or "إيثيريوم" in text
                                       or "eth" in text or "ethereum" in text):
            lines.append(f"• الإيثيريوم: {fmt_num(crypto['ethereum']['usd'], 2)} دولار.")
        sources.append(("أسعار العملات الرقمية (CoinGecko)", "https://www.coingecko.com"))
    weather = data.get("weather")
    if weather:
        current, daily = weather["current"], weather["daily"]
        temp = current.get("temperature_2m")
        desc = WEATHER_TEXT.get(int(current.get("weather_code") or 0), "")
        line = f"• الطقس في {weather['city']} دلوقتي: {fmt_num(temp, 1)}°"
        lines.append(line + (f"، {desc}." if desc else "."))
        high = (daily.get("temperature_2m_max") or [None])[0]
        low = (daily.get("temperature_2m_min") or [None])[0]
        if high is not None and low is not None:
            lines.append(f"• النهاردة: من {fmt_num(low)}° لـ {fmt_num(high)}°.")
        sources.append(("حالة الجو (Open-Meteo)", "https://open-meteo.com"))
    if not lines:
        return None
    stamp = format_reply_time(datetime.now(CAIRO))
    head = f"دي الأرقام دلوقتي (آخر تحديث {stamp} بتوقيت القاهرة):\n\n"
    tail = "\n\nلو عايز تفاصيل أكتر عن أي رقم، قولي وأنا أكمّل معاك."
    return head + "\n".join(lines) + tail, tuple(sources)


# ===== نداء الموديل: من غير أدوات خالص =====
# الأدوات (function calling) اتشالت من التطبيق كله. الموديل كان بيرجّع functionCall
# في رده، ولما الحوار يتبعت تاني في النداء اللي بعده جوجل بترفضه بـ
# 400 INVALID_ARGUMENT (Function call is missing a thought_signature)، والرفض ده
# كان بيوصل للصفحة على إنه "مش قادر يجاوب". دلوقتي التطبيق هو اللي بيدوّر ويقرا
# الصفحات ويدّي الموديل النتايج ونصها في نفس الرسالة، فمفيش أي functionCall بيتولد
# ولا بيتعاد إرساله.


def reply_text(response):
    """بنجمع نص الرد من الرد اللي رجع من الموديل."""
    parts = []
    for candidate in response.candidates or []:
        for part in (candidate.content.parts if candidate.content else []) or []:
            text = getattr(part, "text", None)
            if text:
                parts.append(text)
    return "".join(parts).strip()


def browse_config(extra=""):
    """إعدادات النداء العادي: شخصية رفاعي وتعليمات التصفح، من غير أي أدوات."""
    return types.GenerateContentConfig(
        system_instruction=system_instruction() + BROWSE_INSTRUCTION + extra,
        temperature=0.7,
    )


def visible_stream(pieces):
    """بيبعت كلام الموديل للمستخدم أول بأول، بس بيمسك علامة [[NEEDS_LIVE_INFO]].

    العلامة دي كلام داخلي بين التطبيق والموديل، مش المفروض تظهر في الشات.
    """
    held = ""
    for piece in pieces:
        held += piece
        stripped = held.strip()
        if stripped and NEEDS_LIVE_INFO.startswith(stripped):
            # ممكن تكون بداية العلامة: بنستنى لحد ما تتوضّح
            continue
        if NEEDS_LIVE_INFO in held:
            held = held.replace(NEEDS_LIVE_INFO, "")
            if not held.strip():
                held = ""
                continue
        yield held
        held = ""
    if held.strip() and NEEDS_LIVE_INFO not in held \
            and not NEEDS_LIVE_INFO.startswith(held.strip()):
        yield held


def stream_round(client, contents, config, fallback=True):
    """بينادي الموديل ستريمنج وبيبعت حتت الرد أول بأول.

    لو الحد المؤقت اتملى أو جوجل كانت مشغولة، بيستنى ويجرّب تاني قبل ما يستسلم.
    """
    delays = list(RETRY_DELAYS)
    waited = 0
    while True:
        showed = False
        try:
            stream = client.models.generate_content_stream(
                model=MODEL, contents=contents, config=config
            )
            for chunk in stream:
                for candidate in chunk.candidates or []:
                    parts = (candidate.content.parts if candidate.content else []) or []
                    for part in parts:
                        text = getattr(part, "text", None)
                        if text:
                            showed = True
                            yield text
            return
        except Exception as error:
            if is_daily_quota_error(error):
                if showed or not fallback:
                    raise DailyQuotaExceeded(str(error)) from error
                # الحد اليومي خلص: بنكمّل على Groq بدل ما السؤال ينتهي بالرسالة الهادية
                yield from groq_fallback(error, contents, config)
                return
            # بنجرّب تاني بس لو مفيش كلام ظهر للمستخدم
            if (showed or not delays
                    or not (is_quota_error(error) or is_transient_error(error))):
                log_model_error("model_failed", error)
                if not showed and is_quota_error(error) and fallback:
                    # الحد فضل متملي بعد المحاولات: نفس الحل، نجاوب من Groq
                    yield from groq_fallback(error, contents, config)
                    return
                raise
            default_wait = delays.pop(0)
            wait_for = retry_hint(error) or default_wait
            if waited + wait_for > MAX_RETRY_WAIT:
                log_model_error("model_failed", error)
                raise
            time.sleep(wait_for)
            waited += wait_for


def browse_answer(client, contents, question, result):
    """بيدوّر بنفسه لو السؤال محتاج معلومة حالية، وبعدها نداء واحد للموديل ستريمنج.

    لو الموديل مرجّعش كلام (أو طلب يتأكد من النت بعلامة [[NEEDS_LIVE_INFO]])، بندور
    وبنبعتله النتايج في نداء تاني بدل ما السؤال ينتهي بالرسالة الهادية.

    بيسيب في result: المصادر، وهل قريت صفحات، وهل حاول يتصفح.
    """
    sources = result["sources"]
    found, results, pages = "", [], []
    sent = False

    # سؤال محتاج معلومة حالية: بندور بنفسنا وندي الموديل النتايج ونص أهم الصفحات
    # في نفس الرسالة، عشان السؤال يخلص في نداء واحد.
    if needs_fresh_info(question):
        result["tried"] = True
        found, results, pages = search_for(question, sources)
        if results:
            result["browsed"] = True
            contents[-1] = question_with_results(question, found)
            sent = True

    answer = ""
    for piece in visible_stream(stream_round(client, contents, browse_config())):
        answer += piece
        yield piece
    if answer.strip():
        return

    # الموديل مرجّعش كلام: بندور (لو لسه) ونبعتله النتايج في نداء تاني
    if not results:
        result["tried"] = True
        found, results, pages = search_for(question, sources)
    if not results:
        return
    result["browsed"] = True
    if not sent:
        contents[-1] = question_with_results(question, found)
    for piece in visible_stream(stream_round(
            client, contents, browse_config("\n- جاوب دلوقتي من نتايج البحث دي على طول."))):
        yield piece


def without_browsing_config():
    """إعدادات الرد من غير نت خالص — بنستخدمها لو التصفح وقف بسبب حد الاستخدام."""
    instruction = (
        "التصفح مش متاح دلوقتي. رد عادي على الأسئلة العامة من معرفتك. "
        "لا تخمّن أخبار أو أسعار حالية ولا تعرض معلومة قديمة على إنها جديدة. "
        f"لو الإجابة محتاجة تحقق مباشر ومش ممكن تجاوب من غيره، اكتب العلامة دي فقط: {NEEDS_LIVE_INFO}"
    )
    return types.GenerateContentConfig(
        system_instruction=system_instruction() + "\n" + instruction,
        temperature=0.7,
    )


def answer_without_browsing(client, contents, retries=RETRY_DELAYS):
    """رد من غير نت خالص كنص جاهز (جوجل، ولو حده خلص Groq)."""
    return model_text(client, contents, without_browsing_config(), retries=retries)


def answer_from_web(client, contents, question, found):
    """بديل لو جوجل رفضت النداء نفسه: بنبعت السؤال مع نتايج البحث في دور واحد."""
    return model_text(
        client,
        list(contents[:-1]) + [question_with_results(question, found)],
        types.GenerateContentConfig(
            system_instruction=system_instruction() + BROWSE_INSTRUCTION,
            temperature=0.7,
        ),
        retries=(),
    )


# ===== حفظ المحادثات في جدول Supabase المجاني =====
CHAT_NOTE = "المحادثة بتتحفظ لمراجعة الأخطاء وتحسين الخدمة."


def save_chat(question, answer):
    """بيحفظ السؤال والرد مع الوقت في Supabase. لو الإعدادات ناقصة أو حصل أي عطل بيسكت."""
    try:
        base = str(st.secrets["SUPABASE_URL"]).strip().rstrip("/")
        key = str(st.secrets["SUPABASE_KEY"]).strip()
        if not base.startswith("https://") or not key:
            return
        row = {
            "created_at": datetime.now(CAIRO).isoformat(),
            "question": question,
            "answer": answer,
        }
        request = urllib.request.Request(
            base + "/rest/v1/chats",
            data=json.dumps(row).encode("utf-8"),
            method="POST",
            headers={
                "apikey": key,
                "Authorization": "Bearer " + key,
                "Content-Type": "application/json",
                "Prefer": "return=minimal",
            },
        )
        with urllib.request.urlopen(request, timeout=5):
            pass
    except Exception as error:
        # الحفظ مش جزء من الرد: لو وقع بنسجّله في اللوج وبس
        log_error("save_failed", error)


# 5. الكاش: بنحفظ الردود الناجحة يومين لنفس السؤال ونفس سياق المحادثة،
# عشان السؤال المتكرر يطلع على طول ومن غير أي نداء للموديل.
# الكاش واحد لكل الزوار على نفس السيرفر (مش لكل جلسة)، فاللجنة لو سألت نفس
# الأسئلة القليلة كل واحد ياخد الرد المحفوظ على طول من غير ما يستهلك أي طلب.
CACHE_TTL_SECONDS = 12 * 60 * 60   # الردود العادية بتفضل ١٢ ساعة
# رقم نسخة الكاش: لما منطق الرد يتغير، بنكبّر الرقم ده فالردود القديمة اللي في
# الذاكرة بتتساب ومحدش بياخدها، من غير ما نستنى السيرفر يعيد التشغيل.
CACHE_VERSION = 2
# سؤال عن رقم حي (سعر/طقس/نتيجة) إجابته بتقدم بسرعة، فالكاش بتاعه ١٠ دقايق بس
LIVE_CACHE_TTL = 10 * 60
CACHE_MAX_ENTRIES = 300


@st.cache_resource(show_spinner=False)
def shared_reply_cache():
    """الكاش المشترك: قاموس واحد وقفل واحد لكل الزوار على نفس السيرفر."""
    return {"entries": {}, "lock": threading.Lock()}


def reply_cache():
    """بنرجّع الكاش المشترك، وبنحط قاموسه في الجلسة عشان يفضل متاح لأي كود بيقراه."""
    cache = shared_reply_cache()
    try:
        st.session_state["reply_cache"] = cache["entries"]
    except Exception:
        pass
    return cache


def cache_key(question, history):
    return (CACHE_VERSION, question, tuple(history))


def cache_get(question, history):
    cache = reply_cache()
    key = cache_key(question, history)
    with cache["lock"]:
        entry = cache["entries"].get(key)
        if not entry:
            return None
        if entry["expires_at"] <= time.time():
            cache["entries"].pop(key, None)
            return None
        # نسخة لوحدنا: الجلسات بتقرا من نفس القاموس في نفس الوقت
        return dict(entry)


def cache_put(question, history, reply, ttl=CACHE_TTL_SECONDS):
    cache = reply_cache()
    store = cache["entries"]
    with cache["lock"]:
        if len(store) >= CACHE_MAX_ENTRIES:
            oldest = min(store, key=lambda item: store[item]["generated_at"])
            store.pop(oldest, None)
        store[cache_key(question, history)] = {
            "answer": reply["content"],
            "sources": reply.get("sources") or (),
            "without_search": bool(reply.get("without_search")),
            "generated_at": reply["generated_at"],
            "expires_at": time.time() + ttl,
        }


def knowledge_answer(client, contents, result):
    """رد من معرفة الموديل من غير نت — بنستخدمه قبل الرسالة الهادية."""
    result["tried"] = True
    result["browsed"] = False
    # الإجابة دي مش مبنية على بحث، فمفيش مصادر تتعرض معاها
    result["sources"].clear()
    text = (answer_without_browsing(client, contents) or "").strip()
    if not text or NEEDS_LIVE_INFO in text:
        log_error("no_answer", ValueError("fallback came back empty" if not text
                                          else "fallback asked for a live check"))
        raise ValueError("No answer from Gemini")
    return text


def fallback_answer(client, contents, question, error, result):
    """آخر محاولة قبل رسالة العطل: من غير تصفح، أو من نتايج بحث جاهزة."""
    if is_daily_quota_error(error):
        raise DailyQuotaExceeded(str(error)) from error
    if result.get("files"):
        # مع ملف مرفق مفيش فايدة رد من غير ما الموديل يشوف الملف،
        # فبنقول للطالب حاجة مفيدة بدل ما نخمّن من غير الملف
        if is_bad_request(error):
            raise FileProblem(MSG_FILE_HEAVY) from error
        if is_quota_error(error) or is_transient_error(error):
            raise FileProblem(MSG_FILE_BUSY) from error
        raise error
    if is_quota_error(error) or is_transient_error(error):
        # الحد المؤقت أو جوجل مشغولة: بنجاوب من غير تصفح بدل ما نقول مش قادر
        return knowledge_answer(client, contents, result)
    if is_bad_request(error):
        # جوجل رفضت النداء نفسه: بندور بنفسنا ونجاوب من نتايج البحث
        found, results, pages = search_for(question, result["sources"])
        if not results:
            raise error
        result["browsed"] = result["tried"] = True
        text = (answer_from_web(client, contents, question, found) or "").strip()
        if not text or NEEDS_LIVE_INFO in text:
            log_error("no_answer", ValueError("fallback came back empty" if not text
                                              else "fallback asked for a live check"))
            raise ValueError("No answer from Gemini")
        return text
    raise error


def files_instruction():
    """تعليمات بتتضاف لما يكون مع الرسالة ملف."""
    return (
        "\n- الرسالة دي معاها ملف من الطالب. اقراه كله الأول، وجاوب من محتواه: "
        "لخّص، حل، صحّح، رتّب، ترجم، أو عدّل زي ما هو طلب بالظبط. "
        "متخترعش حاجة مش في الملف، ولو جزء منه مش واضح قول كده. "
        "ولو الملف صورة وفيها كلام مش مقروء، قول إنك مش شايفه بوضوح بدل ما تخمّن. "
        "متدوّرش في النت إلا لو الطالب طلب حاجة خارجية صريحة."
    )


def answer_from_files(client, contents):
    """رد من الملف اللي الطالب بعته، من غير بحث على النت."""
    text = ""
    for piece in visible_stream(stream_round(client, contents, browse_config(files_instruction()),
                                             fallback=False)):
        text += piece
        yield piece
    if not text.strip():
        raise ValueError("no answer from the file")


def ask_rifai(question, history, result, attachments=()):
    """بيبعت رد رفاعي للصفحة حتة حتة أول بأول، وبيسيب باقي التفاصيل في result.

    result بيوصل فيه في الآخر: الرد كامل، والمصادر، وملاحظة "من غير بحث"، ووقت الرد.
    لو مع الرسالة ملفات، الموديل بيشوفها مع السؤال وبيجاوب منها من غير بحث على النت.
    """
    client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
    contents = [
        types.Content(role=role, parts=[types.Part.from_text(text=text)])
        for role, text in history
    ]
    parts = []
    if attachments:
        result["files"] = tuple(item["name"] for item in attachments)
        parts.append(types.Part.from_text(text=attachments_header(attachments)))
        parts.extend(attachment_parts(attachments))
    parts.append(types.Part.from_text(text=question))
    contents.append(types.Content(role="user", parts=parts))

    pieces = []
    try:
        stream = (answer_from_files(client, contents) if attachments
                  else browse_answer(client, contents, question, result))
        for piece in stream:
            pieces.append(piece)
            yield piece
    except Exception as error:
        # بنسجّل العطل الحقيقي في اللوج، والصفحة بتشوف الرسالة الهادية بس
        log_error("answer_failed", error)
        # لو الكلام بدأ يظهر على الشاشة بنسيب اللي ظهر بدل ما نلخبطه برسالة عطل
        if not pieces:
            text = fallback_answer(client, contents, question, error, result)
            pieces.append(text)
            yield text

    answer = "".join(pieces).strip()
    if not answer or NEEDS_LIVE_INFO in answer:
        # الموديل مرجّعش كلام خالص: محاولة أخيرة من معرفته قبل الرسالة الهادية
        log_error("no_answer", ValueError("empty answer" if not answer
                                          else "model asked for a live check"))
        if attachments:
            # مع ملف مفيش محاولة تانية من غير الملف
            raise FileProblem(MSG_FILE_BROKEN)
        text = knowledge_answer(client, contents, result)
        pieces.append(text)
        yield text
        answer = text
    result.update(
        answer=answer,
        sources=tuple((title, url) for url, title in result["sources"].items()),
        without_search=(False if attachments
                        else (not result["browsed"] and result["tried"])),
        generated_at=datetime.now(CAIRO),
    )


# 6. الشاشات الأولى: الترحيب والأهداف قبل الشات
# بتظهر مرة واحدة في أول زيارة، وبعدها الشات على طول. الحالة في st.session_state،
# والأزرار بتغيّرها في on_click: يعني الحالة بتتغيّر قبل ما الصفحة تترسم تاني،
# فالانتقال من شاشة لشاشة بيحصل في نفس النداء من غير أي ريلود زيادة، وبدون ما
# الشاشة القديمة تفضل معروضة في النص.
VIEW_KEY = "view"
VIEW_INTRO = "intro"
VIEW_GOALS = "goals"
VIEW_CHAT = "chat"

SPARKLE_SVG = """
<svg viewBox="0 0 100 100" aria-hidden="true">
  <defs>
    <linearGradient id="rf-spark" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#7dd3fc"/><stop offset="1" stop-color="#c084fc"/>
    </linearGradient>
  </defs>
  <path d="M50 4 L60.5 39.5 L96 50 L60.5 60.5 L50 96 L39.5 60.5 L4 50 L39.5 39.5 Z" fill="url(#rf-spark)"/>
  <path d="M82 12 L85.5 24.5 L98 28 L85.5 31.5 L82 44 L78.5 31.5 L66 28 L78.5 24.5 Z" fill="url(#rf-spark)" opacity="0.75"/>
</svg>
"""

# أيقونات الأهداف: خطوط رفيعة زي اللي في التصميم، من غير أي مكتبة أو صورة خارجية
GOAL_ICONS = {
    "book": '<path d="M12 6.6C10.4 5.3 8.3 4.7 5.8 4.7v12.6c2.5 0 4.6.6 6.2 1.9 1.6-1.3 3.7-1.9 6.2-1.9V4.7c-2.5 0-4.6.6-6.2 1.9z"/><path d="M12 6.6v12.6"/>',
    "cal": '<rect x="3.2" y="5.2" width="17.6" height="15.6" rx="3.4"/><path d="M8.2 3.2v4M15.8 3.2v4M3.4 10.4h17.2"/>',
    "bulb": '<path d="M12 3.2a5.9 5.9 0 00-3.4 10.7c.4.3.6.8.6 1.3v1.1h5.6v-1.1c0-.5.2-1 .6-1.3A5.9 5.9 0 0012 3.2z"/><path d="M9.4 19.6h5.2M10.6 21.9h2.8"/>',
    "globe": '<circle cx="12" cy="12" r="8.6"/><path d="M3.4 12h17.2"/><path d="M12 3.4c2.4 2.3 3.7 5.4 3.7 8.6s-1.3 6.3-3.7 8.6c-2.4-2.3-3.7-5.4-3.7-8.6S9.6 5.7 12 3.4z"/>',
    "target": '<circle cx="12" cy="12" r="8.4"/><circle cx="12" cy="12" r="4.3"/><circle cx="12" cy="12" r="0.9" fill="currentColor" stroke="none"/>',
}

# الأهداف الخمسة: عنوان قصير + جملة تقول للطالب هو بياخد إيه
GOALS = (
    ("book", "تفهم الدرس بسهولة", "يشرحلك بأسلوب بسيط لحد ما الفكرة توصل."),
    ("cal", "ترتّب وقتك", "يعملك جدول مذاكرة على قد أيامك، من غير ضغط."),
    ("bulb", "تاخد نصيحة صادقة", "في المذاكرة والتركيز وقراراتك اليومية."),
    ("globe", "تلاقي المعلومة الجديدة", "يفتح المواقع بنفسه ويقراها ويجيبلك الخلاصة."),
    ("target", "تكمّل للأخر", "وفي التطوير الجاي، يجاوبك من منهجك انت."),
)


def goal_rows():
    """كروت الأهداف كـ HTML، كل كارت بأيقونته."""
    rows = []
    for icon, title, line in GOALS:
        rows.append(
            '<div class="g-item">'
            f'<span class="g-icon"><svg viewBox="0 0 24 24" aria-hidden="true">{GOAL_ICONS[icon]}</svg></span>'
            f'<span class="g-text"><b>{title}</b><i>{line}</i></span>'
            '</div>'
        )
    return "".join(rows)


INTRO_HTML = """
<div class="welcome">
  <div class="w-intro">
    <div class="w-chip"><span class="w-dot"></span>مساعد ذكي للطلبة</div>
    <div class="w-orb">%s</div>
    <div class="w-mark">رفاعي</div>
    <div class="w-tag">مساعدك الذكي في المذاكرة،<br>وتنظيم وقتك، والنصايح.</div>
    <div class="w-sub">وبيدوّر في المواقع بنفسه لما تحتاج معلومة جديدة.</div>
  </div>
</div>
""" % SPARKLE_SVG

GOALS_HTML = """
<div class="welcome">
  <div class="w-goals">
    <div class="w-chip"><span class="w-dot"></span>الأهداف</div>
    <h1 class="g-title">إيه اللي هتاخده<br><span class="g-grad">من رفاعي؟</span></h1>
    <div class="g-sub">خمس حاجات بتفرق معاك في يومك الدراسي.</div>
    <div class="g-list">%s</div>
  </div>
</div>
""" % goal_rows()

FOOT_HTML = """
<div class="w-foot%s">
  <div class="w-cap">المالك والمطوّر</div>
  <div class="w-name">إياد عثمان سيد</div>
</div>
"""


def go_to(view):
    """بتتنده قبل ما الصفحة تترسم تاني، فالشاشة الجديدة هي اللي بتظهر على طول."""
    st.session_state[VIEW_KEY] = view


def render_intro():
    # عمود بعرض الموبايل في النص، عشان الشكل يفضل زي التصميم على الديسكتوب
    with st.container(key="welcome-col"):
        st.markdown(INTRO_HTML, unsafe_allow_html=True)
        st.button("ابدأ المحادثة", key="intro_start", type="primary",
                  on_click=go_to, args=(VIEW_GOALS,))
        st.markdown(FOOT_HTML % " fixed", unsafe_allow_html=True)


def render_goals():
    with st.container(key="welcome-col"):
        st.markdown(GOALS_HTML, unsafe_allow_html=True)
        st.button("يلا نبدأ", key="goals_start", type="primary",
                  on_click=go_to, args=(VIEW_CHAT,))
        st.markdown(FOOT_HTML % " tight", unsafe_allow_html=True)


def render_chat():
    """شاشة الشات زي ما كانت بالظبط: الهيدر، الاقتراحات، الرسايل، والكبسولة.

    بتتنادى من آخر الملف بس لما المستخدم يعدّي شاشتي الترحيب والأهداف.
    """
    # أول دخول على الشات بعد الشاشات: حركة دخول خفيفة مرة واحدة بس
    if not st.session_state.get("chat_entered"):
        st.session_state["chat_entered"] = True
        st.markdown('<div class="chat-enter"></div>', unsafe_allow_html=True)

    # 6. الهيدر العلوي
    st.markdown("""
        <div class="hero-box">
            <div class="hero-title">✨ رفاعي</div>
            <div class="hero-sub">بيدوّر في النت ويجاوبك</div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("""
    <div class="owner-box">
        أهلاً بك في مساحة <span class="owner-name">رفاعي</span>، مساعدك الذكي المصمم بروح مبتكرة ولمسة ودودة.<br>
        هذا المشروع مملوك ومطوّر بإشراف <span class="owner-name">إياد عثمان سيد</span> ليجمع بين قدرته على تصفّح المواقع بنفسه ومتعة الحوار اليومي.
    </div>
    """, unsafe_allow_html=True)

    # 7. تهيئة سجل المحادثة
    if "messages" not in st.session_state:
        st.session_state.messages = []


    # 8. دالة عرض رسالة واحدة
    def show_message(msg, index=None):
        avatar = "🧑‍💻" if msg["role"] == "user" else "✨"
        with st.chat_message(msg["role"], avatar=avatar):
            # علامة مخفية بنستخدمها في الـ CSS عشان نفرّق شكل رسالتك عن رد رفاعي
            st.markdown(f'<div class="msg-{msg["role"]}"></div>', unsafe_allow_html=True)
            if msg.get("files"):
                chips = "".join(
                    f'<span class="bubble-file">📎 {escape(name)}</span>' for name in msg["files"]
                )
                st.markdown(f'<div class="bubble-files">{chips}</div>', unsafe_allow_html=True)
            st.markdown(msg["content"])
            if msg.get("files") and msg["role"] == "assistant":
                st.download_button(
                    "⬇️ نزّل الرد كملف نصي",
                    data=msg["content"].encode("utf-8"),
                    file_name="رد-رفاعي.txt",
                    mime="text/plain; charset=utf-8",
                    key=f"download-{index}",
                )
            if msg.get("without_search"):
                st.caption(NOTE_NO_SEARCH)
            if msg.get("sources"):
                with st.expander("🌐 المصادر من تصفّح رفاعي"):
                    for title, uri in msg["sources"]:
                        st.markdown(f"- [{title}]({uri})")
        if msg.get("from_cache"):
            date = format_reply_time(msg["generated_at"])
            st.markdown(
                f'<div class="cache-date" dir="rtl" title="وقت إنشاء الرد بتوقيت القاهرة">{date}</div>',
                unsafe_allow_html=True,
            )


    # 9. شريط الاقتراحات + زر المسح
    selected_prompt = None
    col_title, col_clear = st.columns([5, 1], vertical_alignment="center")

    with col_title:
        if len(st.session_state.messages) == 0:
            st.markdown('<div class="suggest-title">💡 جرب تسأل رفاعي عن:</div>', unsafe_allow_html=True)

    with col_clear:
        if st.button("🗑️ مسح", help="بدء محادثة جديدة"):
            st.session_state.messages = []
            st.session_state.attachments = []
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
    for index, msg in enumerate(st.session_state.messages):
        show_message(msg, index)

    st.markdown(f'<div class="chat-note" dir="rtl">{CHAT_NOTE}</div>', unsafe_allow_html=True)

    # 10.5 الملفات المرفقة: بتفضل مع المحادثة لحد ما الطالب يشيلها
    if "attachments" not in st.session_state:
        st.session_state.attachments = []
    if st.session_state.attachments:
        with st.container(key="attach-row"):
            for index, item in enumerate(st.session_state.attachments):
                col_name, col_drop = st.columns([6, 1], vertical_alignment="center")
                with col_name:
                    st.markdown(
                        '<div class="attach-chip">'
                        f'<span class="attach-name">📎 {escape(item["name"])}</span>'
                        f'<span class="attach-size">{file_size(item["size"])}</span>'
                        '</div>',
                        unsafe_allow_html=True,
                    )
                with col_drop:
                    if st.button("✕", key=f"drop-file-{index}", help="شيل الملف من الرسالة"):
                        st.session_state.attachments = (
                            st.session_state.attachments[:index]
                            + st.session_state.attachments[index + 1:]
                        )
                        st.rerun()

    # 11. استقبال رسالة المستخدم (من الشات أو من الأزرار) ومعاها ملفات لو فيه
    prompt = st.chat_input(
        "اكتب رسالتك لرفاعي هنا...",
        accept_file="multiple",
        file_type=list(FILE_EXTS),
        max_upload_size=MAX_FILE_MB,
    )
    user_input = ""
    uploaded = []
    if isinstance(prompt, str):
        user_input = prompt.strip()
    elif prompt is not None:
        user_input = (getattr(prompt, "text", "") or "").strip()
        uploaded = list(getattr(prompt, "files", None) or [])
    user_input = user_input or selected_prompt or ""

    if uploaded:
        files, errors = collect_files(uploaded, st.session_state.attachments)
        st.session_state.attachments = files
        for error in errors:
            st.markdown(
                f'<div class="file-error">⚠️ {escape(error)}</div>',
                unsafe_allow_html=True,
            )

    attachments = list(st.session_state.attachments)
    # ملف من غير سؤال: بنسأله هو عن أهم اللي فيه بدل ما الرسالة تروح فاضية
    if prompt is not None and not user_input and attachments:
        user_input = DEFAULT_FILE_QUESTION

    if user_input:
        # نسجّل المحادثة القديمة الأول (من غير السؤال الجديد) عشان الكاش يشتغل صح
        history = tuple(
            ("user" if m["role"] == "user" else "model", history_text(m))
            for m in st.session_state.messages
        )

        # نضيف رسالة المستخدم ونعرضها
        message = {"role": "user", "content": user_input}
        if attachments:
            message["files"] = tuple(item["name"] for item in attachments)
        st.session_state.messages.append(message)
        show_message(message, len(st.session_state.messages) - 1)

        # الرد: من الكاش لو السؤال مكرر، وإلا بنجيبه وبيظهر على الشاشة حتة حتة
        # (الكاش للنص بس: نفس السؤال مع ملف مختلف مش نفس السؤال)
        reply = {"role": "assistant", "from_cache": False}
        saved = None if attachments else cache_get(user_input, history)
        # سؤال عن رقم حي (سعر/طقس/ساعة): بنجيبه من مصدر البيانات على طول، من غير
        # بحث ولا نداء للموديل، فالإجابة بتطلع في ثانية تقريبًا.
        live = None if (saved or attachments) else live_numbers_answer(user_input)
        if saved:
            reply.update(
                content=saved["answer"],
                sources=saved["sources"],
                without_search=saved["without_search"],
                generated_at=saved["generated_at"],
                from_cache=True,
            )
            show_message(reply, len(st.session_state.messages))
        elif live:
            reply.update(
                content=live[0],
                sources=live[1],
                without_search=False,
                generated_at=datetime.now(CAIRO),
            )
            show_message(reply, len(st.session_state.messages))
            try:
                cache_put(user_input, history, reply, ttl=LIVE_CACHE_TTL)
            except Exception as error:
                # الكاش مش جزء من الرد: لو وقع منخليش الرد يفشل
                log_error("cache_failed", error)
        else:
            result = {"sources": {}, "browsed": False, "tried": False}
            with st.chat_message("assistant", avatar="✨"):
                st.markdown('<div class="msg-assistant"></div>', unsafe_allow_html=True)
                try:
                    spinner = ("رفاعي بيقرا الملف..." if attachments
                               else "رفاعي بيدور في المواقع ويقرا...")
                    with st.spinner(spinner):
                        st.write_stream(ask_rifai(user_input, history, result, attachments))
                    if result["without_search"]:
                        st.caption(NOTE_NO_SEARCH)
                    if result["sources"]:
                        with st.expander("🌐 المصادر من تصفّح رفاعي"):
                            for title, uri in result["sources"]:
                                st.markdown(f"- [{title}]({uri})")
                    reply.update(
                        content=result["answer"],
                        sources=result["sources"],
                        without_search=result["without_search"],
                        generated_at=result["generated_at"],
                    )
                    if result.get("files"):
                        reply["files"] = result["files"]
                        st.download_button(
                            "⬇️ نزّل الرد كملف نصي",
                            data=reply["content"].encode("utf-8"),
                            file_name="رد-رفاعي.txt",
                            mime="text/plain; charset=utf-8",
                            key="download-live",
                        )
                    if not attachments:
                        try:
                            cache_put(user_input, history, reply)
                        except Exception as error:
                            # الكاش مش جزء من الرد: لو وقع منخليش الرد يفشل
                            log_error("cache_failed", error)
                except FileProblem as problem:
                    # مشكلة في الملف نفسه: بنقولها للطالب بجملة مفهومة
                    reply["content"] = str(problem)
                    st.markdown(str(problem))
                except DailyQuotaExceeded:
                    # الحد اليومي خلص: بنقول الحقيقة في جملة واحدة بدل الرسالة العامة
                    reply["content"] = MSG_DAILY_QUOTA
                    st.markdown(MSG_DAILY_QUOTA)
                except Exception as error:
                    # منعرضش تفاصيل الأخطاء التقنية في الشات، بس بنسجّلها في اللوج بتاج.
                    log_error("answer_failed", error)
                    reply["content"] = MSG_UNAVAILABLE
                    st.markdown(MSG_UNAVAILABLE)
        st.session_state.messages.append(reply)
        save_chat(user_input, reply["content"])



# ===== وضع الصيانة: بيقفل التطبيق للناس وهو بيظبط فيه =====
# فلاج واحد بس: MAINTENANCE = False بيفتح التطبيق للكل تاني.
# ولينك سري فيه PREVIEW_TOKEN بيدخّل صاحب المشروع يشوف التطبيق من غير ما يفتحه للناس.
MAINTENANCE = True
PREVIEW_PARAM = "preview"
PREVIEW_TOKEN = "7852174509c7cb07"

MAINT_HTML = """
<div class="welcome">
  <div class="maint">
    <div class="w-chip"><span class="w-dot"></span>صيانة مؤقتة</div>
    <div class="w-orb">%s</div>
    <div class="w-mark">رفاعي</div>
    <div class="maint-title">رفاعي مش متاح دلوقتي</div>
    <div class="maint-sub">إياد بيظبط فيه شوية حاجات،</div>
    <div class="maint-time">جرّب تاني بعد الساعة ٨ بالليل إن شاء الله.</div>
  </div>
</div>
""" % SPARKLE_SVG


def token_matches(value):
    """مقارنة اللينك السري من غير ما نسيب مجال للتخمين."""
    return bool(value) and hmac.compare_digest(str(value), PREVIEW_TOKEN)


def preview_granted():
    """هل اللي فاتح الصفحة معاه لينك المعاينة السري؟"""
    if st.session_state.get("preview"):
        return True
    try:
        token = st.query_params.get(PREVIEW_PARAM, "")
    except Exception:
        return False
    if isinstance(token, (list, tuple)):
        token = token[0] if token else ""
    if token_matches(token):
        st.session_state["preview"] = True
        return True
    return False


def render_maintenance():
    with st.container(key="welcome-col"):
        st.markdown(MAINT_HTML, unsafe_allow_html=True)


# 12. اختيار الشاشة: الصيانة، أو الترحيب ← الأهداف ← الشات
# الشاشات بتظهر مرة واحدة في أول زيارة، وبعد كده الشات على طول في نفس الزيارة.
if VIEW_KEY not in st.session_state:
    st.session_state[VIEW_KEY] = VIEW_INTRO

if MAINTENANCE and not preview_granted():
    render_maintenance()
elif st.session_state[VIEW_KEY] == VIEW_CHAT:
    render_chat()
elif st.session_state[VIEW_KEY] == VIEW_GOALS:
    render_goals()
else:
    render_intro()
