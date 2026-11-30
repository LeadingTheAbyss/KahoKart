"""Conversation state machine. Deterministic; the LLM only parses (see nlu.py). No tool here can pay."""

import os
from dataclasses import dataclass, field
from typing import Optional

from . import db
from . import normalize as NORM
from .adapter import adapter
from .catalog import CATEGORY_NAME, PRODUCTS, UNIT_NAME, L, Product
from .nlu import COMPARE_WORDS, PRICE_WORDS, QUESTION_WORDS, REVIEW_WORDS, WANT_WORDS, Parse, llm_parse, rules_parse
from .providers import BY_ID, PREF, PROVIDERS
from .providers import statuses as provider_statuses
from .templates import Reply, forms_for, hinglishize, join, render

OPENISH = {"open", "anything_else", "ask_change", "checkout"}
MISS_THRESHOLD = 0.6
MAX_PACKS = 10
MAX_OPTIONS = 40
FORCE_LLM = os.environ.get("FORCE_LLM") == "1"


def _default_pref() -> str:
    """Options come from Zepto while its recorded data is loaded; otherwise the best offer across providers."""
    try:
        from .storefront import cache

        return "zepto" if cache.has_fixtures("zepto") and not cache.has_fixtures("blinkit") else "auto"
    except Exception:
        return "auto"


@dataclass
class Sess:
    device_id: str
    lang: str = "hinglish"
    state: str = "open"
    draft: dict = field(default_factory=dict)
    options: list = field(default_factory=list)
    address: Optional[str] = None  # confirmed address for this session
    addr_candidate: Optional[str] = None
    addr_area: Optional[str] = None  # coarse area from GPS, combined with a spoken landmark
    misses: int = 0
    nahi_count: int = 0
    show_tiles: bool = False
    show_yesno: bool = False
    last_prompt: Optional[Reply] = None
    last_product: Optional[str] = None
    ordered: bool = False
    provider_pref: str = field(default_factory=lambda: _default_pref())  # auto | blinkit | zepto


SESSIONS: dict[str, Sess] = {}


def get_sess(device_id: str) -> Sess:
    s = SESSIONS.get(device_id)
    row = db.get_session_row(device_id)
    if s is None:
        s = Sess(device_id=device_id)
        SESSIONS[device_id] = s
        s.address = row["saved_address"]
    langs = [x for x in (row["languages"] or "").split(",") if x]
    s.lang = langs[0] if langs else "hinglish"
    return s


def reset_sessions():
    SESSIONS.clear()


# ---------- helpers ----------


def fmtnum(x: float) -> str:
    return str(int(x)) if abs(x - round(x)) < 1e-9 else f"{x:g}"


def R(s: Sess, key: str, **kw) -> Reply:
    disp, speech = forms_for(s.lang)
    r = render(key, disp, speech, **kw)
    if s.lang == "hinglish" and r:
        r = Reply(r.display, hinglishize(r.speech))
    return r


def _amount(value: float, unit: str) -> L:
    """1 kilo / 500 gram, 1 litre / 250 ml: sub-kilo and sub-litre sizes read naturally."""
    if unit == "kg" and value < 1:
        n = fmtnum(round(value * 1000))
        return L(f"{n} gram", f"{n} ग्राम", f"{n} g")
    if unit == "L" and value < 1:
        n = fmtnum(round(value * 1000))
        return L(f"{n} ml", f"{n} मिली", f"{n} ml")
    u, n = UNIT_NAME[unit], fmtnum(value)
    return L(f"{n} {u.hinglish}", f"{n} {u.hi}", f"{n} {u.en}")


def size_l(p: Product) -> L:
    return _amount(p.pack_size, p.unit)


def qdesc(p: Product, packs: int) -> L:
    if packs == 1:
        return size_l(p)
    t = _amount(p.pack_size * packs, p.unit)
    return L(f"{packs} pack, {t.hinglish}", f"{packs} पैक, {t.hi}", f"{packs} packs, {t.en}")


def qty_l(value: float, unit: Optional[str]) -> L:
    if unit in ("kg", "L"):
        u = UNIT_NAME[unit]
        n = fmtnum(value)
        return L(f"{n} {u.hinglish}", f"{n} {u.hi}", f"{n} {u.en}")
    n = fmtnum(value)
    return L(f"{n} pack", f"{n} पैक", f"{n} pack")


def ask(s: Sess, state: str, reply: Reply) -> Reply:
    s.state = state
    s.last_prompt = reply
    return reply


