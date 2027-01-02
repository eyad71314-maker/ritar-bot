"""حارس الردود: فحص واحد بيمشي على كل رد قبل ما يظهر للمستخدم.

كل فحص هنا مستقل، وبيرجّع النص بعد التصليح ومعاه اسمه لو اشتغل، عشان نقدر
نراجع بعدين أي فحص بيضرب أكتر من التاني. مفيش أي نداء للموديل هنا: كله شغل
نص محلي، مجاني وسريع.
"""

import re
import threading
import unicodedata
# بصمة النسخة: بتظهر في لوج التطبيق عشان نتأكد إن الكود اللي شغال هو اللي اترفع.
print("[emma:rg] build r48 a number ending a sentence is not a list item")
DIAG_ESCAPE = "\d"  # تحذير مقصود في اللوج: بيقول إن النسخة دي هي اللي شغالة

ARABIC = "\u0600-\u06FF\u0750-\u077F"
FOREIGN = "\u0370-\u03FF\u0400-\u04FF\u1E00-\u1EFF\u00C0-\u024F"
# حروف صينية/يابانية/كورية: مش من مفردات الطالب، ولما بتلزق في كلمة عربية
# بتبقى كلمة بايظة («على المدى的长» بدل «الطويل»).
CJK = "\u3000-\u303F\u3040-\u30FF\u3400-\u4DBF\u4E00-\u9FFF\uF900-\uFAFF\uAC00-\uD7AF"
# حروف من خطوط تانية خالص (عبري، أرمني، جورجي، هندي، تايلاندي…) اللي بتطلع غلط
# وسط كلام عربي. الموديل كتب «בדיוק» جوه جملة عربية مرة، والحارس ما كانش
# بيشيلها لأن قواعد CJK كانت بتشترط إنها تكون ملزوقة في كلمة عربية.
ALIEN = CJK + "\u0590-\u05FF\uFB1D-\uFB4F\u0530-\u058F\u10A0-\u10FF\u0900-\u0DFF\u0E00-\u0E7F\u1C80-\u1C8F"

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

# حروف عربية الشكل بس مش عربية: الفارسي والأوردو بيستخدموا نفس الشكل بحروف
# تانية (ی ک ہ ے)، والموديل ساعات بيسرّبها وسط كلمة عربية فتبان غلط مطبعي.
# بنرجّعها لحرفها العربي مهما كان موقعها، لأنها عمرها ما تكون صح في كلام مصري.
ARABIC_LOOKALIKES = {
    "\u067e": "ب",  # پ
    "\u0686": "ج",  # چ
    "\u0698": "ز",  # ژ
    "\u06a9": "ك",  # ک
    "\u06aa": "ك",  # ڪ
    "\u06ab": "ك",  # ګ
    "\u06af": "ك",  # گ
    "\u0679": "ت",  # ٹ
    "\u0688": "د",  # ڈ
    "\u0691": "ر",  # ڑ
    "\u06ba": "ن",  # ں
    "\u06c1": "ه",  # ہ
    "\u06be": "ه",  # ھ
    "\u06d5": "ه",  # ە
    "\u06c0": "ه",  # ۀ
    "\u06c3": "ة",  # ۃ
    "\u06cc": "ي",  # ی
    "\u06d2": "ي",  # ے
    "\u06d0": "ي",  # ې
    "\u06cd": "ي",  # ۍ
    "\u0671": "ا",  # ٱ
    "\u0672": "ا",  # ٲ
    "\u0673": "ا",  # ٳ
    "\u06a4": "ف",  # ڤ
    "\u06a8": "ق",  # ڨ
    "\u06c6": "و",  # ۆ
    "\u06c8": "و",  # ۈ
    "\u06f0": "٠", "\u06f1": "١", "\u06f2": "٢", "\u06f3": "٣", "\u06f4": "٤",
    "\u06f5": "٥", "\u06f6": "٦", "\u06f7": "٧", "\u06f8": "٨", "\u06f9": "٩",
}
_LOOKALIKE = re.compile("[%s]" % "".join(ARABIC_LOOKALIKES))


def fix_arabic_lookalikes(text):
    """بترجّع الحروف الفارسية/الأوردو اللي شكلها عربي لحرفها العربي."""
    if not text or not _LOOKALIKE.search(text):
        return text
    return _LOOKALIKE.sub(lambda m: ARABIC_LOOKALIKES[m.group(0)], text)


_RUN = re.compile("([%s]{1,6})(?=[%s])" % (FOREIGN, ARABIC))
_CJK_AFTER_ARABIC = re.compile("(?<=[%s])[%s]{1,6}" % (ARABIC, CJK))
_CJK_BEFORE_ARABIC = re.compile("[%s]{1,6}(?=[%s])" % (CJK, ARABIC))
_ALIEN_RUN = re.compile("[%s]+" % ALIEN)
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
    text = fix_arabic_lookalikes(text)
    if _HAS_ARABIC.search(text):
        # أي حرف من خط تاني وسط رد عربي بيتشال، ملزوق كان أو واقف لوحده
        text = _ALIEN_RUN.sub("", text)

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
    # مبنحطّش مسافة بعد الترقيم لو اللي بعده علامة تنسيق، وإلا التغليظ بيتكسر
    # وعلامات النجمة بتظهر للمستخدم زي ما هي.
    # مفيش مسافة قبل قوس أو علامة اقتباس بتقفل: «كده؟» مش «كده؟ »
    # ومفيش مسافة بين علامتين ورا بعض: «...» تفضل نقط كده، و«؟!» تفضل علامة
    # واحدة. القاعدة القديمة كانت بتحطّ مسافة بعد أي علامة، فـ«حلو...» كانت
    # تطلع «حلو. . .» و«خلاص؟!» كانت تطلع «خلاص؟ !».
    fixed = re.sub(r"([،.:!?؟؛…])(?=[^\s\d*•_`»)\]\-،.:!?؟؛…])", r"\1 ", fixed)
    # علامة الاقتباس اللي بتقفل (") كانت برّه الاستثناء، فـ«هنا؟"» كانت تطلع
    # «هنا؟ "». بنعدّ علامات الاقتباس: الفردية فاتحة والزوجية قافلة، والمسافة
    # اللي قبل القافلة بتتشال.
    out = []
    quotes = 0
    for char in fixed:
        if char == '"':
            quotes += 1
            if quotes % 2 == 0:
                while out and out[-1] in " \t":
                    out.pop()
        out.append(char)
    fixed = "".join(out)
    for opener, closer in (("(", ")"), ("[", "]"), ("«", "»"), ('"', '"')):
        if fixed.count(opener) > fixed.count(closer):
            fixed = fixed.rstrip() + closer
    fixed = re.sub(r"\n{3,}", "\n\n", fixed)
    return fixed


# كلمات بتتقال مرتين على قصد في المصري («خطوة خطوة»، «شوية شوية»)، فلو
# شيلنا التكرار بيروح معناها. اللي مش في القايمة بيتشال زي الأول.
_TWICE_ON_PURPOSE = frozenset((
    "خطوة", "خطوه", "جزء", "شوية", "شويه", "حبة", "حبه", "واحد", "نقطة", "نقطه",
    "كلمة", "كلمه", "ساعة", "ساعه", "يوم", "مرة", "مره", "قليل", "قليلة",
    "كبيرة", "صغيرة", "بالراحة", "بالراحه",
))


def _drop_repeat(match):
    """بيشيل الكلمة المتكررة، ويسيبها لو التكرار مقصود."""
    word = match.group(1)
    if word in _TWICE_ON_PURPOSE:
        return match.group(0)
    return word


def drop_repeated_sentences(text):
    """جملة اتكررت مرتين ورا بعض أو في نفس الرد، بنسيب واحدة بس."""
    if not text:
        return text
    # بنقسّم وبنسيب الفواصل زي ما هي (مسافات وأسطر جديدة)، عشان شكل الرد
    # ميتغيّرش: لو جمعنا الحتت بمسافة واحدة، كل سطر جديد في الرد بيتلزق في اللي
    # قبله والقوايم بتطلع كلام متواصل من غير أرقام ولا نقط.
    tokens = re.split(r"(?<=[.!?؟])(\s+)", text)
    seen = set()
    kept = []
    for token in tokens:
        if not token.strip():
            kept.append(token)
            continue
        key = re.sub(r"\s+", " ", token).strip()
        if len(key) < 12:
            kept.append(token)
            continue
        if key in seen:
            continue
        seen.add(key)
        kept.append(token)
    fixed = "".join(kept)
    fixed = re.sub(r"[ \t]{2,}", " ", fixed)
    fixed = re.sub(r"\n{3,}", "\n\n", fixed)
    # كلمة اتكررت ورا بعضها مرتين (غلطة كتابة)، إلا لو التكرار مقصود
    fixed = re.sub(r"\b(\S{3,})\s+\1\b", _drop_repeat, fixed)
    return fixed


_SELF_INTRO = re.compile(
    r"(?:أنا|انا)\s+(?:إيما|ايما)?\s*(?:مساعدة|مساعده)\s+ذكية\s*(?:،\s*و|،|و)?\s*")

# «مساعدة ذكية» ممنوعة في كلام إيما خالص (إياد طلب كده): التعريف بيبقى «أنا إيما».
# بنستبدل الجملة الافتتاحية بس، مش أي ورود في نص الرد، عشان ما نلخبطش معنى جملة.
_BANNED_INTRO = re.compile(
    r"^\s*(?:أنا|انا)\s+(?:إيما|ايما)?\s*[،,]?\s*(?:مساعدة|مساعده)\s+ذكية\s*[،,]?\s*")

# تعريف بصيغة «أنا إيما، ...»: في أول رد مسموح، وبعد كده بيتشال.
_SELF_INTRO_NAME = re.compile(
    r"^\s*(?:أنا|انا)\s+(?:إيما|ايما)\b[^.!?\n]{0,90}[.!?]\s*")


# التعريف في أول رد جملة ثابتة من التطبيق مش من الموديل: إياد طلب صيغة واحدة
# («أنا إيما»)، فبنكتبها بنفسنا بدل ما نسيب الموديل يخترع صيغة كل مرة.
# لفّ البدائل: البنك فيه أكتر من إجابة لنفس السؤال (تحية، شكر، اعتذار، نكتة)،
# ولو كل الزوار خدوا أول واحدة الصياغة بتبقى واحدة للكل وتبان جدول بحث.
_ROTATE_LOCK = threading.Lock()
_ROTATE_TURN = {}


def next_variant(slot, options):
    """بيختار البديل اللي دوره المرة دي، ويلف على الأول تاني بعد آخر واحد."""
    if not options:
        return ""
    if len(options) == 1:
        return options[0]
    with _ROTATE_LOCK:
        index = _ROTATE_TURN.get(slot, 0) % len(options)
        _ROTATE_TURN[slot] = index + 1
    return options[index]


def rotate_tied(slot, items):
    """بيختار واحد من إجابات محفوظة متعادلة، بالدور مش بالأول دايمًا."""
    if not items:
        return None
    if len(items) == 1:
        return items[0]
    return items[next_variant(slot, tuple(range(len(items))))]


INTRO_LINE = "أنا إيما، مساعدتك في المذاكرة."


def fix_intro_canonical(text, first_reply=False):
    """بيوحّد جملة التعريف في أول رد بس، ويسيب باقي الرد زي ما هو."""
    if not text or not first_reply:
        return text
    match = _SELF_INTRO_NAME.match(text)
    if not match:
        return text
    if text[:match.end()].strip() == INTRO_LINE:
        return text
    return INTRO_LINE + " " + text[match.end():].lstrip()


