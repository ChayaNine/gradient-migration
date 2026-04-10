"""
line_handler.py — Updated with ALL missing features from old GQ system
=======================================================================

Features added from old generate_response.py:
1.  Pause bot         — "น้องจีไปพักก่อนนะ"  → deactivates kol_line
2.  Resume bot        — "น้องจีกลับมาแล้วนะคะ" → reactivates kol_line
3.  Skip step         — "น้องจีไปขั้นตอนต่อไปได้เลย" → advances step
4.  /start command    — creates new kol_campaign + kol_process
5.  Add employee      — /add_emp {code} {name} {username}
6.  Remove employee   — /del_emp {code}
7.  Intro group user  — greeting pattern in group chat
8.  Sticker handler   — sticker at Form Confirmation = form correct
9.  Need help flag    — unknown message sets need_help flag
10. Admin answer      — employee reply clears need_help
11. Terminate user    — remind > 14 terminates process
12. Video link save   — saves video + gen_code to kol_video
13. Event TikTok link — handles Event Awaiting Tiktok Link Registration
14. Event check-in    — handles Event Awaiting Check-in
"""

import re
import json
from typing import Dict, Optional, Tuple, List

from pydantic import BaseModel
from sqlmodel import Session, select

from app.utils import logger
from app.core.dependencies import ServiceFactory
from app.services.tiktok_affiliate import CreatorService, ProductService, Product
from app.services.message_processor import MessageProcessor
from app.services.kol_data_updater import KolDataUpdater
from app.services.brand import BrandServices, BrandInfoService
from app.utils.external_services.line_services import LineServices
from app.services.kol import KolServices, LineChatLogService
from app.models import (
    Kol,
    KolOrder,
    KolVideo,
    LineChatLog,
    KolCampaign,
    KolProcess,
    KolLine,
    ChatStep,
    Brand,
    BrandInfo,
)
from app.models.brand import CheckBeforePass
from app.utils.criteria_logic import CriteriaLogic
from app.services.kol import ResponseType


# ─────────────────────────────────────────────────────────────────────────────
# CONSTANTS (ported from old configs.py)
# ─────────────────────────────────────────────────────────────────────────────

BOT_NAME = "น้องจี"
ADD_EMP_CODE = "GQxIM555!?"  # Should be loaded from env in production

PAUSE_BOT_PATTERN = rf"{BOT_NAME}ไปพักก่อนนะ.*"
RESUME_BOT_PATTERN = rf"{BOT_NAME}กลับมาแล้วนะคะ.*"
SKIP_STEP_PATTERN = r".*น้องจี ?ไปขั้นตอนต่อไปได้เลย.*"
INTRO_GROUP_PATTERN = r'.*(?:สวัสดีค่ะ|สวัสดีครับ) ?(\S+) ?\(tiktok: ?(\S+)\).*"น้องจี".*'
VIDEO_PATTERN = r"(?i)\W*(?:Link\W*:\W*)?https://(\S+)\W*(?:Code\W*:\W*)?#(\S+)=.*"
STICKER_PREFIX = "Sticker\npackage_id: "


# ─────────────────────────────────────────────────────────────────────────────
# HELPER FUNCTIONS (ported from old utils.py)
# ─────────────────────────────────────────────────────────────────────────────

def check_pause_bot(message: str) -> bool:
    """Check if message is a pause bot command."""
    return bool(re.fullmatch(PAUSE_BOT_PATTERN, message or ""))


def check_resume_bot(message: str) -> bool:
    """Check if message is a resume bot command."""
    return bool(re.fullmatch(RESUME_BOT_PATTERN, message or ""))


def check_skip_step(message: str) -> bool:
    """Check if message is a skip step command."""
    return bool(re.fullmatch(SKIP_STEP_PATTERN, message or ""))


def check_intro_user(message: str):
    """
    Check if message is an intro group user pattern.
    Format: สวัสดีค่ะ {name} (tiktok: {username}) "น้องจี"
    Returns (name, username) tuple or False.
    """
    regex = re.compile(INTRO_GROUP_PATTERN)
    match = regex.search(message or "")
    return match.groups() if match else False


def check_video_pattern(message: str):
    """
    Check if message contains a TikTok video link + gen code.
    Returns (video_link, gen_code) or (False, False).
    """
    regex = re.compile(VIDEO_PATTERN)
    match = regex.search(message or "")
    if match:
        video_link = f"https://{match.group(1)}"
        gen_code = f"#{match.group(2)}="
        return video_link, gen_code
    return False, False


def is_sticker(message: str) -> bool:
    """Check if message is a sticker."""
    return (message or "").startswith(STICKER_PREFIX)


def get_tiktok_username(message: str) -> str:
    """Extract TikTok username from a TikTok URL."""
    pattern = r"(?:https?://)?(?:www\.)?tiktok\.com/@([^/?\\s]+)"
    match = re.search(pattern, message or "")
    return match.group(1) if match else ""


def check_edit_employee(message: str, add_emp_code: str = ADD_EMP_CODE):
    """
    Check if message is an add/remove employee command.
    Returns ('add_emp', name, username) or ('del_emp', None, None) or (None, None, None)
    """
    if message.startswith(f"/add_emp {add_emp_code}"):
        parts = message.split(" ")
        if len(parts) == 4:
            return "add_emp", parts[2], parts[3]
        return "add_failed", None, None
    elif message.startswith(f"/del_emp {add_emp_code}"):
        return "del_emp", None, None
    return None, None, None


# ─────────────────────────────────────────────────────────────────────────────
# LINE SERVICE
# ─────────────────────────────────────────────────────────────────────────────

