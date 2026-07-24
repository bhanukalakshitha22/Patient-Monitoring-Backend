"""follow_up_report_comparison

Revision ID: 80614e973aa5
Revises: 6a21e4c3ae73
Create Date: 2026-07-21 18:31:09.604610

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '80614e973aa5'
down_revision: Union[str, None] = '6a21e4c3ae73'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

report_source_enum = postgresql.ENUM('staff', 'patient', name='report_source')
comparison_status_enum = postgresql.ENUM('stable', 'needs_review', 'urgent', name='comparison_status')
rule_compare_mode_enum = postgresql.ENUM('absolute', 'delta', name='rule_compare_mode')


def upgrade() -> None:
    bind = op.get_bind()
    report_source_enum.create(bind, checkfirst=True)
    comparison_status_enum.create(bind, checkfirst=True)
    rule_compare_mode_enum.create(bind, checkfirst=True)

    # bed_requests / nurse_alerts: an alert or bed request can now originate from a
    # follow-up report comparison instead of a live chat conversation.
    op.add_column('bed_requests', sa.Column('report_id', sa.Uuid(), nullable=True))
    op.alter_column('bed_requests', 'conversation_id', existing_type=sa.UUID(), nullable=True)
    op.create_index(op.f('ix_bed_requests_report_id'), 'bed_requests', ['report_id'], unique=False)
    op.create_foreign_key(
        'bed_requests_report_id_fkey', 'bed_requests', 'reports', ['report_id'], ['id']
    )

    op.add_column('nurse_alerts', sa.Column('report_id', sa.Uuid(), nullable=True))
    op.alter_column('nurse_alerts', 'conversation_id', existing_type=sa.UUID(), nullable=True)
    op.create_index(op.f('ix_nurse_alerts_report_id'), 'nurse_alerts', ['report_id'], unique=False)
    op.create_foreign_key(
        'nurse_alerts_report_id_fkey', 'nurse_alerts', 'reports', ['report_id'], ['id']
    )

    # reports: source (staff vs patient-uploaded follow-up) + comparison result.
    op.add_column(
        'reports',
        sa.Column(
            'source',
            postgresql.ENUM('staff', 'patient', name='report_source', create_type=False),
            nullable=False,
            server_default='staff',
        ),
    )
    op.alter_column('reports', 'source', server_default=None)
    op.add_column(
        'reports',
        sa.Column(
            'comparison_status',
            postgresql.ENUM('stable', 'needs_review', 'urgent', name='comparison_status', create_type=False),
            nullable=True,
        ),
    )
    op.add_column('reports', sa.Column('comparison_details', sa.JSON(), nullable=True))
    op.add_column('reports', sa.Column('compared_against_report_id', sa.Uuid(), nullable=True))
    op.add_column('reports', sa.Column('patient_message', sa.Text(), nullable=True))
    op.alter_column('reports', 'uploaded_by', existing_type=sa.UUID(), nullable=True)
    op.create_foreign_key(
        'reports_compared_against_report_id_fkey',
        'reports', 'reports', ['compared_against_report_id'], ['id'],
    )

    # rules: absolute (current value) vs delta (new - old) comparison mode.
    op.add_column(
        'rules',
        sa.Column(
            'compare_mode',
            postgresql.ENUM('absolute', 'delta', name='rule_compare_mode', create_type=False),
            nullable=False,
            server_default='absolute',
        ),
    )
    op.alter_column('rules', 'compare_mode', server_default=None)


def downgrade() -> None:
    op.drop_column('rules', 'compare_mode')

    op.drop_constraint('reports_compared_against_report_id_fkey', 'reports', type_='foreignkey')
    op.alter_column('reports', 'uploaded_by', existing_type=sa.UUID(), nullable=False)
    op.drop_column('reports', 'patient_message')
    op.drop_column('reports', 'compared_against_report_id')
    op.drop_column('reports', 'comparison_details')
    op.drop_column('reports', 'comparison_status')
    op.drop_column('reports', 'source')

    op.drop_constraint('nurse_alerts_report_id_fkey', 'nurse_alerts', type_='foreignkey')
    op.drop_index(op.f('ix_nurse_alerts_report_id'), table_name='nurse_alerts')
    op.alter_column('nurse_alerts', 'conversation_id', existing_type=sa.UUID(), nullable=False)
    op.drop_column('nurse_alerts', 'report_id')

    op.drop_constraint('bed_requests_report_id_fkey', 'bed_requests', type_='foreignkey')
    op.drop_index(op.f('ix_bed_requests_report_id'), table_name='bed_requests')
    op.alter_column('bed_requests', 'conversation_id', existing_type=sa.UUID(), nullable=False)
    op.drop_column('bed_requests', 'report_id')

    bind = op.get_bind()
    rule_compare_mode_enum.drop(bind, checkfirst=True)
    comparison_status_enum.drop(bind, checkfirst=True)
    report_source_enum.drop(bind, checkfirst=True)
