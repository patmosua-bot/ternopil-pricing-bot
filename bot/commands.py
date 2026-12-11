"""Telegram slash-command handling via polling, run every 5 minutes by
.github/workflows/commands.yml - the free alternative to a webhook + always-on host.
One run = one short getUpdates call, answer anything new, save the offset, exit.
Response latency is therefore up to ~5 minutes, not instant - acceptable for an internal tool,
and it means the whole bot can live on GitHub alone with no third-party hosting account.
"""
import datetime
import os
import zoneinfo

import requests

from . import config, sheets

KYIV = zoneinfo.ZoneInfo("Europe/Kyiv")
CACHE_FRESH_HOURS = 12

GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN")
GITHUB_REPOSITORY = os.environ.get("GITHUB_REPOSITORY")  # "owner/repo", auto-provided by Actions


def send_message(chat_id, text):
    requests.post(
        f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/sendMessage",
        json={"chat_id": chat_id, "text": text, "parse_mode": "HTML"},
        timeout=15,
    )


def get_updates(offset: int) -> list[dict]:
    resp = requests.get(
        f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/getUpdates",
        params={"offset": offset, "timeout": 0},
        timeout=15,
    )
    resp.raise_for_status()
    return resp.json().get("result", [])


def trigger_report_workflow():
    if not (GITHUB_TOKEN and GITHUB_REPOSITORY):
        return
    requests.post(
        f"https://api.github.com/repos/{GITHUB_REPOSITORY}/actions/workflows/report.yml/dispatches",
        headers={"Authorization": f"Bearer {GITHUB_TOKEN}", "Accept": "application/vnd.github+json"},
        json={"ref": "main"},
        timeout=15,
    )


def is_admin(chat_id) -> bool:
    return str(chat_id) == str(config.TELEGRAM_ADMIN_CHAT_ID)


def handle_start(chat_id):
    send_message(chat_id, "Привіт! Я бот моніторингу цін новобудов Тернополя.\n/help — список команд.")


def handle_help(chat_id):
    send_message(chat_id, "/report — останній звіт (свіжий, якщо старий — зберу новий)\n/status — стан бота")


def handle_report(chat_id):
    if not is_admin(chat_id):
        send_message(chat_id, "Ця команда лише для адміністратора.")
        return
    state = sheets.read_bot_state()
    sent_at = state.get("sent_at")
    is_fresh = False
    if sent_at:
        try:
            age = datetime.datetime.now(KYIV) - datetime.datetime.fromisoformat(sent_at)
            is_fresh = age < datetime.timedelta(hours=CACHE_FRESH_HOURS)
        except ValueError:
            pass
    if is_fresh:
        send_message(chat_id, state.get("report_text", "Кеш порожній."))
    else:
        send_message(chat_id, "⏳ Останній звіт застарів. Збираю свіжі дані, це займе кілька хвилин...")
        trigger_report_workflow()


def handle_status(chat_id):
    if not is_admin(chat_id):
        send_message(chat_id, "Ця команда лише для адміністратора.")
        return
    settings = sheets.read_settings()
    state = sheets.read_bot_state()
    send_message(chat_id, (
        f"Час звіту: {settings['hour']}:00 (Київ)\n"
        f"Останній звіт: {state.get('sent_at', 'ще не було')}\n"
        f"Джерела даних безкоштовні, без обмежень квоти."
    ))


def run():
    state = sheets.read_bot_state()
    try:
        last_update_id = int(state.get("last_update_id") or 0)
    except ValueError:
        last_update_id = 0

    updates = get_updates(offset=last_update_id + 1)
    if not updates:
        print("No new updates.")
        return

    for update in updates:
        message = update.get("message", {})
        text = (message.get("text") or "").strip()
        chat_id = message.get("chat", {}).get("id")
        if chat_id and text:
            if text.startswith("/start"):
                handle_start(chat_id)
            elif text.startswith("/help"):
                handle_help(chat_id)
            elif text.startswith("/report"):
                handle_report(chat_id)
            elif text.startswith("/status"):
                handle_status(chat_id)

    sheets.write_bot_state(last_update_id=max(u["update_id"] for u in updates))
    print(f"Processed {len(updates)} update(s).")


if __name__ == "__main__":
    run()
