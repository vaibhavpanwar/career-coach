"""add recommended job status

Revision ID: c8f1a2b3d4e5
Revises: a1b2c3d4e5f6
Create Date: 2026-08-08 16:50:00.000000

"""

from typing import Sequence, Union

from alembic import op

revision: str = "c8f1a2b3d4e5"
down_revision: Union[str, Sequence[str], None] = "a1b2c3d4e5f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TYPE job_status ADD VALUE IF NOT EXISTS 'RECOMMENDED'")


def downgrade() -> None:
    # Postgres cannot remove an enum value safely without recreating the type.
    # Leave RECOMMENDED in place; app simply stops writing it.
    pass
