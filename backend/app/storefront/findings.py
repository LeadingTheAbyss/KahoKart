"""What was actually observable when this was investigated (2026-11-29). Re-run `python -m app.storefront.probe <url>`
to re-check; findings can change. We record refusals and stop - we do not work around them."""

FINDINGS = {
    "checked": "2026-11-29",
    "blinkit": {
        "host": "blinkit.com",
        "robots_txt": "HTTP 403 to an automated, honestly-identified client (access refused)",
        "storefront_pages": "Not loaded with a browser: the 403 on the very first request is an access restriction, so automated access stops here.",
        "accessible": [],
        "not_accessible": ["robots.txt (403)", "storefront pages (not attempted: access refused)"],
    },
    "zepto": {
        "host": "www.zepto.com",
        "robots_txt": "HTTP 200. Allows /, but disallows /search, /cart/, /order/, /api/, /location/, /account*, /buy/*, /Deeplink*, /ProcessOrder/",
        "storefront_pages": "Plain Chromium (Playwright, no stealth) got HTTP 202 with an empty body on the home page: a bot challenge. Terms page and sitemap returned the same. Stopped; host remembered as blocked.",
        "accessible": ["robots.txt"],
        "not_accessible": [
            "home page (bot challenge)",
            "sitemap.xml (bot challenge)",
            "terms page (bot challenge)",
            "search results (disallowed by robots.txt)",
            "cart / order / location / API (disallowed)",
        ],
    },
}
