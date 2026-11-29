"""Live provider slots. There is NO public, sanctioned API for either platform today:
 - Blinkit: invite-only vendor/partner enablement.
 - Zepto: no public developer API.
So these classes document the integration points and fail loudly instead of scraping.
Implement them only against an official partner API or an ONDC/Beckn network participant (docs/INTEGRATIONS.md).
"""

from typing import Optional

from .base import LiveUnavailable, Offer

_NOTE = "No public API. Requires an approved partner agreement; scraping or private-endpoint use is not supported here."


class _LiveStub:
    mode = "live"

    def __init__(self, id: str, label: str, handoff_url: str):
        self.id, self.label, self.handoff_url = id, label, handoff_url

    def offer(self, product_id: str) -> Optional[Offer]:
        raise LiveUnavailable(f"{self.label}: {_NOTE}")

    def capabilities(self) -> dict:
        return dict.fromkeys(("search", "prices", "reviews", "cart"), "unavailable") | {"checkout": "handoff"}

    def status(self) -> dict:
        return {
            "id": self.id,
            "name": self.label,
            "mode": self.mode,
            "capabilities": self.capabilities(),
            "handoffUrl": self.handoff_url,
            "live": {"available": False, "reason": _NOTE},
        }


def blinkit_live(url: str) -> _LiveStub:
    return _LiveStub("blinkit", "Blinkit", url)


def zepto_live(url: str) -> _LiveStub:
    return _LiveStub("zepto", "Zepto", url)
