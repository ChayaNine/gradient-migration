from sqlmodel import SQLModel, Field, Relationship, select
from typing import List, Optional, Dict, Any, Tuple
from enum import Enum
from sqlalchemy import Column
from sqlalchemy.dialects.postgresql import JSONB, ARRAY

from .base import BaseModel, BrandIDMixin


# Enum for CheckBeforePass
class LLMProvider(str, Enum):
    OPENAI = "openai"
    GEMINI = "gemini"


# Enum for CheckBeforePass
class CheckBeforePass(str, Enum):
    ACTIVATE_CODE = "activate_code"
    NICKNAME_TEL_TEXT = "nickname_tel_text"
    FORM_RESPONSE = "form_response"
    FORM_RESPONSE_SKIP_TO_STEP = "form_response_skip_to_step"
    FORM_RESPONSE_PARCEL_SENT = "form_response-check_col:parcel_sent"
    FORM_RESPONSE_CUSTOM_CHECK = "form_response-check_col:custom_check"
    FORM_RESPONSE_CUSTOM_CHECK_2 = "form_response-check_col:custom_check_2"
    SEND_PARCEL = "send_parcel"
    GEN_CODE_TEXT = "gen_code_text"
    VIDEO_LINK_TEXT = "video_link_text"
    VIDEO_LINK_FORM = "video_link_form"
    CHECK_VIDEO = "check_video"
    VIDEO_FORM = "video_form"
    TT_AFF_TO_REVIEW = "tiktok_aff:to_review"
    TT_AFF_READY_TO_SHIP = "tiktok_aff:ready_to_ship"
    TT_AFF_SHIPPED = "tiktok_aff:shipped"
    TT_AFF_IN_PROGRESS = "tiktok_aff:in_progress"
    TT_AFF_COMPLETED = "tiktok_aff:completed"
    TT_AFF_CANCELLED = "tiktok_aff:cancelled"
    TT_AFF_EXPIRED = "tiktok_aff:expired"


class LineChatStep(BaseModel, SQLModel, table=True):
    __tablename__ = "chat_step_line_mobile"

    id: Optional[int] = Field(default=None, primary_key=True)
    name: Optional[str] = Field(default=None)
    pass_step_prompt: Optional[str] = Field(default=None)
    check_before_pass: Optional[str] = Field(default=None)

    message: Optional[List[dict]] = Field(default=None, sa_column=Column(ARRAY(JSONB)))
    not_pass_message: Optional[List[dict]] = Field(
        default=None, sa_column=Column(ARRAY(JSONB))
    )
    remind_message: Optional[List[dict]] = Field(
        default=None, sa_column=Column(ARRAY(JSONB))
    )
    denied_message: Optional[List[dict]] = Field(
        default=None, sa_column=Column(ARRAY(JSONB))
    )

    is_faq_active: Optional[bool] = Field(default=False)
    remind_start: Optional[int] = Field(default=None)
    remind_interval: Optional[int] = Field(default=None)
    remind_limit: Optional[int] = Field(default=None)
    is_auto_start: Optional[bool] = Field(default=False)

    brand_id: int = Field(foreign_key="brand.id")
    brand: Optional["Brand"] = Relationship(back_populates="line_chat_steps")


# Chat Step Model
class ChatStep(BaseModel, BrandIDMixin, table=True):
    __tablename__ = "chat_step"

    name: str
    denied_step_id: Optional[int] = Field(default=None, foreign_key="chat_step.id")
    pass_step_prompt: Optional[str] = None
    check_before_pass: Optional[CheckBeforePass] = None

    message: Optional[List[Dict[str, Any]]] = Field(
        default=None, sa_column=Column(JSONB)
    )
    not_pass_message: Optional[List[Dict[str, Any]]] = Field(
        default=None, sa_column=Column(JSONB)
    )
    remind_message: Optional[List[Dict[str, Any]]] = Field(
        default=None, sa_column=Column(JSONB)
    )
    denied_message: Optional[List[Dict[str, Any]]] = Field(
        default=None, sa_column=Column(JSONB)
    )

    is_faq_active: bool = Field(default=False)
    remind_start: Optional[int] = None
    remind_interval: Optional[int] = None
    remind_limit: Optional[int] = None
    is_auto_start: bool = Field(default=False)

    auto_skip_after: Optional[int] = Field(default=None)

    to_brand_campaign_id: Optional[int] = Field(
        default=None, foreign_key="brand_campaign.id", nullable=True
    )

    brand: Optional["Brand"] = Relationship(back_populates="chat_steps")
    brand_campaign_chat_steps: List["BrandCampaignChatStep"] = Relationship(
        back_populates="chat_step"
    )
    to_brand_campaign: Optional["BrandCampaign"] = Relationship(
        back_populates="to_chat_steps"
    )
    kol_processes: List["KolProcess"] = Relationship(back_populates="chat_step")
    form_responses: List["FormResponse"] = Relationship(back_populates="to_chat_step")
    is_line: bool = Field(default=False)