def cart_categories(s: Sess) -> set[str]:
    return {p.category for p, _ in adapter.get_cart(s.device_id)}


# ---------- ui payload ----------


def _tag(p: Product) -> str:
    """Honest data-origin label shown on every card/line."""
    if p.source == "fixture":
        day = (p.observed_at or "")[:10]
        return f"Observed {day}" if day else "Observed fixture"
    if p.source == "ondc":
        day = (p.observed_at or "")[:10]
        return f"ONDC catalog {day}".strip()
    return "Storefront data" if p.source == "storefront" else ""


def build_ui(s: Sess) -> dict:
    disp, _ = forms_for(s.lang)
    cart = adapter.get_cart(s.device_id)
    total = sum(p.price * n for p, n in cart)
    eta = max((p.eta_min for p, _ in cart), default=0)
    cards = []
    if s.state == "ask_product":
        cards = [BY_ID[i] for i in s.options]
    elif s.state in ("confirm_add", "ask_pack") and s.draft.get("product_id"):
        cards = [BY_ID[s.draft["product_id"]]]
    return {
        "state": s.state,
        "lang": s.lang,
        "cards": [
            {
                "id": p.id,
                "name": p.name.get(disp),
                "size": size_l(p).get(disp),
                "price": p.price,
                "etaMin": p.eta_min,
                "emoji": p.emoji,
                "tag": _tag(p),
                "image": p.image,
                "observedAt": p.observed_at,
                "store": p.store,
                "rating": p.rating,
                "reviews": p.review_count,
                "review": p.review.get(disp) if p.review else None,
            }
            for p in cards
        ],
        "categories": [
            {"id": c, "label": CATEGORY_NAME[c].get(disp), "art": next(p.id for p in PRODUCTS if p.category == c)}
            for c in CATEGORY_NAME
        ],
        "cart": {
            "lines": [
                {
                    "id": p.id,
                    "name": p.name.get(disp),
                    "emoji": p.emoji,
                    "packs": n,
                    "size": size_l(p).get(disp),
                    "unitPrice": p.price,
                    "lineTotal": p.price * n,
                    "etaMin": p.eta_min,
                    "provider": p.store,
                    "providerId": p.store_id,
                    "source": p.source,
                    "tag": _tag(p),
                    "image": p.image,
                    "rating": p.rating,
                    "reviews": p.review_count,
                }
                for p, n in cart
            ],
            "total": total,
            "etaMin": eta,
        },
        "providers": [{"id": x["id"], "name": x["name"], "mode": x["mode"]} for x in provider_statuses()],
        "pref": s.provider_pref,
        "tiles": s.show_tiles,
        "showYesNo": s.show_yesno,
        "showPlaceOrder": s.state == "checkout" and bool(cart),
        "address": s.address,
        "listen": s.state not in ("done",),
    }


def out(s: Sess, reply: Optional[Reply]) -> dict:
    return {
        "reply": {"display": reply.display, "speech": reply.speech} if reply else None,
        "ui": build_ui(s),
    }


# ---------- order flow ----------


# states waiting for a plain yes / no answer
CONFIRM_STATES = {
    "confirm_add",
    "confirm_change",
    "confirm_remove",
    "confirm_order",
    "ask_pack",
    "ask_save",
    "confirm_addr",
}
# "add kar do", "kardu", "daal do": agreeing to the question just asked
AGREE_WORDS = {
    "add",
    "kar",
    "karo",
    "kardo",
    "kardu",
    "kardijiye",
    "kardijie",
    "daal",
    "daalo",
    "daaldo",
    "jod",
    "jodo",
    "lelo",
    "le",
    "lo",
    "do",
}
REFUSE_WORDS = {"mat", "matt", "nahi", "nahin", "nai", "no", "naa", "nahee", "naahi"}


def confirm_polarity(parse: Parse) -> Optional[str]:
    """Yes / no for a confirmation question, reading "add kar do" as yes and "mat karo" as no."""
    toks = set(parse.tokens)
    if toks & REFUSE_WORDS:
        return "no"
    if parse.polarity:
        return parse.polarity
    if parse.intent in ("order", "add") or toks & AGREE_WORDS:
        return "yes"
    return None


def unclear(s: Sess, noise: bool = True) -> Reply:
    s.misses += 1
    if s.state in CONFIRM_STATES:
        # a yes/no question: never jump to "choose from below"; repeat it and show big Yes / No buttons
        if s.misses >= 2:
            s.show_yesno = True
        return join(R(s, "need_answer"), s.last_prompt) if s.last_prompt else R(s, "need_answer")
    if s.misses >= 2:
        s.show_tiles = True
        s.misses = 0
        return R(s, "tiles")
    if noise or not s.last_prompt:
        return R(s, "miss")
    return join(R(s, "need_answer"), s.last_prompt)


