import re
from sqlmodel import SQLModel, Field, Relationship
from sqlalchemy import text
from datetime import datetime
from typing import Optional, List
import pytz

from app.utils.time_operations import get_current_datetime
from app.utils import to_camel

# Define the timezone
bangkok_tz = pytz.timezone("Asia/Bangkok")

# =========================
# Mixin Classes
# =========================


class DateTimeTrackingMixin:
    """
    Mixin for timestamp fields.
    """

    created_at: datetime = Field(
        default_factory=get_current_datetime,
        sa_column_kwargs={
            "nullable": False,
            "server_default": text("timezone('Asia/Bangkok', now())"),
        },
    )
    updated_at: datetime = Field(
        default_factory=get_current_datetime,
        sa_column_kwargs={
            "nullable": False,
            "onupdate": text("timezone('Asia/Bangkok', now())"),
        },
    )


class TimestampMixin:
    """
    Mixin for a single timestamp field.
    """

    timestamp: datetime = Field(
        default_factory=get_current_datetime,
        sa_column_kwargs={
            "nullable": False,
            "server_default": text("timezone('Asia/Bangkok', now())"),
        },
    )


class IDMixin:
    """
    Mixin for ID field.
    """

    id: Optional[int] = Field(default=None, primary_key=True)


class BrandIDMixin:
    """
    Mixin for brand_id foreign key.
    """

    brand_id: int = Field(foreign_key="brand.id")


# =========================
# Base SQLModel
# =========================


class BaseModel(SQLModel, IDMixin, DateTimeTrackingMixin):
    """
    Base model with ID, created_at, and updated_at.
    This will be used as the base for all your models.
    """

    __abstract__ = True

    class Config:
        alias_generator = to_camel
        populate_by_name = True
        from_attributes = True  # If using ORM models


class BaseTimestampModel(SQLModel, IDMixin, TimestampMixin):
    """
    Base model with ID and timestamp only.
    This will be used as the base for models that require only a timestamp.
    """

    __abstract__ = True

    class Config:
        alias_generator = to_camel
        populate_by_name = True
        from_attributes = True

