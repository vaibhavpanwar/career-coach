"""add users hashed_password

Revision ID: dc29e18f0615
Revises: 170df80cf664
Create Date: 2026-07-30 17:58:55.754713

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "dc29e18f0615"
down_revision: Union[str, Sequence[str], None] = "170df80cf664"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {col["name"] for col in inspector.get_columns("users")}
    if "hashed_password" not in columns:
        op.add_column(
            "users",
            sa.Column(
                "hashed_password",
                sa.String(length=255),
                nullable=False,
                server_default="",
            ),
        )
        op.alter_column("users", "hashed_password", server_default=None)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("users", "hashed_password")
