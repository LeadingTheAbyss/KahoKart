"""ONDC provider: reads the Beckn/ONDC retail `on_search` catalog format.

ONDC is an open network (Beckn protocol). Buyer apps must be registered with the ONDC registry and receive
`on_search` callbacks on a public HTTPS endpoint, so a purely local prototype cannot join the live network.
This provider therefore parses a recorded/synthetic `on_search` payload from data/ondc/ with the same code a
live buyer app would use. Switch the file (ONDC_CATALOG) to a payload recorded from ONDC staging when available.

Beckn catalogs carry price, stock and time-to-ship but no ratings (ratings use a separate /rating call), so
offers here have rating 0 and the UI shows none. Checkout is always a handoff: nothing here can pay.
"""

import json
import os
import re
from typing import Optional

from ..storefront.match import match_item
from .base import Offer

_DEFAULT = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "data", "ondc", "on_search.sample.json"
)


def _minutes(iso: Optional[str], default: int = 45) -> int:
    m = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?", iso or "")
    if not m or not (m.group(1) or m.group(2)):
        return default
    return int(m.group(1) or 0) * 60 + int(m.group(2) or 0)


def parse_on_search(doc: dict) -> dict[str, Offer]:
    """Beckn on_search -> {sku id: cheapest in-stock Offer}. Unmatched items are skipped, never guessed."""
    out: dict[str, Offer] = {}
    ctx = doc.get("context", {})
    day = (ctx.get("timestamp") or "")[:10] or None
    for prov in doc.get("message", {}).get("catalog", {}).get("bpp/providers", []):
        seller = (prov.get("descriptor") or {}).get("name", "")
        for it in prov.get("items", []):
            sku = match_item((it.get("descriptor") or {}).get("name", ""))
            if not sku:
                continue
            try:
                price = round(float(it["price"]["value"]))
                count = int(it["quantity"]["available"]["count"])
            except (KeyError, ValueError, TypeError):
                continue
            imgs = (it.get("descriptor") or {}).get("images") or []
            o = Offer(
                "ondc",
                price,
                _minutes(it.get("@ondc/org/time_to_ship")),
                0.0,
                0,
                None,
                in_stock=count > 0,
                source="ondc",
                image=imgs[0] if imgs else None,
                eta_text=seller or None,
                observed_at=day,
            )
            old = out.get(sku.id)
            if not old or (o.in_stock and (not old.in_stock or o.price < old.price)):
                out[sku.id] = o
    return out


def build_search_request(item_name: str, city: str = "std:0522", gps: str = "26.8467,80.9462") -> dict:
    """The Beckn /search body a live buyer app would POST (signed) to the ONDC gateway."""
    return {
        "context": {
            "domain": "ONDC:RET10",
            "action": "search",
            "country": "IND",
            "city": city,
            "core_version": "1.2.0",
        },
        "message": {
            "intent": {
                "item": {"descriptor": {"name": item_name}},
                "fulfillment": {"type": "Delivery", "end": {"location": {"gps": gps}}},
                "payment": {"@ondc/org/buyer_app_finder_fee_type": "percent"},
            }
        },
    }


class ONDCProvider:
    id = "ondc"
    label = "ONDC"
    mode = "mock"  # recorded/synthetic network data; see module docstring

    def __init__(self, path: Optional[str] = None):
        self.path = path or os.environ.get("ONDC_CATALOG", _DEFAULT)
        self.handoff_url = os.environ.get("ONDC_URL", "https://ondc.org")
        self._offers: dict[str, Offer] = {}
        try:
            with open(self.path, encoding="utf-8") as f:
                self._offers = parse_on_search(json.load(f))
        except (OSError, ValueError):
            pass  # no catalog file: provider simply has no offers

    def offer(self, product_id: str) -> Optional[Offer]:
        return self._offers.get(product_id)

    def capabilities(self) -> dict:
        return {
            "search": "beckn on_search (recorded)",
            "prices": "catalog",
            "reviews": "not in catalog",
            "cart": "local",
            "checkout": "handoff",
        }

    def status(self) -> dict:
        return {
            "id": self.id,
            "name": self.label,
            "mode": self.mode,
            "capabilities": self.capabilities(),
            "handoffUrl": self.handoff_url,
            "dataSource": "ondc on_search file",
            "ondcOffers": len(self._offers),
            "live": {
                "available": False,
                "reason": "Joining ONDC needs registry onboarding, signing keys and a public callback URL.",
            },
        }
