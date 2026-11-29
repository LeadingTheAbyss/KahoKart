"""NLU: deterministic parse first, Groq LLM (JSON mode) when the rules cannot decide."""

import json
import os
from dataclasses import dataclass, field
from typing import Optional

import httpx

from . import normalize as N

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL = os.environ.get("GROQ_MODEL", "openai/gpt-oss-20b")

INTENTS = {
    "order",
    "add",
    "change_quantity",
    "remove",
    "question",
    "yes",
    "no",
    "pick",
    "checkout",
    "address",
    "unknown",
}
CRITERIA = {"cheapest", "fastest", "any", "best", "priciest"}
PRICIEST_WORDS = {"mehenga", "mehnga", "mahanga", "mahnga", "mehengi", "costliest", "expensive", "costly"}
BEST_WORDS = {"achha", "accha", "acha", "achchha", "badhiya", "behtar", "behtareen", "best", "top", "recommend", "umda"}

REMOVE_WORDS = {"hata", "hatao", "hatado", "nikalo", "nikal", "remove", "delete", "cancel", "hatana"}
CHANGE_WORDS = {"badal", "badlo", "badalna", "change", "set", "kar", "karo", "kardo", "update"}
ADD_WORDS = {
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
}
QUESTION_WORDS = {
    "expiry",
    "expire",
    "fresh",
    "taaza",
    "taza",
    "kab",
    "date",
    "kharab",
    "review",
    "reviews",
    "rating",
    "ratings",
    "kaisa",
    "kaisi",
    "store",
    "kahan",
}
PROVIDER_WORDS = {
    "ondc": "ondc",
    "ओएनडीसी": "ondc",
    "blinkit": "blinkit",
    "blinkt": "blinkit",
    "zepto": "zepto",
    "zeptonow": "zepto",
    "jepto": "zepto",
    "dono": "auto",
    "both": "auto",
    "auto": "auto",
}
COMPARE_WORDS = {"compare", "tulna", "comparison"}
REVIEW_WORDS = {"review", "reviews", "rating", "ratings", "kaisa", "kaisi"}
WANT_WORDS = {
    "chahiye",
    "chahi",
    "chahie",
    "chaiye",
    "mangwana",
    "lena",
    "want",
    "need",
    "buy",
    "get",
    "lao",
    "dena",
    "dijiye",
    "mangwao",
    "mangao",
}
PRICE_WORDS = {"daam", "price", "kitne", "kitna", "cost", "rate"}
CHECKOUT_WORDS = {"checkout", "bas", "itna", "finish", "pay", "payment"}
ORDINAL_FIRST = {"pehla", "pahla", "first", "1st", "pehle"}
ORDINAL_SECOND = {"doosra", "dusra", "second", "2nd", "doosre"}
ORDINAL_THIRD = {"teesra", "tisra", "teesre", "third", "3rd"}
ORDINAL_FOURTH = {"chautha", "chauthe", "fourth", "4th"}
ORDINAL_FIFTH = {"paanchva", "panchva", "fifth", "5th"}


@dataclass
class Parse:
    intent: str = "unknown"
    category: Optional[str] = None
    product_id: Optional[str] = None  # when a brand was named
    quantity: Optional[float] = None
    unit: Optional[str] = None
    option: Optional[int] = None  # 1 or 2
    criteria: Optional[str] = None
    polarity: Optional[str] = None  # yes | no
    provider: Optional[str] = None  # blinkit | zepto | auto (platform preference spoken by the user)
    cat_score: float = 0.0
    cat_scores: dict = field(default_factory=dict)
    source: str = "rules"
    tokens: list = field(default_factory=list)


