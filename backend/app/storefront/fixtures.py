"""Person-observed fixtures: a small set of products YOU look at in your own browser and record by hand.

No automation touches the platforms. You (or Claude, reading a screenshot YOU provide, with your confirmation)
write down what is visibly on screen; this module validates it, matches it to our SKUs and caches it, labelled
with when it was observed. Everything stays on this machine.

  python -m app.storefront.fixtures add --provider blinkit     # interactive entry
  python -m app.storefront.fixtures import                      # load data/fixtures/*.json
  python -m app.storefront.fixtures list | clear [--provider blinkit]
"""

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from .. import db
from ..catalog import BY_ID, CATEGORY_NAME, CATEGORY_SYNONYMS, PRODUCTS, L, Product
from . import cache
from .match import _pack, match_item

ROOT = Path(os.environ.get("STOREFRONT_FIXTURES", Path(__file__).resolve().parents[2] / "data" / "fixtures"))
IMAGES = ROOT / "images"
PUBLIC_API = os.environ.get("PUBLIC_API_URL", "http://localhost:8000")
PROVIDERS = ("blinkit", "zepto")
MAX_ITEMS = 150
_IMG_OK = re.compile(r"^[\w.\- ]+\.(png|jpe?g|webp)$", re.I)
_ETA = re.compile(r"(\d{1,2})\s*(?:-\s*\d{1,2}\s*)?(?:mins?|minutes?)\b", re.I)


class FixtureError(ValueError):
    pass


def _parse_ts(v) -> datetime:
    try:
        ts = datetime.fromisoformat(str(v))
    except ValueError as e:
        raise FixtureError(f"observed_at must be an ISO date-time like 2026-11-29T18:30:00+05:30 (got {v!r})") from e
    if ts.tzinfo is None:
        ts = ts.astimezone()  # assume local time
    if ts > datetime.now(timezone.utc):
        raise FixtureError("observed_at is in the future")
    return ts


def validate(doc: dict) -> None:
    if doc.get("provider") not in PROVIDERS:
        raise FixtureError(f"provider must be one of {PROVIDERS}")
    if doc.get("terms_acknowledged") is not True:
        raise FixtureError(
            "terms_acknowledged must be true: confirm you checked that recording these details "
            "for local, non-commercial prototype use is permitted by the platform's terms"
        )
    _parse_ts(doc.get("observed_at"))
    items = doc.get("items")
    if not isinstance(items, list) or not items:
        raise FixtureError("items must be a non-empty list")
    if len(items) > MAX_ITEMS:
        raise FixtureError(
            f"at most {MAX_ITEMS} items per fixture: this is for a small hand-picked set, not a catalogue"
        )
    for i, it in enumerate(items):
        if not str(it.get("name", "")).strip():
            raise FixtureError(f"items[{i}].name is required")
        price = it.get("price")
        if not isinstance(price, (int, float)) or isinstance(price, bool) or not (0 < price <= 100000):
            raise FixtureError(f"items[{i}].price must be a positive number in rupees")
        if "sku" in it and it["sku"] not in BY_ID:
            raise FixtureError(f"items[{i}].sku {it['sku']!r} is not in our catalog")
        if "rating" in it and not (
            isinstance(it["rating"], (int, float)) and not isinstance(it["rating"], bool) and 0 < it["rating"] <= 5
        ):
            raise FixtureError(f"items[{i}].rating must be between 0 and 5")
        if "review_count" in it and not (
            isinstance(it["review_count"], int) and not isinstance(it["review_count"], bool) and it["review_count"] >= 0
        ):
            raise FixtureError(f"items[{i}].review_count must be a whole number")
        if "review" in it and (not isinstance(it["review"], str) or len(it["review"]) > 140):
            raise FixtureError(
                f"items[{i}].review must be a short note of at most 140 characters (paraphrase, do not copy whole reviews)"
            )
        img = it.get("image_file")
        if img and not _IMG_OK.match(img):
            raise FixtureError(f"items[{i}].image_file must be a plain .png/.jpg/.webp file name in {IMAGES}")


