"""dataset_expired_fields

UC-13 (SCRUM-81): datasets.expired_at / expired_by, filled when a dataset
moves to "expired" (contract-sprint-4-uc12-uc13.md, section 1.1).

Revision ID: b7e4d2c9f1a3
Revises: a1b2c3d4e5f6
Create Date: 2026-12-01 12:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b7e4d2c9f1a3"
down_revision: Union[str, Sequence[str], None] = "a1b2c3d4e5f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("datasets", sa.Column("expired_at", sa.DateTime(), nullable=True))
    op.add_column(
        "datasets", sa.Column("expired_by", sa.String(length=255), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("datasets", "expired_by")
    op.drop_column("datasets", "expired_at")
