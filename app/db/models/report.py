import enum
import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedAtMixin, UUIDPKMixin


class ReportType(str, enum.Enum):
    DISCHARGE_SUMMARY = "discharge_summary"
    PRESCRIPTION = "prescription"
    BLOOD_REPORT = "blood_report"
    SCAN = "scan"
    UNKNOWN = "unknown"


class ExtractionStatus(str, enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    EXTRACTED = "extracted"
    NEEDS_REVIEW = "needs_review"
    FAILED = "failed"
    # Guardrail outcome: the file clearly isn't a medical report at all (classified
    # "unknown") — patient uploads only, see services/followup/comparison.py::handle_rejected.
    REJECTED = "rejected"


class ReportSource(str, enum.Enum):
    STAFF = "staff"
    PATIENT = "patient"


class ComparisonStatus(str, enum.Enum):
    STABLE = "stable"
    NEEDS_REVIEW = "needs_review"
    URGENT = "urgent"


class Report(UUIDPKMixin, CreatedAtMixin, Base):
    __tablename__ = "reports"

    patient_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("patients.id"), nullable=False, index=True)
    # Null when source is PATIENT — a follow-up upload has no staff actor.
    uploaded_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("staff_users.id"), nullable=True)
    # Set when a patient uploads a follow-up report from inside an active chat — lets the
    # pipeline post the outcome back into that same conversation as a chat message.
    conversation_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("conversations.id"), nullable=True, index=True
    )
    source: Mapped[ReportSource] = mapped_column(
        Enum(ReportSource, name="report_source", values_callable=lambda enum_cls: [e.value for e in enum_cls]),
        nullable=False,
        default=ReportSource.STAFF,
    )

    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)

    report_type: Mapped[ReportType | None] = mapped_column(
        Enum(ReportType, name="report_type", values_callable=lambda enum_cls: [e.value for e in enum_cls]),
        nullable=True,
    )
    extraction_status: Mapped[ExtractionStatus] = mapped_column(
        Enum(
            ExtractionStatus,
            name="extraction_status",
            values_callable=lambda enum_cls: [e.value for e in enum_cls],
        ),
        nullable=False,
        default=ExtractionStatus.PENDING,
    )

    raw_extraction: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    confirmed_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    confirmed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("staff_users.id"), nullable=True)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Follow-up comparison (only populated for source=PATIENT reports; see services/followup/).
    comparison_status: Mapped[ComparisonStatus | None] = mapped_column(
        Enum(
            ComparisonStatus,
            name="comparison_status",
            values_callable=lambda enum_cls: [e.value for e in enum_cls],
        ),
        nullable=True,
    )
    comparison_details: Mapped[list | None] = mapped_column(JSON, nullable=True)
    compared_against_report_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("reports.id"), nullable=True
    )
    # The exact hardcoded, clinician-approved copy shown to the patient — never AI-generated,
    # never reveals the comparison outcome beyond "stable" vs "your nurse will review it".
    patient_message: Mapped[str | None] = mapped_column(Text, nullable=True)
