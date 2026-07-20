"""agent tables: conversations, messages, bed_requests, nurse_alerts, rules

Revision ID: ebd6c5bf7ad3
Revises: da9872a897f4
Create Date: 2026-07-19 10:00:00.000000

"""
import uuid
from datetime import datetime, timezone
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'ebd6c5bf7ad3'
down_revision: Union[str, None] = 'da9872a897f4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

conversation_status = postgresql.ENUM(
    "active", "paused_for_approval", "closed", name="conversation_status", create_type=False
)
message_sender = postgresql.ENUM("agent", "patient", "system", name="message_sender", create_type=False)
bed_request_status = postgresql.ENUM(
    "pending_approval", "approved", "rejected", name="bed_request_status", create_type=False
)
nurse_alert_status = postgresql.ENUM("open", "acknowledged", name="nurse_alert_status", create_type=False)
rule_operator = postgresql.ENUM("gte", "lte", "eq", "contains", name="rule_operator", create_type=False)
rule_action = postgresql.ENUM(
    "flag_urgent", "request_bed", "alert_nurse", name="rule_action", create_type=False
)


def upgrade() -> None:
    bind = op.get_bind()
    conversation_status.create(bind, checkfirst=True)
    message_sender.create(bind, checkfirst=True)
    bed_request_status.create(bind, checkfirst=True)
    nurse_alert_status.create(bind, checkfirst=True)
    rule_operator.create(bind, checkfirst=True)
    rule_action.create(bind, checkfirst=True)

    op.create_table(
        "conversations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("report_id", sa.Uuid(), nullable=True),
        sa.Column("started_by", sa.Uuid(), nullable=False),
        sa.Column("status", conversation_status, nullable=False),
        sa.Column("langgraph_thread_id", sa.String(length=64), nullable=False),
        sa.Column("is_urgent", sa.Boolean(), nullable=False),
        sa.Column("urgent_reason", sa.String(length=1000), nullable=True),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"]),
        sa.ForeignKeyConstraint(["report_id"], ["reports.id"]),
        sa.ForeignKeyConstraint(["started_by"], ["staff_users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_conversations_patient_id", "conversations", ["patient_id"])
    op.create_index(
        "ix_conversations_langgraph_thread_id", "conversations", ["langgraph_thread_id"], unique=True
    )

    op.create_table(
        "messages",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("sender", message_sender, nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_messages_conversation_id", "messages", ["conversation_id"])

    op.create_table(
        "bed_requests",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("status", bed_request_status, nullable=False),
        sa.Column("decided_by", sa.Uuid(), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"]),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.id"]),
        sa.ForeignKeyConstraint(["decided_by"], ["staff_users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_bed_requests_patient_id", "bed_requests", ["patient_id"])
    op.create_index("ix_bed_requests_conversation_id", "bed_requests", ["conversation_id"])

    op.create_table(
        "nurse_alerts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("status", nurse_alert_status, nullable=False),
        sa.Column("acknowledged_by", sa.Uuid(), nullable=True),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"]),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.id"]),
        sa.ForeignKeyConstraint(["acknowledged_by"], ["staff_users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_nurse_alerts_patient_id", "nurse_alerts", ["patient_id"])
    op.create_index("ix_nurse_alerts_conversation_id", "nurse_alerts", ["conversation_id"])

    op.create_table(
        "rules",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("field", sa.String(length=100), nullable=False),
        sa.Column("operator", rule_operator, nullable=False),
        sa.Column("value", sa.JSON(), nullable=False),
        sa.Column("action", rule_action, nullable=False),
        sa.Column("condition_scope", sa.String(length=500), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True, comment="Null for system-seeded default rules."),
        sa.ForeignKeyConstraint(["created_by"], ["staff_users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )

    rules_table = sa.table(
        "rules",
        sa.column("id", sa.Uuid()),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("name", sa.String()),
        sa.column("field", sa.String()),
        sa.column("operator", rule_operator),
        sa.column("value", sa.JSON()),
        sa.column("action", rule_action),
        sa.column("condition_scope", sa.String()),
        sa.column("is_active", sa.Boolean()),
        sa.column("created_by", sa.Uuid()),
    )
    seeded_at = datetime.now(timezone.utc)
    op.bulk_insert(
        rules_table,
        [
            {
                "id": uuid.uuid4(),
                "created_at": seeded_at,
                "name": "High pain level",
                "field": "pain_level",
                "operator": "gte",
                "value": 8,
                "action": "request_bed",
                "condition_scope": None,
                "is_active": True,
                "created_by": None,
            },
            {
                "id": uuid.uuid4(),
                "created_at": seeded_at,
                "name": "High fever",
                "field": "fever_c",
                "operator": "gte",
                "value": 39,
                "action": "flag_urgent",
                "condition_scope": None,
                "is_active": True,
                "created_by": None,
            },
            {
                "id": uuid.uuid4(),
                "created_at": seeded_at,
                "name": "Breathing difficulty reported",
                "field": "breathing_difficulty",
                "operator": "eq",
                "value": True,
                "action": "alert_nurse",
                "condition_scope": None,
                "is_active": True,
                "created_by": None,
            },
        ],
    )


def downgrade() -> None:
    op.drop_table("rules")
    op.drop_table("nurse_alerts")
    op.drop_table("bed_requests")
    op.drop_table("messages")
    op.drop_table("conversations")

    bind = op.get_bind()
    rule_action.drop(bind, checkfirst=True)
    rule_operator.drop(bind, checkfirst=True)
    nurse_alert_status.drop(bind, checkfirst=True)
    bed_request_status.drop(bind, checkfirst=True)
    message_sender.drop(bind, checkfirst=True)
    conversation_status.drop(bind, checkfirst=True)
