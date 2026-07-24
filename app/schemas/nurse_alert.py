import uuid
from datetime import datetime

from pydantic import BaseModel

from app.db.models.nurse_alert import NurseAlertStatus


class NurseAlertResponse(BaseModel):
    id: uuid.UUID
    patient_id: uuid.UUID
    conversation_id: uuid.UUID | None
    report_id: uuid.UUID | None
    message: str
    status: NurseAlertStatus
    acknowledged_by: uuid.UUID | None
    acknowledged_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}
