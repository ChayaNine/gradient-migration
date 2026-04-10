import os
from dotenv import load_dotenv
import cachetools
from cachetools import TTLCache
from time import sleep

from services.postgresql_services import PostgresqlService
from services.google_sheet_services import GoogleSheetService

db = PostgresqlService()
sheet = GoogleSheetService()

load_dotenv()
# google sheet
USER_PROCESS_GG_SHEET_URL = os.getenv("USER_PROCESS_GG_SHEET_URL")
USER_PROCESS_GG_SHEET_NAME = os.getenv("USER_PROCESS_GG_SHEET_NAME")
FORM_RESPONSE_GG_SHEET_URL = os.getenv("FORM_RESPONSE_GG_SHEET_URL")
FORM_RESPONSE_GG_SHEET_NAME = os.getenv("FORM_RESPONSE_GG_SHEET_NAME")
MESSAGE_TEMPLATE_GG_SHEET_URL = os.getenv("MESSAGE_TEMPLATE_GG_SHEET_URL")
MESSAGE_TEMPLATE_GG_SHEET_NAME = os.getenv("MESSAGE_TEMPLATE_GG_SHEET_NAME")
RANDOM_REMINDER_GG_SHEET_NAME = os.getenv("RANDOM_REMINDER_GG_SHEET_NAME")
PRODUCT_LINK_URL= os.getenv("PRODUCT_GG_SHEET_URL", "https://docs.google.com/spreadsheets/d/1AaZOutcg8h6OYn6PCkbc4LEwQGJNjRe0_v_8tvAyDqc/edit?gid=0")


# postgresql
CHAT_LOG_TABLE_NAME = os.getenv("CHAT_LOG_TABLE_NAME")
DEBUG_LOG_TABLE_NAME = os.getenv("DEBUG_LOG_TABLE_NAME")
USER_PROCESS_TABLE_NAME = os.getenv("USER_PROCESS_TABLE_NAME")
USER_DETAILS_TABLE_NAME = os.getenv("USER_DETAILS_TABLE_NAME")
ORDER_TABLE_NAME = os.getenv("ORDER_TABLE_NAME")
FORM_RESPONSE_TABLE_NAME = os.getenv("FORM_RESPONSE_TABLE_NAME")
CAMPAIGN_DATA_TABLE_NAME = os.getenv("CAMPAIGN_DATA_TABLE_NAME")
USER_VIDEO_TABLE_NAME = os.getenv("USER_VIDEO_TABLE_NAME")


def get_func_to_message():
    attempt = 0
    
    while attempt < 3:
        try:
            df_msg = sheet.read_df(url=MESSAGE_TEMPLATE_GG_SHEET_URL, sheet_name=MESSAGE_TEMPLATE_GG_SHEET_NAME)
            df_msg.set_index("function_name", inplace=True)
            func_to_message = df_msg.to_dict()["messages"]
            break
        except:
            attempt += 1
            sleep(5)
    
    return func_to_message


def load_data_from_db(table_name: str, sort_by: str = "timestamp", ascending: bool = False, drop_duplicates: str = None):    
    data = db.fetch_data_from_db(table_name=table_name)
    
    data.sort_values(by=sort_by, ascending=ascending, inplace=True)
    if drop_duplicates is not None:
        data.drop_duplicates(subset=drop_duplicates, keep="first", inplace=True)
    
    return data.reset_index(drop=True)


def save_data_to_db(data: dict, table_name: str, if_exists: str = "append"):
    db.save_data_to_db(data=data, table_name=table_name, if_exists=if_exists)
    
    
def get_random_reminder():
    data = sheet.read_df(url=MESSAGE_TEMPLATE_GG_SHEET_URL, sheet_name=RANDOM_REMINDER_GG_SHEET_NAME)
    data = data.to_dict('list')
    data = {k: [v for v in vs if v != ""] for k, vs in data.items() }
    return data

RANDOM_REMINDER = get_random_reminder()
