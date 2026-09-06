"""create video analysis jobs table

Revision ID: 003_video_analysis
Revises: 002_zones
Create Date: 2026-08-31 21:30:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '003_video_analysis'
down_revision: Union[str, None] = '002_zones'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'video_analysis_jobs',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('filename', sa.String(length=255), nullable=False),
        sa.Column('storage_path', sa.String(length=1024), nullable=False),
        sa.Column('output_path', sa.String(length=1024), nullable=True),
        sa.Column('thumbnail_path', sa.String(length=1024), nullable=True),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='QUEUED'),
        sa.Column('file_size_bytes', sa.BigInteger(), nullable=False, server_default='0'),
        sa.Column('mime_type', sa.String(length=100), nullable=True),
        sa.Column('width', sa.Integer(), nullable=True),
        sa.Column('height', sa.Integer(), nullable=True),
        sa.Column('source_fps', sa.Float(), nullable=True),
        sa.Column('frame_count', sa.Integer(), nullable=True),
        sa.Column('duration_seconds', sa.Float(), nullable=True),
        sa.Column('processed_frames', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('progress_percent', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('detections_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('tracks_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('intrusion_events_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('persons_detected', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('vehicles_detected', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('processing_time_seconds', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('avg_inference_fps', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('error_message', sa.String(length=1024), nullable=True),
        sa.Column('configuration', sa.JSON(), nullable=True),
        sa.Column('zones', sa.JSON(), nullable=True),
        sa.Column('results_summary', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_video_analysis_jobs_filename'), 'video_analysis_jobs', ['filename'], unique=False)
    op.create_index(op.f('ix_video_analysis_jobs_status'), 'video_analysis_jobs', ['status'], unique=False)
    op.create_index(op.f('ix_video_analysis_jobs_created_at'), 'video_analysis_jobs', ['created_at'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_video_analysis_jobs_created_at'), table_name='video_analysis_jobs')
    op.drop_index(op.f('ix_video_analysis_jobs_status'), table_name='video_analysis_jobs')
    op.drop_index(op.f('ix_video_analysis_jobs_filename'), table_name='video_analysis_jobs')
    op.drop_table('video_analysis_jobs')
