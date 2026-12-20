from __future__ import annotations

import json
import os

from ..report import HEADER


def append_rows(rows, tab="Jobs"):
    import gspread
    from google.oauth2.service_account import Credentials

    info = json.loads(os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"])
    creds = Credentials.from_service_account_info(
        info, scopes=["https://www.googleapis.com/auth/spreadsheets"])
    sh = gspread.authorize(creds).open_by_key(os.environ["SHEET_ID"])
    try:
        ws = sh.worksheet(tab)
    except gspread.WorksheetNotFound:
        ws = sh.add_worksheet(tab, rows=2000, cols=len(HEADER))
    if not ws.row_values(1):
        ws.update([HEADER], "A1")
        ws.freeze(rows=1)
        try:  # dropdown for the Decision column
            sh.batch_update({"requests": [{"setDataValidation": {
                "range": {"sheetId": ws.id, "startRowIndex": 1, "startColumnIndex": 10, "endColumnIndex": 11},
                "rule": {"condition": {"type": "ONE_OF_LIST", "values": [
                    {"userEnteredValue": v} for v in ("Yes", "No", "Tailor", "Applied")]},
                    "showCustomUi": True, "strict": False}}}]})
        except Exception:  # noqa: BLE001 - cosmetic only
            pass
    ws.append_rows(rows, value_input_option="USER_ENTERED")
