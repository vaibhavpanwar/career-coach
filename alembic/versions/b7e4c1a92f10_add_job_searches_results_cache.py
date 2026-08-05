"""add job_searches results cache and lookup indexes

Revision ID: b7e4c1a92f10
Revises: 5a165a90bb56
Create Date: 2026-08-05 19:20:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "b7e4c1a92f10"
down_revision: Union[str, Sequence[str], None] = "5a165a90bb56"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "job_searches",
        sa.Column(
            "results",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
    )
    op.create_index(
        "ix_job_searches_user_created",
        "job_searches",
        ["user_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_job_searches_user_query_country_created",
        "job_searches",
        ["user_id", "query", "country", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_job_searches_user_query_country_created",
        table_name="job_searches",
    )
    op.drop_index("ix_job_searches_user_created", table_name="job_searches")
    op.drop_column("job_searches", "results")
