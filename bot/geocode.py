"""District resolution for listings that arrived with no district (mainly Lider/TG, and DIM.RIA
items from the three satellite settlements, which rarely have a district_name_uk at all).

Two confirmed-by-real-failure rules, both found the hard way - don't relax either without the
same kind of live check that uncovered them:
  1. Велика Березовиця / Петриків / Байківці have no OSM sub-district data worth querying for -
     a Nominatim miss there doesn't just leave the district blank, it can look like the whole
     item vanished from the report if the caller isn't careful. Skip geocoding for these three
     entirely and use the settlement name itself as the district.
  2. Нever let "Тернопіль" (the city) become a fake pseudo-district for city listings OSM
     couldn't place more precisely - it has real sub-districts, so an unresolved Ternopil-city
     item should end up bucketed as "Без району" (handled in aggregate.py), not as "Тернопіль".
"""
import time

import requests

from . import config

_URL = "https://nominatim.openstreetmap.org/search"
_HEADERS = {"User-Agent": config.NOMINATIM_USER_AGENT}
_RATE_LIMIT_SECONDS = 1.2


def _lookup(query: str) -> str:
    resp = requests.get(
        _URL,
        params={"q": query, "format": "json", "addressdetails": 1, "limit": 1},
        headers=_HEADERS, timeout=15,
    )
    time.sleep(_RATE_LIMIT_SECONDS)
    if resp.status_code != 200:
        return ""
    results = resp.json()
    if not results:
        return ""
    addr = results[0].get("address", {})
    return (addr.get("suburb") or addr.get("city_district") or addr.get("neighbourhood")
            or addr.get("quarter") or addr.get("village") or addr.get("town") or "")


def resolve_district(item: dict) -> dict:
    """Returns item unchanged if it already has a district; otherwise fills it in (satellite
    settlements: instantly, from the known city name; Ternopil-city items: via Nominatim,
    falling back to '' - never to the city name itself - if nothing is found)."""
    if item.get("district"):
        return item

    city = item.get("city", "")
    if city in config.SATELLITE_CITIES:
        item["district"] = city
        item["district_source"] = "city-fallback"
        return item

    query = f"{item.get('complex_name', '')}, {city or 'Тернопіль'}, Україна"
    district = _lookup(query)
    item["district"] = district  # '' is fine - aggregate.py buckets that as "Без району"
    item["district_source"] = "OSM/Nominatim" if district else ""
    return item
