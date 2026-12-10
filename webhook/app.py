"""Telegram webhook for the bot's slash commands (/start /help /report /status).
Deployed separately from the report job (see render.yaml) because it needs to answer
instantly and stay reachable 24/7 - the daily report itself still runs via GitHub Actions.

/report triggers the SAME report.py used by the scheduled job (via GitHub's workflow_dispatch
API) rather than reimplementing report generation here, so there is exactly one place that
knows how to build a report.
"""
import datetime
import os
import sys
import zoneinfo

import requests
from flask import Flask, request

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from bot import sheets  # noqa: E402

app = Flask(__name__)

TELEGRAM_BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
TELEGRAM_ADMIN_CHAT_ID = os.environ["TELEGRAM_ADMIN_CHAT_ID"]
GITHUB_TOKEN = os.environ["GITHUB_TOKEN"]          # PAT with "Actions: write" on the repo
GITHUB_REPO = os.environ["GITHUB_REPO"]            # "your-account/ternopil-pricing-bot"
GITHUB_WORKFLOW_FILE = os.environ.get("GITHUB_WORKFLOW_FILE", "report.yml")

KYIV = zoneinfo.ZoneInfo("Europe/Kyiv")
CACHE_FRESH_HOURS = 12


def send_message(chat_id, text):
    requests.post(
        f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
        json={"chat_id": chat_id, "text": text, "parse_mode": "HTML"},
        timeout=15,
    )


def trigger_report_workflow():
    url = f"https://api.github.com/repos/{GITHUB_REPO}/actions/workflows/{GITHUB_WORKFLOW_FILE}/dispatches"
    requests.post(
        url,
        headers={"Authorization": f"Bearer {GITHUB_TOKEN}", "Accept": "application/vnd.github+json"},
        json={"ref": "main"},
        timeout=15,
    )


def is_admin(chat_id) -> bool:
    return str(chat_id) == str(TELEGRAM_ADMIN_CHAT_ID)


def handle_start(chat_id):
    send_message(chat_id, "Привіт! Я бот моніторингу цін новобудов Тернополя.\n/help — список команд.")


def handle_help(chat_id):
    send_message(chat_id, "/report — останній звіт (свіжий, якщо старий — зберу новий)\n/status — стан бота")


def handle_report(chat_id):
    if not is_admin(chat_id):
        send_message(chat_id, "Ця команда лише для адміністратора.")
        return
    state = sheets.read_bot_state()
    last_at = state.get("last_report_at")
    is_fresh = False
    if last_at:
        try:
            age = datetime.datetime.now(KYIV) - datetime.datetime.fromisoformat(last_at)
            is_fresh = age < datetime.timedelta(hours=CACHE_FRESH_HOURS)
        except ValueError:
            pass
    if is_fresh:
        send_message(chat_id, state.get("last_report_text", "Кеш порожній."))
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
        f"Останній звіт: {state.get('last_report_at', 'ще не було')}\n"
        f"Джерела даних безкоштовні, без обмежень квоти."
    ))


@app.post("/telegram-webhook")
def telegram_webhook():
    update = request.get_json(force=True, silent=True) or {}
    message = update.get("message", {})
    text = (message.get("text") or "").strip()
    chat_id = message.get("chat", {}).get("id")
    if not chat_id or not text:
        return "ok"

    if text.startswith("/start"):
        handle_start(chat_id)
    elif text.startswith("/help"):
        handle_help(chat_id)
    elif text.startswith("/report"):
        handle_report(chat_id)
    elif text.startswith("/status"):
        handle_status(chat_id)
    return "ok"


@app.get("/")
def health():
    return "ok"


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
