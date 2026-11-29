"""Provider contract. A provider is one quick-commerce platform (Blinkit, Zepto, ...).

Everything the voice flow needs from a platform is here: search/price/stock, ratings and reviews, and a
checkout HANDOFF. No provider method can pay: payment always completes on the platform's own app/site.
"""

from dataclasses import dataclass
from typing import Optional, Protocol

from ..catalog import L


@dataclass(frozen=True)
class Offer:
    provider: str  # provider id, e.g. "blinkit"
    price: int
    eta_min: int
    rating: float
    review_count: int
    review: Optional[L] = None
    in_stock: bool = True
    source: str = "mock"  # "mock" | "storefront" (imported page) | "fixture" (observed and confirmed by a person)
    image: Optional[str] = None
    eta_text: Optional[str] = None  # delivery estimate exactly as displayed, e.g. "9 mins"
    observed_at: Optional[str] = None  # ISO timestamp of when a person observed this data (fixtures)


class LiveUnavailable(Exception):
    """Raised by live providers when no sanctioned integration exists / is configured."""


class Provider(Protocol):
    id: str
    label: str
    mode: str  # "mock" | "live"
    handoff_url: str

    def offer(self, product_id: str) -> Optional[Offer]: ...
    def capabilities(self) -> dict: ...
    def status(self) -> dict: ...
