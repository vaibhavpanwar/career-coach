"""drop github plaintext access_token

Revision ID: 25453a7412cc
Revises: e5b1552ff2b1
Create Date: 2026-08-04 12:45:13.092724

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "25453a7412cc"
down_revision: Union[str, Sequence[str], None] = "e5b1552ff2b1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "github_connections",
        "access_token_encrypted",
        existing_type=sa.LargeBinary(),
        nullable=False,
    )
    op.drop_column("github_connections", "access_token")


def downgrade() -> None:
    op.add_column(
        "github_connections",
        sa.Column(
            "access_token",
            sa.String(length=1024),
            nullable=False,
            server_default="",
        ),
    )
    op.alter_column(
        "github_connections",
        "access_token_encrypted",
        existing_type=sa.LargeBinary(),
        nullable=True,
    )
    op.alter_column("github_connections", "access_token", server_default=None)
