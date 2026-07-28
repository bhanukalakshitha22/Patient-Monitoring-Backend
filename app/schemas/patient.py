import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class PatientCreateRequest(BaseModel):
    full_name: str = Field(min_length=1, max_length=255)
    contact: str = Field(min_length=1, max_length=255)
    condition: str | None = None
    language: str = "en"
    consent_given: bool = Field(
        description="Must be true — patient consent must be recorded before a profile can be created."
    )


class PatientUpdateRequest(PatientCreateRequest):
    pass


class PatientResponse(BaseModel):
    id: uuid.UUID
    full_name: str
    contact: str
    language: str
    condition: str | None
    consent_given: bool
    consent_recorded_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}
