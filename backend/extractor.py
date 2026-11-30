"""Structured entity extraction and voice-correction parser.

Converts multilingual dictated text (English, Hindi, Marathi, including
colloquial legal terms such as 'bhaada', 'kirayedar', 'vikreta', 'kreta',
'mulya', 'khasra', 'rakba', 'bayana') into strictly validated schema dictionaries.

Works deterministically with zero external API keys, and optionally enhances
extraction with OpenAI structured JSON output when OPENAI_API_KEY is set.
Every extracted dictionary is passed through ``validate_template_fields`` to
guarantee no unapproved variables or generated legal clauses ever appear.
"""

from __future__ import annotations

import calendar
import json
import re
from datetime import datetime
from typing import Any

from backend.config import Settings, SupportedDocumentType, SupportedLanguage
from backend.schemas import DOCUMENT_SCHEMA_MAP, REQUIRED_FOR_FINAL_PRINT
from backend.validator import validate_template_fields

_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

_MP_CITIES: dict[str, str] = {
    "bhopal": "Bhopal, Madhya Pradesh",
    "भोपाल": "Bhopal, Madhya Pradesh",
    "indore": "Indore, Madhya Pradesh",
    "इंदौर": "Indore, Madhya Pradesh",
    "jabalpur": "Jabalpur, Madhya Pradesh",
    "जबलपुर": "Jabalpur, Madhya Pradesh",
    "gwalior": "Gwalior, Madhya Pradesh",
    "ग्वालियर": "Gwalior, Madhya Pradesh",
    "ujjain": "Ujjain, Madhya Pradesh",
    "उज्जैन": "Ujjain, Madhya Pradesh",
    "sagar": "Sagar, Madhya Pradesh",
    "सागर": "Sagar, Madhya Pradesh",
    "rewa": "Rewa, Madhya Pradesh",
    "रीवा": "Rewa, Madhya Pradesh",
    "satna": "Satna, Madhya Pradesh",
    "सतना": "Satna, Madhya Pradesh",
    "dewas": "Dewas, Madhya Pradesh",
    "देवास": "Dewas, Madhya Pradesh",
    "ratlam": "Ratlam, Madhya Pradesh",
    "रतलाम": "Ratlam, Madhya Pradesh",
}

_EN_UNITS: dict[str, int] = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
}
_EN_TENS: dict[str, int] = {
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}

# Common Hindi / Marathi spoken numbers frequently produced by Whisper
_INDIC_WORD_NUMBERS: dict[str, int] = {
    "एक": 1, "दो": 2, "दोन": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5, "पाच": 5,
    "छह": 6, "सहा": 6, "सात": 7, "आठ": 8, "नौ": 9, "नऊ": 9, "दस": 10, "दहा": 10,
    "ग्यारह": 11, "अकरा": 11, "बारह": 12, "बारा": 12, "पंद्रह": 15, "पंधरा": 15,
    "बीस": 20, "वीस": 20, "पच्चीस": 25, "पंचवीस": 25, "तीस": 30,
    "पैंतीस": 35, "पस्तीस": 35, "चालीस": 40, "चाळीस": 40,
    "पैंतालीस": 45, "पंचेचाळीस": 45, "पचास": 50, "पन्नास": 50,
    "साठ": 60, "सत्तर": 70, "अस्सी": 80, "ऐंशी": 80, "नब्बे": 90, "नव्वद": 90,
    "सौ": 100, "शंभर": 100,
    "ek": 1, "do": 2, "teen": 3, "char": 4, "paanch": 5, "panch": 5,
    "das": 10, "pandrah": 15, "bees": 20, "pachis": 25, "tees": 30,
    "chalis": 40, "pachaas": 50, "pachas": 50,
}

_SCALE_PATTERN = r"(crores?|cr|करोड़|कोटी|lakhs?|lacs?|लाख|thousands?|haza+r|haja+r|हजार|hundred|k)"


def _spoken_english_phrase_to_int(phrase: str) -> int | None:
    """Convert an English number-word phrase (0-999) such as 'forty five' to an int."""
    tokens = [t for t in re.split(r"[\s-]+", phrase.strip().lower()) if t and t != "and"]
    if not tokens:
        return None
    total = 0
    current = 0
    matched_any = False
    for tok in tokens:
        if tok in _EN_UNITS:
            current += _EN_UNITS[tok]
            matched_any = True
        elif tok in _EN_TENS:
            current += _EN_TENS[tok]
            matched_any = True
        elif tok == "hundred" and current > 0:
            current *= 100
            matched_any = True
        else:
            return None
    total += current
    return total if matched_any else None


def _normalize_spoken_numbers(text: str) -> str:
    """Replace spoken English/Hindi/Marathi number words before scale words with digits."""
    en_word = "|".join(sorted({*_EN_UNITS.keys(), *_EN_TENS.keys()}, key=len, reverse=True))
    en_phrase_re = re.compile(
        rf"\b((?:{en_word})(?:[\s-]+(?:and[\s-]+)?(?:{en_word}|hundred))*)\s+({_SCALE_PATTERN})\b",
        re.IGNORECASE,
    )

    def _replace_en(m: re.Match[str]) -> str:
        num = _spoken_english_phrase_to_int(m.group(1))
        if num is None:
            return m.group(0)
        return f"{num} {m.group(2)}"

    out = en_phrase_re.sub(_replace_en, text)

    indic_word = "|".join(sorted(_INDIC_WORD_NUMBERS.keys(), key=len, reverse=True))
    indic_re = re.compile(
        rf"(?<![A-Za-z\u0900-\u097F])({indic_word})\s+({_SCALE_PATTERN})(?![A-Za-z\u0900-\u097F])",
        re.IGNORECASE | re.UNICODE,
    )

    def _replace_indic(m: re.Match[str]) -> str:
        word = m.group(1).lower()
        val = _INDIC_WORD_NUMBERS.get(word) or _INDIC_WORD_NUMBERS.get(m.group(1))
        if val is None:
            return m.group(0)
        return f"{val} {m.group(2)}"

    out = indic_re.sub(_replace_indic, out)
    # Normalize "142 slash 2" -> "142/2" for Khasra / survey numbers
    out = re.sub(r"(\d+)\s*(?:slash|बटे|oblique)\s*(\d+)", r"\1/\2", out, flags=re.IGNORECASE)
    return out


