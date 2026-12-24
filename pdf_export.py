"""تصدير إجابة إيما كملف PDF عربي مرتب.

العربي في الـPDF بيفشل عادةً لثلاث أسباب: الحروف بتطلع منفصلة، السطر بيتقرا من
الشمال لليمين، والخط مش مضمّن فبيطلع مربعات. هنا اتعالجوا التلاتة:
- الخط مضمّن في الملف نفسه (fonts/EmmaArabic-Regular.ttf جوه الريبو).
- التشكيل والاتجاه بيتعملوا بمحرك HarfBuzz اللي جوه fpdf2 (set_text_shaping).
- الأرقام والمعادلات اللاتيني بتتعزل LTR قبل الرسم عشان متتقلبش وسط العربي.
مفيش أي اعتماد على خط الجهاز ولا على إنترنت وقت التصدير.
"""

from __future__ import annotations

import io
import os
import re
import unicodedata

from fpdf import FPDF

FONT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "fonts", "EmmaArabic-Regular.ttf")

# ألوان Aurora نفسها
NAVY = (24, 20, 43)
INK = (38, 34, 58)
MUTED = (122, 116, 148)
CARD = (244, 241, 255)
ACCENT_A = (124, 58, 237)
ACCENT_B = (56, 189, 248)
GOLD = (198, 160, 82)

BODY_SIZE = 11.5
BODY_LEAD = 7.4
BULLET = "•"

SUB_DIGITS = "₀₁₂₃₄₅₆₇₈₉"
SUP_DIGITS = "⁰¹²³⁴⁵⁶⁷⁸⁹"

SUB = {
    "0": "₀", "1": "₁", "2": "₂", "3": "₃", "4": "₄", "5": "₅", "6": "₆",
    "7": "₇", "8": "₈", "9": "₉", "+": "₊", "-": "₋", "=": "₌",
    "(": "₍", ")": "₎", "a": "ₐ", "e": "ₑ", "h": "ₕ", "i": "ᵢ", "j": "ⱼ",
    "k": "ₖ", "l": "ₗ", "m": "ₘ", "n": "ₙ", "o": "ₒ", "p": "ₚ", "r": "ᵣ",
    "s": "ₛ", "t": "ₜ", "u": "ᵤ", "v": "ᵥ", "x": "ₓ",
}
SUP = {
    "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴", "5": "⁵", "6": "⁶",
    "7": "⁷", "8": "⁸", "9": "⁹", "+": "⁺", "-": "⁻", "=": "⁼",
    "(": "⁽", ")": "⁾", "n": "ⁿ", "i": "ⁱ",
}

GREEK = {
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "Delta": "Δ",
    "epsilon": "ε", "zeta": "ζ", "eta": "η", "theta": "θ", "lambda": "λ",
    "mu": "μ", "nu": "ν", "xi": "ξ", "pi": "π", "rho": "ρ", "sigma": "σ",
    "Sigma": "Σ", "tau": "τ", "phi": "φ", "chi": "χ", "psi": "ψ",
    "omega": "ω", "Omega": "Ω",
}
FUNCTIONS = {
    name: name for name in (
        "sin", "cos", "tan", "cot", "sec", "csc", "arcsin", "arccos",
        "arctan", "sinh", "cosh", "tanh", "log", "ln", "exp", "lim",
        "max", "min", "det", "gcd", "mod",
    )
}
SYMBOLS = {
    "circ": "°", "degree": "°", "angle": "∠", "perp": "⊥", "parallel": "∥",
    "rightarrow": "→", "to": "→", "longrightarrow": "⟶", "leftarrow": "←",
    "leftrightarrow": "↔", "Rightarrow": "⇒", "Leftrightarrow": "⇔",
    "times": "×", "div": "÷", "cdot": "·", "pm": "±", "mp": "∓",
    "approx": "≈", "sim": "∼", "propto": "∝", "neq": "≠", "ne": "≠",
    "leq": "≤", "le": "≤", "geq": "≥", "ge": "≥", "ll": "≪", "gg": "≫",
    "infty": "∞", "sum": "∑", "prod": "∏", "int": "∫", "partial": "∂",
    "nabla": "∇", "forall": "∀", "exists": "∃", "in": "∈", "notin": "∉",
    "subset": "⊂", "cup": "∪", "cap": "∩", "emptyset": "∅", "cong": "≅",
    "equiv": "≡", "dots": "…", "ldots": "…", "cdots": "…", "therefore": "∴",
    "because": "∵", "frac": "", "sqrt": "",
}
# أوامر بتتشال من غير ما تسيب أثر (أقواس وأشكال بتتولى إحنا رسمها)
STRUCTURAL = {
    "text", "mathrm", "mathbf", "mathit", "operatorname", "left", "right",
    "big", "Big", "bigg", "Bigg", "displaystyle", "overline", "bar", "vec",
    "hat", "underline", "mathdefault",
}
SPACES = {
    "quad": "  ", "qquad": "   ", ",": " ", ";": " ", ":": " ", "!": "",
    " ": " ", "\\": "\n",
}


