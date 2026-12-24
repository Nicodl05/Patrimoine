"""Refuse quantities and prices that are not plain decimal texts."""

from alembic import op

revision = "0007"
down_revision = "0006"


def upgrade() -> None:
    with op.batch_alter_table("investment_lines") as batch:
        for column in ("quantity", "unit_cost", "last_price"):
            batch.create_check_constraint(
                f"ck_investment_lines_{column}",
                f"{column} IS NULL OR (typeof({column}) = 'text' AND length({column}) <= 18"
                f" AND {column} GLOB '[0-9]*' AND {column} NOT GLOB '*[^0-9.]*'"
                f" AND {column} NOT GLOB '*.*.*')",
            )