_INDIC_MONTHS: dict[str, str] = {
    "जनवरी": "January", "जानेवारी": "January",
    "फरवरी": "February", "फेब्रुवारी": "February",
    "मार्च": "March",
    "अप्रैल": "April", "एप्रिल": "April",
    "मई": "May", "मे": "May",
    "जून": "June",
    "जुलाई": "July", "जुलै": "July",
    "अगस्त": "August", "ऑगस्ट": "August",
    "सितंबर": "September", "सप्टेंबर": "September",
    "अक्टूबर": "October", "ऑक्टोबर": "October",
    "नवंबर": "November", "नोव्हेंबर": "November",
    "दिसंबर": "December", "डिसेंबर": "December",
}


def _normalize_indic_months(text: str) -> str:
    """Convert Hindi/Marathi month names to English month names for uniform date parsing."""
    for indic, eng in _INDIC_MONTHS.items():
        if indic in text:
            text = text.replace(indic, eng)
    return text


def _normalize_text(text: str) -> str:
    """Convert Devanagari numerals, Indic months, & spoken number phrases."""
    normalized = text.translate(_DEVANAGARI_DIGITS)
    normalized = " ".join(normalized.split())
    normalized = _normalize_indic_months(normalized)
    return _normalize_spoken_numbers(normalized)


def parse_indian_amount(raw: str) -> float | None:
    """Parse INR numbers with Indian scale words (thousand/hazar, lakh, crore)."""
    if not raw:
        return None
    cleaned = _normalize_spoken_numbers(raw.translate(_DEVANAGARI_DIGITS)).lower().replace(",", "").strip()
    match = re.search(
        r"(?:rs\.?|inr|₹)?\s*(\d+(?:\.\d+)?)\s*"
        r"(crores?|cr|करोड़|कोटी|lakhs?|lacs?|लाख|thousands?|haza+r|haja+r|हजार|hundred|k)?",
        cleaned,
        re.IGNORECASE,
    )
    if not match:
        return None
    value = float(match.group(1))
    unit = (match.group(2) or "").lower()
    if unit in {"crore", "crores", "cr", "करोड़", "कोटी"}:
        value *= 10_000_000
    elif unit in {"lakh", "lakhs", "lac", "lacs", "लाख"}:
        value *= 100_000
    elif unit in {"thousand", "thousands", "hazar", "hazaar", "hajar", "hajaar", "हजार", "k"}:
        value *= 1_000
    elif unit == "hundred":
        value *= 100
    return round(value, 2)


def _add_months_to_date_str(date_str: str, months: int = 11) -> str:
    """Best-effort calculation of lease end date (start + 11 months)."""
    cleaned = re.sub(r"(\d{1,2})(?:st|nd|rd|th)\b", r"\1", date_str.strip(), flags=re.IGNORECASE)
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d %B %Y", "%d %b %Y"):
        try:
            dt = datetime.strptime(cleaned, fmt)
            total_months = dt.month - 1 + months
            year = dt.year + total_months // 12
            month = total_months % 12 + 1
            day = min(dt.day, calendar.monthrange(year, month)[1])
            end_dt = dt.replace(year=year, month=month, day=day)
            return end_dt.strftime("%d/%m/%Y")
        except ValueError:
            continue
    return ""


def _clean_captured_value(val: str) -> str:
    """Trim trailing punctuation, Hindi/Marathi postpositions, and spoken filler."""
    val = val.strip(" .,:;-।")
    val = re.sub(
        r"\s+(?:and|with|at|having|who|whose|residing|dated|hai|hain|ahe|"
        r"और|तथा|आणि|का|की|के|चे|ची|चा|है|हैं|आहे)$",
        "",
        val,
        flags=re.IGNORECASE,
    )
    return val.strip(" .,:;-।")


def _first_match(text: str, patterns: list[str]) -> str:
    """Return the first non-empty regex group(1) match across candidate patterns."""
    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE | re.UNICODE)
        if m and m.group(1):
            cleaned = _clean_captured_value(m.group(1))
            if cleaned:
                return cleaned
    return ""


def _extract_amount_by_keywords(text: str, keywords: list[str]) -> float | None:
    """Find an INR amount following or preceding any of the given keywords."""
    kw_group = "|".join(keywords)
    amt_pattern = (
        r"(?:rs\.?|inr|₹)?\s*\d[\d,]*(?:\.\d+)?"
        r"(?:\s*(?:crores?|cr|करोड़|कोटी|lakhs?|lacs?|लाख|thousands?|haza+r|haja+r|हजार|hundred|k))?"
    )
    patterns = [
        rf"(?<![A-Za-z\u0900-\u097F])(?:{kw_group})\s*(?:is|of|will\s+be|amount|rashi|रकम|राशि|rs\.?|inr|₹|:|-|=|में|का|की|के|रुपये|रुपए|आहे|हैं|है)?\s*({amt_pattern})",
        rf"({amt_pattern})\s*(?:rupees|rs\.?|inr|रुपये|रुपए)?\s*(?:per\s*month|monthly|प्रति\s*माह|मासिक|महीना|mahina|में|as|for)?\s*(?:{kw_group})(?![A-Za-z\u0900-\u097F])",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE | re.UNICODE)
        if m:
            parsed = parse_indian_amount(m.group(1))
            if parsed is not None and parsed > 0:
                return parsed
    return None


