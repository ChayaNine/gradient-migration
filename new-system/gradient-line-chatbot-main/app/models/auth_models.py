from datetime import datetime
from typing import Optional, List

from sqlmodel import SQLModel, Field, Relationship
from sqlalchemy import Column, String, Boolean, DateTime, text
from passlib.context import CryptContext

from .base import BaseModel
from .brand import BrandIDMixin

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class UserRoleLink(SQLModel, table=True):
    __tablename__ = "user_role_link"

    user_id: Optional[int] = Field(default=None, foreign_key="user.id", primary_key=True)
    role_id: Optional[int] = Field(default=None, foreign_key="role.id", primary_key=True)


class Role(SQLModel, table=True):
    __tablename__ = "role"

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(sa_column=Column(String(50), unique=True, nullable=False))

    users: List["User"] = Relationship(back_populates="roles", link_model=UserRoleLink)


class User(BaseModel, BrandIDMixin, table=True):  # dropped BaseTimestampModel
    __tablename__ = "user"

    username: str = Field(sa_column=Column(String(50), unique=True, nullable=False))
    email: str = Field(sa_column=Column(String(120), unique=True, nullable=False))
    hashed_password: str = Field(sa_column=Column(String, nullable=False))
    is_active: bool = Field(default=True, sa_column=Column(Boolean, nullable=False))
    is_superuser: bool = Field(default=False, sa_column=Column(Boolean, nullable=False))

    roles: List[Role] = Relationship(back_populates="users", link_model=UserRoleLink)

    def verify_password(self, password: str) -> bool:
        return pwd_context.verify(password, self.hashed_password)

    @classmethod
    def get_password_hash(cls, password: str) -> str:
        return pwd_context.hash(password)


class Token(BaseModel, table=True):
    __tablename__ = "token"

    user_id: int = Field(foreign_key="user.id", nullable=False)
    access_token: str = Field(sa_column=Column(String, unique=True, nullable=False))
    refresh_token: Optional[str] = Field(sa_column=Column(String, unique=True))
    expires_at: datetime = Field(
        default_factory=datetime.utcnow,
        sa_column=Column(
            DateTime(timezone=True),
            nullable=False,
            server_default=text("now() + interval '1 hour'"),
        ),
    )
    is_active: bool = Field(default=True, sa_column=Column(Boolean, nullable=False))
    brand_id: Optional[int] = Field(default=None, foreign_key="brand.id")

    user: Optional[User] = Relationship(back_populates=None)