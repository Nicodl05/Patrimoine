"""Colour keys of the default boxes, following the design charter."""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"

# (id and name seeded by 0002, seeded colour, new colour). The ids are those of the bulk
# insert: the savings box, last one, cannot be deleted, so SQLite never reuses them.
COLORS: tuple[tuple[int, str, str, str], ...] = (
    (1, "Revenus", "green", "cyan"),
    (4, "Alimentation", "orange", "green"),
    (5, "Transport", "blue", "orange"),
    (6, "Abonnements & télécom", "violet", "blue"),
    (7, "Assurances", "cyan", "red"),
    (8, "Santé", "red", "lime"),
    (9, "Loisirs & sorties", "pink", "violet"),
    (10, "Vacances", "amber", "pink"),
    (11, "Cadeaux", "fuchsia", "amber"),
    (12, "Soins personnels", "teal", "fuchsia"),
    (15, "Épargne", "lime", "teal"),
)


def upgrade() -> None:
    # Only seeded boxes, still live, keeping their name and seeded colour.
    statement = sa.text(
        "UPDATE boxes SET color = :new "
        "WHERE id = :id AND name = :name AND color = :old AND deleted_at IS NULL"
    )
    for box_id, name, old, new in COLORS:
        op.execute(statement.bindparams(id=box_id, name=name, old=old, new=new))
