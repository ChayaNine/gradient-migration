from typing import List
from fastapi import APIRouter, Depends
from sqlmodel import select
from pydantic import BaseModel

from app.services.criteria_checks import ResponseType
from app.models import BrandCampaign, KolCampaign, KolLine, KolProcess
from app.services.kol import KolCampaignService
from app.core.dependencies import provide_services, ServiceFactory, get_service_factory
from app.services.line_handler import get_line_service_by_brand, LineHandler
from app.services.tiktok_affiliate import CreatorService, get_creator_service
from app.services.message_processor import (
    MessageProcessor,
    get_message_processor_service,
)

router = APIRouter(prefix="/{brand_id}/kol_campaigns", tags=["Kol Campaign"])


@router.get("/", response_model=List[KolCampaign])
def list_kol_campaigns(
    brand_id: int,
    service: KolCampaignService = Depends(provide_services(KolCampaignService)),
):
    return service.session.exec(
        select(KolCampaign).join(KolLine).where(KolLine.brand_id == brand_id)
    ).all()


@router.post("/", response_model=KolCampaign)
def create_kol_campaign(
    kol_campaign: KolCampaign,
    service: KolCampaignService = Depends(provide_services(KolCampaignService)),
):
    return service.create(kol_campaign)


@router.get("/{campaign_id}", response_model=KolCampaign)
def get_kol_campaign(
    campaign_id: int,
    service: KolCampaignService = Depends(provide_services(KolCampaignService)),
):
    return service.get(campaign_id)


@router.put("/{campaign_id}", response_model=KolCampaign)
def update_kol_campaign(
    campaign_id: int,
    kol_campaign: KolCampaign,
    service: KolCampaignService = Depends(provide_services(KolCampaignService)),
):
    return service.update(campaign_id, kol_campaign)


@router.delete("/{campaign_id}")
def delete_kol_campaign(
    campaign_id: int,
    service: KolCampaignService = Depends(provide_services(KolCampaignService)),
):
    service.delete(campaign_id)
    return {"ok": True}


class StartCampaignRequest(BaseModel):
    brand_campaign_id: int
    kol_line_id: int


@router.post("/start_campaign")
async def start_kol_campaign(
    brand_id: int,
    start_campaign_request: StartCampaignRequest,
    service_factory: ServiceFactory = Depends(get_service_factory),
    creator_service: CreatorService = Depends(get_creator_service),
    message_processor: MessageProcessor = Depends(get_message_processor_service),
):
    brand_campaign_id = start_campaign_request.brand_campaign_id
    kol_line_id = start_campaign_request.kol_line_id

    kol_services = service_factory.get_kol_services()
    kol_campaign_service = kol_services.kol_campaign
    kol_process_service = kol_services.kol_process

    brand_services = service_factory.get_brand_services()
    brand_campaign_service = brand_services.brand_campaign
    chat_step_service = brand_services.chat_step

    kol_campaign = kol_campaign_service.create(
        KolCampaign(
            brand_campaign_id=brand_campaign_id,
            kol_line_id=start_campaign_request.kol_line_id,
        )
    )

    start_step = brand_campaign_service.get_start_step(brand_campaign_id)
    kol_process = KolProcess(
        kol_line_id=kol_line_id,
        kol_campaign_id=kol_campaign.id,
        chat_step_id=start_step.id,
    )

    next_remind_time = brand_services.chat_step.get_start_remind_time(start_step)
    auto_skip_timestamp = brand_services.chat_step.get_auto_skip_timestamp(start_step)
    kol_process.chat_step = start_step
    kol_process.remind_count = 0
    kol_process.next_remind_time = next_remind_time
    kol_process.auto_skip_timestamp = auto_skip_timestamp

    kol_process = kol_process_service.create(kol_process)

    line_service = get_line_service_by_brand(
        brand_id=brand_id, session=kol_process_service.session
    )

    line_handler: LineHandler = LineHandler(
        service_factory=service_factory,
        creator_service=creator_service,
        message_processor=message_processor,
    )

    response_messages = chat_step_service.get_response_message(
        chat_step=start_step,
        response_message_type=ResponseType.PASS,
    )

    kol_line = kol_process.kol_line

    response_messages = await line_handler.prepare_response_messages(
        response_messages=response_messages,
        kol_line=kol_line,
        kol_campaign=kol_campaign,
        brand_services=brand_services,
    )


    if response_messages:
        line_handler._log_response_messages(
            line_chat_log_service=kol_services.line_chat_log,
            brand_id=brand_id,
            kol_line_id=kol_line_id,
            response_messages=response_messages,
        )

        line_service.push_message(kol_line.line_user_id, response_messages)

    return {"status": "success"}
