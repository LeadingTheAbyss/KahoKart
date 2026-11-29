"""Import storefront pages that YOU saved from your own browser ("Save page as... HTML").

Nothing is fetched from the platforms here: we only parse local files, so it needs no bot-protection workaround.
Layout:  backend/data/storefront_snapshots/<provider>/*.html   (provider = blinkit | zepto)
"""

import os
from pathlib import Path

from . import cache
from .extract import extract
from .match import match_item

ROOT = Path(
    os.environ.get("STOREFRONT_SNAPSHOTS", Path(__file__).resolve().parents[2] / "data" / "storefront_snapshots")
)


def import_snapshots(provider: str | None = None, root: Path | None = None) -> dict:
    base = Path(root) if root else ROOT
    providers = [provider] if provider else ["blinkit", "zepto"]
    summary = {"dir": str(base), "providers": {}}
    for pid in providers:
        d = base / pid
        files = sorted(d.glob("*.htm*")) if d.is_dir() else []
        info = {"files": len(files), "itemsFound": 0, "matched": 0, "unmatched": [], "offersCached": []}
        for f in files:
            html = f.read_text(encoding="utf-8", errors="replace")
            for it in extract(html):
                info["itemsFound"] += 1
                sku = match_item(it.name)
                if not sku or it.price is None:
                    info["unmatched"].append(it.name)
                    continue
                cache.put(
                    pid,
                    sku.id,
                    price=it.price,
                    eta_min=it.eta_min,
                    eta_text=it.eta_text,
                    image=it.image,
                    in_stock=it.in_stock,
                    source_url=it.url or f.name,
                    origin="snapshot",
                    item_name=it.name,
                )
                info["matched"] += 1
                info["offersCached"].append({"sku": sku.id, "name": it.name, "price": it.price})
        summary["providers"][pid] = info
    return summary


if __name__ == "__main__":
    import json

    print(json.dumps(import_snapshots(), indent=2, ensure_ascii=False))