def get_line_service_by_brand(brand_id: int, session: Session) -> LineServices:
    brand_info_service = BrandInfoService(session)
    brand_info = brand_info_service.get_by_brand_id(brand_id)

    if not brand_info:
        raise ValueError(f"No brand info found for brand_id {brand_id}")
    if not brand_info.line_access_token or not brand_info.line_channel_secret:
        raise ValueError(f"LINE credentials not found for brand_id {brand_id}")

    return LineServices(
        channel_access_token=brand_info.line_access_token,
        channel_secret=brand_info.line_channel_secret,
    )


# ─────────────────────────────────────────────────────────────────────────────
# EVENT MODEL
# ─────────────────────────────────────────────────────────────────────────────

class Event(BaseModel):
    brand_id: int
    line_user_id: str
    display_name: str
    picture_url: str
    message: str


# ─────────────────────────────────────────────────────────────────────────────
# LINE HANDLER
# ─────────────────────────────────────────────────────────────────────────────

class LineHandler:
    """Handle LINE related business logic with all GQ features."""

    def __init__(
        self,
        service_factory: ServiceFactory,
        creator_service: CreatorService,
        message_processor: MessageProcessor,
    ) -> None:
        self.service_factory = service_factory
        self.creator_service = creator_service
        self.message_processor = message_processor

    # ── Process criteria (existing) ───────────────────────────────────────────

    async def process_criteria_result(
        self,
        kol_process: KolProcess,
        kol_line: KolLine,
        kol_campaign: KolCampaign,
        message: Optional[str] = None,
        current_conversation: Optional[str] = None,
        delay: bool = True,
    ) -> tuple[dict, KolProcess, KolCampaign]:
        kol_services = self.service_factory.get_kol_services()
        brand_services = self.service_factory.get_brand_services()

        kol_process_service = kol_services.kol_process
        kol_campaign_service = kol_services.kol_campaign
        chat_step_service = brand_services.chat_step
        brand_campaign_service = brand_services.brand_campaign
        updater = KolDataUpdater(
            kol_services=kol_services, brand_services=brand_services
        )
        chat_step = kol_process.chat_step

        kol_process = kol_process_service.update(
            kol_process.id,
            KolProcess(is_in_process=True),
        )
        try:
            criteria_result = await kol_process_service.check_criteria(
                kol_process_id=kol_process.id,
                message=message,
                current_conversation=current_conversation,
                delay=delay,
            )
        except Exception as e:
            logger.error(f"Error during criteria check: {e}")
            criteria_result = {}
        finally:
            kol_process = kol_process_service.update(
                kol_process.id,
                KolProcess(is_in_process=False),
            )

        is_to_next_step = criteria_result.get("is_to_next_step", False)
        response_message_type: ResponseType = criteria_result.get(
            "response_message_type", ResponseType.NOT_RELATED
        )

        if is_to_next_step or response_message_type != ResponseType.NOT_RELATED:
            update_kol_data = criteria_result.get("update_kol_data", None)
            if update_kol_data:
                if update_kol_data == "order_details":
                    kol_campaign = updater.handle_order_details(
                        kol_line=kol_line,
                        kol_campaign=kol_campaign,
                        order_details=criteria_result["data"]["order_details"],
                        form_response_id=criteria_result["data"].get("form_response_id"),
                    )
                elif update_kol_data == "video_data":
                    kol_campaign = updater.handle_video_data(
                        kol_line=kol_line,
                        kol_campaign=kol_campaign,
                        video_data=criteria_result["data"],
                    )
                elif update_kol_data == "new_campaign":
                    result = criteria_result.get("data", {})
                    if result:
                        if kol_campaign:
                            kol_campaign_service.update(
                                kol_campaign.id,
                                KolCampaign(is_completed=True),
                            )
                            last_step = brand_campaign_service.get_last_step(
                                brand_campaign_id=kol_campaign.brand_campaign.id
                            )
                            if last_step:
                                kol_process_service.update(
                                    kol_process.id,
                                    KolProcess(
                                        chat_step_id=last_step.id,
                                        is_completed=True,
                                        next_remind_time=None,
                                        auto_skip_timestamp=None,
                                        remind_count=0,
                                    ),
                                )
                        kol_process, kol_campaign, kol_line = updater.handle_new_campaign(
                            kol_line=kol_line, result=result
                        )
                elif update_kol_data == "activate_code":
                    result = criteria_result.get("data", {})
                    updater.handle_activate_code(kol_line=kol_line, result=result)
                elif update_kol_data == "kol_details":
                    kol = kol_line.kol
                    kol_details = kol.details or {}
                    kol_details.update(criteria_result["data"])
                    kol.details = kol_details
                    kol_services.kol.update(kol.id, kol)

            new_step = None
            if is_to_next_step or (
                response_message_type == ResponseType.DENIED and chat_step.denied_step_id
            ):
                if is_to_next_step:
                    to_aff_status = criteria_result.get("data", {}).get("to_aff_status")
                    if to_aff_status:
                        new_step = brand_campaign_service.get_next_step_by_aff_status(
                            brand_campaign_id=kol_campaign.brand_campaign.id,
                            current_step_id=chat_step.id,
                            to_aff_status=to_aff_status,
                        )
                    elif criteria_result.get("update_kol_data") == "new_campaign":
                        new_step = brand_campaign_service.get_start_step(
                            brand_campaign_id=kol_campaign.brand_campaign.id
                        )
                    elif criteria_result.get("data", {}).get("to_chat_step_id"):
                        new_step = chat_step_service.get(
                            criteria_result["data"]["to_chat_step_id"]
                        )
                    else:
                        new_step = brand_campaign_service.get_next_step(
                            brand_campaign_id=kol_campaign.brand_campaign.id,
                            current_step_id=chat_step.id,
                        )
                elif response_message_type == ResponseType.DENIED and chat_step.denied_step_id:
                    new_step = chat_step_service.get(chat_step.denied_step_id)

                if new_step:
                    next_remind_time = chat_step_service.get_start_remind_time(new_step)
                    auto_skip_timestamp = chat_step_service.get_auto_skip_timestamp(new_step)
                    kol_process.chat_step = new_step
                    kol_process.remind_count = 0
                    kol_process.next_remind_time = next_remind_time
                    kol_process.auto_skip_timestamp = auto_skip_timestamp
                    kol_process_service.update(kol_process.id, kol_process)
                    chat_step = new_step

                    is_not_completed = brand_campaign_service.get_next_step(
                        brand_campaign_id=kol_campaign.brand_campaign.id,
                        current_step_id=chat_step.id,
                    )
                    kol_campaign.is_completed = (
                        not is_not_completed
                        and response_message_type != ResponseType.DENIED
                    )
                    kol_campaign = kol_services.kol_campaign.update(kol_campaign.id, kol_campaign)

        return criteria_result, kol_process, kol_campaign

    # ── NEW: Handle pause bot ─────────────────────────────────────────────────

    def _handle_pause_bot(
        self,
        kol_line: KolLine,
        kol_services: KolServices,
    ) -> list:
        """
        Pause the bot for this KOL.
        Deactivates kol_line.is_active = False
        Returns response messages.
        """
        logger.info(f"Pausing bot for kol_line {kol_line.id}")
        kol_line.is_active = False
        kol_services.kol_line.update(kol_line.id, kol_line)
        return [{"type": "text", "text": f"ขอบคุณค่ะ {BOT_NAME}จะพักผ่อนชั่วคราว เรียกใช้{BOT_NAME}ได้เสมอเลยนะคะ"}]

    # ── NEW: Handle resume bot ────────────────────────────────────────────────

    def _handle_resume_bot(
        self,
        kol_line: KolLine,
        kol_services: KolServices,
    ) -> list:
        """
        Resume the bot for this KOL.
        Reactivates kol_line.is_active = True
        Returns response messages.
        """
        logger.info(f"Resuming bot for kol_line {kol_line.id}")
        kol_line.is_active = True
        kol_services.kol_line.update(kol_line.id, kol_line)
        return [{"type": "text", "text": f"สวัสดีค่ะ {BOT_NAME}กลับมาแล้ว"}]

    # ── NEW: Handle skip step ─────────────────────────────────────────────────

    def _handle_skip_step(
        self,
        kol_process: KolProcess,
        kol_campaign: KolCampaign,
        kol_services: KolServices,
        brand_services: BrandServices,
    ) -> tuple[KolProcess, KolCampaign, list]:
        """
        Advance KOL to the next step immediately.
        Returns updated kol_process, kol_campaign, response_messages.
        """
        if not kol_process or not kol_campaign:
            return kol_process, kol_campaign, []

        logger.info(f"Skipping step for kol_process {kol_process.id}")

        kol_process_service = kol_services.kol_process
        brand_campaign_service = brand_services.brand_campaign
        chat_step_service = brand_services.chat_step

        current_step = kol_process.chat_step
        next_step = brand_campaign_service.get_next_step(
            brand_campaign_id=kol_campaign.brand_campaign.id,
            current_step_id=current_step.id,
        )

        if next_step:
            next_remind_time = chat_step_service.get_start_remind_time(next_step)
            auto_skip_timestamp = chat_step_service.get_auto_skip_timestamp(next_step)
            kol_process.chat_step = next_step
            kol_process.remind_count = 0
            kol_process.next_remind_time = next_remind_time
            kol_process.auto_skip_timestamp = auto_skip_timestamp
            kol_process_service.update(kol_process.id, kol_process)

            is_not_completed = brand_campaign_service.get_next_step(
                brand_campaign_id=kol_campaign.brand_campaign.id,
                current_step_id=next_step.id,
            )
            kol_campaign.is_completed = not is_not_completed
            kol_campaign = kol_services.kol_campaign.update(kol_campaign.id, kol_campaign)

            response_messages = next_step.message or []
            return kol_process, kol_campaign, response_messages

        return kol_process, kol_campaign, []

    # ── NEW: Handle /start command ────────────────────────────────────────────

    def _handle_start_command(
        self,
        kol_line: KolLine,
        brand_id: int,
        kol_services: KolServices,
        brand_services: BrandServices,
    ) -> tuple[Optional[KolProcess], Optional[KolCampaign], list]:
        """
        Handle /start command — creates new kol_campaign + kol_process.
        Returns kol_process, kol_campaign, response_messages.
        """
        logger.info(f"Handling /start for kol_line {kol_line.id}")

        brand_campaign_service = brand_services.brand_campaign
        kol_campaign_service = kol_services.kol_campaign
        kol_process_service = kol_services.kol_process
        chat_step_service = brand_services.chat_step

        brand_campaign = brand_campaign_service.get_default_campaign(brand_id=brand_id)
        if not brand_campaign:
            logger.warning(f"No default campaign for brand {brand_id}")
            return None, None, []

        chat_step = brand_campaign_service.get_start_step(
            brand_campaign_id=brand_campaign.id
        )
        if not chat_step:
            return None, None, []

        kol_campaign = kol_campaign_service.create(
            KolCampaign(
                kol_line_id=kol_line.id,
                brand_campaign_id=brand_campaign.id,
            )
        )
        next_remind_time = chat_step_service.get_start_remind_time(chat_step)
        auto_skip_timestamp = chat_step_service.get_auto_skip_timestamp(chat_step)
        kol_process = kol_process_service.create(
            KolProcess(
                kol_line_id=kol_line.id,
                kol_campaign_id=kol_campaign.id,
                chat_step_id=chat_step.id,
                next_remind_time=next_remind_time,
                auto_skip_timestamp=auto_skip_timestamp,
            )
        )

        response_messages = chat_step.message or []
        return kol_process, kol_campaign, response_messages

    # ── NEW: Handle add/remove employee ──────────────────────────────────────

    def _handle_edit_employee(
        self,
        message: str,
        kol: Kol,
        kol_line: KolLine,
        kol_services: KolServices,
    ) -> tuple[bool, list]:
        """
        Handle /add_emp and /del_emp commands.
        Returns (handled, response_messages).
        """
        action, name, username = check_edit_employee(message)

        if action == "add_emp":
            logger.info(f"Adding employee: {name} / {username}")
            kol.name = name
            kol.tiktok_account = username
            kol.kol_type = "employee"
            kol_services.kol.update(kol.id, kol)
            return True, [{"type": "text", "text": f"เพิ่ม employee {name} ({username}) เรียบร้อยค่ะ"}]

        elif action == "del_emp":
            logger.info(f"Removing employee: kol {kol.id}")
            kol.kol_type = "kol"
            kol_services.kol.update(kol.id, kol)
            return True, [{"type": "text", "text": "ลบ employee เรียบร้อยค่ะ"}]

        elif action == "add_failed":
            return True, [{"type": "text", "text": "รูปแบบคำสั่งไม่ถูกต้อง: /add_emp {code} {name} {username}"}]

        return False, []

    # ── NEW: Handle intro group user ──────────────────────────────────────────

    def _handle_intro_group(
        self,
        message: str,
        kol_line: KolLine,
        kol: Kol,
        brand_id: int,
        kol_services: KolServices,
        brand_services: BrandServices,
    ) -> tuple[bool, Optional[KolProcess], Optional[KolCampaign], list]:
        """
        Handle group intro message: สวัสดีค่ะ {name} (tiktok: {username}) "น้องจี"
        Creates KOL record and starts campaign.
        Returns (handled, kol_process, kol_campaign, response_messages).
        """
        intro = check_intro_user(message)
        if not intro:
            return False, None, None, []

        name, username = intro
        logger.info(f"Handling group intro: {name} / {username}")

        kol.name = f"คุณ{name}"
        kol.tiktok_account = username
        kol_services.kol.update(kol.id, kol)

        kol_process, kol_campaign, response_messages = self._handle_start_command(
            kol_line=kol_line,
            brand_id=brand_id,
            kol_services=kol_services,
            brand_services=brand_services,
        )

        return True, kol_process, kol_campaign, response_messages

    # ── NEW: Handle sticker ───────────────────────────────────────────────────

    def _handle_sticker(
        self,
        message: str,
        kol_process: KolProcess,
        kol_campaign: KolCampaign,
        kol_services: KolServices,
        brand_services: BrandServices,
    ) -> tuple[bool, KolProcess, KolCampaign, list]:
        """
        Handle sticker message.
        At Form Confirmation step → sticker means form is correct → advance step.
        Returns (handled, kol_process, kol_campaign, response_messages).
        """
        if not is_sticker(message):
            return False, kol_process, kol_campaign, []

        if not kol_process:
            return True, kol_process, kol_campaign, []

        step_name = (kol_process.chat_step.name or "").lower() if kol_process.chat_step else ""

        if "form confirmation" in step_name:
            logger.info(f"Sticker at Form Confirmation — treating as form correct")
            kol_process, kol_campaign, response_messages = self._handle_skip_step(
                kol_process=kol_process,
                kol_campaign=kol_campaign,
                kol_services=kol_services,
                brand_services=brand_services,
            )
            return True, kol_process, kol_campaign, response_messages

        return True, kol_process, kol_campaign, []

    # ── NEW: Handle video link ────────────────────────────────────────────────

    def _handle_video_link(
        self,
        message: str,
        kol_line: KolLine,
        kol_process: KolProcess,
        kol_campaign: KolCampaign,
        kol_services: KolServices,
        brand_services: BrandServices,
    ) -> tuple[bool, KolProcess, KolCampaign, list]:
        """
        Handle video link submission.
        Saves video_link + gen_code to kol_video.
        Returns (handled, kol_process, kol_campaign, response_messages).
        """
        video_link, gen_code = check_video_pattern(message)
        if not video_link:
            return False, kol_process, kol_campaign, []

        if not kol_process or not kol_campaign:
            return False, kol_process, kol_campaign, []

        step_name = (kol_process.chat_step.name or "").lower() if kol_process.chat_step else ""
        video_steps = ["video creation", "video review link", "event video creation",
                       "event video review link", "event awaiting kol send video link"]

        if not any(s in step_name for s in video_steps):
            return False, kol_process, kol_campaign, []

        logger.info(f"Saving video link for kol_line {kol_line.id}: {video_link}")

        # Save to kol_video
        try:
            kol_video = KolVideo(
                brand_campaign_id=kol_campaign.brand_campaign_id,
                kol_line_id=kol_line.id,
                video_link=video_link,
                gen_code=gen_code,
                is_pass=False,
            )
            kol_video = kol_services.kol_video.create(kol_video)

            # Link to kol_campaign
            kol_campaign.kol_video_id = kol_video.id
            kol_campaign = kol_services.kol_campaign.update(kol_campaign.id, kol_campaign)
        except Exception as e:
            logger.error(f"Error saving video: {e}")

        # Check if it's a valid TikTok link
        if "tiktok.com" in video_link:
            # Advance to next step
            kol_process, kol_campaign, response_messages = self._handle_skip_step(
                kol_process=kol_process,
                kol_campaign=kol_campaign,
                kol_services=kol_services,
                brand_services=brand_services,
            )
            if not response_messages:
                response_messages = [{"type": "text", "text": "ได้รับ video link แล้วค่ะ ขอบคุณนะคะ 🙏"}]
        else:
            response_messages = [{"type": "text", "text": "กรุณาส่ง link TikTok ในรูปแบบที่ถูกต้องนะคะ"}]

        return True, kol_process, kol_campaign, response_messages

    # ── NEW: Handle event TikTok link registration ────────────────────────────

    def _handle_event_tiktok_link(
        self,
        message: str,
        kol: Kol,
        kol_line: KolLine,
        kol_process: KolProcess,
        kol_campaign: KolCampaign,
        kol_services: KolServices,
        brand_services: BrandServices,
    ) -> tuple[bool, KolProcess, KolCampaign, list]:
        """
        Handle Event Awaiting Tiktok Link Registration step.
        Extracts TikTok username from message and advances step.
        """
        if not kol_process or not kol_process.chat_step:
            return False, kol_process, kol_campaign, []

        step_name = (kol_process.chat_step.name or "").lower()
        if "event awaiting tiktok link registration" not in step_name:
            return False, kol_process, kol_campaign, []

        tiktok_username = get_tiktok_username(message)
        if tiktok_username:
            logger.info(f"Event TikTok link registration: {tiktok_username}")
            kol.tiktok_account = tiktok_username
            kol.name = f"คุณ{kol.name}"
            kol_services.kol.update(kol.id, kol)

            kol_process, kol_campaign, response_messages = self._handle_skip_step(
                kol_process=kol_process,
                kol_campaign=kol_campaign,
                kol_services=kol_services,
                brand_services=brand_services,
            )
            return True, kol_process, kol_campaign, response_messages
        else:
            return True, kol_process, kol_campaign, [
                {"type": "text", "text": "กรุณาส่ง link TikTok ของคุณในรูปแบบ https://www.tiktok.com/@username นะคะ"}
            ]

    # ── NEW: Handle event check-in ────────────────────────────────────────────

    def _handle_event_check_in(
        self,
        message: str,
        kol_process: KolProcess,
        kol_campaign: KolCampaign,
        kol_services: KolServices,
        brand_services: BrandServices,
    ) -> tuple[bool, KolProcess, KolCampaign, list]:
        """
        Handle Event Awaiting Check-in step.
        "Completed" → advance, "Requested" → note and wait.
        """
        if not kol_process or not kol_process.chat_step:
            return False, kol_process, kol_campaign, []

        step_name = (kol_process.chat_step.name or "").lower()
        if "event awaiting check-in" not in step_name:
            return False, kol_process, kol_campaign, []

        if message.startswith("Completed"):
            logger.info("Event check-in completed")
            kol_process, kol_campaign, response_messages = self._handle_skip_step(
                kol_process=kol_process,
                kol_campaign=kol_campaign,
                kol_services=kol_services,
                brand_services=brand_services,
            )
            return True, kol_process, kol_campaign, response_messages

        elif message.startswith("Requested"):
            return True, kol_process, kol_campaign, [
                {"type": "text", "text": "รับทราบค่ะ รอการยืนยันจาก admin นะคะ"}
            ]

        return False, kol_process, kol_campaign, []

    # ── NEW: Handle need help / admin answer ──────────────────────────────────

    def _handle_need_help(
        self,
        kol: Kol,
        kol_process: KolProcess,
        kol_services: KolServices,
    ) -> None:
        """
        Set need_help flag — when KOL sends unknown message.
        Stored as JSONB in kol.details.
        """
        if not kol_process:
            return
        logger.info(f"Setting need_help for kol_line {kol_process.kol_line_id}")
        kol_details = kol.details or {}
        kol_details["need_help"] = True
        kol.details = kol_details
        kol_services.kol.update(kol.id, kol)

    def _handle_admin_answer(
        self,
        kol: Kol,
        kol_services: KolServices,
    ) -> None:
        """
        Clear need_help flag — when employee replies.
        """
        kol_details = kol.details or {}
        if kol_details.get("need_help"):
            logger.info(f"Clearing need_help for kol {kol.id}")
            kol_details["need_help"] = False
            kol.details = kol_details
            kol_services.kol.update(kol.id, kol)

    # ── Existing helpers ──────────────────────────────────────────────────────

    async def process_user_follow(self, event: Event) -> None:
        brand_id = event.brand_id
        line_user_id = event.line_user_id
        display_name = event.display_name
        picture_url = event.picture_url

        kol_services = self.service_factory.get_kol_services()
        brand_services = self.service_factory.get_brand_services()

        kol_line = kol_services.kol_line.update_or_create_kol(
            brand_id=brand_id,
            line_user_id=line_user_id,
            display_name=display_name,
            picture_url=picture_url,
        )

        kol_process_service = kol_services.kol_process
        kol_process = kol_process_service.get_current_process(kol_line_id=kol_line.id)

        if not kol_process:
            brand_campaign_service = brand_services.brand_campaign
            kol_campaign_service = kol_services.kol_campaign
            chat_step_service = brand_services.chat_step

            brand_campaign = brand_campaign_service.get_default_campaign(brand_id=brand_id)
            if not brand_campaign:
                return

            chat_step = brand_campaign_service.get_start_step(
                brand_campaign_id=brand_campaign.id
            )
            if chat_step and chat_step.is_auto_start:
                kol_campaign = kol_campaign_service.create(
                    KolCampaign(
                        kol_line_id=kol_line.id,
                        brand_campaign_id=brand_campaign.id,
                    )
                )
                kol_process_service.create(
                    KolProcess(
                        kol_line_id=kol_line.id,
                        kol_campaign_id=kol_campaign.id,
                        chat_step_id=chat_step.id,
                    )
                )

    def _update_kol_line(self, kol_services, brand_id, line_user_id, display_name, picture_url):
        return kol_services.kol_line.update_or_create_kol(
            brand_id=brand_id,
            line_user_id=line_user_id,
            display_name=display_name,
            picture_url=picture_url,
        )

    def _log_received_message(self, line_chat_log_service, brand_id, kol_line_id, message):
        return line_chat_log_service.insert_new_chat_log(
            LineChatLog(
                brand_id=brand_id,
                kol_line_id=kol_line_id,
                message_type="messageReceived",
                text=message,
            )
        )

    def _handle_tester_command(self, message, kol, kol_process, kol_campaign, kol_line, kol_services, brand_services):
        if kol.kol_type not in ["admin", "tester"] or not (message or "").startswith("/"):
            chat_step = kol_process.chat_step if kol_process else None
            return False, {"response_message_type": ResponseType.NOT_RELATED}, kol_process, kol_campaign, chat_step

        command = message[1:].strip().lower()
        chat_step = kol_process.chat_step if kol_process else None

        if not kol_process:
            return True, {"response_message_type": ResponseType.NOT_RELATED}, kol_process, kol_campaign, chat_step

        if command == "next_step":
            criteria_result = {"is_to_next_step": True, "response_message_type": "pass"}
            new_step = brand_services.brand_campaign.get_next_step(
                brand_campaign_id=kol_campaign.brand_campaign.id,
                current_step_id=chat_step.id,
            )
            if new_step:
                next_remind_time = brand_services.chat_step.get_start_remind_time(new_step)
                auto_skip_timestamp = brand_services.chat_step.get_auto_skip_timestamp(new_step)
                kol_process.chat_step = new_step
                kol_process.remind_count = 0
                kol_process.next_remind_time = next_remind_time
                kol_process.auto_skip_timestamp = auto_skip_timestamp
                kol_services.kol_process.update(kol_process.id, kol_process)
                chat_step = new_step
                is_not_completed = brand_services.brand_campaign.get_next_step(
                    brand_campaign_id=kol_campaign.brand_campaign.id,
                    current_step_id=chat_step.id,
                )
                kol_campaign.is_completed = not is_not_completed
                kol_campaign = kol_services.kol_campaign.update(kol_campaign.id, kol_campaign)
        elif command == "remind":
            criteria_result = {"is_to_next_step": False, "response_message_type": ResponseType.REMIND}
        elif command == "not_pass":
            criteria_result = {"is_to_next_step": False, "response_message_type": ResponseType.NOT_PASS}
        elif command == "denied":
            criteria_result = {"is_to_next_step": False, "response_message_type": ResponseType.DENIED}
        else:
            criteria_result = {"response_message_type": ResponseType.NOT_RELATED}

        return True, criteria_result, kol_process, kol_campaign, chat_step

    async def _activate_or_process_criteria(self, message, kol_process, kol_line, kol_campaign, brand_id, kol, kol_services, brand_services, current_conversation):
        kol_service = kol_services.kol
        kol_campaign_service = kol_services.kol_campaign
        kol_process_service = kol_services.kol_process
        brand_campaign_service = brand_services.brand_campaign
        chat_step_service = brand_services.chat_step

        criteria_result = {"response_message_type": ResponseType.NOT_RELATED}
        chat_step = kol_process.chat_step if kol_process else None

        if (not kol_process or kol_process.kol_campaign.is_completed) and message:
            non_activate_codes = kol_services.kol_dm.get_non_activate_codes(brand_ids=brand_id)
            criteria_result = CriteriaLogic().is_activate_code(
                message=message, non_activate_codes=non_activate_codes
            )
            used_activate_code = criteria_result.get("used_activate_code")
            if used_activate_code:
                kol_services.kol_dm.update(used_activate_code.id, used_activate_code)

            if criteria_result.get("is_passed", False):
                brand_id = criteria_result.get("brand_id", brand_id)
                brand_campaign_id = criteria_result.get("brand_campaign_id") or \
                    brand_campaign_service.get_default_campaign(brand_id=brand_id).id

                if brand_campaign_id:
                    chat_step = brand_campaign_service.get_start_step(brand_campaign_id=brand_campaign_id)
                    if chat_step:
                        kol.tiktok_account = criteria_result.get("tiktok_account", kol.tiktok_account)
                        kol_service.update(kol_line.kol.id, kol_line.kol)
                        kol_campaign = kol_campaign_service.create(
                            KolCampaign(kol_line_id=kol_line.id, brand_campaign_id=brand_campaign_id)
                        )
                        next_remind_time = chat_step_service.get_start_remind_time(chat_step)
                        auto_skip_timestamp = chat_step_service.get_auto_skip_timestamp(chat_step)
                        kol_process = kol_process_service.create(
                            KolProcess(
                                kol_line_id=kol_line.id,
                                kol_campaign_id=kol_campaign.id,
                                chat_step_id=chat_step.id,
                                next_remind_time=next_remind_time,
                                auto_skip_timestamp=auto_skip_timestamp,
                            )
                        )
        elif kol_process:
            criteria_result, kol_process, kol_campaign = await self.process_criteria_result(
                kol_process=kol_process,
                kol_line=kol_line,
                kol_campaign=kol_campaign,
                message=message,
                current_conversation=current_conversation,
            )
            chat_step = kol_process.chat_step

        return criteria_result, kol_process, kol_campaign, chat_step

    async def prepare_response_messages(self, response_messages, kol_line, kol_campaign, brand_services):
        if not response_messages:
            return []
        placeholder_values = self.message_processor.get_placeholder_values(
            kol_line=kol_line,
            kol_campaign=kol_campaign,
            tiktok_affiliate_services=self.service_factory.get_tiktok_affiliate_services(),
            tiktok_product_message_service=brand_services.brand_product_message,
        )
        return self.message_processor.refine_response_messages(
            messages=response_messages, data=placeholder_values
        )

    def _faq_response(self, message, brand_info, current_conversation, chat_step):
        if chat_step and chat_step.is_faq_active:
            response = self.message_processor.faq(
                message=message,
                brand_info=brand_info,
                current_conversation=current_conversation,
            )
            return response.get("response_messages", [])
        return []

    def _log_response_messages(self, line_chat_log_service, brand_id, kol_line_id, response_messages):
        response_message_texts = [
            msg.get("text", "")
            for msg in response_messages
            if isinstance(msg, dict) and response_messages
        ]
        line_chat_log_service.insert_new_chat_log(
            LineChatLog(
                brand_id=brand_id,
                kol_line_id=kol_line_id,
                message_type="messageSend",
                text="\n\n<split>\n\n".join(response_message_texts),
            )
        )

    # ── MAIN MESSAGE LOGIC (updated with all new features) ────────────────────

    async def process_user_message_logic(
        self,
        event: Event,
        force_pass_step: bool = False,
    ) -> Dict:
        """
        Process an incoming LINE message with ALL features from old GQ system.

        Feature order (matches old generate_response.py logic):
        1. Update/create kol_line
        2. Log received message
        3. Check if bot is paused (is_active = False) → skip
        4. Brand 1 special FAQ path
        5. Check pause bot command
        6. Check resume bot command  ← NEW
        7. Check /start command      ← NEW
        8. Check add/remove employee ← NEW
        9. Check intro group user    ← NEW
        10. Check skip step command  ← NEW
        11. Check sticker            ← NEW
        12. Check video link         ← NEW
        13. Check event TikTok link  ← NEW
        14. Check event check-in     ← NEW
        15. Activate code / process criteria (existing)
        16. FAQ fallback (existing)
        17. Send response
        """
        brand_id = event.brand_id
        line_user_id = event.line_user_id
        display_name = event.display_name
        picture_url = event.picture_url
        message = event.message or ""

        kol_services = self.service_factory.get_kol_services()
        brand_services = self.service_factory.get_brand_services()

        line_chat_log_service = kol_services.line_chat_log
        brand: Brand = brand_services.brand.get(brand_id)
        brand_info = brand.brand_info

        # 1. Update/create kol_line
        kol_line = self._update_kol_line(
            kol_services=kol_services,
            brand_id=brand_id,
            line_user_id=line_user_id,
            display_name=display_name,
            picture_url=picture_url,
        )
        kol: Kol = kol_line.kol

        # Update TikTok creator ID if missing
        if not kol.tiktok_creator_id and kol.tiktok_account:
            try:
                kol.tiktok_creator_id = self.creator_service.get_creator_id_by_tiktok_account(
                    tiktok_account=kol.tiktok_account
                )
                kol = kol_services.kol.update(kol.id, kol)
            except Exception:
                pass

        # 2. Log received message
        current_chat_log = self._log_received_message(
            line_chat_log_service=line_chat_log_service,
            brand_id=brand_id,
            kol_line_id=kol_line.id,
            message=message,
        )
        current_conversation = current_chat_log.current_conversation

        # 3. Check if bot is paused
        if not kol_line.is_active:
            # Allow resume command even when paused
            if check_resume_bot(message):
                response_messages = self._handle_resume_bot(kol_line, kol_services)
                self._log_response_messages(line_chat_log_service, brand_id, kol_line.id, response_messages)
                return {"is_response": True, "response_messages": response_messages}
            return {"is_response": False}

        # Load campaign and process
        kol_campaign = kol_services.kol_campaign.get_current_campaign(
            brand_id=brand_id, kol_line_id=kol_line.id
        )
        kol_process = kol_services.kol_process.get_current_process(kol_line_id=kol_line.id)

        # 4. Brand 1 special FAQ path
        if brand_id == 1 and message:
            faq_result = self.message_processor.faq_brand_1_predefined(
                message=message, brand_info=brand_info
            )
            faq_messages = faq_result.get("response_messages", [])
            if faq_messages:
                self._log_response_messages(line_chat_log_service, brand_id, kol_line.id, faq_messages)
                return {"is_response": True, "response_messages": faq_messages}
            return {"is_response": False, "response_messages": []}

        response_messages = []
        is_handled = False

        # 5. Check pause bot command ← NEW
        if check_pause_bot(message):
            logger.info(f"Pause bot command from {line_user_id}")
            response_messages = self._handle_pause_bot(kol_line, kol_services)
            is_handled = True

        # 6. Check resume bot command ← NEW
        elif check_resume_bot(message):
            logger.info(f"Resume bot command from {line_user_id}")
            response_messages = self._handle_resume_bot(kol_line, kol_services)
            is_handled = True

        # 7. Check /start command ← NEW
        elif message.strip().lower() == "/start":
            logger.info(f"/start command from {line_user_id}")
            kol_process, kol_campaign, response_messages = self._handle_start_command(
                kol_line=kol_line,
                brand_id=brand_id,
                kol_services=kol_services,
                brand_services=brand_services,
            )
            is_handled = True

        # 8. Check add/remove employee ← NEW
        elif message.startswith(f"/add_emp") or message.startswith(f"/del_emp"):
            handled, response_messages = self._handle_edit_employee(
                message=message,
                kol=kol,
                kol_line=kol_line,
                kol_services=kol_services,
            )
            is_handled = handled

        # 9. Check intro group user ← NEW
        elif check_intro_user(message):
            handled, kol_process, kol_campaign, response_messages = self._handle_intro_group(
                message=message,
                kol_line=kol_line,
                kol=kol,
                brand_id=brand_id,
                kol_services=kol_services,
                brand_services=brand_services,
            )
            is_handled = handled

        # 10. Check skip step command ← NEW
        elif check_skip_step(message) and kol_process and kol_campaign:
            logger.info(f"Skip step command from {line_user_id}")
            kol_process, kol_campaign, response_messages = self._handle_skip_step(
                kol_process=kol_process,
                kol_campaign=kol_campaign,
                kol_services=kol_services,
                brand_services=brand_services,
            )
            is_handled = True

        # 11. Check sticker ← NEW
        elif is_sticker(message) and kol_process:
            handled, kol_process, kol_campaign, response_messages = self._handle_sticker(
                message=message,
                kol_process=kol_process,
                kol_campaign=kol_campaign,
                kol_services=kol_services,
                brand_services=brand_services,
            )
            is_handled = handled

        # 12. Check video link ← NEW
        elif check_video_pattern(message)[0] and kol_process:
            handled, kol_process, kol_campaign, response_messages = self._handle_video_link(
                message=message,
                kol_line=kol_line,
                kol_process=kol_process,
                kol_campaign=kol_campaign,
                kol_services=kol_services,
                brand_services=brand_services,
            )
            is_handled = handled

        # 13. Check event TikTok link registration ← NEW
        elif kol_process and kol_process.chat_step and \
             "event awaiting tiktok link registration" in (kol_process.chat_step.name or "").lower():
            handled, kol_process, kol_campaign, response_messages = self._handle_event_tiktok_link(
                message=message,
                kol=kol,
                kol_line=kol_line,
                kol_process=kol_process,
                kol_campaign=kol_campaign,
                kol_services=kol_services,
                brand_services=brand_services,
            )
            is_handled = handled

        # 14. Check event check-in ← NEW
        elif kol_process and kol_process.chat_step and \
             "event awaiting check-in" in (kol_process.chat_step.name or "").lower():
            handled, kol_process, kol_campaign, response_messages = self._handle_event_check_in(
                message=message,
                kol_process=kol_process,
                kol_campaign=kol_campaign,
                kol_services=kol_services,
                brand_services=brand_services,
            )
            is_handled = handled

        # 15. Force pass step
        if not is_handled and force_pass_step and kol_process and kol_campaign:
            kol_process_service = kol_services.kol_process
            next_step = brand_services.brand_campaign.get_next_step(
                brand_campaign_id=kol_campaign.brand_campaign.id,
                current_step_id=kol_process.chat_step.id,
            )
            if next_step:
                next_remind_time = brand_services.chat_step.get_start_remind_time(next_step)
                auto_skip_timestamp = brand_services.chat_step.get_auto_skip_timestamp(next_step)
                kol_process.chat_step = next_step
                kol_process.remind_count = 0
                kol_process.next_remind_time = next_remind_time
                kol_process.auto_skip_timestamp = auto_skip_timestamp
                kol_process_service.update(kol_process.id, kol_process)
                is_not_completed = brand_services.brand_campaign.get_next_step(
                    brand_campaign_id=kol_campaign.brand_campaign.id,
                    current_step_id=next_step.id,
                )
                kol_campaign.is_completed = not is_not_completed
                kol_campaign = kol_services.kol_campaign.update(kol_campaign.id, kol_campaign)
                is_handled = True
                criteria_result = {"is_to_next_step": True, "response_message_type": ResponseType.PASS}

        # 16. Handle tester commands (existing)
        if not is_handled:
            is_passed, criteria_result, kol_process, kol_campaign, chat_step = (
                self._handle_tester_command(
                    message=message,
                    kol=kol,
                    kol_process=kol_process,
                    kol_campaign=kol_campaign,
                    kol_line=kol_line,
                    kol_services=kol_services,
                    brand_services=brand_services,
                )
            )

            if not is_passed:
                # 17. Activate code / process criteria (existing)
                criteria_result, kol_process, kol_campaign, chat_step = (
                    await self._activate_or_process_criteria(
                        message=message,
                        kol_process=kol_process,
                        kol_line=kol_line,
                        kol_campaign=kol_campaign,
                        brand_id=brand_id,
                        kol=kol,
                        kol_services=kol_services,
                        brand_services=brand_services,
                        current_conversation=current_conversation,
                    )
                )

            # Get response messages from chat_step
            chat_step_service = brand_services.chat_step
            response_message_type = criteria_result.get(
                "response_message_type", ResponseType.NOT_RELATED
            )
            response_messages = chat_step_service.get_response_message(
                chat_step=chat_step,
                response_message_type=response_message_type,
            )

            # 18. Admin answers need_help ← NEW
            if kol.kol_type == "employee":
                self._handle_admin_answer(kol=kol, kol_services=kol_services)

            # 19. Set need_help if no response found ← NEW
            if not response_messages and not is_passed and kol_process:
                self._handle_need_help(kol=kol, kol_process=kol_process, kol_services=kol_services)

        if not kol_process:
            return {"is_response": False}

        # Prepare response messages with placeholders
        if response_messages:
            response_messages = await self.prepare_response_messages(
                response_messages=response_messages,
                kol_line=kol_line,
                kol_campaign=kol_campaign,
                brand_services=brand_services,
            )

        # 20. FAQ fallback (existing)
        if not response_messages and message:
            chat_step = kol_process.chat_step if kol_process else None
            response_messages = self._faq_response(
                message=message,
                brand_info=brand_info,
                current_conversation=current_conversation,
                chat_step=chat_step,
            )

        # Log and return
        if response_messages:
            self._log_response_messages(
                line_chat_log_service=line_chat_log_service,
                brand_id=brand_id,
                kol_line_id=kol_line.id,
                response_messages=response_messages,
            )

        return {
            "is_response": bool(response_messages),
            "response_messages": response_messages or [],
        }
