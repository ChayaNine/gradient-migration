# services/brand_service.py
import pandas as pd
import random
from fastapi import Depends
from sqlmodel import Session, delete, select
from dataclasses import dataclass
from typing import Optional, Literal
from datetime import datetime

from app.services.base import BaseService
from app.models import (
    Brand,
    BrandInfo,
    BrandFAQPrompt,
    TikTokProductMessage,
    BrandCampaign,
    BrandCampaignChatStep,
    ChatStep,
    FormResponse,
    LineChatStep,
    VideoFormResponse,
)
from app.core.database import get_session
from app.utils.time_operations import get_current_datetime, get_next_datetime
from app.utils.external_services.google_sheet_services import GoogleSheetServices
from app.services.criteria_checks import ResponseType

from app.utils import logger


class ChatStepService(BaseService):
    def __init__(self, session: Session):
        super().__init__(ChatStep, session)

    def get_response_message(
        self,
        chat_step: ChatStep,
        response_message_type: Optional[
            Literal["start", "not_pass", "remind", "denied"]
        ],
    ) -> str:
        """
        Get the response message based on the response type.
        """

        if not chat_step:
            logger.warning("Chat step is None, cannot get response message.")
            return None

        # logger.info(
        #     f"Getting response message for chat step ID {chat_step.id} with response type {response_message_type}"
        # )

        if response_message_type == ResponseType.PASS:
            return chat_step.message
        elif response_message_type == ResponseType.NOT_PASS:
            return chat_step.not_pass_message
        elif response_message_type == ResponseType.REMIND:
            remind_messages = chat_step.remind_message
            remind_message = random.choice(remind_messages)
            return remind_message
        elif response_message_type == ResponseType.DENIED:
            return chat_step.denied_message
        elif not response_message_type:
            # logger.info(
            #     f"No response message type provided for chat step ID {chat_step.id}, returning None."
            # )
            return None
        else:
            raise ValueError("Invalid response message type.")

    def get_start_remind_time(self, chat_step: ChatStep) -> Optional[datetime]:
        """
        Get the start remind time for the chat step.
        """
        # Implement logic to determine the start remind time.
        if chat_step.remind_start is not None and chat_step.remind_start != 0:
            return get_next_datetime(chat_step.remind_start)
        return None

    def get_next_remind_time(self, chat_step: ChatStep) -> Optional[datetime]:
        """
        Get the next remind time based on the chat step and remind count.
        """
        # Implement logic to calculate the next remind time based on the chat step and remind count.
        if chat_step.remind_interval and chat_step.remind_interval != 0:
            return get_next_datetime(chat_step.remind_interval)
        return None

    def get_auto_skip_timestamp(self, chat_step: ChatStep) -> Optional[datetime]:
        """
        Get the auto skip timestamp based on the chat step's auto skip after duration.
        """
        if chat_step.auto_skip_after and chat_step.auto_skip_after != 0:
            return get_next_datetime(chat_step.auto_skip_after)
        return None

    def get_auto_start_step(self, brand_id: int) -> Optional[ChatStep]:
        """
        Get the auto start step for a specific brand.
        """
        # Implement the logic to get the auto start step for a brand
        auto_start_step = self.session.exec(
            select(ChatStep).where(
                ChatStep.brand_id == brand_id, ChatStep.is_auto_start == True
            )
        ).first()

        return auto_start_step if auto_start_step else None


