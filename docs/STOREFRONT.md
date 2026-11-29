# Storefront data: what is accessible, what is not (investigated 2026-11-29)

Goal: real product names, prices, images, availability and delivery estimates from the public Blinkit and Zepto
storefronts, inside the platforms' access rules, with mock fallback. Method: honest, unmodified Playwright
Chromium (no stealth, no spoofed headers), robots.txt first, rate limited, stop at the first refusal.

## Observed

| | Blinkit (blinkit.com) | Zepto (www.zepto.com) |
|---|---|---|
| robots.txt | **HTTP 403** to an automated client (refused) | HTTP 200. `Allow: /`, but `Disallow:` `/search`, `/cart/`, `/order/`, `/api/`, `/location/`, `/account*`, `/buy/*`, `/Deeplink*`, `/ProcessOrder/` |
| Storefront pages in a browser | Not loaded: the 403 on the first request is an access restriction | **HTTP 202, empty body** on the home page: a bot challenge. Sitemap and terms page the same. |
| Product search | not reachable | disallowed by robots.txt |
| Names / prices / images / availability / ETA | **not accessible to automation** | **not accessible to automation** (challenge) |

Zepto was recorded as blocked (24 h) so nothing retries. We did not try to solve or evade the challenge, and did
not use any private API. Bot challenges exist precisely to stop automated readers; getting past one is out of scope.

## What works (implemented)

- `storefront/policy.py`: robots.txt gate (403/unreachable = refused), per-host rate limit, honest UA, block
  detection (403/429, empty-202 challenge, CAPTCHA markers) with 24 h memory.
- `storefront/extract.py`: pulls name, price, image, availability and the displayed "N mins" estimate from a page's
  schema.org JSON-LD / OpenGraph tags. `storefront/match.py`: maps items to catalog SKUs (brand + category + pack
  size; never guesses).
- `storefront/cache.py`: local SQLite cache; voice turns only read the cache (no network during a conversation).
- **Import from pages you saved yourself** (`storefront/importer.py`, see `backend/data/README.md`): real data from
  your own browsing, no automated access to the platforms.
- `storefront/reader.py`: optional live reader, off by default (`STOREFRONT_LIVE=1`, URLs you provide in
  `data/storefront_urls.json`, robots-checked, 5-page cap, stops at first block). Today it would stop immediately
  on both sites.
- Providers use cached storefront offers when present and fall back to mock per item. Cards are tagged
  "Storefront data" vs "Demo data". `GET /api/storefront/status` reports findings, cache and blocked hosts.

## Honest limits

- No real storefront page has been parsed in this repo: tests use synthetic pages in the same JSON-LD shape.
  Real pages may use a different structure (or none); the importer reports unmatched items so you can see.
- Storefront prices are location-specific; a saved page reflects whatever location your browser had.
- Check each platform's terms before saving or using its pages. This code never contacts them except the
  optional, robots-gated reader.