def _detect_mp_place(text: str) -> str:
    """Detect a Madhya Pradesh city/place mentioned in the transcript."""
    lower = text.lower()
    for token, canonical in _MP_CITIES.items():
        if token in lower or token in text:
            return canonical
    return ""


def _extract_date_near(text: str, keywords: list[str]) -> str:
    """Extract a date before or after keywords (handles English, Hindi, and Marathi order)."""
    kw_group = "|".join(keywords)
    date_pat = (
        r"(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}"
        r"|\d{1,2}(?:st|nd|rd|th)?\s+(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
        r"jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
        r"\s+\d{4})"
    )
    patterns = [
        rf"(?:{kw_group})\s*(?:is|on|from|date|दिनांक|तारीख|पासून|से|:|-)?\s*{date_pat}",
        rf"{date_pat}\s*(?:से|पासून|को|तक|पर्यंत|onwards)?\s*(?:{kw_group})",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE | re.UNICODE)
        if m:
            return re.sub(r"(\d{1,2})(?:st|nd|rd|th)\b", r"\1", m.group(1).strip(), flags=re.IGNORECASE)
    return ""


def _extract_rental_deterministic(text: str) -> dict[str, Any]:
    """Deterministic multilingual extractor for MP 11-Month Rental Agreement."""
    fields: dict[str, Any] = {}
    wb = r"(?<![A-Za-z\u0900-\u097F])"
    name_bridge = (
        r"(?:name\s+is|ka\s+naam|ki\s+naam|चे\s*नाव|का\s*नाम|की\s*नाम|"
        r"name|is|are|:|-)"
    )
    stop = (
        r"(?=,|;|।|\.(?:\s|$)|\n|\band\b|\btenant\b|\bkirayedar\b|\bbhadekaru\b|\blandlord\b|"
        r"\bowner\b|\bmakan\s*malik\b|\bproperty\b|\brent\b|\bkiraya\b|\bbha?da\b|"
        r"\bdeposit\b|\bamanat\b|\bstart|\bfrom\b|\bdated\b|\bwitness|\bs/o\b|\bw/o\b|\bd/o\b|"
        r"\bhis\b|\bher\b|\bresiding\b|\bhai\b|\baddress\b|"
        r"किरायेदार|भाडेकरू|मकान\s*मालिक|किराया|भाडं|भाडे|अमानत|पता|पत्ता|दिनांक|तारीख|हैं|है|आहे|$)"
    )

    sov_name = r"((?:(?!\s(?:और|तथा|आणि|and|है|हैं|आहे)\s)[A-Za-z\u0900-\u097F.\s]){2,45}?)"

    landlord = _first_match(
        text,
        [
            rf"{wb}(?:landlord|makan\s*malik|makaan\s*malik|owner|licensor|first\s*party|घरमालक|मकान\s*मालिक)(?!\s*(?:हैं|है|हूँ|आहे|और|तथा|आणि))\s*(?:{name_bridge}\s*)*([A-Za-z\u0900-\u097F.\s]{{2,60}}?){stop}",
            rf"(?:^|[.,;।\n]|(?:और|तथा|आणि|and)\s+){sov_name}\s+(?:landlord|makan\s*malik|मकान\s*मालिक|घरमालक)\s*(?:हैं|है|हूँ|आहे|is)",
        ],
    )
    if landlord:
        fields["landlord_name"] = landlord

    tenant = _first_match(
        text,
        [
            rf"{wb}(?:tenant|kirayedar|kirayedaar|bhadekaru|licensee|second\s*party|किरायेदार|भाडेकरू)(?!\s*(?:हैं|है|हूँ|आहे|और|तथा|आणि))\s*(?:{name_bridge}\s*)*([A-Za-z\u0900-\u097F.\s]{{2,60}}?){stop}",
            rf"(?:^|[.,;।\n]|(?:और|तथा|आणि|and)\s+){sov_name}\s+(?:tenant|kirayedar|bhadekaru|किरायेदार|भाडेकरू)\s*(?:हैं|है|हूँ|आहे|is)",
        ],
    )
    if tenant:
        fields["tenant_name"] = tenant

    landlord_father = _first_match(
        text,
        [
            rf"{wb}(?:landlord|makan\s*malik|owner|मकान\s*मालिक|घरमालक)[^.;।\n]{{2,70}}?(?:s/o|w/o|d/o|son\s+of|wife\s+of|daughter\s+of|पिता|पती)\s*(?:is|:|-)?\s*([A-Za-z\u0900-\u097F.\s]{{2,50}}?){stop}",
        ],
    )
    if landlord_father:
        fields["landlord_father_or_spouse"] = landlord_father

    tenant_father = _first_match(
        text,
        [
            rf"{wb}(?:tenant|kirayedar|bhadekaru|किरायेदार|भाडेकरू)[^.;।\n]{{2,70}}?(?:s/o|w/o|d/o|son\s+of|wife\s+of|daughter\s+of|पिता|पती)\s*(?:is|:|-)?\s*([A-Za-z\u0900-\u097F.\s]{{2,50}}?){stop}",
        ],
    )
    if tenant_father:
        fields["tenant_father_or_spouse"] = tenant_father

    landlord_addr = _first_match(
        text,
        [
            rf"{wb}(?:landlord|owner|makan\s*malik|मालिक|घरमालक)\s*(?:address|ka\s*pata|pata|पता|पत्ता)\s*(?:is|hai|हैं|है|आहे|:|-)?\s*([^;।\n]{{5,180}}?)(?=\.|,|;|।|\btenant\b|\bkirayedar\b|\bproperty\b|किरायेदार|भाडेकरू|$)",
        ],
    )
    if landlord_addr:
        fields["landlord_address"] = landlord_addr

    tenant_addr = _first_match(
        text,
        [
            rf"{wb}(?:tenant|kirayedar|bhadekaru|किरायेदार|भाडेकरू)\s*(?:address|permanent\s*address|ka\s*pata|pata|पता|पत्ता)\s*(?:is|hai|हैं|है|आहे|:|-)?\s*([^;।\n]{{5,180}}?)(?=\.|,|;|।|\bproperty\b|\brent\b|\bkiraya\b|किराया|भाडे|$)",
        ],
    )
    if tenant_addr:
        fields["tenant_address"] = tenant_addr

    prop_addr = _first_match(
        text,
        [
            rf"{wb}(?:property\s*address|rented\s*(?:property|premises|flat|house)|premises\s*(?:is\s*)?at|house\s*(?:is\s*)?at|flat\s*(?:is\s*)?at|मकान\s*का\s*पता|किराये\s*का\s*पता|जागेचा\s*पत्ता)\s*(?:is|at|hai|हैं|है|आहे|:|-)?\s*([^;।\n]{{5,220}}?)(?=\.|;|।|\bmonthly\b|\brent\b|\bkiraya\b|\bbha?da\b|\bdeposit\b|\bamanat\b|\bstart|किराया|भाडे|भाडं|अमानत|अनामत|जमानत|$)",
            r"(?:^|[.,;।\n])\s*(?:address|पता|पत्ता)\s*(?:is|hai|हैं|है|आहे|:|-)?\s*([^;।\n]{5,220}?)(?=\.|;|।|\bmonthly\b|\brent\b|\bkiraya\b|\bbha?da\b|\bdeposit\b|\bamanat\b|किराया|भाडे|भाडं|अमानत|अनामत|जमानत|$)",
        ],
    )
    if prop_addr:
        fields["property_address"] = prop_addr

    prop_desc = _first_match(
        text,
        [
            r"\b(\d\s*(?:BHK|RK)\s*(?:residential\s*)?(?:flat|apartment|house|portion|floor)?(?:\s*on\s*\w+\s*floor)?)\b",
            r"(?:property\s*description|flat\s*type)\s*(?:is|:|-)?\s*([^,.;।\n]{3,100})",
        ],
    )
    if prop_desc:
        fields["property_description"] = prop_desc

    rent = _extract_amount_by_keywords(
        text,
        [
            "monthly rent",
            "rent",
            "kiraya",
            "kiraaya",
            "bhaada",
            "bhada",
            "मासिक किराया",
            "किराया",
            "मासिक भाडे",
            "भाडे",
            "भाडं",
        ],
    )
    if rent is not None:
        fields["monthly_rent_inr"] = rent

    deposit = _extract_amount_by_keywords(
        text,
        [
            "security deposit",
            "deposit",
            "amanat",
            "jamaanat",
            "jamanat",
            "अमानत",
            "जमानत",
            "डिपॉजिट",
            "अनामत",
        ],
    )
    if deposit is not None:
        fields["security_deposit_inr"] = deposit

    start_date = _extract_date_near(
        text,
        ["start date", "starting from", "commencing from", "lease from", "from", "शुरू", "प्रारंभ", "पासून"],
    )
    if start_date:
        fields["lease_start_date"] = start_date
        computed_end = _add_months_to_date_str(start_date, 11)
        if computed_end:
            fields["lease_end_date"] = computed_end

    end_date = _extract_date_near(text, ["end date", "ending on", "till", "समाप्ति", "पर्यंत"])
    if end_date:
        fields["lease_end_date"] = end_date

    exec_date = _extract_date_near(text, ["execution date", "dated", "date", "दिनांक", "तारीख"])
    if exec_date:
        fields["execution_date"] = exec_date
    elif start_date:
        fields["execution_date"] = start_date

    place = _detect_mp_place(text)
    if place:
        fields["execution_place"] = place

    due_match = re.search(
        r"(?:due\s*(?:on|by)|every\s*month\s*(?:by|on))\s*(?:the\s*)?(\d{1,2})(?:st|nd|rd|th)?",
        text,
        re.IGNORECASE,
    )
    if due_match:
        day = int(due_match.group(1))
        if 1 <= day <= 28:
            fields["rent_due_day"] = day

    notice_match = re.search(
        r"(\d)\s*(?:month|months|महीने|माह|महिने)\s*(?:notice|नोटिस|नोटीस)",
        text,
        re.IGNORECASE,
    )
    if notice_match:
        months = int(notice_match.group(1))
        if 1 <= months <= 6:
            fields["notice_period_months"] = months

    estamp = _first_match(
        text,
        [r"(?:e-?stamp\s*(?:no\.?|number)?|stamp\s*(?:paper)?\s*(?:no\.?|number))\s*(?:is|:|-)?\s*([A-Za-z0-9\-/]{4,40})"],
    )
    if estamp:
        fields["stamp_duty_e_stamp_no"] = estamp

    w1 = _first_match(text, [r"(?:witness\s*1|first\s*witness|gawah\s*1|गवाह\s*1)\s*(?:name|is|:|-)?\s*([A-Za-z\u0900-\u097F.\s]{2,60}?)(?=,|;|।|\band\b|\bwitness|$)"])
    if w1:
        fields["witness_1_name"] = w1
    w2 = _first_match(text, [r"(?:witness\s*2|second\s*witness|gawah\s*2|गवाह\s*2)\s*(?:name|is|:|-)?\s*([A-Za-z\u0900-\u097F.\s]{2,60}?)(?=,|;|।|$)"])
    if w2:
        fields["witness_2_name"] = w2

    return fields


