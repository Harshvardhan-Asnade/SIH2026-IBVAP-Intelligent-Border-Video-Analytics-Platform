"""create officer incident responses and audit log tables

Revision ID: 009_officer_response
Revises: 008_vehicles
Create Date: 2026-09-05 22:15:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '009_officer_response'
down_revision: Union[str, None] = '008_vehicles'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create incident_responses table
    op.create_table(
        'incident_responses',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('event_id', sa.String(length=36), nullable=False),
        sa.Column('alert_id', sa.String(length=36), nullable=True),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='NEW'),
        sa.Column('severity', sa.String(length=50), nullable=False, server_default='HIGH'),
        sa.Column('assigned_to', sa.String(length=100), nullable=True),
        sa.Column('acknowledged_by', sa.String(length=100), nullable=True),
        sa.Column('acknowledged_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('response_started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('escalated_by', sa.String(length=100), nullable=True),
        sa.Column('escalated_to', sa.String(length=100), nullable=True),
        sa.Column('escalated_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('escalation_reason', sa.String(length=500), nullable=True),
        sa.Column('resolved_by', sa.String(length=100), nullable=True),
        sa.Column('resolved_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('resolution_notes', sa.String(length=1000), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['event_id'], ['events.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['alert_id'], ['alerts.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_incident_responses_event_id', 'incident_responses', ['event_id'], unique=True)
    op.create_index('ix_incident_responses_alert_id', 'incident_responses', ['alert_id'], unique=False)
    op.create_index('ix_incident_responses_status', 'incident_responses', ['status'], unique=False)
    op.create_index('ix_incident_responses_severity', 'incident_responses', ['severity'], unique=False)
    op.create_index('ix_incident_responses_assigned_to', 'incident_responses', ['assigned_to'], unique=False)
    op.create_index('ix_incident_responses_created_at', 'incident_responses', ['created_at'], unique=False)

    # 2. Create incident_audit_logs table
    op.create_table(
        'incident_audit_logs',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('incident_id', sa.String(length=36), nullable=False),
        sa.Column('actor_id', sa.String(length=100), nullable=False),
        sa.Column('action', sa.String(length=50), nullable=False),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('timestamp', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('extra_data', sa.JSON(), nullable=True),
        sa.ForeignKeyConstraint(['incident_id'], ['incident_responses.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_incident_audit_logs_incident_id', 'incident_audit_logs', ['incident_id'], unique=False)
    op.create_index('ix_incident_audit_logs_actor_id', 'incident_audit_logs', ['actor_id'], unique=False)
    op.create_index('ix_incident_audit_logs_action', 'incident_audit_logs', ['action'], unique=False)
    op.create_index('ix_incident_audit_logs_timestamp', 'incident_audit_logs', ['timestamp'], unique=False)


def downgrade() -> None:
    op.drop_table('incident_audit_logs')
    op.drop_table('incident_responses')
