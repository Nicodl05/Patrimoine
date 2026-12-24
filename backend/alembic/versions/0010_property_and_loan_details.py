"""Details of a property and of a loan; a loan may compute its remaining capital."""

import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"


def upgrade() -> None:
    # Plain added columns: recreating these tables would cascade to their history.
    for column in (
        sa.Column("purchase_date", sa.Date),
        sa.Column("notary_fees_cents", sa.Integer),
        sa.Column("surface_m2", sa.Text),
        sa.Column("home_insurer", sa.String(80)),
        sa.Column("home_insurance_cents", sa.Integer),
        sa.Column("home_insurance_frequency", sa.String(10)),
    ):
        op.add_column("investments", column)
    for column in (
        sa.Column("lender", sa.String(80)),
        sa.Column("principal_cents", sa.Integer),
        sa.Column("rate_bp", sa.Integer),
        sa.Column("start_date", sa.Date),
        sa.Column("duration_months", sa.Integer),
        sa.Column("borrower_insurer", sa.String(80)),
        sa.Column("borrower_insurance_cents", sa.Integer),
        sa.Column("balance_mode", sa.String(10), nullable=False, server_default="manual"),
        sa.Column("auto_since", sa.Date),
    ):
        op.add_column("loans", column)
