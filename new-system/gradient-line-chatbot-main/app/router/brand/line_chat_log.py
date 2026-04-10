from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import select, Session

from app.models.kol import LineChatLog, KolLine, KolReadTime
from app.services.kol import LineChatLogService
from app.core.dependencies import provide_services
from pydantic import BaseModel
from app.services.kol import LineChatLogService, get_line_chat_log_service
from app.core.database import get_session
from app.utils.time_operations import get_current_datetime
router = APIRouter(prefix="/{brand_id}/line_chat_logs", tags=["Line Chat Log"])

class UserLatestAndAll(BaseModel):
    kol_line_id: int
    line_user_id: str
    image_url: str
    kol_name: str
    latest_message: LineChatLog
    read_time: Optional[datetime] = None
    latest_message_read: bool

class UserChatHistory(BaseModel):
    kol_line_id: int
    line_user_id: str
    logs: List[LineChatLog]


@router.get(
    "/latest-by-user",
    response_model=List[UserLatestAndAll],
)
def latest_by_user(
    brand_id: int,
    service: LineChatLogService = Depends(provide_services(LineChatLogService)),
):
    return service.list_users_with_latest_and_all(brand_id)


@router.get(
    "/user/{kol_line_id}",
    response_model=UserChatHistory,
    summary="Full chat history for one user ID",
)
def chat_history_for_user(
    brand_id: int,
    kol_line_id: int,
    session: Session = Depends(get_session),
    service: LineChatLogService = Depends(get_line_chat_log_service),
):
    # confirm the kol_line exists under this brand
    kl = session.get(KolLine, kol_line_id)
    if not kl or kl.brand_id != brand_id:
        raise HTTPException(status_code=404, detail="User not found")

    current_time = get_current_datetime()
    read_entry = session.exec(
        select(KolReadTime).where(
            KolReadTime.brand_id == brand_id,
            KolReadTime.kol_line_id == kol_line_id,
        )
    ).first()

    if read_entry:
        read_entry.read_time = current_time
    else:
        read_entry = KolReadTime(
            brand_id=brand_id,
            kol_line_id=kol_line_id,
            read_time=current_time,
        )
        session.add(read_entry)

    session.commit()

    logs = service.get_chat_history_for_user(brand_id, kol_line_id)
    return UserChatHistory(
        kol_line_id=kol_line_id,
        line_user_id=kl.line_user_id,
        logs=logs,
    )


@router.get("/", response_model=List[LineChatLog])
def list_chat_logs(
    brand_id: int,
    service: LineChatLogService = Depends(provide_services(LineChatLogService)),
):
    return service.session.exec(
        select(LineChatLog).where(LineChatLog.brand_id == brand_id)
    ).all()

@router.post("/", response_model=LineChatLog)
def create_chat_log(
    brand_id: int,
    chat_log: LineChatLog,
    service: LineChatLogService = Depends(provide_services(LineChatLogService)),
):
    chat_log.brand_id = brand_id
    return service.create(chat_log)

@router.get("/{log_id}", response_model=LineChatLog)
def get_chat_log(
    log_id: int,
    service: LineChatLogService = Depends(provide_services(LineChatLogService)),
):
    return service.get(log_id)

@router.put("/{log_id}", response_model=LineChatLog)
def update_chat_log(
    brand_id: int,
    log_id: int,
    chat_log: LineChatLog,
    service: LineChatLogService = Depends(provide_services(LineChatLogService)),
):
    existing = service.get(log_id)
    if existing:
        chat_log.brand_id = brand_id
        return service.update(log_id, chat_log)
    chat_log.brand_id = brand_id
    return service.create(chat_log)

@router.delete("/{log_id}")
def delete_chat_log(
    log_id: int,
    service: LineChatLogService = Depends(provide_services(LineChatLogService)),
):
    service.delete(log_id)
    return {"ok": True}

