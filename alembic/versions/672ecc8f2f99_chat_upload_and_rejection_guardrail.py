"""chat_upload_and_rejection_guardrail

Revision ID: 672ecc8f2f99
Revises: 80614e973aa5
Create Date: 2026-07-22 09:08:03.168857

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = '672ecc8f2f99'
down_revision: Union[str, None] = '80614e973aa5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # A patient can now upload a follow-up report from inside an active chat; this links
    # the report back to that conversation so the outcome can be posted as a chat message.
    op.add_column('reports', sa.Column('conversation_id', sa.Uuid(), nullable=True))
    op.create_index(op.f('ix_reports_conversation_id'), 'reports', ['conversation_id'], unique=False)
    op.create_foreign_key(
        'reports_conversation_id_fkey', 'reports', 'conversations', ['conversation_id'], ['id']
    )

    # New guardrail outcome: a patient upload that isn't classified as any recognized
    # report type is rejected outright rather than routed to nurse review.
    # ALTER TYPE ... ADD VALUE cannot run inside the same transaction that later uses the
    # value, but that's fine here since nothing in this migration references 'rejected'.
    op.execute("ALTER TYPE extraction_status ADD VALUE IF NOT EXISTS 'rejected'")


def downgrade() -> None:
    # Postgres has no DROP VALUE for enums, so 'rejected' is left defined — harmless,
    # since nothing writes it once this migration is rolled back.
    op.drop_constraint('reports_conversation_id_fkey', 'reports', type_='foreignkey')
    op.drop_index(op.f('ix_reports_conversation_id'), table_name='reports')
    op.drop_column('reports', 'conversation_id')
