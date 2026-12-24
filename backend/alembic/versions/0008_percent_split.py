"""Common lines may be split by percentage."""

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"


def upgrade() -> None:
    op.add_column("budget_lines", sa.Column("percent_first_bp", sa.Integer))
