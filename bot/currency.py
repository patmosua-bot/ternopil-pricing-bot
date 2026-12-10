"""Normalize every general-source listing (DIM.RIA/Lider/TG, $ or грн) to USD using the NBU
rate fetched once per run. Own-complex items skip this entirely (always USD, set inline)."""


def convert(items: list[dict], usd_rate: float) -> list[dict]:
    out = []
    for item in items:
        price = item.get("price")
        price_usd = price_uah = ""
        try:
            price_f = float(price)
        except (TypeError, ValueError):
            price_f = None
        if price_f is not None and usd_rate:
            currency = item.get("currency")
            if currency in ("$", "USD"):
                price_usd = price_f
                price_uah = round(price_f * usd_rate)
            elif currency in ("грн", "UAH", "₴"):
                price_uah = price_f
                price_usd = round(price_f / usd_rate)
        try:
            area = float(item.get("total_square_meters"))
        except (TypeError, ValueError):
            area = None
        price_per_m2_usd = round(price_usd / area, 2) if (price_usd != "" and area and area > 0) else ""
        out.append({**item, "price_usd": price_usd, "price_uah": price_uah,
                    "nbu_usd_rate": usd_rate, "price_per_m2_usd": price_per_m2_usd})
    return out