def pack_plan(d: dict, p: Product):
    """-> (packs, needs_confirm_kind) kind in None | 'split' | 'nearest'."""
    qty, unit = d["qty"], d.get("unit")
    if unit in (None, "pack"):
        return max(1, int(round(qty))), None
    if unit == p.unit:
        ratio = qty / p.pack_size
        n = int(round(ratio))
        if n >= 1 and abs(ratio - n) < 1e-6:
            return n, ("split" if n > 1 else None)
        return max(1, n), "nearest"
    return 1, "nearest"


def choose_by_criteria(cands: list[Product], criteria: str) -> tuple[Product, Optional[str]]:
    if criteria == "cheapest":
        return min(cands, key=lambda p: p.price), "r_cheapest"
    if criteria == "fastest":
        return min(cands, key=lambda p: p.eta_min), "r_fastest"
    if criteria == "priciest":
        return max(cands, key=lambda p: p.price), "r_priciest"
    if criteria == "best":
        rated = [p for p in cands if p.rating > 0]
        if rated:
            return max(rated, key=lambda p: (p.rating, p.review_count)), "r_best"
    known = [p for p in cands if p.freshness]
    if known:
        return min(known, key=lambda p: p.eta_min), "r_fresh"
    return min(cands, key=lambda p: p.eta_min), "r_fastest"


def advance(s: Sess) -> Reply:
    """Move the order draft to the next question."""
    d = s.draft
    if d.get("qty") is None:
        return ask(s, "ask_qty", R(s, "ask_qty"))
    ref = BY_ID.get(d.get("product_id")) if d.get("product_id") else None
    ref = ref or adapter.search(d["category"])[0]
    if pack_plan(d, ref)[0] > MAX_PACKS:  # sanity limit before anything else
        d["qty"] = None
        return ask(s, "ask_qty", join(R(s, "too_much"), R(s, "ask_qty")))
    if not s.address:
        return ask(s, "ask_addr", R(s, "ask_addr"))

    pre: Optional[Reply] = None
    p: Optional[Product] = BY_ID.get(d.get("product_id")) if d.get("product_id") else None
    if p is None:
        cands = adapter.search(d["category"])
        # a size was asked for (e.g. 5 kg): offer the packs of exactly that size first, when any exist
        exact = [
            c
            for c in cands
            if d.get("unit") in ("kg", "L") and d.get("unit") == c.unit and abs(c.pack_size - d["qty"]) < 1e-6
        ]
        cands = exact or cands
        if d.get("criteria"):
            p, rk = choose_by_criteria(cands, d["criteria"])
            d["reason"] = rk
        elif len(cands) == 1:
            p = cands[0]
        else:
            s.options = [c.id for c in cands[:MAX_OPTIONS]]  # all shown as cards; the voice names the first two
            a, b = cands[0], cands[1]
            key = "two_options" if len(s.options) == 2 else "many_options"
            return ask(s, "ask_product", R(s, key, n=len(s.options), o1=a.short, p1=a.price, o2=b.short, p2=b.price))
        d["product_id"] = p.id
    s.last_product = p.id
    rk = d.pop("reason", None)
    if rk:
        reason = R(s, rk, info=p.freshness) if rk == "r_fresh" else R(s, rk)
        pre = R(s, "chose_because", pn=p.name, reason=_L_of(reason, s))
        if not p.freshness and d.get("criteria") == "any":
            pre = join(pre, R(s, "note_nofresh"))

    packs, kind = pack_plan(d, p)
    if packs > MAX_PACKS:
        d["qty"] = None
        return ask(s, "ask_qty", join(R(s, "too_much"), R(s, "ask_qty")))
    d["packs"] = packs
    if kind == "split" and not d.get("pack_ok"):
        return ask(s, "ask_pack", R(s, "pack_split", size=size_l(p), n=packs))
    if kind == "nearest" and not d.get("pack_ok"):
        asked = qty_l(d["qty"], d.get("unit"))
        return ask(s, "ask_pack", R(s, "nearest", asked=asked, have=qdesc(p, packs)))
    confirm = ask(
        s,
        "confirm_add",
        R(s, "confirm_add", pn=p.name, q=qdesc(p, packs), price=p.price * packs, store=p.store, eta=p.eta_min),
    )
    if p.fallback:
        pre = (
            join(pre, R(s, "provider_fallback", provider=p.store))
            if pre
            else R(s, "provider_fallback", provider=p.store)
        )
    return join(pre, confirm) if pre else confirm


