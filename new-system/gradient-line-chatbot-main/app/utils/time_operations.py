import os
import pytz
from datetime import datetime, timedelta


def get_current_datetime(timezone: str = "Asia/Bangkok"):
    """
    Get current datetime with timezone
    """
    return datetime.now(pytz.timezone(timezone)).replace(tzinfo=None)


def get_next_datetime(hours: int = 0):
    """
    Get the next datetime with the specified number of hours added, as naive datetime.
    """
    current_time = get_current_datetime()
    next_time = current_time + timedelta(hours=hours)
    return next_time