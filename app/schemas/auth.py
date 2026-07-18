import uuid

from pydantic import BaseModel, EmailStr

from app.db.models.staff_user import StaffRole


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class StaffUserResponse(BaseModel):
    id: uuid.UUID
    email: EmailStr
    full_name: str
    role: StaffRole
    is_active: bool

    model_config = {"from_attributes": True}
