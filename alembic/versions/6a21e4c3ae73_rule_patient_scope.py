"""add patient_id scoping to rules

Revision ID: 6a21e4c3ae73
Revises: ebd6c5bf7ad3
Create Date: 2026-07-20 09:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '6a21e4c3ae73'
down_revision: Union[str, None] = 'ebd6c5bf7ad3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "rules",
        sa.Column(
            "patient_id",
            sa.Uuid(),
            nullable=True,
            comment="Null applies broadly (by condition_scope, or globally); set scopes this rule to one patient.",
        ),
    )
    op.create_foreign_key(
        "fk_rules_patient_id_patients", "rules", "patients", ["patient_id"], ["id"]
    )
    op.create_index("ix_rules_patient_id", "rules", ["patient_id"])


def downgrade() -> None:
    op.drop_index("ix_rules_patient_id", table_name="rules")
    op.drop_constraint("fk_rules_patient_id_patients", "rules", type_="foreignkey")
    op.drop_column("rules", "patient_id")