class FormResponseService(BaseService):
    def __init__(self, session: Session):
        super().__init__(FormResponse, session)

    def get_form_response_column_names(self, form_response: FormResponse) -> list:
        """
        Get the column names of the form response.
        """

        sheet = GoogleSheetServices()
        df = sheet.read_df(form_response.url)
        columns = list(df.columns)

        return columns

    def get_default_columns_for_send(self, form_response: FormResponse) -> dict:
        """
        Get the default columns for sending in the form response.
        """
        # Implement logic to get default columns for sending
        default_columns_for_send = [(col, col) for col in form_response.columns or []]

        return default_columns_for_send

    def find_match_row(
        self, form_response: FormResponse, match_criteria: dict, update: bool = True
    ) -> pd.DataFrame:
        """
        Progressively apply filters until only one row (or none) remains.
        Returns a DataFrame with at most one row.
        """
        response = form_response.response or []
        df = pd.DataFrame(response)
        if df.empty or not match_criteria:
            return None

        # Helpers: normalization for column names and values
        import re

        def normalize_col(s: str) -> str:
            try:
                s2 = str(s).lower().strip()
                # remove punctuation except @ and / and _ and -
                s2 = re.sub(r"[^0-9a-z@/_\-]+", " ", s2)
                s2 = re.sub(r"\s+", " ", s2).strip()
                return s2
            except Exception:
                return str(s)

        def normalize_val(s: str) -> str:
            try:
                s2 = str(s).lower().strip()
                # collapse whitespace and remove common trailing punctuation
                s2 = re.sub(r"\s+", " ", s2)
                s2 = s2.strip(" \t\n\r;:,.\'")
                return s2
            except Exception:
                return str(s)

        def extract_tiktok_username(s: str) -> Optional[str]:
            """
            Extract a TikTok username from a full URL or @username string.
            Returns the username (without @) or None if not detected.
            Examples:
              - 'www.tiktok.com/@nutchapolkit' -> 'nutchapolkit'
              - '@nutchapolkit' -> 'nutchapolkit'
              - 'https://tiktok.com/@user?lang=en' -> 'user'
            """
            try:
                if not s:
                    return None
                s2 = str(s).strip()
                # leading @ username
                if s2.startswith("@"):
                    return s2[1:].strip().lower()

                # try to parse typical tiktok url patterns
                # remove protocol
                s3 = re.sub(r"^https?:\\/\\/", "", s2, flags=re.IGNORECASE)
                # find @username in the path
                m = re.search(r"@([A-Za-z0-9._-]+)", s3)
                if m:
                    return m.group(1).lower()

                return None
            except Exception:
                return None

        # Build normalized column name map
        norm_col_map = {}
        for c in df.columns:
            norm_col_map[normalize_col(c)] = c

        logger.debug("find_match_row: norm_col_map=%s", norm_col_map)

        # Attempt to map each criteria key to a dataframe column
        mapped_criteria = []  # list of tuples (col, original_key, target_value)

        for key, val in match_criteria.items():
            nk = normalize_col(key)
            if nk in norm_col_map:
                mapped_criteria.append((norm_col_map[nk], key, val))
                continue

            # try contains match on normalized column names
            found = False
            for ncol, real_col in norm_col_map.items():
                if nk in ncol or ncol in nk:
                    mapped_criteria.append((real_col, key, val))
                    found = True
                    break
            if not found:
                # not mapped; we'll attempt permissive search across all columns
                mapped_criteria.append((None, key, val))

        logger.debug("find_match_row: mapped_criteria=%s", [(m[0], m[1]) for m in mapped_criteria])

        # Apply filters progressively
        working_df = df.copy()

        for col, orig_key, target in mapped_criteria:
            target_norm = normalize_val(target)
            target_username = extract_tiktok_username(target)

            if col:
                # normalize column values and compare (contains or equality)
                try:
                    series = working_df[col].astype(str).fillna("")

                    # If the target looks like a TikTok username or URL, try username-only matching
                    if target_username:
                        def cell_matches_username(x):
                            try:
                                x_un = extract_tiktok_username(x)
                                if x_un:
                                    return x_un == target_username
                                # fallback to normalized contains if no username in cell
                                return target_username in normalize_val(x)
                            except Exception:
                                return False

                        mask = series.apply(cell_matches_username)
                    else:
                        mask = series.apply(lambda x: target_norm in normalize_val(x) or normalize_val(x) == target_norm)
                except Exception:
                    mask = working_df[col].astype(str).str.lower() == str(target).lower()
            else:
                # permissive search across all columns: any cell contains the normalized target
                def row_has_target(row):
                    try:
                        for v in row.values:
                            if isinstance(v, (str, int, float)):
                                # If the target is a TikTok url/@username, try username-only matching
                                if target_username:
                                    v_un = extract_tiktok_username(v)
                                    if v_un and v_un == target_username:
                                        return True
                                    # fallback to normalized contains
                                    if target_username in normalize_val(v):
                                        return True
                                else:
                                    if target_norm in normalize_val(v):
                                        return True
                        return False
                    except Exception:
                        return False

                mask = working_df.apply(row_has_target, axis=1)

            working_df = working_df[mask]
            logger.debug("find_match_row: after applying key=%s mapped_col=%s remaining=%s", orig_key, col, len(working_df))

            if len(working_df) <= 1:
                break

        if len(working_df) == 0:
            return None

        matched_row = working_df.iloc[0].to_dict()

        # sanitize matched_row values to basic python types/strings for downstream logic
        sanitized = {k: (None if pd.isna(v) else (v if isinstance(v, (str, int, float, bool)) else str(v))) for k, v in matched_row.items()}

        logger.debug("find_match_row: matched_row keys=%s", list(sanitized.keys()))

        return sanitized


class VideoFormResponseService(BaseService):
    def __init__(self, session: Session):
        super().__init__(VideoFormResponse, session)


class BrandService(BaseService):
    def __init__(self, session: Session):
        super().__init__(Brand, session)


