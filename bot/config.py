"""All configuration comes from environment variables - never hardcode secrets here.
In GitHub Actions these are injected from repo Secrets; locally use a .env file (see .env.example)."""
import os

TELEGRAM_BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
TELEGRAM_ADMIN_CHAT_ID = os.environ["TELEGRAM_ADMIN_CHAT_ID"]

OPENAI_API_KEY = os.environ["OPENAI_API_KEY"]
OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")

SMTP_HOST = os.environ.get("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "465"))
SMTP_USER = os.environ["SMTP_USER"]
SMTP_PASSWORD = os.environ["SMTP_PASSWORD"]
REPORT_EMAIL_TO = os.environ["REPORT_EMAIL_TO"]

# Google service account JSON, either as a file path (GOOGLE_SERVICE_ACCOUNT_FILE) or as the raw
# JSON string in GOOGLE_SERVICE_ACCOUNT_JSON (what the GitHub Actions workflow uses - the repo
# secret's content is written to a temp file at job start, see .github/workflows/report.yml).
GOOGLE_SERVICE_ACCOUNT_FILE = os.environ.get("GOOGLE_SERVICE_ACCOUNT_FILE", "service-account.json")

SHEET_HISTORY_ID = os.environ.get("SHEET_HISTORY_ID", "16IXnM6gzU3rr0SWkFN0pYOPqUF4I82UJ27QpUpToiyo")
SHEET_HISTORY_TAB_GID = int(os.environ.get("SHEET_HISTORY_TAB_GID", "1177594089"))

SHEET_SETTINGS_ID = os.environ.get("SHEET_SETTINGS_ID", "1Tcsm_g702yGUmF9HIZhV1WuMZg7xczwbrVgxGBzFMrY")
SHEET_SETTINGS_TAB_GID = int(os.environ.get("SHEET_SETTINGS_TAB_GID", "882722866"))

SHEET_BOTSTATE_ID = os.environ.get("SHEET_BOTSTATE_ID", "1DZUfQ2OIG-k4w01Ph9dNB7L73ynpaI52pVNqHFFsVEE")
SHEET_BOTSTATE_TAB_GID = int(os.environ.get("SHEET_BOTSTATE_TAB_GID", "887324372"))

# DIM.RIA city_id values for Ternopil + the three surrounding settlements the boss asked to cover.
CITY_IDS = {
    "Тернопіль": 3,
    "Велика Березовиця": 23056,
    "Петриків": 23074,
    "Байківці": 23053,
}
SATELLITE_CITIES = ["Велика Березовиця", "Петриків", "Байківці"]

# The boss's own complex (Архібуд / ЖК Микулинецький), found via DIM.RIA's own autocomplete.
OWN_NEWBUILD_ID = 5816
OWN_COMPLEX_NAME = "ЖК Микулинецький"

GENERAL_SAMPLE_PER_CITY = int(os.environ.get("GENERAL_SAMPLE_PER_CITY", "8"))
OWN_COMPLEX_SAMPLE_SIZE = int(os.environ.get("OWN_COMPLEX_SAMPLE_SIZE", "6"))

NOMINATIM_USER_AGENT = "ternopil-newbuild-pricing-bot/1.0 (contact: gorkusaartem700@gmail.com)"
HTTP_USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