def _L_of(reply: Reply, s: Sess) -> L:
    """Wrap an already-rendered reason in an L so it can be embedded in another template."""
    return L(reply.display, reply.speech, reply.display)


def ambiguous_options(parse: Parse):
    """Two items close, or fuzzy score under 0.75 -> options to ask about, else None."""
    if parse.product_id or parse.cat_score >= 0.9:
        return None
    ranked = sorted(parse.cat_scores.items(), key=lambda kv: -kv[1])
    ranked = [(c, sc) for c, sc in ranked if sc >= 0.6]
    if not ranked:
        return None
    best_c, best = ranked[0]
    close = len(ranked) > 1 and best - ranked[1][1] < 0.1
    if best >= 0.75 and not close:
        return None
    if close:
        return [adapter.search(ranked[0][0])[0].id, adapter.search(ranked[1][0])[0].id]
    cands = adapter.search(best_c)
    return [c.id for c in cands[:2]] if len(cands) > 1 else None


def new_draft(s: Sess, parse: Parse, mode: str = "add") -> Reply:
    s.draft = {
        "mode": mode,
        "category": parse.category,
        "qty": parse.quantity,
        "unit": parse.unit,
        "product_id": parse.product_id,
        "criteria": parse.criteria,
    }
    opts = ambiguous_options(parse)
    if opts:
        s.options = opts
        a, b = BY_ID[opts[0]], BY_ID[opts[1]]
        s.draft["category"] = a.category if a.category == b.category else None
        return ask(s, "ask_product", R(s, "ask_either", a=a.name, b=b.name))
    return advance(s)


def review(s: Sess) -> Reply:
    cart = adapter.get_cart(s.device_id)
    if not cart:
        return ask(s, "open", R(s, "empty_cart"))
    disp, speech = forms_for(s.lang)
    lines_d, lines_s = [], []
    for p, n in cart:
        r = R(s, "review_line", pn=p.name, q=qdesc(p, n), price=p.price * n, store=p.store)
        lines_d.append(r.display)
        lines_s.append(r.speech)
    total = sum(p.price * n for p, n in cart)
    eta = max(p.eta_min for p, _ in cart)
    from .templates import TEMPLATES

    tpl = TEMPLATES["review"]
    r = Reply(
        tpl.get(disp).format(lines="; ".join(lines_d), total=total, eta=eta),
        tpl.get(speech).format(lines="; ".join(lines_s), total=total, eta=eta),
    )
    return ask(s, "confirm_order", r)


def answer_question(s: Sess, parse: Parse) -> Reply:
    toks = set(parse.tokens)
    review_q = bool(toks & REVIEW_WORDS)
    price_q = bool(toks & PRICE_WORDS) and not (toks & QUESTION_WORDS)
    prods: list[Product] = []
    if s.state == "ask_product" and len(s.options) > 3 and not parse.product_id:
        # a question about "these" while a long list is on screen: answer about the list, never read it all out
        opts = [BY_ID[i] for i in s.options]
        if price_q:
            cheap = min(opts, key=lambda p: p.price)
            return join(
                R(
                    s,
                    "price_range",
                    n=len(opts),
                    lo=min(p.price for p in opts),
                    hi=max(p.price for p in opts),
                    pn=cheap.name,
                    p=cheap.price,
                )
            )
        if review_q:
            rated = [p for p in opts if p.rating > 0]
            if rated:
                b = max(rated, key=lambda p: (p.rating, p.review_count))
                return join(
                    R(
                        s,
                        "review_answer",
                        pn=b.name,
                        store=b.store,
                        rating=b.rating,
                        count=b.review_count,
                        review=b.review or L("", "", ""),
                    )
                )
        return R(s, "pick_help")
    if parse.product_id:
        prods = [BY_ID[parse.product_id]]
    elif parse.category:
        prods = adapter.search(parse.category)
    elif s.last_product:
        prods = [BY_ID[s.last_product]]
    elif s.draft.get("product_id"):
        prods = [BY_ID[s.draft["product_id"]]]
    if not prods:
        return R(s, "info_unknown")
    parts = []
    compare_q = bool(toks & COMPARE_WORDS) or (parse.provider in ("blinkit", "zepto") and price_q)
    for p in prods:
        s.last_product = p.id
        if compare_q:
            lines_d, lines_s = [], []
            for prov in PROVIDERS.values():
                o = prov.offer(p.id)
                r = (
                    R(s, "compare_line", provider=prov.label, price=o.price, eta=o.eta_min)
                    if o and o.in_stock
                    else R(s, "compare_out", provider=prov.label)
                )
                lines_d.append(r.display)
                lines_s.append(r.speech)
            from .templates import TEMPLATES

            disp_f, speech_f = forms_for(s.lang)
            tpl = TEMPLATES["compare"]
            parts.append(
                Reply(
                    tpl.get(disp_f).format(pn=p.name.get(disp_f), lines="; ".join(lines_d)),
                    tpl.get(speech_f).format(pn=p.name.get(speech_f), lines="; ".join(lines_s)),
                )
            )
        elif review_q and p.rating <= 0:  # observed offers carry no ratings: say so, do not invent
            parts.append(
                join(
                    Reply(p.name.get(forms_for(s.lang)[0]) + ":", p.name.get(forms_for(s.lang)[1]) + ":"),
                    R(s, "info_unknown"),
                )
            )
        elif review_q:
            parts.append(
                R(
                    s,
                    "review_answer",
                    pn=p.name,
                    store=p.store,
                    rating=p.rating,
                    count=p.review_count,
                    review=p.review or L("", "", ""),
                )
            )
        elif price_q:
            parts.append(R(s, "price_answer", pn=p.name, price=p.price, eta=p.eta_min))
        elif p.freshness:
            parts.append(R(s, "fresh_answer", pn=p.name, info=p.freshness))
        else:
            parts.append(
                join(
                    Reply(p.name.get(forms_for(s.lang)[0]) + ":", p.name.get(forms_for(s.lang)[1]) + ":"),
                    R(s, "info_unknown"),
                )
            )
    return join(*parts)


