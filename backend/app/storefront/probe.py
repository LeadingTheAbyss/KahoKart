"""One-off, rate-limited accessibility probe. Reports exactly what a normal browser navigation exposes.

  python -m app.storefront.probe https://www.zepto.com/

Honest default Playwright Chromium (no stealth/evasion). Stops at the first block and records it.
"""

import asyncio
import json
import sys

from playwright.async_api import async_playwright

from .policy import Policy, RobotsDisallowed, StorefrontBlocked


async def probe(url: str) -> dict:
    pol = Policy()
    out: dict = {"url": url, "robots": pol.robots_status(url)}
    try:
        pol.assert_allowed(url)
    except (RobotsDisallowed, StorefrontBlocked) as e:
        out["result"] = f"STOPPED before loading: {e}"
        return out
    pol.wait_turn(url)
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        ctx = await browser.new_context(locale="en-IN", viewport={"width": 1280, "height": 900})
        page = await ctx.new_page()
        try:
            resp = await page.goto(url, wait_until="domcontentloaded", timeout=25000)
            await page.wait_for_timeout(4000)
            html = await page.content()
            status = resp.status if resp else None
            out["status"] = status
            out["title"] = await page.title()
            out["html_bytes"] = len(html)
            try:
                pol.inspect(url, status, html)
            except StorefrontBlocked as e:
                out["result"] = f"BLOCKED: {e}"
                return out
            out["jsonld_blocks"] = await page.eval_on_selector_all(
                'script[type="application/ld+json"]', "els => els.map(e => e.textContent.slice(0, 400))"
            )
            out["og"] = await page.eval_on_selector_all(
                'meta[property^="og:"]',
                "els => els.map(e => [e.getAttribute('property'), (e.content||'').slice(0,120)])",
            )
            out["links_sample"] = await page.eval_on_selector_all(
                "a[href]", "els => [...new Set(els.map(e => e.getAttribute('href')))].slice(0, 40)"
            )
            out["body_text_sample"] = (await page.inner_text("body"))[:700]
            out["result"] = "LOADED"
        except Exception as e:
            out["result"] = f"ERROR: {type(e).__name__}: {e}"
        finally:
            await browser.close()
    return out


if __name__ == "__main__":
    print(json.dumps(asyncio.run(probe(sys.argv[1])), indent=2, ensure_ascii=False))
