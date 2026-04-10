# routers/line.py
from typing import Dict, List
from fastapi import Request, APIRouter, Depends, HTTPException

from app.utils import logger
from queue import Queue
from threading import Lock
import asyncio
from linebot.models import MessageEvent, TextMessage, FollowEvent, PostbackEvent
from sqlmodel import Session, select
from app.core.dependencies import provide_services
from app.core.database import get_session, get_session_affiliated
from app.services.brand import BrandInfoService
from app.utils.criteria_logic import CriteriaLogic
from app.utils.external_services.line_services import LineServices
from app.config import Config
from pydantic import BaseModel
from app.services.kol import LineChatLogService
from app.models.kol import LineChatLog
from app.models.kol import KolProcess
from app.services.brand import BrandCampaignService
from app.services.line_message_log import LineMessageLogService
from app.models import LineMessageLog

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
from app.models import KolLine, KolFormSubmission
from app.services.line_handler import Event, LineHandler, get_line_service_by_brand

router = APIRouter(prefix="/line", tags=["Line"])

user_queues = {}
user_queues_lock = Lock()


# Function to get or create a queue for each user
def get_user_queue(user_id: str) -> Queue:
    with user_queues_lock:
        if user_id not in user_queues:
            user_queues[user_id] = Queue()
        return user_queues[user_id]


class SendMessageRequest(BaseModel):
    brand_id: int
    user_id: str
    messages: List[Dict]


