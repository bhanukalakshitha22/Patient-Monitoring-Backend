import enum
import uuid
from typing import Any

from sqlalchemy import JSON, Boolean, Enum, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedAtMixin, UUIDPKMixin


class RuleOperator(str, enum.Enum):
    GTE = "gte"
    LTE = "lte"
    EQ = "eq"
    CONTAINS = "contains"


class RuleAction(str, enum.Enum):
    FLAG_URGENT = "flag_urgent"
    REQUEST_BED = "request_bed"
    ALERT_NURSE = "alert_nurse"


class RuleCompareMode(str, enum.Enum):
    # ABSOLUTE: evaluated against the field's current value (chat check-ins; follow-up
    # reports with no prior baseline). DELTA: evaluated against (new_value - old_value) —
    # only meaningful for follow-up report comparisons where a prior value exists.
    ABSOLUTE = "absolute"
    DELTA = "delta"


class Rule(UUIDPKMixin, CreatedAtMixin, Base):
    __tablename__ = "rules"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    field: Mapped[str] = mapped_column(String(100), nullable=False)
    operator: Mapped[RuleOperator] = mapped_column(
        Enum(RuleOperator, name="rule_operator", values_callable=lambda enum_cls: [e.value for e in enum_cls]),
        nullable=False,
    )
    value: Mapped[Any] = mapped_column(JSON, nullable=False)
    action: Mapped[RuleAction] = mapped_column(
        Enum(RuleAction, name="rule_action", values_callable=lambda enum_cls: [e.value for e in enum_cls]),
        nullable=False,
    )
    compare_mode: Mapped[RuleCompareMode] = mapped_column(
        Enum(
            RuleCompareMode,
            name="rule_compare_mode",
            values_callable=lambda enum_cls: [e.value for e in enum_cls],
        ),
        nullable=False,
        default=RuleCompareMode.ABSOLUTE,
    )
    condition_scope: Mapped[str | None] = mapped_column(String(500), nullable=True)
    patient_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("patients.id"),
        nullable=True,
        index=True,
        comment="Null applies broadly (by condition_scope, or globally); set scopes this rule to one patient.",
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("staff_users.id"),
        nullable=True,
        comment="Null for system-seeded default rules; set for doctor-authored rules.",
    )
