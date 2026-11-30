import contextlib
import os
from typing import Optional

from dotenv import load_dotenv

_here = os.path.dirname(os.path.dirname(__file__))
load_dotenv(os.path.join(_here, ".env"))
load_dotenv(os.path.join(os.path.dirname(_here), ".env"))

from fastapi import FastAPI, Header, HTTPException  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.responses import FileResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from pydantic import BaseModel  # noqa: E402

from . import auth, db, machine, orders, providers  # noqa: E402
from .adapter import adapter  # noqa: E402
from .storefront import cache as sf_cache  # noqa: E402
from .storefront import fixtures as sf_fixtures
from .storefront import importer as sf_importer
from .storefront import reader as sf_reader
from .storefront.findings import FINDINGS  # noqa: E402
from .templates import forms_for  # noqa: E402

app = FastAPI(title="KahoKart")
# Extra browser origins allowed to call the API (comma separated), e.g. the deployed frontend URL.
CORS_ORIGINS = [o.strip().rstrip("/") for o in os.environ.get("CORS_ORIGINS", "").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1|\[::1\])(:\d+)?",
    allow_methods=["*"],
    allow_headers=["*"],
)


class TurnIn(BaseModel):
    device_id: str
    text: Optional[str] = None
    confidence: Optional[float] = None
    event: Optional[str] = None  # start | location | location_denied | tile | silence1 | silence2
    lat: Optional[float] = None
    lng: Optional[float] = None
    category: Optional[str] = None
    accuracy: Optional[float] = None  # GPS accuracy in metres (with event "location")
    product_id: Optional[str] = None  # with event "pick": a tapped option card
    provider: Optional[str] = None  # auto | blinkit | zepto (with event "provider")


class LangIn(BaseModel):
    device_id: str
    languages: list[str]  # codes: hi | en | hinglish, first = reply language


class DeviceIn(BaseModel):
    device_id: str


@app.get("/api/health")
def health():
    return {"ok": True, "llm": bool(os.environ.get("GROQ_API_KEY"))}


class SignupIn(BaseModel):
    name: str
    phone: str
    password: str


class LoginIn(BaseModel):
    phone: str
    password: str


class GoogleIn(BaseModel):
    credential: str


def _bearer(authorization: Optional[str]) -> Optional[str]:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return None


def _auth_call(fn, *args):
    try:
        return fn(*args)
    except auth.AuthError as e:
        raise HTTPException(e.status, e.message) from None


@app.post("/api/auth/signup")
def auth_signup(body: SignupIn):
    return _auth_call(auth.signup, body.name, body.phone, body.password)


@app.post("/api/auth/login")
def auth_login(body: LoginIn):
    return _auth_call(auth.login, body.phone, body.password)


@app.get("/api/auth/config")
def auth_config():
    return {"googleClientId": auth.google_client_id()}


@app.post("/api/auth/google")
def auth_google(body: GoogleIn):
    return _auth_call(auth.google_login, body.credential)


@app.get("/api/auth/me")
def auth_me(authorization: Optional[str] = Header(None)):
    user = auth.user_for(_bearer(authorization))
    if not user:
        raise HTTPException(401, "not logged in")
    return {"user": user}


@app.post("/api/auth/logout")
def auth_logout(authorization: Optional[str] = Header(None)):
    auth.logout(_bearer(authorization))
    return {"ok": True}


@app.get("/api/providers")
def provider_status():
    """Integration status per platform: mode (mock/live), capabilities, and what a live integration would need."""
    return {"providers": providers.statuses()}


sf_fixtures.IMAGES.mkdir(parents=True, exist_ok=True)
app.mount("/api/fixtures/images", StaticFiles(directory=str(sf_fixtures.IMAGES)), name="fixture-images")


def _prewarm_voice_names():
    """Background: transliterate product names/brands so the voice can say them (needs GROQ_API_KEY; cached on disk)."""
    try:
        from . import tts
        from .catalog import PRODUCTS

        names = {p.name.en for p in PRODUCTS} | {p.short.en for p in PRODUCTS}
        tts.prewarm(sorted(names))
    except Exception:
        pass


# recorded fixtures are re-loaded at startup so their products exist in the catalog again
with contextlib.suppress(Exception):
    sf_fixtures.import_all()


import threading as _th  # noqa: E402

_th.Thread(target=_prewarm_voice_names, daemon=True).start()


@app.post("/api/fixtures/import")
def fixtures_import():
    """Load hand-recorded, person-observed fixtures from data/fixtures/*.json (validated, labelled, local)."""
    return sf_fixtures.import_all()


@app.get("/api/storefront/status")
def storefront_status():
    """What was observable on each storefront, what is cached locally, and any host we stopped on."""
    blocks = (
        [dict(r) for r in db.get().execute("SELECT host, until_ts, reason FROM storefront_block").fetchall()]
        if db.get().execute("SELECT name FROM sqlite_master WHERE name='storefront_block'").fetchone()
        else []
    )
    return {"findings": FINDINGS, "cache": sf_cache.summary(), "blocked": blocks}