class BrandInfoService(BaseService):
    def __init__(self, session: Session):
        super().__init__(BrandInfo, session)

    def get_by_brand_id(self, brand_id: int) -> Optional[BrandInfo]:
        return self.session.exec(
            select(BrandInfo).where(BrandInfo.brand_id == brand_id)
        ).first()


class BrandFAQPromptService(BaseService):
    def __init__(self, session: Session):
        super().__init__(BrandFAQPrompt, session)

    def get_brand_faq_prompt_by_brand_id(self, brand_id: int) -> str:
        """
        Get the FAQ prompt for a specific brand.
        """
        faq_prompt = self.session.exec(
            select(BrandFAQPrompt).where(BrandFAQPrompt.brand_id == brand_id)
        ).first()

        return faq_prompt.prompt if faq_prompt else ""


class TikTokProductMessageService(BaseService):
    def __init__(self, session: Session):
        super().__init__(TikTokProductMessage, session)

    def get_product_message_by_tiktok_product_id(
        self, tiktok_product_id: str
    ) -> TikTokProductMessage:
        """
        Get the product message by TikTok product ID.
        """
        product_message = self.session.exec(
            select(TikTokProductMessage).where(
                TikTokProductMessage.tiktok_product_id == tiktok_product_id
            )
        ).first()

        return product_message if product_message else None


class BrandCampaignService(BaseService):
    def __init__(self, session: Session):
        super().__init__(BrandCampaign, session)

    def get_default_campaign(self, brand_id: int) -> Optional[BrandCampaign]:
        """
        Get the default campaign for a brand.
        """
        # Implement the logic to get the default campaign for a brand
        default_campaign = self.session.exec(
            select(BrandCampaign).where(
                BrandCampaign.brand_id == brand_id, BrandCampaign.is_default == True
            )
        ).first()

        return default_campaign if default_campaign else None

    def get_start_step(self, brand_campaign_id: int) -> Optional[ChatStep]:
        """
        Get the start step of a campaign.
        """
        # Implement the logic to get the start step of a campaign

        brand_campaign_chat_step = self.session.exec(
            select(BrandCampaignChatStep)
            .where(BrandCampaignChatStep.brand_campaign_id == brand_campaign_id)
            .order_by(BrandCampaignChatStep.step_order.asc())
        ).first()

        return brand_campaign_chat_step.chat_step if brand_campaign_chat_step else None

    def get_next_step(
        self, brand_campaign_id: int, current_step_id: int
    ) -> Optional[ChatStep]:
        """
        Get the next step of a campaign.
        """
        # Find the current step's order
        current_brand_campaign_chat_step = self.session.exec(
            select(BrandCampaignChatStep).where(
                BrandCampaignChatStep.brand_campaign_id == brand_campaign_id,
                BrandCampaignChatStep.chat_step_id == current_step_id,
            )
        ).first()

        if not current_brand_campaign_chat_step:
            return None

        # Find the next step with a higher step_order
        next_brand_campaign_chat_step = self.session.exec(
            select(BrandCampaignChatStep)
            .where(
                BrandCampaignChatStep.brand_campaign_id == brand_campaign_id,
                BrandCampaignChatStep.step_order
                > current_brand_campaign_chat_step.step_order,
            )
            .order_by(BrandCampaignChatStep.step_order.asc())
        ).first()

        return (
            next_brand_campaign_chat_step.chat_step
            if next_brand_campaign_chat_step
            else None
        )

    def get_last_step(
        self, brand_campaign_id: int
    ):
        """
        Get the last step of a campaign.
        """
        # Find the last step based on the highest step_order
        last_brand_campaign_chat_step = self.session.exec(
            select(BrandCampaignChatStep)
            .where(BrandCampaignChatStep.brand_campaign_id == brand_campaign_id)
            .order_by(BrandCampaignChatStep.step_order.desc())
        ).first()

        return (
            last_brand_campaign_chat_step.chat_step
            if last_brand_campaign_chat_step
            else None
        )

    def get_next_step_by_aff_status(
        self, brand_campaign_id: int, current_step_id: int, aff_status: str
    ) -> Optional[ChatStep]:
        """
        Get the next step of a campaign based on affiliate status.
        """
        # Find the current step's order
        current_brand_campaign_chat_step = self.session.exec(
            select(BrandCampaignChatStep).where(
                BrandCampaignChatStep.brand_campaign_id == brand_campaign_id,
                BrandCampaignChatStep.chat_step_id == current_step_id,
            )
        ).first()

        if not current_brand_campaign_chat_step:
            return None

        # Find the next step with a higher step_order and matching aff_status
        next_brand_campaign_chat_step = self.session.exec(
            select(BrandCampaignChatStep)
            .where(
                BrandCampaignChatStep.brand_campaign_id == brand_campaign_id,
                BrandCampaignChatStep.step_order
                > current_brand_campaign_chat_step.step_order,
                BrandCampaignChatStep.chat_step.has(check_before_pass=aff_status),
            )
            .order_by(BrandCampaignChatStep.step_order.asc())
        ).first()

        found_chat_step = (
            next_brand_campaign_chat_step.chat_step
            if next_brand_campaign_chat_step
            else None
        )

        if not found_chat_step:
            return None
        else:
            return self.get_next_step_by_aff_status(
                brand_campaign_id, found_chat_step.id, aff_status
            )


