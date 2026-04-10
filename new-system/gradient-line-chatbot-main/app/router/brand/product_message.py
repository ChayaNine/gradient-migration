from fastapi import APIRouter, Depends
from sqlmodel import select
from typing import List

from app.models.brand import TikTokProductMessage
from app.services.brand import TikTokProductMessageService
from app.core.dependencies import provide_services

router = APIRouter(prefix="/{brand_id}/product_messages", tags=["Product Message"])


@router.get("/", response_model=List[TikTokProductMessage])
def list_messages(
    brand_id: int,
    service: TikTokProductMessageService = Depends(
        provide_services(TikTokProductMessageService)
    ),
):
    return service.session.exec(
        select(TikTokProductMessage).where(TikTokProductMessage.brand_id == brand_id)
    ).all()


@router.post("/", response_model=TikTokProductMessage)
def create_message(
    brand_id: int,
    message: TikTokProductMessage,
    service: TikTokProductMessageService = Depends(
        provide_services(TikTokProductMessageService)
    ),
):
    message.brand_id = brand_id
    return service.create(message)


@router.put("/{message_id}", response_model=TikTokProductMessage)
def update_message(
    brand_id: int,
    message_id: int,
    message: TikTokProductMessage,
    service: TikTokProductMessageService = Depends(
        provide_services(TikTokProductMessageService)
    ),
):
    existing = service.get(message_id)
    if existing:
        message.brand_id = brand_id
        return service.update(message_id, message)
    message.brand_id = brand_id
    return service.create(message)


@router.delete("/{message_id}")
def delete_message(
    message_id: int,
    service: TikTokProductMessageService = Depends(
        provide_services(TikTokProductMessageService)
    ),
):
    service.delete(message_id)
    return {"ok": True}
