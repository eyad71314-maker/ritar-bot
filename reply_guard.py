"""حارس الردود: فحص واحد بيمشي على كل رد قبل ما يظهر للمستخدم.

كل فحص هنا مستقل، وبيرجّع النص بعد التصليح ومعاه اسمه لو اشتغل، عشان نقدر
نراجع بعدين أي فحص بيضرب أكتر من التاني. مفيش أي نداء للموديل هنا: كله شغل
نص محلي، مجاني وسريع.
"""

import re

ARABIC = "\u0600-\u06FF\u0750-\u077F"
FOREIGN = "\u0370-\u03FF\u0400-\u04FF\u1E00-\u1EFF\u00C0-\u024F"

# الحروف الأجنبية اللي بتشبه حرف عربي، وبنرجّعها لحرفها
CONFUSABLES = {
    "М": "م", "м": "م", "И": "ي", "и": "ي", "Й": "ي", "й": "ي",
    "О": "و", "о": "و", "Н": "ه", "н": "ه", "Т": "ط", "т": "ط",
    "В": "ب", "в": "ب", "К": "ك", "к": "ك", "С": "س", "с": "س",
    "Р": "ر", "р": "ر", "Л": "ل", "л": "ل", "А": "ا", "а": "ا",
    "Е": "ي", "е": "ي", "У": "ي", "у": "ي", "Х": "خ", "х": "خ",
    "З": "ز", "з": "ز", "Б": "ب", "б": "ب", "Г": "غ", "г": "غ",
    "Д": "د", "д": "د", "П": "ب", "п": "ب", "Ф": "ف", "ф": "ف",
    "Ц": "ص", "ц": "ص", "Ч": "ج", "ч": "ج", "Ш": "ش", "ш": "ش",
    "Щ": "ش", "щ": "ش", "Ж": "ج", "ж": "ج", "Э": "ي", "э": "ي",
    "Я": "ي", "я": "ي", "Ю": "ي", "ю": "ي",
    "α": "ا", "β": "ب", "γ": "غ", "δ": "د", "ε": "ي", "ζ": "ز",
    "η": "ه", "θ": "ث", "ι": "ي", "κ": "ك", "λ": "ل", "μ": "م",
    "ν": "ن", "ξ": "س", "ο": "و", "π": "ب", "ρ": "ر", "σ": "س",
    "ς": "س", "τ": "ط", "υ": "ي", "φ": "ف", "χ": "خ", "ψ": "س",
    "ω": "و",
}

_RUN = re.compile("([%s]{1,6})(?=[%s])" % (FOREIGN, ARABIC))
_HAS_ARABIC = re.compile("[%s]" % ARABIC)

# علامة إن الرد كمل: نقطة أو علامة استفهام أو تعجب أو نقطتين أو قوس مقفول
_END = ".:!?؟؛…،\"»)]"

# الرد اللي اتقطع مرتين ورا بعض بنقوله للطالب بصراحة
MSG_STREAM_BROKEN = "معلش، الرد اتقطع في النص. جرّب تسأل تاني وأنا أكمّل معاك."

# علامة بتقول للصفحة تمسح اللي ظهر وتكتب الرد الجديد بدله
STREAM_RESET = object()


def fix_script_mixing(text):
    """بيصلّح الكلمات العربية اللي فيها حروف أجنبية، وبيشيل اللي ميتصلحش."""
    if not text:
        return text

    def repair(match):
        run = match.group(1)
        # الحروف الأجنبية الملزوقة في حرف عربي = كلمة عربية بايظة، بنصلّحها
        return "".join(CONFUSABLES.get(char, "") for char in run)

    return _RUN.sub(repair, text)


def tidy_spacing(text):
    """مسافات مكررة، مسافة قبل علامة ترقيم، وأقواس أو علامات اقتباس مفتوحة."""
    if not text:
        return text
    fixed = re.sub(r"[ \t]{2,}", " ", text)
    fixed = re.sub(r"[ \t]+([،.:!?؟؛…])", r"\1", fixed)
    fixed = re.sub(r"([،.:!?؟؛…])(?=[^\s\d])", r"\1 ", fixed)
    for opener, closer in (("(", ")"), ("[", "]"), ("«", "»"), ('"', '"')):
        if fixed.count(opener) > fixed.count(closer):
            fixed = fixed.rstrip() + closer
    fixed = re.sub(r"\n{3,}", "\n\n", fixed)
    return fixed


