import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.db.models.rule import RuleAction, RuleCompareMode, RuleOperator


class RuleCreateRequest(BaseModel):
    name: str
    field: str
    operator: RuleOperator
    value: Any
    action: RuleAction
    compare_mode: RuleCompareMode = Field(
        default=RuleCompareMode.ABSOLUTE,
        description=(
            "absolute: compare against the current value. delta: compare against "
            "(new_value - old_value) — only meaningful for follow-up report comparisons "
            "where a prior confirmed report exists."
        ),
    )
    condition_scope: str | None = None
    patient_id: uuid.UUID | None = Field(
        default=None,
        description="Scope this rule to one specific patient. Takes priority over condition_scope.",
    )


class RuleUpdateRequest(RuleCreateRequest):
    is_active: bool = True


class RuleResponse(BaseModel):
    id: uuid.UUID
    name: str
    field: str
    operator: RuleOperator
    value: Any
    action: RuleAction
    compare_mode: RuleCompareMode
    condition_scope: str | None
    patient_id: uuid.UUID | None
    is_active: bool
    created_by: uuid.UUID | None
    created_at: datetime

    model_config = {"from_attributes": True}
