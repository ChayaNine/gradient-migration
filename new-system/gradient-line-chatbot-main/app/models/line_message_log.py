from typing import Optional
from sqlmodel import Field

from .base import BaseModel


class LineMessageLog(BaseModel, table=True):
    __tablename__ = "line_message_log"

    line_user_id: str
    display_name: str
    picture_url: Optional[str] = None
    message: str