def _extract_sale_deed_deterministic(text: str) -> dict[str, Any]:
    """Deterministic multilingual extractor for MP Property Registry Sale Deed."""
    fields: dict[str, Any] = {}
    wb = r"(?<![A-Za-z\u0900-\u097F])"
    name_bridge = (
        r"(?:name\s+is|ka\s+naam|ki\s+naam|चे\s*नाव|का\s*नाम|की\s*नाम|"
        r"name|is|are|:|-)"
    )
    stop = (
        r"(?=,|;|।|\.(?:\s|$)|\n|\band\b|\bbuyer\b|\bkreta\b|\bpurchaser\b|\bseller\b|\bvikreta\b|"
        r"\bkhasra\b|\bplot\b|\barea\b|\brakba\b|\btehsil\b|\bsale\b|\bconsideration\b|\bmulya\b|"
        r"\badvance\b|\bbayana\b|\bage\b|\bs/o\b|\bw/o\b|\bd/o\b|\bhai\b|"
        r"क्रेता|खरेदीदार|खरीदार|विक्रेता|मालमत्ता|संपत्ति|खसरा|रकबा|क्षेत्रफळ|तहसील|बयाना|बयाणा|हैं|है|आहे|$)"
    )

    sov_name = r"((?:(?!\s(?:और|तथा|आणि|and|है|हैं|आहे)\s)[A-Za-z\u0900-\u097F.\s]){2,45}?)"

    seller = _first_match(
        text,
        [
            rf"{wb}(?:seller|vendor|vikreta|bechnewala|bechne\s*wala|bechne\s*wale|viknara|विक्रेता|बेचने\s*वाल[ाे]|विकणारा)(?!\s*(?:हैं|है|हूँ|आहे|और|तथा|आणि))\s*(?:{name_bridge}\s*)*([A-Za-z\u0900-\u097F.\s]{{2,60}}?){stop}",
            rf"(?:^|[.,;।\n]|(?:और|तथा|आणि|and)\s+){sov_name}\s+(?:seller|vikreta|विक्रेता|विकणारा)\s*(?:हैं|है|हूँ|आहे|is)",
        ],
    )
    if seller:
        fields["seller_name"] = seller

    buyer = _first_match(
        text,
        [
            rf"{wb}(?:buyer|purchaser|vendee|kreta|kharidnewala|kharidne\s*wal[aei]|kharidar|kharedidar|क्रेता|खरीदार|खरीदने\s*वाल[ाेी]|खरेदीदार)(?!\s*(?:हैं|है|हूँ|आहे|और|तथा|आणि))\s*(?:{name_bridge}\s*)*([A-Za-z\u0900-\u097F.\s]{{2,60}}?){stop}",
            rf"(?:^|[.,;।\n]|(?:और|तथा|आणि|and)\s+){sov_name}\s+(?:buyer|kreta|क्रेता|खरेदीदार)\s*(?:हैं|है|हूँ|आहे|is)",
        ],
    )
    if buyer:
        fields["buyer_name"] = buyer

    seller_age = re.search(
        rf"{wb}(?:seller|vikreta|विक्रेता|विकणारा)[^.;।\n]{{0,55}}?(?:age|उम्र|आयु|वय)\s*(?:is|लगभग|:|-)?\s*(\d{{2,3}})",
        text,
        re.IGNORECASE,
    )
    if seller_age and 18 <= int(seller_age.group(1)) <= 120:
        fields["seller_age"] = int(seller_age.group(1))

    buyer_age = re.search(
        rf"{wb}(?:buyer|kreta|क्रेता|खरेदीदार)[^.;।\n]{{0,55}}?(?:age|उम्र|आयु|वय)\s*(?:is|लगभग|:|-)?\s*(\d{{2,3}})",
        text,
        re.IGNORECASE,
    )
    if buyer_age and 18 <= int(buyer_age.group(1)) <= 120:
        fields["buyer_age"] = int(buyer_age.group(1))

    seller_addr = _first_match(
        text,
        [rf"{wb}(?:seller|vikreta|विक्रेता)\s*(?:address|ka\s*pata|pata|पता|पत्ता)\s*(?:is|hai|हैं|है|आहे|:|-)?\s*([^;।\n]{{5,180}}?)(?=\.|,|;|।|\bbuyer\b|\bkreta\b|क्रेता|खरेदीदार|$)"],
    )
    if seller_addr:
        fields["seller_address"] = seller_addr

    buyer_addr = _first_match(
        text,
        [rf"{wb}(?:buyer|kreta|purchaser|क्रेता|खरेदीदार)\s*(?:address|ka\s*pata|pata|पता|पत्ता)\s*(?:is|hai|हैं|है|आहे|:|-)?\s*([^;।\n]{{5,180}}?)(?=\.|,|;|।|\bproperty\b|\bkhasra\b|संपत्ति|मालमत्ता|खसरा|$)"],
    )
    if buyer_addr:
        fields["buyer_address"] = buyer_addr

    khasra = _first_match(
        text,
        [
            r"(?:khasra\s*(?:no\.?|number)?|खसरा\s*(?:नंबर|क्रमांक)?)\s*(?:is|hai|हैं|है|आहे|:|-)?\s*([A-Za-z0-9/\-]{1,30})",
            r"(?:survey\s*(?:no\.?|number)?|सर्व्हे\s*(?:नंबर|क्रमांक)?)\s*(?:is|hai|हैं|है|आहे|:|-)?\s*([A-Za-z0-9/\-]{1,30})",
            r"(?:plot\s*(?:no\.?|number)?|प्लॉट\s*(?:नंबर|क्रमांक)?)\s*(?:is|hai|हैं|है|आहे|:|-)?\s*([A-Za-z0-9/\-]{1,30})",
        ],
    )
    if khasra:
        fields["khasra_or_plot_number"] = khasra

    area_match = re.search(
        r"(?:area|rakba|kshetrafal|रकबा|क्षेत्रफळ|क्षेत्रफल)?\s*(\d[\d,]*(?:\.\d+)?)\s*(?:sq\.?\s*ft\.?|sqft|square\s*feet|वर्ग\s*फुट|वर्गफुट|स्क्वेयर\s*फीट|स्क्वेअर\s*फूट|चौ\.?\s*फूट|चौरस\s*फूट)",
        text,
        re.IGNORECASE,
    )
    if area_match:
        fields["area_sqft"] = float(area_match.group(1).replace(",", ""))

    tehsil_dist = _first_match(
        text,
        [
            r"(tehsil\s+[A-Za-z\u0900-\u097F\s]{2,40},?\s*(?:district|jila|dist\.?)\s+[A-Za-z\u0900-\u097F\s]{2,40})",
            r"(तहसील\s+[A-Za-z\u0900-\u097F\s]{2,40},?\s*(?:जिला|जिल्हा)\s+[A-Za-z\u0900-\u097F\s]{2,40})",
            r"(?:tehsil|taluka|तहसील|तालुका)\s*([A-Za-z\u0900-\u097F\s,]{3,80}?)(?=\.|;|।|\bsale|\bconsideration|\bnorth|\barea|विक्रय|बयाना|$)",
        ],
    )
    if tehsil_dist:
        fields["tehsil_and_district"] = tehsil_dist

    prop_desc = _first_match(
        text,
        [
            r"(?:property\s*(?:description|details|situated\s*at)?|situated\s*at|संपत्ति|मालमत्ता)\s*(?:is|hai|हैं|है|आहे|:|-)?\s*([^;।\n]{6,220}?)(?=\.|;|।|,?\s*(?:\bkhasra\b|\barea\b|\brakba\b|\bsale\b|\bconsideration\b|\bmulya\b|खसरा|रकबा|क्षेत्रफळ|विक्रय|बयाना|बयाणा)|$)",
        ],
    )
    if prop_desc:
        fields["property_description"] = prop_desc

    for field_key, labels in (
        ("boundary_north", ["north", "uttar", "उत्तर"]),
        ("boundary_south", ["south", "dakshin", "दक्षिण"]),
        ("boundary_east", ["east", "purv", "पूर्व"]),
        ("boundary_west", ["west", "pashchim", "पश्चिम"]),
    ):
        lbl = "|".join(labels)
        val = _first_match(
            text,
            [rf"(?:{lbl})\s*(?:boundary|side|me|में|की\s*तरफ|बाजूला|दिशेला|कडे|:|-)?\s*([A-Za-z0-9\u0900-\u097F.\s/-]{{2,60}}?)(?=,|;|।|\bnorth\b|\bsouth\b|\beast\b|\bwest\b|उत्तर|दक्षिण|पूर्व|पश्चिम|$)"],
        )
        if val:
            fields[field_key] = val

    consideration = _extract_amount_by_keywords(
        text,
        [
            "sale consideration",
            "total consideration",
            "consideration",
            "sale price",
            "total price",
            "sale amount",
            "vikray mulya",
            "mulya",
            "sauda rashi",
            "sauda",
            "kimat",
            "keemat",
            "rakam",
            "विक्रय मूल्य",
            "मूल्य",
            "सौदा",
            "किंमत",
            "विक्री किंमत",
            "रकम",
        ],
    )
    if consideration is not None:
        fields["sale_consideration_inr"] = consideration

    advance = _extract_amount_by_keywords(
        text,
        ["advance paid", "advance", "earnest money", "bayana", "agrim", "बयाना", "बयाणा", "अग्रीम", "अॅडव्हान्स"],
    )
    if advance is not None:
        fields["advance_paid_inr"] = advance

    balance = _extract_amount_by_keywords(
        text,
        ["balance paid", "balance", "remaining", "baaki", "शेष", "बाकी"],
    )
    if balance is not None:
        fields["balance_paid_inr"] = balance
    elif consideration is not None and advance is not None and consideration >= advance:
        fields["balance_paid_inr"] = round(consideration - advance, 2)

    stamp_duty = _extract_amount_by_keywords(text, ["stamp duty", "e-stamp", "स्टाम्प ड्यूटी", "मुद्रांक"])
    if stamp_duty is not None:
        fields["stamp_duty_inr"] = stamp_duty

    reg_fee = _extract_amount_by_keywords(text, ["registration fee", "registry fee", "पंजीयन शुल्क", "नोंदणी शुल्क"])
    if reg_fee is not None:
        fields["registration_fee_inr"] = reg_fee

    payment_mode = _first_match(
        text,
        [r"((?:RTGS|NEFT|IMPS|Cheque|DD|UPI)\s*(?:No\.?|Number|Ref\.?)?\s*[:#-]?\s*[A-Za-z0-9\s/-]{3,60})"],
    )
    if payment_mode:
        fields["payment_mode_details"] = payment_mode

    exec_date = _extract_date_near(text, ["execution date", "dated", "date", "registry date", "दिनांक", "तारीख"])
    if exec_date:
        fields["execution_date"] = exec_date

    place = _detect_mp_place(text)
    if place:
        fields["execution_place"] = place

    w1 = _first_match(text, [r"(?:witness\s*1|first\s*witness|gawah\s*1|गवाह\s*1)\s*(?:name|is|:|-)?\s*([A-Za-z\u0900-\u097F.\s]{2,60}?)(?=,|;|।|\band\b|\bwitness|$)"])
    if w1:
        fields["witness_1_name"] = w1
    w2 = _first_match(text, [r"(?:witness\s*2|second\s*witness|gawah\s*2|गवाह\s*2)\s*(?:name|is|:|-)?\s*([A-Za-z\u0900-\u097F.\s]{2,60}?)(?=,|;|।|$)"])
    if w2:
        fields["witness_2_name"] = w2

    return fields


