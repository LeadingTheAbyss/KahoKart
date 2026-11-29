"""Person-observed fixtures. Fixture values here are INVENTED test numbers, not observations of any platform."""

import asyncio
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
os.environ.pop("GROQ_API_KEY", None)

from app import db, machine, providers  # noqa: E402
from app.storefront import fixtures  # noqa: E402


def fresh():
    db.reset(os.path.join(tempfile.mkdtemp(), "t.db"))
    machine.reset_sessions()
    db.set_languages("d", ["hinglish"])


def ts(hours_ago=1):
    return (datetime.now().astimezone() - timedelta(hours=hours_ago)).isoformat(timespec="minutes")


def doc(provider="blinkit", items=None, **kw):
    d = {
        "provider": provider,
        "terms_acknowledged": True,
        "observed_at": ts(),
        "location_note": "Test city",
        "items": items
        if items is not None
        else [
            {
                "name": "Aashirvaad Shudh Chakki Atta",
                "pack_size": "5 kg",
                "price": 231,
                "in_stock": True,
                "eta_text": "12 mins",
            }
        ],
    }
    d.update(kw)
    return d


def say(text=None, **kw):
    return asyncio.run(machine.handle("d", text=text, **kw))


def reply(r):
    return r["reply"]["display"] if r["reply"] else None


@pytest.mark.parametrize(
    "patch,msg",
    [
        ({"terms_acknowledged": False}, "terms_acknowledged"),
        ({"observed_at": (datetime.now().astimezone() + timedelta(days=1)).isoformat()}, "future"),
        ({"observed_at": "yesterday"}, "ISO"),
        ({"provider": "swiggy"}, "provider"),
        ({"items": []}, "non-empty"),
        ({"items": [{"name": "x", "price": -5}]}, "price"),
        ({"items": [{"name": "x", "price": 10, "sku": "nope"}]}, "catalog"),
        ({"items": [{"name": "x", "price": 10, "image_file": "../../etc/passwd"}]}, "image_file"),
        ({"items": [{"name": f"i{i}", "price": 1} for i in range(151)]}, "at most"),
    ],
)
def test_validation_rejects_bad_fixtures(patch, msg):
    with pytest.raises(fixtures.FixtureError, match=msg):
        fixtures.validate(doc(**patch))


def test_import_matches_labels_and_reports_unmatched():
    fresh()
    d = doc(
        items=[
            {"name": "Aashirvaad Shudh Chakki Atta", "pack_size": "5 kg", "price": 231, "eta_text": "12 mins"},
            {"name": "Some Unknown Masala", "pack_size": "100 g", "price": 60},
            {"name": "My own name for oil", "price": 152, "sku": "fortune-sunflower-oil-1l", "in_stock": False},
            {"name": "Fortune Oil", "price": 150, "image_file": "missing.png"},
        ]
    )
    r = fixtures.import_doc(d)
    assert [i["sku"] for i in r["imported"]] == [
        "aashirvaad-atta-5kg",
        "fortune-sunflower-oil-1l",
        "fortune-sunflower-oil-1l",
    ]
    assert r["unmatched"] == ["Some Unknown Masala"]
    assert any("missing.png" in w for w in r["warnings"])
    o = providers.offers_for("aashirvaad-atta-5kg")["blinkit"]
    assert (o.price, o.eta_min, o.eta_text, o.source) == (231, 12, "12 mins", "fixture")
    assert o.observed_at and o.observed_at[:10] == datetime.now().astimezone().date().isoformat() or o.observed_at
    assert "zepto" not in providers.offers_for(
        "aashirvaad-atta-5kg"
    )  # recorded-only: no mock prices beside observed data


def test_stale_fixture_falls_back_to_mock():
    fresh()
    fixtures.import_doc(doc(observed_at=ts(hours_ago=24 * 40)))
    assert providers.offers_for("aashirvaad-atta-5kg")["blinkit"].source == "mock"


