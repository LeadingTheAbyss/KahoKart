# Supervised, person-observed fixtures

Use your own browser (you log in yourself) as a **visual reference**, record a small hand-picked set of what is
visible, and load it into the existing provider layer. Nothing here automates, crawls, or touches an authenticated
session.

## Feasibility (checked against this codebase)

| Need | Possible? | How |
|---|---|---|
| You browse and pick products | Yes | Your own browser. We never ask for passwords, OTPs, cookies or tokens. |
| Visually inspect name, price, image, pack size, ETA | Yes | You read them, or give Claude a **screenshot you chose** (a file in `backend/data/fixtures/screenshots/`) and Claude transcribes what is visible for your confirmation. Claude does not drive your session or the platform sites. |
| Local fixtures for products you select | Yes | `backend/data/fixtures/*.json` (schema below), max 50 items, hand-picked. |
| Import into the provider layer | Yes, no architecture change | Fixtures land in the same local offer cache as page imports; providers already prefer cached offers and fall back to mock per item. |
| Product matching, voice ordering, comparisons, mixed carts | Preserved | Matching uses the existing SKU matcher (or your explicit `sku`). Tests cover compare + mixed Blinkit/Zepto cart on fixture data. |
| Label data and record when observed | Yes | Every card/line shows "Observed YYYY-MM-DD"; `observed_at`, location and notes are stored. Fixtures older than 30 days stop being used (mock again). |
| Is it permitted by the platforms' terms? | **Unknown: not verified.** | Terms pages were not readable to us. The file requires `"terms_acknowledged": true`: you confirm you checked. Keep data local, non-commercial, small. |

Not done, by design: automated extraction, crawling catalogues, private APIs, bypassing CAPTCHA or protections.

Fields you do not record fall back to mock values per field (for example a delivery estimate you did not note).
Ratings and reviews are never carried over from mock onto observed offers: if you did not observe them, none are shown.

## Workflow

1. In your browser, open the product pages you want (you sign in; we never see credentials).
2. Record what is **visibly on screen**: name, pack size, price, availability, delivery estimate, and (optional)
   save the product image as a file in `backend/data/fixtures/images/`.
   - Interactive: `cd backend && .venv/bin/python -m app.storefront.fixtures add --provider blinkit`
   - Or copy `EXAMPLE.fixture.json.sample` to `blinkit-<date>.json`, fill it in, set `terms_acknowledged: true`.
   - Or put screenshots in `backend/data/fixtures/screenshots/` and ask Claude to draft the JSON; **you review
     every value** before importing.
3. Import: `.venv/bin/python -m app.storefront.fixtures import` (or `POST /api/fixtures/import`).
4. Talk to the app: "atta compare karo", "Zepto se atta chahiye", mixed carts all use your fixture numbers where
   you recorded them and mock data elsewhere. Remove with `python -m app.storefront.fixtures clear`.

## Schema

```json
{ "provider": "blinkit|zepto", "terms_acknowledged": true, "observed_at": "ISO date-time",
  "location_note": "what the page said", "items": [
  { "name": "as displayed", "pack_size": "5 kg", "price": 231, "in_stock": true,
    "eta_text": "9 mins", "image_file": "a.png", "sku": "optional explicit catalog SKU", "note": "optional" } ] }
```

Items that don't match a catalog SKU are reported, not imported. The recorded Zepto fixture JSON and images are committed so every clone shows the same data (each file carries its
`observed_at` date and is labelled as observed data in the UI). Raw screenshots stay git-ignored. The images are
third-party content recorded from a supervised browser session.