class BrandCampaignChatStepService(BaseService):
    def __init__(self, session: Session):
        super().__init__(BrandCampaignChatStep, session)

    def remove_all_steps_by_campaign_id(self, campaign_id: int):
        """
        Remove all chat steps associated with a specific campaign.
        """
        self.session.exec(
            delete(BrandCampaignChatStep).where(
                BrandCampaignChatStep.brand_campaign_id == campaign_id
            )
        )
        self.session.commit()


class LineChatStepService(BaseService):
    def __init__(self, session: Session):
        super().__init__(LineChatStep, session)

    def get_response_message(
        self,
        line_step: LineChatStep,
        response_message_type: Optional[
            Literal["start", "not_pass", "remind", "denied"]
        ],
    ) -> str:
        if response_message_type == ResponseType.PASS:
            return line_step.message
        elif response_message_type == ResponseType.NOT_PASS:
            return line_step.not_pass_message
        elif response_message_type == ResponseType.REMIND:
            return random.choice(line_step.remind_message or [])
        elif response_message_type == ResponseType.DENIED:
            return line_step.denied_message
        return None


# Dependency Injection
def get_chat_step_service(session=Depends(get_session)):
    """
    Dependency to get the ChatStepService instance.
    """
    return ChatStepService(session)


def get_form_response_service(session=Depends(get_session)):
    """
    Dependency to get the FormResponseService instance.
    """
    return FormResponseService(session)


def get_video_form_response_service(
    session: Session = Depends(get_session),
) -> VideoFormResponseService:
    """
    Dependency to get the VideoFormResponseService instance.
    """
    return VideoFormResponseService(session)


def get_brand_service(session: Session = Depends(get_session)) -> BrandService:
    """
    Dependency to get the BrandService instance.
    """
    return BrandService(session)


def get_brand_info_service(session: Session = Depends(get_session)) -> BrandInfoService:
    """
    Dependency to get the BrandInfoService instance.
    """
    return BrandInfoService(session)


def get_brand_faq_prompt_service(
    session: Session = Depends(get_session),
) -> BrandFAQPromptService:
    """
    Dependency to get the BrandFAQPromptService instance.
    """
    return BrandFAQPromptService(session)


def get_brand_product_message_service(
    session: Session = Depends(get_session),
) -> TikTokProductMessageService:
    """
    Dependency to get the TikTokProductMessageService instance.
    """
    return TikTokProductMessageService(session)


def get_brand_Campaign_service(
    session: Session = Depends(get_session),
) -> BrandCampaignService:
    """
    Dependency to get the BrandCampaignService instance.
    """
    return BrandCampaignService(session)


def get_brand_Campaign_chat_step_service(
    session: Session = Depends(get_session),
) -> BrandCampaignChatStepService:
    """
    Dependency to get the BrandCampaignChatStepService instance.
    """
    return BrandCampaignChatStepService(session)


def get_line_chat_step_service(
    session: Session = Depends(get_session),
) -> LineChatStepService:
    """
    Dependency to get the LineChatStepService instance.
    """
    return LineChatStepService(session)


@dataclass
class BrandServices:
    """
    Dataclass to hold all brand-related services.
    """

    chat_step: ChatStepService
    form_response: FormResponseService
    video_form_response: VideoFormResponseService
    brand: BrandService
    brand_info: BrandInfoService
    brand_faq_prompt: BrandFAQPromptService
    brand_product_message: TikTokProductMessageService
    brand_campaign: BrandCampaignService
    brand_campaign_chat_step: BrandCampaignChatStepService
    line_chat_step: LineChatStepService


def get_brand_services(
    session: Session = Depends(get_session),
) -> BrandServices:
    """
    Dependency to get all brand-related services.
    """
    return BrandServices(
        chat_step=get_chat_step_service(session),
        form_response=get_form_response_service(session),
        video_form_response=get_video_form_response_service(session),
        brand=get_brand_service(session),
        brand_info=get_brand_info_service(session),
        brand_faq_prompt=get_brand_faq_prompt_service(session),
        brand_product_message=get_brand_product_message_service(session),
        brand_campaign=get_brand_Campaign_service(session),
        brand_campaign_chat_step=get_brand_Campaign_chat_step_service(session),
        line_chat_step=get_line_chat_step_service(session),
    )
