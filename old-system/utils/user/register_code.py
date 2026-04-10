from utils.utils import current_datetime
from services.database import load_data_from_db, save_data_to_db

TABLE_NAME = "line_one_on_one_code"


class RegisterCode:
    def __init__(self, kol_name: str, code: str):
        self.timestamp = current_datetime()
        self.social_username = kol_name
        self.code = code
        self.registered = False
        self.data = load_data_from_db(table_name=TABLE_NAME, drop_duplicates="code")

    def is_correct_code(self):
        self.data = self.data[
            (self.data["social_username"] == self.social_username)
            & (self.data["code"] == self.code)
            & (self.data["registered"] == False)
        ]

        if len(self.data) == 1:
            save_data_to_db(
                data={
                    "timestamp": self.timestamp,
                    "social_username": self.social_username,
                    "code": self.code,
                    "registered": True,
                },
                table_name=TABLE_NAME,
                if_exists="append",
            )
            return True
        else:
            return False