# رد التحية في أول جملة: التعريف بيتحط بعدها عشان الرد يبدأ برد التحية
_GREET_BACK = re.compile(
    r"^\s*(?:صباح النور|صباح الفل|صباح الخير|مساء النور|مساء الخير|"
    r"وعليكم السلام(?: ورحمة الله(?: وبركاته)?)?|"
    r"أهلاً بيك|أهلا بيك|أهلاً وسهلاً|أهلا وسهلا|أهلاً|أهلا|أهلين|هلا|هاي)"
    r"\s*[.،,!؟]?\s*")


def mostly_latin(text):
    """هل أغلب حروف النص لاتينية؟ (رد إنجليزي)."""
    letters = [char for char in (text or "") if char.isalpha()]
    if not letters:
        return False
    latin = sum(1 for char in letters if char.isascii())
    return latin * 10 >= len(letters) * 6


def ensure_intro(text, first_reply=False):
    """بيحط جملة التعريف في أول رد على تحية أو سؤال عنها لو الموديل نسيها.

    إياد طلب إنها تعرّف بنفسها مرة واحدة بس، وأول مسج لو كان تحية. الموديل
    كان بيسيب التعريف في تحيات زي «صباح الخير» وبيكتبه في «السلام عليكم»،
    فالصيغة الثابتة بقت بتتحط من التطبيق نفسه. لو الرد بيبدأ برد التحية،
    التعريف بييجي بعدها مش قبلها.
    """
    if not text or not first_reply:
        return text
    if mostly_latin(text):
        # رد إنجليزي: مفيش تعريف عربي يتلزق فيه
        return text
    if INTRO_LINE in text or "أنا إيما" in text or "انا ايما" in text:
        return text
    match = _GREET_BACK.match(text)
    if match:
        head = text[:match.end()].rstrip()
        rest = text[match.end():].lstrip()
        if head and head[-1] not in ".،,!؟":
            head += "."
        if not rest:
            return head + " " + INTRO_LINE
        return head + " " + INTRO_LINE + " " + rest
    return INTRO_LINE + " " + text


def fix_intro_name(text):
    """بتغيّر تعريف إيما الممنوع («أنا مساعدة ذكية») لصيغة «أنا إيما»."""
    if not text or not _BANNED_INTRO.match(text):
        return text
    return _BANNED_INTRO.sub("أنا إيما، ", text, count=1).replace("أنا إيما، ،", "أنا إيما، ")

# كلمات بتقول إن السؤال عن إيما نفسها، ساعتها التعريف مسموح
_ABOUT_SELF = ("اسمك", "إنتي مين", "انتي مين", "مين إنتي", "مين انتي", "بتعملي إيه",
               "بتعملي ايه", "بتعرفي تعملي", "عرفيني", "إنتي إيه", "انتي ايه",
               "عن نفسك", "بتشتغلي إيه")


# التعريف ممكن يجي مش في أول الرد («أهلاً بيك. أنا إيما، مساعدتك في المذاكرة. …»)،
# والقاعدة القديمة كانت بتشيله من الأول بس، فكان بيفضل في نص الرد.
_INTRO_ANYWHERE = re.compile(
    r"(?:أنا|انا)\s+(?:إيما|ايما)\s*[،,]?\s*مساعدتك\s+في\s+المذاكرة\s*[.!،,]?\s*")


def strip_self_intro(text, first_reply=False, asked_about_self=False):
    """بيشيل تعريف إيما بنفسها من أي رد مش أول رد ومش سؤال عنها.

    أول رد في المحادثة بيسيب التعريف زي ما هو (إياد عايزها تعرّف نفسها مرة
    واحدة بس في أول مسج)، وأي رد بعده بيتشال منه التعريف.
    """
    if not text or first_reply or asked_about_self:
        return text
    fixed = _SELF_INTRO.sub("", text, count=1)
    if fixed != text:
        return fixed.lstrip(" ،.")
    named = _SELF_INTRO_NAME.sub("", text, count=1)
    if named != text:
        return named.lstrip(" ،.")
    anywhere = _INTRO_ANYWHERE.sub("", text, count=1)
    if anywhere != text:
        anywhere = re.sub(r"[ \t]{2,}", " ", anywhere)
        anywhere = re.sub(r"[ \t]+([،,.!؟])", r"\1", anywhere)
        return anywhere
    return text


def wants_self_info(question):
    """هل المستخدم بيسأل عن إيما نفسها؟"""
    words = (question or "").strip()
    return any(key in words for key in _ABOUT_SELF)


_LINK_TAIL = re.compile(r"(?:https?://|www\.)\S+$")


def looks_truncated(text):
    """هل الرد باين إنه اتقطع في النص؟"""
    tail = (text or "").rstrip()
    if not tail:
        return False
    if tail[-1] in _END:
        return False
    # آخر حاجة في الرد مش حرف ولا رقم (إيموجي أو علامة أو قوس) = الرد كمّل عادي.
    # من غير السطر ده، أي رد بيخلص بإيموجي كان بيتحسب مقطوع، والتطبيق يعيد
    # توليده من الأول ويحرق طلب زيادة من حد جوجل اليومي.
    if not tail[-1].isalnum():
        return False
    # لينك في آخر الرد مش دليل على إن الرد اتقطع: رد كامل ممكن يكون اللينك بس.
    # من غير السطر ده، الرد اللي فيه لينك كان بيتحسب مقطوع، التطبيق يعيد
    # توليده ويحط للطالب «معلش، الرد اتقطع في النص» تحت رد سليم.
    if _LINK_TAIL.search(tail):
        return False
    # الردود القصيرة من غير نقطة طبيعية، فمش بنعتبرها مقطوعة
    return len(tail) >= 25


# علامة خفية بتمنع دالة فصل المعادلات في app.py من إنها تشيل علامة النقطة من أول
# السطر: هي بتشيل الأرقام والنقط اللي في أول السطر عشان المعادلات، وبكده القوايم
# كانت بتطلع سطور ملزوقة من غير أرقام ولا نقط. العلامة دي مش بتتشاف على الشاشة.
_LIST_SHIELD = "\u200c"
_BULLET_LINE = re.compile(r"^[ \t]*[-*+•][ \t]+(?=\S)", re.M)
_NUMBER_LINE = re.compile(r"^([ \t]*)(\d{1,2})([.)])[ \t]+(?=\S)", re.M)
_INLINE_BULLET = re.compile(r"(?<=[.:!?؟؛])[ \t]+(?:[*•]|-)[ \t]+")
# بندين متلزقين في سطر واحد وبينهم شرطة («... = 0 - لوغاريتم العدد ...»):
# الشرطة بعد رقم أو قوس وبعدها كلام عربي دي فاصل بند، مش علامة طرح.
_INLINE_DASH_ITEM = re.compile(r"(?<=[0-9A-Za-z\)\]])[ \t]+-[ \t]+(?=[\u0600-\u06FF])")
# سطر فيه أكتر من نقطة على نفس السطر: أول نقطة كانت بتتحوّل نقطة صح والباقي
# بيفضل نجوم باينة. بنقسّم السطر عند كل علامة، بس لو اللي بعدها كلام مش رقم -
# عشان «3 * 4 = 12» تفضل زي ما هي.
_INLINE_RUN = re.compile(r"[ \t]+[*•][ \t]+")


def split_inline_bullets(text):
    out = []
    for line in (text or "").split("\n"):
        parts = _INLINE_RUN.split(line)
        if len(parts) < 3 or any(part.strip()[:1].isdigit() for part in parts[1:]):
            out.append(line)
            continue
        head = parts[0].strip()
        if head:
            out.append(head)
        for part in parts[1:]:
            if part.strip():
                out.append(_LIST_SHIELD + "• " + part.strip())
    return "\n".join(out)
_EMPH_OPEN = re.compile(r"\*\*[ \t]+([^*\n]{1,80}?)\*\*")
_EMPH_CLOSE = re.compile(r"\*\*([^*\n]{1,80}?)[ \t]+\*\*")


def fix_emphasis(text):
    """بتصلّح مسافة جوه علامات التغليظ، عشان الكلمة تتغلّظ فعلًا بدل ما تطلع نجوم."""
    if not text:
        return text
    fixed = _EMPH_OPEN.sub(r"**\1**", text)
    fixed = _EMPH_CLOSE.sub(_close_bold, fixed)
    # علامات التغليظ كانت بتفضل ظاهرة للطالب («x - y = 2 **» و«الخطوة الأولى:**»)
    # لما علامات العزل حوالين النص العربي تفصل بين الفتح والقفل. النص هو المهم،
    # فالنجمتين بتتشالوا خالص.
    return fixed.replace("**", "")


def _close_bold(match):
    """بتحطّ المسافة بعد التغليظ بس لو مفيش مسافة أصلًا بعده."""
    rest = match.string[match.end():match.end() + 1]
    tail = "" if rest in ("", " ", "\n", "\t") else " "
    return "**" + match.group(1) + "**" + tail


def fix_lists(text):
    """بتخلّي القوايم تبان قوايم: كل نقطة في سطر لوحدها وعلامتها باينة."""
    if not text:
        return text
    text = split_inline_bullets(text)
    fixed = _INLINE_BULLET.sub("\n\n" + _LIST_SHIELD + "• ", text)
    fixed = _INLINE_DASH_ITEM.sub("\n\n" + _LIST_SHIELD + "• ", fixed)
    fixed = _BULLET_LINE.sub(_LIST_SHIELD + "• ", fixed)
    fixed = _NUMBER_LINE.sub(
        lambda m: m.group(1) + m.group(2) + _LIST_SHIELD + m.group(3) + " ", fixed)
    return fixed


_TABLE_DELIM_CELL = re.compile(r"^:?-{1,}:?$")
_TABLE_LOOSE = re.compile(r"^[:\-\s]+$")


def _table_cells(line):
    """بتفصل سطر جدول ماركداون لخلايا."""
    body = line.strip()
    if body.startswith("|"):
        body = body[1:]
    if body.endswith("|"):
        body = body[:-1]
    return [cell.strip() for cell in body.split("|")]


def _is_table_line(line):
    return line.strip().startswith("|") and line.count("|") >= 2


def _is_delim_row(line, strict=True):
    cells = [cell for cell in _table_cells(line) if cell]
    if not cells:
        return False
    if strict:
        return all(_TABLE_DELIM_CELL.match(cell) for cell in cells)
    return all(_TABLE_LOOSE.match(cell) and "-" in cell for cell in cells)


# علامات اتجاه مخفية (RLM/LRM/LRE…RLO) بتيجي قبل خطوط الجدول فبتخلي السطر
# مبيبدأش بـ | وده بيمنع التعرف على الجدول خالص. بتتشال من أول السطر.
_BIDI_LEAD = re.compile("^[\u200b\u200c\u200d\u200e\u200f\u061c\u2060\ufeff\u202a-\u202e\u2066-\u2069]+")


def strip_bidi_marks(text):
    """بتشيل علامات الاتجاه المخفية من أول كل سطر."""
    if not text:
        return text
    return "\n".join(_BIDI_LEAD.sub("", line) for line in text.split("\n"))


_HTML_BREAK = re.compile(r"<\s*br\s*/?\s*>", re.I)


def fix_html_breaks(text):
    """وسم <br> اللي الموديل بيحطه جوه الجدول بيتحوّل مسافة، وإلا الطالب بيقراه حرفيًا."""
    if not text or "<" not in text:
        return text
    return _HTML_BREAK.sub(" ", text)


