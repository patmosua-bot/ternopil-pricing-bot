"""Thin wrappers around gspread for the three sheets this bot reads/writes.
Service account must have been shared as Editor on all three spreadsheets."""
import gspread
from google.oauth2.service_account import Credentials

from . import config

_SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
_client = None


def _get_client():
    global _client
    if _client is None:
        creds = Credentials.from_service_account_file(config.GOOGLE_SERVICE_ACCOUNT_FILE, scopes=_SCOPES)
        _client = gspread.authorize(creds)
    return _client


def _worksheet(spreadsheet_id: str, tab_gid: int):
    sh = _get_client().open_by_key(spreadsheet_id)
    for ws in sh.worksheets():
        if ws.id == tab_gid:
            return ws
    raise RuntimeError(f"No tab with gid={tab_gid} in spreadsheet {spreadsheet_id}")


def read_settings() -> dict:
    ws = _worksheet(config.SHEET_SETTINGS_ID, config.SHEET_SETTINGS_TAB_GID)
    row = ws.get_all_records()[0]
    return {
        "chat_id": str(row.get("chat_id", config.TELEGRAM_ADMIN_CHAT_ID)),
        "day_of_week": int(row.get("day_of_week", 1)),
        "hour": int(row.get("hour", 8)),
    }


def update_settings(**fields):
    ws = _worksheet(config.SHEET_SETTINGS_ID, config.SHEET_SETTINGS_TAB_GID)
    header = ws.row_values(1)
    row_values = ws.row_values(2)
    row = dict(zip(header, row_values))
    row.update({k: str(v) for k, v in fields.items()})
    ws.update([list(row.values())], "A2")


def append_history_rows(rows: list[dict]):
    """rows: list of normalized listing dicts (see aggregate.py for the exact shape)."""
    if not rows:
        return
    ws = _worksheet(config.SHEET_HISTORY_ID, config.SHEET_HISTORY_TAB_GID)
    header = ws.row_values(1)
    values = [[str(r.get(col, "")) for col in header] for r in rows]
    ws.append_rows(values, value_input_option="USER_ENTERED")


def read_bot_state() -> dict:
    ws = _worksheet(config.SHEET_BOTSTATE_ID, config.SHEET_BOTSTATE_TAB_GID)
    records = ws.get_all_records()
    return records[0] if records else {}


def write_bot_state(**fields):
    ws = _worksheet(config.SHEET_BOTSTATE_ID, config.SHEET_BOTSTATE_TAB_GID)
    header = ws.row_values(1)
    row_values = ws.row_values(2) or [""] * len(header)
    row = dict(zip(header, row_values))
    row.update({k: str(v) for k, v in fields.items()})
    ws.update([[row.get(col, "") for col in header]], "A2")