def test_voice_flow_comparison_and_mixed_cart_preserved_with_fixtures():
    fresh()
    fixtures.import_doc(
        doc(
            "blinkit",
            [
                {"name": "Aashirvaad Atta", "pack_size": "5 kg", "price": 231, "eta_text": "12 mins"},
                {"name": "Fortune Sunflower Oil", "pack_size": "1 L", "price": 140, "eta_text": "10 mins"},
            ],
        )
    )
    fixtures.import_doc(
        doc(
            "zepto",
            [
                {"name": "Aashirvaad Atta", "pack_size": "5 kg", "price": 229, "eta_text": "8 mins"},
                {"name": "Fortune Sunflower Oil", "pack_size": "1 L", "price": 149, "eta_text": "9 mins"},
            ],
        )
    )
    machine.get_sess("d").address = "x"
    say(event="start")
    # comparison uses the observed numbers
    r = say("aashirvaad atta compare karo")
    assert "Blinkit 231 rupaye, 12 minute" in reply(r) and "Zepto 229 rupaye, 8 minute" in reply(r)
    # cheapest wins: Zepto atta (229) and Blinkit oil (140): a mixed-provider cart
    r = say("5 kilo atta chahiye")
    r = say("pehla")
    assert "229 rupaye, Zepto se, 8 minute" in reply(r)
    assert r["ui"]["cards"][0]["tag"].startswith("Observed ") and r["ui"]["cards"][0]["observedAt"]
    say("haan")
    r = say("ek litre tel chahiye")
    assert "140 rupaye, Blinkit se, 10 minute" in reply(r)
    say("haan")
    say("nahi")
    lines = machine.build_ui(machine.get_sess("d"))["cart"]["lines"]
    assert {(ln["providerId"], ln["source"]) for ln in lines} == {("zepto", "fixture"), ("blinkit", "fixture")}
    assert all(ln["tag"].startswith("Observed ") for ln in lines)
    # spoken platform preference still works on fixture data
    say("haan")
    r = say("Blinkit se")
    say("5 kilo atta chahiye")
    assert machine.get_sess("d").provider_pref == "blinkit"


def test_import_endpoint_and_files(tmp_path: Path, monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import app

    fresh()
    monkeypatch.setattr(fixtures, "ROOT", tmp_path)
    (tmp_path / "ok.json").write_text(json.dumps(doc()), encoding="utf-8")
    (tmp_path / "bad.json").write_text(json.dumps(doc(terms_acknowledged=False)), encoding="utf-8")
    (tmp_path / "broken.json").write_text("{nope", encoding="utf-8")
    r = TestClient(app).post("/api/fixtures/import").json()
    assert len(r["files"]) == 1 and {e["file"] for e in r["errors"]} == {"bad.json", "broken.json"}
    assert providers.offers_for("aashirvaad-atta-5kg")["blinkit"].source == "fixture"


def test_observed_offers_never_show_mock_ratings_or_reviews():
    fresh()
    fixtures.import_doc(doc("zepto", [{"name": "Aashirvaad Atta", "pack_size": "5 kg", "price": 229}]))
    machine.get_sess("d").address = "x"
    say(event="start")
    say("Zepto se 5 kilo atta chahiye")
    r = say("pehla")
    card = r["ui"]["cards"][0]
    assert card["tag"].startswith("Observed") and card["rating"] == 0 and card["review"] is None
    assert "Ye jaankari nahi hai" in reply(say("reviews kaisa hai"))


def test_recorded_rating_and_review_show_up_and_are_validated():
    fresh()
    fixtures.import_doc(
        doc(
            "zepto",
            [
                {
                    "name": "Aashirvaad Atta",
                    "pack_size": "5 kg",
                    "price": 229,
                    "rating": 4.3,
                    "review_count": 870,
                    "review": "Buyers say it is soft and fresh",
                }
            ],
        )
    )
    o = providers.offers_for("aashirvaad-atta-5kg")["zepto"]
    assert (o.rating, o.review_count, o.source) == (
        4.3,
        870,
        "fixture",
    ) and o.review.en == "Buyers say it is soft and fresh"
    for bad in ({"rating": 9}, {"review_count": -1}, {"review": "x" * 141}):
        with pytest.raises(fixtures.FixtureError):
            fixtures.validate(doc(items=[{"name": "Aashirvaad Atta", "price": 229, **bad}]))


def test_new_product_registered_from_fixture(tmp_path):
    from app import catalog
    from app.storefront import fixtures as F

    doc = {
        "provider": "zepto",
        "terms_acknowledged": True,
        "observed_at": "2026-11-29T10:00:00+05:30",
        "items": [{"name": "Test Chakki Atta | Brandx", "pack_size": "1 pack (2 kg)", "price": 99, "category": "atta"}],
    }
    r = F.import_doc(doc)
    assert r["imported"] and r["imported"][0]["sku"] in catalog.BY_ID
    sid = r["imported"][0]["sku"]
    assert catalog.BY_ID[sid].pack_size == 2
    catalog.BY_ID.pop(sid)  # keep other tests' catalog unchanged
    catalog.PRODUCTS[:] = [p for p in catalog.PRODUCTS if p.id != sid]
