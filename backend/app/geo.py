"""Turn the browser's GPS fix into a readable address, or say honestly that it could not.

Default: OpenStreetMap Nominatim reverse geocoding (public, free, no key). It receives only the coordinates,
with a generic User-Agent. If the fix is coarse (accuracy over MAX_ACCURACY_M), the lookup fails, or the result
has no street/area, `precise` is False and the agent asks the person for a nearby landmark instead.
GEO_PROVIDER=mock returns a fixed address (used by tests and offline demos); GEO_PROVIDER=off never calls out.
"""

import json
import os
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Optional

MAX_ACCURACY_M = 300.0
UA = "BoloMangao-prototype/0.1 (local demo)"


@dataclass
class Place:
    address: Optional[str]  # readable address (street/area, city, pin) if anything was found
    area: Optional[str]  # coarse area only (suburb/city), used with a landmark
    precise: bool  # street/area level and a good GPS fix


def _compose(a: dict) -> tuple[Optional[str], Optional[str], bool]:
    road = a.get("road") or a.get("pedestrian") or a.get("footway")
    house = a.get("house_number")
    local = a.get("neighbourhood") or a.get("suburb") or a.get("quarter") or a.get("residential")
    city = a.get("city") or a.get("town") or a.get("village") or a.get("county") or a.get("state_district")
    pin = a.get("postcode")
    street = " ".join(x for x in (house, road) if x) or None
    full = ", ".join(x for x in (street, local, city, pin) if x) or None
    area = ", ".join(x for x in (local, city) if x) or None
    return full, area, bool(road or local)


def reverse(lat: float, lng: float, accuracy: Optional[float] = None) -> Place:
    mode = os.environ.get("GEO_PROVIDER", "nominatim").lower()
    if mode == "mock":
        return Place("Flat 12, Sector 15, Gomti Nagar, Lucknow 226010", "Gomti Nagar, Lucknow", True)
    if mode == "off":
        return Place(None, None, False)
    try:
        q = urllib.parse.urlencode(
            {
                "format": "jsonv2",
                "lat": f"{lat:.6f}",
                "lon": f"{lng:.6f}",
                "zoom": 18,
                "addressdetails": 1,
                "accept-language": "en",
            }
        )
        req = urllib.request.Request(f"https://nominatim.openstreetmap.org/reverse?{q}", headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=4) as r:
            data = json.loads(r.read().decode("utf-8"))
    except Exception:
        return Place(None, None, False)
    full, area, has_street = _compose(data.get("address") or {})
    coarse = accuracy is not None and accuracy > MAX_ACCURACY_M
    return Place(full, area, bool(full and has_street and not coarse))
