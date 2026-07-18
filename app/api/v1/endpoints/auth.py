from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.security import TokenType, create_token, verify_password
from app.db.models.staff_user import StaffUser
from app.db.session import get_db
from app.schemas.auth import StaffUserResponse, TokenResponse
from app.services.audit import write_audit_log
from app.services.crud import staff_user as staff_user_crud

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    user = await staff_user_crud.get_by_email(db, form_data.username)
    if user is None or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is inactive")

    await write_audit_log(
        db, actor_id=user.id, action="login", entity_type="staff_user", entity_id=str(user.id)
    )

    return TokenResponse(
        access_token=create_token(user.id, TokenType.ACCESS),
        refresh_token=create_token(user.id, TokenType.REFRESH),
    )


@router.get("/me", response_model=StaffUserResponse)
async def me(current_user: StaffUser = Depends(get_current_user)) -> StaffUser:
    return current_user
