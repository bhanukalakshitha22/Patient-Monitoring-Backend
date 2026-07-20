import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel

from app.db.models.rule import RuleAction, RuleOperator


class RuleCreateRequest(BaseModel):
    name: str
    field: str
    operator: RuleOperator
    value: Any
    action: RuleAction
    condition_scope: str | None = None


class RuleResponse(BaseModel):
    id: uuid.UUID
    name: str
    field: str
    operator: RuleOperator
    value: Any
    action: RuleAction
    condition_scope: str | None
    is_active: bool
    created_by: uuid.UUID | None
    created_at: datetime

    model_config = {"from_attributes": True}