def _extract_with_openai(
    *,
    document_type: SupportedDocumentType,
    language: SupportedLanguage,
    transcript: str,
    settings: Settings,
) -> dict[str, Any] | None:
    """Optionally extract structured fields via OpenAI JSON mode, strictly keyed to schema."""
    if not settings.has_openai_key:
        return None
    try:
        from openai import OpenAI
    except ImportError:
        return None

    schema_cls = DOCUMENT_SCHEMA_MAP[document_type]
    field_descriptions = {
        name: info.description or name
        for name, info in schema_cls.model_fields.items()
    }

    system_prompt = (
        "You are a deterministic legal entity extractor for Indian (Madhya Pradesh) documents. "
        "Extract ONLY factual entities present in the user's transcript into a JSON object using "
        "ONLY the exact allowed keys listed below. Never invent facts, and NEVER generate legal "
        "clauses or extra keys. Convert Indian amounts like '15 thousand' to 15000 and '45 lakh' "
        "to 4500000. Omit keys that are not mentioned in the transcript.\n"
        f"Allowed keys and meanings: {json.dumps(field_descriptions, ensure_ascii=False)}"
    )

    try:
        client = OpenAI(api_key=settings.openai_api_key)
        response = client.chat.completions.create(
            model=settings.extraction_model,
            temperature=0,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"Language: {language}\nTranscript: {transcript}"},
            ],
        )
        content = response.choices[0].message.content or "{}"
        parsed = json.loads(content)
        if not isinstance(parsed, dict):
            return None
        allowed = set(schema_cls.model_fields.keys())
        return {k: v for k, v in parsed.items() if k in allowed and v not in (None, "")}
    except Exception:
        return None


