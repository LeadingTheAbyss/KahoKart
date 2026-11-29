"""Turn rendered/saved storefront HTML into normalised items, using only what a page openly publishes:
schema.org JSON-LD (Product / ItemList / @graph) and OpenGraph/product meta tags. No private API calls."""

import json
import re
from dataclasses import dataclass
from html import unescape
from typing import Optional

_JSONLD = re.compile(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', re.S | re.I)
_META = re.compile(r'<meta[^>]+(?:property|name)=["\']([^"\']+)["\'][^>]*content=["\']([^"\']*)["\']', re.I)
_ETA = re.compile(r"(\d{1,2})\s*(?:-\s*\d{1,2}\s*)?(?:mins?|minutes?)\b", re.I)


@dataclass
class Item:
    name: str
    price: Optional[int]
    image: Optional[str]
    in_stock: bool
    eta_text: Optional[str]
    eta_min: Optional[int]
    url: Optional[str]


def _price(v) -> Optional[int]:
    try:
        return int(round(float(str(v).replace(",", "").replace("₹", "").strip())))
    except (TypeError, ValueError):
        return None


def _walk(node):
    if isinstance(node, list):
        for n in node:
            yield from _walk(n)
    elif isinstance(node, dict):
        yield node
        for k in ("@graph", "itemListElement", "item", "mainEntity", "hasPart"):
            if k in node:
                yield from _walk(node[k])


def _is(node, typ: str) -> bool:
    t = node.get("@type")
    return typ in t if isinstance(t, list) else t == typ


def _item(node: dict, eta_text: Optional[str], eta_min: Optional[int]) -> Optional[Item]:
    name = node.get("name")
    offers = node.get("offers")
    if isinstance(offers, list):
        offers = offers[0] if offers else {}
    offers = offers or {}
    price = _price(offers.get("price") or offers.get("lowPrice"))
    if not name or price is None:
        return None
    img = node.get("image")
    if isinstance(img, list):
        img = img[0] if img else None
    if isinstance(img, dict):
        img = img.get("url")
    avail = str(offers.get("availability", "InStock"))
    return Item(
        name=unescape(str(name)).strip(),
        price=price,
        image=img if isinstance(img, str) else None,
        in_stock="OutOfStock" not in avail and "SoldOut" not in avail,
        eta_text=eta_text,
        eta_min=eta_min,
        url=node.get("url") or offers.get("url"),
    )


def extract(html: str) -> list[Item]:
    # delivery estimate as displayed on the page (first "N mins" in visible text)
    text = re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", html, flags=re.S | re.I)
    m = _ETA.search(text)
    eta_text, eta_min = (m.group(0), int(m.group(1))) if m else (None, None)

    items: list[Item] = []
    for blob in _JSONLD.findall(html):
        try:
            data = json.loads(blob.strip())
        except json.JSONDecodeError:
            continue
        for node in _walk(data):
            if isinstance(node, dict) and _is(node, "Product"):
                it = _item(node, eta_text, eta_min)
                if it:
                    items.append(it)
    if not items:  # single-product page exposing OpenGraph/product meta only
        meta = {k.lower(): v for k, v in _META.findall(html)}
        price = _price(meta.get("product:price:amount") or meta.get("og:price:amount"))
        name = meta.get("og:title")
        if name and price is not None:
            items.append(Item(unescape(name), price, meta.get("og:image"), True, eta_text, eta_min, meta.get("og:url")))
    seen, uniq = set(), []
    for it in items:
        k = (it.name.lower(), it.price)
        if k not in seen:
            seen.add(k)
            uniq.append(it)
    return uniq
