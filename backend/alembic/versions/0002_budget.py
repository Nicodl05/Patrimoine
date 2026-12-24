"""Budget boxes and lines, with the default boxes of spec 4.2."""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"

# (name, icon key, colour key, special kind), in display order.
DEFAULT_BOXES: tuple[tuple[str, str, str, str | None], ...] = (
    ("Revenus", "income", "green", "income"),
    ("Impôts", "tax", "slate", "tax"),
    ("Logement", "home", "indigo", "housing"),
    ("Alimentation", "cart", "orange", None),
    ("Transport", "car", "blue", None),
    ("Abonnements & télécom", "phone", "violet", None),
    ("Assurances", "shield", "cyan", None),
    ("Santé", "health", "red", None),
    ("Loisirs & sorties", "leisure", "pink", None),
    ("Vacances", "vacation", "amber", None),
    ("Cadeaux", "gift", "fuchsia", None),
    ("Soins personnels", "care", "teal", None),
    ("Frais bancaires", "bank", "brown", None),
    ("Autres", "other", "gray", None),
    ("Épargne", "savings", "lime", "saving"),
)


def upgrade() -> None:
    boxes = op.create_table(
        "boxes",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("name", sa.String(50), nullable=False),
        sa.Column("icon", sa.String(32), nullable=False),
        sa.Column("color", sa.String(32), nullable=False),
        sa.Column("position", sa.Integer, nullable=False),
        sa.Column("special_kind", sa.String(10)),
        sa.Column("deleted_at", sa.DateTime),
        sa.PrimaryKeyConstraint("id", name="pk_boxes"),
        sa.UniqueConstraint("special_kind", name="uq_boxes_special_kind"),
    )
    op.create_table(
        "budget_lines",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("box_id", sa.Integer, nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("amount_cents", sa.Integer, nullable=False),
        sa.Column("frequency", sa.String(10), nullable=False),
        sa.Column("owner_id", sa.Integer),
        sa.Column("split_mode", sa.String(10), nullable=False),
        sa.Column("fixed_first_cents", sa.Integer),
        sa.Column("fixed_second_cents", sa.Integer),
        sa.Column("counts_in_split", sa.Boolean, nullable=False),
        sa.Column("is_provision", sa.Boolean, nullable=False),
        sa.Column("note", sa.Text, nullable=False),
        sa.Column("position", sa.Integer, nullable=False),
        sa.Column("deleted_at", sa.DateTime),
        sa.Column("undo_box_id", sa.Integer),
        sa.PrimaryKeyConstraint("id", name="pk_budget_lines"),
        sa.ForeignKeyConstraint(
            ["box_id"], ["boxes.id"], name="fk_budget_lines_box_id", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["owner_id"], ["members.id"], name="fk_budget_lines_owner_id", ondelete="CASCADE"
        ),
    )
    op.create_index("ix_budget_lines_box_id", "budget_lines", ["box_id"])
    op.bulk_insert(
        boxes,
        [
            {"name": name, "icon": icon, "color": color, "position": position, "special_kind": kind}
            for position, (name, icon, color, kind) in enumerate(DEFAULT_BOXES)
        ],
    )
