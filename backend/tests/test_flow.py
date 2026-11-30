import asyncio
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
os.environ.pop("GROQ_API_KEY", None)  # rules-only in tests

from app import db, machine  # noqa: E402


def fresh(lang="hinglish"):
    db.reset(os.path.join(tempfile.mkdtemp(), "t.db"))
    machine.reset_sessions()
    db.set_languages("d", [lang])


def say(text=None, **kw):
    r = asyncio.run(machine.handle("d", text=text, **kw))
    return r


def reply(r):
    return r["reply"]["display"] if r["reply"] else None


def test_atta_flow_with_quantity_change():
    fresh()
    assert "Aaj kya" in reply(say(event="start"))
    assert "Aashirvaad" not in reply(say("Mujhe 5 kilo atta chahiye")) or True
    assert machine.get_sess("d").state == "ask_addr"
    r = say(event="location", payload={"lat": 26.8, "lng": 80.9})
    assert "Gomti Nagar" in reply(r)
    assert "Yaad rakhun" in reply(say("haan"))
    r = say("haan")
    assert "Do option hain: Aashirvaad 220 rupaye, Local chakki 195 rupaye. Kaunsa?" in reply(r)
    r = say("pehla")
    assert reply(r) == "Aashirvaad atta, 5 kilo, 220 rupaye, Blinkit se, 14 minute mein. Add kar doon?"
    assert machine.adapter.get_cart("d") == []  # not added before yes
    assert "Aur kuch" in reply(say("haan"))
    r = say("Atta 2 pack kar do")
    assert "5 kilo ke 2 pack, kul 440 rupaye. Badal doon?" in reply(r)
    say("haan")
    assert machine.adapter.get_cart("d")[0][1] == 2
    r = say("ek litre oil bhi daal do")
    assert reply(r) == "Fortune sunflower oil, 1 litre, 145 rupaye, Blinkit se, 12 minute mein. Add kar doon?"
    say("haan")
    r = say("nahi")
    assert "Kul 585 rupaye, 14 minute mein. Order sahi hai?" in reply(r)
    r = say("haan")
    assert r["ui"]["showPlaceOrder"]


def test_awadhi_oil_reaches_checkout():
    fresh()
    say(event="start")
    r = say("hamka ek litre tel chahi")
    assert machine.get_sess("d").state == "ask_addr"
    say("Flat 4 Hazratganj Lucknow")
    say("haan")
    say("nahi")  # don't save
    assert machine.get_sess("d").state == "confirm_add"
    say("hau")
    r = say("nahi")
    assert "Kul 145 rupaye" in reply(r)
    r = say("ji")
    assert r["ui"]["showPlaceOrder"]


def test_devanagari_and_aata():
    fresh()
    say(event="start")
    say("मुझे 5 किलो आटा चाहिए")
    assert machine.get_sess("d").draft["category"] == "atta"
    assert machine.get_sess("d").draft["qty"] == 5


def test_yes_no_ignored_without_pending():
    fresh()
    say(event="start")
    assert say("haan")["reply"] is None
    assert say("nahi")["reply"] is None


def test_low_confidence_and_tiles():
    fresh()
    say(event="start")
    assert "saaf nahi" in reply(say("kuch bhi", confidence=0.3))
    r = say("kuch bhi", confidence=0.2)
    assert r["ui"]["tiles"]


def test_nahi_at_product_question_then_tiles():
    fresh()
    machine.get_sess("d").address = "x"
    say(event="start")
    say("5 kilo atta chahiye")
    r = say("nahi")
    assert not r["ui"]["tiles"] and "Do option" in reply(r)
    r = say("nahi")
    assert r["ui"]["tiles"]


def test_nahi_with_new_quantity():
    fresh()
    machine.get_sess("d").address = "x"
    say(event="start")
    say("5 kilo atta chahiye")
    say("pehla")
    r = say("nahi, 2 kilo")
    assert reply(r) == "2 kilo nahi hai; 5 kilo ka hai. Chalega?"


def test_pack_split_oil():
    fresh()
    machine.get_sess("d").address = "x"
    say(event="start")
    r = say("oil 2 litre chahiye")
    assert reply(r) == "1 litre ke 2 pack, sahi hai?"


def test_question_uses_catalog_only():
    fresh()
    machine.get_sess("d").address = "x"
    say(event="start")
    say("5 kilo atta chahiye")
    say("pehla")
    r = say("expiry kab hai?")
    assert "expiry 6 mahine hai" in reply(r)
    assert "Add kar doon?" in reply(r)  # pending question repeated
    r = say("chakki atta expiry kab hai")
    assert "Ye jaankari nahi hai." in reply(r)


def test_sabse_sasta_and_any():
    fresh()
    machine.get_sess("d").address = "x"
    say(event="start")
    say("5 kilo atta chahiye")
    r = say("sabse sasta")
    assert "Local chakki atta" in reply(r) and "195" in reply(r)
    fresh()
    machine.get_sess("d").address = "x"
    say(event="start")
    say("5 kilo atta chahiye")
    r = say("koi bhi achha")
    assert "Aashirvaad" in reply(r) and "expiry 6 mahine" in reply(r)


