"""Text normalisation: Devanagari + Latin, Hinglish/Awadhi words, numbers, units, fuzzy matching."""

import re
from difflib import SequenceMatcher

from .catalog import CATEGORY_SYNONYMS, PRODUCTS

_DEVA_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

# Devanagari (and a few spelling variants) -> canonical Roman token
DEVA_MAP = {
    "आटा": "atta",
    "आटे": "atta",
    "आता": "atta",
    "अटा": "atta",
    "तेल": "tel",
    "हाँ": "haan",
    "हां": "haan",
    "हा": "haan",
    "जी": "ji",
    "हौ": "hau",
    "हाँजी": "haan",
    "नहीं": "nahi",
    "नही": "nahi",
    "ना": "na",
    "नाही": "naahi",
    "नहिं": "nahi",
    "किलो": "kilo",
    "किग्रा": "kilo",
    "लीटर": "litre",
    "लिटर": "litre",
    "ग्राम": "gram",
    "पैक": "pack",
    "पैकेट": "pack",
    "एक": "ek",
    "दो": "do",
    "तीन": "teen",
    "चार": "char",
    "पांच": "paanch",
    "पाँच": "paanch",
    "छह": "chhe",
    "छः": "chhe",
    "सात": "saat",
    "आठ": "aath",
    "नौ": "nau",
    "दस": "das",
    "आधा": "aadha",
    "आधे": "aadha",
    "डेढ़": "dedh",
    "डेढ": "dedh",
    "ढाई": "dhai",
    "मुझे": "mujhe",
    "हमका": "hamka",
    "हमको": "hamko",
    "चाहिए": "chahiye",
    "चाहिये": "chahiye",
    "चाही": "chahi",
    "कौन": "kawan",
    "कौनसा": "kaunsa",
    "कौनसी": "kaunsa",
    "कौन-सा": "kaunsa",
    "पहला": "pehla",
    "पहले": "pehla",
    "पहली": "pehla",
    "दूसरा": "doosra",
    "दूसरी": "doosra",
    "दूसरे": "doosra",
    "सबसे": "sabse",
    "सस्ता": "sasta",
    "सस्ती": "sasta",
    "जल्दी": "jaldi",
    "कोई": "koi",
    "भी": "bhi",
    "अच्छा": "achha",
    "अच्छी": "achha",
    "बढ़िया": "achha",
    "आशीर्वाद": "aashirvaad",
    "आशिर्वाद": "aashirvaad",
    "चक्की": "chakki",
    "लोकल": "local",
    "फॉर्च्यून": "fortune",
    "फार्च्यून": "fortune",
    "ब्लिंकिट": "blinkit",
    "ब्लिंकइट": "blinkit",
    "जेप्टो": "zepto",
    "ओएनडीसी": "ondc",
    "ज़ेप्टो": "zepto",
    "दोनों": "dono",
    "तुलना": "tulna",
    "चावल": "chawal",
    "महंगा": "mehenga",
    "महँगा": "mehenga",
    "जोड़": "jod",
    "ऑप्शंस": "options",
    "ऑप्शन": "option",
    "ले": "le",
    "लो": "lo",
    "दाल": "dal",
    "चीनी": "chini",
    "दावत": "daawat",
    "टाटा": "tata",
    "संपन्न": "sampann",
    "मधुर": "madhur",
    "रिव्यू": "review",
    "रेटिंग": "rating",
    "हटा": "hata",
    "हटाओ": "hata",
    "हटाइए": "hata",
    "निकालो": "nikalo",
    "डाल": "daal",
    "डालो": "daal",
    "जोड़ो": "jodo",
    "एक्सपायरी": "expiry",
    "एक्सपायर": "expiry",
    "कब": "kab",
    "ताज़ा": "taaza",
    "ताजा": "taaza",
    "ठीक": "theek",
    "है": "hai",
    "सही": "sahi",
    "बस": "bas",
    "ऑर्डर": "order",
    "करो": "karo",
    "कर": "kar",
    "बदलो": "badlo",
    "बदल": "badal",
    "अगर": "agar",
    "दाम": "daam",
    "कीमत": "daam",
    "तेल।": "tel",
    "क्या": "kya",
    "कितना": "kitna",
    "कितने": "kitne",
    "भाई": "bhai",
    "मंगवाना": "mangwana",
    "चलेगा": "chalega",
    "बिल्कुल": "bilkul",
    "ऐसे": "aise",
    "और": "aur",
    "सनफ्लावर": "sunflower",
    "लेना": "lena",
    "दीजिए": "dijiye",
    "दे": "de",
    "दीजिये": "dijiye",
    "कीजिए": "kijiye",
}