def _register_new(it: dict) -> Optional[str]:
    """Item not in our 8-SKU catalog but tagged with a known `category`: add it as a catalog product so the
    voice flow can offer it. It only appears where a provider has an offer (this fixture), never invented."""
    cat = it.get("category")
    pack = _pack(f"{it.get('pack_size', '')} {it['name']}") or (1.0, "pack")  # sold by piece/pack: counted in packs
    if cat not in CATEGORY_NAME:
        return None
    parts = [x.strip() for x in it["name"].split("|")]
    brand = it.get("brand") or (
        parts[1] if len(parts) > 1 and len(parts[1].split()) <= 3 else " ".join(re.split(r"[ ,/]", parts[0])[:2])
    )
    sid = re.sub(r"[^a-z0-9]+", "-", f"{parts[0]} {brand} {pack[0]:g}{pack[1]}".lower()).strip("-")[:80]
    if sid not in BY_ID:
        name = L(parts[0], parts[0], parts[0])
        generic = {
            "atta",
            "wheat",
            "flour",
            "chakki",
            "whole",
            "fresh",
            "maida",
            "organic",
            "multigrain",
            "daily",
            "select",
            "superior",
            "sharbati",
            "pure",
            "traditional",
            "high",
            "protein",
            "fibre",
            "good",
            "value",
        }
        words = tuple(w for w in re.sub(r"[^a-z0-9 ]", " ", brand.lower()).split() if len(w) > 3 and w not in generic)
        p = Product(
            id=sid,
            category=cat,
            name=name,
            short=L(brand, brand, brand),
            pack_size=pack[0],
            unit=pack[1],
            price=int(it["price"]),
            eta_min=15,
            emoji="",
            brand_words=words,
            store="",
            rating=0.0,
        )
        PRODUCTS.append(p)
        BY_ID[sid] = p
    return sid


def _register_categories(doc: dict) -> None:
    """A fixture may introduce categories: {"categories": {"namak": {"label": "namak", "words": ["namak", "salt"]}}}."""
    for cid, c in (doc.get("categories") or {}).items():
        if cid not in CATEGORY_NAME:
            lab = str(c.get("label") or cid)
            CATEGORY_NAME[cid] = L(lab, c.get("label_hi") or lab, str(c.get("label_en") or lab))
        words = CATEGORY_SYNONYMS.setdefault(cid, [])
        for w in c.get("words", []):
            if w not in words:
                words.append(str(w).lower())


def import_doc(doc: dict, source: str = "fixture") -> dict:
    validate(doc)
    _register_categories(doc)
    pid = doc["provider"]
    observed = _parse_ts(doc["observed_at"]).isoformat(timespec="minutes")
    res = {"provider": pid, "observedAt": observed, "imported": [], "unmatched": [], "warnings": []}
    for it in doc["items"]:
        sku_id = it.get("sku")
        if not sku_id and it.get("category"):
            sku_id = _register_new(it)  # tagged with a category: its own product, never folded into a base SKU
        if not sku_id:
            m = match_item(f"{it['name']} {it.get('pack_size', '')}".strip())
            sku_id = m.id if m else _register_new(it)
        if not sku_id:
            res["unmatched"].append(it["name"])
            continue
        image = None
        if it.get("image_file"):
            f = IMAGES / it["image_file"]
            if f.is_file() and f.stat().st_size <= 2 * 1024 * 1024:
                image = f"{PUBLIC_API}/api/fixtures/images/{it['image_file']}"
            else:
                res["warnings"].append(f"{it['name']}: image {it['image_file']} missing or over 2 MB; skipped")
        eta_text = it.get("eta_text")
        m_eta = _ETA.search(eta_text or "")
        note = " | ".join(
            x
            for x in (
                doc.get("location_note"),
                it.get("note"),
                f"pack as shown: {it.get('pack_size')}" if it.get("pack_size") else None,
            )
            if x
        )
        cache.put(
            pid,
            sku_id,
            price=int(round(it["price"])),
            eta_min=int(m_eta.group(1)) if m_eta else None,
            eta_text=eta_text,
            image=image,
            in_stock=bool(it.get("in_stock", True)),
            source_url=source,
            origin="fixture",
            item_name=it["name"],
            observed_at=observed,
            note=note or None,
            rating=float(it["rating"]) if it.get("rating") else None,
            review_count=it.get("review_count"),
            review=(it.get("review") or None),
        )
        res["imported"].append({"sku": sku_id, "name": it["name"], "price": int(round(it["price"]))})
    return res


