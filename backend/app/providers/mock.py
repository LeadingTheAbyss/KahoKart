"""Mock providers: realistic demo offers per platform. Labelled "Demo data" everywhere in the UI."""

import os
from typing import Optional

from ..catalog import L
from .base import Offer

_BLINKIT = {
    "aashirvaad-atta-5kg": Offer(
        "blinkit",
        220,
        14,
        4.5,
        1240,
        L("Atta bahut naram rotiyan banata hai.", "आटा बहुत नरम रोटियाँ बनाता है।", "Makes very soft rotis."),
    ),
    "local-chakki-atta-5kg": Offer(
        "blinkit",
        195,
        18,
        4.1,
        312,
        L(
            "Sasta hai, par kabhi kabhi thoda moota.",
            "सस्ता है, पर कभी कभी थोड़ा मोटा।",
            "Cheap, but sometimes a bit coarse.",
        ),
    ),
    "fortune-sunflower-oil-1l": Offer(
        "blinkit",
        145,
        12,
        4.4,
        860,
        L("Halka tel, khana chipchipa nahi hota.", "हल्का तेल, खाना चिपचिपा नहीं होता।", "Light oil, food is not greasy."),
    ),
    "daawat-rice-5kg": Offer(
        "blinkit",
        549,
        15,
        4.6,
        2100,
        L("Dane lambe aur khushboodar hain.", "दाने लंबे और खुशबूदार हैं।", "Long, fragrant grains."),
    ),
    "sona-rice-5kg": Offer(
        "blinkit",
        320,
        19,
        4.0,
        180,
        L("Roz ke khane ke liye theek hai.", "रोज़ के खाने के लिए ठीक है।", "Fine for everyday meals."),
    ),
    "sampann-dal-1kg": Offer(
        "blinkit",
        185,
        13,
        4.4,
        950,
        L(
            "Dal jaldi galti hai aur swaad achha hai.",
            "दाल जल्दी गलती है और स्वाद अच्छा है।",
            "Cooks quickly and tastes good.",
        ),
    ),
    "local-dal-1kg": Offer(
        "blinkit",
        150,
        17,
        3.9,
        95,
        L("Kimat achhi hai, safai thodi kam.", "कीमत अच्छी है, सफ़ाई थोड़ी कम।", "Good price, a little less clean."),
    ),
    "madhur-sugar-1kg": Offer(
        "blinkit", 52, 11, 4.3, 700, L("Dane saaf aur ek jaise.", "दाने साफ़ और एक जैसे।", "Clean, even grains.")
    ),
}

_ZEPTO = {
    "aashirvaad-atta-5kg": Offer(
        "zepto",
        224,
        11,
        4.4,
        980,
        L("Packing achhi hai, jaldi pahunchi.", "पैकिंग अच्छी है, जल्दी पहुँचा।", "Good packing, arrived quickly."),
    ),
    "local-chakki-atta-5kg": Offer(
        "zepto", 199, 15, 4.0, 220, L("Taaza pisa hua lagta hai.", "ताज़ा पिसा हुआ लगता है।", "Tastes freshly ground.")
    ),
    "fortune-sunflower-oil-1l": Offer(
        "zepto", 149, 9, 4.3, 640, L("Seal band tha, tel saaf hai.", "सील बंद था, तेल साफ़ है।", "Sealed, clear oil.")
    ),
    "daawat-rice-5kg": Offer(
        "zepto",
        539,
        12,
        4.5,
        1500,
        L("Basmati ki khushboo bahut achhi.", "बासमती की खुशबू बहुत अच्छी।", "Lovely basmati aroma."),
    ),
    "sona-rice-5kg": Offer("zepto", 0, 0, 0.0, 0, None, in_stock=False),  # out of stock on Zepto (demo)
    "sampann-dal-1kg": Offer(
        "zepto", 189, 10, 4.3, 700, L("Dal saaf hai, kankar nahi.", "दाल साफ़ है, कंकड़ नहीं।", "Clean dal, no grit.")
    ),
    "local-dal-1kg": Offer(
        "zepto",
        146,
        14,
        3.8,
        70,
        L("Sasti hai, kaam chal jaata hai.", "सस्ती है, काम चल जाता है।", "Cheap, does the job."),
    ),
    "madhur-sugar-1kg": Offer(
        "zepto",
        52,
        9,
        4.2,
        510,
        L("Dane ek jaise, jaldi ghul jaati hai.", "दाने एक जैसे, जल्दी घुल जाती है।", "Even grains, dissolves fast."),
    ),
}


class MockProvider:
    mode = "mock"

    def __init__(self, id: str, label: str, offers: dict, handoff_url: str):
        self.id, self.label, self._offers, self.handoff_url = id, label, offers, handoff_url

    def offer(self, product_id: str) -> Optional[Offer]:
        """Cached storefront data (from pages you imported or a permitted live read) wins; otherwise mock."""
        from ..storefront import cache  # lazy: avoids an import cycle with providers/__init__

        mock = self._offers.get(product_id)
        try:
            real = cache.get_offer(self.id, product_id, mock)
        except Exception:
            real = None  # a broken cache must never break ordering
        if real:
            return real
        try:
            if cache.has_fixtures(self.id):
                return None  # this platform's data was recorded by a person: no mock prices mixed in beside it
        except Exception:
            pass
        return mock

    def capabilities(self) -> dict:
        return {"search": "mock", "prices": "mock+storefront", "reviews": "mock", "cart": "mock", "checkout": "handoff"}

    def status(self) -> dict:
        from ..storefront import cache
        from ..storefront.findings import FINDINGS

        n = cache.summary().get(self.id, {}).get("offers", 0)
        return {
            "id": self.id,
            "name": self.label,
            "mode": self.mode,
            "capabilities": self.capabilities(),
            "handoffUrl": self.handoff_url,
            "dataSource": "storefront+mock" if n else "mock",
            "storefrontOffers": n,
            "storefrontAccess": FINDINGS.get(self.id),
            "live": {
                "available": False,
                "reason": "No public API; needs official partner access (see docs/INTEGRATIONS.md).",
            },
        }


def blinkit() -> MockProvider:
    return MockProvider("blinkit", "Blinkit", _BLINKIT, os.environ.get("BLINKIT_URL", "https://blinkit.com"))


def zepto() -> MockProvider:
    return MockProvider("zepto", "Zepto", _ZEPTO, os.environ.get("ZEPTO_URL", "https://www.zeptonow.com"))