def extract_entities(
    *,
    document_type: SupportedDocumentType,
    language: SupportedLanguage,
    transcript: str,
    settings: Settings,
) -> tuple[dict[str, Any], list[str], list[str], str, list[str]]:
    """Extract and validate structured fields from a multilingual transcript.

    Returns:
        Tuple of ``(validated_fields, extracted_keys, missing_recommended, method, warnings)``.
    """
    normalized = _normalize_text(transcript)
    warnings: list[str] = []

    if document_type == "rental_agreement_mp":
        det_fields = _extract_rental_deterministic(normalized)
    else:
        det_fields = _extract_sale_deed_deterministic(normalized)

    method = "deterministic_multilingual"
    merged_raw = dict(det_fields)

    llm_fields = _extract_with_openai(
        document_type=document_type,
        language=language,
        transcript=normalized,
        settings=settings,
    )
    if llm_fields:
        for key, val in llm_fields.items():
            if key not in merged_raw or not merged_raw[key]:
                merged_raw[key] = val
        method = "openai_structured+deterministic_guard"

    extracted_keys = sorted(merged_raw.keys())
    validated_fields, missing_recommended = validate_template_fields(
        document_type,
        merged_raw,
        strict_required=False,
    )

    if not extracted_keys:
        warnings.append(
            "No structured entities matched automatically. Please dictate with field cues "
            "(e.g., landlord name, tenant name, monthly rent, address) or edit fields directly."
        )

    missing_recommended = [
        k
        for k in REQUIRED_FOR_FINAL_PRINT.get(document_type, [])
        if validated_fields.get(k) in (None, "")
    ]
    return validated_fields, extracted_keys, missing_recommended, method, warnings


