import enum

from sqlalchemy import Boolean, Enum, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedAtMixin, UUIDPKMixin


class StaffRole(str, enum.Enum):
    NURSE = "nurse"
    DOCTOR = "doctor"
    ADMIN = "admin"


class StaffUser(UUIDPKMixin, CreatedAtMixin, Base):
    __tablename__ = "staff_users"

    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[StaffRole] = mapped_column(
        Enum(StaffRole, name="staff_role", values_callable=lambda enum_cls: [e.value for e in enum_cls]),
        nullable=False,
        default=StaffRole.NURSE,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