def flatten_tables(text):
    """الجدول البايظ بيتحوّل سطور مقروءة، بدل ما الطالب يشوف خطوط | على الشاشة."""
    if not text or "|" not in text:
        return text
    lines = text.split("\n")
    out = []
    index = 0
    while index < len(lines):
        if not _is_table_line(lines[index]):
            out.append(lines[index])
            index += 1
            continue
        block = []
        while index < len(lines) and _is_table_line(lines[index]):
            block.append(lines[index])
            index += 1
        # الجدول الصح ماركداون برضه بيتفكّ: السطر اللي بعده في العرض بيحط
        # سطر فاضي بين كل صف، فالجدول بيتكسر والطالب بيشوف خطوط |.

        header = None
        rows = block
        if len(block) >= 2 and _is_delim_row(block[1], strict=False):
            header, rows = block[0], block[2:]
        if header:
            cells = [cell for cell in _table_cells(header) if cell]
            if cells:
                out.append(cells[0] + ": " + " — ".join(cells[1:]) if len(cells) > 1 else cells[0])
        for row in rows:
            if _is_delim_row(row, strict=False):
                continue
            cells = [cell for cell in _table_cells(row) if cell]
            if not cells:
                continue
            head, rest = cells[0], " — ".join(cells[1:])
            out.append(_LIST_SHIELD + "• " + (head + ": " + rest if rest else head))
    return "\n".join(out)


# أخطاء إملائية اتشافت فعلًا في ردود حقيقية، وكل واحدة ليها تصحيح واحد معروف.
# الجدول ده بيكبر مع كل جولة بيلاقي فيها خطأ جديد. مفيش تخمين هنا: الكلمة اللي
# مش في الجدول مبنلمسهاش خالص، عشان العامية المصرية وأي كلمة صح متتغيّرش.
# حروف عربية بس (من غير الترقيم) عشان حدود الكلمة تتحسب صح
_AR_LETTER = "\u0621-\u063a\u0641-\u064a\u0671-\u06d3"

_SPELLING = (
    ("رئا يوفقك", "ربنا يوفقك"),
    ("بالتفيق", "بالتوفيق"),
    ("هاذا", "هذا"),
    ("هاذه", "هذه"),
    ("لاكن", "لكن"),
    ("الأن", "الآن"),
    ("إنشاء الله", "إن شاء الله"),
    ("انشاء الله", "إن شاء الله"),
    ("تعل نتعرف", "تعالى نتعرف"),
    ("تعل نتكلم", "تعالى نتكلم"),
    ("تعل نشوف", "تعالى نشوف"),
    # «قد إأيه» طلعت في رد فيزياء حقيقي (المفروض: قد إيه)
    ("إأيه", "إيه"),
    # «هاذاكر» طلعت في رد مذاكرة (المفروض: هذاكر)
    ("هاذاكر", "هذاكر"),
    # «جدار سللوزي» و«السللوز» طلعت في رد أحياء عن الخلية النباتية
    # (المفروض: سليلوزي، السليلوز). التلاتة لازم يتكتبوا، لأن الأداة
    # مابتطابقش كلمة جواها «ال» ولا واخدة «ي» في آخرها.
    ("السللوز", "السليلوز"),
    ("سللوزي", "سليلوزي"),
    ("سللوز", "سليلوز"),
)


# كلمات ليها تصحيح بس في سياق معيّن: «الشرك» كلمة عربية صحيحة (الشرك بالله)،
# فبنصلّحها للشرح بس لما اللي بعدها يبقى حاجة دراسية.
_SPELLING_CONTEXT = (
    ("الشرك", "الشرح", ("الدرس", "الباب", "الوحدة", "المثال", "التمرين",
                        "النقطة", "الفكرة", "المسألة", "الفصل")),
    # «القوة المرتزقة على الجسم» طلعت في شرح قانون نيوتن التاني (الصح: المؤثرة).
    # «المرتزقة» كلمة حقيقية (mercenaries)، فالتصحيح مقصور على «القوة المرتزقة
    # على» بس، عشان «المرتزقة على الحدود» تفضل زي ما هي.
    ("القوة المرتزقة", "القوة المؤثرة", ("على", "علي")),
)


# «بتزيد ولا بتقتل» طلعت في رد فيزياء (المفروض: ولا بتقل). القاعدة مقصورة على
# التركيب ده بالظبط، عشان «قتل» كلمة حقيقية ومنفعش نغيّرها في أي سياق تاني.
_UP_DOWN_SLIP = re.compile(r"(?<=بتزيد ولا )بتقتل")


def _fix_context_spelling(text):
    fixed = _UP_DOWN_SLIP.sub("بتقل", text)
    for wrong, right, followers in _SPELLING_CONTEXT:
        follow = "|".join(followers)
        pattern = "(?<![%s])([وفبلك]?)%s(\\s+)((?:ف|و|ب|ل)?)(%s)(?![%s])" % (
            _AR_LETTER, re.escape(wrong), follow, _AR_LETTER)
        fixed = re.sub(
            pattern,
            lambda m: m.group(1) + right + m.group(2) + m.group(3) + m.group(4),
            fixed)
    return fixed


# كلمات ربط بالفصحى بتخلّي الرد يبان متكلّف وسط كلام بالمصري. الجدول ده
# عبارة عن قايمة قصيرة، وبيتطابق على الكلمة أو العبارة كاملة بس (مش جوه كلمة
# تانية)، زي جدول الأخطاء الإملائية.
_DIALECT = (
    ("أهلاً بك", "أهلاً بيك"),
    ("أهلا بك", "أهلاً بيك"),
    ("وليس", "ومش"),
    ("معاً", "مع بعض"),
    ("معًا", "مع بعض"),
    ("أيضاً", "كمان"),
    ("أيضًا", "كمان"),
)
# ملاحظة: «ليس» و«كذلك» و«لذا» و«حيث إن» و«إلا أن» ما اتحولوش عن قصد. تحويلهم
# بيسيب الجملة نص فصحى ونص مصري («مش هناك فرق»، «كمان يجب مراعاة») وده أوحش
# من الفصحى نفسها.


# الكلمة اللي بين علامتي تنصيص المستخدم بيسأل عنها بنفسه، فمينفعش نغيّرها.
# («إيه معنى كلمة أيضاً؟» كان الرد بيقول: كلمة «كمان» معناها…)
_DIALECT_QUOTED = re.compile(
    r"«[^»\n]{0,120}»|\"[^\"\n]{0,120}\"|“[^”\n]{0,120}”|'[^'\n]{0,120}'")


def fix_dialect(text):
    """بتحوّل كلمات ربط فصحى قليلة للمصري، من غير ما تلمس أي كلمة تانية."""
    if not text:
        return text
    held = []

    def hold(match):
        held.append(match.group(0))
        return "\u0001%d\u0001" % (len(held) - 1)

    fixed = _DIALECT_QUOTED.sub(hold, text)
    for wrong, right in _DIALECT:
        pattern = "(?<![%s])%s(?![%s])" % (_AR_LETTER, re.escape(wrong), _AR_LETTER)
        fixed = re.sub(pattern, right, fixed)
    for index, span in enumerate(held):
        fixed = fixed.replace("\u0001%d\u0001" % index, span)
    return fixed


def fix_spelling(text):
    """بتصلّح الأخطاء الإملائية المعروفة بس، من غير ما تلمس أي كلمة تانية."""
    if not text:
        return text
    fixed = text
    for wrong, right in _SPELLING:
        # السوابق اللي بتتلزق في أول الكلمة (و، ف، ب، ل، ك) بتفضل زي ما هي
        pattern = "(?<![%s])([وفبلك]?)%s(?![%s])" % (_AR_LETTER, re.escape(wrong), _AR_LETTER)
        fixed = re.sub(pattern, lambda m: m.group(1) + right, fixed)
    return _fix_context_spelling(fixed)


# الكلام اللي بيكسّر عرض المعادلات: علامة دولار زيادة بتخلّي الصفحة تحاول
# تعرض باقي الرد كله كمعادلة وتفشل، فتطلع حمرا وبلاتكس خام. بنشيل الدولارات
# الزيادة وبنسيب المعادلة السليمة بين $$...$$ زي ما هي.
_PAIRED_MATH = re.compile(r"\$\$[^$\n]{1,300}\$\$")
# اللي بيكسر الرسم جوه معادلة: حروف عربي أو أوامر \text وأخواتها.
_MATH_RISKY = re.compile(r"[\u0621-\u064A]|\\text|\\mathrm|\\mathbf")
_LATEX_SYMBOLS = (
    # الأسهم
    ("\\rightarrow", "→"), ("\\to", "→"), ("\\leftarrow", "←"),
    ("\\leftrightarrow", "↔"), ("\\Rightarrow", "⇒"), ("\\Leftarrow", "⇐"),
    ("\\Leftrightarrow", "⇔"), ("\\rightleftharpoons", "⇌"),
    ("\\uparrow", "↑"), ("\\downarrow", "↓"),
    # الحروف اليونانية
    ("\\alpha", "α"), ("\\beta", "β"), ("\\gamma", "γ"), ("\\Gamma", "Γ"),
    ("\\delta", "δ"), ("\\Delta", "Δ"), ("\\epsilon", "ε"),
    ("\\theta", "θ"), ("\\Theta", "Θ"), ("\\lambda", "λ"), ("\\Lambda", "Λ"),
    ("\\mu", "μ"), ("\\nu", "ν"), ("\\pi", "π"), ("\\Pi", "Π"),
    ("\\rho", "ρ"), ("\\sigma", "σ"), ("\\Sigma", "Σ"), ("\\tau", "τ"),
    ("\\phi", "φ"), ("\\Phi", "Φ"), ("\\psi", "ψ"), ("\\omega", "ω"),
    ("\\Omega", "Ω"),
    # العمليات والعلاقات
    ("\\times", "×"), ("\\div", "÷"), ("\\cdot", "·"), ("\\pm", "±"),
    ("\\mp", "∓"), ("\\approx", "≈"), ("\\neq", "≠"), ("\\ne", "≠"),
    ("\\leq", "≤"), ("\\le", "≤"), ("\\geq", "≥"), ("\\ge", "≥"),
    ("\\equiv", "≡"), ("\\propto", "∝"), ("\\sim", "∼"),
    ("^{\\circ}", "°"), ("^\\circ", "°"),
    ("\\degree", "°"), ("\\circ", "°"), ("\\infty", "∞"),
    ("\\angle", "∠"), ("\\perp", "⊥"), ("\\parallel", "∥"),
    ("\\therefore", "∴"), ("\\because", "∵"), ("\\int", "∫"),
    ("\\sum", "Σ"), ("\\sqrt", "√"),
    ("\\left", ""), ("\\right", ""), ("\\displaystyle", ""),
    # دوال الرياضة: كانت بتتشال بالكامل، فالطالب يشوف «(30°) = 0.5» من غير sin
    ("\\sinh", "sinh"), ("\\cosh", "cosh"), ("\\tanh", "tanh"),
    ("\\sin", "sin"), ("\\cos", "cos"), ("\\tan", "tan"),
    ("\\cot", "cot"), ("\\sec", "sec"), ("\\csc", "csc"),
    ("\\log", "log"), ("\\ln", "ln"), ("\\lim", "lim"),
    ("\\max", "max"), ("\\min", "min"), ("\\exp", "exp"),
    ("\\det", "det"),
    ("\\%", "%"), ("\\&", "&"), ("\\#", "#"),
)
# أي أمر لاتكس فضل بعد الترتيب بيتشال بالكامل، عشان ما يوصلش للطالب كلمة
# إنجليزي غريبة وسط المعادلة زي «arrow» أو «alpha».
_LATEX_LEFTOVER = re.compile(r"\\[A-Za-z]{2,}(?![A-Za-z])")
_SUPERS = {"0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴", "5": "⁵",
           "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹", "+": "⁺", "-": "⁻", "n": "ⁿ"}
