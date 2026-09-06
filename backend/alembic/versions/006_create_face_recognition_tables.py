"""create face recognition tables

Revision ID: 006_face_recognition
Revises: 005_anpr_records
Create Date: 2026-09-04 15:18:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '006_face_recognition'
down_revision: Union[str, None] = '005_anpr_records'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create person_identities table
    op.create_table(
        'person_identities',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('display_name', sa.String(length=255), nullable=False),
        sa.Column('category', sa.String(length=50), nullable=False, server_default='AUTHORIZED_STAFF'),
        sa.Column('external_reference', sa.String(length=100), nullable=True),
        sa.Column('face_image_path', sa.String(length=255), nullable=True),
        sa.Column('embedding', sa.JSON(), nullable=False),
        sa.Column('active', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_person_identities_display_name'), 'person_identities', ['display_name'], unique=False)
    op.create_index(op.f('ix_person_identities_category'), 'person_identities', ['category'], unique=False)
    op.create_index(op.f('ix_person_identities_external_reference'), 'person_identities', ['external_reference'], unique=False)
    op.create_index(op.f('ix_person_identities_active'), 'person_identities', ['active'], unique=False)

    # 2. Create face_recognition_records table
    op.create_table(
        'face_recognition_records',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('source_type', sa.String(length=50), nullable=False, server_default='LIVE'),
        sa.Column('camera_id', sa.String(length=36), nullable=True),
        sa.Column('analysis_id', sa.String(length=36), nullable=True),
        sa.Column('person_track_id', sa.Integer(), nullable=True),
        sa.Column('identity_id', sa.String(length=36), nullable=True),
        sa.Column('identity_name', sa.String(length=255), nullable=False, server_default='UNKNOWN'),
        sa.Column('match_status', sa.String(length=50), nullable=False, server_default='UNKNOWN'),
        sa.Column('confidence', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('bbox', sa.JSON(), nullable=True),
        sa.Column('face_crop_path', sa.String(length=255), nullable=True),
        sa.Column('timestamp', sa.DateTime(timezone=True), nullable=False),
        sa.Column('video_timestamp_sec', sa.Float(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.ForeignKeyConstraint(['camera_id'], ['cameras.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['analysis_id'], ['video_analysis_jobs.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['identity_id'], ['person_identities.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_face_recognition_records_source_type'), 'face_recognition_records', ['source_type'], unique=False)
    op.create_index(op.f('ix_face_recognition_records_camera_id'), 'face_recognition_records', ['camera_id'], unique=False)
    op.create_index(op.f('ix_face_recognition_records_analysis_id'), 'face_recognition_records', ['analysis_id'], unique=False)
    op.create_index(op.f('ix_face_recognition_records_person_track_id'), 'face_recognition_records', ['person_track_id'], unique=False)
    op.create_index(op.f('ix_face_recognition_records_identity_id'), 'face_recognition_records', ['identity_id'], unique=False)
    op.create_index(op.f('ix_face_recognition_records_identity_name'), 'face_recognition_records', ['identity_name'], unique=False)
    op.create_index(op.f('ix_face_recognition_records_match_status'), 'face_recognition_records', ['match_status'], unique=False)
    op.create_index(op.f('ix_face_recognition_records_timestamp'), 'face_recognition_records', ['timestamp'], unique=False)
    op.create_index(op.f('ix_face_recognition_records_created_at'), 'face_recognition_records', ['created_at'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_face_recognition_records_created_at'), table_name='face_recognition_records')
    op.drop_index(op.f('ix_face_recognition_records_timestamp'), table_name='face_recognition_records')
    op.drop_index(op.f('ix_face_recognition_records_match_status'), table_name='face_recognition_records')
    op.drop_index(op.f('ix_face_recognition_records_identity_name'), table_name='face_recognition_records')
    op.drop_index(op.f('ix_face_recognition_records_identity_id'), table_name='face_recognition_records')
    op.drop_index(op.f('ix_face_recognition_records_person_track_id'), table_name='face_recognition_records')
    op.drop_index(op.f('ix_face_recognition_records_analysis_id'), table_name='face_recognition_records')
    op.drop_index(op.f('ix_face_recognition_records_camera_id'), table_name='face_recognition_records')
    op.drop_index(op.f('ix_face_recognition_records_source_type'), table_name='face_recognition_records')
    op.drop_table('face_recognition_records')

    op.drop_index(op.f('ix_person_identities_active'), table_name='person_identities')
    op.drop_index(op.f('ix_person_identities_external_reference'), table_name='person_identities')
    op.drop_index(op.f('ix_person_identities_category'), table_name='person_identities')
    op.drop_index(op.f('ix_person_identities_display_name'), table_name='person_identities')
    op.drop_table('person_identities')
