import pandas as pd
import time
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build

from app.config import Config

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]


class GoogleSheetServices:
    def __init__(self) -> None:
        credentials = Credentials.from_service_account_file(
            Config.GOOGLE_APPLICATION_CREDENTIALS, scopes=SCOPES
        )
        self.service = build("sheets", "v4", credentials=credentials)

    def get_spreadsheet_id(self, url: str) -> str:
        return url.split("/d/")[1].split("/")[0]

    def get_worksheets_index(self, spreadsheet_id: str, sheet_name: str) -> int:
        spreadsheet = (
            self.service.spreadsheets().get(spreadsheetId=spreadsheet_id).execute()
        )
        for i, sheet in enumerate(spreadsheet.get("sheets", [])):
            if sheet.get("properties", {}).get("title", "") == sheet_name:
                return i
        return 0

    def get_worksheets_name_by_index(
        self, spreadsheet_id: str, sheet_index: int
    ) -> str:
        # Retrieve the spreadsheet's metadata, which includes information about each sheet.
        spreadsheet = (
            self.service.spreadsheets().get(spreadsheetId=spreadsheet_id).execute()
        )

        # Get the list of sheets within the spreadsheet.
        sheets = spreadsheet.get("sheets", [])

        # Ensure the sheet index is within the range of available sheets.
        if sheet_index < 0 or sheet_index >= len(sheets):
            raise ValueError("Sheet index out of range.")

        sheet_name = sheets[sheet_index]["properties"]["title"]
        print(f"Sheet name: {sheet_name}")
        return sheet_name

    def get_sheet_names(self, spreadsheet_id: str) -> list:
        spreadsheet = (
            self.service.spreadsheets().get(spreadsheetId=spreadsheet_id).execute()
        )
        sheets = spreadsheet.get("sheets", [])
        sheet_names = [sheet["properties"]["title"] for sheet in sheets]
        return sheet_names

    def read_df(
        self, url: str, sheet_name: str = "", check_sheet_name: bool = True
    ) -> pd.DataFrame:
        spreadsheet_id = self.get_spreadsheet_id(url)

        if (
            sheet_name != ""
            and check_sheet_name
            and sheet_name not in self.get_sheet_names(spreadsheet_id)
        ):
            print(f"Sheet name: {sheet_name} not found in {url}")
            sheet_name = ""

        sheet_range = f"{sheet_name}!A:Z"

        result = (
            self.service.spreadsheets()
            .values()
            .get(spreadsheetId=spreadsheet_id, range=sheet_range)
            .execute()
        )
        rows = result.get("values", [])

        max_len = max([len(row) for row in rows])

        for i, row in enumerate(rows):
            rows[i] = row + [""] * (max_len - len(row))

        cols = []
        for i, col_name in enumerate(rows[0]):
            if col_name == "":
                rows[0][i] = f"Unnamed: {i}"
            if col_name in cols:
                rows[0][i] = f"{rows[0][i]}_{i}"
            cols.append(col_name)

        for i, row in enumerate(rows):
            for j, value in enumerate(row):
                rows[i][j] = str(value).strip()

        df = pd.DataFrame(rows[1:], columns=rows[0])
        return df

    def update_df(
        self,
        url: str,
        df: pd.DataFrame,
        sheet_name: str = "",
        check_sheet_name: bool = True,
    ) -> None:
        spreadsheet_id = self.get_spreadsheet_id(url)

        if (
            sheet_name != ""
            and sheet_name not in self.get_sheet_names(spreadsheet_id)
            and check_sheet_name
        ):
            print(f"Sheet name: {sheet_name} not found in {url}")
            sheet_name = ""

        sheet_range = f"{sheet_name}!A1"

        values = [df.columns.values.tolist()] + df.values.tolist()
        body = {"values": values}

        self.service.spreadsheets().values().update(
            spreadsheetId=spreadsheet_id,
            range=sheet_range,
            valueInputOption="RAW",
            body=body,
        ).execute()
