# Storefront snapshots (optional, local only)

Save a storefront page from **your own browser** (File > Save Page As > "Webpage, HTML Only") into
`storefront_snapshots/blinkit/` or `storefront_snapshots/zepto/`, then run:

```bash
backend/.venv/bin/python -m app.storefront.importer     # from backend/
# or: curl -X POST localhost:8000/api/storefront/import
```

Product names, prices, images, availability and displayed delivery estimates found in the page's schema.org
JSON-LD / meta tags are matched to our catalog SKUs and cached locally. The voice flow then uses them and tags
those cards "Storefront data"; everything else stays mock ("Demo data"). Snapshots are git-ignored: they contain
third-party content, and the platforms' terms are yours to check before saving or using their pages.
