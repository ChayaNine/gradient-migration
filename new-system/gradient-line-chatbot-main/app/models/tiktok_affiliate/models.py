from datetime import datetime
from enum import Enum
from typing import Optional, Dict, Any
from sqlmodel import Field, SQLModel, Relationship, JSON
from pydantic import BaseModel

class SampleRequestStatus(str, Enum):
    TO_REVIEW = "to_review"  # Initial state when creator requests
    READY_TO_SHIP = "ready_to_ship"  # Shop approved the request
    SHIPPED = "shipped"  # Sample has been shipped
    IN_PROGRESS = "in_progress"  # Creator is working on content
    COMPLETED = "completed"  # Creator has created content
    CANCELLED = "cancelled"  # Request was cancelled
    EXPIRED = "expired"  # Request expired

[
    "to_review"
    "ready_to_ship"
    "shipped"
    "in_progress"
    "completed"
]

class Shop(SQLModel, table=True):
    __tablename__ = "shop"

    id: Optional[int] = Field(default=None, primary_key=True)
    tiktok_shop_id: str = Field(unique=True, index=True)
    email: str
    password: str
    cookie: Optional[Dict[str, Any]] = Field(default=None, sa_type=JSON)
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)

    # Relationships
    sample_requests: list["SampleRequest"] = Relationship(back_populates="shop")

class Creator(SQLModel, table=True):
    __tablename__ = "creator"

    id: Optional[int] = Field(default=None, primary_key=True)
    tiktok_creator_id: str = Field(unique=True, index=True)
    name: str
    nick_name: str
    follower_count: int
    avatar_url: str
    certification: bool = False
    tiktok_uid: str
    gmv: float
    fulfillment_rate: float
    content_video_views: int
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)

    sample_requests: list["SampleRequest"] = Relationship(back_populates="creator")

class Product(SQLModel, table=True):
    __tablename__ = "product"

    id: Optional[int] = Field(default=None, primary_key=True)
    tiktok_product_id: str = Field(unique=True, index=True)
    title: str
    sku_id: str
    sku_description: str
    sku_image_url: str
    commission_rate: float
    available_quantity: int
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)

    sample_requests: list["SampleRequest"] = Relationship(back_populates="product")

class SampleRequest(SQLModel, table=True):
    __tablename__ = "sample_request"

    id: Optional[int] = Field(default=None, primary_key=True)
    tiktok_apply_id: str = Field(unique=True, index=True)
    creator_id: int = Field(foreign_key="creator.id")
    product_id: int = Field(foreign_key="product.id")
    shop_id: int = Field(foreign_key="shop.id")  # Add shop_id field
    status: SampleRequestStatus = Field(default=SampleRequestStatus.TO_REVIEW)
    sample_order_type: int  # From TikTok API
    expiration_time: datetime
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)

    creator: Creator = Relationship(back_populates="sample_requests")
    product: Product = Relationship(back_populates="sample_requests")
    shop: Shop = Relationship(back_populates="sample_requests")  # Add shop relationship
    status_history: list["SampleRequestStatusHistory"] = Relationship(back_populates="sample_request")

class SampleRequestStatusHistory(SQLModel, table=True):
    __tablename__ = "sample_request_status_history"

    id: Optional[int] = Field(default=None, primary_key=True)
    sample_request_id: int = Field(foreign_key="sample_request.id")
    status: SampleRequestStatus
    changed_at: datetime = Field(default_factory=datetime.now)
    changed_by: str  # Can be 'system', 'admin', or 'creator'
    notes: Optional[str] = None

    sample_request: SampleRequest = Relationship(back_populates="status_history")

class ProductResponse(BaseModel):
    id: int
    tiktok_product_id: str
    title: str
    sku_id: str
    sku_description: str
    sku_image_url: str
    commission_rate: float
    available_quantity: int
    created_at: datetime
    updated_at: datetime

class CreatorResponse(BaseModel):
    id: int
    tiktok_creator_id: str
    nick_name: str
    name: str
    follower_count: int
    avatar_url: str
    certification: bool
    tiktok_uid: str
    gmv: float
    fulfillment_rate: float
    content_video_views: int
    created_at: datetime
    updated_at: datetime

class SampleRequestResponse(BaseModel):
    id: int
    tiktok_apply_id: str
    status: SampleRequestStatus
    product: ProductResponse
    creator: CreatorResponse
    created_at: datetime
    updated_at: datetime
    expiration_time: Optional[datetime] = None