"""create vehicles and vehicle sightings tables, link to anpr and events

Revision ID: 008_vehicles
Revises: 007_cases
Create Date: 2026-09-05 19:30:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '008_vehicles'
down_revision: Union[str, None] = '007_cases'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create vehicles table
    op.create_table(
        'vehicles',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('plate_number', sa.String(length=32), nullable=True),
        sa.Column('plate_confidence', sa.Float(), nullable=True),
        sa.Column('vehicle_type', sa.String(length=50), nullable=False, server_default='car'),
        sa.Column('camera_id', sa.String(length=36), nullable=True),
        sa.Column('analysis_id', sa.String(length=36), nullable=True),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='ACTIVE'),
        sa.Column('first_seen', sa.DateTime(timezone=True), nullable=False),
        sa.Column('last_seen', sa.DateTime(timezone=True), nullable=False),
        sa.Column('last_bbox', sa.JSON(), nullable=True),
        sa.Column('last_track_id', sa.Integer(), nullable=True),
        sa.Column('crop_path', sa.String(length=255), nullable=True),
        sa.Column('total_sightings', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.ForeignKeyConstraint(['camera_id'], ['cameras.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['analysis_id'], ['video_analysis_jobs.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_vehicles_plate_number'), 'vehicles', ['plate_number'], unique=False)
    op.create_index(op.f('ix_vehicles_vehicle_type'), 'vehicles', ['vehicle_type'], unique=False)
    op.create_index(op.f('ix_vehicles_camera_id'), 'vehicles', ['camera_id'], unique=False)
    op.create_index(op.f('ix_vehicles_analysis_id'), 'vehicles', ['analysis_id'], unique=False)
    op.create_index(op.f('ix_vehicles_status'), 'vehicles', ['status'], unique=False)
    op.create_index(op.f('ix_vehicles_first_seen'), 'vehicles', ['first_seen'], unique=False)
    op.create_index(op.f('ix_vehicles_last_seen'), 'vehicles', ['last_seen'], unique=False)
    op.create_index(op.f('ix_vehicles_last_track_id'), 'vehicles', ['last_track_id'], unique=False)
    op.create_index(op.f('ix_vehicles_created_at'), 'vehicles', ['created_at'], unique=False)

    # 2. Create vehicle_sightings table
    op.create_table(
        'vehicle_sightings',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('vehicle_id', sa.String(length=36), nullable=False),
        sa.Column('source_type', sa.String(length=50), nullable=False, server_default='LIVE'),
        sa.Column('camera_id', sa.String(length=36), nullable=True),
        sa.Column('analysis_id', sa.String(length=36), nullable=True),
        sa.Column('track_id', sa.Integer(), nullable=True),
        sa.Column('plate_number', sa.String(length=32), nullable=True),
        sa.Column('plate_confidence', sa.Float(), nullable=True),
        sa.Column('vehicle_type', sa.String(length=50), nullable=False, server_default='car'),
        sa.Column('bbox', sa.JSON(), nullable=True),
        sa.Column('crop_path', sa.String(length=255), nullable=True),
        sa.Column('timestamp', sa.DateTime(timezone=True), nullable=False),
        sa.Column('video_timestamp_sec', sa.Float(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.ForeignKeyConstraint(['vehicle_id'], ['vehicles.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['camera_id'], ['cameras.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['analysis_id'], ['video_analysis_jobs.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_vehicle_sightings_vehicle_id'), 'vehicle_sightings', ['vehicle_id'], unique=False)
    op.create_index(op.f('ix_vehicle_sightings_source_type'), 'vehicle_sightings', ['source_type'], unique=False)
    op.create_index(op.f('ix_vehicle_sightings_camera_id'), 'vehicle_sightings', ['camera_id'], unique=False)
    op.create_index(op.f('ix_vehicle_sightings_analysis_id'), 'vehicle_sightings', ['analysis_id'], unique=False)
    op.create_index(op.f('ix_vehicle_sightings_track_id'), 'vehicle_sightings', ['track_id'], unique=False)
    op.create_index(op.f('ix_vehicle_sightings_plate_number'), 'vehicle_sightings', ['plate_number'], unique=False)
    op.create_index(op.f('ix_vehicle_sightings_timestamp'), 'vehicle_sightings', ['timestamp'], unique=False)

    # 3. Add vehicle_id to anpr_records table
    op.add_column('anpr_records', sa.Column('vehicle_id', sa.String(length=36), nullable=True))
    op.create_foreign_key('fk_anpr_records_vehicle_id', 'anpr_records', 'vehicles', ['vehicle_id'], ['id'], ondelete='SET NULL')
    op.create_index(op.f('ix_anpr_records_vehicle_id'), 'anpr_records', ['vehicle_id'], unique=False)

    # 4. Add vehicle_id to events table
    op.add_column('events', sa.Column('vehicle_id', sa.String(length=36), nullable=True))
    op.create_foreign_key('fk_events_vehicle_id', 'events', 'vehicles', ['vehicle_id'], ['id'], ondelete='SET NULL')
    op.create_index(op.f('ix_events_vehicle_id'), 'events', ['vehicle_id'], unique=False)


def downgrade() -> None:
    # Drop foreign key and column from events
    op.drop_index(op.f('ix_events_vehicle_id'), table_name='events')
    op.drop_constraint('fk_events_vehicle_id', 'events', type_='foreignkey')
    op.drop_column('events', 'vehicle_id')

    # Drop foreign key and column from anpr_records
    op.drop_index(op.f('ix_anpr_records_vehicle_id'), table_name='anpr_records')
    op.drop_constraint('fk_anpr_records_vehicle_id', 'anpr_records', type_='foreignkey')
    op.drop_column('anpr_records', 'vehicle_id')

    # Drop vehicle_sightings table
    op.drop_index(op.f('ix_vehicle_sightings_timestamp'), table_name='vehicle_sightings')
    op.drop_index(op.f('ix_vehicle_sightings_plate_number'), table_name='vehicle_sightings')
    op.drop_index(op.f('ix_vehicle_sightings_track_id'), table_name='vehicle_sightings')
    op.drop_index(op.f('ix_vehicle_sightings_analysis_id'), table_name='vehicle_sightings')
    op.drop_index(op.f('ix_vehicle_sightings_camera_id'), table_name='vehicle_sightings')
    op.drop_index(op.f('ix_vehicle_sightings_source_type'), table_name='vehicle_sightings')
    op.drop_index(op.f('ix_vehicle_sightings_vehicle_id'), table_name='vehicle_sightings')
    op.drop_table('vehicle_sightings')

    # Drop vehicles table
    op.drop_index(op.f('ix_vehicles_created_at'), table_name='vehicles')
    op.drop_index(op.f('ix_vehicles_last_track_id'), table_name='vehicles')
    op.drop_index(op.f('ix_vehicles_last_seen'), table_name='vehicles')
    op.drop_index(op.f('ix_vehicles_first_seen'), table_name='vehicles')
    op.drop_index(op.f('ix_vehicles_status'), table_name='vehicles')
    op.drop_index(op.f('ix_vehicles_analysis_id'), table_name='vehicles')
    op.drop_index(op.f('ix_vehicles_camera_id'), table_name='vehicles')
    op.drop_index(op.f('ix_vehicles_vehicle_type'), table_name='vehicles')
    op.drop_index(op.f('ix_vehicles_plate_number'), table_name='vehicles')
    op.drop_table('vehicles')