_SUBS = {"0": "₀", "1": "₁", "2": "₂", "3": "₃", "4": "₄", "5": "₅",
         "6": "₆", "7": "₇", "8": "₈", "9": "₉", "n": "ₙ"}
# الأس اللي فيه أكتر من رمز لازم يكون بين قوسين {}. من غير قوسين الأس رمز
# واحد بس (واخد معاه إشارة لو فيه)، وإلا «b^2-4ac» كان بيتحوّل لـ «b²⁻⁴ac»:
# الناقص ٤ بيتحسب جزء من الأس، والمعادلة تطلع غلط على الشاشة. الأُسفل بيفضل
# زي ما هو لأن الصيغ الكيميائية بتتكتب من غير قوسين (C_6H_12O_6).
_SUPER_RUN = re.compile(r"\^\{([0-9+\-n]{1,6})\}|\^([+\-]?[0-9n])")
# الأُسفل بيتحوّل بعد حرف واحد واقف لوحده (a_1، C_6H_12O_6)، مش بعد كلمة
# إنجليزي طويلة زي user_name: الـ _n هناك جزء من الاسم مش أُسفل.
_SUB_RUN = re.compile(r"(?<![A-Za-z])([A-Za-z])_\{?([0-9n]{1,3})\}?")
# الأُسفل بين قوسين { } علامة رياضة أكيدة، فبيتحوّل حتى بعد كلمة (log_{10}).
_SUB_BRACED = re.compile(r"_\{([0-9n]{1,6})\}")
# أُسفل بين قوسين ومش أرقام (lim_{x → 0}): بنشيل القوسين ونحط المحتوى بين قوسين
# عاديين، أحسن من إن علامات لاتكس تفضل ظاهرة للطالب.
_SUB_TEXT = re.compile(r"_\{([^{}]{1,20})\}")
# أس فيه كلمة أو دالة جوه الأقواس (b^{log_b(x)}، e^{iπ}): مش أرقام فمفيش شكل
# أُس علوي ليه، وكان بيطلع للطالب بأقواس لاتكس زي ما هو.
_SUPER_TEXT = re.compile(r"\^\{([^{}]{1,20})\}")
# شحنة فوق الرمز بالعلامة العادية: ^+ و ^-
_CHARGE = re.compile(r"\^([+\-])(?![0-9])")
_TEXT_WRAP = re.compile(r"\\(?:text|mathrm|mathbf|mathit)\{([^{}]{1,60})\}")
# علامات فوق الحرف (متجه، خط، قبعة): الحرف هو المهم، والعلامة كانت بتضيع الحرف
# كله معاها فيطلع «{F}» بدل F.
_ACCENT_WRAP = re.compile(
    r"\\(?:vec|overrightarrow|bar|overline|hat|widehat|tilde|dot|ddot)"
    r"\{([^{}]{1,20})\}")
# سهم التفاعل بشرط فوقه: «\xrightarrow{\Delta}». الأمر ده مش في قايمة الرموز،
# فكان بيتشال كله ويفضل القوسين والمحتوى: الطالب بيقرا «{Δ}» مكان السهم.
_XARROW = re.compile(r"\\(xrightarrow|xleftarrow|xrightleftharpoons)\s*\{([^{}]{1,20})\}")
# الردود اللي اتخزنت قبل الإصلح فيها «{Δ}» لوحدها مكان السهم.
_BARE_HEAT = re.compile(r"\{\s*\\?(?:Delta|delta|Δ)\s*\}")
_SQRT = re.compile(r"\\sqrt\{([^{}]{1,40})\}")
# الموديل ساعات بيكسر أمر لاتكس على سطرين (باك سلاش في آخر سطر وfrac في اللي
# بعده)، فبيوصل للطالب «x = \\» وبعده «frac{...}». بنلزق الأمر قبل أي تحويل.
_SPLIT_COMMAND = re.compile(
    r"\\[ \t]*\n?[ \t]*(?=(?:frac|sqrt|text|mathrm|mathbf|mathit|times|div|cdot|pm|mp"
    r"|approx|leq|geq|neq|left|right|alpha|beta|theta|lambda|mu|Delta|delta|omega|infty)\b)")
_FRAC = re.compile(r"\\frac\{([^{}]{1,40})\}\{([^{}]{1,40})\}")
# أوامر المسافات في لاتكس (باك سلاش ومسافة، أو \, أو \quad) بتفضل باك سلاش
# ظاهر في الرد لو سيبناها، وبتطلع للطالب كأنها غلطة مطبعية وسط المعادلة.
_LATEX_SPACES = re.compile(r"\\[ ,;:!]|\\(?:quad|qquad)(?![a-zA-Z])")


def fix_math_text(text):
    """بتشيل علامات الدولار الزيادة وبتترجم أوامر لاتكس الشائعة لرموز مفهومة."""
    if not text or not any(mark in text for mark in ("$", "\\", "^", "_", "{")):
        return text
    keep = []

    def hold(match):
        keep.append(match.group(0))
        return "\u0000%d\u0000" % (len(keep) - 1)

    # المعادلة بين $$...$$ بتتساب زي ما هي عشان الصفحة ترسمها، لكن لو جواها
    # عربي أو \text الصفحة بتفشل وتطلع المعادلة خام وأحمر مع بقية الفقرة.
    # في الحالة دي بنشيل العلامتين وبنسيب المحتوى يعدي على نفس التحويل.
    # المعادلة بين $$...$$ كانت بتتساب للصفحة ترسمها، لكن الرسم بيتكسر (عربي
    # جوه المعادلة، أو علامات عزل حوالين المعادلة) فبتطلع الفقرة كلها خام
    # وأحمر. بنحوّلها لنص مقروء زي باقي المعادلات.
    fixed = _PAIRED_MATH.sub(lambda m: " " + m.group(0)[2:-2].strip() + " ", text)
    fixed = _SPLIT_COMMAND.sub("\\\\", fixed)
    fixed = _TEXT_WRAP.sub(lambda m: m.group(1), fixed)
    fixed = _ACCENT_WRAP.sub(lambda m: m.group(1), fixed)
    # سهم عليه شرط: بنحوّله لسهم حقيقي، والشرط بيتحط جنبه بدل ما يتشال.
    def _arrow(match):
        label = match.group(2)
        for word, symbol in _LATEX_SYMBOLS:
            label = label.replace(word, symbol)
        arrow = "←" if match.group(1) == "xleftarrow" else "→"
        # شرط الحرارة بيتكتب بالكلام: «→ (حرارة)» أوضح لطالب من «→Δ»
        if label in ("Δ", "δ"):
            return arrow + " (حرارة)"
        return arrow + (label if len(label) <= 2 else "(" + label + ")")

    fixed = _XARROW.sub(_arrow, fixed)
    fixed = _BARE_HEAT.sub("→ (حرارة)", fixed)
    # الترتيب مهم: جوه الكسر ممكن يكون جذر أو text. لو الكسر اتحوّل الأول،
    # الأقواس اللي جوه الجذر بتخلي النمط ما يطابقش ويفضل «frac» ظاهر للطالب.
    # فبنفك اللي جوه الأول، وبنكرر مرتين عشان التراكب الأعمق.
    # الأس بيتحوّل الأول: «b^{2}» جوه الكسر بيمنع نمط الكسر والجذر من إنه يطابق،
    # فالقانون العام كان بيطلع للطالب «{-b ± √(b² - 4ac)}{2a» من غير قسمة.
    fixed = _SUPER_RUN.sub(
        lambda m: "".join(_SUPERS.get(ch, ch) for ch in (m.group(1) or m.group(2))), fixed)
    for _ in range(2):
        fixed = _SQRT.sub(lambda m: "√(" + m.group(1) + ")", fixed)
        fixed = _FRAC.sub(lambda m: "(" + m.group(1) + ")/(" + m.group(2) + ")", fixed)
    fixed = _LATEX_SPACES.sub(" ", fixed)
    fixed = _SUB_RUN.sub(
        lambda m: m.group(1) + "".join(_SUBS.get(ch, ch) for ch in m.group(2)), fixed)
    fixed = _SUB_BRACED.sub(
        lambda m: "".join(_SUBS.get(ch, ch) for ch in m.group(1)), fixed)
    fixed = _SUB_TEXT.sub(lambda m: "(" + m.group(1) + ")", fixed)
    fixed = _SUPER_TEXT.sub(lambda m: "^(" + m.group(1) + ")", fixed)
    # شحنة الأيون: «H^+» و«SO₄^-» كانت بتطلع بالعلامة ^ ظاهرة.
    fixed = _CHARGE.sub(lambda m: _SUPERS.get(m.group(1), m.group(1)), fixed)
    # الأوامر الأطول الأول: \rightarrow لازم يتترجم قبل \right، وإلا يفضل
    # «arrow» لوحده في نص المعادلة.
    for word, symbol in sorted(_LATEX_SYMBOLS, key=lambda pair: len(pair[0]), reverse=True):
        fixed = fixed.replace(word, symbol)
    fixed = _LATEX_LEFTOVER.sub("", fixed)
    fixed = fixed.replace("\\\\", " ")
    fixed = fixed.replace("$", "")
    for index, span in enumerate(keep):
        fixed = fixed.replace("\u0000%d\u0000" % index, span)
    return fixed


# ألقاب النداء اللي ممنوعة في شخصية إيما. الموديل بيرجّعها لما المستخدم يطلب
# لهجة معيّنة، فبنشيلها هنا عشان القاعدة تتحقق مهما كانت اللهجة.
_BANNED_ADDRESS = ("يا غالي", "يا صاحبي", "يا باشا", "يا زميلي", "يا فندم", "يا عم",
                    "يا بطل", "يا نجم", "يا إنت", "يا أنت", "يا انت",
                    # اسم المالك ممنوع يتحوّل لنداء للمستخدم في أي مكان في الرد،
                    # مش بس في أوله: «خلينا نحل المعادلة دي يا إياد خطوة خطوة»
                    # كانت بتعدّي لأن قاعدة النداء محتاجة علامة ترقيم بعد الاسم.
                    "يا إياد عثمان", "يا إياد", "يا اياد", "يا Eyad", "يا eyad")


# نداء المستخدم بأي اسم ممنوع خالص (إياد). بنشيل «يا <كلمة>» في أي مكان،
# ما عدا كام عبارة مش نداء أصلاً زي «يا ترى» و«يا رب».
_VOCATIVE = re.compile(r"(?<![\u0621-\u064A])يا\s+([\u0621-\u064A]{2,})(?=\s*[،,!.؟]|\s*$)")
_NOT_A_VOCATIVE = frozenset(("ترى", "رب", "الله", "سلام", "ناس", "جماعة", "جدعان", "ولاد"))


def strip_leading_vocative(text):
    """بتشيل أي نداء باسم من الرد كله، وتسيب «يا ترى» و«يا رب» زي ما هما."""
    if not text or "يا" not in text:
        return text

    def _drop(match):
        return "" if match.group(1) not in _NOT_A_VOCATIVE else match.group(0)

    fixed = _VOCATIVE.sub(_drop, text)
    if fixed == text:
        return text
    fixed = re.sub(r"[ \t]{2,}", " ", fixed)
    fixed = re.sub(r"[ \t]+([،,.!؟])", r"\1", fixed)
    fixed = re.sub(r"([،,])(\s*[،,])+", r"\1", fixed)
    fixed = re.sub(r"^[\s،,]+", "", fixed)
    return fixed.rstrip()