def drop_repeated_sentences(text):
    """جملة اتكررت مرتين ورا بعض أو في نفس الرد، بنسيب واحدة بس."""
    if not text:
        return text
    parts = re.split(r"(?<=[.!?؟])\s+", text)
    seen = set()
    kept = []
    for part in parts:
        key = re.sub(r"\s+", " ", part).strip()
        if len(key) < 12:
            kept.append(part)
            continue
        if key in seen:
            continue
        seen.add(key)
        kept.append(part)
    fixed = " ".join(kept)
    # كلمة اتكررت ورا بعضها مرتين
    fixed = re.sub(r"\b(\S{3,})\s+\1\b", r"\1", fixed)
    return fixed


_SELF_INTRO = re.compile(
    r"(?:أنا|انا)\s+(?:إيما|ايما)?\s*(?:مساعدة|مساعده)\s+ذكية\s*(?:،\s*و|،|و)?\s*")

# كلمات بتقول إن السؤال عن إيما نفسها، ساعتها التعريف مسموح
_ABOUT_SELF = ("اسمك", "إنتي مين", "انتي مين", "مين إنتي", "مين انتي", "بتعملي إيه",
               "بتعملي ايه", "بتعرفي تعملي", "عرفيني", "إنتي إيه", "انتي ايه",
               "عن نفسك", "بتشتغلي إيه")


def strip_self_intro(text, first_reply=False, asked_about_self=False):
    """بيشيل تعريف إيما بنفسها من أي رد مش أول رد ومش سؤال عنها."""
    if not text or first_reply or asked_about_self:
        return text
    fixed = _SELF_INTRO.sub("", text, count=1)
    return fixed.lstrip(" ،.") if fixed != text else text


def wants_self_info(question):
    """هل المستخدم بيسأل عن إيما نفسها؟"""
    words = (question or "").strip()
    return any(key in words for key in _ABOUT_SELF)


def looks_truncated(text):
    """هل الرد باين إنه اتقطع في النص؟"""
    tail = (text or "").rstrip()
    if not tail:
        return False
    if tail[-1] in _END:
        return False
    # الردود القصيرة من غير نقطة طبيعية، فمش بنعتبرها مقطوعة
    return len(tail) >= 25


def apply_guard(text, first_reply=False, asked_about_self=False):
    """بيمشي كل الفحوص على النص، وبيرجّع (النص، الفحوص اللي اشتغلت)."""
    fired = []
    original = text or ""
    fixed = fix_script_mixing(original)
    if fixed != original:
        fired.append("script_mixing")
    before = fixed
    fixed = strip_self_intro(fixed, first_reply, asked_about_self)
    if fixed != before:
        fired.append("self_intro")
    before = fixed
    fixed = tidy_spacing(fixed)
    if fixed != before:
        fired.append("spacing")
    before = fixed
    fixed = drop_repeated_sentences(fixed)
    if fixed != before:
        fired.append("repeated")
    return fixed, fired


def guard_answer(pieces, history, question):
    """بيمشي الحارس على حتت الرد اللي اتجمّعت، وبيرجّع (النص، الفحوص)."""
    return apply_guard("".join(pieces).strip(), not history, wants_self_info(question))


_NORM = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي"})
_SOURCE_WORDS = ("مصدر", "مصادر", "لينك", "لينكات", "لينكه", "رابط", "روابط", "مصادرك")


def wants_sources(text):
    """هل المستخدم طلب المصدر أو اللينك صراحة؟ لو لأ، المصادر مش بتتعرض."""
    words = [w[2:] if w.startswith("ال") and len(w) > 3 else w
             for w in re.split(r"\W+", (text or "").translate(_NORM))]
    if not words:
        return False
    if any(word in _SOURCE_WORDS for word in words):
        return True
    return ("منين" in words or "فين" in words) and any(w.startswith("جبت") for w in words)
