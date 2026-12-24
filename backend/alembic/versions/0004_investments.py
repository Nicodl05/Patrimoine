"""Investments and the dated history of their value."""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade() -> None:
    op.create_table(
        "investments",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("type", sa.String(20), nullable=False),
        sa.Column("owner_id", sa.Integer),
        sa.Column("value_cents", sa.Integer, nullable=False),
        sa.Column("monthly_contribution_cents", sa.Integer, nullable=False),
        sa.Column("note", sa.Text, nullable=False),
        sa.Column("deleted_at", sa.DateTime),
        sa.PrimaryKeyConstraint("id", name="pk_investments"),
        sa.ForeignKeyConstraint(
            ["owner_id"], ["members.id"], name="fk_investments_owner_id", ondelete="CASCADE"
        ),
    )
    op.create_table(
        "investment_snapshots",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("investment_id", sa.Integer, nullable=False),
        sa.Column("on_date", sa.Date, nullable=False),
        sa.Column("value_cents", sa.Integer, nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_investment_snapshots"),
        sa.UniqueConstraint(
            "investment_id", "on_date", name="uq_investment_snapshots_investment_id"
        ),
        sa.ForeignKeyConstraint(
            ["investment_id"],
            ["investments.id"],
            name="fk_investment_snapshots_investment_id",
            ondelete="CASCADE",
        ),
    )
