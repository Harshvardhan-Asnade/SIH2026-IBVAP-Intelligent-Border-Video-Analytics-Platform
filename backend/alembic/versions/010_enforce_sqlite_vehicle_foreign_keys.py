"""enforce sqlite foreign keys for vehicles in anpr_records and events

Revision ID: 010_vehicle_fks
Revises: 009_officer_response
Create Date: 2026-09-05 23:45:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '010_vehicle_fks'
down_revision: Union[str, None] = '009_officer_response'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Use batch_alter_table for SQLite schema recreation with foreign key constraints
    with op.batch_alter_table('anpr_records') as batch_op:
        batch_op.create_foreign_key(
            'fk_anpr_records_vehicle_id',
            'vehicles',
            ['vehicle_id'],
            ['id'],
            ondelete='SET NULL',
        )

    with op.batch_alter_table('events') as batch_op:
        batch_op.create_foreign_key(
            'fk_events_vehicle_id',
            'vehicles',
            ['vehicle_id'],
            ['id'],
            ondelete='SET NULL',
        )


def downgrade() -> None:
    with op.batch_alter_table('events') as batch_op:
        batch_op.drop_constraint('fk_events_vehicle_id', type_='foreignkey')

    with op.batch_alter_table('anpr_records') as batch_op:
        batch_op.drop_constraint('fk_anpr_records_vehicle_id', type_='foreignkey')
