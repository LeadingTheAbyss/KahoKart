"""Mock catalog. Prices, brands and freshness come ONLY from here - the LLM never writes them."""

from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class L:
    """A string in the three reply forms: Roman Hinglish, Devanagari Hindi, English."""

    hinglish: str
    hi: str
    en: str

    def get(self, form: str) -> str:
        return getattr(self, form)


@dataclass(frozen=True)
class Product:
    id: str
    category: str  # "atta" | "oil"
    name: L  # full display name
    short: L  # brand-only name, used in option lists
    pack_size: float
    unit: str  # "kg" | "L"
    price: int
    eta_min: int
    emoji: str
    freshness: Optional[L] = None
    brand_words: tuple = field(default_factory=tuple)
    store: str = "FastKart"  # demo store the item is "sold" by
    rating: float = 4.2
    review_count: int = 0
    review: Optional[L] = None  # one short demo review line
    store_id: str = ""  # provider id of the applied offer ("blinkit" | "zepto")
    fallback: bool = False  # preferred provider had no stock, another was used
    source: str = "mock"  # data origin of the applied offer: "mock" | "storefront"
    image: Optional[str] = None  # product image URL from the storefront, if extracted
    observed_at: Optional[str] = None  # when a person observed the applied fixture offer (ISO date-time)


