# -*- coding: utf-8 -*-
"""طبقة الأرقام الحيّة: أسعار وطقس ونتايج وجداول، عربي وإنجليزي.

اتنقلت من app.py عشان الملف كان قرب من حد الرفع. الموديول ده مش بيعرف حاجة عن
الصفحة ولا عن ستريمليت: بياخد السؤال ويرجّع (نص، مصادر) أو None.
"""
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from html import unescape
from zoneinfo import ZoneInfo

from prompts import (AR_DIGITS, EN_CITY, EN_COUNTRY, EN_CURRENCY,
                     EN_CURRENCY_WORDS, EN_MONTHS, EN_TEAM, EN_WEATHER,
                     EN_WEEKDAYS)

CAIRO = ZoneInfo("Africa/Cairo")
MONTHS = ("يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
          "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر")


# ===== حاجات مشتركة مع app.py =====
# app.py بيستبدلها بنسخته بعد الاستيراد، عشان يفضل مصدر واحد للحقيقة. النسخ
# اللي تحت دي احتياطية بس: لو الاستبدال اتمنع لأي سبب، الموديول بيفضل شغال.
def log_error(tag, error):
    """يسجّل عطل من غير ما يوقف الرد."""
    try:
        print(f"[emma:{tag}] {error!r}", file=sys.stderr, flush=True)
    except Exception:
        pass


def is_latin_text(text):
    """هل النص ده أغلب حروفه لاتينية؟"""
    letters = [char for char in (text or "") if char.isalpha()]
    if not letters:
        return False
    latin = sum(1 for char in letters if char.isascii())
    return latin * 10 >= len(letters) * 6


def format_reply_time(generated_at, include_year=False):
    """وقت الرد بالعربي: 23 ديسمبر، 9:45 مساءً."""
    day = f"{generated_at.day} {MONTHS[generated_at.month - 1]}"
    if include_year:
        day += f" {generated_at.year}"
    hour = generated_at.hour % 12 or 12
    period = "صباحًا" if generated_at.hour < 12 else "مساءً"
    return f"{day}، {hour}:{generated_at.minute:02d} {period}"


BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
WIKI_UA = "EMMABot/1.0 (https://github.com/eyad71314-maker/ritar-bot)"
LIVE_API_TIMEOUT = 4


def http_get(url, timeout=15, user_agent="Mozilla/5.0"):
    """GET بسيط بيرجّع (الحالة، البايتات، الترميز)."""
    request = urllib.request.Request(url, headers={"User-Agent": user_agent})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.status, response.read(), response.headers.get_content_charset()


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
                line = (f"• آخر ماتش {sports['team']}: {home} {home_score} - {away_score}"
                        f"\u200f {away}")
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
            line = (f"• {home} {event.get('intHomeScore')} - {event.get('intAwayScore')}"
                    f"\u200f {away}")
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
