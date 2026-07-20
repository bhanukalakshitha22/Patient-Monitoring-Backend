import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.db.models.rule import RuleAction, RuleOperator


class RuleCreateRequest(BaseModel):
    name: str
    field: str
    operator: RuleOperator
    value: Any
    action: RuleAction
    condition_scope: str | None = None
    patient_id: uuid.UUID | None = Field(
        default=None,
        description="Scope this rule to one specific patient. Takes priority over condition_scope.",
    )


class RuleResponse(BaseModel):
    id: uuid.UUID
    name: str
    field: str
    operator: RuleOperator
    value: Any
    action: RuleAction
    condition_scope: str | None
    patient_id: uuid.UUID | None
    is_active: bool
    created_by: uuid.UUID | None
    created_at: datetime

    model_config = {"from_attributes": True}
