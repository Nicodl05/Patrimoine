"""Manual allocations of investments, and placeholders for households that have none.

Being a migration, the placeholders are created once: deleted ones never come back.
"""

from datetime import datetime
from zoneinfo import ZoneInfo

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"

# Frozen copy of the household defaults: (name, type, asset classes).
_PLACEHOLDERS = (
    ("Assurance-vie", "assurance_vie", "{}"),
    ("PEA", "pea", "{}"),
    ("CTO", "cto", "{}"),
    ("SCPI", "scpi", '{"real_estate": 10000}'),
)


def upgrade() -> None:
    for column in ("zones", "asset_classes"):
        op.add_column(
            "investments", sa.Column(column, sa.JSON, nullable=False, server_default="{}")
        )
    db = op.get_bind()
    has_members = db.execute(sa.text("SELECT 1 FROM members LIMIT 1")).first()
    has_investments = db.execute(sa.text("SELECT 1 FROM investments LIMIT 1")).first()
    if not has_members or has_investments:
        return
    today = datetime.now(ZoneInfo("Europe/Paris")).date().isoformat()
    for name, kind, asset_classes in _PLACEHOLDERS:
        row = db.execute(
            sa.text(
                "INSERT INTO investments (name, type, value_cents, monthly_contribution_cents,"
                " note, asset_classes) VALUES (:name, :type, 0, 0, '', :asset_classes)"
            ),
            {"name": name, "type": kind, "asset_classes": asset_classes},
        )
        db.execute(
            sa.text(
                "INSERT INTO investment_snapshots (investment_id, on_date, value_cents)"
                " VALUES (:id, :day, 0)"
            ),
            {"id": row.lastrowid, "day": today},
        )