def cart_target(s: Sess, parse: Parse) -> list[Product]:
    cart = adapter.get_cart(s.device_id)
    if parse.product_id:
        return [p for p, _ in cart if p.id == parse.product_id]
    if parse.category:
        return [p for p, _ in cart if p.category == parse.category]
    return [p for p, _ in cart] if len(cart) == 1 else []


def start_remove(s: Sess, parse: Parse) -> Reply:
    targets = cart_target(s, parse)
    if not targets:
        return ask(s, "anything_else", R(s, "kept"))
    if len(targets) > 1:
        s.options = [t.id for t in targets[:2]]
        s.draft = {"mode": "remove"}
        a, b = targets[0], targets[1]
        return ask(s, "ask_product", R(s, "ask_either", a=a.name, b=b.name))
    s.draft = {"mode": "remove", "product_id": targets[0].id}
    return ask(s, "confirm_remove", R(s, "rm_confirm", pn=targets[0].name))


def start_change(s: Sess, parse: Parse) -> Reply:
    targets = cart_target(s, parse)
    if not targets:
        return new_draft(s, parse)
    if len(targets) > 1:
        s.options = [t.id for t in targets[:2]]
        s.draft = {"mode": "change", "qty": parse.quantity, "unit": parse.unit}
        a, b = targets[0], targets[1]
        return ask(s, "ask_product", R(s, "ask_either", a=a.name, b=b.name))
    s.draft = {"mode": "change", "product_id": targets[0].id, "qty": parse.quantity, "unit": parse.unit}
    return finish_change(s)


def finish_change(s: Sess) -> Reply:
    d = s.draft
    p = BY_ID[d["product_id"]]
    if d.get("qty") is None:
        return ask(s, "ask_qty", R(s, "ask_qty"))
    packs, _ = pack_plan(d, p)
    d["packs"] = packs
    return ask(s, "confirm_change", R(s, "chg_confirm", pn=p.name, size=size_l(p), n=packs, total=p.price * packs))


# ---------- turn handling ----------


