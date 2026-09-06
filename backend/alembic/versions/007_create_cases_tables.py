"""create investigation cases and evidence tables

Revision ID: 007_cases
Revises: 006_face_recognition
Create Date: 2026-09-04 15:40:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '007_cases'
down_revision: Union[str, None] = '006_face_recognition'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create investigation_cases table
    op.create_table(
        'investigation_cases',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('case_number', sa.String(length=50), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text(), nullable=False, server_default=''),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='OPEN'),
        sa.Column('priority', sa.String(length=50), nullable=False, server_default='HIGH'),
        sa.Column('lead_investigator', sa.String(length=255), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('closed_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_investigation_cases_case_number'), 'investigation_cases', ['case_number'], unique=True)
    op.create_index(op.f('ix_investigation_cases_status'), 'investigation_cases', ['status'], unique=False)
    op.create_index(op.f('ix_investigation_cases_priority'), 'investigation_cases', ['priority'], unique=False)
    op.create_index(op.f('ix_investigation_cases_created_at'), 'investigation_cases', ['created_at'], unique=False)

    # 2. Create case_event_associations table
    op.create_table(
        'case_event_associations',
        sa.Column('case_id', sa.String(length=36), nullable=False),
        sa.Column('event_id', sa.String(length=36), nullable=False),
        sa.Column('linked_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=True),
        sa.ForeignKeyConstraint(['case_id'], ['investigation_cases.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['event_id'], ['events.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('case_id', 'event_id'),
    )

    # 3. Create case_evidence_items table
    op.create_table(
        'case_evidence_items',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('case_id', sa.String(length=36), nullable=False),
        sa.Column('event_id', sa.String(length=36), nullable=True),
        sa.Column('evidence_type', sa.String(length=50), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('description', sa.String(length=1000), nullable=True),
        sa.Column('file_path', sa.String(length=500), nullable=True),
        sa.Column('file_url', sa.String(length=500), nullable=True),
        sa.Column('file_size_bytes', sa.Integer(), nullable=True, server_default='0'),
        sa.Column('mime_type', sa.String(length=100), nullable=True),
        sa.Column('sha256_checksum', sa.String(length=64), nullable=True),
        sa.Column('metadata_json', sa.JSON(), nullable=True),
        sa.Column('captured_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.ForeignKeyConstraint(['case_id'], ['investigation_cases.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['event_id'], ['events.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_case_evidence_items_case_id'), 'case_evidence_items', ['case_id'], unique=False)
    op.create_index(op.f('ix_case_evidence_items_event_id'), 'case_evidence_items', ['event_id'], unique=False)
    op.create_index(op.f('ix_case_evidence_items_evidence_type'), 'case_evidence_items', ['evidence_type'], unique=False)
    op.create_index(op.f('ix_case_evidence_items_sha256_checksum'), 'case_evidence_items', ['sha256_checksum'], unique=False)


def downgrade() -> None:
    op.drop_table('case_evidence_items')
    op.drop_table('case_event_associations')
    op.drop_table('investigation_cases')
