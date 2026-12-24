"""A loan may name the budget line that repays it."""

import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"


def upgrade() -> None:
    # No foreign key: adding one recreates the table, which cascades to its history.
    # The startup purge clears the references to the lines it removes.
    op.add_column("loans", sa.Column("repayment_line_id", sa.Integer))