async def handle(
    device_id: str,
    *,
    text: Optional[str] = None,
    confidence: Optional[float] = None,
    event: Optional[str] = None,
    payload: Optional[dict] = None,
) -> dict:
    s = get_sess(device_id)
    payload = payload or {}
    s.show_yesno = False
    PREF.set(s.provider_pref)

    if event == "start":
        s.state, s.draft, s.options, s.misses, s.nahi_count, s.show_tiles, s.ordered = (
            "open",
            {},
            [],
            0,
            0,
            False,
            False,
        )
        return out(s, ask(s, "open", R(s, "greet")))
    if event == "provider":
        want = payload.get("provider")
        if want not in ("auto", "blinkit", "zepto"):
            return out(s, None)
        s.provider_pref = want
        PREF.set(want)
        return out(s, _provider_reply(s, want))
    if event == "silence1":
        return out(s, R(s, "silence1"))
    if event == "silence2":
        s.show_yesno = True
        return out(s, R(s, "silence2"))
    if event == "location_denied":
        return out(s, ask(s, "ask_addr", R(s, "loc_denied")))
    if event == "location":
        if s.state not in ("ask_addr", "confirm_addr", "ask_landmark"):
            return out(s, None)
        s.misses = 0
        place = adapter.reverse_geocode(
            float(payload.get("lat", 0)), float(payload.get("lng", 0)), payload.get("accuracy")
        )
        if place.precise:
            s.addr_candidate, s.addr_area = place.address, place.area
            return out(s, ask(s, "confirm_addr", R(s, "confirm_addr", a=s.addr_candidate)))
        # could not pinpoint: keep the coarse area and ask for a landmark
        s.addr_area = place.area or place.address
        hint = f" ({s.addr_area})" if s.addr_area else ""
        return out(s, ask(s, "ask_landmark", R(s, "ask_landmark", area=hint)))
    if event == "change_address":
        s.state, s.addr_candidate = "ask_addr", None
        return out(s, ask(s, "ask_addr", R(s, "ask_addr")))
    if event == "pick":
        pid = payload.get("product_id")
        if s.state != "ask_product" or pid not in s.options or s.draft.get("mode", "add") != "add":
            return out(s, None)
        chosen = BY_ID[pid]
        s.misses = s.nahi_count = 0
        s.show_tiles = False
        s.draft["product_id"], s.draft["category"] = chosen.id, chosen.category
        return out(s, advance(s))
    if event == "tile":
        cat = payload.get("category")
        if cat not in CATEGORY_NAME:
            return out(s, None)
        s.show_tiles, s.misses, s.nahi_count = False, 0, 0
        d = s.draft if s.draft.get("mode") == "add" else {"mode": "add"}
        s.draft = {
            "mode": "add",
            "category": cat,
            "qty": d.get("qty"),
            "unit": d.get("unit"),
            "product_id": None,
            "criteria": None,
        }
        return out(s, advance(s))

    # ----- speech/text turn -----
    text = (text or "").strip()
    if not text or (confidence is not None and confidence < MISS_THRESHOLD):
        return out(s, unclear(s, noise=True))

    if s.state == "ask_landmark":
        from . import normalize as N

        if len(text) < 3 or N.polarity(N.normalize(text)) in ("yes", "no"):
            return out(s, join(R(s, "need_answer"), s.last_prompt) if s.last_prompt else R(s, "need_answer"))
        s.misses = 0
        s.addr_candidate = f"Near {text}" + (f", {s.addr_area}" if s.addr_area else "")
        return out(s, ask(s, "confirm_addr", R(s, "confirm_addr", a=s.addr_candidate)))
    # address capture does not go through NLU
    if s.state == "ask_addr":
        return out(s, handle_address_text(s, text))

    parse = rules_parse(text, cart_categories(s))
    # a clear yes / no to a confirmation ("add kar do", "mat karo") needs no LLM
    if (
        s.state in CONFIRM_STATES
        and parse.intent == "unknown"
        and not parse.category
        and parse.quantity is None
        and confirm_polarity(parse)
    ):
        return out(s, dispatch(s, parse))
    needs_llm = (
        FORCE_LLM
        or (
            s.state in OPENISH
            and not (parse.provider and parse.intent == "unknown")
            and (parse.intent == "unknown" or (parse.intent in ("order", "add") and not parse.category))
        )
        or (s.state in ("ask_product", "ask_qty", "ask_pack", "confirm_add") and parse.intent == "unknown")
    )
    if needs_llm:
        llm = await llm_parse(text, s.state)
        if llm is None and parse.intent == "unknown":
            return out(s, unclear(s, noise=True))  # invalid JSON / service down -> ask again
        if llm is not None and (parse.intent == "unknown" or FORCE_LLM):
            if llm.category == "__unknown__":
                s.show_tiles = True
                return out(s, R(s, "not_stocked"))
            parse = _merge(parse, llm)

    reply = dispatch(s, parse)
    return out(s, reply)


def _merge(rules: Parse, llm: Parse) -> Parse:
    llm.tokens = llm.tokens or rules.tokens
    if llm.quantity is None:
        llm.quantity, llm.unit = rules.quantity, rules.unit
    if llm.polarity is None:
        llm.polarity = rules.polarity
    llm.provider = llm.provider or rules.provider
    return llm


