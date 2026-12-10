"""Entry point run by GitHub Actions every hour (see .github/workflows/report.yml).
Mirrors the n8n hour-gate: fires every hour, but only does the expensive work once the
configured hour (editable in the Налаштування sheet, no redeploy needed) actually matches."""
import argparse
import datetime
import sys
import zoneinfo

from . import aggregate, config, currency, geocode, notify, sheets
from .sources import dimria, lider, nbu, telegram_channel

KYIV = zoneinfo.ZoneInfo("Europe/Kyiv")


def should_run(force: bool) -> bool:
    if force:
        return True
    settings = sheets.read_settings()
    current_hour = datetime.datetime.now(KYIV).hour
    return current_hour == settings["hour"]


def gather_general_items() -> list[dict]:
    items = []
    items += dimria.fetch_general_sample()
    try:
        items += lider.fetch()
    except Exception as exc:  # a source being down shouldn't kill the whole report
        print(f"[warn] Lider.org.ua fetch failed: {exc}", file=sys.stderr)
    try:
        items += telegram_channel.fetch()
    except Exception as exc:
        print(f"[warn] TG channel fetch failed: {exc}", file=sys.stderr)

    try:
        rate = nbu.usd_rate()
    except Exception as exc:
        print(f"[warn] NBU rate fetch failed, USD-only items will still work: {exc}", file=sys.stderr)
        rate = None
    if rate:
        items = currency.convert(items, rate)

    items = [geocode.resolve_district(i) if not i.get("district") else i for i in items]
    items = aggregate.dedupe(items)
    return items


def run(force: bool = False):
    if not should_run(force):
        print("Not the configured report hour - skipping.")
        return

    settings = sheets.read_settings()
    general_items = gather_general_items()
    own_items = dimria.fetch_own_complex_sample()

    sheets.append_history_rows(general_items)  # own-complex intentionally not logged to history

    report_data = aggregate.build_report_data(general_items, own_items)
    report_data["report_date"] = datetime.date.today().isoformat()
    text = notify.generate_report_text(report_data)

    notify.send_telegram(text, chat_id=settings["chat_id"])
    subject = f"Моніторинг новобудов Тернопіль — звіт {report_data['report_date']}"
    notify.send_email(subject, text)

    sheets.write_bot_state(last_report_text=text, last_report_at=datetime.datetime.now(KYIV).isoformat())
    print("Report sent.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="Run now regardless of the configured hour")
    args = parser.parse_args()
    run(force=args.force)
