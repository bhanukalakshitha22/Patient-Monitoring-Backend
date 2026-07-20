import uuid
from collections.abc import Callable

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import TokenType, decode_token
from app.db.models.patient import Patient
from app.db.models.staff_user import StaffRole, StaffUser
from app.db.session import get_db
from app.services.crud import patient as patient_crud
from app.services.crud import staff_user as staff_user_crud

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

CREDENTIALS_ERROR = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Could not validate credentials",
    headers={"WWW-Authenticate": "Bearer"},
)


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> StaffUser:
    try:
        payload = decode_token(token)
        if payload.get("type") != TokenType.ACCESS.value:
            raise CREDENTIALS_ERROR
        user_id = uuid.UUID(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise CREDENTIALS_ERROR from exc

    user = await staff_user_crud.get_by_id(db, user_id)
    if user is None or not user.is_active:
        raise CREDENTIALS_ERROR
    return user


async def get_current_patient(
    conversation_id: uuid.UUID,
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> Patient:
    try:
        payload = decode_token(token)
        if payload.get("type") != TokenType.PATIENT_ACCESS.value:
            raise CREDENTIALS_ERROR
        token_conversation_id = payload.get("conversation_id")
        if token_conversation_id is None or uuid.UUID(token_conversation_id) != conversation_id:
            raise CREDENTIALS_ERROR
        patient_id = uuid.UUID(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise CREDENTIALS_ERROR from exc

    patient = await patient_crud.get_by_id(db, patient_id)
    if patient is None or not patient.consent_given:
        raise CREDENTIALS_ERROR
    return patient


def require_role(*roles: StaffRole) -> Callable:
    async def dependency(user: StaffUser = Depends(get_current_user)) -> StaffUser:
        if user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action",
            )
        return user

    return dependency
