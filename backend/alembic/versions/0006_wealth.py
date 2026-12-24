"""Holding lines, loans with their history, and the purchase price of a property."""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"


def upgrade() -> None:
    op.add_column("investments", sa.Column("purchase_price_cents", sa.Integer))
    op.create_table(
        "investment_lines",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("investment_id", sa.Integer, nullable=False),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("isin", sa.String(12)),
        sa.Column("quantity", sa.Text),
        sa.Column("unit_cost", sa.Text),
        sa.Column("last_price", sa.Text),
        sa.Column("cash_cents", sa.Integer),
        sa.Column("price_date", sa.Date),
        sa.Column("price_source", sa.String(10)),
        sa.Column("deleted_at", sa.DateTime),
        sa.PrimaryKeyConstraint("id", name="pk_investment_lines"),
        sa.ForeignKeyConstraint(
            ["investment_id"],
            ["investments.id"],
            name="fk_investment_lines_investment_id",
            ondelete="CASCADE",
        ),
    )
    op.create_index("ix_investment_lines_investment_id", "investment_lines", ["investment_id"])
    op.create_table(
        "loans",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("owner_id", sa.Integer),
        sa.Column("remaining_cents", sa.Integer, nullable=False),
        sa.Column("monthly_payment_cents", sa.Integer),
        sa.Column("note", sa.Text, nullable=False),
        sa.Column("deleted_at", sa.DateTime),
        sa.PrimaryKeyConstraint("id", name="pk_loans"),
        sa.ForeignKeyConstraint(
            ["owner_id"], ["members.id"], name="fk_loans_owner_id", ondelete="CASCADE"
        ),
    )
    op.create_table(
        "loan_snapshots",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("loan_id", sa.Integer, nullable=False),
        sa.Column("on_date", sa.Date, nullable=False),
        sa.Column("remaining_cents", sa.Integer, nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_loan_snapshots"),
        sa.UniqueConstraint("loan_id", "on_date", name="uq_loan_snapshots_loan_id"),
        sa.ForeignKeyConstraint(
            ["loan_id"], ["loans.id"], name="fk_loan_snapshots_loan_id", ondelete="CASCADE"
        ),
    )