def _read_group(text, index):
    r"""بيقرا اللي جوه {..} (بيدعم التداخل) أو محرف واحد بعد \frac و\sqrt."""
    while index < len(text) and text[index] == " ":
        index += 1
    if index >= len(text):
        return None, index
    if text[index] == "{":
        depth = 0
        for position in range(index, len(text)):
            if text[position] == "{":
                depth += 1
            elif text[position] == "}":
                depth -= 1
                if depth == 0:
                    return text[index + 1:position], position + 1
        return None, len(text)
    return text[index], index + 1


def _compound(part):
    """هل الجزء محتاج أقواس؟ (a+b لأ، 12 لأ)"""
    return bool(re.search(r"[+\-=<>≤≥×·/\s]", part))


def _replace_fracs(text):
    """\\frac{a}{b} → a/b، وبتدعم التداخل و\\frac12 والكسور المركبة."""
    out = []
    index = 0
    while index < len(text):
        if text.startswith("\\frac", index):
            numerator, after_num = _read_group(text, index + 5)
            denominator, after_den = _read_group(text, after_num)
            if numerator is None or denominator is None:
                out.append(text[index:index + 5])
                index += 5
                continue
            top = _replace_fracs(numerator)
            bottom = _replace_fracs(denominator)
            if _compound(top):
                top = f"({top})"
            if _compound(bottom):
                bottom = f"({bottom})"
            out.append(f"{top}/{bottom}")
            index = after_den
        else:
            out.append(text[index])
            index += 1
    return "".join(out)


def _replace_sqrt(text):
    """\\sqrt{x} → √x و\\sqrt[3]{x} → ∛x، وبتحط أقواس لو جواه عملية."""
    out = []
    index = 0
    while index < len(text):
        if text.startswith("\\sqrt", index):
            cursor = index + 5
            degree = None
            if cursor < len(text) and text[cursor] == "[":
                closing = text.find("]", cursor)
                if closing != -1:
                    degree = text[cursor + 1:closing]
                    cursor = closing + 1
            body, after = _read_group(text, cursor)
            if body is None:
                out.append(text[index:index + 5])
                index += 5
                continue
            inner = _replace_sqrt(_replace_fracs(body))
            if _compound(inner):
                inner = f"({inner})"
            if degree and degree.strip() == "3":
                out.append(f"∛{inner}")
            elif degree:
                out.append(f"√[{degree}]{inner}")
            else:
                out.append(f"√{inner}")
            index = after
        else:
            out.append(text[index])
            index += 1
    return "".join(out)


def _scripts(text):
    """_{..} و ^{..} → أشكال منخفضة ومرتفعة حقيقية."""
    def convert(group, table):
        converted = []
        for char in group:
            if char not in table:
                return f"({group})"
            converted.append(table[char])
        return "".join(converted)

    text = re.sub(r"\^\{([^{}]*)\}", lambda m: convert(m.group(1), SUP), text)
    text = re.sub(r"_\{([^{}]*)\}", lambda m: convert(m.group(1), SUB), text)
    text = re.sub(r"\^([A-Za-z0-9+\-=])", lambda m: convert(m.group(1), SUP), text)
    text = re.sub(r"_([A-Za-z0-9+\-=])", lambda m: convert(m.group(1), SUB), text)
    return text.replace("^°", "°")