def handle_address_text(s: Sess, text: str) -> Reply:
    from . import normalize as N

    toks = N.normalize(text)
    if len(toks) < 2 and not any(ch.isdigit() for ch in text):
        # one stray word ("pehla", "haan") is not an address; never show item tiles at this step
        return join(R(s, "need_answer"), s.last_prompt) if s.last_prompt else R(s, "need_answer")
    s.misses = 0
    s.addr_candidate = text
    return ask(s, "confirm_addr", R(s, "confirm_addr", a=text))


def _provider_reply(s: Sess, want: str) -> Reply:
    label = (
        L("dono jagah se sabse achha", "दोनों जगह से सबसे अच्छा", "the best of both")
        if want == "auto"
        else L(PROVIDERS[want].label, PROVIDERS[want].label, PROVIDERS[want].label)
    )
    return R(s, "provider_set", provider=label)


def dispatch(s: Sess, parse: Parse) -> Optional[Reply]:
    """Apply a spoken platform preference ("Zepto se", "Blinkit pe") first, then run the normal flow."""
    if parse.provider and parse.provider != s.provider_pref and parse.intent not in ("question",):
        s.provider_pref = parse.provider
        PREF.set(parse.provider)
        note = _provider_reply(s, parse.provider)
        acted = (parse.intent in ("order", "add") and parse.category) or parse.intent in ("change_quantity", "remove")
        if not acted and s.state in OPENISH | {"ask_qty", "ask_product", "confirm_add"}:
            if s.state in OPENISH:
                return note
            return join(note, s.last_prompt) if s.last_prompt else note
        rest = _dispatch(s, parse)
        return join(note, rest) if rest else note
    return _dispatch(s, parse)