PRODUCTS = [
    Product(
        id="aashirvaad-atta-5kg",
        category="atta",
        name=L("Aashirvaad atta", "आशीर्वाद आटा", "Aashirvaad Atta"),
        short=L("Aashirvaad", "आशीर्वाद", "Aashirvaad"),
        pack_size=5,
        unit="kg",
        price=220,
        eta_min=14,
        emoji="🌾",
        freshness=L("expiry 6 mahine hai", "एक्सपायरी 6 महीने है", "expiry is 6 months"),
        brand_words=("aashirvaad", "ashirvad", "aashirwad", "ashirwad", "aashirvad", "ashirvaad", "aashirvaadh"),
        store="ZipMart",
        rating=4.5,
        review_count=1240,
        review=L("Atta bahut naram rotiyan banata hai.", "आटा बहुत नरम रोटियाँ बनाता है।", "Makes very soft rotis."),
    ),
    Product(
        id="local-chakki-atta-5kg",
        category="atta",
        name=L("Local chakki atta", "लोकल चक्की आटा", "Local Chakki Atta"),
        short=L("Local chakki", "लोकल चक्की", "Local chakki"),
        pack_size=5,
        unit="kg",
        price=195,
        eta_min=18,
        emoji="🌾",
        freshness=None,
        brand_words=("chakki", "chaki", "local"),
        store="FastKart",
        rating=4.1,
        review_count=312,
        review=L(
            "Sasta hai, par kabhi kabhi thoda moota.",
            "सस्ता है, पर कभी कभी थोड़ा मोटा।",
            "Cheap, but sometimes a bit coarse.",
        ),
    ),
    Product(
        id="fortune-sunflower-oil-1l",
        category="oil",
        name=L("Fortune sunflower oil", "फॉर्च्यून सनफ्लावर तेल", "Fortune Sunflower Oil"),
        short=L("Fortune", "फॉर्च्यून", "Fortune"),
        pack_size=1,
        unit="L",
        price=145,
        eta_min=12,
        emoji="🫗",
        freshness=None,
        brand_words=("fortune", "sunflower"),
        store="ZipMart",
        rating=4.4,
        review_count=860,
        review=L(
            "Halka tel, khana chipchipa nahi hota.", "हल्का तेल, खाना चिपचिपा नहीं होता।", "Light oil, food is not greasy."
        ),
    ),
    Product(
        id="daawat-rice-5kg",
        category="rice",
        name=L("Daawat basmati chawal", "दावत बासमती चावल", "Daawat Basmati Rice"),
        short=L("Daawat", "दावत", "Daawat"),
        pack_size=5,
        unit="kg",
        price=549,
        eta_min=15,
        emoji="🍚",
        freshness=L("expiry 12 mahine hai", "एक्सपायरी 12 महीने है", "expiry is 12 months"),
        brand_words=("daawat", "dawat"),
        store="ZipMart",
        rating=4.6,
        review_count=2100,
        review=L("Dane lambe aur khushboodar hain.", "दाने लंबे और खुशबूदार हैं।", "Long, fragrant grains."),
    ),
    Product(
        id="sona-rice-5kg",
        category="rice",
        name=L("Local sona masoori chawal", "लोकल सोना मसूरी चावल", "Local Sona Masoori Rice"),
        short=L("Local sona", "लोकल सोना", "Local sona"),
        pack_size=5,
        unit="kg",
        price=320,
        eta_min=19,
        emoji="🍚",
        freshness=None,
        brand_words=("sona", "masoori"),
        store="FastKart",
        rating=4.0,
        review_count=180,
        review=L("Roz ke khane ke liye theek hai.", "रोज़ के खाने के लिए ठीक है।", "Fine for everyday meals."),
    ),
    Product(
        id="sampann-dal-1kg",
        category="dal",
        name=L("Tata Sampann toor dal", "टाटा संपन्न तूर दाल", "Tata Sampann Toor Dal"),
        short=L("Tata Sampann", "टाटा संपन्न", "Tata Sampann"),
        pack_size=1,
        unit="kg",
        price=185,
        eta_min=13,
        emoji="🫘",
        freshness=L("expiry 9 mahine hai", "एक्सपायरी 9 महीने है", "expiry is 9 months"),
        brand_words=("sampann", "tata"),
        store="ZipMart",
        rating=4.4,
        review_count=950,
        review=L(
            "Dal jaldi galti hai aur swaad achha hai.",
            "दाल जल्दी गलती है और स्वाद अच्छा है।",
            "Cooks quickly and tastes good.",
        ),
    ),
    Product(
        id="local-dal-1kg",
        category="dal",
        name=L("Local toor dal", "लोकल तूर दाल", "Local Toor Dal"),
        short=L("Local dal", "लोकल दाल", "Local dal"),
        pack_size=1,
        unit="kg",
        price=150,
        eta_min=17,
        emoji="🫘",
        freshness=None,
        brand_words=("toor", "arhar"),
        store="FastKart",
        rating=3.9,
        review_count=95,
        review=L("Kimat achhi hai, safai thodi kam.", "कीमत अच्छी है, सफ़ाई थोड़ी कम।", "Good price, a little less clean."),
    ),
    Product(
        id="madhur-sugar-1kg",
        category="sugar",
        name=L("Madhur chini", "मधुर चीनी", "Madhur Sugar"),
        short=L("Madhur", "मधुर", "Madhur"),
        pack_size=1,
        unit="kg",
        price=52,
        eta_min=11,
        emoji="🧂",
        freshness=L("expiry 24 mahine hai", "एक्सपायरी 24 महीने है", "expiry is 24 months"),
        brand_words=("madhur",),
        store="ZipMart",
        rating=4.3,
        review_count=700,
        review=L("Dane saaf aur ek jaise.", "दाने साफ़ और एक जैसे।", "Clean, even grains."),
    ),
]

BY_ID = {p.id: p for p in PRODUCTS}

# category -> synonyms (normalised Roman tokens)
CATEGORY_SYNONYMS = {
    "atta": ["atta", "aata", "ata", "flour", "aate"],
    "oil": ["tel", "oil", "teil", "tail"],
    "rice": ["chawal", "rice", "chaval", "chaawal", "basmati"],
    "dal": ["dal", "dali", "lentil", "lentils"],
    "sugar": ["chini", "cheeni", "sugar", "shakkar"],
}

CATEGORY_NAME = {
    "atta": L("atta", "आटा", "atta"),
    "oil": L("tel", "तेल", "oil"),
    "rice": L("chawal", "चावल", "rice"),
    "dal": L("dal", "दाल", "dal"),
    "sugar": L("chini", "चीनी", "sugar"),
}

UNIT_NAME = {
    "pack": L("pack", "पैक", "pack"),
    "kg": L("kilo", "किलो", "kg"),
    "L": L("litre", "लीटर", "litre"),
}