def _command(match):
    name = match.group(1)
    if name in SPACES:
        return SPACES[name]
    if name in SYMBOLS:
        return SYMBOLS[name]
    if name in GREEK:
        return GREEK[name]
    if name in FUNCTIONS:
        return name
    if name in STRUCTURAL:
        return ""
    return name  # أمر مش معروف: بنسيب اسمه بدل ما نشيل الكلام


def _clean_latex(text):
    """بيحوّل صيغة الموديل الرياضية لنص عادي مقروء: كسور، جذور، أسس، رموز."""
    text = _replace_fracs(text)
    text = _replace_sqrt(text)
    text = re.sub(r"\\([A-Za-z]+|[,;:!\\ ])", _command, text)
    text = text.replace("$", "")
    text = _scripts(text)
    text = text.replace("{", "").replace("}", "")
    return re.sub(r"[ \t]{2,}", " ", text)


# إيموجي ورموز مش موجودة في الخط: بنشيلها بدل ما تطلع مربعات
EMOJI_RE = re.compile(
    "[" "\U0001F000-\U0001FAFF" "\U00002600-\U000027BF" "\U0001F1E6-\U0001F1FF"
    "\u2b00-\u2bff\u2705\u2714\u2716\u2764\ufe0f\u200d\u20e3"
    "\U0001F900-\U0001F9FF" "]+"
)

_COVERAGE = None


def _coverage():
    """مجموعة المحارف اللي الخط المضمّن بيعرف يرسمها (مرة واحدة وبعدين تتخزن)."""
    global _COVERAGE
    if _COVERAGE is None:
        from fontTools.ttLib import TTFont
        with TTFont(FONT_PATH) as font:
            _COVERAGE = set(font.getBestCmap())
    return _COVERAGE


def drop_unsupported(text):
    """بيشيل أي محرف الخط مش عارفه (إيموجي أو رموز غريبة) بدل ما يطلع مربع فاضي."""
    covered = _coverage()
    kept = []
    for char in text:
        if char in "\n\t" or ord(char) in covered or char.isspace():
            kept.append(char)
        elif unicodedata.combining(char):
            kept.append(char)
    return "".join(kept)


def clean_text(text):
    """بينضّف النص من الإيموجي والماركداون وبيوحّد المسافات."""
    text = text or ""
    text = EMOJI_RE.sub("", text)
    text = text.replace("**", "").replace("__", "").replace("`", "")
    text = unicodedata.normalize("NFC", text)
    text = text.replace("\u200b", "").replace("\ufeff", "")
    text = drop_unsupported(text)
    return re.sub(r"[ \t]{2,}", " ", text)


def _wrap_words(pdf, text, width):
    """بيقسم السطر على المسافات حسب عرض السطر بالخط الحالي."""
    words = text.split()
    if not words:
        return [""]
    lines, current = [], ""
    for word in words:
        candidate = (current + " " + word).strip()
        if pdf.get_string_width(candidate) <= width or not current:
            current = candidate
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def _draw_gradient_bar(pdf, y, height=2.4, steps=60):
    width = pdf.w - 2 * pdf.l_margin
    step = width / steps
    for index in range(steps):
        ratio = index / max(steps - 1, 1)
        color = tuple(
            int(ACCENT_A[channel] + (ACCENT_B[channel] - ACCENT_A[channel]) * ratio)
            for channel in range(3)
        )
        pdf.set_fill_color(*color)
        pdf.rect(pdf.l_margin + index * step, y, step + 0.3, height, style="F")