def _dispatch(s: Sess, parse: Parse) -> Optional[Reply]:
    st = s.state
    pol = parse.polarity if parse.intent not in ("order", "add") else None
    if st in CONFIRM_STATES and not parse.category and parse.quantity is None and parse.intent != "question":
        pol = confirm_polarity(parse)

    # questions are answerable anywhere, then the pending question is repeated
    if parse.intent == "question":
        s.misses = 0
        ans = answer_question(s, parse)
        if st in OPENISH or not s.last_prompt:
            return ans
        return join(ans, s.last_prompt)

    if st == "confirm_addr":
        if pol == "yes":
            s.misses = 0
            s.address = s.addr_candidate
            return ask(s, "ask_save", R(s, "ask_save"))
        if pol == "no":
            return ask(s, "ask_addr", R(s, "ask_addr"))
        return unclear(s, noise=False)

    if st == "ask_save":
        if pol in ("yes", "no"):
            s.misses = 0
            if pol == "yes":
                db.set_address(s.device_id, s.address)
            first = R(s, "addr_saved" if pol == "yes" else "addr_once")
            return join(first, advance(s))
        return unclear(s, noise=False)

    if st == "ask_qty":
        if (
            parse.category
            and parse.quantity is None
            and s.draft.get("mode") == "add"
            and parse.category != s.draft.get("category")
        ):
            s.draft["category"] = parse.category
            s.draft["product_id"] = parse.product_id
        if parse.quantity is not None and parse.intent not in ("remove",):
            s.misses = s.nahi_count = 0
            s.draft["qty"], s.draft["unit"] = parse.quantity, parse.unit
            if s.draft.get("mode") == "change":
                return finish_change(s)
            if parse.product_id:
                s.draft["product_id"] = parse.product_id
            return advance(s)
        if pol == "no":
            s.nahi_count += 1
            if s.nahi_count >= 2:
                s.show_tiles = True
                return join(R(s, "tiles"))
            return R(s, "ask_qty")
        return unclear(s, noise=False)

    if st == "ask_product":
        mode = s.draft.get("mode", "add")
        chosen = None
        brand_hits = [BY_ID[i] for i in s.options if set(BY_ID[i].brand_words) & set(parse.tokens)]
        if parse.option and parse.option <= len(s.options):
            chosen = BY_ID[s.options[parse.option - 1]]
        elif parse.product_id and parse.product_id in s.options:
            chosen = BY_ID[parse.product_id]
        elif brand_hits:  # a brand was named: take it, or the best-rated of that brand's options
            chosen = brand_hits[0]
            if len(brand_hits) > 1:
                chosen, rk = choose_by_criteria(brand_hits, "best")
                s.draft["reason"] = rk
        elif parse.criteria and mode == "add":
            chosen, rk = choose_by_criteria([BY_ID[i] for i in s.options], parse.criteria)
            s.draft["reason"], s.draft["criteria"] = rk, parse.criteria
        elif parse.category and parse.category != (BY_ID[s.options[0]].category) and mode == "add":
            return new_draft(s, parse)  # switched to a different item
        if chosen:
            s.misses = s.nahi_count = 0
            s.show_tiles = False
            if mode == "remove":
                s.draft["product_id"] = chosen.id
                return ask(s, "confirm_remove", R(s, "rm_confirm", pn=chosen.name))
            if mode == "change":
                s.draft["product_id"] = chosen.id
                return finish_change(s)
            if parse.quantity is not None:
                s.draft["qty"], s.draft["unit"] = parse.quantity, parse.unit
            s.draft["product_id"] = chosen.id
            s.draft["category"] = chosen.category
            return advance(s)
        if pol == "no":
            s.nahi_count += 1
            if s.nahi_count >= 2:
                s.show_tiles = True
                return R(s, "tiles")
            return s.last_prompt
        return ask(s, "ask_product", R(s, "pick_help"))  # long list: guide, do not loop on "say again"

    if st == "ask_pack":
        if parse.quantity is not None and pol != "yes":
            s.misses = 0
            s.draft["qty"], s.draft["unit"], s.draft["pack_ok"] = parse.quantity, parse.unit, False
            return advance(s)
        if pol == "yes":
            s.misses = 0
            s.draft["pack_ok"] = True
            return advance(s)
        if pol == "no":
            s.draft = {}
            return ask(s, "anything_else", R(s, "dropped"))
        return unclear(s, noise=False)

    if st == "confirm_add":
        if parse.quantity is not None:  # "nahi, 2 kilo" or plain "2 kilo": new value
            s.misses = 0
            s.draft["qty"], s.draft["unit"], s.draft["pack_ok"] = parse.quantity, parse.unit, False
            return advance(s)
        if pol == "yes":
            s.misses = 0
            d = s.draft
            adapter.add_to_cart(s.device_id, d["product_id"], d["packs"])
            s.draft = {}
            return ask(s, "anything_else", R(s, "added"))
        if pol == "no":
            s.misses = 0
            s.draft = {}
            return ask(s, "anything_else", R(s, "dropped"))
        return unclear(s, noise=False)

    if st == "confirm_change":
        if pol == "yes":
            s.misses = 0
            adapter.update_quantity(s.device_id, s.draft["product_id"], s.draft["packs"])
            s.draft = {}
            return ask(s, "anything_else", R(s, "chg_done"))
        if pol == "no":
            s.draft = {}
            return ask(s, "anything_else", R(s, "kept"))
        return unclear(s, noise=False)

    if st == "confirm_remove":
        if pol == "yes":
            s.misses = 0
            adapter.remove_item(s.device_id, s.draft["product_id"])
            s.draft = {}
            return ask(s, "anything_else", R(s, "rm_done"))
        if pol == "no":
            s.draft = {}
            return ask(s, "anything_else", R(s, "kept"))
        return unclear(s, noise=False)

    if st == "confirm_order":
        if pol == "yes":
            s.misses = 0
            return ask(s, "checkout", R(s, "checkout_ready"))
        if pol == "no":
            s.misses = 0
            return ask(s, "ask_change", R(s, "ask_change"))
        return unclear(s, noise=False)

    # open-ish states: free commands
    if st == "anything_else" and parse.intent in ("yes", "no", "checkout"):
        s.misses = 0
        if parse.intent == "yes":
            return ask(s, "open", R(s, "ask_what"))
        return review(s)

    if parse.intent in ("yes", "no"):
        return None  # no pending question: ignore silently

    s.misses = 0
    s.show_tiles = False
    if parse.intent == "checkout":
        return review(s)
    if parse.intent == "remove":
        return start_remove(s, parse)
    if parse.intent == "change_quantity":
        return start_change(s, parse)
    if parse.intent in ("order", "add") and parse.category:
        return new_draft(s, parse)
    # an item we do not sell ("garam masala 100 kg"): say so, never guess a product
    unknown_word = any(
        len(w) >= 3 and w not in NORM.ACTION_WORDS and not w.replace(".", "").isdigit() for w in parse.tokens
    )
    wants = bool(set(parse.tokens) & WANT_WORDS) or parse.quantity is not None
    if unknown_word and wants:
        s.show_tiles = True
        return R(s, "not_stocked")
    if parse.quantity is not None:
        return ask(s, "open", R(s, "ask_what"))
    if parse.intent == "pick":
        return unclear(s, noise=False)
    return unclear(s, noise=True)
