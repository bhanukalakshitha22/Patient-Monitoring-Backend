import enum
import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedAtMixin, UUIDPKMixin


class ConversationStatus(str, enum.Enum):
    ACTIVE = "active"
    PAUSED_FOR_APPROVAL = "paused_for_approval"
    CLOSED = "closed"


class Conversation(UUIDPKMixin, CreatedAtMixin, Base):
    __tablename__ = "conversations"

    patient_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("patients.id"), nullable=False, index=True)
    report_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("reports.id"), nullable=True)
    started_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("staff_users.id"), nullable=False)

    status: Mapped[ConversationStatus] = mapped_column(
        Enum(
            ConversationStatus,
            name="conversation_status",
            values_callable=lambda enum_cls: [e.value for e in enum_cls],
        ),
        nullable=False,
        default=ConversationStatus.ACTIVE,
    )
    langgraph_thread_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    is_urgent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    urgent_reason: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