def fix_address(text):
    """بتشيل ألقاب النداء الممنوعة من أول الرد أو من وسطه."""
    if not text:
        return text
    fixed = text
    removed = False
    for phrase in _BANNED_ADDRESS:
        pattern = "(?<![%s])%s(?![%s])" % (_AR_LETTER, re.escape(phrase), _AR_LETTER)
        fixed, count = re.subn(pattern, "", fixed)
        if count:
            removed = True
    if not removed:
        return text
    fixed = re.sub(r"[ \t]{2,}", " ", fixed)
    fixed = re.sub(r"[ \t]+([،,.!؟])", r"\1", fixed)
    fixed = re.sub(r"([،,])(\s*[،,])+", r"\1", fixed)
    fixed = re.sub(r"^[\s،,]+", "", fixed)
    return fixed


# الموديل ساعات بيكتب المعادلة على سطرين: «Δ» لوحده و«= b² - 4ac» في اللي بعده،
# أو سطر طويل بيتقطع في نصه. الصفحة بترسم كل سطر فقرة لوحده، فالطالب يشوف
# المعادلة مقطوعة. بنلزق السطرين تاني لو الأول معادلة والتاني مكمّل ليها.
_FORMULA_TAIL = re.compile(
    r"[=±∓√+\-−×÷·*/^<>≤≥≠≈∞Δπ∫Σ()\[\]0-9²³⁴⁵⁶⁷⁸⁹][ \t]*$")
_FORMULA_HEAD = re.compile(
    r"^[ \t]*(?:[=±∓√+\-−×÷·*/^<>≤≥≠≈∞Δπ∫Σ)\]}]|\\)")
_ARABIC_ANY = re.compile(r"[\u0621-\u064A]")
# سطر معادلة بيخلص بعملية (· × ÷ + = -) أكيد لسه مكمّل، والسطر اللي بعده ممكن
# يبدأ بحرف لاتيني عادي زي «y) = log» أو بـ «_» زي «_b(x)». من غير القاعدتين
# دول، معادلة اللوغاريتم كانت بتطلع على الشاشة تلات سطور مقطوعة.
_OPEN_TAIL = re.compile(r"[=±∓+\-−×÷·*/^<>≤≥≠≈(]\s*$")
_LATIN_HEAD = re.compile(r"^\s*[A-Za-z0-9(]")
_CONT_HEAD = re.compile(r"^\s*[)\]} _]".replace(" ", ""))
_FUNC_TAIL = re.compile(r"(?:log|ln|sin|cos|tan|lim|max|min)\s*$")


# بند قايمة بشرطة («- log_b(1) = 0») كان بيتلزق بالسطر اللي قبله على إنه
# تكملة معادلة، فالبندين يبقوا سطر واحد والشرطة تطلع في آخر السطر.
_DASH_BULLET = re.compile(r"^\s*-\s+[A-Za-z\u0600-\u06FF]")


def join_split_formulas(text):
    """بتلزق سطر معادلة مقطوع بالسطر اللي بعده، ولو بينهم سطر فاضي كمان."""
    if not text or "\n" not in text:
        return text
    lines = text.split("\n")
    out = []
    for line in lines:
        if not line.strip():
            out.append(line)
            continue
        # آخر سطر فيه كلام، مش آخر عنصر في اللستة: المعادلة بتتقطع بسطر فاضي
        # بينها وبين التكملة، فبنشيل الفاضي وقت اللزق.
        idx = None
        for k in range(len(out) - 1, -1, -1):
            if out[k].strip():
                idx = k
                break
        bullet_line = False
        if idx is not None:
            prev_head = out[idx].strip()
            # بند بشرطة («- log_b(1) = 0») مش تكملة معادلة: علامته حرف مش رقم،
            # والسطر اللي قبله مش معادلة ناقصة. التكملة الحقيقية («- 4ac»،
            # أو «y = 3x» وبعدها «- x = 1») بتفضل تتلزق.
            bullet_line = bool(
                _DASH_BULLET.match(line) and "=" in line
                and (prev_head.endswith(":") or "=" not in prev_head
                     or prev_head.startswith(("\u2022", "\u200c"))
                     or bool(_DASH_BULLET.match(prev_head))))
        if idx is not None and not bullet_line:
            prev = out[idx]
            head = prev.strip()
            open_tail = bool(_OPEN_TAIL.search(head))
            keeps_going = bool(_CONT_HEAD.match(line) and _FUNC_TAIL.search(head))
            both_whole = "=" in head and "=" in line
            if (head and not both_whole and not _ARABIC_ANY.search(head)
                    and (_FORMULA_TAIL.search(head) or open_tail or keeps_going)
                    and (_FORMULA_HEAD.match(line) or _LATIN_HEAD.match(line)
                         or keeps_going)):
                last = prev.rstrip()[-1:]
                glued = last in "√([{^/*" or (last.isalpha() and line.lstrip().startswith("_"))
                del out[idx + 1:]
                out[idx] = prev.rstrip() + ("" if glued else " ") + line.strip()
                continue
        out.append(line)
    return "\n".join(out)


_SUB_DIGITS = str.maketrans("0123456789", "\u2080\u2081\u2082\u2083\u2084\u2085\u2086\u2087\u2088\u2089")
_SUBSCRIPT = re.compile(r"(?<=[A-Za-z0-9)\]])(_\{?(\d{1,2})\}?)(?![A-Za-z0-9_])")


def fix_subscripts(text):
    """بيحوّل الكتابة بالشرطة السفلية (CaCO_3) لأسفل حقيقي (CaCO₃).

    الموديل بيكتب المعادلات الكيميائية بـ«_3» و«_2»، والطالب بيشوفها كده
    على الشاشة بدل ما تبان أسفل الرمز.
    """
    if not text or "_" not in text:
        return text
    out = []
    for index, part in enumerate(text.split("`")):
        if index % 2:
            out.append(part)
        else:
            out.append(_SUBSCRIPT.sub(lambda m: m.group(2).translate(_SUB_DIGITS), part))
    return "`".join(out)


_CHECKS = (
    ("script_mixing", lambda text, first, about: fix_script_mixing(text)),
    ("math_text", lambda text, first, about: fix_math_text(text)),
    ("subscripts", lambda text, first, about: fix_subscripts(text)),
    ("split_formula", lambda text, first, about: join_split_formulas(text)),
    ("address", lambda text, first, about: fix_address(text)),
    ("spelling", lambda text, first, about: fix_spelling(text)),
    ("stray_latin", lambda text, first, about: drop_stray_latin(text)),
    ("dialect", lambda text, first, about: fix_dialect(text)),
    ("emphasis", lambda text, first, about: fix_emphasis(text)),
    ("bidi_marks", lambda text, first, about: strip_bidi_marks(text)),
    ("html_break", lambda text, first, about: fix_html_breaks(text)),
    ("tables", lambda text, first, about: flatten_tables(text)),
    ("lists", lambda text, first, about: fix_lists(text)),
    ("intro_name", lambda text, first, about: fix_intro_name(text)),
    ("intro_canonical", lambda text, first, about: fix_intro_canonical(text, first)),
    ("self_intro", lambda text, first, about: strip_self_intro(text, first, about)),
    ("math_letters", lambda text, first, about: fix_math_letters(text)),
    ("number_space", lambda text, first, about: fix_number_spacing(text)),
    ("spacing", lambda text, first, about: tidy_spacing(text)),
    ("repeated", lambda text, first, about: drop_repeated_sentences(text)),
    ("leading_vocative", lambda text, first, about: strip_leading_vocative(text)),
)



# الحروف والأرقام الرياضية الزخرفية (𝑛 𝑚 𝑀 𝑑 𝑉) الخط بتاع التطبيق بيرسمها
# حروف مقطّعة أو مربعات، فبنرجّعها حروف عادية قبل العرض.
_MATH_ALNUM = re.compile("[\U0001D400-\U0001D7FF]")


def fix_math_letters(text):
    """بترجّع الحروف الرياضية الزخرفية لحروف عادية."""
    if not text or not _MATH_ALNUM.search(text):
        return text
    return _MATH_ALNUM.sub(lambda m: unicodedata.normalize("NFKC", m.group(0)), text)


# رقم ملزوق في كلمة عربية أو العكس («الـ80جرام»، «بيساووا2مول») بيتقري غلط،
# والمسافة بينهم بتخلي السطر يتقري صح في الاتجاهين.
_DIGIT_BESIDE_ARABIC = re.compile(
    r"(?<=[\u0621-\u064A\u0640])(?=[0-9\u0660-\u0669])|(?<=[0-9\u0660-\u0669])(?=[\u0621-\u064A])")


# كلمة إنجليزي ملزوقة في كلمة عربي («الاستنتاجand») بتتقرا كلمة واحدة بايظة.
# واو العطف بتلزق في الكلمة اللي بعدها («وAB») وده صح، فمش بنحط مسافة بعدها.
_LATIN_BESIDE_ARABIC = re.compile(
    r"(?<=[\u0621-\u064A\u0640])(?<![و])(?=[A-Za-z])|(?<=[A-Za-z])(?=[\u0621-\u064A])")
# أدوات إنجليزي سايبة وسط جملة عربي: بتتشال خالص بدل ما تتحوّل لكلمة غريبة.
_STRAY_ENGLISH = re.compile(r"(?<=[\u0621-\u064A])\s+(and|or|the|is|are|to|of)\s+")
_STRAY_MAP = {"and": "و", "or": "أو "}
# أداة إنجليزي ملزوقة في كلمة عربي من غير مسافة: بتتشال زي ما هي.
_GLUED_ENGLISH = re.compile(r"(?<=[\u0621-\u064A])(?:and|or|the)(?=\s|$|[\u060C.،])")


def fix_number_spacing(text):
    """بتحط مسافة بين الرقم أو الحرف اللاتيني والكلمة العربية الملزوقين."""
    if not text:
        return text
    fixed = _DIGIT_BESIDE_ARABIC.sub(" ", text)
    fixed = _LATIN_BESIDE_ARABIC.sub(" ", fixed)
    fixed = _GLUED_ENGLISH.sub("", fixed)
    return _STRAY_ENGLISH.sub(_stray_repl, fixed)


def _stray_repl(match):
    """and بتبقى واو العطف، أو بتبقى «أو»، وباقي الأدوات بتتشال."""
    word = match.group(1)
    following = match.string[match.end():match.end() + 1]
    if word == "and":
        return " " if following == "و" else " و"
    if word == "or":
        return " أو "
    return " "


# ===== الكلمة اللاتيني الشاردة وسط كلام عربي =====
# «الكلور ophyll»: الموديل بيقصّ كلمة إنجليزي أو بيسيب جزء منها وسط جملة عربي،
# فالطالب بيقرا كلمة مكسورة. القاعدة بتشيل الجزء الشارد، وبنسيب اللي الطالب
# محتاج يشوفه بالإنجليزي: المصطلحات اللي في القايمة تحت، والاختصارات القصيرة
# (Rh، AB)، والكلمة اللي لوحدها جوه قوسين (يعني ترجمة)، وأي حاجة جوه معادلة،
# وأي إجابة فيها جملة إنجليزي كاملة (درس إنجليزي).
_STRAY_ALLOW = frozenset((
    # ملفات وبرامج وخدمات
    "pdf", "word", "excel", "powerpoint", "python", "google", "whatsapp",
    "telegram", "youtube", "sql", "ssd", "usb", "html", "url", "ai",
    # مواد ومصطلحات علمية (بتظهر بالإنجليزي في إجابات الأحياء والكيمياء)
    "dna", "rna", "atp", "nadph", "ph", "oh", "bmi",
    "mitochondria", "ribosomes", "chlorophyll", "chloroplast",
    # وحدات
    "kg", "cm", "mm", "ml", "gb", "mb", "km", "nm", "ms", "hz", "mol",
    "ram", "rom", "cpu", "gpu",
))
_STRAY_TOKEN = re.compile(r"[A-Za-z][A-Za-z0-9'’\-]*")
_STRAY_LATIN_RUN = re.compile(r"[A-Za-z][A-Za-z0-9'’\-]* [A-Za-z][A-Za-z0-9'’\-]*")
_STRAY_SKIP = " \t\u200f\u200e()[]{}«»،,.:;؟!-\"'"
_STRAY_MATH = set("0123456789٠١٢٣٤٥٦٧٨٩=+-−×÷·*/^<>≤≥≠≈±√²³¹⁰⁴⁵⁶⁷⁸⁹"
                  "₀₁₂₃₄₅₆₇₈₉_()[]{}%$")


