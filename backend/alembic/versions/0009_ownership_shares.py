"""Common investments and loans may be owned in unequal shares."""

import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"


def upgrade() -> None:
    for table in ("investments", "loans"):
        op.add_column(table, sa.Column("ownership_first_bp", sa.Integer))
