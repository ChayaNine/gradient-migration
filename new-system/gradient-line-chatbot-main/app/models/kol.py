from sqlmodel import SQLModel, Field, Relationship
from sqlalchemy import Column, text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from typing import List, Optional, Dict, Any
from datetime import datetime

from app.utils.time_operations import get_current_datetime
from .base import BaseModel, BaseTimestampModel, BrandIDMixin
from .brand import Brand, BrandCampaign, ChatStep, FormResponse


class KolDM(BaseTimestampModel, BrandIDMixin, table=True):
    __tablename__ = "kol_dm"

    tiktok_account: str
    brand_campaign_id: int = Field(
        foreign_key="brand_campaign.id", nullable=True, default=None
    )
    type: Optional[str] = None
    status: str
    source: str
    code: str
    is_code_applied: bool = Field(default=False)

    brand: Optional["Brand"] = Relationship(back_populates="kol_dms")
    brand_campaign: Optional["BrandCampaign"] = Relationship(back_populates="kol_dms")


# Kol Model
class Kol(BaseModel, table=True):
    __tablename__ = "kol"

    name: str
    kol_type: Optional[str] = "kol"
    picture_url: Optional[str] = None
    tiktok_account: Optional[str] = None
    tiktok_creator_id: Optional[str] = None
    details: Optional[Dict[str, Any]] = Field(default=None, sa_column=Column(JSONB))

    kol_lines: List["KolLine"] = Relationship(back_populates="kol")


# Kol Line Model
class KolLine(BaseModel, BrandIDMixin, table=True):
    __tablename__ = "kol_line"

    kol_id: int = Field(foreign_key="kol.id")
    line_user_id: str
    is_active: bool = Field(default=True)

    brand: Optional["Brand"] = Relationship(back_populates="kol_lines")
    kol: Optional["Kol"] = Relationship(back_populates="kol_lines")
    chat_logs: List["LineChatLog"] = Relationship(back_populates="kol_line")
    kol_processes: List["KolProcess"] = Relationship(back_populates="kol_line")
    kol_orders: List["KolOrder"] = Relationship(back_populates="kol_line")
    kol_videos: List["KolVideo"] = Relationship(back_populates="kol_line")
    kol_campaigns: List["KolCampaign"] = Relationship(back_populates="kol_line")
    kol_form_submissions: List["KolFormSubmission"] = Relationship(back_populates="kol_line")


class KolCampaign(BaseModel, table=True):
    __tablename__ = "kol_campaign"

    brand_campaign_id: int = Field(foreign_key="brand_campaign.id", nullable=True)
    kol_line_id: int = Field(foreign_key="kol_line.id")
    kol_order_id: int = Field(foreign_key="kol_order.id", nullable=True)
    kol_video_id: int = Field(foreign_key="kol_video.id", nullable=True)
    is_completed: bool = Field(default=False)
    is_rejected: bool = Field(default=False)

    brand_campaign: Optional["BrandCampaign"] = Relationship(
        back_populates="kol_campaigns"
    )
    kol_line: Optional[KolLine] = Relationship(back_populates="kol_campaigns")
    kol_order: Optional["KolOrder"] = Relationship(back_populates="kol_campaign")
    kol_video: Optional["KolVideo"] = Relationship(back_populates="kol_campaign")
    kol_processes: List["KolProcess"] = Relationship(back_populates="kol_campaign")


# Kol Process Model
class KolProcess(BaseTimestampModel, table=True):
    __tablename__ = "kol_process"

    kol_line_id: int = Field(foreign_key="kol_line.id")
    kol_campaign_id: int = Field(foreign_key="kol_campaign.id")
    chat_step_id: int = Field(foreign_key="chat_step.id")
    start_timestamp: datetime = Field(
        default_factory=get_current_datetime,
        sa_column_kwargs={
            "nullable": False,
            "server_default": text("timezone('Asia/Bangkok', now())"),
        },
    )
    remind_count: int = Field(default=0)
    next_remind_time: Optional[datetime] = None
    auto_skip_timestamp: Optional[datetime] = None
    is_in_process: bool = Field(default=False)

    kol_line: Optional["KolLine"] = Relationship(back_populates="kol_processes")
    kol_campaign: Optional["KolCampaign"] = Relationship(back_populates="kol_processes")
    chat_step: Optional["ChatStep"] = Relationship(back_populates="kol_processes")