def _stray_arabic_before(line, index):
    j = index - 1
    while j >= 0 and line[j] in _STRAY_SKIP:
        j -= 1
    return j >= 0 and _ARABIC_ANY.match(line[j]) is not None


def _stray_arabic_after(line, index):
    j = index
    while j < len(line) and line[j] in _STRAY_SKIP:
        j += 1
    return j < len(line) and _ARABIC_ANY.match(line[j]) is not None


def _stray_alone_in_parens(line, start, end):
    left = start - 1
    while left >= 0 and line[left] in " \t":
        left -= 1
    right = end
    while right < len(line) and line[right] in " \t":
        right += 1
    return (left >= 0 and line[left] == "("
            and right < len(line) and line[right] == ")")


def drop_stray_latin(text):
    """بتشيل كلمة لاتيني مكسورة وسط جملة عربي، وبس.

    لو الإجابة فيها أكتر من كلمة لاتيني واحدة (زي سؤال إنجليزي بيتكلم عن
    «make» و«do»)، يبقى اللاتيني جزء من الموضوع ومش بنلمسه خالص.
    """
    if not text or _STRAY_LATIN_RUN.search(text):
        return text
    words = {m.group(0).lower() for m in _STRAY_TOKEN.finditer(text)
             if len(re.sub(r"[^A-Za-z]", "", m.group(0))) >= 2}
    if len(words) > 1:
        return text
    out = []
    for line in text.split("\n"):
        if not _ARABIC_ANY.search(line):
            out.append(line)
            continue
        spans = []
        for match in _STRAY_TOKEN.finditer(line):
            token = match.group(0)
            letters = re.sub(r"[^A-Za-z]", "", token)
            if len(letters) < 2 or token.lower() in _STRAY_ALLOW:
                continue
            if token[0].isupper() and len(letters) <= 4:
                continue
            if _stray_alone_in_parens(line, match.start(), match.end()):
                continue
            before = line[match.start() - 1] if match.start() else ""
            after = line[match.end()] if match.end() < len(line) else ""
            if before in _STRAY_MATH or after in _STRAY_MATH:
                continue
            if before in "/:" or after in "/:":
                continue
            if not (_stray_arabic_before(line, match.start())
                    and _stray_arabic_after(line, match.end())):
                continue
            spans.append((match.start(), match.end()))
        if not spans:
            out.append(line)
            continue
        new = line
        for start, end in reversed(spans):
            if end < len(new) and new[end] == " ":
                new = new[:start] + new[end + 1:]
            elif start > 0 and new[start - 1] == " ":
                new = new[:start - 1] + new[end:]
            else:
                new = new[:start] + new[end:]
        out.append(re.sub(r"[ \t]{2,}", " ", new).strip())
    return "\n".join(out)


# ===== حماية اللينكات والكود =====
# اللينك والكود نص لازم يعدّي زي ما هو. قواعد المسافات والأُسفل كانت بتكسره:
# «https://www.britannica.com» بقت «https: //www. britannica. com» (لينك مش
# شغال للطالب اللي طلب المصدر)، و«user_name» بقت «userₙame» (كود غلط). بنحط
# علامة مؤقتة مكانهم، بنشغّل الفحوص، وبنرجّعهم في الآخر بالحرف.
_PROTECT = re.compile(
    r"https?://[^\s<>\"«»]+"
    r"|www\.[^\s<>\"«»]+"
    r"|```[\s\S]*?```"
    r"|`[^`\n]{1,300}`"
    r"|\b[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+\b")
_PH_OPEN, _PH_CLOSE = "\ue000", "\ue001"


def _protect(text):
    spans = []

    def hold(match):
        spans.append(match.group(0))
        return "%s%d%s" % (_PH_OPEN, len(spans) - 1, _PH_CLOSE)

    return _PROTECT.sub(hold, text), spans


def _restore(text, spans):
    for index, span in enumerate(spans):
        text = text.replace("%s%d%s" % (_PH_OPEN, index, _PH_CLOSE), span)
    return text


def display_text(text):
    """تنضيف النص اللي بيتعرض على الشاشة (أثناء الرد وبعده)."""
    if not text:
        return text
    fixed, spans = _protect(text)
    fixed = fix_script_mixing(fixed)
    fixed = fix_math_letters(fixed)
    fixed = fix_math_text(fixed)
    fixed = fix_subscripts(fixed)
    fixed = fix_emphasis(fixed)
    fixed = fix_dialect(fixed)
    # الإملاء كان بيتصلّح في الرد المحفوظ بس، فالشاشة كانت بتعرض الغلطة زي ما هي.
    fixed = fix_spelling(fixed)
    fixed = join_split_formulas(fixed)
    fixed = fix_number_spacing(fixed)
    fixed = strip_bidi_marks(fixed)
    fixed = fix_html_breaks(fixed)
    # الجدول اللي ماركداون مش هيعرضه لازم يتفكّ على الشاشة زي ما الحارس بيعمل،
    # وإلا الطالب بيشوف خطوط | بدل الجدول.
    fixed = flatten_tables(fixed)
    return _restore(tidy_spacing(fixed), spans)

def apply_guard(text, first_reply=False, asked_about_self=False):
    """بيمشي كل الفحوص على النص، وبيرجّع (النص، الفحوص اللي اشتغلت).

    كل فحص متلفلف لوحده: لو واحد فيهم وقع لأي سبب، الرد بيعدّي زي ما هو
    بدل ما الصفحة تطلع للطالب traceback وتضيّع الإجابة كلها.
    """
    fired = []
    fixed, spans = _protect(text or "")
    for name, check in _CHECKS:
        try:
            result = check(fixed, first_reply, asked_about_self)
        except Exception:
            continue
        if result != fixed:
            fired.append(name)
            fixed = result
    # المسافات كانت بتتنضّف على الشاشة بس، فالرد المحفوظ (والفقاعة اللي بتترسم
    # منه) كان بيفضل فيه «الأيمن:لما» ملزوقة.
    return _restore(tidy_spacing(fixed), spans), fired


# التعريف بنفسها مسموح في أول رسالة بس، وبس لو كانت الرسالة تحية أو سؤال عنها.
# إياد: «لو حد جه سأل سؤال على طول تجاوبه وتتفاعل معاه من غير ما تعرف نفسها».
_GREETINGS = ("السلام عليكم", "سلام عليكم", "السلامو عليكم", "وعليكم السلام",
              "ازيك", "إزيك", "ازايك", "إزايك", "عاملة ايه", "عامله ايه",
              "اخبارك", "أخبارك", "صباح الخير", "مساء الخير", "هاي", "هالو",
              "اهلا", "أهلا", "أهلاً", "اهلين", "أهلين", "hello", "hi")


def wants_greeting(question):
    """هل أول رسالة كانت تحية؟ (ساعتها بس تعرّف بنفسها)"""
    text = (question or "").strip().lower()
    if not text:
        return False
    if any(word in text for word in _GREETINGS):
        return True
    # «هاي» و«hi» ممكن يكونوا جزء من كلمة، فبنقبلهم لو الرسالة نفسها تحية قصيرة
    return len(text) <= 12 and any(word == text for word in ("hi", "hello", "هاي"))


# ===== إجابة عن واقعة حالية =====
# إياد (24 ديسمبر 2026): «شيل إجابة الأخبار خالص. إيما ما تسمّيش شخص ولا مسؤول
# ولا حدث ولا تاريخ كخبر». اللي حصل: سؤال «إيه رأيك في اللي حصل النهاردة في مصر؟»
# طلّع رد فيه وفاة فنان لسه عايش وبرنامج اقتصادي وإجازة، كلهم مخترعين.
# الحارس ده بيمسك الرد اللي فيه واقعة حالية (وفاة/عزاء/قرار رسمي/إجازة/نتيجة
# ماتش) ومكتوب على إنها حصلت قريب، وبستبدل الرد كله برد صادق - مش بيشيل الجملة
# ويسيب الباقي، لأن الباقي مبني على نفس الاختراع.
_NOW_WORDS = ("النهاردة", "النهارده", "اليوم", "امبارح", "أمس", "دلوقتي",
              "حاليا", "الساعة", "الأسبوع ده", "الشهر ده", "لسه", "قريب",
              "today", "now")
_DEATH_WORDS = ("الراحل", "الراحلة", "توفي", "توفى", "توفيت", "اتوفى", "اتوفت",
                "وفاته", "وفاتها", "وفاة", "مات", "ماتت", "ماتوا",
                "رحل عن عالمنا", "رحلت عن عالمنا", "عزاء", "جنازة",
                "انتقل إلى رحمة", "انتقل الي رحمة", "وفاه الاجل",
                "passed away", "died", "funeral")
_EVENT_WORDS = ("أعلنت الحكومة", "قرار رئاسي", "قرار جمهوري", "قرار وزاري",
                "إجازة رسمية", "صندوق النقد", "البنك المركزي", "تعطيل العمل",
                "انتهت المباراة", "نتيجة المباراة", "الفريق فاز", "الفريق خسر")
# الرد اللي جاي من مصدر متسجّل (أسعار وآخر تحديث) مش بيتلمس.
_SOURCED_WORDS = ("آخر تحديث", "تم تحديث", "من المصدر", "بتوقيت القاهرة")
_LIVE_REFUSAL = ("مش عارفة اللي حصل النهاردة، ومش هألف خبر من دماغي. "
                 "لو عندك تفاصيله قول لي وأنا أشرحها معاك.")
# سنة أو علامة زمن قديم في الرد = حكاية تاريخ، مش خبر النهاردة.
# لازم تشمل الأرقام العربية الهندية (٦٩-٣٠ قبل الميلاد)، وإلا إجابة كليوباترا
# في البنك كانت هتتحوّل لرد الأخبار لأن فيها «وفاتها» ومفيش سنة لاتيني.
_YEAR_RE = re.compile(
    r"(?<!\d)(?:1[89]\d{2}|20\d{2})(?!\d)"
    r"|[\u0660-\u0669]{2,4}"
    r"|قبل الميلاد|بعد الميلاد|ق\.?\s?م\b|ميلادي|هجري")
_ERA_WORDS = ("قبل الميلاد", "بعد الميلاد", "ميلادي", "هجري")

_LIVE_NORM = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي",
                            "ة": "ه", "ؤ": "و", "ئ": "ي"})


def _live_norm(text):
    """توحيد كتابة بسيط، وشيل الشدّة والتطويل عشان «وفّاه» تساوي «وفاه»."""
    flat = (text or "").translate(_LIVE_NORM)
    return flat.replace("\u0651", "").replace("\u0640", "")


def _words_of(text):
    return " " + " ".join(re.findall(r"[^\W_]+", text, re.UNICODE)) + " "


def _has_any(norm_words, words):
    for word in norm_words:
        if (" " + word + " ") in words:
            return True
    return False


_NOW_N = tuple(_live_norm(w) for w in _NOW_WORDS)
_DEATH_N = tuple(_live_norm(w) for w in _DEATH_WORDS)
_EVENT_N = tuple(_live_norm(w) for w in _EVENT_WORDS)
_SOURCED_N = tuple(_live_norm(w) for w in _SOURCED_WORDS)