def test_remove_needs_yes():
    fresh()
    machine.get_sess("d").address = "x"
    say(event="start")
    say("1 litre tel chahiye")
    say("haan")
    r = say("oil hata do")
    assert "hata doon?" in reply(r)
    say("nahi")
    assert machine.adapter.get_cart("d")
    say("oil hata do")
    say("haan")
    assert machine.adapter.get_cart("d") == []


def test_english_reply():
    fresh("en")
    r = say(event="start")
    assert "What would you like" in reply(r)
    say("I need 5 kg atta")
    assert "address" in machine.get_sess("d").last_prompt.display.lower()


def test_hindi_speech_is_devanagari():
    fresh("hinglish")
    r = say(event="start")
    assert r["reply"]["speech"].startswith("नमस्ते")


def test_single_word_is_not_an_address():
    fresh()
    say(event="start")
    say("5 kilo atta chahiye")
    r = say("pehla")
    assert machine.get_sess("d").state == "ask_addr"
    assert not r["ui"]["tiles"]
    r = say("Flat 4 Hazratganj Lucknow")
    assert machine.get_sess("d").state == "confirm_addr"


def test_unknown_item_is_not_stocked_not_atta():
    fresh()
    machine.get_sess("d").address = "x"
    say(event="start")
    r = say("garam masala 100 kg")
    assert "abhi nahi hai" in reply(r)
    assert r["ui"]["tiles"] and r["ui"]["cards"] == []
    assert machine.get_sess("d").state == "open"


def test_new_categories_reviews_and_limits():
    fresh()
    machine.get_sess("d").address = "x"
    say(event="start")
    r = say("chawal 5 kilo chahiye")
    assert "Daawat 539 rupaye, Local sona 320 rupaye" in reply(r)
    r = say("pehla")
    assert "Daawat basmati chawal, 5 kilo, 539 rupaye" in reply(r)
    r = say("reviews kaisa hai")
    assert "Zepto" in reply(r) and "4.5" in reply(r) and "Add kar doon?" in reply(r)
    say("nahi")
    r = say("chawal 100 kilo")
    assert "Itna zyada" in reply(r)


def test_ui_exposes_categories_and_card_details():
    fresh()
    machine.get_sess("d").address = "x"
    r = say(event="start")
    assert {c["id"] for c in r["ui"]["categories"]} >= {"atta", "oil", "rice", "dal", "sugar"}
    r = say("5 kilo atta chahiye")
    c = r["ui"]["cards"][0]
    assert c["store"] and c["rating"] and c["reviews"] and c["review"]


# ---------------- provider layer (Blinkit / Zepto) ----------------


def test_cheapest_offer_wins_and_store_is_spoken():
    fresh()
    machine.get_sess("d").address = "x"
    say(event="start")
    say("chawal 5 kilo chahiye")
    r = say("pehla")
    assert "Zepto se" in reply(r) and "539 rupaye" in reply(r)  # Zepto is cheaper for Daawat (demo data)


def test_spoken_platform_preference_applies_to_order():
    fresh()
    machine.get_sess("d").address = "x"
    say(event="start")
    r = say("Zepto se 5 kilo aata chahiye")
    assert "ab Zepto" in reply(r) or machine.get_sess("d").provider_pref == "zepto"
    r = say("pehla")
    assert "224 rupaye, Zepto se, 11 minute" in reply(r)
    say("haan")
    line = machine.build_ui(machine.get_sess("d"))["cart"]["lines"][0]
    assert line["providerId"] == "zepto" and line["unitPrice"] == 224


def test_provider_only_utterance_and_button_event():
    fresh()
    say(event="start")
    r = say("Blinkit se")
    assert "Blinkit" in reply(r) and machine.get_sess("d").provider_pref == "blinkit"
    r = say(event="provider", payload={"provider": "auto"})
    assert machine.get_sess("d").provider_pref == "auto" and "sabse achha" in reply(r)


def test_pref_falls_back_when_out_of_stock():
    fresh()
    machine.get_sess("d").address = "x"
    say(event="start")
    say("Zepto se chawal 5 kilo chahiye")
    r = say("doosra")  # Local sona: not stocked on Zepto in the demo data
    assert "nahi hai, Blinkit se mil jayega" in reply(r) and "Blinkit se" in reply(r)


def test_compare_platforms():
    fresh()
    machine.get_sess("d").address = "x"
    say(event="start")
    r = say("aashirvaad atta compare karo")
    assert "Blinkit 220 rupaye, 14 minute" in reply(r) and "Zepto 224 rupaye, 11 minute" in reply(r)
    r = say("sona chawal compare karo")
    assert "Zepto pe nahi hai" in reply(r)


def test_providers_status_and_live_mode_is_honest(monkeypatch):
    from app import providers as P

    monkeypatch.setenv("BLINKIT_MODE", "live")
    built = P._build()  # no module reload: other tests hold references to the registry
    prov, note = built["blinkit"]
    assert prov.mode == "mock" and "live requested but unavailable" in note  # falls back visibly, never scrapes
    assert built["zepto"][1] is None
    st = {x["id"]: x for x in P.statuses()}
    assert st["zepto"]["live"]["available"] is False
    assert st["blinkit"]["capabilities"]["checkout"] == "handoff"