@router.post("/send-message")
async def send_message(
    body: SendMessageRequest,
    session: Session = Depends(get_session),
    service: LineChatLogService = Depends(provide_services(LineChatLogService)),
):
    try:
        line_service: LineServices = get_line_service_by_brand(
            body.brand_id, session=session
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    kol_line = session.exec(
        select(KolLine)
        .where(KolLine.brand_id == body.brand_id)
        .where(KolLine.line_user_id == body.user_id)
    ).first()
    if not kol_line:
        raise HTTPException(
            status_code=404,
            detail=f"No KolLine found for brand {body.brand_id} and user {body.user_id}",
        )

    errors = []
    for msg in body.messages:
        chat_log = LineChatLog(
            brand_id=body.brand_id,
            kol_line_id=kol_line.id,
            line_user_id=body.user_id,
            text=msg.get("text", ""),
            message_type="Admin",
        )
        service.create(chat_log)

        try:
            line_service.push_message(body.user_id, [msg])
        except Exception as e:
            errors.append(f"failed to send {msg}: {e}")

    if errors:
        raise HTTPException(
            status_code=500,
            detail={"failed": errors, "sent": len(body.messages) - len(errors)},
        )

    return {"status": "ok", "sent": len(body.messages)}


# Main webhook receiver
@router.post("/webhook/{brand_id}")
async def line_webhook(
    brand_id: int,
    request: Request,
    session: Session = Depends(get_session),
    aff_session: Session = Depends(get_session_affiliated),
):
    try:
        body = await request.body()
        signature = request.headers.get("x-line-signature")
    except Exception as e:
        logger.error(f"Error reading request body: {e}")
        # Always return 200 to LINE so it doesn't disable the webhook
        return {"status": "error", "detail": "Invalid request body"}

    # Guard: if no body or no signature, return 200 immediately
    # (LINE verify pings have a signature but no events — still return 200)
    if not body:
        return {"status": "ok"}

    try:
        line_service = get_line_service_by_brand(brand_id, session=session)
        handler = line_service.get_handler()

        # Register handlers dynamically
        @handler.add(FollowEvent)
        def handle_follow(event: FollowEvent):
            service_factory = ServiceFactory(session, aff_session)
            creator_service = CreatorService(aff_session)
            message_processor = MessageProcessor()

            user_id = event.source.user_id
            reply_token = event.reply_token

            profile = line_service.get_user_profile(user_id)
            display_name = profile.display_name
            picture_url = getattr(profile, "picture_url", None) or "https://i.ibb.co/WvKPPYbP/images.jpg"

            event_payload = Event(
                brand_id=brand_id,
                line_user_id=user_id,
                display_name=display_name,
                picture_url=picture_url,
                message="",
            )

            user_queue = get_user_queue(user_id)
            user_queue.put(event_payload)

            asyncio.create_task(
                LineHandler(
                    service_factory=service_factory,
                    creator_service=creator_service,
                    message_processor=message_processor,
                ).process_user_follow(event_payload)
            )

        @handler.add(MessageEvent)
        def handle_message(event: MessageEvent):
            user_id = event.source.user_id
            message = event.message.text
            reply_token = event.reply_token

            profile = line_service.get_user_profile(user_id)
            display_name = profile.display_name
            picture_url = getattr(profile, "picture_url", None) or "https://i.ibb.co/WvKPPYbP/images.jpg"

            # Log raw inbound message to line_message_log
            try:
                LineMessageLogService(session).create(
                    LineMessageLog(
                        line_user_id=user_id,
                        display_name=display_name,
                        picture_url=picture_url,
                        message=message,
                    )
                )
            except Exception:
                logger.exception("Failed to insert line_message_log for user %s", user_id)

            event_payload = Event(
                brand_id=brand_id,
                line_user_id=user_id,
                display_name=display_name,
                picture_url=picture_url,
                message=message,
            )

            # If user requests registration, respond immediately with a Flex message
            normalized_msg = (message or "").strip().casefold()
            if normalized_msg and normalized_msg in ("/register", "/ลงทะเบียน", "register", "ลงทะเบียน"):
                flex_msg = {
                    "type": "flex",
                    "altText": "ลงทะเบียน",
                    "contents": {
                        "type": "bubble",
                        "body": {
                            "type": "box",
                            "layout": "vertical",
                            "contents": [
                                {
                                    "type": "text",
                                    "text": "ลงทะเบียน",
                                    "weight": "bold",
                                    "size": "lg",
                                    "align": "center",
                                },
                                {
                                    "type": "box",
                                    "layout": "vertical",
                                    "margin": "lg",
                                    "contents": [
                                        {
                                            "type": "button",
                                            "style": "primary",
                                            "action": {
                                                "type": "uri",
                                                "label": "กดเพื่อลงทะเบียน",
                                                "uri": "https://liff.line.me/2008770530-nFvALeqq",
                                            },
                                        }
                                    ],
                                },
                            ],
                        }
                    },
                }

                try:
                    line_service.push_raw(user_id, [flex_msg])
                except Exception:
                    logger.exception("Failed to push register flex message for user %s", user_id)

                return

            service_factory = get_service_factory_direct()
            creator_service = get_creator_service_direct()
            message_processor = get_message_processor_service_direct()

            user_queue = get_user_queue(user_id)
            user_queue.put(event_payload)

            asyncio.create_task(
                process_message_with_queue(
                    reply_token,
                    event_payload,
                    service_factory,
                    creator_service,
                    message_processor,
                )
            )

        @handler.add(PostbackEvent)
        def handle_postback(event: PostbackEvent):
            try:
                data = event.postback.data or ""
                parts = [p for p in data.split("&") if p]
                payload = {}
                for p in parts:
                    if "=" in p:
                        k, v = p.split("=", 1)
                        payload[k] = v

                action = payload.get("action")
                user_id = getattr(event.source, "user_id", None)
                submission_id = payload.get("submission_id")

                if action == "parcel_received":
                    try:
                        kol_line = None
                        if submission_id:
                            try:
                                sid = int(submission_id)
                            except Exception:
                                sid = None

                            if sid:
                                submission = session.get(KolFormSubmission, sid)
                                if submission:
                                    kol_line = session.get(KolLine, submission.kol_line_id)

                        if not kol_line and user_id:
                            kol_line = session.exec(
                                select(KolLine).where(KolLine.line_user_id == user_id, KolLine.brand_id == brand_id)
                            ).first()

                        if not kol_line:
                            logger.info("Postback parcel_received: kol_line not found (brand=%s, user=%s, submission=%s)", brand_id, user_id, submission_id)
                            return

                        kol_process = session.exec(
                            select(KolProcess).where(KolProcess.kol_line_id == kol_line.id).order_by(KolProcess.timestamp.desc())
                        ).first()

                        if not kol_process:
                            return

                        current_chat_step = getattr(kol_process, "chat_step", None)
                        if not current_chat_step:
                            return

                        try:
                            step_name = (getattr(current_chat_step, "name", "") or "").lower()
                        except Exception:
                            step_name = ""

                        if "parcel sent" not in step_name:
                            return

                        brand_campaign_service = BrandCampaignService(session)
                        brand_campaign_id = None
                        try:
                            brand_campaign_id = kol_process.kol_campaign.brand_campaign.id
                        except Exception:
                            brand_campaign_id = getattr(kol_process.kol_campaign, "brand_campaign_id", None)

                        next_step = brand_campaign_service.get_next_step(
                            brand_campaign_id=brand_campaign_id,
                            current_step_id=current_chat_step.id,
                        )
                        if next_step:
                            kol_process.chat_step_id = next_step.id
                            session.add(kol_process)
                            session.commit()
                            session.refresh(kol_process)

                            brand_info = BrandInfoService(session).get_by_brand_id(brand_id)
                            if brand_info and brand_info.line_access_token and brand_info.line_channel_secret:
                                line = LineServices(brand_info.line_access_token, brand_info.line_channel_secret)
                                message_payload = getattr(next_step, "message", None) or ["ขอบคุณค่ะ"]
                                try:
                                    line.push_message(user_id or kol_line.line_user_id, message_payload)
                                except Exception:
                                    logger.exception("Failed to push next-step message after parcel_received postback")
                    except Exception:
                        logger.exception("Error handling parcel_received postback (brand=%s, user=%s, submission=%s)", brand_id, user_id, submission_id)

                elif action == "ems_update":
                    kol_line = None
                    if submission_id:
                        try:
                            sid = int(submission_id)
                        except Exception:
                            sid = None

                        if sid:
                            submission = session.get(KolFormSubmission, sid)
                            if submission:
                                kol_line = session.get(KolLine, submission.kol_line_id)
                    kol_process = session.exec(
                            select(KolProcess).where(KolProcess.kol_line_id == kol_line.id).order_by(KolProcess.timestamp.desc())
                        ).first()
                    current_chat_step = getattr(kol_process, "chat_step", None)
                    try:
                        step_name = (getattr(current_chat_step, "name", "") or "").lower()
                    except Exception:
                        step_name = ""

                    if "form confirmation" in step_name:
                        try:
                            if submission_id:
                                try:
                                    sid = int(submission_id)
                                except Exception:
                                    sid = None

                                if sid:
                                    submission = session.get(KolFormSubmission, sid)
                                    if submission:
                                        val = payload.get("value") or ""

                                        if val == "Cancel":
                                            submission.ems_tracking = val
                                            session.add(submission)
                                            session.commit()
                                            session.refresh(submission)
                                            thank_you = {"type": "text", "text": "ขอบคุณที่สละเวลานะคะหากในอนาคตมีแคมเปญสินค้าใหม่ ทางเราจะติดต่อไปอีกครั้งค่ะ 😊"}
                                            try:
                                                brand_info = BrandInfoService(session).get_by_brand_id(brand_id)
                                                if brand_info and brand_info.line_access_token and brand_info.line_channel_secret:
                                                    line = LineServices(brand_info.line_access_token, brand_info.line_channel_secret)
                                                    line.push_message(user_id or session.get(KolLine, submission.kol_line_id).line_user_id, [thank_you])
                                                else:
                                                    try:
                                                        line = LineServices(Config.LINE_CHANNEL_ACCESS_TOKEN, Config.LINE_CHANNEL_SECRET)
                                                        line.push_message(user_id or session.get(KolLine, submission.kol_line_id).line_user_id, [thank_you])
                                                    except Exception:
                                                        logger.exception("Failed to push thank-you for ems_update Cancel (no brand tokens)")
                                            except Exception:
                                                logger.exception("Error pushing thank-you message after ems_update Cancel")
                                            try:
                                                try:
                                                    kol_line = session.get(KolLine, submission.kol_line_id)
                                                except Exception:
                                                    kol_line = None

                                                if kol_line:
                                                    kol_process = session.exec(
                                                        select(KolProcess).where(KolProcess.kol_line_id == kol_line.id).order_by(KolProcess.timestamp.desc())
                                                    ).first()
                                                    if kol_process:
                                                        kol_process.chat_step_id = 68
                                                        session.add(kol_process)
                                                        session.commit()
                                                        session.refresh(kol_process)
                                            except Exception:
                                                logger.exception("Failed to advance kol_process to step_id 68 after ems_update Cancel")
                                        else:
                                            try:
                                                brand_info = BrandInfoService(session).get_by_brand_id(brand_id)
                                                if brand_info and brand_info.line_access_token and brand_info.line_channel_secret:
                                                    line = LineServices(brand_info.line_access_token, brand_info.line_channel_secret)
                                                    try:
                                                        if val == "Accept Policy":
                                                            submission.ems_tracking = val
                                                            session.add(submission)
                                                            session.commit()
                                                            session.refresh(submission)
                                                            policy_text = (
                                                                "หากได้รับสินค้าไปเพื่อการรีวิวแล้ว แต่ภายหลังเปลี่ยนใจและไม่สามารถจัดทำคลิปส่งให้ตามที่ตกลงไว้ "
                                                                "ทาง KOL จะต้องจัดส่งสินค้าคืนให้ทางบริษัท และรับผิดชอบค่าจัดส่งในการส่งคืนด้วยตนเอง"
                                                            )
                                                            flex_policy = {
                                                                "type": "flex",
                                                                "altText": "ยืนยันเงื่อนไขการรับสินค้า",
                                                                "contents": {
                                                                    "type": "bubble",
                                                                    "body": {
                                                                        "type": "box",
                                                                        "layout": "vertical",
                                                                        "contents": [
                                                                            {"type": "text", "text": policy_text, "weight": "bold", "size": "md", "wrap": True},
                                                                            {"type": "box", "layout": "vertical", "margin": "lg", "contents": [
                                                                                {"type": "button", "style": "primary", "action": {"type": "postback", "label": "ยอมรับเงื่อนไข", "data": f"action=ems_final_accept&submission_id={submission.id}&value=Policy Accepted"}}
                                                                            ]}
                                                                        ]
                                                                    }
                                                                }
                                                            }
                                                            try:
                                                                line.push_raw(user_id or session.get(KolLine, submission.kol_line_id).line_user_id, [flex_policy])
                                                            except Exception:
                                                                try:
                                                                    line.push_message(user_id or session.get(KolLine, submission.kol_line_id).line_user_id, [flex_policy])
                                                                except Exception:
                                                                    pass
                                                    except Exception:
                                                        pass
                                            except Exception:
                                                pass
                        except Exception:
                            logger.exception("Error handling ems_update postback (brand=%s, user=%s, submission=%s)", brand_id, user_id, submission_id)

                elif action == "ems_final_accept":
                    try:
                        if submission_id:
                            try:
                                sid = int(submission_id)
                            except Exception:
                                sid = None

                            if sid:
                                submission = session.get(KolFormSubmission, sid)
                                if submission:
                                    val = payload.get("value") or ""
                                    submission.ems_tracking = val
                                    session.add(submission)
                                    session.commit()
                                    session.refresh(submission)

                                    try:
                                        brand_info = BrandInfoService(session).get_by_brand_id(brand_id)
                                        if brand_info and brand_info.line_access_token and brand_info.line_channel_secret:
                                            try:
                                                kol_line = session.get(KolLine, submission.kol_line_id)
                                                if kol_line:
                                                    kol_process = session.exec(
                                                        select(KolProcess).where(KolProcess.kol_line_id == kol_line.id).order_by(KolProcess.timestamp.desc())
                                                    ).first()
                                                    if kol_process and getattr(kol_process, "kol_campaign", None):
                                                        current_chat_step = getattr(kol_process, "chat_step", None)
                                                        if current_chat_step:
                                                            try:
                                                                brand_campaign_service = BrandCampaignService(session)
                                                                brand_campaign_id = None
                                                                try:
                                                                    brand_campaign_id = kol_process.kol_campaign.brand_campaign.id
                                                                except Exception:
                                                                    brand_campaign_id = getattr(kol_process.kol_campaign, "brand_campaign_id", None)

                                                                next_step = brand_campaign_service.get_next_step(
                                                                    brand_campaign_id=brand_campaign_id,
                                                                    current_step_id=current_chat_step.id,
                                                                )
                                                                if next_step:
                                                                    kol_process.chat_step_id = next_step.id
                                                                    session.add(kol_process)
                                                                    session.commit()
                                                                    session.refresh(kol_process)

                                                                    try:
                                                                        brand_info = BrandInfoService(session).get_by_brand_id(kol_line.brand_id)
                                                                        if brand_info and brand_info.line_access_token and brand_info.line_channel_secret:
                                                                            line2 = LineServices(brand_info.line_access_token, brand_info.line_channel_secret)
                                                                            message_payload = getattr(next_step, "message", None) or ["ขอบคุณค่ะ"]
                                                                            try:
                                                                                line2.push_message(user_id or kol_line.line_user_id, message_payload)
                                                                            except Exception:
                                                                                pass
                                                                    except Exception:
                                                                        pass
                                                            except Exception:
                                                                pass
                                            except Exception:
                                                pass
                                    except Exception:
                                        pass
                    except Exception:
                        logger.exception("Error handling ems_final_accept postback (brand=%s, user=%s, submission=%s)", brand_id, user_id, submission_id)

            except Exception:
                logger.exception("Unhandled error in postback handler")

        # Handle the incoming webhook payload
        try:
            handler.handle(body.decode("utf-8"), signature)
        except Exception as e:
            # Log but DO NOT raise — always return 200 to LINE
            # Returning 4xx causes LINE to mark webhook as failed and stop sending events
            logger.error(f"Error in handler.handle: {e}")

    except Exception as e:
        # Log but DO NOT raise — always return 200 to LINE
        logger.error(f"Error processing webhook: {e}")

    return {"status": "ok"}


@router.post("/webhook")  # single Line OA
async def line_webhook_multi(
    request: Request,
    session: Session = Depends(get_session),
    aff_session: Session = Depends(get_session_affiliated),
):
    line_service = LineServices(
        channel_access_token=Config.LINE_CHANNEL_ACCESS_TOKEN,
        channel_secret=Config.LINE_CHANNEL_SECRET,
    )
    handler = line_service.get_handler()

    try:
        body = await request.body()
        signature = request.headers.get("x-line-signature")
    except Exception as e:
        logger.error(f"Error reading request body: {e}")
        return {"status": "error", "detail": "Invalid request body"}

    if not body:
        return {"status": "ok"}

    @handler.add(MessageEvent)
    def handle_message(event: MessageEvent):
        service_factory = ServiceFactory(session, aff_session)
        creator_service = CreatorService(aff_session)
        message_processor = MessageProcessor()

        user_id = event.source.user_id
        message = event.message.text
        reply_token = event.reply_token

        profile = line_service.get_user_profile(user_id)
        display_name = profile.display_name
        picture_url = getattr(profile, "picture_url", None) or "https://i.ibb.co/WvKPPYbP/images.jpg"

        try:
            LineMessageLogService(session).create(
                LineMessageLog(
                    line_user_id=user_id,
                    display_name=display_name,
                    picture_url=picture_url,
                    message=message,
                )
            )
        except Exception:
            logger.exception("Failed to insert line_message_log for user %s", user_id)

        normalized_msg = (message or "").strip().casefold()
        if normalized_msg and normalized_msg in ("/register", "/ลงทะเบียน", "register", "ลงทะเบียน"):
            flex_msg = {
                "type": "flex",
                "altText": "ลงทะเบียน",
                "contents": {
                    "type": "bubble",
                    "body": {
                        "type": "box",
                        "layout": "vertical",
                        "contents": [
                            {
                                "type": "text",
                                "text": "ลงทะเบียน",
                                "weight": "bold",
                                "size": "lg",
                                "align": "center",
                            },
                            {
                                "type": "box",
                                "layout": "vertical",
                                "margin": "lg",
                                "contents": [
                                    {
                                        "type": "button",
                                        "style": "primary",
                                        "action": {
                                            "type": "uri",
                                            "label": "กดเพื่อลงทะเบียน",
                                            "uri": "https://liff.line.me/2006802670-vjODPZmA",
                                        },
                                    }
                                ],
                            },
                        ],
                    }
                },
            }

            try:
                line_service.push_raw(user_id, [flex_msg])
            except Exception:
                logger.exception("Failed to push register flex message for user %s", user_id)

            return

        brand_id = None

        kol_services = service_factory.get_kol_services()
        kol_line_service = kol_services.kol_line

        chosen_brand_id = Config.DEFAULT_BRAND_ID

        logger.info("Determining brand for user %s", user_id)

        try:
            existing_kol_line = session.exec(
                select(KolLine)
                .where(KolLine.line_user_id == user_id)
                .order_by(KolLine.created_at.desc())
            ).first()

            logger.info(existing_kol_line)

            if existing_kol_line:
                try:
                    if getattr(existing_kol_line, "brand_id", None):
                        chosen_brand_id = existing_kol_line.brand_id
                except Exception:
                    logger.exception("Failed to read existing_kol_line.brand_id for user %s", user_id)

        except Exception:
            logger.exception("Failed to determine existing kol campaign for user %s", user_id)

        kol_line = kol_line_service.update_or_create_kol(
            brand_id=chosen_brand_id,
            line_user_id=user_id,
            display_name=display_name,
            picture_url=picture_url,
        )

        try:
            child_brands = kol_line.brand.child_brands
            child_brand_ids = [brand.id for brand in child_brands] + [
                Config.DEFAULT_BRAND_ID
            ] + [chosen_brand_id]
        except Exception:
            logger.exception("Failed to get child brands for kol_line id %s", kol_line.id)
            child_brand_ids = [Config.DEFAULT_BRAND_ID] + [chosen_brand_id]

        logger.info(child_brand_ids)

        kol_campaign = kol_services.kol_campaign.is_kol_processing_in_campaign(
            kol_id=kol_line.kol_id,
        )

        logger.info(kol_campaign)

        is_passed = False

        if is_passed or kol_campaign:
            if not is_passed:
                brand_id = kol_campaign.brand_campaign.brand_id
            else:
                if kol_campaign.is_completed:
                    brand_id = kol_campaign.brand_campaign.brand_id
                return None
        else:
            latest_campaign = kol_services.kol_campaign.get_latest_campaign(
                kol_id=kol_line.kol_id,
                check_brand_ids=child_brand_ids,
            )

            if latest_campaign:
                brand_id = latest_campaign.brand_campaign.brand_id
                kol_line = latest_campaign.kol_line
            else:
                brand_id = Config.DEFAULT_BRAND_ID

            line_chat_log_service = kol_services.line_chat_log

            line_chat_log_service.insert_new_chat_log(
                LineChatLog(
                    brand_id=brand_id,
                    kol_line_id=kol_line.id,
                    message_type="messageReceived",
                    text=message,
                )
            )

            return None

        logger.info("5")
        event_payload = Event(
            brand_id=brand_id,
            line_user_id=user_id,
            display_name=display_name,
            picture_url=picture_url,
            message=message,
        )

        user_queue = get_user_queue(user_id)
        user_queue.put(event_payload)

        asyncio.create_task(
            process_message_with_queue(
                reply_token,
                event_payload,
                service_factory,
                creator_service,
                message_processor,
            )
        )

    @handler.add(PostbackEvent)
    def handle_postback(event: PostbackEvent):
        try:
            data = event.postback.data or ""
            parts = [p for p in data.split("&") if p]
            payload = {}
            for p in parts:
                if "=" in p:
                    k, v = p.split("=", 1)
                    payload[k] = v

            action = payload.get("action")
            user_id = getattr(event.source, "user_id", None)
            submission_id = payload.get("submission_id")

            if action == "parcel_received":
                try:
                    kol_line = None
                    if submission_id:
                        try:
                            sid = int(submission_id)
                        except Exception:
                            sid = None

                        if sid:
                            submission = session.get(KolFormSubmission, sid)
                            if submission:
                                kol_line = session.get(KolLine, submission.kol_line_id)

                    if not kol_line and user_id:
                        kol_line = session.exec(
                            select(KolLine).where(KolLine.line_user_id == user_id).order_by(KolLine.created_at.desc())
                        ).first()

                    if not kol_line:
                        return

                    kol_process = session.exec(
                        select(KolProcess).where(KolProcess.kol_line_id == kol_line.id).order_by(KolProcess.timestamp.desc())
                    ).first()

                    if not kol_process:
                        return

                    current_chat_step = getattr(kol_process, "chat_step", None)
                    if not current_chat_step:
                        return

                    try:
                        step_name = (getattr(current_chat_step, "name", "") or "").lower()
                    except Exception:
                        step_name = ""

                    if "parcel sent" not in step_name:
                        return

                    brand_campaign_service = BrandCampaignService(session)
                    brand_campaign_id = None
                    try:
                        brand_campaign_id = kol_process.kol_campaign.brand_campaign.id
                    except Exception:
                        brand_campaign_id = getattr(kol_process.kol_campaign, "brand_campaign_id", None)

                    next_step = brand_campaign_service.get_next_step(
                        brand_campaign_id=brand_campaign_id,
                        current_step_id=current_chat_step.id,
                    )
                    if next_step:
                        kol_process.chat_step_id = next_step.id
                        session.add(kol_process)
                        session.commit()
                        session.refresh(kol_process)

                        try:
                            brand_info = BrandInfoService(session).get_by_brand_id(kol_line.brand_id)
                            if brand_info and brand_info.line_access_token and brand_info.line_channel_secret:
                                line = LineServices(brand_info.line_access_token, brand_info.line_channel_secret)
                                message_payload = getattr(next_step, "message", None) or ["ขอบคุณค่ะ"]
                                try:
                                    line.push_message(user_id or kol_line.line_user_id, message_payload)
                                except Exception:
                                    logger.exception("Failed to push next-step message after parcel_received postback")
                        except Exception:
                            logger.exception("Failed to fetch brand info or push message for parcel_received")
                except Exception:
                    logger.exception("Error handling parcel_received postback (user=%s, submission=%s)", user_id, submission_id)
        except Exception:
            logger.exception("Unhandled error in postback handler")

    @handler.add(FollowEvent)
    def handle_follow(event: FollowEvent):
        service_factory = ServiceFactory(session, aff_session)
        creator_service = CreatorService(aff_session)
        message_processor = MessageProcessor()
        user_id = event.source.user_id

        profile = line_service.get_user_profile(user_id)
        display_name = profile.display_name
        picture_url = getattr(profile, "picture_url", None) or "https://i.ibb.co/WvKPPYbP/images.jpg"

        event_payload = Event(
            brand_id=Config.DEFAULT_BRAND_ID,
            line_user_id=user_id,
            display_name=display_name,
            picture_url=picture_url,
            message="",
        )

        return

    try:
        handler.handle(body.decode("utf-8"), signature)
    except Exception as e:
        logger.error(f"Error in handler.handle (multi): {e}")

    return {"status": "ok"}


# Queue processor (external use)
@router.post("/process_kol")
async def process_user_queue(
    event: Event,
    service_factory: ServiceFactory = Depends(get_service_factory),
    creator_service: CreatorService = Depends(get_creator_service),
    message_processor: MessageProcessor = Depends(get_message_processor_service),
):
    handler = LineHandler(
        service_factory=service_factory,
        creator_service=creator_service,
        message_processor=message_processor,
    )
    return await handler.process_user_message_logic(event)


# Internal helper to process queued LINE messages
async def process_message_with_queue(
    reply_token: str,
    event: Event,
    service_factory: ServiceFactory,
    creator_service: CreatorService,
    message_processor: MessageProcessor,
):
    user_queue = get_user_queue(event.line_user_id)

    line_handler = LineHandler(
        service_factory=service_factory,
        creator_service=creator_service,
        message_processor=message_processor,
    )

    while not user_queue.empty():
        current_event: Event = user_queue.get()

        result = await line_handler.process_user_message_logic(current_event)
        response_messages = result.get("response_messages", [])

        if response_messages:
            try:
                dynamic_line_service = get_line_service_by_brand(
                    current_event.brand_id, service_factory.session
                )
                try:
                    dynamic_line_service.reply_message(reply_token, response_messages)
                except Exception:
                    dynamic_line_service.push_message(
                        current_event.line_user_id, response_messages
                    )
            except Exception as e:
                logger.error(f"Error sending LINE message: {e}")

        user_queue.task_done()
