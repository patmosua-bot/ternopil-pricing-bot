"""Cross-source dedup and the report-shaping logic (by_district / by_rooms / own_complex),
ported line-for-line from the working n8n Code nodes - every rule here (empty-price filtering,
the Ternopil-only market baseline, the verdict thresholds) came from a real user complaint or a
real debugging session, see the project memory file for the full history of each one."""


def dedupe(items: list[dict]) -> list[dict]:
    seen = set()
    out = []
    for item in items:
        try:
            area = round(float(item.get("total_square_meters") or 0))
        except (TypeError, ValueError):
            area = 0
        try:
            price = round(float(item.get("price") or 0))
        except (TypeError, ValueError):
            price = 0
        key = (item.get("district") or "", item.get("rooms_count") or "", area, price)
        has_enough_data = area > 0 and price > 0
        if has_enough_data and key in seen:
            continue  # same listing, already seen from a different source
        if has_enough_data:
            seen.add(key)
        out.append(item)
    return out


def _avg(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 1) if values else None


def _price_m2_usd(item: dict) -> float:
    v = item.get("price_per_m2_usd")
    try:
        return float(v)
    except (TypeError, ValueError):
        try:
            return float(item.get("price_per_m2"))
        except (TypeError, ValueError):
            return float("nan")


def build_report_data(general_items: list[dict], own_items: list[dict]) -> dict:
    by_district: dict[str, dict] = {}
    for r in general_items:
        district = r.get("district") or "Без району"
        complex_name = r.get("complex_name") or "Без назви ЖК"
        bucket = by_district.setdefault(district, {}).setdefault("complexes", {})
        c = bucket.setdefault(complex_name, {"prices": [], "eoselya": False, "certificate": False, "installment": False})
        p = _price_m2_usd(r)
        if p == p:  # not NaN
            c["prices"].append(p)
        c["eoselya"] = c["eoselya"] or bool(r.get("has_eoselya"))
        c["certificate"] = c["certificate"] or bool(r.get("has_certificate"))
        c["installment"] = c["installment"] or bool(r.get("has_installment"))

    by_district_summary = []
    for district, v in by_district.items():
        complexes = [
            {"name": name, "has_eoselya": c["eoselya"], "has_certificate": c["certificate"], "has_installment": c["installment"]}
            for name, c in v["complexes"].items() if c["prices"]
        ]
        if not complexes:
            continue
        all_prices = [p for c in v["complexes"].values() for p in c["prices"]]
        by_district_summary.append({
            "district": district,
            "district_avg_price_m2_usd": _avg(all_prices),
            "complexes": complexes,
        })

    by_rooms: dict[int, list[float]] = {}
    for r in general_items:
        try:
            rc = int(r.get("rooms_count"))
        except (TypeError, ValueError):
            continue
        if rc not in (1, 2):
            continue
        p = _price_m2_usd(r)
        if p == p:
            by_rooms.setdefault(rc, []).append(p)
    by_rooms_summary = [{"rooms_count": rc, "avg_price_m2_usd": _avg(prices)} for rc, prices in by_rooms.items()]

    own_complex = None
    if own_items:
        own_prices = [p for p in (_price_m2_usd(r) for r in own_items) if p == p]
        ternopil_prices = [p for p in (_price_m2_usd(r) for r in general_items if r.get("city") == "Тернопіль") if p == p]
        all_market_prices = [p for p in (_price_m2_usd(r) for r in general_items) if p == p]
        market_prices = ternopil_prices or all_market_prices
        own_avg = _avg(own_prices)
        market_avg = _avg(market_prices)
        vs_market_pct = round((own_avg - market_avg) / market_avg * 100, 1) if (own_avg is not None and market_avg) else None

        verdict = None
        if vs_market_pct is not None:
            if vs_market_pct > 10:
                verdict = "завищена відносно ринку"
            elif vs_market_pct > 4:
                verdict = "дещо вища за ринок"
            elif vs_market_pct < -10:
                verdict = "помітно нижча за ринок (конкурентна ціна)"
            elif vs_market_pct < -4:
                verdict = "дещо нижча за ринок"
            else:
                verdict = "на рівні ринку (нормальна ціна)"

        own_complex = {
            "name": own_items[0].get("complex_name") or "ЖК Микулинецький",
            "avg_price_m2_usd": own_avg,
            "market_avg_price_m2_usd": market_avg,
            "market_basis": "Тернопіль" if ternopil_prices else "увесь охоплений ринок",
            "sample_size": len(own_items),
            "market_sample_size": len(market_prices),
            "vs_market_avg_pct": vs_market_pct,
            "verdict": verdict,
            "has_eoselya": any(r.get("has_eoselya") for r in own_items),
            "has_installment": any(r.get("has_installment") for r in own_items),
        }

    return {"by_district": by_district_summary, "by_rooms": by_rooms_summary, "own_complex": own_complex}