def is_english_text(text):
    """هل النص ده أغلب حروفه لاتينية؟ (نفس قاعدة التطبيق، عشان الملف يتبع الإجابة)"""
    letters = [char for char in (text or "") if char.isalpha()]
    if not letters:
        return False
    latin = sum(1 for char in letters if char.isascii())
    return latin * 10 >= len(letters) * 6


def _draw_header(pdf, question, english=False):
    """ترويسة Aurora: شريط متدرّج، اسم إيما، والسؤال في كارت فاتح.

    الاسم بيفضل «إيما» زي ما هو في اللغتين، واللي بيتغيّر هو الكلام اللي حواليه:
    إجابة إنجليزي بتتكتب من الشمال لليمين بنفس التصميم بالظبط.
    """
    align = "L" if english else "R"
    top = pdf.t_margin
    _draw_gradient_bar(pdf, top, 2.6)

    pdf.set_font("emma", size=19)
    pdf.set_text_color(*NAVY)
    pdf.set_xy(pdf.l_margin, top + 5)
    pdf.cell(pdf.w - 2 * pdf.l_margin, 9, "إيما", align="R")

    pdf.set_font("emma", size=8.6)
    pdf.set_text_color(*MUTED)
    pdf.set_xy(pdf.l_margin, top + 14.5)
    pdf.cell(pdf.w - 2 * pdf.l_margin, 5,
             "Answer from a chat · EMMA" if english else "إجابة من محادثة · EMMA",
             align=align)

    # كارت السؤال
    pdf.set_font("emma", size=10)
    question = clean_text(question).strip() or "بدون سؤال"
    inner = pdf.w - 2 * pdf.l_margin - 12
    lines = _wrap_words(pdf, question, inner)
    card_h = 10 + len(lines) * 6.2
    y = top + 23
    pdf.set_fill_color(*CARD)
    pdf.set_draw_color(224, 217, 250)
    pdf.set_line_width(0.3)
    pdf.rect(pdf.l_margin, y, pdf.w - 2 * pdf.l_margin, card_h, style="DF", round_corners=True, corner_radius=3)

    pdf.set_font("emma", size=7.6)
    pdf.set_text_color(*ACCENT_A)
    pdf.set_xy(pdf.l_margin + 6, y + 2.4)
    pdf.cell(pdf.w - 2 * pdf.l_margin - 12, 4,
             "Question" if english else "السؤال", align=align)

    pdf.set_font("emma", size=10.4)
    pdf.set_text_color(*INK)
    for index, line in enumerate(lines):
        pdf.set_xy(pdf.l_margin + 6, y + 7 + index * 6.2)
        pdf.cell(inner, 6, line, align=align)
    return y + card_h + 7


