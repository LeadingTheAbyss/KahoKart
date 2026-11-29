# Quick-commerce integration layer (Blinkit, Zepto)

BoloMangao is a voice-first agent. Quick-commerce platforms are one *module* in it: a provider layer under the
`CommerceAdapter` tools. The voice flow, state machine and UI never talk to a platform directly.

## What exists today

```
voice flow (machine.py)  ->  CommerceAdapter (adapter.py)  ->  providers/  ->  Blinkit | Zepto
                                                              base.py   Offer + Provider contract
                                                              mock.py   realistic demo offers (default)
                                                              live.py   live slots: fail loudly, never scrape
                                                              __init__  registry, preference, offer resolution
```

- A catalog SKU (e.g. Aashirvaad atta 5 kg) gets one `Offer` per provider: price, ETA, stock, rating, review.
- `resolve()` applies the best offer (cheapest, then fastest) or the user's spoken preference
  ("Zepto se", "Blinkit se", "dono"). If the chosen platform is out of stock, it falls back and says so.
- Voice: "Zepto se atta chahiye", "atta compare karo" (prices and ETAs side by side), "reviews kaisa hai?".
- Carts remember the provider per line. Checkout creates **one order group per platform** and a **handoff**
  link to that platform's own app/site. Nothing in this code can pay.
- `GET /api/providers` reports each platform's mode, capabilities and why live is unavailable.
- `BLINKIT_MODE=live` / `ZEPTO_MODE=live` are honoured as a *request*: the layer probes, finds no sanctioned
  API, and falls back to mock with a visible note. It never tries private endpoints.

## Findings: legitimate ways to reach each platform

| Platform | Public developer API | Sanctioned route |
|---|---|---|
| Blinkit | None found. Vendor/partner integration is invite-only: Blinkit whitelists seller IDs and does the technical enablement. | Become an approved vendor/partner and ask Blinkit's partner team for API docs; or sell/buy via ONDC. |
| Zepto (India) | None found; no developer portal or API docs. Partner surfaces are merchant onboarding and delivery/franchise programs. | Partnership request; or ONDC. |
| ONDC (Beckn protocol) | Open spec. Async messages: `search/on_search`, `select/on_select`, `init/on_init`, `confirm/on_confirm`. Staging/pre-prod reference apps; Beckn has a local sandbox (needs Docker). | Build a buyer-app adapter against the ONDC staging network. Legitimate for a real catalog. |
| Official app/site | n/a | Handoff link (implemented): the user finishes ordering and pays there. |

Not supported, deliberately: intercepting the platforms' private web/app endpoints, bypassing Cloudflare/WAF,
or automating orders on a user's account. It violates their terms, breaks without notice, and can get accounts
or IPs banned. (Findings above come from web searches on 2026-11-29; re-verify before relying on them.)

## Adding a live provider (when access exists)

1. Implement `Provider` (see `providers/base.py`): `offer(product_id) -> Offer | None`, `capabilities()`, `status()`.
   For ONDC, `offer()` would run `search` + `select` and map the callback to an `Offer`.
2. Register it in `providers/__init__.py::_build` for its mode flag.
3. Keep checkout as a handoff (or the platform's own hosted payment page). Never collect or store payment data.
4. Add the key/URL names to `.env.example`. The app must still start and show "key not set" without them.

## ONDC (added)

`backend/app/providers/ondc.py` is a third provider, shown as "ONDC" (say "ONDC se"). It parses the Beckn/ONDC
retail `on_search` catalog format (price, stock, time-to-ship; no ratings, which ONDC serves via a separate
/rating call). The data is `backend/data/ondc/on_search.sample.json`: a **synthetic** sample, not fetched from the
network. Point `ONDC_CATALOG` at a payload recorded from ONDC staging to use real network data.

A live buyer app needs ONDC registry onboarding, ed25519 signing keys and a public HTTPS callback for
`on_search`, so it cannot run in a local-only prototype. `build_search_request` shows the /search body it would send.
Checkout stays a handoff; nothing in the provider can pay.
