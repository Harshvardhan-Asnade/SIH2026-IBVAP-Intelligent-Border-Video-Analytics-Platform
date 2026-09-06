"""create anpr records table

Revision ID: 005_anpr_records
Revises: 004_events_and_alerts
Create Date: 2026-09-04 15:10:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '005_anpr_records'
down_revision: Union[str, None] = '004_events_and_alerts'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'anpr_records',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('source_type', sa.String(length=50), nullable=False, server_default='LIVE'),
        sa.Column('camera_id', sa.String(length=36), nullable=True),
        sa.Column('analysis_id', sa.String(length=36), nullable=True),
        sa.Column('vehicle_track_id', sa.Integer(), nullable=True),
        sa.Column('vehicle_type', sa.String(length=50), nullable=False, server_default='car'),
        sa.Column('plate_text', sa.String(length=32), nullable=False),
        sa.Column('raw_text', sa.String(length=64), nullable=True),
        sa.Column('confidence', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('bbox', sa.JSON(), nullable=True),
        sa.Column('crop_path', sa.String(length=255), nullable=True),
        sa.Column('timestamp', sa.DateTime(timezone=True), nullable=False),
        sa.Column('video_timestamp_sec', sa.Float(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.ForeignKeyConstraint(['camera_id'], ['cameras.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['analysis_id'], ['video_analysis_jobs.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_anpr_records_source_type'), 'anpr_records', ['source_type'], unique=False)
    op.create_index(op.f('ix_anpr_records_camera_id'), 'anpr_records', ['camera_id'], unique=False)
    op.create_index(op.f('ix_anpr_records_analysis_id'), 'anpr_records', ['analysis_id'], unique=False)
    op.create_index(op.f('ix_anpr_records_vehicle_track_id'), 'anpr_records', ['vehicle_track_id'], unique=False)
    op.create_index(op.f('ix_anpr_records_plate_text'), 'anpr_records', ['plate_text'], unique=False)
    op.create_index(op.f('ix_anpr_records_timestamp'), 'anpr_records', ['timestamp'], unique=False)
    op.create_index(op.f('ix_anpr_records_created_at'), 'anpr_records', ['created_at'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_anpr_records_created_at'), table_name='anpr_records')
    op.drop_index(op.f('ix_anpr_records_timestamp'), table_name='anpr_records')
    op.drop_index(op.f('ix_anpr_records_plate_text'), table_name='anpr_records')
    op.drop_index(op.f('ix_anpr_records_vehicle_track_id'), table_name='anpr_records')
    op.drop_index(op.f('ix_anpr_records_analysis_id'), table_name='anpr_records')
    op.drop_index(op.f('ix_anpr_records_camera_id'), table_name='anpr_records')
    op.drop_index(op.f('ix_anpr_records_source_type'), table_name='anpr_records')
    op.drop_table('anpr_records')