class AnswerPDF(FPDF):
    def __init__(self, question, english=False):
        super().__init__(format="A4")
        self.question = question
        # اتجاه الصفحة بيتبع لغة الإجابة، والتصميم نفسه ما بيتغيّرش
        self.english = bool(english)
        self.set_margins(17, 15, 17)
        self.set_auto_page_break(True, margin=20)
        self.add_font("emma", "", FONT_PATH)
        self.set_text_shaping(True)
        self.add_page()
        self.body_top = _draw_header(self, question, self.english)
        self.set_y(self.body_top)

    def footer(self):
        if self.page_no() == 1:
            return
        self.set_y(-14)
        self.set_font("emma", size=8)
        self.set_text_color(*MUTED)
        self.cell(0, 6, "إيما", align="L" if self.english else "R")
        self.set_x(self.l_margin)
        self.cell(0, 6, str(self.page_no()), align="C")

    def _space(self, amount):
        if self.get_y() + amount > self.h - self.b_margin:
            self.add_page()
            self.set_y(self.b_margin)
        else:
            self.set_y(self.get_y() + amount)

    def paragraph(self, text, size=BODY_SIZE, color=INK, lead=BODY_LEAD, gap=2.4):
        text = clean_text(text).strip()
        if not text:
            self._space(3)
            return
        self.set_font("emma", size=size)
        self.set_text_color(*color)
        width = self.w - self.l_margin - self.r_margin
        for line in _wrap_words(self, text, width):
            if self.get_y() + lead > self.h - self.b_margin:
                self.add_page()
            draw_line(self, line, self.get_y(), lead,
                      self.w - self.r_margin, self.l_margin)
            self.set_y(self.get_y() + lead)
        self._space(gap)

    def bullet(self, text, marker=BULLET):
        """سطر نقطة أو رقم: العلامة على اليمين والنص وراها بمسافة بادئة."""
        text = clean_text(text).strip()
        self.set_font("emma", size=BODY_SIZE)
        self.set_text_color(*INK)
        right = self.w - self.r_margin
        indent = 7.0
        width = right - self.l_margin - indent
        lines = _wrap_words(self, text, width)
        for index, line in enumerate(lines):
            if self.get_y() + BODY_LEAD > self.h - self.b_margin:
                self.add_page()
            top = self.get_y()
            if self.english:
                if index == 0:
                    self.set_xy(self.l_margin, top)
                    self.cell(indent, BODY_LEAD, clean_text(marker), align="L")
                draw_line(self, line, top, BODY_LEAD, right, self.l_margin + indent)
            else:
                if index == 0:
                    self.set_xy(right - indent, top)
                    self.cell(indent, BODY_LEAD, clean_text(marker), align="R")
                draw_line(self, line, top, BODY_LEAD, right - indent, self.l_margin)
            self.set_y(top + BODY_LEAD)
        self._space(1.2)

    def heading(self, text):
        """عنوان جوّه الإجابة (## كذا): أكبر وسنة أغمق، بمسافة فوقه."""
        text = clean_text(text).strip()
        if not text:
            return
        self._space(2.2)
        self.set_font("emma", size=13.2)
        self.set_text_color(*NAVY)
        width = self.w - self.l_margin - self.r_margin
        for line in _wrap_words(self, text, width):
            if self.get_y() + 8.4 > self.h - self.b_margin:
                self.add_page()
            draw_line(self, line, self.get_y(), 8.4,
                      self.w - self.r_margin, self.l_margin)
            self.set_y(self.get_y() + 8.4)
        self._space(1.6)

    def formula(self, text):
        """سطر معادلة: بيتعرض في سطر لوحده، وكل وحدة فيه بتترسم باتجاهها الصح.

        العربي في السطر بيتكتب من اليمين، والجزء اللاتيني/الرياضي بيتكتب من
        الشمال لليمين جواه، فالأقواس والأرقام مبتتقلبش وسط بعضها.
        """
        text = clean_text(text).strip()
        if not text:
            return
        self.set_font("emma", size=11.2)
        self.set_text_color(*NAVY)
        right = self.w - self.r_margin
        available = right - self.l_margin - 8
        # المسافات بتتشال من أطراف الوحدات وبعدين بنحط فراغ ثابت بينهم،
        # عشان العربي ميلزقش في اللاتيني (1/2و بدل 1/2 و)
        if self.english:
            for line in _wrap_words(self, text, available):
                if self.get_y() + 8 > self.h - self.b_margin:
                    self.add_page()
                self.set_x(self.l_margin + 4)
                self.cell(available, 8, line, align="L")
                self.set_y(self.get_y() + 8)
            self._space(2.4)
            return
        segments = [piece.strip() for piece, _ in direction_segments(text)]
        segments = [piece for piece in segments if piece]
        gap = 1.1
        widths = [self.get_string_width(piece) for piece in segments]
        if sum(widths) + gap * max(0, len(segments) - 1) <= available:
            if self.get_y() + 8 > self.h - self.b_margin:
                self.add_page()
            top = self.get_y()
            x = right - 4
            for index, (segment, width) in enumerate(zip(segments, widths)):
                if index:
                    x -= gap
                x -= width
                self.set_xy(x, top)
                self.cell(width, 8, segment, align="L")
            self.set_y(top + 8)
        else:
            for line in _wrap_words(self, text, available):
                if self.get_y() + 8 > self.h - self.b_margin:
                    self.add_page()
                self.set_x(self.l_margin + 4)
                self.cell(available, 8, line, align="R")
                self.set_y(self.get_y() + 8)
        self._space(2.4)

    def rule(self):
        self._space(2)
        self.set_draw_color(230, 226, 245)
        self.set_line_width(0.2)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self._space(3)


