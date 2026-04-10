import pytz
import os
import re
import requests
from dotenv import load_dotenv
from datetime import datetime
import pandas as pd
from configs import BOT_NAME, PAUSE_BOT_PATTERN, RESUME_BOT_PATTERN, VIDEO_PATTERN


def current_datetime(timezone_name: str = 'Asia/Bangkok') -> str:
    """
    Returns the current date and time in a specified timezone, formatted as '%Y-%m-%d %H:%M:%S'.
    Defaults to the 'Asia/Bangkok' timezone.

    Parameters:
    timezone_name (str): Timezone for the datetime conversion, must be a valid pytz timezone.

    Returns:
    str: Formatted current datetime in the specified timezone.

    Example:
    - current_datetime()  # Default timezone
    - current_datetime('America/New_York')  # Specified timezone
    """

    # Get the current datetime in UTC timezone
    current_datetime_utc = datetime.now(pytz.utc)

    # Convert to the "Asia/Bangkok" timezone
    timezone = pytz.timezone(timezone_name)
    current_datetime_timezone = current_datetime_utc.astimezone(timezone)

    return current_datetime_timezone.strftime("%Y-%m-%d %H:%M:%S")


def convert_millis_timestamp(timestamp_millis: int, timezone_name: str = 'Asia/Bangkok') -> str:
    """
    Converts a timestamp in milliseconds to a formatted string in a specified timezone.

    This function takes a Unix timestamp in milliseconds and a timezone name. It first converts the timestamp
    to seconds, then to a UTC datetime object. This UTC datetime is then converted to the specified timezone
    and formatted into a string in the '%Y-%m-%d %H:%M:%S' format.

    Parameters:
    timestamp_millis (int): The timestamp in milliseconds.
    timezone_name (str, optional): The name of the timezone for conversion. Defaults to 'Asia/Bangkok'.

    Returns:
    str: The formatted datetime string in the specified timezone.

    Example usage:
    - convert_millis_timestamp(1668388063000)  # Using the default timezone
    - convert_millis_timestamp(1668388063000, 'America/New_York')  # Specifying a different timezone
    """

    # Convert milliseconds to seconds
    timestamp_seconds = timestamp_millis / 1000

    # Create a UTC datetime object
    utc_dt = datetime.utcfromtimestamp(timestamp_seconds)

    # Convert to Asia/Bangkok timezone
    conv_tz = pytz.timezone(timezone_name)
    conv_dt = utc_dt.replace(tzinfo=pytz.utc).astimezone(conv_tz)

    # Format the datetime object to a string
    return conv_dt.strftime('%Y-%m-%d %H:%M:%S')


# def get_func_to_message():
#     df_msg = pd.read_excel(TEMPLATE_FILE_PATH, sheet_name=MESSAGE_TEMPLATE_SHEET_NAME)
#     df_msg.set_index("function_name", inplace=True)
#     func_to_message = df_msg.to_dict()["messages"]

#     return func_to_message


def check_intro_user(user_message: str):
    message = user_message

    pattern = rf'.*(?:สวัสดีค่ะ|สวัสดีครับ) ?(\S+) ?\(tiktok: ?(\S+)\).*"{BOT_NAME}".*'
    # Compile the new regex pattern.
    regex = re.compile(pattern)
    match_obj = regex.search(message)

    if match_obj:
        return match_obj.groups()
    else:
        return False


def check_skip_step(user_message: str):
    pattern = r".*น้องจี ?ไปขั้นตอนต่อไปได้เลย.*"

    regex = re.compile(pattern)
    matches = regex.findall(user_message)

    if len(matches) > 0:
        return True
    else:
        return False


def check_pause_bot(user_message: str):
    pattern = PAUSE_BOT_PATTERN

    regex = re.compile(pattern)
    matches = regex.findall(user_message)

    if len(matches) > 0:
        return True
    else:
        return False


def check_resume_bot(user_message: str):
    pattern = RESUME_BOT_PATTERN

    regex = re.compile(pattern)
    matches = regex.findall(user_message)

    if len(matches) > 0:
        return True
    else:
        return False


def check_video_pattern(message):
    # check format
    pattern = VIDEO_PATTERN
    # Compile the new regex pattern.
    regex = re.compile(pattern)
    match_obj = regex.search(message)

    if match_obj:
        video_link, gen_code = match_obj.groups()
        video_link = f"https://{video_link}"
        gen_code = f"#{gen_code}="
        return video_link, gen_code
    else:
        return False, False


def expand_short_url(short_url):
    response = requests.head(short_url, allow_redirects=True)
    return response.url.split("?")[0]


def get_tiktok_username(user_message: str):
    pattern = r"(?:https?:\/\/)?(?:www\.)?tiktok\.com\/@([^\/?\s]+)"
    regex = re.compile(pattern)
    match_obj = regex.search(user_message)
    if match_obj:
        tiktok_username = match_obj.groups()[0]
        return tiktok_username
    else:
        return ""