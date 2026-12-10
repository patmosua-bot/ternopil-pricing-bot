"""lider.org.ua catalogue scrape - plain public HTML, robots.txt allows it.
Regex ported as-is from the working n8n parser (verified 12/12 cards on the real page before
it was ever trusted live - don't loosen these patterns without the same kind of check)."""
import re

import requests

from .. import config

URL = "https://lider.org.ua/base.aspx?t=kva"
_HEADERS = {"User-Agent": config.HTTP_USER_AGENT}


def _num(s: str | None) -> float | None:
    if not s:
        return None
    try:
        return float(s.replace(" ", "").replace("\xa0", "").replace(",", "."))
    except ValueError:
        return None


def fetch() -> list[dict]:
    resp = requests.get(URL, headers=_HEADERS, timeout=20)
    resp.raise_for_status()
    html = resp.text
    cards = html.split('<div class="Block-Main"')
    out = []

    for raw in cards[1:]:
        id_m = re.search(r"Realty_(\d+)", raw)
        if not id_m:
            continue

        type_m = re.search(r'Block-Type text-crop">\s*([\s\S]*?)\s*</div>', raw)
        addr1_m = re.search(r'Block-Address-1 text-crop">\s*([\s\S]*?)\s*</div>', raw)
        addr2_m = re.search(r'Block-Address-2 text-crop">\s*([\s\S]*?)(?:<img|</div>)', raw)
        area_m = re.search(r'Площа:</span>\s*<span class="Block-Cont-Txt">\s*([\d.,]+)\s*м', raw)
        floor_m = re.search(r'Поверх:</span>\s*<span class="Block-Cont-Txt">\s*(\d+)\s*/\s*(\d+)', raw)
        price_all_m = re.search(r'Block-PriceAll">\s*([\d\s\xa0]+)\s*\$', raw)
        price_unit_m = re.search(r'Block-PriceUnit">\s*([\d\s\xa0]+)\s*\$', raw)
        link_m = re.search(r'href="(realty\.aspx\?id=\d+)"', raw)

        type_text = re.sub(r"<[^>]+>", "", type_m.group(1)).strip() if type_m else ""
        rooms_m = re.search(r"(\d+)-кім", type_text)
        addr2 = re.sub(r"<[^>]+>", "", addr2_m.group(1)).strip() if addr2_m else ""
        parts = addr2.split(",")
        city_part, district = (parts[0], ",".join(parts[1:]).strip()) if parts else ("", "")

        area = _num(area_m.group(1)) if area_m else None
        price_unit = _num(price_unit_m.group(1)) if price_unit_m else None

        out.append({
            "source": "Lider.org.ua",
            "realty_id": f"lider_{id_m.group(1)}",
            "operation_type": "продаж",
            "category": type_text or "квартира",
            "city": (city_part or "Тернопіль").strip(),
            "district": district,
            "complex_name": re.sub(r"<[^>]+>", "", addr1_m.group(1)).strip() if addr1_m else "",
            "developer_name": "",
            "rooms_count": int(rooms_m.group(1)) if rooms_m else "",
            "total_square_meters": area if area is not None else "",
            "floor": int(floor_m.group(1)) if floor_m else "",
            "floors_count": int(floor_m.group(2)) if floor_m else "",
            "price": _num(price_all_m.group(1)) if price_all_m else "",
            "currency": "$",
            "price_per_m2": price_unit if price_unit is not None else "",
            "conditions_raw": "",
            "url": f"https://lider.org.ua/{link_m.group(1)}" if link_m else "",
            "has_eoselya": False,
            "has_certificate": False,
            "has_installment": False,
        })
    return out