ARABIC_CHAR = re.compile(r"[\u0600-\u06FF]")


def direction_segments(text):
    """بيقسم السطر لوحدات متتالية بنفس الاتجاه (عربي / لاتيني) بالترتيب المنطقي."""
    segments = []
    for char in text:
        arabic = bool(ARABIC_CHAR.match(char))
        if segments and segments[-1][1] == arabic:
            segments[-1][0].append(char)
        else:
            segments.append(([char], arabic))
    return [("".join(chars), arabic) for chars, arabic in segments]


NUM_CHARS = "0-9\u0660-\u0669"
MATH_OPS = "\u00d7\u00f7+\\-\u2212=/\u2044*"
_NUM_ATOM = rf"[{NUM_CHARS}]+(?:[.,][{NUM_CHARS}]+)*"
# تعبير رقمي فيه أكتر من رقم واحد: ٧-٨ و 2 × 5 = 10 و 1990 - 2001
NUM_RUN = re.compile(_NUM_ATOM + rf"(?:\s*[{MATH_OPS}]\s*" + _NUM_ATOM + r")+")
NUM_PIECE = re.compile(rf"[{NUM_CHARS}]+(?:[.,][{NUM_CHARS}]+)*|\s+|[^\s]")


def numeric_spans(text):
    """مواضع التعبيرات الرقمية المتعددة اللي لازم تترسم كوحدة واحدة من الشمال لليمين."""
    return [(match.start(), match.end()) for match in NUM_RUN.finditer(text)]


def line_blocks(text):
    """بيقسم السطر لوحدات بالترتيب المنطقي: (النص، هل هو تعبير رقمي)."""
    blocks = []
    position = 0
    for start, end in numeric_spans(text):
        if start > position:
            blocks.append((text[position:start], False))
        blocks.append((text[start:end], True))
        position = end
    if position < len(text):
        blocks.append((text[position:], False))
    return [block for block in blocks if block[0].strip()]


def visual_atoms(text):
    """ترتيب اللي بيتكتب على الورق من الشمال لليمين، للاختبارات."""
    atoms = []
    for piece, is_number in reversed(line_blocks(text)):
        if is_number:
            atoms.extend(piece for piece in NUM_PIECE.findall(piece) if piece.strip())
        else:
            atoms.append(piece.strip())
    return atoms


def draw_line(pdf, text, y, lead, right, left):
    """بيرسم سطر: النص العربي من اليمين، والتعبير الرقمي وحدة LTR واحدة في مكانه.

    في الإجابة الإنجليزية السطر كله بيتكتب من الشمال، فمفيش داعي لتقسيمه.
    """
    if getattr(pdf, "english", False):
        pdf.set_xy(left, y)
        pdf.cell(right - left, lead, text, align="L")
        return
    blocks = line_blocks(text)
    if not any(is_number for _, is_number in blocks):
        pdf.set_xy(left, y)
        pdf.cell(right - left, lead, text, align="R")
        return
    space = pdf.get_string_width(" ") or 1.0
    plan = []
    pending_space = False
    for raw, is_number in blocks:
        gap = space if (pending_space or raw[:1].isspace()) else 0.0
        body = raw.strip()
        atoms = NUM_PIECE.findall(body) if is_number else [body]
        plan.append((atoms, gap))
        pending_space = raw[-1:].isspace()
    widths = [[pdf.get_string_width(atom) for atom in atoms] for atoms, _ in plan]
    total = sum(sum(row) for row in widths) + sum(gap for _, gap in plan)
    if total > right - left:
        pdf.set_xy(left, y)
        pdf.cell(right - left, lead, text, align="R")
        return
    x = right
    for index, ((atoms, _), row) in enumerate(zip(plan, widths)):
        x -= sum(row)
        inner = x
        for atom, width in zip(atoms, row):
            pdf.set_xy(inner, y)
            pdf.cell(width, lead, atom, align="L")
            inner += width
        if index + 1 < len(plan):
            x -= plan[index + 1][1]


