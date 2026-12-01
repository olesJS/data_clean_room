"""add_expired_status

Revision ID: a1b2c3d4e5f6
Revises: 9c2f7a1b4d80
Create Date: 2026-11-30 23:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, Sequence[str], None] = "9c2f7a1b4d80"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add EXPIRED value to exchange_request_status_enum."""
    bind = op.get_bind()

    # PostgreSQL requires explicit ALTER TYPE to add enum values
    if bind.dialect.name == "postgresql":
        bind.execute(
            sa.text(
                "ALTER TYPE exchange_request_status_enum "
                "ADD VALUE IF NOT EXISTS 'EXPIRED'"
            )
        )


def downgrade() -> None:
    """Enum value cannot be removed in PostgreSQL."""
    pass
