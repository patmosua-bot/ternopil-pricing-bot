"""Public (no-login) preview page of the t.me/kozar_rieltor channel.
Regexes ported from n8n including the 2026-12-02 fix: street/ЖК name capture is bounded to a
few Cyrillic/Latin words instead of 'everything up to the next ✅', because posts don't all use
the same bullet character and the old pattern once ran to the end of a whole post's text."""
import re

import requests

from .. import config

URL = "https://t.me/s/kozar_rieltor"
_HEADERS = {"User-Agent": config.HTTP_USER_AGENT}

_STREET_RE = re.compile(r"вул\.?\s*([А-ЯІЇЄҐа-яіїєґ'\-]+(?:\s+[А-ЯІЇЄҐа-яіїєґ'\-]+){0,2})", re.I)
_ZHK_RE = re.compile(r"ЖК\s+([A-Za-zА-ЯІЇЄҐа-яіїєґ'\-]+(?:\s+(?!вул\b)[A-Za-zА-ЯІЇЄҐа-яіїєґ'\-]+){0,2})", re.I)


def _clean_num(s: str | None) -> float | None:
    if not s:
        return None
    s = re.sub(r"[\sʼ'’\xa0]", "", s).replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def fetch() -> list[dict]:
    resp = requests.get(URL, headers=_HEADERS, timeout=20)
    resp.raise_for_status()
    html = resp.text
    blocks = html.split("tgme_widget_message_wrap")
    out = []

    for raw in blocks[1:]:
        post_m = re.search(r'data-post="([a-zA-Z0-9_]+/(\d+))"', raw)
        if not post_m:
            continue
        text_m = re.search(r"tgme_widget_message_text[^>]*>([\s\S]*?)</div>", raw)
        text = text_m.group(1) if text_m else ""
        text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
        text = re.sub(r"<[^>]+>", " ", text)
        text = re.sub(r"&#(\d+);", lambda m: chr(int(m.group(1))), text)
        text = text.replace("&amp;", "&").replace("&quot;", '"').replace("&#39;", "'")
        text = re.sub(r"\s+", " ", text).strip()
        if not text:
            continue

        is_rent = bool(re.search(r"оренда", text, re.I))
        rooms_m = re.search(r"(\d+)[-\s]*(?:ох|но|кімн)", text, re.I)
        area_m = re.search(r"площ[аі]\s*(\d+(?:[.,]\d+)?)\s*кв\.?\s*м", text, re.I)
        price_dollar_m = re.search(r"([\dʼ'’\s]{3,})\s*\$", text)
        price_hrn_m = re.search(r"([\dʼ'’\s]{3,})\s*(?:грн|UAH)", text, re.I)
        street_m = _STREET_RE.search(text)
        zhk_m = _ZHK_RE.search(text)

        price, currency = None, ""
        if price_dollar_m:
            price, currency = _clean_num(price_dollar_m.group(1)), "$"
        elif price_hrn_m:
            price, currency = _clean_num(price_hrn_m.group(1)), "грн"

        area = _clean_num(area_m.group(1)) if area_m else None

        out.append({
            "source": "TG: kozar_rieltor",
            "realty_id": f"tg_{post_m.group(2)}",
            "operation_type": "оренда" if is_rent else "продаж",
            "category": "квартира",
            "city": "Тернопіль",
            "district": "",
            "complex_name": (zhk_m.group(1) if zhk_m else (street_m.group(1) if street_m else "")).strip(),
            "developer_name": "",
            "rooms_count": int(rooms_m.group(1)) if rooms_m else "",
            "total_square_meters": area if area is not None else "",
            "floor": "",
            "floors_count": "",
            "price": price if price is not None else "",
            "currency": currency,
            "price_per_m2": round(price / area, 2) if (price and area) else "",
            "conditions_raw": text[:500],
            "url": f"https://t.me/{post_m.group(1)}",
            "has_eoselya": bool(re.search(r"є[\s-]?осел", text, re.I)) or bool(re.search(r"державн\w*.{0,20}програм", text, re.I)),
            "has_certificate": bool(re.search(r"сертифікат", text, re.I)),
            "has_installment": bool(re.search(r"розстрочк", text, re.I)),
        })
    return out
