import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel

from app.db.models.report import ExtractionStatus, ReportType


class ReportResponse(BaseModel):
    id: uuid.UUID
    patient_id: uuid.UUID
    uploaded_by: uuid.UUID
    original_filename: str
    mime_type: str
    size_bytes: int
    report_type: ReportType | None
    extraction_status: ExtractionStatus
    raw_extraction: dict[str, Any] | None
    confirmed_data: dict[str, Any] | None
    confirmed_by: uuid.UUID | None
    confirmed_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class ReportConfirmRequest(BaseModel):
    confirmed_data: dict[str, Any]
