"""DIM.RIA data via its free public endpoints only - no api_key, no rate-limit quota dance.
Both confirmed live (2026-12): the site's own search backend and its server-rendered listing
pages carry the exact same fields as the metered developers.ria.com API, including
characteristics_values (used here for the real єОселя/розстрочка flags, not text-guessing)."""
import json
import re
import time

import requests

from .. import config

SEARCH_URL = "https://dom.ria.com/node/searchEngine/v2"
DETAIL_URL = "https://dom.ria.com/uk/realty-{id}.html"
_HEADERS = {"User-Agent": config.HTTP_USER_AGENT}
_STATE_RE = re.compile(r"window\.__INITIAL_STATE__\s*=\s*(\{[\s\S]*?\});")


def search_ids(*, city_id: int | None = None, newbuild_id: int | None = None, page: int = 0) -> list[int]:
    params = {"category": 1, "operation_type": 1, "page": page}
    if city_id is not None:
        params.update(state_id=3, newbuildings=1, city_id=city_id)
    if newbuild_id is not None:
        params["newbuild_id"] = newbuild_id
    resp = requests.get(SEARCH_URL, params=params, headers=_HEADERS, timeout=15)
    resp.raise_for_status()
    return resp.json().get("items", []) or []


def fetch_detail(realty_id: int) -> dict | None:
    """Returns the raw realty dict (same shape as the old /dom/info/{id} response), or None
    if the page couldn't be parsed (delisted, moved, unexpected markup)."""
    resp = requests.get(DETAIL_URL.format(id=realty_id), headers=_HEADERS, timeout=15)
    if resp.status_code != 200:
        return None
    m = _STATE_RE.search(resp.text)
    if not m:
        return None
    try:
        state = json.loads(m.group(1))
    except json.JSONDecodeError:
        return None
    return (state.get("listing") or {}).get("data", {}).get("realty")


def round_robin_pick(by_city_ids: dict[str, list[int]], budget: int) -> list[tuple[str, int]]:
    """Fairly interleave ids across cities so one large city can't starve the small ones -
    ported as-is from the n8n 'Код: Унікальні realty_id' logic."""
    queues = {city: list(dict.fromkeys(ids)) for city, ids in by_city_ids.items()}
    picked, seen = [], set()
    still_adding = True
    while still_adding and len(picked) < budget:
        still_adding = False
        for city, queue in queues.items():
            if len(picked) >= budget:
                break
            if not queue:
                continue
            rid = queue.pop(0)
            still_adding = True
            if rid in seen:
                continue
            seen.add(rid)
            picked.append((city, rid))
    return picked


def _text(d: dict, *keys: str, default: str = "") -> str:
    for k in keys:
        v = d.get(k)
        if v:
            return v
    return default


def normalize(d: dict, *, is_own_complex: bool = False) -> dict | None:
    realty_id = d.get("realty_id") or d.get("id")
    if not realty_id:
        return None
    total_area = d.get("total_square_meters") or d.get("total_square")
    price = d.get("price") or d.get("price_total")
    price_per_m2 = d.get("price_item")
    if price_per_m2 is None and price and total_area:
        price_per_m2 = round(price / total_area, 2)
    desc = (_text(d, "description_uk", "description")).lower()
    characteristics = d.get("characteristics_values") or {}

    district = _text(d, "district_name_uk", "district_name")
    city = _text(d, "city_name_uk", "city_name")
    if not district and is_own_complex:
        # The own-complex branch never goes through geocode.py at all (see report.py) - it
        # already knows its settlement, so fill district directly rather than risk a Nominatim
        # miss silently dropping every single one of these listings (hit this for real on
        # 2026-12-02: Nominatim can't geocode "ЖК Микулинецький" as a place name at all).
        district = city or "Велика Березовиця"

    seller = ""
    if d.get("is_developer"):
        seller = "Забудовник"
    elif d.get("agency", {}).get("name"):
        seller = d["agency"]["name"]
    elif d.get("user", {}).get("name"):
        seller = d["user"]["name"]

    return {
        "source": "DIM.RIA",
        "realty_id": realty_id,
        "is_own_complex": is_own_complex,
        "operation_type": _text(d, "advert_type_name_uk", default="продаж"),
        "category": _text(d, "realty_type_name_uk", default="квартира"),
        "city": city,
        "district": district,
        "complex_name": _text(d, "user_newbuild_name_uk", "user_newbuild_name",
                               default=config.OWN_COMPLEX_NAME if is_own_complex else ""),
        "developer_name": seller,
        "rooms_count": d.get("rooms_count", ""),
        "total_square_meters": total_area or "",
        "price": price or "",
        "currency": "$",
        "price_per_m2": price_per_m2 or "",
        # Own-complex items skip the shared currency-conversion step entirely (see report.py) -
        # they're always USD, so fill these in directly instead of adding a pointless dependency.
        # General items go through currency.convert() like Lider/TG, same as in the n8n pipeline.
        "price_usd": price if is_own_complex else "",
        "price_per_m2_usd": price_per_m2 if is_own_complex else "",
        "conditions_raw": _text(d, "description_uk", "description")[:1000],
        "url": f"https://dom.ria.com/uk/{d['beautiful_url']}" if d.get("beautiful_url") else "",
        "has_eoselya": bool(characteristics.get("2001")) or bool(re.search(r"є[\s-]?осел", desc)),
        "has_certificate": "сертифікат" in desc,
        "has_installment": bool(characteristics.get("274")) or "розстрочк" in desc,
    }


def fetch_general_sample(sample_per_city: int = config.GENERAL_SAMPLE_PER_CITY) -> list[dict]:
    """Search all 4 covered settlements, round-robin pick a fair sample, fetch + normalize each."""
    by_city_ids: dict[str, list[int]] = {}
    for city_name, city_id in config.CITY_IDS.items():
        try:
            by_city_ids[city_name] = search_ids(city_id=city_id)
        except requests.RequestException:
            by_city_ids[city_name] = []
    total_budget = sample_per_city * len(config.CITY_IDS)
    picked = round_robin_pick(by_city_ids, total_budget)

    out = []
    for _city, realty_id in picked:
        raw = fetch_detail(realty_id)
        if raw:
            item = normalize(raw)
            if item:
                out.append(item)
        time.sleep(0.3)  # polite pacing, not a rate-limit workaround - this endpoint is free/unmetered
    return out


def fetch_own_complex_sample(sample_size: int = config.OWN_COMPLEX_SAMPLE_SIZE) -> list[dict]:
    ids = search_ids(newbuild_id=config.OWN_NEWBUILD_ID)[:sample_size]
    out = []
    for realty_id in ids:
        raw = fetch_detail(realty_id)
        if raw:
            item = normalize(raw, is_own_complex=True)
            if item:
                out.append(item)
        time.sleep(0.3)
    return out