def table_row(line):
    """صف جدول ماركداون → خلاياه. بيرجع None لسطر الفواصل (|---|---|)."""
    cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
    if all(re.fullmatch(r":?-{2,}:?", cell or "-") for cell in cells):
        return None
    cells = [cell for cell in cells if cell]
    return cells or None


def _is_bullet(line):
    return bool(re.match(r"^\s*(?:[-*•]|\d+[.)])\s+", line))


def _bullet_parts(line):
    """(العلامة, النص): الأرقام بتفضل أرقام زي ما هي، والنقط بتتحول لنقطة واحدة."""
    match = re.match(r"^\s*(?:([-*•])|(\d+[.)]))\s+(.*)$", line)
    if not match:
        return BULLET, line.strip()
    marker = BULLET if match.group(1) else match.group(2)
    return marker, match.group(3)


def _is_formula(line):
    """سطر معادلة: فيه رموز رياضية أو لاتيني مع أرقام، ومفيهوش كلام عربي كتير."""
    core = _clean_latex(line).strip()
    if not core:
        return False
    if not re.search(r"[=+→×÷^]|\\[a-z]+", line):
        return False
    arabic = len(re.findall(r"[\u0600-\u06FF]", core))
    latin = len(re.findall(r"[A-Za-z]", core))
    return latin >= 2 and arabic <= 3


def build_answer_pdf(question, answer):
    """بيرجّع bytes لملف PDF فيه السؤال والإجابة، بستايل Aurora.

    الاتجاه بيتبع لغة الإجابة نفسها: إجابة إنجليزي تطلع من الشمال لليمين،
    والعربي زي ما هو بالظبط.
    """
    pdf = AnswerPDF(question or "", english=is_english_text(answer))
    body = (answer or "").strip()
    if not body:
        pdf.paragraph("مفيش إجابة لسه.", color=MUTED)
    for raw_line in body.split("\n"):
        line = raw_line.rstrip()
        if not line.strip():
            pdf._space(3)
            continue
        if line.strip() in ("---", "***"):
            pdf.rule()
            continue
        if line.strip().startswith("|"):
            row = table_row(line)
            if row is None:
                continue
            pdf.bullet(" · ".join(row), "·")
            continue
        if line.strip().startswith("```"):
            continue
        if _is_bullet(line):
            marker, text = _bullet_parts(line)
            pdf.bullet(text, marker)
            continue
        heading = re.match(r"^\s*#{1,6}\s+(.*)$", line)
        if heading:
            pdf.heading(heading.group(1))
            continue
        if _is_formula(line):
            pdf.formula(_clean_latex(line))
            continue
        pdf.paragraph(_clean_latex(line))
    buffer = io.BytesIO()
    pdf.output(buffer)
    return buffer.getvalue()


def build_answer_pdf_safe(question, answer, builder=None):
    """زي build_answer_pdf بس مبيرميش: بيرجع (الملف، None) أو (None، العطل).

    اللي بيستخدمه بيعرض بديل للمستخدم ويسجّل العطل بدل ما الزرار يختفي في صمت.
    """
    build = builder or build_answer_pdf
    try:
        return build(question, answer), None
    except Exception as error:  # العطل بيرجع لصاحبه، مش بيتخفي هنا
        return None, error


def pdf_filename(question):
    """اسم الملف من السؤال نفسه، منظّف من الرموز اللي بتكسر أسماء الملفات."""
    text = clean_text(question).strip()
    text = re.sub(r"[\\/:*?\"<>|\n\r\t]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip(" .")
    if len(text) > 48:
        text = text[:48].rsplit(" ", 1)[0]
    return f"إيما - {text or 'إجابة'}.pdf"
