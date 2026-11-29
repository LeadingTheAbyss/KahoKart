"""Optional live reader: renders pages in a real (unmodified) Chromium via Playwright, only where allowed.

Off unless STOREFRONT_LIVE=1. URLs come from data/storefront_urls.json that YOU provide:
    {"zepto": ["https://www.zepto.com/..."], "blinkit": [...]}
Per page: robots.txt must allow it, we pace requests, cap pages per run, and stop at the first block
(403/429/bot challenge/CAPTCHA). No stealth plugins, no header/UA spoofing, no retries, no private APIs.
"""

import json
import os
from pathlib import Path

from . import cache
from .extract import extract
from .match import match_item
from .policy import Policy, RobotsDisallowed, StorefrontBlocked

URLS_FILE = Path(
    os.environ.get("STOREFRONT_URLS", Path(__file__).resolve().parents[2] / "data" / "storefront_urls.json")
)
MAX_PAGES = int(os.environ.get("STOREFRONT_MAX_PAGES", "5"))


async def refresh_live() -> dict:
    if os.environ.get("STOREFRONT_LIVE") != "1":
        return {"skipped": "live reading is off (set STOREFRONT_LIVE=1 and provide data/storefront_urls.json)"}
    if not URLS_FILE.exists():
        return {"skipped": f"no URL list at {URLS_FILE}"}
    urls = json.loads(URLS_FILE.read_text())
    pol = Policy()
    report: dict = {"pages": []}
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        return {"skipped": "playwright not installed"}
    budget = MAX_PAGES
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        ctx = await browser.new_context(locale="en-IN")
        for pid, plist in urls.items():
            for url in plist:
                if budget <= 0:
                    report["pages"].append({"url": url, "result": "skipped: page budget reached"})
                    continue
                entry = {"provider": pid, "url": url}
                try:
                    pol.assert_allowed(url)
                    pol.wait_turn(url)
                    budget -= 1
                    page = await ctx.new_page()
                    resp = await page.goto(url, wait_until="domcontentloaded", timeout=25000)
                    await page.wait_for_timeout(3000)
                    html = await page.content()
                    await page.close()
                    pol.inspect(url, resp.status if resp else None, html)
                    n = 0
                    for it in extract(html):
                        sku = match_item(it.name)
                        if sku and it.price is not None:
                            cache.put(
                                pid,
                                sku.id,
                                price=it.price,
                                eta_min=it.eta_min,
                                eta_text=it.eta_text,
                                image=it.image,
                                in_stock=it.in_stock,
                                source_url=url,
                                origin="browser",
                                item_name=it.name,
                            )
                            n += 1
                    entry["result"] = f"ok: {n} offers cached"
                except (RobotsDisallowed, StorefrontBlocked) as e:
                    entry["result"] = f"stopped: {e}"
                except Exception as e:  # network/timeouts: report, keep going gracefully
                    entry["result"] = f"error: {type(e).__name__}"
                report["pages"].append(entry)
        await browser.close()
    return report
