from datetime import datetime, timedelta
import secrets
from typing import Optional

from sqlmodel import Session, select
from passlib.context import CryptContext

from app.models.auth_models import User, Token
from app.models.brand import Brand
from app.utils.time_operations import get_current_datetime

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
ACCESS_TOKEN_EXPIRE_HOURS = 1


def get_user_by_username(db: Session, username: str) -> Optional[User]:
    statement = select(User).where(User.username == username)
    return db.exec(statement).one_or_none()


def create_user(db: Session, username: str, email: str, password: str, brand_id: Optional[int] = None, is_superuser: bool = False) -> User:
    hashed_password = pwd_context.hash(password)
    user = User(
        username=username,
        email=email,
        hashed_password=hashed_password,
        brand_id=brand_id,
        is_superuser=is_superuser,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate_user(db: Session, username: str, password: str) -> Optional[User]:
    user = get_user_by_username(db, username)
    if not user or not pwd_context.verify(password, user.hashed_password):
        return None
    if not user.is_active:
        return None
    return user


def create_access_token(db: Session, user: User, expires_delta: Optional[timedelta] = None) -> Token:
    now = get_current_datetime()
    expire = now + (expires_delta or timedelta(hours=ACCESS_TOKEN_EXPIRE_HOURS))
    token_str = secrets.token_urlsafe(32)
    token = Token(
        user_id=user.id,
        access_token=token_str,
        expires_at=expire,
        is_active=True,
        brand_id=user.brand_id if user.brand_id else None,
    )
    db.add(token)
    db.commit()
    db.refresh(token)
    return token


def get_user_by_token(db: Session, token_str: str) -> Optional[User]:
    statement = select(Token).where(
        Token.access_token == token_str,
        Token.is_active == True,
        Token.expires_at > datetime.utcnow()
    )
    token = db.exec(statement).one_or_none()
    if not token:
        return None
    return token.user


def revoke_token(db: Session, token_str: str) -> bool:
    statement = select(Token).where(Token.access_token == token_str)
    token = db.exec(statement).one_or_none()
    if not token:
        return False
    token.is_active = False
    db.add(token)
    db.commit()
    return True