def refuse_live_event(text):
    """بيرجّع الرد الصادق لو النص فيه واقعة حالية، وغير كده بيرجّع النص زي ما هو."""
    if not text:
        return text
    norm = _live_norm(text)
    if _has_any(_SOURCED_N, _words_of(norm)):
        return text
    words = _words_of(norm)
    # وفاة من غير سنة = خبر حال، حتى لو مفيش كلمة «النهاردة»
    # («محمد منير مات ولا عايش؟» كانت بتعدّي من غير القاعدة دي).
    historical = bool(_YEAR_RE.search(norm)) or any(w in norm for w in _ERA_WORDS)
    if _has_any(_DEATH_N, words) and not historical:
        return _LIVE_REFUSAL
    if _has_any(_NOW_N, words) and _has_any(_EVENT_N, words):
        return _LIVE_REFUSAL
    return text


def guard_answer(pieces, history, question):
    """بيمشي الحارس على حتت الرد اللي اتجمّعت، وبيرجّع (النص، الفحوص).

    التعريف بنفسها بيتسيب بس في أول رسالة، وبس لو كانت تحية أو سؤال عنها.
    """
    intro_allowed = (not history) and (wants_greeting(question) or wants_self_info(question))
    joined = "".join(pieces).strip()
    refused = refuse_live_event(joined)
    if refused != joined:
        return refused, ["live_event"]
    text, fired = apply_guard(joined, intro_allowed, wants_self_info(question))
    if intro_allowed:
        with_intro = ensure_intro(text, True)
        if with_intro != text:
            fired.append("intro_ensure")
            text = with_intro
    return text, fired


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


# ===== مطابقة البنك: إمتى العبارة الجاهزة تتحسب مطابقة كاملة =====
# عبارة قصيرة عامة زي «إزاي أعرب كلمة» بتظهر جوه أي سؤال إعراب فيه تفاصيل،
# فكانت بتسحب الإجابة الجاهزة على سؤال زي «إزاي أعرب كلمة العلم في جملة
# العلم نور؟» والطالب مبيوصلهوش إعراب مثاله خالص. الحد ده بيسمح بكلمتين زيادة
# (زي «طيب» أو «دلوقتي») وبعد كده السؤال بيروح للموديل.
BANK_KEY_EXTRA_WORDS = 2


def bank_key_fits(asked, key):
    """عبارة البنك تتحسب مطابقة كاملة لو السؤال مش زايد عليها كلام كتير."""
    asked, key = set(asked), set(key)
    if not key or not asked:
        return False
    if not key <= asked:
        return False
    # مفتاح من كلمتين زي «انت مين» مينفعش ياخد سؤال أطول بكتير: سؤال كورة
    # («انت شايف مين هيكسب») كان بياخد تعريف إيما بنفسها. كل كلمة زيادة في
    # المفتاح بتسمح بكلمة زيادة في السؤال، وبحد أقصى BANK_KEY_EXTRA_WORDS.
    return len(asked - key) <= min(BANK_KEY_EXTRA_WORDS, len(key) - 2)

def bank_short_fits(asked, key):
    """سؤال قصير جوه عبارة أطول: مقبول لو العبارة مش زايدة عليه كلام كتير.

    «إيه الفرق؟» كانت بتتطابق مع أطول عبارة فيها نفس الكلمتين، فالطالب بيسأل
    سؤال ناقص وبياخد إجابة كاملة عن حاجة تانية خالص.
    """
    asked, key = set(asked), set(key)
    if not key or len(asked) < 2:
        return False
    if not asked <= key:
        return False
    return len(key - asked) <= BANK_KEY_EXTRA_WORDS


# وسط محادثة شغالة البنك ممنوع يرد غير على الردود الاجتماعية: البنك مالوش
# ذاكرة، فإجابة جاهزة على سؤال حقيقي بتقطع الكلام وترجّع الطالب لأول نقطة
# (سأل «مش فاهم» بعد كلام عن الفيزيا، فوصله رد بيقوله ابعت نص السؤال).
SOCIAL_TOPICS = frozenset({"تحية", "شكر", "اعتذار", "نكتة", "من أنت"})


def bank_allowed(topic, has_history):
    """البنك يرد على طول في أول رسالة، وبعد كده على الردود الاجتماعية بس."""
    return (not has_history) or (topic in SOCIAL_TOPICS)

# ===== عزل المعادلات =====
# الكود ده كان في app.py. اتنقل هنا عشان نصلّحه من غير ما نلمس app.py (اللي
# مساحته على الآخر)، وبنفس السلوك بالظبط في الأول.
# التطبيق عربي RTL، فمعادلة لاتيني وسط كلام عربي بتتقلب، والحل إن كل جزء
# لاتيني/رياضي يتلف في عزل LTR (U+2066 ... U+2069).
# العزل الكامل (U+2066/2069) كان بيعمل سطر لوحده للجزء المعزول، فالنقطة أو
# الرمز بيفضل في سطر والكلام في سطر تاني. علامة LRM بتثبّت اتجاه الجزء من
# غير ما تعمله بلوك مستقل.
ISO_LTR_START = "\u200e"
ISO_LTR_END = "\u200e"
ISO_MATH_OPERATORS = set("+=<>^±×÷√∫→←⇌⟶↑↓≤≥≈")
ISO_OP_CHARS = "\\-+=<>^×÷±√≤≥≈"
ISO_FRACTION = re.compile(r"\([^()]*\)/\([^()]*\)")
# الكسر بيفضل كائن واحد في ترتيب العربي، وجواه LTR: عزل مش علامة LRM
ISO_FRAC_START = "\u2066"
ISO_FRAC_END = "\u2069"
ISO_SUPER_SUB = re.compile(r"[\u2080-\u2089\u2070-\u2079\u207a\u207b\u00b2\u00b3\u00b9]")
ISO_LATIN = re.compile(r"[A-Za-z]")
ISO_DIGIT = re.compile(r"[0-9\u0660-\u0669]")
ISO_ARABIC_LETTERS = "\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF"
ISO_NON_ARABIC = re.compile(r"([^" + ISO_ARABIC_LETTERS + r"]+)")
ISO_LINE_MARKER = re.compile(r"^(\s*(?:[-*+•]|\d+[.)]|#{1,6}|>)\s+)")
ISO_NO_WRAP = ("`", "](", "http://", "https://", "www.", "<", "&", ISO_LTR_START)
ISO_EDGE_PUNCT = ":،,;.()"
# في سطر رياضة خالص الأقواس جزء من التعبير مش ترقيم، فلازم تفضل جوه العزل
# وإلا السطر كله بيتقلب: (3 × 25)/(4 × 25) = (75)/(100) = 0.75 كان بيطلع
# 0.75 = (100)/(75) = (4 × 25)/(3 × 25) على الشاشة.
ISO_EDGE_PUNCT_MATH = ":،,;."


def isolate_formulas(text):
    """بيلف كل جزء لاتيني أو رياضي وسط النص العربي في عزل LTR عشان ميتقلبش."""
    if not text:
        return text
    return "\n".join(_iso_line(line) for line in text.split("\n"))


def _iso_line(line):
    """بيحافظ على علامة النقطة أو الترقيم في أول السطر، وبيلف اللي بعدها."""
    marker = ""
    match = ISO_LINE_MARKER.match(line)
    if match:
        marker = match.group(1)
        line = line[match.end():]
    arabic_line = bool(ARABIC_LETTER_ONE.search(line))
    return marker + "".join(_iso_part(part, arabic_line)
                            for part in ISO_NON_ARABIC.split(line))


def _iso_part(part, arabic_line=False):
    """جزء من غير حروف عربية: لو فيه رياضة أو لاتيني مع أرقام بيتلف، غير كده زي ما هو."""
    if not part or any(mark in part for mark in ISO_NO_WRAP):
        return part
    core = part.strip()
    if not core:
        return part
    # كسر في أول الجزء: لازم يتعزل قبل تقشير الأقواس، لأن القوس اللي بيبدأ بيه
    # الجزء هو نفسه قوس الكسر. من غير كده (22)/(7) وسط كلام عربي كان بيتقشر
    # منه القوس الأول فميتعزلش خالص، فيطلع معكوس (7)/(22) على الشاشة.
    if arabic_line:
        frac_head = ISO_FRACTION.match(core)
        if frac_head:
            at = part.index(core)
            return (part[:at] + ISO_FRAC_START + frac_head.group(0) + ISO_FRAC_END
                    + core[frac_head.end():] + part[at + len(core):])
    edge_punct = ISO_EDGE_PUNCT if arabic_line else ISO_EDGE_PUNCT_MATH
    while core and core[0] in edge_punct:
        core = core[1:].strip()
    while core and core[-1] in edge_punct:
        core = core[:-1].strip()
    if not core:
        return part
    # عامل ملزوق بالكلام العربي في أول الجزء أو آخره (= × ÷) بيفضل بره العزل:
    # لو اتلف بـ LRM بيتحول لجزء لاتيني ويتزق على طرفه، فيطلع في مكانه الغلط
    # (المساحة × (1)/(2) = القاعدة). من غير علامة بيفضل محايد جوه الجملة العربية.
    head = tail_op = ""
    match = re.match(r"^([" + ISO_OP_CHARS + r"]+)(\s+)", core)
    if match:
        head = match.group(0)
        core = core[match.end():]
    match = re.search(r"(\s+)([" + ISO_OP_CHARS + r"]+)$", core)
    if match:
        tail_op = match.group(0)
        core = core[:match.start()]
    if not core:
        return part
    start = part.index(core)
    lead = part[:start]
    tail = part[start + len(core):]
    has_operator = any(char in ISO_MATH_OPERATORS for char in core)
    has_script = bool(ISO_SUPER_SUB.search(core))
    has_latin = bool(ISO_LATIN.search(core))
    has_digit = bool(ISO_DIGIT.search(core))
    # عامل أو رمز لوحده بين كلام عربي: مايتلفش، عشان يفضل في مكانه جوه الجملة
    if not (has_digit or has_latin or has_script):
        return part
    # كسر زي (1)/(2): لازم يفضل معزول LTR، وإلا الرقمين بيتقلبوا ويطلع (2)/(1)
    has_shape = any(char in "()/" for char in core)
    if not (has_operator or has_script or (has_latin and has_digit)
            or (has_digit and has_shape)):
        return part
    # في سطر فيه كلام عربي: الأرقام والعوامل تفضل محايدة، فتتقرا بترتيب العربي
    # (المساحة = (1)/(2) × 4 × 6 = 12) بدل ما تتجمع في بلوك لاتيني مقلوب.
    # اللي بيتعزل بس: الكسور، واللاتيني الملزوق بأرقام، والأسس.
    if arabic_line:
        if has_digit and has_shape:
            # الكسر بس هو اللي بيتعزل؛ باقي التعبير يفضل محايد بترتيب العربي
            body = ISO_FRACTION.sub(
                lambda m: ISO_FRAC_START + m.group(0) + ISO_FRAC_END, core)
            return lead + body + tail
        if has_script or (has_latin and has_digit):
            return lead + ISO_LTR_START + core + ISO_LTR_END + tail
        return part
    return lead + ISO_LTR_START + core + ISO_LTR_END + tail


# ===== تقسيم الإجابة بلوكات =====
# الكود ده كان في app.py. اتنقل هنا عشان app.py كان على الآخر في المساحة
# (262144 بايت)، وأي إصلاح جديد فيه كان هيتزنق. نفس السلوك بالظبط.
MATH_CHARS = set("0123456789٠١٢٣٤٥٦٧٨٩ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
                 "πΔθαβγλμσωφΩΣ"
                 "()[]{}^+-*/=<>.,×÷√±²³¹⁰⁴⁵⁶⁷⁸⁹₀₁₂₃₄₅₆₇₈₉→←⇌⟶≤≥≈½¼¾⅓⅔_·$ ")
