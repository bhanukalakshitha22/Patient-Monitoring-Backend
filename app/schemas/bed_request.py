import uuid
from datetime import datetime

from pydantic import BaseModel

from app.db.models.bed_request import BedRequestStatus


class BedRequestDecisionRequest(BaseModel):
    approve: bool


class BedRequestResponse(BaseModel):
    id: uuid.UUID
    patient_id: uuid.UUID
    conversation_id: uuid.UUID | None
    report_id: uuid.UUID | None
    reason: str
    status: BedRequestStatus
    decided_by: uuid.UUID | None
    decided_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}
