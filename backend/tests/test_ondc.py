import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from app.providers import ondc  # noqa: E402

SAMPLE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "ondc", "on_search.sample.json")


def test_parse_on_search_maps_items_to_skus():
    offers = ondc.parse_on_search(json.loads(Path(SAMPLE).read_text(encoding="utf-8")))
    assert offers["aashirvaad-atta-5kg"].price == 218 and offers["aashirvaad-atta-5kg"].eta_min == 40
    assert offers["aashirvaad-atta-5kg"].source == "ondc" and offers["aashirvaad-atta-5kg"].rating == 0
    assert offers["daawat-rice-5kg"].in_stock is False  # available.count == 0
    assert offers["madhur-sugar-1kg"].eta_text == "Sharma General Store"


def test_unmatched_items_are_skipped_not_guessed():
    doc = {
        "message": {
            "catalog": {
                "bpp/providers": [
                    {
                        "descriptor": {"name": "X"},
                        "items": [
                            {
                                "descriptor": {"name": "Mystery Flour 2 kg"},
                                "price": {"value": "10"},
                                "quantity": {"available": {"count": "5"}},
                            }
                        ],
                    }
                ]
            }
        }
    }
    assert ondc.parse_on_search(doc) == {}


def test_provider_and_search_request():
    p = ondc.ONDCProvider(SAMPLE)
    assert p.status()["ondcOffers"] >= 4 and p.offer("nope") is None
    assert ondc.build_search_request("atta")["context"]["action"] == "search"
    assert ondc.ONDCProvider("/nonexistent").offer("aashirvaad-atta-5kg") is None