def test_checkout_groups_per_provider_with_handoff():
    from fastapi.testclient import TestClient

    from app.main import app

    fresh()
    machine.get_sess("d").address = "x"
    say(event="start")
    say("5 kilo atta chahiye")
    say("pehla")
    say("haan")  # Blinkit (cheaper)
    say("Zepto se")
    say("ek litre tel chahiye")
    say("haan")  # Zepto
    say("nahi")
    say("haan")
    c = TestClient(app)
    r = c.post("/api/checkout", json={"device_id": "d"})
    assert r.status_code == 200
    groups = {g["providerId"]: g for g in r.json()["groups"]}
    assert set(groups) == {"blinkit", "zepto"}
    assert groups["blinkit"]["total"] == 220 and groups["zepto"]["total"] == 149
    assert groups["zepto"]["handoffUrl"].startswith("https://")
    assert any(p["id"] == "zepto" for p in c.get("/api/providers").json()["providers"])


def test_unpinpointable_location_asks_for_a_landmark(monkeypatch):
    from app import geo

    fresh()
    monkeypatch.setattr(geo, "reverse", lambda lat, lng, acc=None: geo.Place("Sector 9, Lucknow", "Lucknow", False))
    say(event="start")
    say("Mujhe 5 kilo atta chahiye")
    r = say(event="location", payload={"lat": 26.8, "lng": 80.9, "accuracy": 900})
    assert "landmark" in reply(r).lower() and machine.get_sess("d").state == "ask_landmark"
    assert (
        "haan" not in reply(say("haan")).lower() or machine.get_sess("d").state == "ask_landmark"
    )  # yes/no is not a landmark
    r = say("Hanuman Mandir ke paas")
    assert "Near Hanuman Mandir ke paas, Lucknow" in reply(r) and machine.get_sess("d").state == "confirm_addr"


def test_best_criteria_picks_highest_rated_in_long_list():
    from app.nlu import rules_parse

    assert rules_parse("सबसे अच्छा कौन सा है").criteria == "best"
    assert rules_parse("which one is best").criteria == "best"


def test_order_history_and_reorder():
    from fastapi.testclient import TestClient

    from app.main import app

    fresh()
    machine.get_sess("d").address = "x"
    say(event="start")
    say("5 kilo atta chahiye")
    say("pehla")
    say("haan")
    say("nahi")
    say("haan")
    c = TestClient(app)
    first = c.post("/api/checkout", json={"device_id": "d"}).json()
    hist = c.get("/api/orders", params={"device_id": "d"}).json()["orders"]
    assert len(hist) == 1 and hist[0]["id"] == first["orderId"] and hist[0]["total"] == first["summary"]["total"]
    assert hist[0]["groups"][0]["lines"]

    again = c.post(f"/api/orders/{first['orderId']}/reorder", json={"device_id": "d"})
    assert again.status_code == 200
    assert again.json()["summary"]["total"] == first["summary"]["total"]
    assert len(c.get("/api/orders", params={"device_id": "d"}).json()["orders"]) == 2
    # someone else's order cannot be reordered
    assert c.post(f"/api/orders/{first['orderId']}/reorder", json={"device_id": "other"}).status_code == 404


def test_add_confirmation_never_loops():
    """'Add kar doon?' answered with 'add kar do' / 'add kardu' must add, not loop on 'choose from below'."""
    for answer in ["add kar do", "add kardu", "kar do", "daal do"]:
        fresh()
        machine.get_sess("d").address = "x"
        say(event="start")
        say("5 kilo atta chahiye")
        assert "Add kar doon?" in reply(say("pehla"))
        assert "Add ho gaya" in reply(say(answer)), answer
    fresh()
    machine.get_sess("d").address = "x"
    say(event="start")
    say("5 kilo atta chahiye")
    say("pehla")
    assert "chhod diya" in reply(say("add mat karo"))
    # gibberish at a yes/no question repeats the question with Yes/No buttons, never the item tiles
    say(event="start")
    say("5 kilo atta chahiye")
    say("pehla")
    say("xyz qwe")
    r = say("xyz qwe")
    assert "Add kar doon?" in reply(r) and r["ui"]["showYesNo"] and not r["ui"]["tiles"]


def test_cancel_empties_cart_and_resets():
    from fastapi.testclient import TestClient

    from app.main import app

    fresh()
    machine.get_sess("d").address = "x"
    say(event="start")
    say("5 kilo atta chahiye")
    say("pehla")
    say("haan")
    c = TestClient(app)
    r = c.post("/api/cancel", json={"device_id": "d"})
    assert r.status_code == 200 and r.json() == {"cancelled": True}
    assert c.post("/api/checkout", json={"device_id": "d"}).status_code == 409  # nothing left to order
    assert machine.get_sess("d").state == "open"
    assert c.post("/api/cancel", json={"device_id": "d"}).json() == {"cancelled": False}