NUMBER_WORDS = {
    "ek": 1,
    "one": 1,
    "do": 2,
    "two": 2,
    "teen": 3,
    "three": 3,
    "char": 4,
    "chaar": 4,
    "four": 4,
    "paanch": 5,
    "panch": 5,
    "five": 5,
    "chhe": 6,
    "che": 6,
    "chheh": 6,
    "six": 6,
    "saat": 7,
    "seven": 7,
    "aath": 8,
    "eight": 8,
    "nau": 9,
    "nine": 9,
    "das": 10,
    "ten": 10,
    "aadha": 0.5,
    "adha": 0.5,
    "half": 0.5,
    "dedh": 1.5,
    "derh": 1.5,
    "dhai": 2.5,
    "dhaai": 2.5,
}

UNIT_WORDS = {
    "kilo": ("kg", 1),
    "kilos": ("kg", 1),
    "kg": ("kg", 1),
    "kgs": ("kg", 1),
    "kilogram": ("kg", 1),
    "kilograms": ("kg", 1),
    "litre": ("L", 1),
    "liter": ("L", 1),
    "ltr": ("L", 1),
    "l": ("L", 1),
    "lit": ("L", 1),
    "litres": ("L", 1),
    "liters": ("L", 1),
    "gram": ("kg", 0.001),
    "grams": ("kg", 0.001),
    "gm": ("kg", 0.001),
    "g": ("kg", 0.001),
    "ml": ("L", 0.001),
    "pack": ("pack", 1),
    "packs": ("pack", 1),
    "packet": ("pack", 1),
    "packets": ("pack", 1),
}

YES_WORDS = {
    "haan",
    "han",
    "haa",
    "ha",
    "ji",
    "jee",
    "hau",
    "haanji",
    "yes",
    "yeah",
    "yep",
    "yup",
    "ok",
    "okay",
    "theek",
    "thik",
    "sahi",
    "bilkul",
    "correct",
    "sure",
    "chalega",
    "done",
    "right",
    "jod",
    "jodo",
    "lelo",
    "daaldo",
    "kardo",
}
NO_WORDS = {"nahi", "nahin", "naahi", "nai", "no", "nope", "naa", "nahee"}
# "na" is only a "no" when it stands (almost) alone - otherwise it is a Hindi tag particle
SOFT_NO = {"na"}


def normalize(text: str) -> list[str]:
    t = text.translate(_DEVA_DIGITS).lower()
    t = t.replace("।", " ").replace("’", "").replace("'", "")
    t = re.sub(r"[,.!?;:()\"]", " ", t)
    t = re.sub(r"(\d)([a-zA-Z])", r"\1 \2", t)
    t = re.sub(r"([a-zA-Z])(\d)", r"\1 \2", t)
    tokens = [x for x in t.split() if x]
    return [DEVA_MAP.get(x, x) for x in tokens]


def polarity(tokens: list[str]) -> str | None:
    """First yes/no word wins ('ji nahi' -> yes? no: first token). Returns 'yes' | 'no' | None."""
    for tok in tokens:
        if tok in NO_WORDS:
            return "no"
        if tok in SOFT_NO and len(tokens) <= 2:
            return "no"
        if tok in YES_WORDS:
            return "yes"
    return None


