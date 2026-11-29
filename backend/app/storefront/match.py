"""Map an extracted storefront item onto one of our catalog SKUs (brand + category + pack size)."""

import re
from typing import Optional

from .. import normalize as N
from ..catalog import PRODUCTS, Product

_SIZE = re.compile(r"(\d+(?:\.\d+)?)\s*(kg|g|gm|l|ltr|litre|liter|ml)\b", re.I)


def _pack(name: str):
    m = _SIZE.search(name)
    if not m:
        return None
    v, u = float(m.group(1)), m.group(2).lower()
    if u in ("g", "gm"):
        return round(v / 1000, 3), "kg"
    if u == "ml":
        return round(v / 1000, 3), "L"
    return v, ("kg" if u == "kg" else "L")


def match_item(name: str) -> Optional[Product]:
    toks = N.normalize(name)
    scores = N.category_scores(toks)
    cat = max(scores, key=scores.get)
    if scores[cat] < N.CAT_MIN:
        return None
    cands = [p for p in PRODUCTS if p.category == cat]
    pack = _pack(name)
    best, best_s = None, 0
    for p in cands:
        s = 0
        if any(t in p.brand_words for t in toks):
            s += 2
        if pack and pack == (p.pack_size, p.unit):
            s += 1
        elif pack:
            s -= 2  # different pack size is a different SKU
        if s > best_s:
            best, best_s = p, s
    return best if best_s >= 2 else None  # require the brand to match; never guess
