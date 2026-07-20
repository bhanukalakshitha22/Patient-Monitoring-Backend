import uuid
from datetime import datetime

from pydantic import BaseModel

from app.db.models.conversation import ConversationStatus


class ConversationCreateRequest(BaseModel):
    report_id: uuid.UUID | None = None


class ConversationResponse(BaseModel):
    id: uuid.UUID
    patient_id: uuid.UUID
    report_id: uuid.UUID | None
    status: ConversationStatus
    is_urgent: bool
    urgent_reason: str | None
    created_at: datetime
    closed_at: datetime | None

    model_config = {"from_attributes": True}


class ConversationCreateResponse(BaseModel):
    conversation: ConversationResponse
    patient_access_token: str
