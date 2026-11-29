"""Provider registry + offer resolution.

The voice flow keeps working on catalog SKUs (Product). A provider contributes an Offer (price, ETA, stock,
rating, reviews) for a SKU. `resolve` returns the SKU with the best/preferred offer applied, so the existing
state machine, templates and UI work unchanged while now showing which platform each item comes from.
"""

import os
from contextvars import ContextVar
from dataclasses import replace
from typing import Optional

from .. import catalog
from ..catalog import PRODUCTS, Product
from . import live, mock, ondc
from .base import LiveUnavailable, Offer  # noqa: F401


def _build() -> dict:
    out = {}
    for pid, mk, mk_live, env in (
        ("blinkit", mock.blinkit, live.blinkit_live, "BLINKIT_MODE"),
        ("zepto", mock.zepto, live.zepto_live, "ZEPTO_MODE"),
    ):
        m = mk()
        wanted = os.environ.get(env, "mock").lower()
        p = m
        note = None
        if wanted == "live":
            # live requested: probe; with no sanctioned API this always falls back to mock, visibly.
            stub = mk_live(m.handoff_url)
            try:
                stub.offer("probe")
            except LiveUnavailable as e:
                note = f"live requested but unavailable, using mock: {e}"
        out[pid] = (p, note)
    out["ondc"] = (ondc.ONDCProvider(), None)
    return out


_PROVIDERS = _build()
PROVIDERS = {k: v[0] for k, v in _PROVIDERS.items()}

# per-request provider preference: "auto" (best offer) | "blinkit" | "zepto"
PREF: ContextVar[str] = ContextVar("provider_pref", default="auto")


def statuses() -> list[dict]:
    res = []
    for prov, note in _PROVIDERS.values():
        s = prov.status()
        if note:
            s["note"] = note
        res.append(s)
    return res


def _recorded_only() -> set:
    """Providers whose data a person recorded. When any exist, only those are used: no mock prices beside them."""
    try:
        from ..storefront import cache

        return {pid for pid in PROVIDERS if cache.has_fixtures(pid)}
    except Exception:
        return set()


def offers_for(product_id: str) -> dict[str, Offer]:
    only = _recorded_only()
    return {
        pid: o
        for pid, p in PROVIDERS.items()
        if (not only or pid in only) and (o := p.offer(product_id)) and o.in_stock
    }


def best_offer(offers: dict[str, Offer]) -> Optional[Offer]:
    return min(offers.values(), key=lambda o: (o.price, o.eta_min)) if offers else None


def resolve(product_id: str, provider: Optional[str] = None) -> Product:
    base = catalog.BY_ID[product_id]
    offers = offers_for(product_id)
    if not offers:
        return base
    want = provider or PREF.get()
    fallback = False
    if want != "auto" and want in offers:
        o = offers[want]
    else:
        o = best_offer(offers)
        fallback = want != "auto" and want not in offers
    return replace(
        base,
        price=o.price,
        eta_min=o.eta_min,
        store=PROVIDERS[o.provider].label,
        store_id=o.provider,
        rating=o.rating,
        review_count=o.review_count,
        review=o.review,
        fallback=fallback,
        source=o.source,
        image=o.image,
        observed_at=o.observed_at,
    )


def search(category: str) -> list[Product]:
    return [resolve(p.id) for p in PRODUCTS if p.category == category and offers_for(p.id)]


class _Index:
    """BY_ID drop-in: always returns the offer-applied product for the active preference."""

    def __getitem__(self, pid: str) -> Product:
        return resolve(pid)

    def get(self, pid, default=None):
        try:
            return resolve(pid)
        except KeyError:
            return default


BY_ID = _Index()
