"""dataset_card_metadata

UC-12 (SCRUM-82): datasets.description / column_semantics for the catalog
card (contract-sprint-4-uc12-uc13.md, section 1.1).

Revision ID: c3f8a6e2d4b1
Revises: b7e4d2c9f1a3
Create Date: 2026-12-01 15:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c3f8a6e2d4b1"
down_revision: Union[str, Sequence[str], None] = "b7e4d2c9f1a3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("datasets", sa.Column("description", sa.Text(), nullable=True))
    op.add_column("datasets", sa.Column("column_semantics", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("datasets", "column_semantics")
    op.drop_column("datasets", "description")