_CORRECTION_ALIASES: dict[str, dict[str, tuple[str, ...]]] = {
    "rental_agreement_mp": {
        "landlord_name": ("landlord name", "landlord", "owner", "makan malik", "मकान मालिक", "घरमालक"),
        "landlord_address": ("landlord address", "owner address", "मकान मालिक का पता"),
        "tenant_name": ("tenant name", "tenant", "kirayedar", "bhadekaru", "किरायेदार", "भाडेकरू"),
        "tenant_address": ("tenant address", "kirayedar address", "किरायेदार का पता"),
        "property_address": ("property address", "premises", "address", "pata", "मकान का पता", "पता", "पत्ता"),
        "property_description": ("property description", "flat type", "description"),
        "monthly_rent_inr": ("monthly rent", "rent", "kiraya", "bhaada", "bhada", "मासिक किराया", "किराया", "मासिक भाडे", "भाडे", "भाडं"),
        "security_deposit_inr": ("security deposit", "deposit", "amanat", "jamaanat", "अमानत", "जमानत", "अनामत"),
        "lease_start_date": ("lease start date", "start date"),
        "lease_end_date": ("lease end date", "end date"),
        "execution_date": ("execution date", "date", "दिनांक", "तारीख"),
        "execution_place": ("execution place", "place", "city"),
        "rent_due_day": ("rent due day", "due day"),
        "notice_period_months": ("notice period", "notice"),
        "witness_1_name": ("witness 1", "first witness", "गवाह 1"),
        "witness_2_name": ("witness 2", "second witness", "गवाह 2"),
    },
    "sale_deed_mp": {
        "seller_name": ("seller name", "seller", "vikreta", "विक्रेता", "विकणारा"),
        "seller_address": ("seller address", "vikreta address", "विक्रेता का पता"),
        "buyer_name": ("buyer name", "buyer", "kreta", "purchaser", "क्रेता", "खरेदीदार", "खरीदार"),
        "buyer_address": ("buyer address", "kreta address", "क्रेता का पता"),
        "khasra_or_plot_number": ("khasra number", "khasra", "plot number", "plot no", "खसरा"),
        "area_sqft": ("area", "rakba", "kshetrafal", "sqft", "रकबा", "क्षेत्रफळ", "क्षेत्रफल"),
        "tehsil_and_district": ("tehsil and district", "tehsil", "district", "तहसील", "जिला"),
        "property_description": ("property description", "property", "संपत्ति", "मालमत्ता"),
        "sale_consideration_inr": (
            "sale consideration", "consideration", "total price", "sale price",
            "vikray mulya", "mulya", "kimat", "keemat", "विक्रय मूल्य", "मूल्य", "किंमत",
        ),
        "advance_paid_inr": ("advance paid", "advance", "bayana", "बयाना", "बयाणा"),
        "balance_paid_inr": ("balance paid", "balance", "शेष", "बाकी"),
        "stamp_duty_inr": ("stamp duty", "स्टाम्प ड्यूटी", "मुद्रांक"),
        "registration_fee_inr": ("registration fee", "registry fee", "पंजीयन शुल्क", "नोंदणी शुल्क"),
        "execution_date": ("execution date", "date", "दिनांक", "तारीख"),
        "execution_place": ("execution place", "place", "city"),
        "witness_1_name": ("witness 1", "first witness", "गवाह 1"),
        "witness_2_name": ("witness 2", "second witness", "गवाह 2"),
    },
}