def import_all(root: Optional[Path] = None) -> dict:
    base = Path(root) if root else ROOT
    out = {"dir": str(base), "files": [], "errors": []}
    cache.clear_fixtures()  # the files are the full truth: stale rows from removed/edited items must not survive
    for f in sorted(base.glob("*.json")) if base.is_dir() else []:
        try:
            doc = json.loads(f.read_text(encoding="utf-8"))
            r = import_doc(doc, source=f.name)
            r["file"] = f.name
            out["files"].append(r)
        except (FixtureError, json.JSONDecodeError) as e:
            out["errors"].append({"file": f.name, "error": str(e)})
    return out


# ------------------------- interactive entry -------------------------


def _ask(prompt: str, default: str = "") -> str:
    v = input(f"{prompt}{f' [{default}]' if default else ''}: ").strip()
    return v or default


def add_interactive(provider: str) -> Path:
    print(f"Recording what you can SEE on {provider}'s pages in your own browser. Nothing is fetched automatically.")
    ok = _ask(
        "Have you checked the platform's terms allow recording these details for local prototype use? (yes/no)", "no"
    )
    if ok.lower() not in ("y", "yes"):
        sys.exit("Stopped: terms not acknowledged.")
    doc = {
        "provider": provider,
        "terms_acknowledged": True,
        "observed_at": _ask(
            "When did you observe this (ISO, blank = now)", datetime.now().astimezone().isoformat(timespec="minutes")
        ),
        "location_note": _ask("Location shown in your browser (e.g. 'Lucknow 226010')"),
        "items": [],
    }
    while True:
        name = _ask("Product name as displayed (blank to finish)")
        if not name:
            break
        item = {
            "name": name,
            "pack_size": _ask("Pack size as displayed (e.g. 5 kg)"),
            "price": float(_ask("Price in rupees as displayed")),
            "in_stock": _ask("In stock? (y/n)", "y").lower().startswith("y"),
            "eta_text": _ask("Delivery estimate as displayed (e.g. '9 mins', blank if none)") or None,
            "rating": float(_ask("Star rating as displayed (blank if none)", "0") or 0) or None,
            "review_count": int(_ask("Number of ratings as displayed (blank if none)", "0") or 0) or None,
            "review": _ask("Short note on what reviews say, paraphrased, max 140 chars (blank if none)") or None,
            "image_file": _ask(f"Image file name saved in {IMAGES} (blank = none)") or None,
        }
        sku = _ask(f"Catalog SKU to map to {sorted(BY_ID)} (blank = auto-match)")
        if sku:
            item["sku"] = sku
        doc["items"].append({k: v for k, v in item.items() if v not in (None, "")})
    validate(doc)
    ROOT.mkdir(parents=True, exist_ok=True)
    path = ROOT / f"{provider}-{datetime.now():%Y%m%d-%H%M}.json"
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {path}. Import with: python -m app.storefront.fixtures import")
    return path


def main(argv=None):
    ap = argparse.ArgumentParser(prog="fixtures")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("--provider", choices=PROVIDERS, required=True)
    sub.add_parser("import")
    sub.add_parser("list")
    c = sub.add_parser("clear")
    c.add_argument("--provider", choices=PROVIDERS)
    args = ap.parse_args(argv)
    if args.cmd == "add":
        add_interactive(args.provider)
    elif args.cmd == "import":
        print(json.dumps(import_all(), indent=2, ensure_ascii=False))
    elif args.cmd == "list":
        rows = (
            db.get()
            .execute(
                "SELECT provider, product_id, price, eta_text, observed_at, item_name FROM storefront_offers WHERE origin='fixture'"
            )
            .fetchall()
        )
        for r in rows:
            print(dict(r))
    elif args.cmd == "clear":
        db.get().execute(
            "DELETE FROM storefront_offers WHERE origin='fixture'" + (" AND provider=?" if args.provider else ""),
            (args.provider,) if args.provider else (),
        )
        db.get().commit()
        print("cleared fixture offers")


if __name__ == "__main__":
    main()
