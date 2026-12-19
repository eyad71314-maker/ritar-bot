"""تصدير إجابة رفاعي كملف PDF عربي مرتب.

العربي في الـPDF بيفشل عادةً لثلاث أسباب: الحروف بتطلع منفصلة، السطر بيتقرا من
الشمال لليمين، والخط مش مضمّن فبيطلع مربعات. هنا اتعالجوا التلاتة:
- الخط مضمّن في الملف نفسه (fonts/RifaiArabic-Regular.ttf جوه الريبو).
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
                         "fonts", "RifaiArabic-Regular.ttf")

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

LATEX_WORDS = {
    "rightarrow": "→", "to": "→", "longrightarrow": "⟶", "leftarrow": "←",
    "leftrightarrow": "↔", "times": "×", "div": "÷", "cdot": "·", "pm": "±",
    "approx": "≈", "leq": "≤", "le": "≤", "geq": "≥", "ge": "≥", "neq": "≠",
    "Delta": "Δ", "alpha": "α", "beta": "β", "gamma": "γ", "theta": "θ",
    "lambda": "λ", "mu": "μ", "pi": "π", "rho": "ρ", "sigma": "σ", "omega": "ω",
    "infty": "∞", "sum": "∑", "int": "∫", "sqrt": "√", "degree": "°",
    "left": "", "right": "", "text": "", "mathrm": "", "mathbf": "",
    "quad": "  ", "qquad": "   ", ",": " ", ";": " ", ":": " ", "!": "",
    "\\": "\n",
}

# إيموجي ورموز مش موجودة في الخط: بنشيلها بدل ما تطلع مربعات
EMOJI_RE = re.compile(
    "[" "\U0001F000-\U0001FAFF" "\U00002600-\U000027BF" "\U0001F1E6-\U0001F1FF"
    "\u2b00-\u2bff\u2705\u2714\u2716\u2764\ufe0f\u200d\u20e3"
    "\U0001F900-\U0001F9FF" "\U0001F1E6-\U0001F1FF" "]+"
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


def _clean_latex(text):
    """بيحوّل صيغة الموديل الرياضية لنص عادي مقروء: $، \\text، _4، ^2، \\times، \\frac."""
    def _word(match):
        return LATEX_WORDS.get(match.group(1), "")

    # الكسور الأول قبل ما الأقواس تتشال: \frac{1}{2} بتطلع 1/2
    text = re.sub(r"\\frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}", r"\1/\2", text)
    text = re.sub(r"\\([A-Za-z]+|[,;:!\\])", _word, text)
    text = text.replace("$", "").replace("{", "").replace("}", "")

    def _sub(match):
        digits = match.group(1)
        return "".join(SUB_DIGITS[int(d)] if d.isdigit() else d for d in digits)

    def _sup(match):
        digits = match.group(1)
        return "".join(SUP_DIGITS[int(d)] if d.isdigit() else d for d in digits)

    text = re.sub(r"_\{?([0-9A-Za-z])\}?", _sub, text)
    text = re.sub(r"\^\{?([0-9])\}?", _sup, text)
    return text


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


def _draw_header(pdf, question):
    """ترويسة Aurora: شريط متدرّج، اسم رفاعي، والسؤال في كارت فاتح."""
    top = pdf.t_margin
    _draw_gradient_bar(pdf, top, 2.6)

    pdf.set_font("rifai", size=19)
    pdf.set_text_color(*NAVY)
    pdf.set_xy(pdf.l_margin, top + 5)
    pdf.cell(pdf.w - 2 * pdf.l_margin, 9, "رفاعي", align="R")

    pdf.set_font("rifai", size=8.6)
    pdf.set_text_color(*MUTED)
    pdf.set_xy(pdf.l_margin, top + 14.5)
    pdf.cell(pdf.w - 2 * pdf.l_margin, 5, "إجابة من محادثة · ritar-bot", align="R")

    # كارت السؤال
    pdf.set_font("rifai", size=10)
    question = clean_text(question).strip() or "بدون سؤال"
    inner = pdf.w - 2 * pdf.l_margin - 12
    lines = _wrap_words(pdf, question, inner)
    card_h = 10 + len(lines) * 6.2
    y = top + 23
    pdf.set_fill_color(*CARD)
    pdf.set_draw_color(224, 217, 250)
    pdf.set_line_width(0.3)
    pdf.rect(pdf.l_margin, y, pdf.w - 2 * pdf.l_margin, card_h, style="DF", round_corners=True, corner_radius=3)

    pdf.set_font("rifai", size=7.6)
    pdf.set_text_color(*ACCENT_A)
    pdf.set_xy(pdf.l_margin + 6, y + 2.4)
    pdf.cell(pdf.w - 2 * pdf.l_margin - 12, 4, "السؤال", align="R")

    pdf.set_font("rifai", size=10.4)
    pdf.set_text_color(*INK)
    for index, line in enumerate(lines):
        pdf.set_xy(pdf.l_margin + 6, y + 7 + index * 6.2)
        pdf.cell(inner, 6, line, align="R")
    return y + card_h + 7


class AnswerPDF(FPDF):
    def __init__(self, question):
        super().__init__(format="A4")
        self.question = question
        self.set_margins(17, 15, 17)
        self.set_auto_page_break(True, margin=20)
        self.add_font("rifai", "", FONT_PATH)
        self.set_text_shaping(True)
        self.add_page()
        self.body_top = _draw_header(self, question)
        self.set_y(self.body_top)

    def footer(self):
        if self.page_no() == 1:
            return
        self.set_y(-14)
        self.set_font("rifai", size=8)
        self.set_text_color(*MUTED)
        self.cell(0, 6, "رفاعي", align="R")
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
        self.set_font("rifai", size=size)
        self.set_text_color(*color)
        width = self.w - self.l_margin - self.r_margin
        for line in _wrap_words(self, text, width):
            if self.get_y() + lead > self.h - self.b_margin:
                self.add_page()
            self.set_x(self.l_margin)
            self.cell(width, lead, line, align="R")
            self.set_y(self.get_y() + lead)
        self._space(gap)

    def bullet(self, text, marker=BULLET):
        """سطر نقطة أو رقم: العلامة على اليمين والنص وراها بمسافة بادئة."""
        text = clean_text(text).strip()
        self.set_font("rifai", size=BODY_SIZE)
        self.set_text_color(*INK)
        right = self.w - self.r_margin
        indent = 7.0
        width = right - self.l_margin - indent
        lines = _wrap_words(self, text, width)
        for index, line in enumerate(lines):
            if self.get_y() + BODY_LEAD > self.h - self.b_margin:
                self.add_page()
            top = self.get_y()
            if index == 0:
                self.set_xy(right - indent, top)
                self.cell(indent, BODY_LEAD, clean_text(marker), align="R")
            self.set_xy(self.l_margin, top)
            self.cell(width, BODY_LEAD, line, align="R")
            self.set_y(top + BODY_LEAD)
        self._space(1.2)

    def heading(self, text):
        """عنوان جوّه الإجابة (## كذا): أكبر وسنة أغمق، بمسافة فوقه."""
        text = clean_text(text).strip()
        if not text:
            return
        self._space(2.2)
        self.set_font("rifai", size=13.2)
        self.set_text_color(*NAVY)
        width = self.w - self.l_margin - self.r_margin
        for line in _wrap_words(self, text, width):
            if self.get_y() + 8.4 > self.h - self.b_margin:
                self.add_page()
            self.set_x(self.l_margin)
            self.cell(width, 8.4, line, align="R")
            self.set_y(self.get_y() + 8.4)
        self._space(1.6)

    def formula(self, text):
        """سطر معادلة: بيتعرض في سطر لوحده، أصغر شوية، وبمسافة من الجانبين."""
        text = clean_text(text).strip()
        if not text:
            return
        self.set_font("rifai", size=11.2)
        self.set_text_color(*NAVY)
        width = self.w - self.l_margin - self.r_margin - 8
        for line in _wrap_words(self, text, width):
            if self.get_y() + 8 > self.h - self.b_margin:
                self.add_page()
            self.set_x(self.l_margin + 4)
            self.cell(width, 8, line, align="R")
            self.set_y(self.get_y() + 8)
        self._space(2.4)

    def rule(self):
        self._space(2)
        self.set_draw_color(230, 226, 245)
        self.set_line_width(0.2)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self._space(3)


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
    """بيرجّع bytes لملف PDF فيه السؤال والإجابة، بستايل Aurora."""
    pdf = AnswerPDF(question or "")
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


def pdf_filename(question):
    """اسم الملف من السؤال نفسه، منظّف من الرموز اللي بتكسر أسماء الملفات."""
    text = clean_text(question).strip()
    text = re.sub(r"[\\/:*?\"<>|\n\r\t]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip(" .")
    if len(text) > 48:
        text = text[:48].rsplit(" ", 1)[0]
    return f"رفاعي - {text or 'إجابة'}.pdf"