def parse_quantity(tokens: list[str]):
    """Returns (value, unit) with unit in kg/L/pack/None, or (None, None)."""
    for i, tok in enumerate(tokens):
        val = None
        try:
            val = float(tok)
        except ValueError:
            if tok in NUMBER_WORDS:
                val = NUMBER_WORDS[tok]
        if val is None:
            continue
        unit, mult = None, 1
        if i + 1 < len(tokens) and tokens[i + 1] in UNIT_WORDS:
            unit, mult = UNIT_WORDS[tokens[i + 1]]
        elif i > 0 and tokens[i - 1] in UNIT_WORDS and tokens[i - 1] in ("pack", "packs"):
            unit, mult = UNIT_WORDS[tokens[i - 1]]
        # a bare "do"/"ek" with no unit is more likely a verb/article than a count
        if unit is None and tok == "do" and not any(t.isdigit() for t in tokens):
            continue
        return round(val * mult, 3), unit
    return None, None


def _ratio(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


CAT_MIN = 0.75  # below this a fuzzy score is not a match (stops "masala" -> "atta")

# words that must never be fuzzy-matched to a product (verbs, particles, units, numbers, yes/no)
ACTION_WORDS = (
    {
        "hata",
        "hatao",
        "hatado",
        "nikalo",
        "nikal",
        "remove",
        "delete",
        "cancel",
        "hatana",
        "badal",
        "badlo",
        "badalna",
        "change",
        "set",
        "kar",
        "karo",
        "kardo",
        "update",
        "daal",
        "daalo",
        "add",
        "jodo",
        "bhi",
        "aur",
        "lena",
        "mangwana",
        "chahiye",
        "chahi",
        "chahie",
        "chaiye",
        "mujhe",
        "hamka",
        "hamko",
        "dena",
        "lao",
        "want",
        "need",
        "order",
        "buy",
        "get",
        "dijiye",
        "de",
        "expiry",
        "expire",
        "fresh",
        "taaza",
        "taza",
        "kab",
        "date",
        "kharab",
        "daam",
        "price",
        "kitne",
        "kitna",
        "cost",
        "rate",
        "checkout",
        "bas",
        "itna",
        "kaunsa",
        "kawan",
        "koi",
        "achha",
        "sabse",
        "sasta",
        "jaldi",
        "pehla",
        "doosra",
        "first",
        "second",
        "please",
        "hai",
        "kya",
        "bhai",
        "aise",
        "dadi",
        "dada",
        "dadaji",
        "papa",
        "pitaji",
        "father",
        "mother",
        "mummy",
        "maa",
        "bhaiya",
        "didi",
        "uncle",
        "aunty",
        "dikhao",
        "dikhaiye",
        "batao",
        "bataiye",
        "sab",
        "yeh",
        "ye",
        "woh",
        "wala",
        "wali",
        "theek",
        "jo",
        "liye",
        "zyada",
        "kiski",
        "kiska",
        "rating",
        "ratings",
        "recommend",
        "best",
        "top",
        "behtar",
        "badhiya",
        "accha",
        "acha",
        "blinkit",
        "zepto",
        "zeptonow",
        "ondc",
        "dono",
        "both",
        "auto",
        "compare",
        "tulna",
        "se",
        "pe",
        "par",
        "mein",
        "ke",
        "ka",
        "ki",
    }
    | set(UNIT_WORDS)
    | set(NUMBER_WORDS)
    | YES_WORDS
    | NO_WORDS
    | SOFT_NO
)


def category_scores(tokens: list[str]) -> dict[str, float]:
    """Fuzzy score per category from synonym tokens (exact = 1.0)."""
    scores: dict[str, float] = dict.fromkeys(CATEGORY_SYNONYMS, 0.0)
    for tok in tokens:
        if len(tok) < 3 or tok in ACTION_WORDS:
            continue
        for cat, syns in CATEGORY_SYNONYMS.items():
            for s in syns:
                r = 1.0 if tok == s else _ratio(tok, s)
                if r > scores[cat]:
                    scores[cat] = r
    # brand words imply a category too
    for p in PRODUCTS:
        for tok in tokens:
            if tok in p.brand_words:
                scores[p.category] = max(scores[p.category], 0.95)
    return scores


def brand_product(tokens: list[str], category: str | None = None):
    """Product whose brand words appear in tokens (optionally restricted to a category)."""
    for p in PRODUCTS:
        if category and p.category != category:
            continue
        if any(tok in p.brand_words for tok in tokens):
            return p
    return None