@app.post("/api/storefront/import")
def storefront_import(provider: Optional[str] = None):
    """Parse storefront HTML pages you saved from your own browser (no requests to the platforms)."""
    return sf_importer.import_snapshots(provider)


@app.post("/api/storefront/refresh")
async def storefront_refresh():
    """Optional permitted live read (off unless STOREFRONT_LIVE=1). Stops at the first block; mock fallback stays."""
    return await sf_reader.refresh_live()


@app.delete("/api/storefront/cache")
def storefront_clear(provider: Optional[str] = None):
    sf_cache.clear(provider)
    return {"ok": True}


@app.get("/api/session")
def session(device_id: str):
    row = db.get_session_row(device_id)
    s = machine.get_sess(device_id)
    langs = [x for x in (row["languages"] or "").split(",") if x]
    return {"languages": langs, "savedAddress": row["saved_address"], "ui": machine.build_ui(s)}


@app.post("/api/language")
def language(body: LangIn):
    valid = [lang for lang in body.languages if lang in ("hi", "en", "hinglish")]
    if not valid:
        raise HTTPException(400, "no valid language")
    db.set_languages(body.device_id, valid)
    return {"ok": True}


class TtsIn(BaseModel):
    text: str
    lang: str = "hinglish"


@app.post("/api/tts")
def tts_endpoint(body: TtsIn):
    """Speech for a reply. Hindi/Hinglish: local Piper voice. 503 means: use the browser voice instead."""
    from . import tts

    if body.lang == "en":
        raise HTTPException(503, "english uses the browser voice")
    path = tts.synthesize(body.text)
    if not path:
        raise HTTPException(503, "local tts unavailable")
    return FileResponse(path, media_type="audio/wav")


@app.get("/api/tts/status")
def tts_status():
    from . import tts

    return {"piper": tts.available(), "voice": tts.VOICE.name}


@app.post("/api/turn")
async def turn(body: TurnIn):
    payload = {
        "lat": body.lat,
        "lng": body.lng,
        "category": body.category,
        "provider": body.provider,
        "product_id": body.product_id,
        "accuracy": body.accuracy,
    }
    return await machine.handle(
        body.device_id, text=body.text, confidence=body.confidence, event=body.event, payload=payload
    )


@app.post("/api/cancel")
def cancel_order(body: DeviceIn):
    """Abandon the order in progress (leaving for the home page): empty the cart and reset the conversation."""
    had_items = bool(adapter.get_cart(body.device_id))
    adapter.clear_cart(body.device_id)
    s = machine.get_sess(body.device_id)
    s.state, s.draft, s.options, s.misses, s.nahi_count, s.show_tiles = "open", {}, [], 0, 0, False
    return {"cancelled": had_items}


@app.post("/api/checkout")
def checkout(body: DeviceIn):
    """Nothing is paid, no UPI PIN or payment details are ever requested or stored."""
    s = machine.get_sess(body.device_id)
    cart = adapter.get_cart(body.device_id)
    if not cart:
        raise HTTPException(409, "cart is empty")
    disp, speech = forms_for(s.lang)
    summary = machine.build_ui(s)["cart"]
    # one order per platform; payment is ALWAYS finished on that platform's own app/site (handoff)
    groups = []
    for pid, prov in providers.PROVIDERS.items():
        lines = [ln for ln in summary["lines"] if ln["providerId"] == pid]
        if lines:
            groups.append(
                {
                    "providerId": pid,
                    "provider": prov.label,
                    "mode": prov.mode,
                    "lines": lines,
                    "total": sum(ln["lineTotal"] for ln in lines),
                    "etaMin": max(ln["etaMin"] for ln in lines),
                    "handoffUrl": prov.handoff_url,
                }
            )
    items = [{"product_id": p.id, "packs": n, "provider": p.store_id} for p, n in cart]
    order_id = orders.save(body.device_id, items, groups, summary["total"])
    adapter.clear_cart(body.device_id)
    s.state, s.draft, s.ordered = "done", {}, True
    return {
        "orderId": order_id,
        "summary": summary,
        "groups": groups,
        "address": s.address,
        "reply": None,  # the checkout screen speaks for itself: no spoken or shown confirmation line
        "ui": machine.build_ui(s),
    }


@app.get("/api/orders")
def order_history(device_id: str):
    return {"orders": orders.history(device_id)}


@app.post("/api/orders/{order_id}/reorder")
def reorder(order_id: int, body: DeviceIn):
    """Put a past order's items back in the cart and place it again, like pressing Place Order."""
    items = orders.items_of(body.device_id, order_id)
    if items is None:
        raise HTTPException(404, "order not found")
    adapter.clear_cart(body.device_id)
    for it in items:
        try:
            adapter.add_to_cart(body.device_id, it["product_id"], it["packs"], it.get("provider"))
        except Exception:  # noqa: BLE001 - a product that is no longer sold is skipped
            continue
    if not adapter.get_cart(body.device_id):
        raise HTTPException(409, "none of these items are available any more")
    return checkout(body)
