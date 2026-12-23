import array
import difflib
import hmac
import io
import json
import os
import random
import ipaddress
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
import re
import socket
import sys
import wave
import threading
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from html import escape, unescape
from html.parser import HTMLParser
from zoneinfo import ZoneInfo

import streamlit as st
import streamlit.components.v1 as components
from google import genai
from google.genai import types

import reply_guard

try:
    # pypdf بتقرا نص ملفات PDF عندنا، عشان مش نبعت كل ملف للموديل كصور
    from pypdf import PdfReader
except Exception:  # pragma: no cover - لو المكتبة مش موجودة بنقول للطالب بدل ما التطبيق يقع
    PdfReader = None

# 1. إعدادات الصفحة
st.set_page_config(
    page_title="EMMA | المساعدة الذكية",
    page_icon="✨",
    layout="centered",
    initial_sidebar_state="collapsed"
)

# 2. التصميم: عربي RTL، ألوان هادية، وحركة ناعمة
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700;800&display=swap');

/* ===== إزالة إطار وضع التضمين (الخط الفاتح حوالين الشاشة) ===== */
[class*="_streamlitAppContainer_"],
[class*="_streamlitAppContainer_"] > div {
    border: 0 !important;
    border-radius: 0 !important;
    box-shadow: none !important;
    background: #0b0714 !important;
}