# Form Response Model
class FormResponse(BaseModel, BrandIDMixin, table=True):
    __tablename__ = "form_response"

    name: str
    is_active: bool = Field(default=True)
    url: Optional[str] = None
    key_message: Optional[str] = Field(default=None)
    details: Optional[str] = Field(default=None)
    form_id: Optional[str] = Field(default=None)

    columns: Optional[List[str]] = Field(default_factory=list, sa_column=Column(JSONB))
    columns_for_send: Optional[List[Tuple[str, str]]] = Field(
        default_factory=list, sa_column=Column(JSONB)
    )
    parcel_check_column: Optional[str] = Field(default=None)
    parcel_check_contain: Optional[str] = Field(default=None)

    custom_check_column: Optional[str] = Field(default=None)
    custom_check_contain: Optional[str] = Field(default=None)
    custom_2_check_column: Optional[str] = Field(default=None)
    custom_2_check_contain: Optional[str] = Field(default=None)

    tracking_no_column: Optional[str] = Field(default=None)

    check_to_step: Optional[Dict[str, Any]] = Field(
        default=None, sa_column=Column(JSONB)
    )
    to_chat_step_id: Optional[int] = Field(
        default=None, foreign_key="chat_step.id", nullable=True
    )

    response: Optional[List[Dict[str, Any]]] = Field(
        default=None, sa_column=Column(JSONB)
    )

    brand: Optional["Brand"] = Relationship(back_populates="form_responses")
    kol_orders: List["KolOrder"] = Relationship(back_populates="form_response")
    to_chat_step: Optional["ChatStep"] = Relationship(back_populates="form_responses")

    check_key: Optional[str] = Field(default=None)
    check_key_form: Optional[str] = Field(default=None)


class VideoFormResponse(BaseModel, BrandIDMixin, table=True):
    __tablename__ = "video_form_response"

    name: str
    is_active: bool = Field(default=True)
    url: Optional[str] = None
    response: Optional[List[Dict[str, Any]]] = Field(
        default=None, sa_column=Column(JSONB)
    )

    brand: Optional["Brand"] = Relationship(back_populates="video_form_response")


# Brand Product message Model
class TikTokProductMessage(BaseModel, BrandIDMixin, table=True):
    __tablename__ = "tiktok_product_message"

    tiktok_product_id: str = Field(unique=True)
    key_message: Optional[str] = None
    spec: Optional[str] = None

    brand: Optional["Brand"] = Relationship(back_populates="product_message")


# Brand Model
class Brand(BaseModel, table=True):
    __tablename__ = "brand"

    name: str
    is_default_brand: bool = Field(default=False)
    parent_brand_id: Optional[int] = Field(default=None, foreign_key="brand.id")

    parent_brand: Optional["Brand"] = Relationship(
        back_populates="child_brands",
        sa_relationship_kwargs={"remote_side": "Brand.id"},
    )
    child_brands: List["Brand"] = Relationship(back_populates="parent_brand")
    campaigns: List["BrandCampaign"] = Relationship(back_populates="brand")
    brand_info: Optional["BrandInfo"] = Relationship(back_populates="brand")
    brand_faq_prompt: Optional["BrandFAQPrompt"] = Relationship(back_populates="brand")
    form_responses: List["FormResponse"] = Relationship(back_populates="brand")
    video_form_response: Optional["VideoFormResponse"] = Relationship(
        back_populates="brand"
    )
    chat_steps: List["ChatStep"] = Relationship(back_populates="brand")
    line_chat_steps: List["LineChatStep"] = Relationship(back_populates="brand")
    product_message: Optional["TikTokProductMessage"] = Relationship(
        back_populates="brand"
    )
    kol_dms: List["KolDM"] = Relationship(back_populates="brand")
    kol_lines: List["KolLine"] = Relationship(back_populates="brand")


# Brand Information Model
class BrandInfo(BaseModel, BrandIDMixin, table=True):
    __tablename__ = "brand_info"

    llm_provider: LLMProvider = Field(default=LLMProvider.GEMINI)
    llm_model_name: str = Field(default="gemini-2.0-flash")
    llm_api_key: Optional[str] = None
    rag_retriever_folder: Optional[str] = None
    google_service_account_path: Optional[str] = None
    tiktok_shop_id: Optional[str] = None
    line_access_token: Optional[str] = None
    line_channel_secret: Optional[str] = None

    brand: Optional[Brand] = Relationship(back_populates="brand_info")


# Brand FAQ Prompt Model
class BrandFAQPrompt(BaseModel, BrandIDMixin, table=True):
    __tablename__ = "brand_faq_prompt"

    intro: Optional[str] = None
    guidelines: Optional[str] = None

    brand: Optional[Brand] = Relationship(back_populates="brand_faq_prompt")


# Brand Campaign Model
class BrandCampaign(BaseModel, BrandIDMixin, table=True):
    __tablename__ = "brand_campaign"

    name: str
    is_default: bool = Field(default=False)

    brand: Optional[Brand] = Relationship(back_populates="campaigns")
    chat_steps: List["BrandCampaignChatStep"] = Relationship(back_populates="campaign")
    kol_dms: List["KolDM"] = Relationship(back_populates="brand_campaign")
    kol_campaigns: List["KolCampaign"] = Relationship(back_populates="brand_campaign")
    to_chat_steps: List["ChatStep"] = Relationship(back_populates="to_brand_campaign")


# Brand Campaign Chat Step Model
class BrandCampaignChatStep(BaseModel, table=True):
    __tablename__ = "brand_campaign_chat_steps"

    brand_campaign_id: int = Field(foreign_key="brand_campaign.id")
    chat_step_id: int = Field(foreign_key="chat_step.id")
    step_order: int

    campaign: Optional[BrandCampaign] = Relationship(back_populates="chat_steps")
    chat_step: Optional[ChatStep] = Relationship(
        back_populates="brand_campaign_chat_steps"
    )

    def get_next_step(self, session, campaign_id: int) -> Optional[ChatStep]:
        """
        Fetch the next step in order for the given campaign.
        """
        next_step = session.exec(
            select(BrandCampaignChatStep).where(
                BrandCampaignChatStep.brand_campaign_id == campaign_id,
                BrandCampaignChatStep.step_order == self.step_order + 1,
            )
        ).first()

        if next_step:
            return next_step.chat_step
        return None
