import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.db.models.staff_user import StaffRole, StaffUser


async def get_by_email(db: AsyncSession, email: str) -> StaffUser | None:
    result = await db.execute(select(StaffUser).where(StaffUser.email == email))
    return result.scalar_one_or_none()


async def get_by_id(db: AsyncSession, user_id: uuid.UUID) -> StaffUser | None:
    return await db.get(StaffUser, user_id)


async def create_staff_user(
    db: AsyncSession,
    *,
    email: str,
    password: str,
    full_name: str,
    role: StaffRole,
) -> StaffUser:
    user = StaffUser(
        email=email,
        hashed_password=hash_password(password),
        full_name=full_name,
        role=role,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user