/* ===== الأساس: الخط، الاتجاه، والخلفية ===== */
html, body {
    direction: rtl;
    text-align: right;
    font-family: 'Cairo', 'Noto Sans Arabic', 'Noto Kufi Arabic', sans-serif;
    background: #070a11;
}
.stApp {
    background:
        radial-gradient(125% 62% at 50% -8%, rgba(139, 92, 246, 0.52), rgba(88, 28, 135, 0.22) 46%, transparent 76%),
        radial-gradient(80% 34% at 86% 2%, rgba(56, 189, 248, 0.13), transparent 66%),
        #070a11;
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
    font-family: 'Cairo', 'Noto Sans Arabic', 'Noto Kufi Arabic', sans-serif;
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

/* ===== الهيدر: مارك صغير + الاسم ===== */
.brand-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 9px;
    margin: 2px 0 0;
}
.brand-id {
    display: flex;
    align-items: center;
    gap: 9px;
}
.brand-orb {
    width: 26px;
    height: 26px;
    border-radius: 9px;
    display: grid;
    place-items: center;
    background: rgba(168, 85, 247, 0.16);
    border: 1px solid rgba(168, 85, 247, 0.35);
    box-shadow: 0 4px 14px rgba(88, 28, 135, 0.30);
}
.brand-orb svg { width: 15px; height: 15px; display: block; }
.brand-name {
    font-size: 0.95rem;
    font-weight: 700;
    color: #dfe8f4;
    letter-spacing: 0.2px;
}
/* سطر الملكية: بادج رفيع تحت الترحيب — واضح ومش باهت */
.owner-line {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    font-size: 0.66rem;
    color: #cfd8e6;
    line-height: 1.7;
    border: 1px solid rgba(168, 85, 247, 0.30);
    background: rgba(168, 85, 247, 0.06);
    border-radius: 999px;
    padding: 3px 9px;
    margin: 0 2px;
}
.owner-line svg { width: 9px; height: 9px; flex: none; }
.owner-name { color: #ffffff; font-weight: 800; font-size: 0.7rem; }
/* البادج على شمال الهيدر، وأعلى من "إيما" بشوية */
.brand-row .owner-line { align-self: flex-start; transform: translateY(-4px); }
.owner-wrap { text-align: right; margin: 0; }

/* ===== مؤشر "بيكتب": تلات نقط بتنور بالدور، CSS بس من غير صور ولا مكتبات ===== */
.typing-row {
    display: flex;
    justify-content: center;
    margin: 4px 0 12px;
}
.typing {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    padding: 9px 14px;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.05);
    border: 1px solid rgba(148, 163, 184, 0.18);
    direction: rtl;
}
.t-dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: #a78bfa;
    opacity: 0.35;
    animation: tPulse 1.15s ease-in-out infinite;
}
.t-dot:nth-child(2) { animation-delay: 0.16s; }
.t-dot:nth-child(3) { animation-delay: 0.32s; }
.t-label { font-size: 0.74rem; color: #b9c8db; }
@keyframes tPulse {
    0%, 80%, 100% { opacity: 0.3; transform: translateY(0); }
    40% { opacity: 1; transform: translateY(-2px); }
}
@media (prefers-reduced-motion: reduce) {
    .t-dot { animation-duration: 2.4s; }
}

/* ===== الاقتراحات: صف واحد صغير + توهج مع الضغطة المطوّلة ===== */
/* السؤالين تحت بعض: كل واحد شيب بعرض الكلام، يمين */
.st-key-chips-row {
    flex-direction: column !important;
    align-items: flex-start !important;
    gap: 8px !important;
    margin-top: 20px;
}
.st-key-clear-row-empty { display: none; }
/* الحقل الشفاف: مسافة فوقه عشان الشاشة تبان فاضية وهادية */
[data-testid="stElementContainer"]:has(iframe) { margin: 26px 0 9px; }
.st-key-chips-row button {
    width: auto;
    min-height: 0 !important;
    height: 32px !important;
    padding: 0 14px !important;
    display: flex;
    align-items: center;
    justify-content: center;
    line-height: 1 !important;
    font-size: 0.7rem !important;
    font-weight: 600 !important;
    border-radius: 999px !important;
    border: 1px solid rgba(255, 255, 255, 0.08) !important;
    background: rgba(255, 255, 255, 0.025) !important;
    color: #b9c6d6 !important;
    white-space: nowrap;
    transform: none !important;
    /* الرجوع بعد ما الصباع يسيب: 170ms */
    transition: box-shadow 0.17s ease, border-color 0.17s ease,
                background 0.17s ease, color 0.17s ease, transform 0.17s ease;
}
.st-key-chips-row button:hover {
    background: rgba(168, 85, 247, 0.10) !important;
    border-color: rgba(168, 85, 247, 0.35) !important;
    color: #e9d5ff !important;
    box-shadow: 0 0 10px rgba(168, 85, 247, 0.18) !important;
}
/* الضغط ما يسيبش إطار وراه: التوهج بيروح لما الصباع يسيب،
   وإطار التركيز بيفضل للكيبورد بس */
.st-key-chips-row button:focus { box-shadow: none !important; }
.st-key-chips-row button:focus-visible {
    box-shadow: 0 0 0 3px rgba(168, 85, 247, 0.35) !important;
}
/* أي دوسة: التوهج بيبان كامل في 100ms، وبيرجع في 170ms */
.st-key-chips-row button:active {
    color: #f8f0ff !important;
    border-color: rgba(192, 132, 252, 0.85) !important;
    background: rgba(168, 85, 247, 0.20) !important;
    box-shadow: 0 0 0 1px rgba(216, 180, 254, 0.75),
                0 0 20px rgba(168, 85, 247, 0.62),
                0 0 44px rgba(168, 85, 247, 0.34) !important;
    transform: scale(0.98) !important;
    transition: box-shadow 0.1s ease-out, border-color 0.1s ease-out,
                background 0.1s ease-out, color 0.1s ease-out,
                transform 0.1s ease-out;
}
/* زر المسح يفضل صغير ومش بياخد باله */
.st-key-clear-row button {
    font-size: 0.7rem !important;
    padding: 4px 10px !important;
    border-radius: 999px !important;
    background: transparent !important;
    border: 1px solid rgba(255, 255, 255, 0.07) !important;
    color: #7d8ea6 !important;
}

/* ===== زرار الإرسال: بيضيء لما يكون فيه كلام في الخانة ===== */
[data-testid="stChatInputSubmitButton"] {
    transition: box-shadow 0.2s ease, background 0.2s ease, color 0.2s ease;
    color: #a78bfa !important;
    background: rgba(168, 85, 247, 0.10) !important;
}

/* ===== حالة التسجيل: نفس بنفسج التطبيق، مفيش أي أحمر ===== */
/* ستريمليت بترسم موجة حمرا وقت التسجيل. بنستهدف العنصر الثابت
   [data-testid="stChatInputWaveform"] ونرسم مكانها موجة بنفسجية متحركة
   بتحريك الخلفية (CSS background-position) — حركة سلسة مش إطارات. */
[data-testid="stChatInputWaveform"] {
    background-color: transparent !important;
    background-image: url("data:image/svg+xml,<svg xmlns='http%3A//www.w3.org/2000/svg' width='120' height='32'><g fill='%23b06bff'><rect x='0' y='6' width='3' height='20' rx='1.5'/><rect x='6' y='7' width='3' height='18' rx='1.5'/><rect x='12' y='9' width='3' height='14' rx='1.5'/><rect x='18' y='8' width='3' height='16' rx='1.5'/><rect x='24' y='12' width='3' height='8' rx='1.5'/><rect x='30' y='10' width='3' height='12' rx='1.5'/><rect x='36' y='5' width='3' height='22' rx='1.5'/><rect x='42' y='10' width='3' height='12' rx='1.5'/><rect x='48' y='6' width='3' height='20' rx='1.5'/><rect x='54' y='3' width='3' height='26' rx='1.5'/><rect x='60' y='12' width='3' height='8' rx='1.5'/><rect x='66' y='5' width='3' height='22' rx='1.5'/><rect x='72' y='4' width='3' height='24' rx='1.5'/><rect x='78' y='12' width='3' height='8' rx='1.5'/><rect x='84' y='10' width='3' height='12' rx='1.5'/><rect x='90' y='9' width='3' height='14' rx='1.5'/><rect x='96' y='9' width='3' height='14' rx='1.5'/><rect x='102' y='10' width='3' height='12' rx='1.5'/><rect x='108' y='4' width='3' height='24' rx='1.5'/><rect x='114' y='10' width='3' height='12' rx='1.5'/></g></svg>") !important;
    background-repeat: repeat-x !important;
    background-size: 120px 32px !important;
    filter: none !important;
    animation: rf-wave 1.6s linear infinite !important;
}
/* أي حاجة ستريمليت بترسمها جوه الموجة (شرايط/كانفس حمرا) تتشال */
[data-testid="stChatInputWaveform"] > * {
    display: none !important;
    background: none !important;
    box-shadow: none !important;
}
@keyframes rf-wave {
    from { background-position-x: 0; }
    to { background-position-x: -120px; }
}
[data-testid="stChatInputCancelButton"],
[data-testid="stChatInputApproveButton"] {
    width: 26px !important;
    height: 26px !important;
    padding: 0 !important;
    border-radius: 999px !important;
    border: 1px solid rgba(192, 132, 252, 0.45) !important;
    background: linear-gradient(140deg, rgba(168, 85, 247, 0.30),
                rgba(124, 58, 237, 0.30)) !important;
    color: #e9dcff !important;
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
}
[data-testid="stChatInputApproveButton"] {
    background: linear-gradient(140deg, #a855f7, #7c3aed) !important;
    color: #ffffff !important;
    box-shadow: 0 0 0 1px rgba(192, 132, 252, 0.40),
                0 0 12px rgba(168, 85, 247, 0.45) !important;
}
[data-testid="stChatInputCancelButton"] svg,
[data-testid="stChatInputApproveButton"] svg {
    width: 14px !important;
    height: 14px !important;
}

[data-testid="stChatInputSubmitButton"] {
    color: #ffffff !important;
    background: linear-gradient(140deg, #a855f7, #7c3aed) !important;
    box-shadow: 0 0 0 1px rgba(192, 132, 252, 0.45),
                0 0 14px rgba(168, 85, 247, 0.55) !important;
}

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
/* رد إيما: على الشمال بلون رمادي هادي */
[data-testid="stChatMessage"]:has(.msg-assistant) {
    margin-right: auto;
    margin-left: 0;
    border-bottom-right-radius: 8px;
}
/* رد إنجليزي: الفقاعة كلها من الشمال لليمين عشان الجملة تتقري صح */
[data-testid="stChatMessage"]:has(.msg-latin) {
    direction: ltr;
}
[data-testid="stChatMessage"]:has(.msg-latin) p {
    direction: ltr !important;
    text-align: left !important;
}
[data-testid="stChatMessage"]:has(.msg-latin) li {
    direction: ltr !important;
    text-align: left !important;
}
[data-testid="stChatMessage"]:has(.msg-latin) ul,
[data-testid="stChatMessage"]:has(.msg-latin) ol {
    direction: ltr !important;
    text-align: left !important;
    padding-right: 0 !important;
    padding-left: 20px !important;
}
[data-testid="stChatMessage"]:has(.msg-latin) ul,
[data-testid="stChatMessage"]:has(.msg-latin) ol { padding-right: 0; padding-left: 20px; }
/* سؤالك بالإنجليزي: النص نفسه بس بيتقلب LTR، والأفاتار والفقاعة زي ما هما */
[data-testid="stChatMessage"]:has(.msg-latin-user) p {
    direction: ltr !important;
    text-align: left !important;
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
    font-family: 'Cairo', 'Noto Sans Arabic', 'Noto Kufi Arabic', sans-serif;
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
    font-family: 'Cairo', 'Noto Sans Arabic', 'Noto Kufi Arabic', sans-serif;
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
    font-family: 'Cairo', 'Noto Sans Arabic', 'Noto Kufi Arabic', sans-serif;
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
/* نفس توهج الضغط بتاع باقي الزراير: حلقة فاتحة + هالة بنفسجية */
[data-testid="stChatInputSubmitButton"]:active {
    box-shadow: 0 0 0 2px rgba(233, 213, 255, 0.85),
                0 0 16px rgba(168, 85, 247, 0.60) !important;
    transform: scale(0.94) !important;
    transition: box-shadow 0.1s ease-out, transform 0.1s ease-out !important;
}
/* أيقونة الملف: مشبك ورقة زي الموكاب، بدل علامة + بتاعة ستريمليت */
[data-testid="stChatInputFileUploadButton"] button svg { display: none; }
[data-testid="stChatInputFileUploadButton"] button::after {
    content: "";
    display: block;
    width: 17px;
    height: 17px;
    background-color: currentColor;
    -webkit-mask: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'><path d='M16.5 6v11.5c0 2.21-1.79 4-4 4s-4-1.79-4-4V5c0-1.38 1.12-2.5 2.5-2.5s2.5 1.12 2.5 2.5v10.5c0 .55-.45 1-1 1s-1-.45-1-1V6H9v9.5c0 1.38 1.12 2.5 2.5 2.5s2.5-1.12 2.5-2.5V5c0-2.21-1.79-4-4-4S6 2.79 6 5v12.5c0 3.04 2.46 5.5 5.5 5.5s5.5-2.46 5.5-5.5V6h-1.5z'/></svg>") center / 17px 17px no-repeat;
    mask: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'><path d='M16.5 6v11.5c0 2.21-1.79 4-4 4s-4-1.79-4-4V5c0-1.38 1.12-2.5 2.5-2.5s2.5 1.12 2.5 2.5v10.5c0 .55-.45 1-1 1s-1-.45-1-1V6H9v9.5c0 1.38 1.12 2.5 2.5 2.5s2.5-1.12 2.5-2.5V5c0-2.21-1.79-4-4-4S6 2.79 6 5v12.5c0 3.04 2.46 5.5 5.5 5.5s5.5-2.46 5.5-5.5V6h-1.5z'/></svg>") center / 17px 17px no-repeat;
}
/* ===== الملفات اللي الطالب بيبعتها ===== */
/* الكارت اللي فوق صندوق الكتابة: اسم الملف وحجمه وزرار يشيله */
.st-key-attach-row { margin: 2px 0 8px; }
.attach-chip {
    display: flex;
    align-items: center;
    gap: 8px;
    background: #0e1b2e !important;
    border: 1px solid rgba(56, 189, 248, 0.35) !important;
    border-radius: 14px;
    padding: 7px 12px;
    direction: rtl;
    font-size: 0.82rem;
    color: #dbeafe !important;
}
/* صندوق الملف جوه الكومبوزر: خلفية شفافة عشان الشيب يبان داكن زي التطبيق */
.st-key-attach-row [data-testid="stMarkdownContainer"],
.st-key-attach-row [data-testid="stMarkdown"],
.st-key-attach-row .stMarkdown {
    background: transparent !important;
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
/* شيب الملف بتاع صندوق الكتابة نفسه (بتاع ستريمليت) كان أبيض على واجهة داكنة */
[data-testid="stFileChip"] {
    background: rgba(56, 189, 248, 0.14) !important;
    border: 1px solid rgba(56, 189, 248, 0.35) !important;
}
[data-testid="stFileChip"] *,
[data-testid="stFileChipName"],
[data-testid="stFileChipSize"] {
    color: #dbeafe !important;
    fill: #dbeafe !important;
}
/* مربع أيقونة الملف جوه الشيب كان أبيض كمان */
[data-testid="stFileChip"] div,
[data-testid="stFileChip"] span,
[data-testid="stFileChip"] img {
    background: transparent !important;
}
[data-testid="stFileChipSize"] { display: none !important; }
/* أكتر من ملف: صف واحد بيسكرول بدل ما الشيب يطلع فوق الكبسولة */
[data-testid="stFileChips"] {
    flex-wrap: nowrap !important;
    overflow-x: auto !important;
    overflow-y: hidden !important;
    max-width: 100% !important;
    scrollbar-width: none;
}
[data-testid="stFileChips"]::-webkit-scrollbar { display: none; }
[data-testid="stFileChips"] > div > div { flex: 0 0 auto !important; }
[data-testid="stFileChip"] { max-width: 100%; }
/* زرار حذف الملف ما ياخدش مساحة اللمس 44px بتاعة زراير الكومبوزر */
[data-testid="stFileChip"] button::after { content: none !important; }
/* شيب أصغر: صورة مصغّرة أصغر وحشو أقل وخط أصغر، عشان ملف أو ملفين يقعدوا
   جوه الكبسولة بدل ما يملوها. نفس ألوان التصميم الداكنة. */
[data-testid="stFileChip"] {
    padding: 2px 6px !important;
    gap: 5px !important;
    height: 24px !important;
    min-height: 0 !important;
    border-radius: 8px !important;
    font-size: 0.66rem !important;
    line-height: 1 !important;
}
[data-testid="stFileChip"] > div { align-items: center !important; }
[data-testid="stFileChip"] [data-testid="stFileChipImagePreview"] {
    width: 15px !important;
    height: 15px !important;
    border-radius: 4px !important;
}
[data-testid="stFileChip"] [data-testid="stFileChipName"] {
    font-size: 0.66rem !important;
    max-width: 68px !important;
    overflow: hidden !important;
    text-overflow: ellipsis !important;
    white-space: nowrap !important;
}
[data-testid="stFileChip"] div { font-size: 0.6rem !important; line-height: 1.15 !important; }
[data-testid="stFileChip"] small { margin: 0 !important; }
[data-testid="stFileChip"] [data-testid="stFileChipDeleteBtn"] button {
    width: 16px !important;
    height: 16px !important;
    min-height: 0 !important;
    padding: 0 !important;
}
[data-testid="stFileChip"] [data-testid="stFileChipDeleteBtn"] svg {
    width: 11px !important;
    height: 11px !important;
}
[data-testid="stFileChips"] { gap: 4px !important; padding: 0 !important; }
/* زراير الكومبوزر: مساحة لمس 44px من غير تغيير شكل الشريط */
[data-testid="stChatInput"] button { position: relative; }
[data-testid="stChatInput"] button::after {
    content: "";
    position: absolute;
    inset: -12px;
    border-radius: 14px;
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
/* مكوّنات الموجة وإخفاء الشريط مش ليها شكل، وكانت بتحجز مساحة فاضية فوق كل شاشة */
.st-key-rf-inject-wave,
.st-key-rf-inject-css {
    display: none !important;
}
[data-testid="stMainBlockContainer"]:has(.w-intro) {
    padding-top: 13vh;
    padding-bottom: 1.5rem;
}
[data-testid="stMainBlockContainer"]:has(.w-goals) {
    padding-top: 1rem;
    padding-bottom: 0;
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
    margin: clamp(0.9rem, 5vh, 2.6rem) 0 0;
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
    margin-top: clamp(0.9rem, 5vh, 2.6rem);
    font-size: 3.5rem;
    font-weight: 800;
    line-height: 1.1;
    /* Streamlit's [data-testid="stMarkdownContainer"] *:not(code):not(pre) rule
       forces font-family: inherit on every child and outranks a plain .w-mark
       selector, so the mark fell back to Cairo and lost its Arabic shaping.
       !important keeps Noto Sans Arabic, which joins the letters properly. */
    font-family: 'Noto Sans Arabic', 'Cairo', sans-serif !important;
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
/* نوتة المالك بتيجي بعد الزر في التدفق، عشان ماتركبش عليه على الموبايل */
.w-foot.fixed {
    margin: 1.1rem 0 0.5rem;
}
.w-foot.tight { margin-top: 0.05rem; }
/* نوتة شاشة الأهداف أصغر شوية عشان الشاشة تبان كاملة على الموبايل الصغير */
.w-foot.tight .w-cap { font-size: 0.68rem; line-height: 1.2; }
.w-foot.tight .w-name { margin-top: 1px; font-size: 0.9rem; line-height: 1.2; }
.w-foot .w-cap { font-size: 0.72rem; color: #7b8aa3; }
.w-foot .w-name { margin-top: 2px; font-size: 0.96rem; font-weight: 700; color: #e6edf3; }

/* شاشة الأهداف */
.w-goals { text-align: right; }
.g-title { margin: 0.6rem 0 0; font-size: 1.66rem; font-weight: 800; line-height: 1.24; color: #f2f6fb; }
.g-title .g-grad {
    background: linear-gradient(90deg, #7dd3fc, #c084fc);
    -webkit-background-clip: text;
    background-clip: text;
    -webkit-text-fill-color: transparent;
}
.g-sub { margin-top: 0.22rem; font-size: 0.83rem; color: #93a4bb; }
/* سطر واحد بيربط المشروع بالتعليم الرقمي، من غير أي مبالغة */
.g-note {
    margin-top: 0.25rem;
    padding-right: 0.6rem;
    border-right: 2px solid rgba(168, 85, 247, 0.45);
    font-size: 0.7rem;
    line-height: 1.32;
    color: #8497ae;
}
.g-list { margin-top: 0.4rem; display: flex; flex-direction: column; gap: 0.2rem; }
.g-item {
    display: flex;
    align-items: center;
    gap: 0.7rem;
    padding: 0.34rem 0.75rem;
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
.g-text b { font-size: 0.98rem; font-weight: 700; color: #eef4fb; line-height: 1.35; }
.g-text i { font-style: normal; font-size: 0.79rem; color: #9fb0c7; line-height: 1.4; }

/* زر الشاشات: كبسولة متدرجة زي التصميم */
.st-key-welcome-col [data-testid="stElementContainer"],
.st-key-welcome-col .stButton,
.st-key-welcome-col .stButton > div {
    width: 100%;
}
/* شوية مسافة بين آخر سطر والزر */
.st-key-welcome-col [data-testid="stElementContainer"]:has([data-testid="stBaseButton-primary"]) {
    margin-top: 0.5rem;
}
.stButton [data-testid="stBaseButton-primary"] {
    display: flex;
    width: 100%;
    min-height: 3.4rem;
    border: none;
    border-radius: 999px;
    background: linear-gradient(90deg, #38bdf8, #a855f7);
    color: #ffffff;
    font-family: 'Cairo', 'Noto Sans Arabic', 'Noto Kufi Arabic', sans-serif;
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
/* نفس إحساس توهج الشيبس جوه المحادثة، على زرار شاشة البداية وشاشة الأهداف:
   حلقة فاتحة واضحة لازقة في حواف الزرار + هالة بنفسجي قريبة منه.
   (الهالة الواسعة 44px على كبسولة كبيرة بتبان ضباب مش نور، فاتقرّبت.) */
.stButton [data-testid="stBaseButton-primary"]:active {
    transform: translateY(0) scale(0.99) !important;
    color: #ffffff !important;
    filter: brightness(1.1);
    box-shadow: 0 0 0 2px rgba(233, 213, 255, 0.85),
                0 0 0 3px rgba(192, 132, 252, 0.45),
                0 0 18px rgba(168, 85, 247, 0.65),
                0 0 36px rgba(168, 85, 247, 0.32) !important;
    transition: box-shadow 0.1s ease-out, transform 0.1s ease-out,
                filter 0.1s ease-out !important;
}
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
/* المعادلات اللي الموديل بيكتبها بصيغة رياضية بتترسم بمكتبة معاها: عناصرها
   inline-block، ولما ترث اتجاه الصفحة العربي بترتيب من اليمين لليسار بتتقلب
   (CH₄ تطلع ₄CH والمعادلة كلها معكوسة). فبنثبتها LTR ومعزولة بنفسها. */
[data-testid="stMarkdownContainer"] .katex,
[data-testid="stMarkdownContainer"] .katex-display,
[data-testid="stMarkdownContainer"] .katex-html,
[data-testid="stMarkdownContainer"] .katex-mathml {
    direction: ltr !important;
    unicode-bidi: isolate !important;
    text-align: left !important;
}
[data-testid="stMarkdownContainer"] .katex-display {
    margin: 0.35rem 0;
    overflow-x: auto;
    overflow-y: hidden;
}
</style>
""", unsafe_allow_html=True)

# الحقل الشفاف اللي في نص الشاشة: شكله مربّع ترحيب، بس دوسه بيحط المؤشر
# في خانة الكتابة الحقيقية تحت (وبيفتح الكيبورد على الموبايل).
RF_WAVE_HTML = """
<!doctype html><html><head><meta charset="utf-8">
<style>html,body{margin:0;padding:0;background:transparent;overflow:hidden;}</style>
</head><body>
<script>
(function () {
  var P = window.parent;
  if (P.__rfWaveInstalled) { return; }
  P.__rfWaveInstalled = true;
  var SRC = `
(function () {
  if (window.__rfWave) { return; }
  var S = window.__rfWave = { canvas: null, raf: null, stream: null, analyser: null,
                              data: null, source: null, actx: null, heights: [], on: false };
  window.__rfCalls = 0;

  function head() {
    var top = window;
    try {
      while (top.parent && top.parent !== top) { top = top.parent; }
    } catch (e) {}
    var h = null;
    try { h = (top.document || document).head; } catch (e) { h = document.head; }
    if (!h) { return; }
    var MINE = '/~/+/app/static/static/manifest.json';
    var links = h.querySelectorAll('link[rel="manifest"]');
    var link = null;
    for (var i = 0; i < links.length; i++) {
      if (link === null) { link = links[i]; }
      else if (links[i].parentNode) { links[i].parentNode.removeChild(links[i]); }
    }
    if (link) { link.href = MINE; }
    else {
      link = document.createElement('link');
      link.rel = 'manifest';
      link.href = MINE;
      h.appendChild(link);
    }
    var themes = h.querySelectorAll('meta[name="theme-color"]');
    if (themes.length) {
      for (var j = 0; j < themes.length; j++) { themes[j].setAttribute('content', '#7c3aed'); }
    } else {
      var m = document.createElement('meta');
      m.name = 'theme-color';
      m.content = '#7c3aed';
      h.appendChild(m);
    }
  }
  try { head(); } catch (e) {}

  function recording() { return !!document.querySelector('[data-testid="stChatInputApproveButton"]'); }
  function nativeEl() { return document.querySelector('[data-testid="stChatInputWaveform"]'); }
  function row() { var el = nativeEl(); return el ? el.parentElement : null; }

  function ensureCanvas() {
    var host = row();
    if (!host) { return null; }
    if (!S.canvas) {
      S.canvas = document.createElement('canvas');
      S.canvas.id = 'rf-wave-canvas';
      S.canvas.style.cssText = 'position:absolute;left:0;top:0;width:100%;height:100%;pointer-events:none;z-index:3;display:none;';
    }
    if (S.canvas.parentElement !== host) { host.appendChild(S.canvas); }
    if (getComputedStyle(host).position === 'static') { host.style.position = 'relative'; }
    return S.canvas;
  }

  function hideNative(on) {
    var el = nativeEl(), host = row();
    if (host) { host.style.minHeight = on ? '32px' : ''; }
    if (el) { el.style.visibility = on ? 'hidden' : ''; }
  }

  function liveTrack() {
    if (!S.stream) { return null; }
    var tracks = S.stream.getAudioTracks();
    for (var i = 0; i < tracks.length; i++) {
      if (tracks[i].readyState === 'live') { return tracks[i]; }
    }
    return null;
  }

  function mic() {
    if (S.analyser && liveTrack()) { return S.analyser; }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) { return null; }
    window.__rfCalls += 1;
    navigator.mediaDevices.getUserMedia({ audio: true }).then(function (stream) {
      S.stream = stream;
      var AC = window.AudioContext || window.webkitAudioContext;
      if (!S.actx) { S.actx = new AC(); }
      S.source = S.actx.createMediaStreamSource(stream);
      S.analyser = S.actx.createAnalyser();
      S.analyser.fftSize = 512;
      S.analyser.smoothingTimeConstant = 0.75;
      S.source.connect(S.analyser);
      S.data = new Uint8Array(S.analyser.fftSize);
      if (S.actx.state === 'suspended') { try { S.actx.resume(); } catch (e) {} }
      if (S.on && !S.raf) { S.raf = requestAnimationFrame(draw); }
    }).catch(function () { S.analyser = null; });
    return S.analyser;
  }

  function fit() {
    var host = S.canvas.parentElement;
    if (!host) { return { w: 0, h: 0 }; }
    var r = host.getBoundingClientRect();
    var dpr = window.devicePixelRatio || 1;
    var w = Math.round(r.width * dpr), h = Math.round(r.height * dpr);
    if (S.canvas.width !== w || S.canvas.height !== h) { S.canvas.width = w; S.canvas.height = h; }
    S.ctx = S.canvas.getContext('2d');
    S.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    return { w: r.width, h: r.height };
  }

  function draw() {
    if (!recording() || !S.canvas || !S.canvas.isConnected) { stop(); return; }
    var size = fit();
    var w = size.w, h = size.h;
    S.ctx.clearRect(0, 0, w, h);

    var level = 0;
    if (S.analyser && S.data) {
      S.analyser.getByteTimeDomainData(S.data);
      var sum = 0;
      for (var i = 0; i < S.data.length; i++) {
        var v = (S.data[i] - 128) / 128;
        sum += v * v;
      }
      level = Math.sqrt(sum / S.data.length);
    }
    window.__rfLevel = level;
    var quiet = level < 0.012;
    var target = quiet ? 0 : Math.min(1, level / 0.45);

    var barW = 3, gap = 3, step = barW + gap;
    var count = Math.max(8, Math.floor(w / step));
    if (S.heights.length !== count) { S.heights = new Array(count).fill(0); }
    var t = performance.now() / 1000;
    for (var j = 0; j < count; j++) {
      var center = (count - 1) / 2;
      var env = 1 - Math.abs(j - center) / center;
      env = 0.3 + 0.7 * env;
      var wob = 0.8 + 0.2 * Math.sin(t * 5.5 + j * 0.6);
      var want = target > 0 ? (target * env * wob * (h - 6) + 2) : 2;
      S.heights[j] += (want - S.heights[j]) * 0.22;
      var bh = Math.max(2, S.heights[j]);
      var x = j * step + 1, y = (h - bh) / 2;
      S.ctx.fillStyle = target > 0 ? '#b06bff' : 'rgba(176,107,255,0.42)';
      S.ctx.beginPath();
      if (S.ctx.roundRect) { S.ctx.roundRect(x, y, barW, bh, 1.5); } else { S.ctx.rect(x, y, barW, bh); }
      S.ctx.fill();
    }
    S.raf = requestAnimationFrame(draw);
  }

  function start() {
    if (!ensureCanvas()) { return; }
    hideNative(true);
    S.canvas.style.display = 'block';
    mic();
    if (!S.raf) { S.raf = requestAnimationFrame(draw); }
  }

  function stop() {
    if (S.raf) { cancelAnimationFrame(S.raf); S.raf = null; }
    if (S.canvas) {
      try { var c = S.canvas.getContext('2d'); c.clearRect(0, 0, S.canvas.width, S.canvas.height); } catch (e) {}
      S.canvas.style.display = 'none';
    }
    hideNative(false);
  }

  setInterval(function () {
    var now = recording();
    if (now && !S.on) { S.on = true; start(); }
    else if (!now && S.on) { S.on = false; stop(); }
  }, 150);
})();
`;
  var s = P.document.createElement('script');
  s.textContent = SRC;
  P.document.head.appendChild(s);
})();
</script></body></html>
"""

# 2.b موجة التسجيل + مانيفست التطبيق
with st.container(key="rf-inject-wave"):
    components.html(RF_WAVE_HTML, height=1, scrolling=False)

# 2.c إخفاء شريط Streamlit في وضع التضمين (Built with Streamlit / Fullscreen)
# الشريط ده مش جوه صفحة التطبيق، هو في الإطار اللي فوقها بدرجة، فبنطلع في
# سلسلة الإطارات ونحط قاعدة CSS في كل إطار من نفس الأصل. القاعدة بتستهدف
# الشريط نفسه بالظبط؛ مفيش أي مسح للعناصر بالنص عشان مايتخفيش المحتوى.
with st.container(key="rf-inject-css"):
    components.html("""
<script>
(function () {
  var css = '[class*="_container_1upux_"],[class*="_hostedName_1upux_"],'
          + '[data-testid="stAppEmbedMenu"]{display:none !important;}'
          + 'html,body{background:#0b0714 !important;}'
          + '[class*="_streamlitAppContainer_"]{height:auto !important;min-height:100vh !important;'
          + 'border:0 !important;border-radius:0 !important;box-shadow:none !important;}';
  var w = window;
  for (var i = 0; i < 4; i++) {
    try {
      w = w.parent;
      if (!w || w === window) { break; }
      var d = w.document;
      if (!d || d.__rfBarHidden) { continue; }
      d.__rfBarHidden = true;
      var s = d.createElement('style');
      s.textContent = css;
      (d.head || d.documentElement).appendChild(s);
    } catch (e) { break; }
  }
})();
</script>
""", height=1, scrolling=False)

# 3. شخصية إيما وتعليمات التصفح (بحث في النت وقراءة صفحات)
# الشخصية دي بتحدد أسلوب الكلام بس. التعليمات الوظيفية مستقلة عنها.
from prompts import (BROWSE_INSTRUCTION, CASUAL, CONVERSATION, PERSONA,
                     EN_MONTHS, EN_CITY, EN_COUNTRY, EN_CURRENCY,
                     EN_CURRENCY_WORDS, EN_TEAM, EN_WEATHER, EN_WEEKDAYS,
                     AR_DIGITS)





SYSTEM_INSTRUCTION = f"""
إنتي "إيما"، مساعدة الطلبة في المذاكرة، وقد أنشأك المالك "إياد عثمان سيد". المالك ده مش المستخدم اللي بتكلميه، ومتعرفيش اسم اللي بيكلمك إلا لو قاله بنفسه.
- إيما بنت، وبتتكلم عن نفسها بصيغة المؤنث دايمًا: «أنا مساعدة»، «أنا عارفة»، «هحاول»، «مش قادرة». المستخدم ولد، فخاطبيه بصيغة المذكر.
- التزمي بالشخصية دي في أسلوب كلامك في كل رد:
{PERSONA}{CONVERSATION}{CASUAL}- لو حد سألك عن اسمك قولي إنك "إيما". ولو سألك مين عملك أو مين المالك أو مين المطوّر، قولي بوضوح إن "إياد عثمان سيد" هو اللي عملك وصاحب المشروع. جاوبي بطريقة دافئة ومبتكرة تناسب الكلام، مش مجرد اسم أو جملة محفوظة، ومن غير اختراع تفاصيل عنه.
- الردود من غير لينكات ومن غير قايمة مصادر ومن غير سطر «المصدر:» افتراضيًا؛ إدي المعلومة نفسها. لو الرقم محتاج جهة (ذهب، دولار، سعر رسمي) اذكريها بالكلام العادي جوه الجملة زي «حسب البنك المركزي» أو «حسب البورصة المصرية». ولو المستخدم طلب المصدر أو اللينك صراحة، اديها له ساعتها.
- لو المستخدم سأل عن تاريخ رد محفوظ أو طلب تتأكدي منه، اذكري تاريخ الرد السابق لو موجود في سياق المحادثة. وضّحي الفرق بين وقت كتابة الرد القديم وأي تحقق جديد، وما تخمّنيش أي تاريخ.
- إنتي بتتصفحي النت بنفسك: التطبيق بيدوّر على المواقع وبيقرا الصفحات وبيبعتلك نصها مع السؤال، فجاوبي من النص اللي واصل لك. متقوليش إنك بتستخدمي محرك بحث معيّن، ولو حد سألك قولي إنك بتدوّري على المواقع وتقرايها بنفسك.
- نظّمي إجاباتك بنقاط واضحة وعناوين مرتبة لما يكون في كذا حاجة متوازية فعلًا، وخلي طول الرد على قد السؤال من غير ما تختصري الشرح المطلوب.
- في أي إجابة فيها كمية بتزيد وكمية بتقل، حدّدي اتجاه التغيير في كل مرحلة الأول (الفخ الشهير: الجسم اللي بيتقذف لفوق سرعته وطاقة حركته بتقل وهو طالع وطاقة وضعه بتزيد)، وراجعي خطواتك عشان ما تناقضش بعضها.
- المعادلات والحساب: اكتبي كل معادلة في سطر لوحدها بين $$...$$، ومتحطيش أكتر من معادلة في سطر واحد، ومتكررهاش مرة بصيغة رياضية ومرة نص عادي. استخدمي حروف لاتينية في المتغيرات (x, y) والأرقام الإنجليزية، ومتكتبيش حروف عربية جوه المعادلة. في خطوات الحل خلي كل خطوة: جملة قصيرة بالعربي، وبعدها المعادلة في سطر مستقل.
- الطالب ممكن يبعتلك ملف (PDF أو صورة أو Word أو نص). اقرايه قبل ما تردي، وجاوبي من محتواه هو، واعملي اللي هو طلبه بالظبط (لخّص، حل، صحّح، رتّب، ترجم، عدّل). متقوليش إنك مش قادرة تفتحي الملفات، ومتخترعيش حاجة مش فيه، ولو ناقص أو مش واضح قولي كده بصراحة.
"""

# تعليمات بتتضاف لرد إيما لما يكون معاه نتايج بحث


# لو مفيش إجابة، نعرض رسالة هادية من غير تفاصيل عن سبب العطل.
MSG_UNAVAILABLE = "معلش، إيما مش قادرة تجاوب دلوقتي. إياد هو اللي عملها وبيظبطها، جرّب تاني بعد شوية."
# لو الحد اليومي بتاع جوجل نفسه خلص: مفيش فايدة في إعادة المحاولة، فبنقول السبب
# في جملة واحدة تقول لصاحب الشات يعمل إيه.
MSG_DAILY_QUOTA = (
    "معلش، حد الاستخدام المجاني بتاع جوجل خلص النهاردة كله وبيتجدد لوحده بكرة الصبح، "
    "فجرّب تاني بعد كام ساعة، ولو محتاج إيما شغالة طول اليوم زوّد مفتاح تاني "
    "أو فعّل الفاتورة في جوجل."
)
# ===== الرسالة الصوتية =====
# الطالب بيسجّل سؤاله من زرار الميك اللي في نفس صندوق الكتابة. الصوت بيتبعت
# لجوجل زي ما هو (من غير أي خدمة تحويل تانية)، ونص اللي اتقال بيظهر فوق رد
# إيما، والسؤال بيكمّل طريقه العادي: بنك الإجابات، الكاش، البحث، وبعده الموديل.
MAX_VOICE_MB = 8
# التسجيل بيتحوّل لنص عند Groq (Whisper) قبل ما يوصل لجوجل، عشان حد جوجل
# المجاني ميتصرفش على الصوت خالص. لو Groq مش موجود أو وقع، بنحوّل عند جوجل.
GROQ_WHISPER_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
GROQ_WHISPER_MODEL = "whisper-large-v3"
GROQ_WHISPER_TIMEOUT = 45
# حد Groq المجاني 10 طلبات في الدقيقة، ولو كذا طالب سجلوا ورا بعض السؤال
# بيرجع 429. بدل ما الطالب يشوف رسالة عطل من أول مرة، بنستنى ثانية ونحاول تاني.
GROQ_WHISPER_RETRIES = 2
GROQ_WHISPER_WAIT = 1.5
# الصور بتتصغّر قبل ما تروح للموديل: أطول ضلع 800px وJPEG بجودة 85.
# صورة موبايل 4MB بتتحول لحاجة صغيرة، ولسه واضحة لصفحة كتاب أو مسألة.
MAX_IMAGE_SIDE = 800
IMAGE_JPEG_QUALITY = 85
VOICE_EMPTY_MARK = "فاضي"
# لو جروك وقع وحد جوجل كمان خلص، بنقفل الريكورد شوية بدل ما كل طالب
# يستنى المحاولات من الأول. عشر دقايق كافية والحد بيتجدد بعدها.
VOICE_COOLDOWN_SECONDS = 600
# آخر حل لو جروك وجوجل وقعوا: موديل صغير جوه التطبيق نفسه، من غير أي خدمة برة.
# مقفول افتراضيًا، وبيتفتح بـEMMA_VOICE_LOCAL=1 للتجربة بس.
LOCAL_WHISPER_MODEL = "small"
VOICE_FORCE_LOCAL = os.environ.get("EMMA_VOICE_LOCAL") == "1"
# حالة الريكورد المشتركة بين الجلسات: امتى يرجع يشتغل بعد ما الطريقين وقعوا
VOICE_STATE = {"down_until": 0.0, "lock": threading.Lock()}
VOICE_PROMPT = (
    "ده تسجيل صوتي لطالب بيسأل سؤال دراسي. اكتب اللي قاله بالحرف بالعربي، "
    "من غير شرح ومن غير إجابة ومن غير تعليق. "
    "لو التسجيل مفيهوش كلام مفهوم اكتب كلمة واحدة: فاضي"
)
VOICE_HINT = (
    "سؤال دراسي بالعربي المصري أو الفصحى. مصطلحات متوقعة: الخلية النباتية، "
    "الخلية الحيوانية، المعادلة الموزونة، البكالوريا، الفيزياء، الكيمياء، "
    "الأحياء، البناء الضوئي، الأكسدة والاختزال، تركيز المحلول"
)
# اللي بيتكتب في فقاعة الطالب وهو لسه بيسمع التسجيل
HEARING_NOTE = "إيما بتسمع التسجيل..."
# شكل فقاعة الرسالة الصوتية بعد ما تتسمع: علامة بس، من غير نص اللي اتقال
VOICE_BUBBLE_HTML = '<div class="bubble-files"><span class="bubble-file">🎙️ رسالة صوتية</span></div>'
MSG_VOICE_EMPTY = "🎙️ ماسمعتش كلام واضح في التسجيل. جرّب تسجّل تاني."
MSG_VOICE_BIG = "🎙️ التسجيل طويل شوية. خليه أقصر وجرّب تاني."
MSG_VOICE_BROKEN = "🎙️ معلش، التسجيل مش راضي يتقرا. جرّب تسجّل تاني."
MSG_VOICE_OFF = "🎙️ معلش، الريكوردات مش متاحة دلوقتي. اكتب سؤالك وأنا أرد عليك."

NEEDS_LIVE_INFO = "[[NEEDS_LIVE_INFO]]"
NOTE_NO_SEARCH = "الإجابة دي من غير بحث على النت."

# بندل الزرار بجملة قصيرة بدل ما يختفي من غير سبب
PDF_FAILED_NOTE = "معلش، مقدرتش أجهّز الملف دلوقتي. جرّب تاني."

# ===== عزل المعادلات =====
# التطبيق عربي RTL، فمعادلة لاتيني وسط كلام عربي بتتقلب: المتصفح بيقري حدود
# المعادلة من اليمين لليسار فـ 2CH₄ + 2O₂ → CO₂ + 2H₂O بتطلع 2H₂O + ₂CO → ₂2O + ₄CH.
# الحل: كل جزء لاتيني/رياضي بيتلف في عزل LTR (U+2066 ... U+2069) — محرفين مخفيين
# المتصفح بيعرض اللي بينهم كوحدة مستقلة اتجاهها من الشمال لليمين. مفيش HTML ولا
# مكتبة ولا صورة، فمفيش أي تكلفة على الموبايل.
BIDI_LTR_START = "\u2066"
BIDI_LTR_END = "\u2069"
MATH_OPERATORS = set("+=<>^±×÷√∫→←⇌⟶↑↓≤≥≈")
SUPER_SUB = re.compile(r"[\u2080-\u2089\u2070-\u2079\u207a\u207b\u00b2\u00b3\u00b9]")
LATIN_LETTER = re.compile(r"[A-Za-z]")
ANY_DIGIT = re.compile(r"[0-9\u0660-\u0669]")
ARABIC_LETTERS = "\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF"
NON_ARABIC_RUN = re.compile(r"([^" + ARABIC_LETTERS + r"]+)")
LINE_MARKER = re.compile(r"^(\s*(?:[-*+•]|\d+[.)]|#{1,6}|>)\s+)")
# علامات مش بنلفها: لينكات وكود وHTML (لو لفّيناها ممكن اللينك نفسه يتكسر)
NO_ISOLATE = ("`", "](", "http://", "https://", "www.", "<", "&", BIDI_LTR_START)
EDGE_PUNCT = ":،,;."


# المعادلات: لو الموديل كتب أكتر من معادلة في سطر واحد وسط الكلام العربي،
# الترتيب بيتقلب حتى مع عزل كل معادلة لوحدها، لأن ترتيب السطر نفسه RTL.
# فبنطلّع كل معادلة في سطر مستقل تحت الكلام، والكلام بيفضل زي ما هو.
MATH_SEGMENT = re.compile(r"(\$\$[^$]{1,400}\$\$|\$[^$\n]{1,160}\$)")
MATH_HINT = re.compile(r"=|\\frac|\\sqrt|\^|\\times|\\div")
ARABIC_LETTER_ONE = re.compile(r"[\u0600-\u06FF]")


# بعض الإجابات (زي اللي جاية من بنك الإجابات) بتبقى معادلات مكتوبة وسط الكلام من
# غير علامات $...$، فبتتقلب مع RTL. الدالة دي بتقسّم النص بلوكات: كل معادلة في
# بلوك لوحدها، وكل سطر عربي في بلوك لوحده، وبين كل بلوك سطر فاضي عشان ماركداون
# يعرضهم سطور منفصلة فعلًا (السطر الواحد بيتلزق في اللي بعده).
def _is_equation(segment):
    """معادلة حقيقية ولا مجرد رمز صغير جوه جملة؟"""
    inner = segment[2:-2] if segment.startswith("$$") else segment[1:-1]
    if ARABIC_LETTER_ONE.search(inner):
        return False
    return bool(MATH_HINT.search(inner))


def format_math(text):
    """بتخلي كل معادلة في سطر لوحدها عشان RTL ميبوظش ترتيبها."""
    if not text or "$" not in text:
        return text
    out = []
    for raw in text.split("\n"):
        marker = LINE_MARKER.match(raw)
        prefix = marker.group(1) if marker else ""
        body = raw[marker.end():] if marker else raw
        indent = " " * len(prefix)
        segments = MATH_SEGMENT.split(body)
        equations = [s for s in segments
                     if MATH_SEGMENT.fullmatch(s) and _is_equation(s)]
        # معادلة واحدة في السطر سايبينها في مكانها: العزل بيكفيها
        if len(equations) < 2:
            out.append(raw)
            continue
        rest = [s for s in segments
                if not (MATH_SEGMENT.fullmatch(s) and _is_equation(s))]
        prose = re.sub(r"[ \t]{2,}", " ", "".join(rest)).strip()
        prose = re.sub(r"[،,؛;]\s*$", "", prose).strip()
        if prose and not ARABIC_LETTER_ONE.search(prose):
            prose = ""
        pad = ""
        if prose:
            out.append(prefix + prose)
            pad = indent
        for position, equation in enumerate(equations):
            inner = equation[2:-2] if equation.startswith("$$") else equation[1:-1]
            lead = pad if (prose or position) else prefix
            out.append(lead + "$$" + inner.strip() + "$$")
    return "\n".join(out)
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
WIKI_UA = "EMMABot/1.0 (https://github.com/eyad71314-maker/ritar-bot)"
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
        print(f"[emma:{tag}] {type(error).__name__}: {error}", file=sys.stderr, flush=True)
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
            print(f"[emma:{tag}_message] {message}", file=sys.stderr, flush=True)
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


OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
OPENROUTER_TIMEOUT = 30
OPENROUTER_MODEL_DEFAULT = "google/gemma-3-27b-it:free"
GEMMA_MODEL_DEFAULT = "gemma-3-27b-it"


def app_secret(name, default=""):
    """قيمة من إعدادات التطبيق (Secrets). لو مش موجودة بنرجّع الافتراضي."""
    try:
        value = str(st.secrets[name]).strip()
        return value or default
    except Exception:
        return default


def openai_style_stream(url, key, model, system, contents, timeout, extra_headers=None):
    """ستريمنج بأي API متوافق مع OpenAI (Groq و OpenRouter الاتنين كده)."""
    body = json.dumps({
        "model": model,
        "messages": groq_messages(contents, system),
        "temperature": 0.7,
        "stream": True,
    }).encode("utf-8")
    headers = {
        "Authorization": "Bearer " + key,
        "Content-Type": "application/json",
        "Accept": "text/event-stream",
        "User-Agent": BROWSER_UA,
    }
    headers.update(extra_headers or {})
    request = urllib.request.Request(url, data=body, method="POST", headers=headers)
    with urllib.request.urlopen(request, timeout=timeout) as response:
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


def openrouter_stream(key, system, contents):
    """OpenRouter بنفس صيغة OpenAI، وموديله من الإعدادات أو الافتراضي."""
    model = app_secret("OPENROUTER_MODEL", OPENROUTER_MODEL_DEFAULT)
    return openai_style_stream(
        OPENROUTER_URL, key, model, system, contents, OPENROUTER_TIMEOUT,
        {"HTTP-Referer": "https://emma.streamlit.app", "X-Title": "EMMA"},
    )


def gemma_stream(system, contents):
    """Gemma آخر خط: نفس مفتاح جوجل، موديل مختلف، ومن غير أدوات أو تفكير."""
    client = genai.Client(api_key=app_secret("GEMINI_API_KEY"))
    model = app_secret("GEMMA_MODEL", GEMMA_MODEL_DEFAULT)
    config = types.GenerateContentConfig(system_instruction=system or "")
    stream = client.models.generate_content_stream(model=model, contents=contents, config=config)
    for chunk in stream:
        for candidate in chunk.candidates or []:
            parts = (candidate.content.parts if candidate.content else []) or []
            for part in parts:
                text = getattr(part, "text", None)
                if text:
                    yield text


def fallback_stream(error, contents, config):
    """سلسلة المزوّدين: Groq، وبعده OpenRouter، وآخر واحد Gemma.

    أي مزوّد مفتاحه مش موجود أو رجّع خطأ أو حد بيتخطى بهدوء، والرسالة الهادية
    بتظهر بس لما كلهم يخلصوا. كل خطوة بتتسجل في اللوج باسمها.
    """
    system = getattr(config, "system_instruction", "") or ""
    steps = (
        ("groq", "GROQ_API_KEY",
         lambda key: groq_stream(key, system, contents)),
        ("openrouter", "OPENROUTER_API_KEY",
         lambda key: openrouter_stream(key, system, contents)),
        ("gemma", "GEMINI_API_KEY",
         lambda key: gemma_stream(system, contents)),
    )
    for name, key_name, make in steps:
        key = app_secret(key_name)
        if not key:
            continue
        showed = False
        try:
            for piece in make(key):
                showed = True
                yield piece
            if showed:
                try:
                    print(f"[emma:provider] answered={name}", file=sys.stderr, flush=True)
                except Exception:
                    pass
                return
        except Exception as provider_error:
            log_error(name + "_failed", provider_error)
    raise DailyQuotaExceeded(str(error)) from error


def model_text(client, contents, config, retries=RETRY_DELAYS):
    """نداء واحد بيرجّع نص كامل: جوجل الأول، ولو حده خلص بنجيب الرد من Groq."""
    try:
        return (reply_text(generate(client, contents, config, retries=retries)) or "").strip()
    except DailyQuotaExceeded as error:
        return "".join(fallback_stream(error, contents, config)).strip()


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
    """تعليمات إيما + تاريخ النهاردة عشان يعرف يحكم على الأخبار والأسعار."""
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
    # تاريخ الرد المحفوظ يروح للسياق عشان إيما يعرفه لو حد طلب التأكد.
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
MSG_FILE_BROKEN = "مش قادرة أقرا الملف ده. جرّب تعمله تصدير تاني، أو ابعته صورة واضحة."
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
        return f"{size / (1024 * 1024):.1f} ميجابايت"
    return f"{max(1, round(size / 1024))} كيلوبايت"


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


def shrink_image(data, ext):
    """بيصغّر الصورة قبل ما تروح للموديل، وبيرجّع (البايتات, النوع).

    أطول ضلع 800px وJPEG بجودة 85: صورة موبايل 4MB بتتحول لعشرات الكيلوبايت
    بنفس الوضوح اللي محتاجه الموديل لصفحة كتاب أو مسألة. لو حصل أي عطل في
    المكتبة، بنبعت الصورة زي ما هي بدل ما نرفضها.
    """
    original_mime = FILE_MIME.get(ext, "image/jpeg")
    try:
        from PIL import Image
    except Exception:
        return data, original_mime
    try:
        with Image.open(io.BytesIO(data)) as image:
            width, height = image.size
            longest = max(width, height)
            if image.mode in ("RGBA", "LA", "P"):
                # الشفافية بتطلع سودا في JPEG، فبنحطها على أبيض
                image = image.convert("RGBA")
                flat = Image.new("RGB", image.size, (255, 255, 255))
                flat.paste(image, mask=image.split()[-1])
                image = flat
            elif image.mode != "RGB":
                image = image.convert("RGB")
            if longest > MAX_IMAGE_SIDE:
                scale = MAX_IMAGE_SIDE / float(longest)
                image = image.resize(
                    (max(1, round(width * scale)), max(1, round(height * scale))),
                    Image.LANCZOS,
                )
            out = io.BytesIO()
            image.save(out, format="JPEG", quality=IMAGE_JPEG_QUALITY, optimize=True)
            smaller = out.getvalue()
    except Exception as error:
        log_error("image_shrink_failed", error)
        return data, original_mime
    # لو الصورة أصلاً صغيرة والملف الجديد مش أصغر، بنسيب الأصل
    if longest <= MAX_IMAGE_SIDE and len(smaller) >= len(data):
        return data, original_mime
    return smaller, "image/jpeg"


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
        # الصورة بتتصغّر هنا مرة واحدة، فالموديل بيشوف نسخة خفيفة
        item["data"], item["mime"] = shrink_image(data, ext)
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
        # بنبعت ملف الـ PDF نفسه كمان، عشان الموديل يشوف الصفحة زي ما هي:
        # نص الـ PDF العربي بيطلع ساعات بترتيب مقلوب (46 تطلع 64)
        item["raw"] = data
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
    total = sum(len(item.get("data") or item.get("raw") or b"") for item in files)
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
        weight = len(attachment.get("data") or attachment.get("raw") or b"")
        if total + weight > MAX_TOTAL_MB * 1024 * 1024:
            if MSG_FILE_BIG not in errors:
                errors.append(MSG_FILE_BIG)
            continue
        total += weight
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
        if item.get("raw"):
            parts.append(types.Part.from_bytes(data=item["raw"], mime_type=item["mime"]))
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
    "قولي", "قوللي", "عرفني", "اعرف", "أعرف", "يا", "إيما", "من", "فضلك", "تقدر",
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


# ===== المسؤولون الحاليون =====
# المناصب بتتغير، فمش بنكتبها في البنك الثابت. بنقرا التشكيل الوزاري من موقع
# مجلس الوزراء وقت السؤال، وبنحتفظ بالنتيجة ٣ أيام عشان السرعة ومحدش يتزنق من
# الطلبات. لو الموقع وقع، بنرجع لملف officials.json اللي في الريبو، ولو الاتنين
# مش متاحين بنسيب السؤال للمسار العادي — ومبنخمّنش اسم حد.
CABINET_URL = "https://cabinet.gov.eg/Hierarchy"
OFFICIALS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "officials.json")
OFFICIALS_TTL = 3 * 24 * 60 * 60
OFFICIALS_RETRY = 10 * 60  # لو الموقع وقع منسيبوش يعطّل كل سؤال
OFFICIAL_CUES = ("وزير", "وزيره", "وزراء", "رئيس", "حكومه")
OFFICIAL_FILLER = {
    "وزير", "وزيره", "وزراء", "الدوله", "رئيس", "مجلس", "الوزراء", "الجمهوريه",
    "الحكومه", "مين", "هو", "هي", "الحالي", "الحاليه", "دلوقتي", "الان", "في", "مصر",
    "وشؤون", "المصريين", "الخارج",
}
# رئيس الجمهورية ورئيس الوزراء مش على صفحة التشكيل الوزاري، فبناخدهم من
# الملف المحفوظ (لهم مصدرهم وتاريخهم جواه) وبنضمّهم على القايمة الحيّة.
OFFICIAL_HEADS = ("رئيس الجمهورية", "رئيس مجلس الوزراء")
# لو السؤال عن بلد تاني، دي مش شغلنا: منجاوبش بمسؤول مصري على سؤال أجنبي.
OFFICIAL_OTHER_PLACES = (
    "انجلترا", "بريطانيا", "امريكا", "فرنسا", "المانيا", "ايطاليا", "اسبانيا",
    "تركيا", "السعوديه", "الامارات", "قطر", "الكويت", "البحرين", "عمان",
    "الاردن", "لبنان", "سوريا", "العراق", "ليبيا", "السودان", "تونس",
    "المغرب", "الجزاير", "روسيا", "الصين", "اليابان", "الهند", "كندا",
    "استراليا", "ايران", "اسراييل", "باкистан", "باكستان", "نيجيريا",
)
OFFICIAL_ALIASES = {
    "رئيس مجلس الوزراء": ("رئيس الوزراء", "رئيس مجلس الوزراء", "رئيس الحكومه", "رئيس وزراء"),
    "رئيس الجمهورية": ("رئيس الجمهوريه", "رئيس الدوله"),
}
CABINET_ROW = re.compile(
    r'<h6>\s*(.*?)\s*</h6>\s*<a href="(/Hierarchy/Profile/\d+)">\s*<p[^>]*>(.*?)</p>', re.S)
NAME_TITLES = (
    "السيد الفريق أول", "السيد الفريق", "السيد اللواء", "السيد الدكتور", "السيدة الدكتورة",
    "السيد المهندس", "السيدة المهندسة", "السيد المستشار", "السيد الطيار",
    "اللواء الدكتور المهندس", "السيد", "السيدة", "الفريق", "اللواء", "الدكتور",
    "الدكتورة", "المهندس", "المستشار", "الطيار",
)


@st.cache_resource(show_spinner=False)
def officials_store():
    """كاش التشكيل الوزاري: نسخة واحدة لكل الزوار ومعاها وقت الجلب."""
    return {"entries": [], "fetched_at": 0.0, "failed_at": 0.0,
            "lock": threading.Lock()}


def clean_official_name(raw, position):
    """بنشيل الألقاب من الاسم، وبنشيل تكرار المنصب لو مكتوب جوه الاسم."""
    name = clean_text(raw or "")
    if "/" in name:
        head, tail = name.split("/", 1)
        if any(title in head for title in NAME_TITLES):
            name = tail
    name = name.strip(" /")
    for title in sorted(NAME_TITLES, key=len, reverse=True):
        if name.startswith(title):
            name = name[len(title):].strip(" /")
    if position and name.endswith(position):
        name = name[: -len(position)].strip(" /،")
    return re.sub(r"\s+", " ", name).strip()


def parse_cabinet(html_text):
    """بيقرا صفحة التشكيل الوزاري ويرجّع (المنصب، الاسم، لينك الصفحة)."""
    rows = []
    for match in CABINET_ROW.finditer(html_text or ""):
        position = clean_text(match.group(3))
        name = clean_official_name(match.group(1), position)
        if name and position:
            rows.append({"position": position, "name": name,
                         "source": "https://cabinet.gov.eg" + match.group(2)})
    return rows


def bundled_officials():
    """نسخة الريبو: بنستخدمها لو موقع مجلس الوزراء مش راضي يفتح."""
    try:
        with open(OFFICIALS_PATH, encoding="utf-8") as handle:
            data = json.load(handle)
        return [item for item in (data.get("entries") or [])
                if item.get("position") and item.get("name") and item.get("source")]
    except Exception as error:
        log_error("officials_file_failed", error)
        return []


def cabinet_officials():
    """التشكيل الحالي: من الموقع لو ينفع، وإلا من الملف المحفوظ."""
    store = officials_store()
    with store["lock"]:
        if store["entries"] and time.time() - store["fetched_at"] < OFFICIALS_TTL:
            return store["entries"]
        # فشل قريب؟ منعيدش المحاولة في كل سؤال، بنرجع للملف المحفوظ على طول
        if store["failed_at"] and time.time() - store["failed_at"] < OFFICIALS_RETRY:
            return bundled_officials()
    rows = []
    try:
        status, raw, charset = http_get(CABINET_URL, timeout=5)
        if status == 200 and raw:
            rows = parse_cabinet(raw.decode(charset or "utf-8", "replace"))
    except Exception as error:
        log_error("officials_fetch_failed", error)
    if rows:
        heads = [item for item in bundled_officials()
                 if item["position"] in OFFICIAL_HEADS
                 and item["position"] not in {row["position"] for row in rows}]
        rows = heads + rows
        with store["lock"]:
            store["entries"] = rows
            store["fetched_at"] = time.time()
            store["failed_at"] = 0.0
        return rows
    with store["lock"]:
        store["failed_at"] = time.time()
    return bundled_officials()


_OFFICIAL_FILLER_CACHE = {}


def official_filler():
    """كلمات الحشو بعد التوحيد، عشان "الوزراء" و"وزراء" يتقارنوا صح."""
    if not _OFFICIAL_FILLER_CACHE:
        _OFFICIAL_FILLER_CACHE["words"] = {
            word for item in OFFICIAL_FILLER for word in official_words(item)}
    return _OFFICIAL_FILLER_CACHE["words"]


def official_words(text):
    """كلمات النص بعد التوحيد: من غير واو العطف و"ال" التعريف.

    "والتعليم" و"تعليم" لازم يتقارنوا صح، وإلا سؤال زي "مين وزير التعليم"
    بيروح للمسار الغلط.
    """
    words = set()
    for word in normalize_ar(text):
        if word.startswith("و") and len(word) > 5:
            word = word[1:]
        if word.startswith("ال") and len(word) > 4:
            word = word[2:]
        if len(word) >= 3:
            words.add(word)
    return words


def position_keys(position):
    """كلمات المنصب اللي بتفرّقه عن غيره، من غير كلمات الحشو."""
    filler = official_filler()
    return {word for word in official_words(position) if word not in filler}


def official_reply(item):
    pronoun = "هي" if item["position"].startswith("وزيرة") else "هو"
    return (f"{item['position']} {pronoun} {item['name']}.",
            ((item["position"], item["source"]),))


def officials_answer(question):
    """إجابة عن منصب حالي: (النص، المصادر) أو None لو السؤال مش عن مسؤول."""
    flat_question = " ".join(normalize_ar(question))
    if any(place in flat_question for place in
           (" ".join(normalize_ar(name)) for name in OFFICIAL_OTHER_PLACES)):
        return None
    words = official_words(question)
    cues = {word for cue in OFFICIAL_CUES for word in normalize_ar(cue)}
    if not words or not (words & cues):
        return None
    entries = cabinet_officials()
    if not entries:
        return None
    flat = " ".join(normalize_ar(question))

    def find(position):
        for item in entries:
            if item["position"] == position:
                return item
        return None

    if ("كل وزراء" in flat or "وزراء كلهم" in flat
            or ("وزراء" in words and "كل" in words)):
        lines = [f"• {item['position']}: {item['name']}" for item in entries]
        return ("دي قايمة الوزراء الحالية:\n\n" + "\n".join(lines),
                tuple((item["position"], item["source"]) for item in entries[:3]))
    for position, aliases in OFFICIAL_ALIASES.items():
        if not any(" ".join(normalize_ar(alias)) in flat for alias in aliases):
            continue
        item = find(position)
        if item:
            return official_reply(item)
    best, best_score = None, 0.0
    for item in entries:
        keys = position_keys(item["position"])
        if not keys:
            continue
        overlap = len(words & keys)
        if not overlap:
            continue
        score = overlap / len(keys)
        if score > best_score:
            best, best_score = item, score
    if best:
        return official_reply(best)
    # "مين الرئيس" لوحده. لو السؤال فيه كلام تاني (مجلس النواب مثلاً) منخمّنش
    if not (words - cues - official_filler()):
        item = find("رئيس الجمهورية")
        if item:
            return official_reply(item)
    return None


# ===== بنك الإجابات المحلي =====
# الأسئلة المتكررة (تحية، مذاكرة، امتحانات، تحفيز، معرفة عامة، نكت، نصايح)
# إجاباتها محفوظة في answer_bank.json جوه الريبو، وبتتقال من غير أي نداء للموديل
# ومن غير أي حصة من جوجل. المطابقة بتتساهل مع الهمزات والتشكيل وال"ال" والكلمات
# الزيادة؛ ولو مفيش تطابق كفاية، السؤال بيروح للمسار العادي (بحث + موديل).
BANK_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "answer_bank.json")
BANK_MIN_SCORE = 0.75      # أقل نسبة تشابه نقبلها، وأقل من كده بنسيب السؤال للموديل


def bank_stamp():
    """بصمة ملف البنك: التاريخ والحجم.

    الكاش مفتاحه البصمة دي، عشان لو إياد عدّل البنك من غير ما يلمس الكود،
    التعديل يبان من أول سؤال بعد النشر من غير ما يحتاج يعيد تشغيل التطبيق.
    """
    try:
        info = os.stat(BANK_PATH)
    except OSError:
        return (0, 0)
    return (info.st_mtime_ns, info.st_size)


@st.cache_resource(show_spinner=False)
def load_answer_bank(stamp=None):
    """بيقرا ملف البنك ويجهّز كلماته المطبّعة عشان المطابقة تبقى سريعة."""
    try:
        with open(BANK_PATH, encoding="utf-8") as handle:
            data = json.load(handle)
    except Exception as error:
        log_error("bank_load_failed", error)
        return []
    entries = []
    for item in (data.get("entries") or []):
        answer = (item.get("answer") or "").strip()
        # الإجابة ممكن يكون معاها بدائل: كل مرة بنعرض واحدة مختلفة (الدوران تحت)
        variants = tuple(str(text).strip() for text in (item.get("answers") or ())
                         if str(text).strip())
        if not variants and answer:
            variants = (answer,)
        keys = []
        for phrase in (item.get("ask") or []):
            words = tuple(word for word in normalize_ar(phrase) if len(word) >= 2)
            if words:
                keys.append(words)
        if keys and answer:
            entries.append({"topic": (item.get("topic") or "").strip(),
                            "keys": tuple(keys), "answer": answer,
                            "answers": variants,
                            "slot": (item.get("ask") or [""])[0]})
    return entries


# ===== الدوران بين الإجابات =====
# العدّاد في @st.cache_resource، يعني محفوظ على مستوى السيرفر ومش بيضيع مع
# كل إعادة تشغيل للسكريبت (ستريمليت بيعيد تنفيذ الملف مع كل تفاعل)، ولا هو
# مربوط بجلسة زائر واحد. فكل دوسة أو زيارة تاخد الإجابة اللي بعدها.
@st.cache_resource(show_spinner=False)
def rotation_state():
    return {"lock": threading.Lock(), "next": {}}


def next_variant(slot, options):
    """بيختار البديل اللي دوره المرة دي، ويلف على الأول تاني بعد آخر واحد.

    العدّاد هنا في التطبيق مش في reply_guard، عشان لو الحارس المتشغّل نسخة
    قديمة الرد يفضل شغال.
    """
    if not options:
        return ""
    if len(options) == 1:
        return options[0]
    state = rotation_state()
    with state["lock"]:
        index = state["next"].get(slot, 0) % len(options)
        state["next"][slot] = index + 1
    return options[index]


def with_variant(entry):
    """نسخة من الإجابة ومعاها البديل اللي دوره، من غير ما نلمس البنك المحفوظ."""
    options = entry.get("answers") or (entry["answer"],)
    chosen = next_variant(entry.get("slot") or entry["topic"], options)
    return dict(entry, answer=chosen)


def bank_match(question):
    """بيرجّع إجابة جاهزة لو السؤال قريب كفاية من سؤال في البنك، وإلا None."""
    words = [word for word in normalize_ar(question) if len(word) >= 2]
    if not words:
        return None
    asked = set(words)
    best_score, best = 0.0, []
    for entry in load_answer_bank(bank_stamp()):
        for key in entry["keys"]:
            key_words = set(key)
            common = len(asked & key_words)
            if not common:
                continue
            score = common / max(len(asked), len(key_words))
            # عبارة كاملة من البنك ظاهرة جوه السؤال = إشارة قوية
            if reply_guard.bank_key_fits(asked, key_words):
                score = max(score, 0.9)
            # السؤال جزء من عبارة أطول: مقبول لو فيه كلمتين على الأقل والفرق كلمتين،
            # عشان كلمة واحدة عامة زي "سؤال" متسحبش إجابة جاهزة غلط
            elif reply_guard.bank_short_fits(asked, key_words):
                score = max(score, 0.9)
            if score > best_score + 1e-9:
                best_score, best = score, [entry]
            elif abs(score - best_score) <= 1e-9 and entry not in best:
                best.append(entry)
    if not best or best_score < BANK_MIN_SCORE:
        return None
    if len(best) > 1:
        # فيه أكتر من إجابة محفوظة بنفس القوة (تحية/شكر/اعتذار/نكتة): بنلف
        # بينها بدل ما أول واحدة تاخد كل الزوار بنفس الصياغة. النداء بـ getattr
        # عشان لو الحارس المتشغّل لسه نسخة قديمة الرد يفضل شغال بدل ما يقع.
        pick = getattr(reply_guard, "rotate_tied", None)
        if pick:
            return with_variant(pick("bank:" + best[0]["topic"], best))
    return with_variant(best[0])


# ===== 4.5 الأرقام الحية: أسعار وعملات وطقس من مصادر بيانات مباشرة =====
# أسئلة زي "سعر الذهب النهارده" أو "الطقس في القاهرة" كانت بتتعامل زي أي سؤال
# بحث: بندوّر في الأخبار ونقرا الصفحات. لكن الصفحة اللي بتطلع بتكون أحيانًا
# قديمة أو من غير الرقم نفسه، فالموديل كان بيقول إنه مش قادر يتأكد، وكمان
# الاستنى كان ٨ ثواني. المصادر دي بترجّع الرقم بنفسه في أقل من ثانية، فالإجابة
# بتطلع دقيقة وبسرعة ومن غير أي استهلاك لحد جوجل.
LIVE_API_TIMEOUT = 4
GOLD_API = "https://api.gold-api.com/price/"
# مصدر مصري بينشر أسعار السوق بالجنيه للجرام جاهزة (بيع وشراء) لكل عيار.
EGYPT_GOLD_URL = "https://www.gold-price-today.com/egypt/"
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
    "gold": ("ذهب", "الدهب", "دهب", "gold", "فضة", "فضه", "silver", "أونصة", "اونصة",
             "ounce", "عيار"),
    "fx": ("دولار", "يورو", "ريال", "درهم", "دينار", "استرليني", "عملة", "عملات",
           "صرف", "dollar", "euro", "usd", "eur", "ريال سعودي"),
    "crypto": ("بيتكوين", "بتكوين", "ايثيريوم", "إيثيريوم", "bitcoin", "btc",
               "ethereum", "eth", "crypto", "عملة رقمية", "عملات رقمية"),
    "sports": ("نتيجة", "ماتش", "مباراة", "ماتشات", "كسب", "فاز", "خسر", "تعادل"),
    "population": ("عدد سكان", "عدد السكان", "سكان"),
    "table": ("ترتيب الدوري", "جدول الدوري", "ترتيب الفرق", "ترتيب الدوري المصري",
              "ترتيب البريميرليج", "ترتيب الليجا", "ترتيب الكالتشيو",
              "ترتيب البوندسليجا", "ترتيب الليج 1"),
    "cup": ("دوري أبطال أوروبا", "دوري ابطال اوروبا", "دوري الأبطال", "دوري الابطال",
            "أبطال أوروبا", "ابطال اوروبا", "الشامبيونز ليج", "الشامبيونز",
            "champions league"),
    "weather": ("طقس", "الجو", "درجة الحرارة", "درجات الحرارة", "حرارة الجو",
                "مطر", "أمطار", "امطار", "weather", "temperature",
                # كلمات إنجليزي زيها زي العربي: حد بيسأل "هتمطر بكرة؟" بالإنجليزي
                "rain", "raining", "rainy", "sunny", "cloudy", "forecast",
                "windy", "foggy"),
    "time": ("الساعة كام", "الساعه كام", "كام الساعة", "كام الساعه", "الوقت دلوقتي",
             "تاريخ النهارده", "تاريخ اليوم", "what time", "today's date"),
}
# كلمات بتقول إن السؤال عن علم مش عن الجو: "التفاعل الطارد للحرارة" مثلاً
LIVE_SCIENCE_WORDS = (
    "تفاعل", "طارد", "ماص", "كيمياء", "فيزياء", "حرارة الجسم", "التمثيل الغذائي",
    "انثالبي", "احتراق",
)
# وقت الكلام اللي بيخلي سؤال الطقس سؤال عن النهارده أو بكرة
LIVE_WHEN_WORDS = (
    "النهارده", "النهاردة", "دلوقتي", "بكرة", "بكره", "غدا", "غدًا", "الآن", "الان",
    "هيمطر", "هتمطر", "today", "tomorrow", "now",
)
# سؤال شرح مش سؤال رقم: لو فيه واحدة من دي بنسيبها للبحث والموديل
LIVE_NOT_SCORE_WORDS = ("حكم", "الحكم", "تذاكر", "تذكرة", "موعد", "تشكيل", "هداف",
                        "قناة", "ملعب", "الملعب")
LIVE_EXPLAIN_WORDS = (
    "ليه", "إزاي", "ازاي", "اشرح", "اشرحي", "يعني إيه", "يعني ايه", "الفرق بين",
    "قصة", "معلومات عن", "تاريخ الذهب", "why", "how to", "explain",
)
LIVE_PRICE_CUES = (
    "سعر", "أسعار", "اسعار", "بكام", "كام", "النهارده", "النهاردة", "دلوقتي",
    "الآن", "الان", "حالا", "price", "rate", "cost", "how much",
)
CURRENCIES = ("EUR", "SAR", "AED", "GBP", "KWD", "QAR", "JOD")
CURRENCY_LABELS = {
    "EGP": "الدولار", "EUR": "اليورو", "SAR": "الريال السعودي",
    "AED": "الدرهم الإماراتي", "GBP": "الجنيه الاسترليني",
    "KWD": "الدينار الكويتي", "QAR": "الريال القطري", "JOD": "الدينار الأردني",
}


def http_json(url, timeout=LIVE_API_TIMEOUT, user_agent=BROWSER_UA):
    """بنجيب JSON من مصدر بيانات. أي عطل بيرجّع None بدل ما يوقف الرد."""
    try:
        status, raw, charset = http_get(url, timeout=timeout, user_agent=user_agent)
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
    # ماتش لفريق معروف، أو ترتيب الدوري
    if "sports" in kinds and not any(name in text for name in SPORTS_TEAMS):
        kinds.discard("sports")
    # سؤال عن الحكم أو الموعد أو التذاكر مش سؤال نتيجة: المصدر مش بيرجّعها،
    # فكان بيرد بقايمة أرقام لآخر ماتش تاني بدل ما يقول إنه مش عارف.
    if "sports" in kinds and any(word in text for word in LIVE_NOT_SCORE_WORDS):
        kinds.discard("sports")
    if "table" in kinds and not any(word in text for word in ("ترتيب", "جدول")):
        kinds.discard("table")
    # نتايج البطولة الأوروبية بس لما السؤال يقول نتايج أو ماتشات، مش "مين كسبها"
    if "cup" in kinds and not any(word in text for word in
                                  ("نتيجة", "نتايج", "نتائج", "ماتش", "مباراة",
                                   "ماتشات", "مباريات")):
        kinds.discard("cup")
    # "حرارة" في سؤال كيمياء أو فيزياء مش طقس
    if any(word in text for word in LIVE_SCIENCE_WORDS):
        kinds.discard("weather")
    # سؤال الطقس لازم يقول مكان أو وقت، وإلا ممكن يكون أي كلام فيه "مطر"
    if "weather" in kinds and not (
            any(name in text for name in CITY_COORDS)
            or any(name in text for name in EN_CITY_KEYS)
            or any(word in text for word in LIVE_WHEN_WORDS)):
        kinds.discard("weather")
    if not kinds:
        return set()
    if "population" in kinds and not any(name in text for name in POP_COUNTRIES):
        kinds.discard("population")
    if "weather" in kinds or "sports" in kinds or "table" in kinds or "cup" in kinds \
            or "population" in kinds or any(word in text for word in LIVE_PRICE_CUES):
        return kinds
    return set()


# ===== نتائج الماتشات وترتيب الدوري =====
# البحث بيرجّع جدول مباريات مش نتايج، فالمصدر ده بيرجّع آخر ماتش بالنتيجة وترتيب
# الفرق بالنقط. المفتاح "123" هو مفتاح التجربة المجاني بتاع الموقع.
SPORTSDB = "https://www.thesportsdb.com/api/v1/json/123/"
# الدوريات اللي بنعرض ترتيبها. الطالب بيسأل عن الكورة الأوروبية كتير، والمصدر
# واحد فمفيش سبب يبقى الدوري المصري هو الوحيد.
SPORTS_LEAGUES = (
    {"id": "4829", "name": "الدوري المصري الممتاز", "short": "الدوري المصري",
     "source": "Egyptian Premier League",
     "keys": ("الدوري المصري", "الدوري الممتاز", "المصري")},
    {"id": "4328", "name": "الدوري الإنجليزي الممتاز", "short": "الدوري الإنجليزي",
     "source": "English Premier League",
     "keys": ("الإنجليزي", "الانجليزي", "البريميرليج", "بريميرليج", "البريمير ليج",
              "بريمير ليج", "إنجلترا", "انجلترا", "premier league")},
    {"id": "4335", "name": "الدوري الإسباني", "short": "الدوري الإسباني",
     "source": "Spanish La Liga",
     "keys": ("الإسباني", "الاسباني", "الليجا", "لاليجا", "إسبانيا", "اسبانيا",
              "la liga")},
    {"id": "4332", "name": "الدوري الإيطالي", "short": "الدوري الإيطالي",
     "source": "Italian Serie A",
     "keys": ("الإيطالي", "الايطالي", "الكالتشيو", "كالتشيو", "سيري آ", "إيطاليا",
              "ايطاليا", "serie a")},
    {"id": "4331", "name": "الدوري الألماني", "short": "الدوري الألماني",
     "source": "German Bundesliga",
     "keys": ("الألماني", "الالماني", "البوندسليجا", "بوندسليجا", "ألمانيا", "المانيا",
              "bundesliga")},
    {"id": "4334", "name": "الدوري الفرنسي", "short": "الدوري الفرنسي",
     "source": "French Ligue 1",
     "keys": ("الفرنسي", "الفرنساوى", "الليج 1", "ليج 1", "فرنسا", "ligue 1")},
)
# دوري أبطال أوروبا: المصدر مفيهوش جدول للبطولة، فبنعرض آخر النتايج بس. لو
# الطالب سأل عن الترتيب منجاوبش من عندنا.
EUROPE_CUP = {
    "id": "4480", "name": "دوري أبطال أوروبا", "short": "دوري أبطال أوروبا",
    "source": "UEFA Champions League",
    "keys": ("دوري أبطال أوروبا", "دوري ابطال اوروبا", "دوري الأبطال", "دوري الابطال",
             "أبطال أوروبا", "ابطال اوروبا", "الشامبيونز ليج", "الشامبيونز",
             "champions league"),
}


def is_europe_cup(question):
    text = (question or "").lower()
    return any(key in text for key in EUROPE_CUP["keys"])


def pick_league(question):
    """الدوري اللي السؤال بيتكلم عنه، والمصري هو الافتراضي."""
    text = (question or "").lower()
    for league in SPORTS_LEAGUES:
        if any(key in text for key in league["keys"]):
            return league
    return SPORTS_LEAGUES[0]


def league_ar(source_name):
    """اسم الدوري بالعربي زي ما المصدر بيسميه، وإلا زي ما جا."""
    name = (source_name or "").strip()
    for league in SPORTS_LEAGUES + (EUROPE_CUP,):
        if league["source"] == name:
            return league["short"]
    return name
SPORTS_TEAMS = {
    "الأهلي": "138995", "الاهلي": "138995", "أهلي": "138995",
    "الزمالك": "138997", "زمالك": "138997",
    "بيراميدز": "139838",
}


def season_name(today=None):
    """اسم الموسم في الدوري المصري بيتغير في يوليو."""
    today = today or datetime.now(CAIRO).date()
    start = today.year if today.month >= 7 else today.year - 1
    return f"{start}-{start + 1}"


TEAM_AR = {
    "Al Ahly": "الأهلي", "Zamalek": "الزمالك", "Pyramids": "بيراميدز",
    "Al Masry": "المصري", "Ceramica Cleopatra": "سيراميكا كليوباترا",
    "Al Ittihad Alexandria": "الاتحاد السكندري", "Asyut Petroleum": "بترول أسيوط",
    "Ismaily": "الإسماعيلي", "ENPPI": "إنبي", "El Gouna": "الجونة",
    "Smouha": "سموحة", "National Bank of Egypt": "البنك الأهلي",
    "Pharco": "فاركو", "Zed": "زد", "Modern Sport": "مودرن سبورت",
    # أندية الدوريات الأوروبية الكبيرة، عشان الترتيب يتقري بالعربي
    "Arsenal": "أرسنال", "Manchester City": "مانشستر سيتي",
    "Manchester United": "مانشستر يونايتد", "Liverpool": "ليفربول",
    "Chelsea": "تشيلسي", "Tottenham Hotspur": "توتنهام", "Tottenham": "توتنهام",
    "Newcastle United": "نيوكاسل", "Newcastle": "نيوكاسل",
    "Aston Villa": "أستون فيلا", "Brighton and Hove Albion": "برايتون",
    "Brighton": "برايتون", "West Ham United": "وست هام", "West Ham": "وست هام",
    "Crystal Palace": "كريستال بالاس", "Nottingham Forest": "نوتنغهام فورست",
    "Everton": "إيفرتون", "Fulham": "فولهام", "Brentford": "برينتفورد",
    "Bournemouth": "بورنموث", "Wolverhampton Wanderers": "ولفرهامبتون",
    "Wolves": "ولفرهامبتون", "Leeds United": "ليدز", "Sunderland": "سندرلاند",
    "Burnley": "بيرنلي", "Real Madrid": "ريال مدريد", "Barcelona": "برشلونة",
    "Atletico Madrid": "أتلتيكو مدريد", "Atlético Madrid": "أتلتيكو مدريد",
    "Athletic Club": "أتلتيك بلباو", "Villarreal": "فياريال", "Real Betis": "ريال بيتيس",
    "Real Sociedad": "ريال سوسيداد", "Sevilla": "إشبيلية", "Valencia": "فالنسيا",
    "Girona": "خيرونا", "Celta Vigo": "سيلتا فيغو", "Mallorca": "مايوركا",
    "Osasuna": "أوساسونا", "Getafe": "خيتافي", "Rayo Vallecano": "رايو فاييكانو",
    "Espanyol": "إسبانيول", "Juventus": "يوفنتوس", "Inter Milan": "إنتر ميلان",
    "Inter": "إنتر ميلان", "AC Milan": "ميلان", "Milan": "ميلان", "Napoli": "نابولي",
    "Roma": "روما", "Lazio": "لاتسيو", "Atalanta": "أتالانتا", "Fiorentina": "فيورنتينا",
    "Bologna": "بولونيا", "Torino": "تورينو", "Udinese": "أودينيزي", "Genoa": "جنوى",
    "Como": "كومو", "Cagliari": "كالياري", "Sassuolo": "ساسولو", "Lecce": "ليتشي",
    "Hellas Verona": "فيرونا", "Verona": "فيرونا", "Parma": "بارما",
    "Cremonese": "كريمونيزي", "Pisa": "بيزا", "Bayern Munich": "بايرن ميونخ",
    "Borussia Dortmund": "بوروسيا دورتموند", "Bayer Leverkusen": "باير ليفركوزن",
    "RB Leipzig": "لايبزيغ", "Eintracht Frankfurt": "أينتراخت فرانكفورت",
    "VfB Stuttgart": "شتوتغارت", "Stuttgart": "شتوتغارت", "SC Freiburg": "فرايبورغ",
    "Freiburg": "فرايبورغ", "VfL Wolfsburg": "فولفسبورغ", "Wolfsburg": "فولفسبورغ",
    "Union Berlin": "يونيون برلين", "Werder Bremen": "فيردر بريمن", "Mainz 05": "ماينز",
    "Mainz": "ماينز", "Hoffenheim": "هوفنهايم", "Augsburg": "أوغسبورغ",
    "Borussia Mönchengladbach": "مونشنغلادباخ", "Hamburger SV": "هامبورغ",
    "Hamburg": "هامبورغ", "FC Cologne": "كولن", "Cologne": "كولن", "Koln": "كولن",
    "St. Pauli": "سانت باولي", "Heidenheim": "هايدنهايم",
    "Paris Saint-Germain": "باريس سان جيرمان", "Marseille": "مارسيليا",
    "Monaco": "موناكو", "Lille": "ليل", "Lyon": "ليون", "Nice": "نيس", "Lens": "لانس",
    "Rennes": "رين", "Strasbourg": "ستراسبورغ", "Nantes": "نانت", "Toulouse": "تولوز",
    "Brest": "بريست", "Auxerre": "أوكسير", "Angers": "أنجيه", "Le Havre": "لوهافر",
    "Metz": "ميتز", "Lorient": "لوريان", "Paris FC": "باريس إف سي",
}


def team_ar(name):
    """اسم الفريق بالعربي لو معروف، وإلا زي ما جا من المصدر."""
    name = (name or "").strip()
    return TEAM_AR.get(name, name)


def date_ar(value):
    """2026-12-14 -> 14 ديسمبر."""
    try:
        found = datetime.strptime((value or "")[:10], "%Y-%m-%d").date()
    except ValueError:
        return (value or "")[:10]
    return f"{found.day} {MONTHS[found.month - 1]}"


# عدد السكان من ويكيداتا: رقم منظّم ومعاه سنته، والمصدر مش بيتأثر بالصفحات اللي
# بتفتح واللي لأ. (البنك الدولي كان بيقع وقت التجربة، فاتشال.)
POPULATION_URL = ("https://www.wikidata.org/w/api.php?action=wbgetclaims"
                  "&entity={qid}&property=P1082&format=json")
POP_COUNTRIES = {
    "مصر": ("Q79", "مصر"), "السعودية": ("Q851", "السعودية"),
    "الإمارات": ("Q878", "الإمارات"), "الامارات": ("Q878", "الإمارات"),
    "أمريكا": ("Q30", "أمريكا"), "امريكا": ("Q30", "أمريكا"),
    "المغرب": ("Q1028", "المغرب"), "الجزائر": ("Q262", "الجزائر"),
    "تونس": ("Q948", "تونس"), "الأردن": ("Q810", "الأردن"),
    "الكويت": ("Q817", "الكويت"), "قطر": ("Q846", "قطر"),
    "تركيا": ("Q43", "تركيا"), "فرنسا": ("Q142", "فرنسا"),
    "ألمانيا": ("Q183", "ألمانيا"), "بريطانيا": ("Q145", "بريطانيا"),
    "الهند": ("Q668", "الهند"), "الصين": ("Q148", "الصين"),
    "السودان": ("Q1049", "السودان"), "العراق": ("Q796", "العراق"),
}


def population_quote(question):
    """عدد السكان من ويكيداتا، بآخر قيمة متسجلة ومعاها سنتها."""
    text = question or ""
    found = None
    for name, (qid, label) in POP_COUNTRIES.items():
        if name in text:
            found = (qid, label)
            break
    if not found:
        return None
    qid, label = found
    # ويكيداتا عايزة تعريف واضح بالمستخدم، ولو الحد في الدقيقة اتملى بنسيب السؤال
    # للمسار العادي بدل ما نعلّقه.
    data = http_json(POPULATION_URL.format(qid=qid), user_agent=WIKI_UA)
    claims = ((data or {}).get("claims") or {}).get("P1082") or []
    best = None
    for claim in claims:
        amount = (((claim.get("mainsnak") or {}).get("datavalue") or {})
                  .get("value") or {}).get("amount")
        stamp = (((claim.get("qualifiers") or {}).get("P585") or [{}])[0]
                 .get("datavalue") or {}).get("value", {}).get("time", "")
        if not amount:
            continue
        year = stamp[1:5] if stamp.startswith("+") else ""
        value = abs(float(amount))
        if best is None or (year, value) > (best["year"], best["value"]):
            best = {"value": value, "year": year}
    if not best or not best["year"]:
        return None
    return {"label": label, "value": best["value"], "year": best["year"]}


def sports_quote(question):
    """آخر ماتش لفريق معروف، بالنتيجة والتاريخ."""
    text = question or ""
    team = next((name for name in SPORTS_TEAMS if name in text), None)
    if not team:
        return None
    data = http_json(SPORTSDB + "eventslast.php?id=" + SPORTS_TEAMS[team])
    events = (data or {}).get("results") or []
    if not events:
        return None
    return {"team": team, "event": events[0]}


def league_table(question):
    """أول ٥ فرق في جدول الدوري اللي السؤال عنه."""
    if is_europe_cup(question):
        return None
    league = pick_league(question)
    data = http_json(SPORTSDB + "lookuptable.php?l=" + league["id"] + "&s=" + season_name())
    rows = (data or {}).get("table") or []
    if not rows:
        return None
    return {"league": league, "rows": rows[:5]}


def cup_results(question):
    """آخر نتايج دوري أبطال أوروبا، لأن مفيش جدول للبطولة في المصدر."""
    if not is_europe_cup(question):
        return None
    data = http_json(SPORTSDB + "eventspastleague.php?id=" + EUROPE_CUP["id"])
    events = (data or {}).get("events") or []
    played = [event for event in events
              if event.get("intHomeScore") is not None and event.get("intAwayScore") is not None]
    if not played:
        return None
    played.sort(key=lambda event: event.get("dateEvent") or "", reverse=True)
    return played[:4]


def wants_tomorrow(question):
    """السؤال عن بكرة؟ ساعتها بنجيب توقعات بكرة مش قراية النهارده."""
    text = question or ""
    return any(word in text for word in ("بكرة", "بكره", "غدا", "غدًا", "tomorrow"))


# أسماء المدن بالإنجليزي بالعكس: عشان سؤال إنجليزي يقول "Alexandria" متتجاوبش
# له القاهرة من غير ما حد ياخد باله.
EN_CITY_KEYS = {english.lower(): arabic for arabic, english in EN_CITY.items()}


def pick_city(question):
    """بيختار المدينة من السؤال، والقاهرة لو مفيش مدينة معروفة."""
    text = question or ""
    for name in sorted(CITY_COORDS, key=len, reverse=True):
        if name in text:
            return name, CITY_COORDS[name]
    lowered = text.lower()
    for english in sorted(EN_CITY_KEYS, key=len, reverse=True):
        if english in lowered:
            arabic = EN_CITY_KEYS[english]
            return arabic, CITY_COORDS[arabic]
    return "القاهرة", CITY_COORDS["القاهرة"]


def gold_quote():
    data = http_json(GOLD_API + "XAU")
    if not data or not data.get("price"):
        return None
    return {"usd_oz": float(data["price"]), "updated": str(data.get("updatedAt") or "")}


def egypt_gold_quote():
    """أسعار الذهب في السوق المصري بالجنيه للجرام، زي ما المصدر بينشرها جاهزة."""
    try:
        status, raw, charset = http_get(EGYPT_GOLD_URL, timeout=LIVE_API_TIMEOUT)
        if status != 200 or not raw:
            return None
        page = unescape(raw.decode(charset or "utf-8", "replace"))
    except Exception as error:
        log_error("egypt_gold_failed", error)
        return None
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", page))

    def pair(label):
        found = re.search(label + r"\s*([\d,]+)\s*جنيه\s*([\d,]+)\s*جنيه", text)
        if not found:
            return None
        return (int(found.group(1).replace(",", "")), int(found.group(2).replace(",", "")))

    quote = {
        "k24": pair("عيار 24"),
        "k21": pair("عيار 21"),
        "k18": pair("عيار 18"),
        "pound": pair("الجنيه الذهب"),
    }
    if not quote["k21"] and not quote["k24"]:
        return None
    stamp = re.search(r"تم تحديث أسعار الذهب في مصر،\s*([^()\n]{5,60})", text)
    quote["stamp"] = stamp.group(1).strip(" .") if stamp else ""
    return quote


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
    tomorrow = wants_tomorrow(question)
    url = (f"{WEATHER_API}?latitude={lat}&longitude={lon}"
           "&current=temperature_2m,weather_code,wind_speed_10m"
           "&daily=temperature_2m_max,temperature_2m_min"
           f"&timezone=Africa%2FCairo&forecast_days={2 if tomorrow else 1}")
    data = http_json(url)
    if not data or not data.get("current"):
        return None
    return {"city": city, "current": data["current"], "daily": data.get("daily") or {},
            "tomorrow": tomorrow}


# ===== النسخة الإنجليزية من إجابات الأرقام =====
def en_or(mapping, value):
    """اسم جاي من المصدر بالعربي: بنترجمه لو معروف، وإلا بنسيبه زي ما جا."""
    return mapping.get((value or "").strip(), value)


def en_time(when, include_year=False):
    """نفس وقت format_reply_time بالإنجليزي: December 23, 9:45 PM."""
    day = f"{EN_MONTHS[when.month - 1]} {when.day}"
    if include_year:
        day += f", {when.year}"
    hour = when.hour % 12 or 12
    period = "AM" if when.hour < 12 else "PM"
    return f"{day}, {hour}:{when.minute:02d} {period}"


def en_date(value):
    """2026-12-14 -> December 14, 2026."""
    try:
        found = datetime.strptime((value or "")[:10], "%Y-%m-%d").date()
    except ValueError:
        return (value or "")[:10]
    return f"{EN_MONTHS[found.month - 1]} {found.day}, {found.year}"


def en_stamp(stamp):
    """تاريخ جاي من المصدر المصري بالعربي: بنترجم الشهور والأرقام والكلمتين حواليهم."""
    out = str(stamp or "")
    for arabic, english in zip(MONTHS, EN_MONTHS):
        out = out.replace(arabic, english)
    for arabic, english in EN_WEEKDAYS.items():
        out = out.replace(arabic, english)
    out = out.translate(AR_DIGITS)
    for arabic, english in (("ساعات", " hours ago"), ("ساعة", " hour ago"),
                            ("دقائق", " minutes ago"), ("دقيقة", " minute ago"),
                            ("صباحًا", " AM"), ("مساءً", " PM"), ("منذ", "")):
        out = out.replace(arabic, english)
    return re.sub(r"\s+", " ", out.replace("،", ",")).strip()


def live_numbers_answer(question):
    """إجابة فورية من مصادر بيانات مباشرة، أو None لو السؤال مش من النوع ده."""
    kinds = live_kinds(question)
    if not kinds:
        return None
    en = is_latin_text(question)

    def t(ar, english):
        """سطر بلغتين: نفس الرقم ونفس المصدر، والكلام اللي حواليهم بس بيتغيّر."""
        return english if en else ar

    if kinds == {"time"}:
        now = datetime.now(CAIRO)
        if en:
            return (f"The time now is {en_time(now, include_year=True)} Cairo time.", ())
        return (f"الساعة دلوقتي {format_reply_time(now, include_year=True)} بتوقيت القاهرة.",
                ())
    data = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = {}
        wants_silver = any(word in question.lower() for word in ("فضة", "فضه", "silver"))
        if "gold" in kinds:
            jobs["gold"] = pool.submit(gold_quote)
            jobs["egypt"] = pool.submit(egypt_gold_quote)
            if wants_silver:
                jobs["silver"] = pool.submit(silver_quote)
        if "fx" in kinds or "gold" in kinds:
            jobs["fx"] = pool.submit(fx_rates)
        if "crypto" in kinds:
            jobs["crypto"] = pool.submit(crypto_quote)
        if "weather" in kinds:
            jobs["weather"] = pool.submit(weather_quote, question)
        if "sports" in kinds:
            jobs["sports"] = pool.submit(sports_quote, question)
        if "table" in kinds:
            jobs["table"] = pool.submit(league_table, question)
        if "cup" in kinds:
            jobs["cup"] = pool.submit(cup_results, question)
        if "population" in kinds:
            jobs["population"] = pool.submit(population_quote, question)
        for name, job in jobs.items():
            try:
                data[name] = job.result()
            except Exception as error:
                log_error("live_source_failed", error)
                data[name] = None
    lines, sources = [], []
    gold, fx = data.get("gold"), data.get("fx") or {}
    egp = fx.get("EGP")
    egypt = data.get("egypt") or {}
    if "gold" in kinds:
        if egypt.get("k21") or egypt.get("k24"):
            bits = []
            if egypt.get("k21"):
                bits.append(t(f"عيار 21 بـ {fmt_num(egypt['k21'][0])} جنيه للبيع "
                              f"و{fmt_num(egypt['k21'][1])} للشراء",
                              f"21K at {fmt_num(egypt['k21'][0])} EGP to sell, "
                              f"{fmt_num(egypt['k21'][1])} to buy"))
            if egypt.get("k24"):
                bits.append(t(f"عيار 24 بـ {fmt_num(egypt['k24'][0])} جنيه",
                              f"24K at {fmt_num(egypt['k24'][0])} EGP"))
            if egypt.get("k18"):
                bits.append(t(f"عيار 18 بـ {fmt_num(egypt['k18'][0])} جنيه",
                              f"18K at {fmt_num(egypt['k18'][0])} EGP"))
            if egypt.get("pound"):
                bits.append(t(f"الجنيه الذهب بـ {fmt_num(egypt['pound'][0])} جنيه",
                              f"the gold pound at {fmt_num(egypt['pound'][0])} EGP"))
            lines.append(t("• في السوق المصري: " + "، و".join(bits) + ".",
                           "• In the Egyptian market: " + ", and ".join(bits) + "."))
            if egypt.get("stamp"):
                lines.append(t(f"• آخر تحديث من المصدر: {egypt['stamp']}.",
                               f"• Last update from the source: {en_stamp(egypt['stamp'])}."))
            if gold:
                lines.append(t(f"• الأونصة عالميًا {fmt_num(gold['usd_oz'], 2)} دولار "
                               "(للسياق بس، مش أساس سعر الجرام في مصر).",
                               f"• The ounce globally is {fmt_num(gold['usd_oz'], 2)} dollars "
                               "(for context only, not the basis for the gram price in Egypt)."))
            sources.append(t(("أسعار الذهب في السوق المصري (Gold Price Today)", EGYPT_GOLD_URL),
                             ("Egypt gold prices (Gold Price Today)", EGYPT_GOLD_URL)))
        elif gold:
            # من غير مصدر مصري: بنقول سعر الأونصة كسياق وبس، ومش بنحسب الجنيه
            lines.append(t(f"• الذهب عالميًا: الأونصة {fmt_num(gold['usd_oz'], 2)} دولار.",
                           f"• Gold globally: the ounce is {fmt_num(gold['usd_oz'], 2)} dollars."))
            lines.append(t("• معرفتش أجيب سعر الجرام في السوق المصري دلوقتي، "
                           "ومش هحسبه من الأونصة عشان مطلعش برقم غلط.",
                           "• I could not get the gram price in the Egyptian market right now, "
                           "and I will not work it out from the ounce so I do not give you a "
                           "wrong number."))
            sources.append(t(("سعر الذهب والفضة العالمي (Gold API)", "https://gold-api.com"),
                             ("Global gold and silver (Gold API)", "https://gold-api.com")))
    silver = data.get("silver")
    if silver:
        lines.append(t(f"• الفضة عالميًا: الأونصة {fmt_num(silver, 2)} دولار.",
                       f"• Silver globally: the ounce is {fmt_num(silver, 2)} dollars."))
    if fx and "fx" in kinds:
        if egp:
            lines.append(t(f"• الدولار: {fmt_num(egp, 2)} جنيه (سعر مرجعي، البنوك بتفرق حاجات بسيطة).",
                           f"• The dollar: {fmt_num(egp, 2)} EGP (a reference rate, banks differ "
                           "a little)."))
            # لو الطالب سمّى البلد ("الريال السعودي") نعرض العملة دي بس، ولو قال
            # "ريال" بس نعرض كل الريالات بدل ما نخمّن واحدة.
            if en:
                words = question.lower()
                wanted = [code for code in CURRENCIES if code in fx
                          and any(word in words for word in EN_CURRENCY_WORDS.get(code, ()))]
            else:
                wanted = [code for code in CURRENCIES
                          if code in fx and CURRENCY_LABELS[code] in question]
                if not wanted:
                    wanted = [code for code in CURRENCIES
                              if code in fx and CURRENCY_LABELS[code].split()[0] in question]
            for code in wanted:
                lines.append(t(f"• {CURRENCY_LABELS[code]}: {fmt_num(egp / fx[code], 2)} جنيه.",
                               f"• {en_or(EN_CURRENCY, CURRENCY_LABELS[code])}: "
                               f"{fmt_num(egp / fx[code], 2)} EGP."))
            sources.append(t(("أسعار العملات (ExchangeRate-API)", "https://www.exchangerate-api.com"),
                             ("Exchange rates (ExchangeRate-API)", "https://www.exchangerate-api.com")))
    crypto = data.get("crypto") or {}
    if crypto.get("bitcoin") or crypto.get("ethereum"):
        text = question.lower()
        generic = any(word in text for word in ("عملة رقمية", "عملات رقمية", "crypto", "كوين"))
        if crypto.get("bitcoin") and (generic or "بيتكوين" in text or "بتكوين" in text
                                      or "btc" in text or "bitcoin" in text):
            lines.append(t(f"• البيتكوين: {fmt_num(crypto['bitcoin']['usd'])} دولار.",
                           f"• Bitcoin: {fmt_num(crypto['bitcoin']['usd'])} dollars."))
        if crypto.get("ethereum") and (generic or "ايثيريوم" in text or "إيثيريوم" in text
                                       or "eth" in text or "ethereum" in text):
            lines.append(t(f"• الإيثيريوم: {fmt_num(crypto['ethereum']['usd'], 2)} دولار.",
                           f"• Ethereum: {fmt_num(crypto['ethereum']['usd'], 2)} dollars."))
        sources.append(t(("أسعار العملات الرقمية (CoinGecko)", "https://www.coingecko.com"),
                         ("Crypto prices (CoinGecko)", "https://www.coingecko.com")))
    population = data.get("population")
    if population:
        millions = population["value"] / 1_000_000
        lines.append(t(f"• عدد سكان {population['label']}: حوالي {fmt_num(millions, 1)} مليون نسمة "
                       f"(تقدير {population['year']}).",
                       f"• Population of {en_or(EN_COUNTRY, population['label'])}: about "
                       f"{fmt_num(millions, 1)} million people ({population['year']} estimate)."))
        sources.append(t(("عدد السكان (ويكيداتا)", "https://www.wikidata.org"),
                         ("Population (Wikidata)", "https://www.wikidata.org")))
    sports = data.get("sports")
    if sports:
        event = sports["event"]
        home = event.get("strHomeTeam") if en else team_ar(event.get("strHomeTeam"))
        away = event.get("strAwayTeam") if en else team_ar(event.get("strAwayTeam"))
        home_score = event.get("intHomeScore")
        away_score = event.get("intAwayScore")
        played = (event.get("dateEvent") or "")[:10]
        league = event.get("strLeague") or ""
        if home_score is not None and away_score is not None:
            if en:
                line = (f"• Last match for {en_or(EN_TEAM, sports['team'])}: "
                        f"{home} {home_score} - {away_score} {away}")
                if league:
                    line += " — " + league
                if played:
                    line += f", on {en_date(played)}"
            else:
                line = f"• آخر ماتش {sports['team']}: {home} {home_score} - {away_score} {away}"
                if league:
                    line += " — " + league_ar(league)
                if played:
                    line += f"، يوم {date_ar(played)}"
            lines.append(line + ".")
        sources.append(t(("نتائج الماتشات (TheSportsDB)", "https://www.thesportsdb.com"),
                         ("Match results (TheSportsDB)", "https://www.thesportsdb.com")))
    table = data.get("table")
    if table:
        rows = [t(f"{row.get('intRank')}. {team_ar(row.get('strTeam'))} — {row.get('intPoints')} نقطة",
                  f"{row.get('intRank')}. {row.get('strTeam')} — {row.get('intPoints')} pts")
                for row in table["rows"]]
        name = table["league"]["short"]
        en_name = table["league"].get("source") or name
        lines.append(t(f"• ترتيب {name} (أول ٥):\n" + "\n".join(rows),
                       f"• {en_name} table (top 5):\n" + "\n".join(rows)))
        sources.append((t(f"ترتيب {name} (TheSportsDB)",
                          f"{en_name} table (TheSportsDB)"), "https://www.thesportsdb.com"))
    cup = data.get("cup")
    if cup:
        rows = []
        for event in cup:
            home = event.get("strHomeTeam") if en else team_ar(event.get("strHomeTeam"))
            away = event.get("strAwayTeam") if en else team_ar(event.get("strAwayTeam"))
            played = (event.get("dateEvent") or "")[:10]
            line = f"• {home} {event.get('intHomeScore')} - {event.get('intAwayScore')} {away}"
            if played:
                line += f", on {en_date(played)}" if en else f"، يوم {date_ar(played)}"
            rows.append(line)
        lines.append(t("• آخر نتايج دوري أبطال أوروبا:\n" + "\n".join(rows),
                       "• Latest Champions League results:\n" + "\n".join(rows)))
        sources.append(t(("نتايج دوري أبطال أوروبا (TheSportsDB)", "https://www.thesportsdb.com"),
                         ("Champions League results (TheSportsDB)", "https://www.thesportsdb.com")))
    weather = data.get("weather")
    if weather:
        current, daily = weather["current"], weather["daily"]
        tomorrow = bool(weather.get("tomorrow"))
        if not tomorrow:
            temp = current.get("temperature_2m")
            code = int(current.get("weather_code") or 0)
            if en:
                desc = EN_WEATHER.get(code, "")
                line = (f"• Weather in {en_or(EN_CITY, weather['city'])} right now: "
                        f"{fmt_num(temp, 1)}°C")
                lines.append(line + (f", {desc}." if desc else "."))
            else:
                desc = WEATHER_TEXT.get(code, "")
                line = f"• الطقس في {weather['city']} دلوقتي: {fmt_num(temp, 1)}°"
                lines.append(line + (f"، {desc}." if desc else "."))
        index = 1 if tomorrow else 0
        highs = daily.get("temperature_2m_max") or []
        lows = daily.get("temperature_2m_min") or []
        if index < len(highs) and index < len(lows):
            when = ("Tomorrow" if tomorrow else "Today") if en else ("بكرة" if tomorrow else "النهاردة")
            lines.append(t(f"• {when}: من {fmt_num(lows[index])}° لـ {fmt_num(highs[index])}°.",
                           f"• {when}: from {fmt_num(lows[index])}°C to {fmt_num(highs[index])}°C."))
        sources.append(t(("حالة الجو (Open-Meteo)", "https://open-meteo.com"),
                         ("Weather (Open-Meteo)", "https://open-meteo.com")))
    if not lines:
        return None
    stamp = en_time(datetime.now(CAIRO)) if en else format_reply_time(datetime.now(CAIRO))
    head = t(f"دي الأرقام دلوقتي (آخر تحديث {stamp} بتوقيت القاهرة):\n\n",
             f"Here are the numbers right now (last updated {stamp} Cairo time):\n\n")
    tail = t("\n\nلو عايز تفاصيل أكتر عن أي رقم، قول لي وأنا أكمّل معاك.",
             "\n\nIf you want more detail on any of these, tell me and I'll go on.")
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
    """إعدادات النداء العادي: شخصية إيما وتعليمات التصفح، من غير أي أدوات."""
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
                yield from fallback_stream(error, contents, config)
                return
            # بنجرّب تاني بس لو مفيش كلام ظهر للمستخدم
            if (showed or not delays
                    or not (is_quota_error(error) or is_transient_error(error))):
                log_model_error("model_failed", error)
                if not showed and is_quota_error(error) and fallback:
                    # الحد فضل متملي بعد المحاولات: نفس الحل، نجاوب من Groq
                    yield from fallback_stream(error, contents, config)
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

# رقم النسخة اللي الصفحة اتحملت عليه. بيتغيّر مع كل نشر، عشان نعرف إن الصفحة
# اللي في المتصفح قديمة والجلسة اللي اتبنت عليها مش موجودة على السيرفر.
BUILD_ID = "2026-12-19-1"
# كلمات بتقول إن الرسالة كانت عن ملف — بنستخدمها عشان نلاحظ الرفع اللي فشل
FILE_WORDS = ("ملف", "مرفق", "pdf", "ارفعلك", "هرفع", "رفعتلك", "بعتلك ملف")
# كلمات بتظهر في أسئلة عادية (زي "أبسط صورة" في الرياضة) ومش دليل على ملف

STALE_PAGE_NOTE = ("الصفحة اللي في متصفحك قديمة من آخر تحديث، ورفع الملفات ممكن يفشل عليها. "
                   "اضغط تحديث الصفحة وجرّب ترفع الملف تاني.")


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
CACHE_VERSION = 6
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
        print(f"[emma:cache_hit] q={question[:60]}", file=sys.stderr, flush=True)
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


# تصحيح ضيق لخطأين ظهروا في الاختبار الحي؛ باقي نص الرد يفضل زي ما هو.
HEAVY_OPENING = "ربنا يكيله العقل ويصلحه لك"
SIMPLE_OPENING = "ده موقف صعب وطبيعي تحس بالتعب فيه."
MISSPELLED_MOLECULE = "جزيذ"
CORRECT_MOLECULE = "جزيء"


def polish_model_stream(chunks):
    """يصلّح البداية والكلمة المحددة حتى لو وصلت على أجزاء منفصلة."""
    pending = ""
    at_start = True
    for chunk in chunks:
        pending += chunk
        if at_start:
            body = pending.lstrip()
            if (len(pending) <= len(HEAVY_OPENING) + 8
                    and HEAVY_OPENING.startswith(body)):
                continue
            if body.startswith(HEAVY_OPENING):
                rest = body[len(HEAVY_OPENING):]
                if not rest or rest[0].isspace() or rest[0] in ".!؟،":
                    space = pending[:len(pending) - len(body)]
                    pending = space + SIMPLE_OPENING + rest.lstrip(".!؟،")
            at_start = False
        # ما نمسكش غير آخر حروف ممكن تكون أول الكلمة الغلط.
        tail = max((n for n in range(1, len(MISSPELLED_MOLECULE))
                    if pending.endswith(MISSPELLED_MOLECULE[:n])), default=0)
        ready, pending = (pending[:-tail], pending[-tail:]) if tail else (pending, "")
        if ready:
            yield ready.replace(MISSPELLED_MOLECULE, CORRECT_MOLECULE)
    if pending:
        if at_start and pending.strip() == HEAVY_OPENING:
            yield pending.replace(HEAVY_OPENING, SIMPLE_OPENING, 1)
        else:
            yield pending.replace(MISSPELLED_MOLECULE, CORRECT_MOLECULE)


def near_score(asked, key):
    """قد إيه كلمات السؤال المسموع قريبة من كلمات سؤال في البنك (كلمة بكلمة)."""
    if abs(len(asked) - len(key)) > 1 or len(asked) < 2:
        return 0.0
    used = set()
    matched = 0
    for word in asked:
        for index, other in enumerate(key):
            if index in used:
                continue
            if word == other or difflib.SequenceMatcher(None, word, other).ratio() >= 0.8:
                used.add(index)
                matched += 1
                break
    return matched / float(max(len(asked), len(key)))


def bank_match_near(question, cutoff=0.8):
    """مطابقة متسامحة مع البنك: سؤال صوتي اتسمع غلط شوية يوصل لنفس الإجابة.

    بتحصل بعد النسخ، قبل ما السؤال يروح للموديل: لو النص قريب من سؤال موجود
    في البنك بناخد السؤال الأصلي بدله، فالغلطة الصغيرة في السماع متتحولش
    لإجابة غريبة ولا تكلّف نداء للموديل.

    الشرط إن عدد الكلمات يبقى قريب، وإن كل كلمة في اللي اتسمع تلاقي كلمة
    مطابقة أو قريبة (حرف واحد فرق) - عشان سؤال طويل ميتسحبش لإجابة قصيرة
    ملهاش علاقة.
    """
    words = [word for word in normalize_ar(question) if len(word) >= 2]
    if not words or len(words) > 9:
        return None
    best, best_score = None, 0.0
    for entry in load_answer_bank(bank_stamp()):
        for key in entry["keys"]:
            score = near_score(words, key)
            if score > best_score:
                best, best_score = entry, score
    if best is not None and best_score >= cutoff:
        return with_variant(best)
    return None


def is_latin_text(text):
    """هل النص ده أغلب حروفه لاتينية؟ (سؤال أو رد بالإنجليزي)."""
    letters = [char for char in (text or "") if char.isalpha()]
    if not letters:
        return False
    latin = sum(1 for char in letters if char.isascii())
    return latin * 10 >= len(letters) * 6


def language_note(question):
    """لو السؤال مكتوب بحروف لاتينية، بنطلب من الموديل بالإنجليزي يرد بالإنجليزي.

    التعليمة بتتحط جنب السؤال نفسه وقت النداء، مش جوّه الشخصية العربية، عشان
    متتصادمش معاها. العربي بيفضل زي ما هو، والمخلوط بيتبع الأغلب.
    """
    if not is_latin_text(question):
        return ""
    return ("IMPORTANT: the user wrote in English, so the whole reply must be "
            "in English, from the first sentence to the last. Do not switch to "
            "Arabic in the middle, and do not answer in Arabic at all. Keep the "
            "facts, steps and numbers exactly as they would be in Arabic, and "
            "keep the same warm, simple style.")


def ask_emma(question, history, result, attachments=()):
    """بيبعت رد إيما للصفحة حتة حتة أول بأول، وبيسيب باقي التفاصيل في result.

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
    note = language_note(question)
    parts.append(types.Part.from_text(text=(note + "\n\n" + question) if note else question))
    contents.append(types.Content(role="user", parts=parts))

    def start_stream():
        if attachments:
            return answer_from_files(client, contents)
        return polish_model_stream(browse_answer(client, contents, question, result))

    pieces = []
    cut_off = False
    try:
        for piece in start_stream():
            pieces.append(piece)
            yield piece
    except Exception as error:
        # بنسجّل العطل الحقيقي في اللوج، والصفحة بتشوف الرسالة الهادية بس
        log_error("answer_failed", error)
        # لو الكلام بدأ يظهر على الشاشة بنسيب اللي ظهر بدل ما نلخبطه برسالة عطل
        if not pieces:
            text = fallback_answer(client, contents, question, error, result)
            if not attachments:
                text = "".join(polish_model_stream((text,)))
            pieces.append(text)
            yield text
        else:
            cut_off = True

    if not cut_off and reply_guard.looks_truncated("".join(pieces)):
        cut_off = True

    if cut_off:
        retry = []
        try:
            for piece in start_stream():
                retry.append(piece)
        except Exception as error:
            log_error("answer_retry_failed", error)
        text = "".join(retry).strip()
        if text and not reply_guard.looks_truncated(text):
            pieces = [text]
            yield reply_guard.STREAM_RESET
            yield text
        else:
            if text:
                pieces = [text]
                yield reply_guard.STREAM_RESET
                yield text
            tail = "\n\n" + reply_guard.MSG_STREAM_BROKEN
            pieces.append(tail)
            yield tail

    answer, guard_fired = reply_guard.guard_answer(pieces, history, question)
    if guard_fired:
        log_error("reply_guard", ValueError(",".join(guard_fired)))
    if not answer or NEEDS_LIVE_INFO in answer:
        # الموديل مرجّعش كلام خالص: محاولة أخيرة من معرفته قبل الرسالة الهادية
        log_error("no_answer", ValueError("empty answer" if not answer
                                          else "model asked for a live check"))
        if attachments:
            # مع ملف مفيش محاولة تانية من غير الملف
            raise FileProblem(MSG_FILE_BROKEN)
        text = "".join(polish_model_stream((knowledge_answer(client, contents, result),)))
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
# ===== السؤالين اللي تحت الحقل الشفاف =====
# مش سؤالين ثابتين: بنختار اتنين كل زيارة من مجموعة كبيرة في chip_questions.json.
# كل سؤال في المجموعة موجود كمان في answer_bank.json كصيغة للسؤال، فالدوسة
# بترد من البنك على طول — من غير موديل ومن غير حصة من جوجل.
CHIP_POOL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chip_questions.json")
CHIP_COUNT = 2


@st.cache_resource(show_spinner=False)
def load_chip_pool():
    """بيقرا مجموعة أسئلة الشريط مرة واحدة ويحفظها كـtuple من غير تكرار."""
    try:
        with open(CHIP_POOL_PATH, encoding="utf-8") as handle:
            data = json.load(handle)
    except Exception as error:
        log_error("chip_pool_load_failed", error)
        return ()
    questions = []
    for item in (data.get("questions") or []):
        text = str(item).strip()
        if text and text not in questions:
            questions.append(text)
    return tuple(questions)


@st.cache_resource(show_spinner=False)
def chip_recent_pairs():
    """آخر الأزواج اللي اتعرّضت، عشان مفيش زوج يتكرر مرتين ورا بعض."""
    return {"lock": threading.Lock(), "seen": []}


def new_chip_pair(pool=None, count=CHIP_COUNT):
    """بيختار سؤالين مختلفين، وما يرجّعش زوج اتعرض قبل كده قريب."""
    pool = tuple(pool if pool is not None else load_chip_pool())
    if len(pool) <= count:
        return pool
    recent = chip_recent_pairs()
    with recent["lock"]:
        seen = recent["seen"]
        pair = ()
        for _ in range(12):
            pair = tuple(random.sample(pool, count))
            if frozenset(pair) not in seen:
                break
        seen.append(frozenset(pair))
        del seen[:-400]
    return pair


def chip_pair():
    """سؤالين الزيارة دي: محفوظين في الجلسة عشان ما يتغيّروش تحت صباع الطالب."""
    pool = load_chip_pool()
    stored = st.session_state.get("chip_pair")
    if stored and len(stored) == CHIP_COUNT and all(q in pool for q in stored):
        return tuple(stored)
    pair = new_chip_pair(pool)
    if len(pair) == CHIP_COUNT:
        st.session_state["chip_pair"] = pair
    return pair

# مؤشر الانتظار: بيتعرض في فاضي placeholder قبل أي حاجة محتاجة وقت
TYPING_HTML = (
    '<div class="typing-row"><div class="typing" role="status" aria-live="polite">'
    '<span class="t-dot"></span><span class="t-dot"></span><span class="t-dot"></span>'
    '<span class="t-label">%s</span></div></div>'
)


def clear_typing(placeholder):
    """بيشيل مؤشر الانتظار بهدوء لو لسه ظاهر."""
    try:
        if placeholder is not None:
            placeholder.empty()
    except Exception:
        pass


def stream_first(chunks, on_first):
    """بيمرّر الرد حتة حتة، وبيشتغل on_first أول ما أول حتة توصل."""
    started = False
    for chunk in chunks:
        if not started:
            started = True
            on_first()
        yield chunk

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
    ("book", "تفهم الدرس بسهولة", "بتشرحلك بأسلوب بسيط لحد ما الفكرة توصل."),
    ("cal", "ترتّب وقتك", "بتعملك جدول مذاكرة على قد أيامك، من غير ضغط."),
    ("bulb", "تاخد نصيحة صادقة", "في المذاكرة والتركيز وقراراتك اليومية."),
    ("globe", "تلاقي المعلومة الجديدة", "بتفتح المواقع بنفسها وتقراها وتجيبلك الخلاصة."),
    ("target", "تكمّل للآخر", "وفي التطوير الجاي، بتجاوبك من منهجك إنت."),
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
    <div class="w-chip"><span class="w-dot"></span>مساعدة ذكية للطلبة</div>
    <div class="w-orb">%s</div>
    <div class="w-mark">إيما</div>
    <div class="w-tag">مساعدة ذكية معاك في المذاكرة،<br>وتنظيم وقتك، والنصايح.</div>
    <div class="w-sub">وبتدوّر في المواقع بنفسها لما تحتاج معلومة جديدة.</div>
  </div>
</div>
""" % SPARKLE_SVG

GOALS_HTML = """
<div class="welcome">
  <div class="w-goals">
    <div class="w-chip"><span class="w-dot"></span>الأهداف</div>
    <h1 class="g-title">إيه اللي هتاخده<br><span class="g-grad">من إيما؟</span></h1>
    <div class="g-sub">خمس حاجات بتفرق معاك في يومك الدراسي.</div>
    <div class="g-list">%s</div>
    <div class="g-note">إيما مشروع طالب مصري في البكالوريا المصرية: مساعدة ذكية بالعربي للطلبة، وبيشتغل على أي موبايل.</div>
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


def page_version_guard():
    """بتقارن نسخة الصفحة اللي في المتصفح بنسخة السيرفر الحالية."""
    seen = st.query_params.get("v")
    if seen == BUILD_ID:
        return
    try:
        st.query_params["v"] = BUILD_ID
    except Exception as error:  # pragma: no cover - مش مضمون إن الـ query params متاحة
        log_error("version_param_failed", error)
    if seen:
        st.session_state["stale_page"] = True
        print(f"[emma:stale_page] page={seen} server={BUILD_ID}", file=sys.stderr, flush=True)


def log_rerun():
    """سطر في اللوج مع كل تشغيل: نسخة الصفحة، وهل فيه ملفات مرفقة."""
    files = st.session_state.get("attachments") or []
    names = ",".join(f"{item['name']}:{item['size']}" for item in files)
    print(f"[emma:rerun] build={BUILD_ID} page={st.query_params.get('v')} "
          f"attached={len(files)} [{names}]", file=sys.stderr, flush=True)



GHOST_FIELD_HTML = """
<!doctype html><html dir="rtl" lang="ar"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  html, body { margin: 0; padding: 0; background: transparent; }
  * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
  .f {
    font-family: 'Cairo', 'Noto Sans Arabic', 'Noto Kufi Arabic', sans-serif;
    display: block;
    width: 100%;
    text-align: right;
    padding: 15px 18px;
    border-radius: 20px;
    border: 1px solid rgba(255, 255, 255, 0.09);
    background: linear-gradient(180deg, rgba(255, 255, 255, 0.045), rgba(255, 255, 255, 0.015));
    color: #c9d5e4;
    font-size: 16px;
    line-height: 1.6;
    cursor: text;
    transition: border-color 0.18s ease, background 0.18s ease;
  }
  .f:active {
    border-color: rgba(192, 132, 252, 0.55);
    background: linear-gradient(180deg, rgba(168, 85, 247, 0.10), rgba(255, 255, 255, 0.02));
  }
</style></head><body>
<div class="f" id="ghost" role="textbox" aria-label="بتفكر في إيه دلوقتي؟">بتفكر في إيه دلوقتي؟</div>
<script>
  (function () {
    function focusChat() {
      try {
        var doc = window.parent.document;
        var box = doc.querySelector('[data-testid="stChatInput"] textarea');
        if (!box) { return; }
        box.focus();
        var end = box.value.length;
        try { box.setSelectionRange(end, end); } catch (e) {}
      } catch (e) {}
    }
    var el = document.getElementById('ghost');
    el.addEventListener('click', focusChat);
    el.addEventListener('touchstart', function (event) {
      event.preventDefault();
      focusChat();
    }, { passive: false });
  })();
</script></body></html>
"""


SIZE_SCRIPT_HTML = """
<!doctype html><html dir="rtl" lang="ar"><head><meta charset="utf-8"></head><body>
<script>
  (function () {
    var UNITS = {"B": "", "KB": " كيلوبايت", "MB": " ميجابايت", "GB": " جيجابايت"};
    function arabic(text) {
      var m = String(text || "").match(/^\s*([\d.]+)\s*(B|KB|MB|GB)\s*$/i);
      if (!m) { return null; }
      var unit = m[2].toUpperCase();
      var num = parseFloat(m[1]);
      if (!isFinite(num)) { return null; }
      if (unit === "KB" && num >= 1024) { unit = "MB"; num = num / 1024; }
      var shown = (unit === "MB") ? num.toFixed(1) : String(Math.round(num));
      return shown + UNITS[unit];
    }
    function fix() {
      try {
        var doc = window.parent.document;
        var chips = doc.querySelectorAll('[data-testid="stFileChip"]');
        for (var i = 0; i < chips.length; i++) {
          var chip = chips[i];
          var boxes = chip.querySelectorAll("div");
          for (var j = 0; j < boxes.length; j++) {
            var box = boxes[j];
            if (box.children.length) { continue; }
            var done = arabic(box.textContent);
            if (done) { box.textContent = done; }
          }
          var label = chip.getAttribute("aria-label") || "";
          var parts = label.split(",");
          if (parts.length > 1) {
            var sized = arabic(parts[parts.length - 1]);
            if (sized) {
              parts[parts.length - 1] = " " + sized;
              chip.setAttribute("aria-label", parts.join(","));
            }
          }
        }
      } catch (e) {}
    }
    fix();
    try {
      new MutationObserver(fix).observe(window.parent.document.body,
        {childList: true, subtree: true, characterData: true});
    } catch (e) {}
  })();
</script></body></html>
"""


# ===== تصدير الإجابة PDF =====
# الزرار مش بيظهر لكل إجابة. بيظهر لما الإجابة تبقى حاجة تستاهل إن الطالب ينقلها
# أو يطبعها: شرح، ملخص، قوانين، خطوات حل، جدول، خطة مذاكرة، نقاط مراجعة.
# التحيات والكلام اللحظي (سعر الذهب، الطقس، مباراة) مبتطلعش ملف حتى لو طويلة.
PDF_MIN_CHARS = 160          # إجابة من غير إشارة في السؤال: لازم تكون طويلة
PDF_MIN_WORDS = 25
PDF_MIN_SHORT = 90           # أقل طول مقبول لأي إجابة فيها محتوى
PDF_MIN_WORDS_SHORT = 15
PDF_MIN_SCORE = 3

# حاجات بتتغير كل شوية ومش محتاجة نقل
LIVE_TOPICS = (
    "ذهب", "دهب", "فضة", "دولار", "يورو", "ريال", "درهم", "جنيه", "عملة", "عملات",
    "طقس", "الجو", "مطر", "أمطار", "مباراة", "ماتش", "الدوري", "بورصة", "بيتكوين",
    "أسهم", "تذكرة", "تذاكر", "بنزين", "وقود", "درجة الحرارة", "الطقس",
    # نفس المواضيع بالإنجليزي: الزرار بيتشال عن السؤال اللحظي مهما كانت لغته
    "gold", "silver", "dollar", "euro", "riyal", "dirham", "currency",
    "currencies", "weather", "rain", "match", "league", "bitcoin", "stock",
    "stocks", "ticket", "tickets", "temperature", "forecast",
    "sunny", "cloudy", "windy", "foggy", "raining", "rainy",
)
LIVE_ASKS = (
    "سعر", "أسعار", "بكام", "كام", "دلوقتي", "النهاردة", "النهارده", "حاليا",
    "حالاً", "مباشر", "نتيجة", "موعد", "امتى", "إمتى", "بكرة", "غدا", "غداً",
    "price", "rate", "cost", "now", "today", "tomorrow", "live", "result",
    "score", "how much", "what time",
)
# أسئلة المذاكرة والشرح: دي اللي بتستاهل ملف
STUDY_WORDS = (
    "اشرح", "شرح", "لخص", "ملخص", "عرف", "تعريف", "قوانين", "قانون", "معادلة",
    "معادلات", "خطوات", "خطوة", "منهج", "مراجعة", "درس", "فصل", "باب", "مسألة",
    "مسائل", "احسب", "مقارنة", "قارن", "جدول", "خطة", "ذاكر", "مذاكر", "امتحان",
    "مفهوم", "نظرية", "موضوع", "براجراف", "تعبير", "أهم", "نقاط", "عناصر",
    "أسباب", "نتائج", "مراحل", "أنواع", "خصائص", "ملاحظات", "تدريب", "منهجية",
)
GREETINGS = (
    "سلام", "السلام", "أهلا", "اهلا", "هاي", "هلا", "صباح", "مساء", "ازيك",
    "إزيك", "عامل ايه", "عاملة ايه", "اخبارك", "أخبارك", "شكرا", "شكراً", "تسلم",
    "اوك", "أوك", "hi", "hello",
)
# أسئلة الشرح والتفسير: دي إجابتها محتوى يتقرا تاني
EXPLAIN_WORDS = ("ليه", "ازاي", "إزاي", "كيف", "اشرح", "فسر", "فسّر")


def _has_word(text, words):
    """كلمة كاملة مش جزء من كلمة تانية (عشان "اتعامل" مش تحية)."""
    for word in words:
        if re.search(r"\b" + re.escape(word) + r"\b", text):
            return True
    return False


def _is_greeting(question):
    """تحية قصيرة: مش محتاجة ملف مهما كان الرد."""
    text = (question or "").strip()
    if len(text.split()) > 6:
        return False
    return _has_word(text.lower(), GREETINGS)


def _is_live_ask(question):
    """سؤال لحظي (سعر/طقس/مباراة) من غير طلب شرح: مش محتاج ملف."""
    text = (question or "").strip()
    topic = any(word in text for word in LIVE_TOPICS)
    ask = any(word in text for word in LIVE_ASKS)
    study = any(word in text for word in STUDY_WORDS)
    return topic and ask and not study


def _answer_score(question, answer):
    """مؤشرات المحتوى اللي يستاهل نقل: كام نقطة في الإجابة والسؤال."""
    score = 0
    if any(word in question for word in STUDY_WORDS):
        score += 3
    if _has_word(question, EXPLAIN_WORDS):
        score += 3
    if len(question.split()) >= 8:
        score += 1
    bullets = sum(
        1 for line in answer.splitlines()
        if re.match(r"^\s*(?:[-*•]|\d+[.)])\s+", line)
    )
    if bullets >= 3:
        score += 2
    if answer.count("|") >= 4:
        score += 2
    if re.search(r"^#{1,4}\s|^\*\*[^*]+\*\*\s*$", answer, re.M):
        score += 1
    formulas = sum(
        1 for line in answer.splitlines()
        if re.search(r"[=√²³Δ≤≥]|\\frac|\\sqrt", line)
    )
    if formulas >= 2:
        score += 2
    paragraphs = [p for p in re.split(r"\n\s*\n", answer) if len(p.strip()) > 120]
    if len(paragraphs) >= 3:
        score += 1
    if len(answer) >= 900:
        score += 1
    return score


def _asks_for_content(question):
    """السؤال نفسه طالب مذاكرة أو شرح: الإجابة بتستاهل ملف مهما كان طولها."""
    text = question or ""
    return any(word in text for word in STUDY_WORDS) or _has_word(text, EXPLAIN_WORDS)


def answer_needs_pdf(question, answer):
    """هل الإجابة دي تستاهل ملف؟ كل إجابة فيها محتوى بتاخد زرار، حتى لو قصيرة.

    الحدود القديمة على الطول كانت بتخفي الزرار عن أكتر من نص البنك، وده كان
    بيخلي حد يسأل سؤال قصير ميشوفش إن فيه ملف أصلاً. التحية والسؤال اللحظي
    (سعر أو طقس) لسه من غير زرار، لأن مفيش محتوى يتنزّل.
    """
    text = (answer or "").strip()
    question = (question or "").strip()
    if not text:
        return False
    if _is_greeting(question) or _is_live_ask(question):
        return False
    return True


@st.cache_data(show_spinner=False, max_entries=48)
def answer_pdf_bytes(question, answer):
    """ملف الـPDF كـbytes، ومتخزن عشان ميتعملش تاني مع كل rerun."""
    from pdf_export import build_answer_pdf

    return build_answer_pdf(question, answer)


def answer_pdf_name(question):
    """اسم الملف من السؤال نفسه."""
    from pdf_export import pdf_filename

    return pdf_filename(question)


def brand_header_html(show_owner):
    """هيدر الشات كسطر HTML واحد.

    ممنوع أي سطر فاضي جوه البلوك: ماركداون ستريمليت بيقفل بلوك الـHTML عند أول
    سطر فاضي، وأي وسم بعده بيطلع على الشاشة كنص بايت (زي </div>) — ده اللي حصل
    لما البادج كان بيتشال بسطر فاضي.
    """
    brand = (f'<div class="brand-orb">{SPARKLE_SVG}</div>'
             '<div class="brand-name">إيما</div>')
    owner = (
        f'<div class="owner-line">{SPARKLE_SVG}<span>مملوك ومطوّر بإشراف '
        '<span class="owner-name">إياد عثمان سيد</span></span></div>'
    ) if show_owner else ""
    return f'<div class="brand-row"><div class="brand-id">{brand}</div>{owner}</div>'


def clean_transcript(text):
    """بينضّف نص التسجيل من الزيادة اللي الموديل بيحطها أحيانًا ("النص: ...")."""
    said = (text or "").strip()
    said = re.sub(r"^(?:النص|التسجيل|التحويل|Transcript)\s*[:：]\s*", "", said)
    said = said.strip().strip('"').strip("«»").strip()
    return re.sub(r"\s+", " ", said).strip()


def groq_transcribe(key, data, mime):
    """تحويل التسجيل لنص عند Groq Whisper. بيرفع استثناء لو فشل."""
    boundary = "----emma" + os.urandom(12).hex()
    chunks = []

    def add_field(name, value):
        chunks.append(
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n"
            f"{value}\r\n".encode("utf-8")
        )

    add_field("model", GROQ_WHISPER_MODEL)
    add_field("language", "ar")
    add_field("response_format", "json")
    add_field("temperature", "0")
    # جملة عربية قصيرة بتخلي المخرجات بعربية سليمة (بدل ما يكتب اللي سمعه بلهجة مكسّرة)
    add_field("prompt", VOICE_HINT)
    chunks.append(
        (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; "
         f"filename=\"voice.wav\"\r\nContent-Type: {mime}\r\n\r\n").encode("utf-8")
        + data + b"\r\n"
    )
    chunks.append(f"--{boundary}--\r\n".encode("utf-8"))
    request = urllib.request.Request(
        GROQ_WHISPER_URL,
        data=b"".join(chunks),
        method="POST",
        headers={
            "Authorization": "Bearer " + key,
            "Content-Type": "multipart/form-data; boundary=" + boundary,
            "Accept": "application/json",
            "User-Agent": BROWSER_UA,
        },
    )
    with urllib.request.urlopen(request, timeout=GROQ_WHISPER_TIMEOUT) as response:
        payload = json.loads(response.read().decode("utf-8", "replace") or "{}")
    return str(payload.get("text") or "").strip()


def normalise_voice(data):
    """بيجهّز التسجيل لويبر: 16kHz مونو، وبينضّف السكوت من الأول والآخر.

    المتصفح بيبعت التسجيل بصيغة وترددات مختلفة حسب الجهاز، وويبر بيسمع أحسن
    لو الصوت 16kHz مونو ومن غير سكوت في الطرفين. كل ده ببايثون القياسي،
    من غير أي مكتبة جديدة. لو أي خطوة مش ممكنة بنرجّع الملف زي ما هو.
    """
    try:
        with wave.open(io.BytesIO(data), "rb") as source:
            channels = source.getnchannels()
            width = source.getsampwidth()
            rate = source.getframerate()
            frames = source.readframes(source.getnframes())
        if width != 2 or rate <= 0:
            return data
        samples = array.array("h")
        samples.frombytes(frames[:len(frames) - (len(frames) % 2)])
        if sys.byteorder == "big":
            samples.byteswap()
        if channels > 1:
            mono = array.array("h")
            for start in range(0, len(samples) - channels + 1, channels):
                mono.append(sum(samples[start:start + channels]) // channels)
            samples = mono
        if not samples:
            return data
        # قص السكوت من الطرفين: بنشيل اللي أهدى من ربع متوسط الصوت
        peak = max(max(samples), -min(samples)) or 1
        gate = max(120, int(peak * 0.06))
        first, last = 0, len(samples) - 1
        while first < last and abs(samples[first]) < gate:
            first += 1
        while last > first and abs(samples[last]) < gate:
            last -= 1
        # بنسيب ربع ثانية سكوت نضيف في الطرفين عشان أول كلمة متتقصّش
        pad = int(rate * 0.25)
        first = max(0, first - pad)
        last = min(len(samples) - 1, last + pad)
        samples = samples[first:last + 1]
        # إعادة التردد لـ16kHz بتداخل خطي
        target = 16000
        if rate != target:
            count = max(1, int(len(samples) * target / rate))
            step = (len(samples) - 1) / float(count)
            resampled = array.array("h")
            for index in range(count):
                position = index * step
                low = int(position)
                high = min(low + 1, len(samples) - 1)
                weight = position - low
                value = samples[low] * (1 - weight) + samples[high] * weight
                resampled.append(int(value))
            samples = resampled
        out = io.BytesIO()
        with wave.open(out, "wb") as target_file:
            target_file.setnchannels(1)
            target_file.setsampwidth(2)
            target_file.setframerate(target)
            target_file.writeframes(samples.tobytes())
        prepared = out.getvalue()
        print(f"[emma:voice_normalised] in={len(data)} out={len(prepared)} "
              f"from={rate}Hz/{channels}ch", file=sys.stderr, flush=True)
        return prepared
    except Exception as error:
        log_error("voice_normalise_failed", error)
        return data


def groq_retry_wait(error, default):
    """الوقت اللي Groq بتطلبه قبل إعادة المحاولة، أو قيمة افتراضية."""
    try:
        header = error.headers.get("retry-after") if error.headers else None
        if header:
            return min(6.0, max(0.5, float(header)))
    except Exception:
        pass
    try:
        body = error.read().decode("utf-8", "replace")
    except Exception:
        body = ""
    match = re.search(r"try again in ([0-9.]+)s", body, re.IGNORECASE)
    if match:
        return min(6.0, max(0.5, float(match.group(1)) + 0.2))
    return default


def voice_down_until():
    """وقت ما الريكورد يفتح تاني بعد ما الطريقين وقعوا."""
    with VOICE_STATE["lock"]:
        return VOICE_STATE["down_until"]


def mark_voice_down():
    with VOICE_STATE["lock"]:
        VOICE_STATE["down_until"] = time.time() + VOICE_COOLDOWN_SECONDS


def transcribe_voice_with_gemini(data, mime):
    """الطريق التاني: الصوت بيتبعت لجوجل زي ما هو لو جروك خلص أو رفض."""
    client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
    contents = [types.Content(role="user", parts=[
        types.Part.from_bytes(data=data, mime_type=mime),
        types.Part.from_text(text=VOICE_PROMPT),
    ])]
    config = types.GenerateContentConfig(temperature=0, max_output_tokens=400)
    response = generate(client, contents, config)
    return reply_text(response)


def local_whisper_model():
    """بيحمّل الموديل المحلي مرة واحدة ويفضل في الذاكرة."""
    with VOICE_STATE["lock"]:
        model = VOICE_STATE.get("model")
    if model is None:
        from faster_whisper import WhisperModel
        model = WhisperModel(LOCAL_WHISPER_MODEL, device="cpu", compute_type="int8")
        with VOICE_STATE["lock"]:
            VOICE_STATE["model"] = model
    return model


def transcribe_voice_local(data):
    """آخر حل: الموديل الصغير بيحوّل التسجيل لنص جوه التطبيق نفسه."""
    model = local_whisper_model()
    path = "/tmp/emma_voice.wav"
    with open(path, "wb") as handle:
        handle.write(data)
    segments, _info = model.transcribe(
        path, language="ar", beam_size=1,
        initial_prompt="الخلية النباتية، الخلية الحيوانية، المعادلة الموزونة، "
                       "الفيزياء، الكيمياء، الأحياء",
        vad_filter=True,
    )
    return "".join(segment.text for segment in segments).strip()


def transcribe_voice(uploaded):
    """بيحوّل تسجيل الطالب لنص، وبيرفع FileProblem برسالة عربية لو حصلت مشكلة."""
    try:
        data = uploaded.getvalue()
    except Exception:
        data = b""
    mime = (getattr(uploaded, "type", "") or "audio/wav").split(";")[0].strip()
    print(f"[emma:voice_arrived] build={BUILD_ID} bytes={len(data)} mime={mime}",
          file=sys.stderr, flush=True)
    if not data:
        raise FileProblem(MSG_VOICE_EMPTY)
    if len(data) > MAX_VOICE_MB * 1024 * 1024:
        raise FileProblem(MSG_VOICE_BIG)
    # الأول Groq، ولو حد جروك خلص بنروح لجوجل بدل ما الطالب يخسر الريكورد
    data = normalise_voice(data)
    # لو الطريقين وقعوا قريب، بنقول للطالب على طول بدل ما نعيد المحاولات
    if time.time() < voice_down_until():
        print("[emma:voice_off] cooldown active", file=sys.stderr, flush=True)
        raise FileProblem(MSG_VOICE_OFF)
    key = groq_key()
    said = ""
    if VOICE_FORCE_LOCAL:
        # للتجربة بس: بنتخطى جروك وجوجل عشان نشوف الموديل المحلي شغال لوحده
        print("[emma:voice_local_forced]", file=sys.stderr, flush=True)
    # الأول جروك، وبعديه جوجل: الطالب مش هيخسر الريكورد لو جروك خلص
    if key and not VOICE_FORCE_LOCAL:
        for attempt in range(GROQ_WHISPER_RETRIES + 1):
            try:
                said = clean_transcript(groq_transcribe(key, data, mime))
                break
            except urllib.error.HTTPError as error:
                if error.code == 429 and attempt < GROQ_WHISPER_RETRIES:
                    wait = groq_retry_wait(error, GROQ_WHISPER_WAIT)
                    print(f"[emma:voice_retry] 429 attempt={attempt + 1} wait={wait}s",
                          file=sys.stderr, flush=True)
                    time.sleep(wait)
                    continue
                log_error("voice_groq_failed", error)
                break
            except Exception as error:
                log_error("voice_groq_failed", error)
                break
    if not said and not VOICE_FORCE_LOCAL:
        try:
            said = clean_transcript(transcribe_voice_with_gemini(data, mime))
            print("[emma:voice_gemini_fallback] used", file=sys.stderr, flush=True)
        except Exception as error:
            log_error("voice_fallback_failed", error)
    if not said:
        # آخر حل: الموديل الصغير المحلي، وبعده الرسالة الهادية
        try:
            said = clean_transcript(transcribe_voice_local(data))
            print("[emma:voice_local] used", file=sys.stderr, flush=True)
        except Exception as error:
            log_error("voice_local_failed", error)
            mark_voice_down()
            raise FileProblem(MSG_VOICE_OFF) from error
    # "فاضي" أو نص من حرف واحد: مفيش سؤال يتسأل، فبنقول للطالب يسجّل تاني
    if not said or said == VOICE_EMPTY_MARK or len(said) < 2:
        raise FileProblem(MSG_VOICE_EMPTY)
    return said


def render_chat():
    """شاشة الشات زي ما كانت بالظبط: الهيدر، الاقتراحات، الرسايل، والكبسولة.

    بتتنادى من آخر الملف بس لما المستخدم يعدّي شاشتي الترحيب والأهداف.
    """
    page_version_guard()
    log_rerun()
    # أول دخول على الشات بعد الشاشات: حركة دخول خفيفة مرة واحدة بس
    if not st.session_state.get("chat_entered"):
        st.session_state["chat_entered"] = True
        st.markdown('<div class="chat-enter"></div>', unsafe_allow_html=True)

    # 6. الهيدر: مارك صغير + الاسم، والحقل الشفاف في أول شاشة بس
    st.markdown(brand_header_html(not st.session_state.get("messages")),
                unsafe_allow_html=True)

    # 7. تهيئة سجل المحادثة
    if "messages" not in st.session_state:
        st.session_state.messages = []

    def question_before(index):
        """السؤال اللي الإجابة دي ردّ عليه (من سجل المحادثة)."""
        if index is None:
            return ""
        for previous in reversed(st.session_state.messages[:index]):
            if previous.get("role") == "user":
                return previous.get("content", "")
        return ""

    def pdf_download(question, answer, key):
        """زرار تنزيل الإجابة كـPDF. لو التوليد وقع، بيقول للمستخدم ويسجّل السؤال."""
        from pdf_export import build_answer_pdf_safe

        data, error = build_answer_pdf_safe(question, answer, answer_pdf_bytes)
        if error is not None:
            log_error("pdf_failed", error)
            try:
                print(f"[emma:pdf_failed_q] {question[:160]!r}",
                      file=sys.stderr, flush=True)
            except Exception:
                pass
            st.caption(PDF_FAILED_NOTE)
            return
        st.download_button(
            "📄 Download answer as PDF" if is_latin_text(answer) else "📄 نزّل الإجابة PDF",
            data=data,
            file_name=answer_pdf_name(question),
            mime="application/pdf",
            key=key,
        )


    # 8. دالة عرض رسالة واحدة
    def show_message(msg, index=None):
        avatar = "🧑‍💻" if msg["role"] == "user" else "✨"
        with st.chat_message(msg["role"], avatar=avatar):
            # علامة مخفية بنستخدمها في الـ CSS عشان نفرّق شكل رسالتك عن رد إيما
            st.markdown(f'<div class="msg-{msg["role"]}"></div>', unsafe_allow_html=True)
            if msg["role"] == "assistant" and is_latin_text(msg.get("content")):
                # رد إنجليزي: الفقاعة كلها LTR، والعربي بيفضل RTL زي ما هو
                st.markdown('<div class="msg-latin"></div>', unsafe_allow_html=True)
            elif msg["role"] == "user" and is_latin_text(msg.get("content")):
                # سؤال إنجليزي: النص بس بيتقلب LTR، والأفاتار بيفضل في مكانه
                st.markdown('<div class="msg-latin-user"></div>', unsafe_allow_html=True)
            if msg.get("voice"):
                # رسالة صوتية: نص اللي اتقال مبيتعرضش على الشاشة خالص، بس علامة
                # إن فيه رسالة صوتية. النص بيتحفظ في المحادثة عشان الموديل يفهمه.
                st.markdown(VOICE_BUBBLE_HTML, unsafe_allow_html=True)
            else:
                if msg.get("files") and msg["role"] == "user":
                    # شيب الملف بيتعرض مرة واحدة في فقاعة الطالب، ورد إيما بياخد
                    # زرار التنزيل بس من غير ما يكرر نفس الشيب تحته
                    chips = "".join(
                        f'<span class="bubble-file">📎 {escape(name)}</span>'
                        for name in msg["files"]
                    )
                    st.markdown(f'<div class="bubble-files">{chips}</div>',
                                unsafe_allow_html=True)
                st.markdown(reply_guard.isolate_formulas(format_math(reply_guard.expand_equations(msg["content"]))))
            if msg["role"] == "assistant" and answer_needs_pdf(
                msg.get("question") or question_before(index), msg.get("content")
            ):
                pdf_download(msg.get("question") or question_before(index),
                             msg["content"], f"pdf-{index}")
            if msg.get("files") and msg["role"] == "assistant":
                st.download_button(
                    "⬇️ نزّل الرد كملف نصي",
                    data=msg["content"].encode("utf-8"),
                    file_name="رد-إيما.txt",
                    mime="text/plain; charset=utf-8",
                    key=f"download-{index}",
                )
            if msg.get("without_search"):
                st.caption(NOTE_NO_SEARCH)
            if msg.get("sources") and reply_guard.wants_sources(msg.get("question") or question_before(index)):
                with st.expander("🌐 المصادر من تصفّح إيما"):
                    for title, uri in msg["sources"]:
                        st.markdown(f"- [{title}]({uri})")
        if msg.get("from_cache"):
            date = format_reply_time(msg["generated_at"])
            st.markdown(
                f'<div class="cache-date" dir="rtl" title="وقت إنشاء الرد بتوقيت القاهرة">{date}</div>',
                unsafe_allow_html=True,
            )


    # 9. أول شاشة: الحقل الشفاف + الاقتراحات التلاتة في صف واحد
    selected_prompt = None
    empty_chat = len(st.session_state.messages) == 0

    if empty_chat:
        components.html(GHOST_FIELD_HTML, height=62, scrolling=False)

    # حجم الملف جوه شيب ستريمليت جاي من ستريمليت نفسه بالإنجليزي (KB/MB)،
    # فبنحوّله لعربي من غير ما نلمس الشيب نفسه
    components.html(SIZE_SCRIPT_HTML, height=0, scrolling=False)

    # زرار المسح بيتعمل دايمًا (عشان ترتيب الأزرار ما يتغيّرش)، ومخفي في الشاشة
    # الفاضية لأنه مش بيعمل حاجة وقتها.
    with st.container(key="clear-row" if not empty_chat else "clear-row-empty"):
        if st.button("🗑️ مسح", help="بدء محادثة جديدة"):
            st.session_state.messages = []
            st.session_state.attachments = []
            # محادثة جديدة = سؤالين جداد على الشاشة
            st.session_state.pop("chip_pair", None)
            st.rerun()

    if empty_chat:
        with st.container(key="chips-row"):
            for question in chip_pair():
                if st.button(question):
                    selected_prompt = question

    # 10. عرض الرسائل السابقة
    for index, msg in enumerate(st.session_state.messages):
        show_message(msg, index)

    if st.session_state.get("stale_page"):
        st.markdown(f'<div class="file-error">🔄 {escape(STALE_PAGE_NOTE)}</div>',
                    unsafe_allow_html=True)
    st.markdown(f'<div class="chat-note" dir="rtl">{CHAT_NOTE}</div>', unsafe_allow_html=True)

    # 10.5 الملفات المرفقة: بتفضل مع المحادثة لحد ما الطالب يشيلها
    if "attachments" not in st.session_state:
        st.session_state.attachments = []
    if st.session_state.attachments:
        # كونتينر أفقي بدل الأعمدة: الأعمدة بتتفصل على الموبايل والزر ينزل تحت الشيب
        with st.container(horizontal=True, vertical_alignment="center", key="attach-row"):
            for index, item in enumerate(st.session_state.attachments):
                st.markdown(
                    '<div class="attach-chip">'
                    f'<span class="attach-name">📎 {escape(item["name"])}</span>'
                    f'<span class="attach-size">{file_size(item["size"])}</span>'
                    '</div>',
                    unsafe_allow_html=True,
                )
                if st.button("✕", key=f"drop-file-{index}", help="شيل الملف من الرسالة"):
                    st.session_state.attachments = (
                        st.session_state.attachments[:index]
                        + st.session_state.attachments[index + 1:]
                    )
                    st.rerun()

    # 11. استقبال رسالة المستخدم (من الشات أو من الأزرار) ومعاها ملفات لو فيه
    if st.session_state.pop("file_maybe_lost", False):
        st.markdown(
            '<div class="file-error">📎 لو كنت بتحاول ترفع ملف، فهو ماوصلش. جرّب ترفعه تاني.</div>',
            unsafe_allow_html=True,
        )

    # خطأ التسجيل بيتعرض فوق صندوق الكتابة زي أخطاء الملفات بالظبط
    voice_error = st.session_state.pop("voice_error", None)
    if voice_error:
        st.markdown(
            f'<div class="file-error">⚠️ {escape(voice_error)}</div>',
            unsafe_allow_html=True,
        )

    prompt = st.chat_input(
        "اكتب رسالتك لإيما هنا...",
        accept_file="multiple",
        file_type=list(FILE_EXTS),
        # سقف ستريمليت أعلى من سقفنا، عشان الملف الكبير ياخد رسالتنا العربي
        # بدل العلامة الحمرا الإنجليزية بتاعة ستريمليت
        max_upload_size=MAX_FILE_MB * 3,
        # زرار الميك في نفس الكبسولة: التسجيل بيروح لجوجل زي ما هو
        accept_audio=True,
        audio_sample_rate=16000,
    )
    user_input = ""
    uploaded = []
    if isinstance(prompt, str):
        user_input = prompt.strip()
    elif prompt is not None:
        user_input = (getattr(prompt, "text", "") or "").strip()
        uploaded = list(getattr(prompt, "files", None) or [])
    user_input = user_input or selected_prompt or ""

    # تسجيل صوتي: بنحوّله نص الأول، وبعد كده بيكمّل زي أي سؤال مكتوب بالظبط
    voice = None if isinstance(prompt, str) else getattr(prompt, "audio", None)
    voice_used = False
    if voice is not None:
        # فقاعة الطالب بتظهر على طول بكلمة "بيسمع التسجيل..."، وبعدها بتتبدل بنص
        # اللي اتقال، فالشاشة بتتفاعل في جزء من الثانية بدل ما تسكت لحد النسخ.
        with st.chat_message("user", avatar="🧑‍💻"):
            st.markdown('<div class="msg-user"></div>', unsafe_allow_html=True)
            hearing = st.empty()
            hearing.markdown(HEARING_NOTE)
        try:
            user_input = transcribe_voice(voice)
            voice_used = True
            # مطابقة متسامحة: لو النص قريب من سؤال في البنك، بناخد السؤال الأصلي
            near = bank_match_near(user_input)
            if near:
                canonical = (near.get("ask") or [user_input])[0]
                print(f"[emma:voice_near_bank] heard={user_input[:60]} "
                      f"-> bank={canonical[:60]}", file=sys.stderr, flush=True)
                user_input = canonical
            hearing.markdown(VOICE_BUBBLE_HTML, unsafe_allow_html=True)
        except FileProblem as problem:
            st.session_state["voice_error"] = str(problem)
            st.rerun()
        except Exception as error:
            log_error("voice_failed", error)
            st.session_state["voice_error"] = MSG_UNAVAILABLE
            st.rerun()

    if uploaded:
        print(f"[emma:upload_arrived] build={BUILD_ID} count={len(uploaded)} "
              + ",".join(f"{getattr(f, 'name', '?')}:{len(f.getvalue())}" for f in uploaded),
              file=sys.stderr, flush=True)
        files, errors = collect_files(uploaded, st.session_state.attachments)
        st.session_state.attachments = files
        for error in errors:
            st.markdown(
                f'<div class="file-error">⚠️ {escape(error)}</div>',
                unsafe_allow_html=True,
            )

    attachments = list(st.session_state.attachments)
    # الملف اتاخد في الرسالة دي، فبيتشال من الكومبوزر عشان ميلزقش
    # ويتبعت تاني مع الرسالة اللي بعدها
    if attachments and user_input:
        st.session_state.attachments = []
    # لو الرسالة جت من غير أي ملف وفيها كلام عن ملف، يبقى غالبًا الملف ماوصلش
    # (رفع فشل على المتصفح) — بنعرض سطر واضح بدل ما الطالب يفتكر التطبيق باظ
    if user_input and not attachments and not voice_used and any(
            word in user_input for word in FILE_WORDS):
        st.session_state["file_maybe_lost"] = True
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
        if voice_used:
            message["voice"] = True
        if attachments:
            message["files"] = tuple(item["name"] for item in attachments)
        st.session_state.messages.append(message)
        if not voice_used:
            # التسجيل بيعرض فقاعته بنفسه فوق، فمفيش داعي نرسمها تاني
            show_message(message, len(st.session_state.messages) - 1)

        # الرد: من الكاش لو السؤال مكرر، وإلا بنجيبه وبيظهر على الشاشة حتة حتة
        # (الكاش للنص بس: نفس السؤال مع ملف مختلف مش نفس السؤال)
        reply = {"role": "assistant", "from_cache": False, "question": user_input}
        saved = None if attachments else cache_get(user_input, history)
        # سؤال موجود في بنك الإجابات: بنجاوب من الملف على طول، من غير موديل
        canned = None if (saved or attachments) else bank_match(user_input)
        # مؤشر "بيكتب": بيظهر قبل أي حاجة محتاجة انتظار، وبيتشال أول ما الرد ييجي.
        # الكاش والبنك بيردوا فورًا، فمش محتاجين مؤشر خالص.
        typing = None
        if not (saved or canned):
            typing = st.empty()
            typing.markdown(
                TYPING_HTML % ("إيما بتقرا الملف..." if attachments else "إيما بتكتب..."),
                unsafe_allow_html=True,
            )
        # منصب حالي (وزير/رئيس): بيتقرا من موقع مجلس الوزراء وقت السؤال
        official = None if (saved or attachments or canned) else officials_answer(user_input)
        # سؤال عن رقم حي (سعر/طقس/ساعة): بنجيبه من مصدر البيانات على طول، من غير
        # بحث ولا نداء للموديل، فالإجابة بتطلع في ثانية تقريبًا.
        live = None if (saved or attachments or canned or official) else live_numbers_answer(user_input)
        if saved:
            reply.update(
                content=saved["answer"],
                sources=saved["sources"],
                without_search=saved["without_search"],
                generated_at=saved["generated_at"],
                from_cache=True,
            )
            show_message(reply, len(st.session_state.messages))
        elif official:
            reply.update(
                content=official[0],
                sources=official[1],
                without_search=False,
                generated_at=datetime.now(CAIRO),
            )
            show_message(reply, len(st.session_state.messages))
            clear_typing(typing)
            try:
                cache_put(user_input, history, reply, ttl=LIVE_CACHE_TTL)
            except Exception as error:
                log_error("cache_failed", error)
        elif canned:
            # لوج واضح إن الرد جه من البنك المحلي، مش من الموديل
            print(f"[emma:bank_hit] topic={canned['topic']} q={user_input[:60]}",
                  file=sys.stderr, flush=True)
            reply.update(
                content=canned["answer"],
                sources=(),
                without_search=False,
                generated_at=datetime.now(CAIRO),
            )
            # إجابات البنك مش بتتحفظ في الكاش: بتتقري من الملف في جزء من الثانية،
            # والكاش كان بيمنع الدوران إن كل دوسة تاخد إجابة مختلفة.
            show_message(reply, len(st.session_state.messages))
        elif live:
            reply.update(
                content=live[0],
                sources=live[1],
                without_search=False,
                generated_at=datetime.now(CAIRO),
            )
            clear_typing(typing)
            show_message(reply, len(st.session_state.messages))
            try:
                cache_put(user_input, history, reply, ttl=LIVE_CACHE_TTL)
            except Exception as error:
                # الكاش مش جزء من الرد: لو وقع منخليش الرد يفشل
                log_error("cache_failed", error)
        else:
            result = {"sources": {}, "browsed": False, "tried": False}
            # المؤشر بيتنقل جوه فقاعة إيما نفسها، عشان الانتظار يبان كأنه هو بيكتب
            clear_typing(typing)
            with st.chat_message("assistant", avatar="✨"):
                st.markdown('<div class="msg-assistant"></div>', unsafe_allow_html=True)
                if is_latin_text(user_input):
                    st.markdown('<div class="msg-latin"></div>', unsafe_allow_html=True)
                bubble = st.empty()
                bubble.markdown(
                    TYPING_HTML % ("إيما بتقرا الملف..." if attachments else "إيما بتكتب..."),
                    unsafe_allow_html=True,
                )
                try:
                    # المؤشر بيتشال أول ما أول حتة من الرد توصل، والنص بيتعرض حتة
                    # حتة، وكل لقطة بتتعرض بعد عزل المعادلات عشان متتقلبش
                    answer_box = st.empty()
                    streamed = ""
                    for piece in stream_first(
                            ask_emma(user_input, history, result, attachments),
                            lambda: clear_typing(bubble)):
                        if piece is reply_guard.STREAM_RESET:
                            streamed = ""
                            continue
                        streamed += piece
                        answer_box.markdown(reply_guard.isolate_formulas(format_math(reply_guard.expand_equations(
                            reply_guard.display_text(streamed)))))
                    if result["without_search"]:
                        st.caption(NOTE_NO_SEARCH)
                    if result["sources"] and reply_guard.wants_sources(user_input):
                        with st.expander("🌐 المصادر من تصفّح إيما"):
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
                            file_name="رد-إيما.txt",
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
                    clear_typing(bubble)
                    reply["content"] = str(problem)
                    st.markdown(str(problem))
                except DailyQuotaExceeded:
                    # الحد اليومي خلص: بنقول الحقيقة في جملة واحدة بدل الرسالة العامة
                    clear_typing(bubble)
                    reply["content"] = MSG_DAILY_QUOTA
                    st.markdown(MSG_DAILY_QUOTA)
                except Exception as error:
                    # منعرضش تفاصيل الأخطاء التقنية في الشات، بس بنسجّلها في اللوج بتاج.
                    clear_typing(bubble)
                    log_error("answer_failed", error)
                    reply["content"] = MSG_UNAVAILABLE
                    st.markdown(MSG_UNAVAILABLE)
        clear_typing(typing)
        st.session_state.messages.append(reply)
        save_chat(user_input, reply["content"])
        # ريفريش عشان شيب الملف فوق صندوق الكتابة يظهر مع الرد على طول
        st.rerun()



# ===== وضع الصيانة: بيقفل التطبيق للناس وهو بيظبط فيه =====
# فلاج واحد بس: MAINTENANCE = False بيفتح التطبيق للكل تاني.
# ولينك سري فيه PREVIEW_TOKEN بيدخّل صاحب المشروع يشوف التطبيق من غير ما يفتحه للناس.
MAINTENANCE = False
PREVIEW_PARAM = "preview"
PREVIEW_TOKEN = "7852174509c7cb07"

MAINT_HTML = """
<div class="welcome">
  <div class="maint">
    <div class="w-chip"><span class="w-dot"></span>صيانة مؤقتة</div>
    <div class="w-orb">%s</div>
    <div class="w-mark">إيما</div>
    <div class="maint-title">إيما مش متاحة دلوقتي</div>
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
