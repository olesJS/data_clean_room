"""add_expired_status

Revision ID: a1b2c3d4e5f6
Revises: 436c85ba9928
Create Date: 2026-11-30 23:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, Sequence[str], None] = "436c85ba9928"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Also add retention_until column to datasets
RETENTION_COLUMN = "retention_until"


def upgrade() -> None:
    """Add EXPIRED to exchange_request_status_enum and retention_until to datasets."""
    bind = op.get_bind()

    # PostgreSQL requires explicit ALTER TYPE to add enum values
    if bind.dialect.name == "postgresql":
        bind.execute(
            sa.text(
                "ALTER TYPE exchange_request_status_enum "
                "ADD VALUE IF NOT EXISTS 'EXPIRED'"
            )
        )

    # Add retention_until column to datasets (nullable)
    op.add_column(
        "datasets",
        sa.Column(RETENTION_COLUMN, sa.Date(), nullable=True),
    )


def downgrade() -> None:
    """Remove retention_until column (enum value cannot be removed in PostgreSQL)."""
    op.drop_column("datasets", RETENTION_COLUMN)
