"""What is created with the household, all at 0: the members type the amounts."""

from collections.abc import Sequence
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from foyer.db.models import Box, BudgetLine, Member
from foyer.domain import budget as rules
from foyer.domain.investments import InvestmentType
from foyer.services import budget, investments

# (label, frequency, is provision, one personal line per member). "{name}" is the first name.
_Line = tuple[str, rules.Frequency, bool, bool]

# Keyed by the box names seeded by migration 0002.
DEFAULT_LINES: dict[str, tuple[_Line, ...]] = {
    "Revenus": (
        ("Salaire {name}", "monthly", False, True),
        ("Autres revenus", "monthly", False, False),
    ),
    "Impôts": (("Impôt sur le revenu {name}", "monthly", False, True),),
    "Logement": (
        ("Prêt immobilier", "monthly", False, False),
        ("Charges", "quarterly", False, False),
        ("Taxe foncière", "annual", False, False),
        ("Électricité & gaz", "monthly", False, False),
        ("Eau", "monthly", False, False),
        ("Assurance habitation", "annual", False, False),
    ),
    "Alimentation": (
        ("Courses", "monthly", False, False),
        ("Cantine / déjeuners", "monthly", False, False),
    ),
    "Transport": (
        ("Carburant", "monthly", False, False),
        ("Transports en commun", "monthly", False, False),
        ("Parking", "monthly", False, False),
        ("Entretien", "annual", False, False),
    ),
    "Abonnements & télécom": (
        ("Internet", "monthly", False, False),
        ("Mobile {name}", "monthly", False, True),
        ("Vidéo et musique", "monthly", False, False),
    ),
    "Assurances": (
        ("Assurance auto", "annual", False, False),
        ("Responsabilité civile", "annual", False, False),
    ),
    "Santé": (
        ("Mutuelle {name}", "monthly", False, True),
        ("Pharmacie et consultations", "monthly", False, False),
    ),
    "Loisirs & sorties": (
        ("Restaurants", "monthly", False, False),
        ("Sorties et culture", "monthly", False, False),
        ("Sport", "monthly", False, False),
    ),
    "Vacances": (("Voyages", "annual", True, False),),
    "Cadeaux": (("Cadeaux et fêtes", "annual", True, False),),
    "Soins personnels": (("Coiffeur et soins {name}", "monthly", False, True),),
    "Frais bancaires": (
        ("Frais de compte", "monthly", False, False),
        ("Carte bancaire {name}", "annual", False, True),
    ),
    "Autres": (("Dépenses diverses", "monthly", False, False),),
    "Épargne": (
        ("Épargne commune", "monthly", False, False),
        ("Épargne {name}", "monthly", False, True),
    ),
}


# Placeholders; migration 0005 creates the same ones for households that already exist.
DEFAULT_INVESTMENTS: tuple[tuple[str, InvestmentType], ...] = (
    ("Assurance-vie", "assurance_vie"),
    ("PEA", "pea"),
    ("CTO", "cto"),
    ("SCPI", "scpi"),
)


def add_default_investments(db: Session, day: date) -> None:
    """Common placeholders at 0. Only called when the household is created."""
    for name, kind in DEFAULT_INVESTMENTS:
        data = investments.InvestmentData(name=name, type=kind, value_cents=0)
        investments.add_investment(db, data, day)


def add_default_lines(db: Session, household: Sequence[Member]) -> None:
    """Fill the default boxes. Only called when the household is created, hence only once."""
    boxes = {name: box_id for box_id, name in db.execute(select(Box.id, Box.name))}
    for box_name, lines in DEFAULT_LINES.items():
        for label, frequency, provision, personal in lines:
            for member in household if personal else (None,):
                budget.add_line(
                    db,
                    budget.LineData(
                        box_id=boxes[box_name],
                        name=label if member is None else label.format(name=member.name),
                        amount_cents=0,
                        frequency=frequency,
                        owner_id=None if member is None else member.id,
                        is_provision=provision,
                    ),
                )
                db.flush()


def rename_default_lines(db: Session, member_id: int, old: str, new: str) -> None:
    """Follow a first name change on personal lines still at 0 with their generated label."""
    labels = {
        label.format(name=old): label.format(name=new)
        for lines in DEFAULT_LINES.values()
        for label, _, _, personal in lines
        if personal
    }
    own = select(BudgetLine).where(
        BudgetLine.owner_id == member_id,
        BudgetLine.amount_cents == 0,
        BudgetLine.name.in_(labels),
    )
    for line in db.scalars(own):
        line.name = labels[line.name]
