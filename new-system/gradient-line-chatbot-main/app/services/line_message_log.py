from typing import List, Optional
from fastapi import Depends
from sqlmodel import Session, select

from app.core.database import get_session
from app.services.base import BaseService
from app.models import LineMessageLog


class LineMessageLogService(BaseService):
    def __init__(self, session: Session):
        super().__init__(LineMessageLog, session)

    def list_by_user(self, line_user_id: str) -> List[LineMessageLog]:
        return self.session.exec(
            select(LineMessageLog).where(LineMessageLog.line_user_id == line_user_id)
        ).all()


def get_line_message_log_service(session: Session = Depends(get_session)) -> LineMessageLogService:
    return LineMessageLogService(session)