_NUMERIC_FIELDS = frozenset(
    {
        "monthly_rent_inr",
        "security_deposit_inr",
        "rent_due_day",
        "notice_period_months",
        "seller_age",
        "buyer_age",
        "area_sqft",
        "sale_consideration_inr",
        "advance_paid_inr",
        "balance_paid_inr",
        "stamp_duty_inr",
        "registration_fee_inr",
    }
)
_INTEGER_FIELDS = frozenset({"rent_due_day", "notice_period_months", "seller_age", "buyer_age"})


def apply_voice_correction(
    *,
    document_type: SupportedDocumentType,
    language: SupportedLanguage,
    correction_text: str,
    current_fields: dict[str, Any],
    settings: Settings,
) -> tuple[dict[str, Any], list[str], str]:
    """Update specific fields from a short voice/text correction command."""
    validated_current, _ = validate_template_fields(document_type, current_fields)
    normalized = _normalize_text(correction_text)
    updates: dict[str, Any] = {}

    aliases = _CORRECTION_ALIASES.get(document_type, {})
    for field_name, keywords in aliases.items():
        kw_group = "|".join(re.escape(k) for k in sorted(keywords, key=len, reverse=True))
        pattern = (
            rf"(?<![A-Za-z\u0900-\u097F])(?:{kw_group})\s*"
            rf"(?:should\s+be|will\s+be|to|as|is|=|:|का\s*नाम|की\s*राशि|का|की|को|कर|दो|कर\s*दो|करें|करा|आहे|है)?\s*(.+)$"
        )
        m = re.search(pattern, normalized, re.IGNORECASE | re.UNICODE)
        if m:
            raw_val = _clean_captured_value(m.group(1))
            raw_val = re.sub(
                r"\s+(?:kar\s*do|karo|kardo|please|कर\s*दो|करो|करें|करा)$",
                "",
                raw_val,
                flags=re.IGNORECASE,
            ).strip()
            if not raw_val:
                continue
            if field_name in _NUMERIC_FIELDS:
                parsed_num = parse_indian_amount(raw_val)
                if parsed_num is not None:
                    updates[field_name] = int(parsed_num) if field_name in _INTEGER_FIELDS else parsed_num
            else:
                updates[field_name] = raw_val
            break

    # Fallback: run full extractor on the correction snippet if no explicit "X to Y" matched
    if not updates:
        extracted, extracted_keys, _, _, _ = extract_entities(
            document_type=document_type,
            language=language,
            transcript=normalized,
            settings=settings,
        )
        for key in extracted_keys:
            if extracted.get(key) not in (None, ""):
                updates[key] = extracted[key]

    if not updates:
        return validated_current, [], (
            "Could not identify which field to update. Try e.g. 'Change monthly rent to 18000' "
            "or 'Set tenant name to Priya Verma'."
        )

    merged = {**validated_current, **updates}
    validated_updated, _ = validate_template_fields(document_type, merged)
    updated_keys = sorted(updates.keys())
    return validated_updated, updated_keys, f"Updated {', '.join(updated_keys)}."