MATH_STRONG = set("=×÷√±^<>→←⇌⟶≤≥≈")
ARABIC_LETTER_ONE = re.compile(r"[\u0600-\u06FF]")
EDGE_CHARS = " .,:،;"
# علامات الترقيم اللي بتبدأ بيها العناصر في البنك: ١. / 1) / - / • ...
LIST_MARKER = re.compile(r"^\s*(?:[-*+•]|\d+[.)]|[\u0660-\u0669]+[.)])\s+")


def _paren_depth(line):
    """عمق الأقواس عند كل حرف: بنستخدمه عشان منقطعش جملة جوه قوس."""
    depth = []
    level = 0
    for ch in line:
        if ch in "([{":
            depth.append(level)
            level += 1
        elif ch in ")]}":
            level = max(0, level - 1)
            depth.append(level)
        else:
            depth.append(level)
    return depth


def _equation_spans(line):
    """بترجّع مكان كل معادلة حقيقية جوه السطر (بداية ونهاية)."""
    spans = []
    depths = _paren_depth(line)
    index, size = 0, len(line)
    while index < size:
        if line[index] in MATH_CHARS:
            stop = index
            while stop < size and line[stop] in MATH_CHARS:
                stop += 1
            first, last = index, stop
            while first < last and line[first] in EDGE_CHARS:
                first += 1
            while last > first and line[last - 1] in EDGE_CHARS:
                last -= 1
            # قوس فاتح لسه مفتوح في آخر المدى ده مش جزء من المعادلة، ده بداية
            # جملة بين قوسين جاية بعدها: «v = (d)/(t) (حيث ...)» كان بيطلع
            # «v = (d)/(t) (» في سطر و«حيث ...)» في سطر تاني.
            level, cut = 0, None
            for offset in range(first, last):
                ch = line[offset]
                if ch in "([{":
                    if level == 0:
                        cut = offset
                    level += 1
                elif ch in ")]}":
                    level = max(0, level - 1)
                    if level == 0:
                        cut = None
            if level > 0 and cut is not None:
                last = cut
                while last > first and line[last - 1] in EDGE_CHARS:
                    last -= 1
            core = line[first:last]
            inside = depths[first] > 0 if first < len(depths) else False
            if (len(core) >= 4 and any(ch in MATH_STRONG for ch in core)
                    and (ISO_LATIN.search(core) or ISO_DIGIT.search(core))
                    and not inside):
                spans.append((first, last))
            index = stop
        else:
            index += 1
    return spans


_NUM_MARKER = re.compile(r"^\s*(\d+)([.)])\s+")
_BUL_MARKER = re.compile(r"^\s*([-*+\u2022])\s+")


def _keep_list_marker(raw):
    """بتفصل علامة القايمة عن السطر وترجّعها مقفولة، عشان الرقم يبان ومتحولش لقايمة ماركداون."""
    m = _NUM_MARKER.match(raw)
    if m:
        return m.group(1) + _LIST_SHIELD + m.group(2) + " ", raw[m.end():]
    m = _BUL_MARKER.match(raw)
    if m:
        return _LIST_SHIELD + "\u2022 ", raw[m.end():]
    return "", raw


def expand_equations(text):
    """كل معادلة في بلوك لوحدها، وكل كلام عربي في بلوك لوحده، وبينهم سطر فاضي."""
    if not text:
        return text
    blocks = []
    for raw in text.split("\n"):
        marker, rest = _keep_list_marker(raw)
        start = len(blocks)
        line = rest.strip()
        if line:
            blocks.extend(_expand_line(line))
        if marker and len(blocks) > start:
            blocks[start] = marker + blocks[start]
    return "\n\n".join(blocks)


_MID_LIST = re.compile(r"(?<=\s)(?=\d{1,2}[.)]\s)")
# رقم بند في وسط السطر: 1-3 بس، وجاي بعد حاجة مش حرف عربي (رقم أو قوس أو
# نقطتين). جملة زي «الناتج النهائي هو 36. تقدر تقسم» أو «الجواب 7. وكمان»
# كانت بتتقري كأن الرقم بند في قايمة ويتقطع السطر ويطلع الرقم لوحده.
_MID_LIST_AT = re.compile(r"[1-3][.)]\s")


def _split_mid_list(line):
    """بيقسم السطر عند أرقام البنود اللي جواه، وبيسيب أي رقم جوه قوس مكانه.

    «المقاومة (R = 5) أوم»: الرقم 5 ورا قوس فاتح مش بند في قايمة،
    وكان بيتقطع لـ«(R =» و«5) أوم».
    """
    parts, start, level = [], 0, 0
    for i, ch in enumerate(line):
        if ch in "([{":
            level += 1
        elif ch in ")]}":
            level = max(0, level - 1)
        elif (level == 0 and i > 1 and line[i - 1] == " "
              and not ARABIC_LETTER_ONE.match(line[i - 2])
              and _MID_LIST_AT.match(line, i)):
            parts.append(line[start:i])
            start = i
    parts.append(line[start:])
    return parts


def _expand_line(line):
    """بلوكات سطر واحد: بتفصل المعادلات عن الكلام العربي."""
    # صف جدول متحوّل لنص فيه العمودين بينهم « — »: بيتساب سطر واحد زي ما هو،
    # وإلا المعادلات اللي جوه الخلايا بتقطّعه والفاصل يفضل لوحده في آخر السطر.
    if " — " in line:
        return [line]
    # «V = 10 2. طبق في القانون»: رقم البند اللي جوه السطر بيبدأ بلوك جديد،
    # وإلا بيتلزق في المعادلة ويبان «V = 10 2».
    parts = _split_mid_list(line)
    if len(parts) > 1:
        out = []
        for part in parts:
            marker, rest = _keep_list_marker(part.strip())
            sub = _expand_line(rest.strip()) if rest.strip() else []
            if marker and sub:
                sub[0] = marker + sub[0]
            out.extend(sub)
        return out
    two = split_two_equations(line)
    if two:
        return two
    # سطر من غير حرف عربي هو معادلة أو كود: بيتساب بلوك واحد زي ما هو.
    # تقطيعه عند الرموز كان بيطلّع معادلة اللوغاريتم تلات قطع على الشاشة.
    if not ARABIC_LETTER_ONE.search(line):
        return [line]
    spans = _equation_spans(line)
    if not spans:
        return [line]
    cursor = 0
    pieces = []
    for first, last in spans:
        before = line[cursor:first].strip(EDGE_CHARS)
        span = line[first:last]
        # «الطاقة = 20 × 5 الطاقة = 100»: الكلمة اللي قبل معادلة بادئة بـ= هي
        # عنوانها، فبتلزق فيها بدل ما تتلزق في المعادلة اللي قبلها.
        if before and span.lstrip().startswith(("=", "×", "÷", "±")):
            pieces.append(before + " " + span)
            cursor = last
            continue
        if before:
            # النقطتين قبل المعادلة («الحل: x = 5») بيفضلوا مع الكلمة
            k = first - 1
            while k >= 0 and line[k] == " ":
                k -= 1
            pieces.append(before + (":" if k >= 0 and line[k] == ":" else ""))
        pieces.append(line[first:last])
        cursor = last
    # نقطة آخر الجملة بتاعة السطر بتفضل معاه: «(R = 5) أوم.» مكانتش تخسر النقطة.
    after = line[cursor:].lstrip(EDGE_CHARS).rstrip()
    if after:
        pieces.append(after)
    # قطعة قصيرة من غير رياضة (كلمة عربي أو وحدة زي «متر») ملهاش لازمة في
    # سطر لوحدها: بتتلزق بالمعادلة اللي جنبها.
    merged = []
    for piece in pieces:
        short = len(piece) < 12 and not any(ch in MATH_STRONG for ch in piece)
        prev_plain = bool(merged) and not any(ch in MATH_STRONG for ch in merged[-1]) and len(merged[-1]) < 30
        if short and merged and any(ch in MATH_STRONG for ch in merged[-1]):
            merged[-1] = merged[-1] + " " + piece
        elif (merged and (len(merged[-1]) < 12 or prev_plain)
                and not any(ch in MATH_STRONG for ch in merged[-1])
                and any(ch in MATH_STRONG for ch in piece)):
            merged[-1] = merged[-1] + " " + piece
        else:
            merged.append(piece)
    # قطعة بتبدأ بأس علوي (a ⁿ) هي تكملة للكلمة اللي قبلها، مش بلوك جديد.
    glued = []
    for piece in merged:
        if glued and piece[:1] in "²³¹⁰⁴⁵⁶⁷⁸⁹ⁿ":
            glued[-1] = glued[-1].rstrip() + piece
        else:
            glued.append(piece)
    merged = glued
    # «المحيط = ٢ ×» و«ط × نصف القطر»: المتغير العربي (ط، س، ص) بيلخبط التقاط
    # المعادلة، فالسطر بيتقطع في نص القانون والطالب يشوفه على سطرين. أي قطعة
    # آخرها عملية حسابية أكيد لسه مكمّلة، فبتتلزق باللي بعدها.
    _open_piece = set("=×÷±+·/^<>≤≥≠≈")
    rejoined = []
    for piece in merged:
        if rejoined and not _keep_list_marker(piece)[0]:
            # «(الجزء ÷ الكل» و«) × 100»: القوس القافل بيكمل اللي قبله، مش بلوك
            # جديد، وإلا القانون بيتقطع في نصه والطالب يشوف «)» لوحدها.
            if piece[:1] in ")]}":
                rejoined[-1] = rejoined[-1].rstrip() + piece
                continue
            if rejoined[-1].rstrip()[-1:] in _open_piece:
                rejoined[-1] = rejoined[-1].rstrip() + " " + piece
                continue
        rejoined.append(piece)
    merged = rejoined
    final = []
    for piece in merged:
        # نقطة قايمة («2. طبق في القانون») بعد معادلة بتنتهي برقم مش تكملة
        # للمعادلة: بتفضل بند لوحده، وإلا الرقم بيتلزق في المعادلة.
        marker, rest = _keep_list_marker(piece)
        if marker:
            final.append(marker + rest.strip())
            continue
        # قطعة فيها = دي معادلة كاملة، مش وحدة ملزوقة برقم: متتلزقش في اللي قبلها.
        # «الطاقة = 100» معادلة كاملة؛ «كتلة مول = ...» جوه جملة طويلة مش معادلة.
        eq = "=" in piece and len(piece.split("=")[0]) <= 20
        if (final and not eq and final[-1][-1:].isdigit()
                and len(piece.split()[0]) <= 6):
            final[-1] += " " + piece
        else:
            final.append(piece)
    return final


_SPLIT_BOUNDARY = re.compile(r"(?<=[0-9)\]²³¹⁰⁴⁵⁶⁷⁸⁹])\s+(?=[A-Z][A-Za-z]?\s*=|[a-z]\s*=|(?:[a-z]\s*[-+×÷·]\s*[A-Za-z0-9²³¹⁰⁴⁵⁶⁷⁸⁹]+)\s*=|(?:[0-9]+[A-Za-z]\s*=))")


def split_two_equations(line):
    """بترجّع حتتين لو السطر فيه معادلتين واضحتين، وإلا None."""
    # سهم الخطوات («٣ س = ١٥ ← س = ٥»): كل خطوة بتبقى بلوك لوحدها.
    if "←" in (line or "") and "=" in (line or ""):
        steps = [part.strip() for part in (line or "").split("←") if part.strip()]
        if len(steps) > 1:
            return steps
    parts = _SPLIT_BOUNDARY.split(line or "")
    if len(parts) < 2:
        return None
    return [part.strip() for part in parts if part.strip()]
