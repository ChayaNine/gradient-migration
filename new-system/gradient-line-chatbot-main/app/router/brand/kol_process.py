from typing import List
from fastapi import APIRouter, Depends
from sqlmodel import select

from app.models import KolProcess, KolLine, ChatStep
from app.services.kol import KolProcessService
from app.services.criteria_checks import ResponseType
from app.services.line_handler import get_line_service_by_brand, LineHandler
from app.core.dependencies import provide_services, ServiceFactory, get_service_factory
from app.services.tiktok_affiliate import (
    CreatorService,
    get_creator_service,
)
from app.services.message_processor import (
    MessageProcessor,
    get_message_processor_service,
)

router = APIRouter(prefix="/{brand_id}/kol_processes", tags=["Kol Process"])


@router.get("/", response_model=List[KolProcess])
def list_kol_processes(
    brand_id: int,
    service: KolProcessService = Depends(provide_services(KolProcessService)),
):
    return service.session.exec(
        select(KolProcess).join(KolLine).where(KolLine.brand_id == brand_id)
    ).all()


@router.post("/", response_model=KolProcess)
def create_kol_process(
    kol_process: KolProcess,
    service: KolProcessService = Depends(provide_services(KolProcessService)),
):
    return service.create(kol_process)


@router.get("/{process_id}", response_model=KolProcess)
def get_kol_process(
    process_id: int,
    service: KolProcessService = Depends(provide_services(KolProcessService)),
):
    return service.get(process_id)


@router.put("/{process_id}", response_model=KolProcess)
def update_kol_process(
    process_id: int,
    kol_process: KolProcess,
    service: KolProcessService = Depends(provide_services(KolProcessService)),
):
    return service.update(process_id, kol_process)


@router.delete("/{process_id}")
def delete_kol_process(
    process_id: int,
    service: KolProcessService = Depends(provide_services(KolProcessService)),
):
    service.delete(process_id)
    return {"ok": True}


@router.post("/{process_id}/to_step/{step_id}")
async def move_kol_process_to_step(
    process_id: int,
    step_id: int,
    service_factory: ServiceFactory = Depends(get_service_factory),
    creator_service: CreatorService = Depends(get_creator_service),
    message_processor: MessageProcessor = Depends(get_message_processor_service),
):
    brand_services = service_factory.get_brand_services()
    kol_services = service_factory.get_kol_services()
    chat_step_service = brand_services.chat_step

    kol_process_service = kol_services.kol_process

    chat_step: ChatStep = chat_step_service.get(step_id)

    start_remind_time = chat_step_service.get_start_remind_time(chat_step)
    auto_skip_timestamp = chat_step_service.get_auto_skip_timestamp(chat_step)

    kol_process = kol_process_service.update(
        process_id, KolProcess(
            chat_step_id=step_id,
            next_remind_time=start_remind_time,
            auto_skip_timestamp=auto_skip_timestamp,
            remind_count=0,
            )
    )

    kol_campaign = kol_process.kol_campaign
    kol_line = kol_process.kol_line
    brand_id = kol_campaign.brand_campaign.brand_id

    is_not_completed = brand_services.brand_campaign.get_next_step(
        brand_campaign_id=kol_campaign.brand_campaign.id,
        current_step_id=chat_step.id,
    )

    kol_campaign.is_completed = not is_not_completed
    kol_campaign = kol_services.kol_campaign.update(
        kol_campaign.id, kol_campaign
    )

    line_service = get_line_service_by_brand(
        brand_id=brand_id, session=kol_process_service.session
    )

    line_handler: LineHandler = LineHandler(
        service_factory=service_factory,
        creator_service=creator_service,
        message_processor=message_processor,
    )

    response_messages = chat_step_service.get_response_message(
        chat_step=chat_step,
        response_message_type=ResponseType.PASS,
    )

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
            kol_line_id=kol_line.id,
            response_messages=response_messages,
        )

        line_service.push_message(kol_line.line_user_id, response_messages)

    return {"status": "success"}
