"""Storefront reading: extraction, matching, cache, policy, fallback. Fixtures are SYNTHETIC pages written for
these tests (schema.org JSON-LD in the same shape public product pages use). They are not scraped data."""

import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
os.environ.pop("GROQ_API_KEY", None)

from app import db, machine, providers  # noqa: E402
from app.storefront import cache, importer  # noqa: E402
from app.storefront.extract import extract  # noqa: E402
from app.storefront.match import match_item  # noqa: E402
from app.storefront.policy import Policy, RobotsDisallowed, StorefrontBlocked  # noqa: E402

PAGE = """<html><head><title>Atta | Store</title>
<script type="application/ld+json">%s</script></head>
<body><div>Delivery in 9 mins</div></body></html>"""

LD = {
    "@context": "https://schema.org",
    "@graph": [
        {
            "@type": "Product",
            "name": "Aashirvaad Shudh Chakki Atta 5 kg",
            "image": ["https://img.example/a.png"],
            "offers": {"@type": "Offer", "price": "231", "availability": "https://schema.org/InStock"},
        },
        {
            "@type": "Product",
            "name": "Fortune Sunflower Oil 1 L",
            "image": "https://img.example/o.png",
            "offers": {"@type": "Offer", "price": 152.0, "availability": "https://schema.org/OutOfStock"},
        },
        {"@type": "Product", "name": "Garam Masala 100 g", "offers": {"price": "60"}},
        {"@type": "Product", "name": "Aashirvaad Atta 10 kg", "offers": {"price": "430"}},
    ],
}


def fresh():
    db.reset(os.path.join(tempfile.mkdtemp(), "t.db"))
    machine.reset_sessions()
    db.set_languages("d", ["hinglish"])


def test_extract_jsonld_price_image_availability_and_eta():
    items = {i.name: i for i in extract(PAGE % json.dumps(LD))}
    a = items["Aashirvaad Shudh Chakki Atta 5 kg"]
    assert (a.price, a.image, a.in_stock, a.eta_min, a.eta_text) == (
        231,
        "https://img.example/a.png",
        True,
        9,
        "9 mins",
    )
    assert items["Fortune Sunflower Oil 1 L"].in_stock is False and items["Fortune Sunflower Oil 1 L"].price == 152


def test_matcher_needs_brand_and_pack_and_never_guesses():
    assert match_item("Aashirvaad Shudh Chakki Atta 5 kg").id == "aashirvaad-atta-5kg"
    assert match_item("Fortune Sunflower Oil 1 L").id == "fortune-sunflower-oil-1l"
    assert match_item("Aashirvaad Atta 10 kg") is None  # different pack size = different SKU
    assert match_item("Garam Masala 100 g") is None  # not in our catalog
    assert match_item("Unknown Brand Atta 5 kg") is None  # brand must match


def test_import_cache_and_voice_flow_uses_storefront_data_with_mock_fallback(tmp_path: Path):
    fresh()
    d = tmp_path / "zepto"
    d.mkdir()
    (d / "atta.html").write_text(PAGE % json.dumps(LD), encoding="utf-8")
    summary = importer.import_snapshots(root=tmp_path)
    z = summary["providers"]["zepto"]
    assert z["files"] == 1 and z["matched"] == 2 and "Garam Masala 100 g" in z["unmatched"]
    machine.get_sess("d").address = "x"
    asyncio.run(machine.handle("d", event="start"))
    r = asyncio.run(machine.handle("d", text="5 kilo atta chahiye"))
    # Zepto storefront price 231 (> Blinkit mock 220) so best offer stays Blinkit; the card list shows real/ mock tag
    o = providers.offers_for("aashirvaad-atta-5kg")
    assert o["zepto"].price == 231 and o["zepto"].source == "storefront" and o["zepto"].eta_min == 9
    assert o["blinkit"].source == "mock"  # nothing imported for Blinkit: mock fallback
    # oil is OutOfStock on the storefront page: Zepto offer disappears, Blinkit mock remains
    assert "zepto" not in providers.offers_for("fortune-sunflower-oil-1l")
    assert providers.resolve("aashirvaad-atta-5kg", provider="zepto").source == "storefront"
    ui = r["ui"]
    assert ui["cards"], "cards still shown"
    st = {p["id"]: p for p in providers.statuses()}
    assert st["zepto"]["dataSource"] == "storefront+mock" and st["blinkit"]["dataSource"] == "mock"


def test_broken_cache_never_breaks_ordering(monkeypatch):
    fresh()
    monkeypatch.setattr(cache, "get_offer", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
    assert providers.offers_for("aashirvaad-atta-5kg")["blinkit"].price == 220


def test_policy_blocks_are_detected_remembered_and_never_retried():
    fresh()
    pol = Policy(min_interval=0)
    url = "https://shop.example/p"
    for status, html in (
        (403, "<html>denied</html>"),
        (429, ""),
        (202, ""),
        (200, "<html>Please verify you are human (captcha)</html>"),
    ):
        db.get().execute("DELETE FROM storefront_block")
        with pytest.raises(StorefrontBlocked):
            pol.inspect(url, status, html)
        with pytest.raises(StorefrontBlocked):  # remembered for 24h: no second attempt
            pol.assert_not_blocked(url)
    pol.inspect("https://ok.example/", 200, "<html>" + "x" * 500 + "</html>")  # normal page passes


def test_robots_rules_are_obeyed_and_refusals_mean_stop(monkeypatch):
    fresh()
    import urllib.robotparser as rp

    pol = Policy(min_interval=0)
    parser = rp.RobotFileParser()
    parser.parse(["User-agent: *", "Allow: /", "Disallow: /search", "Disallow: /cart/"])
    pol._robots["shop.example"] = (__import__("time").time(), parser, "robots.txt read")
    pol.assert_allowed("https://shop.example/pn/atta")
    with pytest.raises(RobotsDisallowed):
        pol.assert_allowed("https://shop.example/search?q=atta")
    pol._robots["denied.example"] = (
        __import__("time").time(),
        None,
        "robots.txt returned HTTP 403: treated as access refused",
    )
    with pytest.raises(RobotsDisallowed):
        pol.assert_allowed("https://denied.example/")  # 403 on robots.txt = do not fetch


def test_live_reader_is_off_by_default():
    from app.storefront import reader

    monkey = os.environ.pop("STOREFRONT_LIVE", None)
    try:
        assert "off" in asyncio.run(reader.refresh_live())["skipped"]
    finally:
        if monkey:
            os.environ["STOREFRONT_LIVE"] = monkey


def test_storefront_endpoints():
    from fastapi.testclient import TestClient

    from app.main import app

    fresh()
    c = TestClient(app)
    s = c.get("/api/storefront/status").json()
    assert s["findings"]["blinkit"]["accessible"] == [] and "robots.txt" in s["findings"]["zepto"]["accessible"]
    assert c.post("/api/storefront/import").json()["providers"]["zepto"]["files"] >= 0
    assert "skipped" in c.post("/api/storefront/refresh").json()