class KolProcessLog(BaseModel, table=True):
    __tablename__ = "kol_process_log"

    kol_line_id: int = Field(foreign_key="kol_line.id")
    kol_campaign_id: int = Field(foreign_key="kol_campaign.id")
    chat_step_id: int = Field(foreign_key="chat_step.id")
    timestamp: datetime = Field(
        default_factory=get_current_datetime,
        sa_column_kwargs={
            "nullable": False,
            "server_default": text("timezone('Asia/Bangkok', now())"),
        },
    )

# Kol Order Model
class KolOrder(BaseModel, table=True):
    __tablename__ = "kol_order"

    brand_campaign_id: int = Field(foreign_key="brand_campaign.id")
    kol_line_id: int = Field(foreign_key="kol_line.id")
    form_response_id: Optional[int] = Field(
        foreign_key="form_response.id", nullable=True, default=None
    )
    order_details: Optional[Dict[str, Any]] = Field(
        default=None, sa_column=Column(JSONB)
    )
    is_parcel_sent: bool = Field(default=False)
    is_parcel_received: bool = Field(default=False)
    order_details_custom: Optional[Dict[str, Any]] = Field(
        default=None, sa_column=Column(JSONB)
    )
    tracking_no: Optional[str] = None

    kol_line: Optional["KolLine"] = Relationship(back_populates="kol_orders")
    kol_campaign: Optional["KolCampaign"] = Relationship(back_populates="kol_order")
    form_response: Optional["FormResponse"] = Relationship(back_populates="kol_orders")


# Kol Video Model
class KolVideo(BaseTimestampModel, table=True):
    __tablename__ = "kol_video"

    brand_campaign_id: int = Field(foreign_key="brand_campaign.id")
    kol_line_id: int = Field(foreign_key="kol_line.id")
    video_link: Optional[str] = None
    gen_code: Optional[str] = None
    is_pass: bool = Field(default=False)

    kol_line: Optional["KolLine"] = Relationship(back_populates="kol_videos")
    kol_campaign: Optional["KolCampaign"] = Relationship(back_populates="kol_video")
    sections: int = Field(default=0)


class KolFormSubmission(BaseModel, table=True):
    __tablename__ = "kol_form_submission"

    brand_campaign_id: Optional[int] = Field(foreign_key="brand_campaign.id", default=None, nullable=True)
    kol_line_id: int = Field(foreign_key="kol_line.id")

    first_name: Optional[str] = None
    last_name: Optional[str] = None
    address: Optional[str] = None
    phone: Optional[str] = None

    platforms: Optional[Dict[str, bool]] = Field(default=None, sa_column=Column(JSONB))
    other_platform_text: Optional[str] = None

    tiktok_link: Optional[str] = None
    youtube_link: Optional[str] = None
    facebook_link: Optional[str] = None
    instagram_link: Optional[str] = None
    lemon8_link: Optional[str] = None
    other_link: Optional[str] = None

    consent_given: bool = Field(default=False)

    # EMS tracking number set by admin when the parcel is shipped.
    # This should only be set via an admin-only API endpoint.
    ems_tracking: Optional[str] = None

    kol_line: Optional["KolLine"] = Relationship(back_populates="kol_form_submissions")



# Line Chat Log Model
class LineChatLog(BaseModel, BrandIDMixin, table=True):
    __tablename__ = "line_chat_log"

    kol_line_id: int = Field(foreign_key="kol_line.id")
    message_type: str
    text: str
    current_conversation: Optional[str] = None

    kol_line: Optional["KolLine"] = Relationship(back_populates="chat_logs")


class KolReadTime(SQLModel, table=True):
    __tablename__ = "kol_read_times"
    __table_args__ = (
        UniqueConstraint("brand_id", "kol_line_id", name="uq_kol_read_times_brand_kol"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    brand_id: int = Field(foreign_key="brand.id")
    kol_line_id: int = Field(foreign_key="kol_line.id")
    read_time: datetime = Field(
        default_factory=get_current_datetime,
        sa_column_kwargs={
            "nullable": False,
            "server_default": text("timezone('Asia/Bangkok', now())"),
        },
    )

    kol_line: Optional["KolLine"] = Relationship()
