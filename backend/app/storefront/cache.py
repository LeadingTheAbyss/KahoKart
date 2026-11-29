import contextlib

"""Local cache of storefront-derived offers (SQLite). Voice turns only ever read this cache: no network in a turn."""
import time
from datetime import datetime
from typing import Optional

from .. import db
from ..catalog import L
from ..providers.base import Offer

TTL_S = 7 * 24 * 3600  # imported page snapshots stay valid for a week
FIXTURE_TTL_S = 30 * 24 * 3600  # person-observed fixtures: a month, then we fall back to mock (prices go stale)


def _ensure():
    con = db.get()
    con.execute(
        """CREATE TABLE IF NOT EXISTS storefront_offers(
             provider TEXT, product_id TEXT, price INTEGER, eta_min INTEGER, eta_text TEXT, image TEXT,
             in_stock INTEGER, source_url TEXT, origin TEXT, item_name TEXT, fetched_at REAL,
             PRIMARY KEY(provider, product_id))"""
    )
    cols = [r["name"] for r in con.execute("PRAGMA table_info(storefront_offers)").fetchall()]
    for col, typ in (
        ("observed_at", "TEXT"),
        ("note", "TEXT"),
        ("rating", "REAL"),
        ("review_count", "INTEGER"),
        ("review", "TEXT"),
    ):
        if col not in cols:
            con.execute(f"ALTER TABLE storefront_offers ADD COLUMN {col} {typ}")
    con.commit()


def put(
    provider: str,
    product_id: str,
    *,
    price: int,
    eta_min: Optional[int],
    eta_text: Optional[str],
    image: Optional[str],
    in_stock: bool,
    source_url: str,
    origin: str,
    item_name: str,
    observed_at: Optional[str] = None,
    note: Optional[str] = None,
    rating: Optional[float] = None,
    review_count: Optional[int] = None,
    review: Optional[str] = None,
):
    _ensure()
    db.get().execute(
        """INSERT OR REPLACE INTO storefront_offers(provider, product_id, price, eta_min, eta_text, image, in_stock,
             source_url, origin, item_name, fetched_at, observed_at, note, rating, review_count, review)
             VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            provider,
            product_id,
            price,
            eta_min,
            eta_text,
            image,
            int(in_stock),
            source_url,
            origin,
            item_name,
            time.time(),
            observed_at,
            note,
            rating,
            review_count,
            review,
        ),
    )
    db.get().commit()


def get_offer(provider: str, product_id: str, mock: Optional[Offer]) -> Optional[Offer]:
    """Cached storefront offer merged over the mock offer (ratings/reviews/ETA come from mock when not on the page)."""
    _ensure()
    r = (
        db.get()
        .execute("SELECT * FROM storefront_offers WHERE provider=? AND product_id=?", (provider, product_id))
        .fetchone()
    )
    if not r:
        return None
    is_fixture = r["origin"] == "fixture"
    seen = r["fetched_at"]
    if is_fixture and r["observed_at"]:  # age of the DATA = when the person observed it, not when it was imported
        with contextlib.suppress(ValueError):
            seen = datetime.fromisoformat(r["observed_at"]).timestamp()
    if time.time() - seen > (FIXTURE_TTL_S if is_fixture else TTL_S):
        return None
    base = mock
    return Offer(
        provider=provider,
        price=r["price"],
        eta_min=r["eta_min"] if r["eta_min"] is not None else (base.eta_min if base else 15),
        # ratings/reviews appear only if the person recorded them; mock ones are never carried over
        rating=r["rating"] or 0.0,
        review_count=r["review_count"] or 0,
        review=L(r["review"], r["review"], r["review"]) if r["review"] else None,
        in_stock=bool(r["in_stock"]),
        source="fixture" if is_fixture else "storefront",
        image=r["image"],
        eta_text=r["eta_text"],
        observed_at=r["observed_at"],
    )


def summary() -> dict:
    _ensure()
    rows = (
        db.get()
        .execute("SELECT provider, COUNT(*) n, MAX(fetched_at) last FROM storefront_offers GROUP BY provider")
        .fetchall()
    )
    return {r["provider"]: {"offers": r["n"], "lastFetched": r["last"]} for r in rows}


def clear(provider: Optional[str] = None):
    _ensure()
    if provider:
        db.get().execute("DELETE FROM storefront_offers WHERE provider=?", (provider,))
    else:
        db.get().execute("DELETE FROM storefront_offers")
    db.get().commit()


def clear_fixtures() -> None:
    _ensure()
    db.get().execute("DELETE FROM storefront_offers WHERE origin='fixture'")
    db.get().commit()


def has_fixtures(provider: str) -> bool:
    """True when this provider has at least one still-fresh person-observed fixture row."""
    _ensure()
    for r in db.get().execute(
        "SELECT observed_at FROM storefront_offers WHERE provider=? AND origin='fixture'", (provider,)
    ):
        try:
            if time.time() - datetime.fromisoformat(r["observed_at"]).timestamp() <= FIXTURE_TTL_S:
                return True
        except (TypeError, ValueError):
            continue
    return False