def rules_parse(text: str, cart_categories: set[str] | None = None) -> Parse:
    toks = N.normalize(text)
    p = Parse(tokens=toks)
    if not toks:
        return p
    p.polarity = N.polarity(toks)
    p.quantity, p.unit = N.parse_quantity(toks)
    for tok in toks:
        if tok in PROVIDER_WORDS:
            p.provider = PROVIDER_WORDS[tok]
            break

    scores = N.category_scores(toks)
    best_cat = max(scores, key=scores.get)
    p.cat_scores = scores
    p.cat_score = scores[best_cat]
    if p.cat_score >= N.CAT_MIN:
        p.category = best_cat
    bp = N.brand_product(toks, p.category if p.cat_score >= N.CAT_MIN else None)
    if bp:
        p.product_id = bp.id
        p.category = bp.category
        p.cat_score = max(p.cat_score, 0.95)

    for opt, words in (
        (1, ORDINAL_FIRST),
        (2, ORDINAL_SECOND),
        (3, ORDINAL_THIRD),
        (4, ORDINAL_FOURTH),
        (5, ORDINAL_FIFTH),
    ):
        if any(t in words for t in toks):
            p.option = opt
            break

    joined = " ".join(toks)
    if set(toks) & PRICIEST_WORDS:
        p.criteria = "priciest"
    elif "sasta" in toks or "sastha" in toks or "cheapest" in toks or "cheap" in toks:
        p.criteria = "cheapest"
    elif "sabse" in toks and "jaldi" in toks or "fastest" in toks or "jaldi" in toks:
        p.criteria = "fastest"
    elif (
        "sabse" in toks
        and set(toks) & (BEST_WORDS | {"rating", "ratings"})
        or "best" in toks
        or "top" in toks
        or "recommend" in toks
        or "behtareen" in toks
    ):
        p.criteria = "best"  # "which is the best one": the highest-rated option
    elif "koi" in toks and ("bhi" in toks or "achha" in toks) or "any" in toks or "koi bhi" in joined:
        p.criteria = "any"

    has = set(toks)
    if p.criteria in ("best", "priciest") and not p.category and not (has & REMOVE_WORDS):
        p.intent = "pick"  # "which has the best rating" while choosing: a pick, not a rating question
    elif has & REMOVE_WORDS:
        p.intent = "remove"
    elif has & QUESTION_WORDS or (has & PRICE_WORDS and p.category) or (has & {"compare", "tulna", "comparison"}):
        p.intent = "question"
    elif (
        p.category
        and has & CHANGE_WORDS
        and cart_categories
        and p.category in cart_categories
        and p.quantity is not None
    ):
        p.intent = "change_quantity"
    elif p.category and (p.cat_score >= N.CAT_MIN):
        p.intent = "add" if (has & {"daal", "daalo", "jodo", "add", "bhi", "aur"}) else "order"
    elif has & CHECKOUT_WORDS or "order" in has and ("karo" in has or "kar" in has or "place" in has):
        p.intent = "checkout"
    elif p.polarity == "yes":
        p.intent = "yes"
    elif p.polarity == "no":
        p.intent = "no"
    elif p.option or p.criteria:
        p.intent = "pick"
    elif p.quantity is not None:
        p.intent = "pick"  # bare quantity answer
    return p


SYSTEM = """You turn one spoken utterance (Hindi, English, Hinglish, Devanagari or Latin, Awadhi/Bhojpuri-influenced) from an elderly shopper into JSON.
Output ONLY a JSON object: {"intent","product","brand","quantity","unit","option","criteria"}.
intent: one of order, add, change_quantity, remove, question, yes, no, pick, checkout, address, unknown.
product: the thing they want in plain Roman text (e.g. "atta", "tel"), else null. brand: brand if named else null.
quantity: number or null (aadha=0.5, dedh=1.5, dhai=2.5, ek=1, do=2...). unit: "kg", "L", "pack" or null.
option: 1 or 2 if they pick the first/second option, else null. criteria: "cheapest", "fastest", "best" (best rated / which is good / recommend), "any" or null.
If they ask which is best or for your advice while choosing, intent is pick with criteria best.
Never invent prices, brands or product facts. Context: pending question = {pending}."""


async def llm_parse(text: str, pending: str) -> Optional[Parse]:
    key = os.environ.get("GROQ_API_KEY")
    if not key:
        return None
    body = {
        "model": GROQ_MODEL,
        "temperature": 0,
        "reasoning_effort": "low",
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": SYSTEM.replace("{pending}", pending)},
            {"role": "user", "content": text},
        ],
    }
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            r = await client.post(GROQ_URL, json=body, headers={"Authorization": f"Bearer {key}"})
            r.raise_for_status()
            data = json.loads(r.json()["choices"][0]["message"]["content"])
    except Exception:
        return None
    return validate_llm(data)


def validate_llm(data) -> Optional[Parse]:
    """Invalid JSON shape -> None (caller asks again)."""
    if not isinstance(data, dict):
        return None
    intent = data.get("intent")
    if intent not in INTENTS:
        return None
    p = Parse(intent=intent, source="llm")
    q = data.get("quantity")
    if isinstance(q, (int, float)) and not isinstance(q, bool) and q > 0:
        p.quantity = float(q)
    elif q is not None:
        return None
    unit = data.get("unit")
    p.unit = unit if unit in ("kg", "L", "pack") else None
    opt = data.get("option")
    p.option = opt if opt in (1, 2) else None
    crit = data.get("criteria")
    p.criteria = crit if crit in CRITERIA else None
    # product/brand are free text: resolve them against the catalog ourselves
    phrase = " ".join(str(data.get(k) or "") for k in ("product", "brand")).strip()
    if phrase:
        toks = N.normalize(phrase)
        scores = N.category_scores(toks)
        best = max(scores, key=scores.get)
        p.cat_scores = scores
        p.cat_score = scores[best]
        if p.cat_score >= N.CAT_MIN:
            p.category = best
        bp = N.brand_product(toks, p.category if p.cat_score >= N.CAT_MIN else None)
        if bp:
            p.product_id = bp.id
            p.category = bp.category
            p.cat_score = max(p.cat_score, 0.95)
        p.tokens = toks
        if intent in ("order", "add") and not p.category:
            p.category = "__unknown__"
    if intent in ("yes", "no"):
        p.polarity = intent
    return p
