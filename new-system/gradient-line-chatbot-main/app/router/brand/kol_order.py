from typing import List, Dict, Any
from fastapi import APIRouter, Depends
from sqlmodel import select
from pydantic import BaseModel
from sqlalchemy import or_, and_

from app.utils import logger
from app.models import (
    KolOrder,
    KolLine,
    Kol,
    FormResponse,
    ChatStep,
    KolProcess,
    KolCampaign,
)
from app.models.brand import CheckBeforePass
from app.services.kol import KolOrderService
from app.core.dependencies import provide_services, ServiceFactory, get_service_factory
from app.services.line_handler import Event, LineHandler, get_line_service_by_brand

from app.core.dependencies import (
    get_service_factory,
    get_service_factory_direct,
    ServiceFactory,
)
from app.services.tiktok_affiliate import (
    CreatorService,
    get_creator_service,
    get_creator_service_direct,
)
from app.services.message_processor import (
    MessageProcessor,
    get_message_processor_service,
    get_message_processor_service_direct,
)

router = APIRouter(prefix="/{brand_id}/kol_orders", tags=["Kol Order"])


class ParcelRequest(BaseModel):
    id: int
    createdAt: str
    updatedAt: str
    userName: str
    userId: int
    userAccount: str
    formName: str
    orderDetails: Dict[str, Any]
    isParcelSent: bool
    isPatcelReceived: bool


@router.get("/", response_model=List[ParcelRequest])
def list_kol_orders(
    brand_id: int,
    service: KolOrderService = Depends(provide_services(KolOrderService)),
):
    # 1. Get chat steps for SEND_PARCEL
    stmt = select(ChatStep).where(
        ChatStep.brand_id == brand_id,
        ChatStep.check_before_pass == CheckBeforePass.SEND_PARCEL,
    )
    check_chat_steps = service.session.exec(stmt).all()
    check_chat_step_ids = [step.id for step in check_chat_steps]

    # 2. Get kol_processes with those chat_step_ids
    stmt = select(KolProcess).where(
        KolProcess.chat_step_id.in_(check_chat_step_ids),
    )
    check_processes = service.session.exec(stmt).all()

    # 3. Get KolOrder IDs from those processes
    kol_order_ids = [
        process.kol_campaign.kol_order.id
        for process in check_processes
        if process.kol_campaign and process.kol_campaign.kol_order
    ]

    # 4. Fetch KolOrder with related Kol, KolLine, FormResponse
    stmt = (
        select(KolOrder)
        .join(KolOrder.kol_campaign)
        .join(KolCampaign.kol_line)
        .join(KolLine.kol)
        .join(KolOrder.form_response, isouter=True)
        .where(
            and_(
                or_(KolOrder.id.in_(kol_order_ids), KolOrder.is_parcel_sent == True),
                KolLine.brand_id == brand_id,
            )
        )
    )
    kol_orders: List[KolOrder] = service.session.exec(stmt).all()
    # 5. Transform to ParcelRequest shape
    result = []
    for order in kol_orders:
        kol = (
            order.kol_campaign.kol_line.kol
            if order.kol_campaign and order.kol_campaign.kol_line
            else None
        )
        kol_line = order.kol_campaign.kol_line if order.kol_campaign else None
        form_response = order.form_response

        result.append(
            {
                "id": order.id,
                "createdAt": order.created_at.isoformat(),
                "updatedAt": order.updated_at.isoformat(),
                "userId": kol.id if kol else None,
                "userName": kol.name if kol else None,
                "userAccount": kol.tiktok_account if kol else None,
                "formName": form_response.name if form_response else None,
                "orderDetails": order.order_details,
                "isParcelSent": order.is_parcel_sent,
                "isPatcelReceived": order.is_parcel_received,
            }
        )

    return result


@router.post("/", response_model=KolOrder)
def create_kol_order(
    kol_order: KolOrder,
    service: KolOrderService = Depends(provide_services(KolOrderService)),
):
    return service.create(kol_order)


@router.get("/{order_id}", response_model=KolOrder)
def get_kol_order(
    order_id: int,
    service: KolOrderService = Depends(provide_services(KolOrderService)),
):
    return service.get(order_id)


@router.put("/{order_id}", response_model=KolOrder)
def update_kol_order(
    order_id: int,
    kol_order: KolOrder,
    service: KolOrderService = Depends(provide_services(KolOrderService)),
):
    return service.update(order_id, kol_order)


@router.put("/send_parcel/{order_id}")
async def send_parcel(
    brand_id: int,
    order_id: int,
    service: KolOrderService = Depends(provide_services(KolOrderService)),
    service_factory: ServiceFactory = Depends(get_service_factory),
    creator_service: CreatorService = Depends(get_creator_service),
    message_processor: MessageProcessor = Depends(get_message_processor_service),
):
    updated_order = service.update(
        order_id,
        KolOrder(
            is_parcel_sent=True,
        ),
    )

    line_handler = LineHandler(service_factory, creator_service, message_processor)

    kol_line = updated_order.kol_campaign.kol_line
    kol = kol_line.kol if kol_line else None

    current_event = Event(
        brand_id=brand_id,
        line_user_id=kol_line.line_user_id,
        display_name=kol.name,
        picture_url=kol.picture_url,
        message="",
    )

    result = await line_handler.process_user_message_logic(
        event=current_event, force_pass_step=True
    )

    if result["is_response"]:
        response_messages = result["response_messages"]
        line_service = get_line_service_by_brand(brand_id, session=service.session)

    response_messages = result.get("response_messages", [])

    if response_messages:
        try:
            # You may re-fetch LineService if needed, using current_event.brand_id
            line_service = get_line_service_by_brand(brand_id, session=service.session)
            line_service.push_message(current_event.line_user_id, response_messages)
        except Exception as e:
            logger.error(f"Error sending LINE message: {e}")

    return updated_order


@router.delete("/{order_id}")
def delete_kol_order(
    order_id: int,
    service: KolOrderService = Depends(provide_services(KolOrderService)),
):
    service.delete(order_id)
    return {"ok": True}
