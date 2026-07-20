from datetime import datetime, timedelta, timezone
from enum import StrEnum
from typing import Any
from uuid import UUID

import jwt
from passlib.context import CryptContext

from app.core.config import get_settings

_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class TokenType(StrEnum):
    ACCESS = "access"
    REFRESH = "refresh"
    PATIENT_ACCESS = "patient_access"


def hash_password(plain_password: str) -> str:
    return _pwd_context.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return _pwd_context.verify(plain_password, hashed_password)


def create_token(
    subject: UUID,
    token_type: TokenType,
    *,
    conversation_id: UUID | None = None,
) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expire_minutes = {
        TokenType.ACCESS: settings.access_token_expire_minutes,
        TokenType.REFRESH: settings.refresh_token_expire_minutes,
        TokenType.PATIENT_ACCESS: settings.patient_access_token_expire_minutes,
    }[token_type]
    payload: dict[str, Any] = {
        "sub": str(subject),
        "type": token_type.value,
        "iat": now,
        "exp": now + timedelta(minutes=expire_minutes),
    }
    if conversation_id is not None:
        payload["conversation_id"] = str(conversation_id)
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
