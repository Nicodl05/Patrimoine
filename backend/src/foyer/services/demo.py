"""Demo mode (FOYER_DEMO=1): a fictitious couple in its own database file."""

from dataclasses import dataclass
from datetime import date

from sqlalchemy import func, select

from foyer.auth.passwords import PUBLIC_DEMO_PASSWORDS
from foyer.db.models import Box, BudgetLine, Investment, Loan, Member
from foyer.domain import budget as rules
from foyer.domain.investments import AssetClass, InvestmentType, Zone
from foyer.services import budget, holdings, investments, loans, members
from foyer.services.context import AppContext

# Public, fictitious credentials, only ever valid on the demo database.
DEMO_MEMBERS = (
    members.NewMember("Alex", "#2563eb", PUBLIC_DEMO_PASSWORDS[0]),
    members.NewMember("Sam", "#db2777", PUBLIC_DEMO_PASSWORDS[1]),
)

_ALEX, _SAM = 0, 1

# box name: (label, cents, frequency, owner index or None, split mode, is provision)
_Row = tuple[str, int, rules.Frequency, int | None, rules.SplitMode, bool]
_LINES: dict[str, tuple[_Row, ...]] = {
    "Revenus": (
        ("Salaire Alex", 285_000, "monthly", _ALEX, "equal", False),
        ("Salaire Sam", 231_000, "monthly", _SAM, "equal", False),
    ),
    "Impôts": (
        ("Impôt sur le revenu Alex", 21_800, "monthly", _ALEX, "equal", False),
        ("Impôt sur le revenu Sam", 13_900, "monthly", _SAM, "equal", False),
    ),
    "Logement": (
        ("Prêt immobilier", 112_000, "monthly", None, "income", False),
        ("Charges de copropriété", 42_000, "quarterly", None, "income", False),
        ("Taxe foncière", 96_000, "annual", None, "income", False),
        ("Électricité", 8_400, "monthly", None, "equal", False),
    ),
    "Alimentation": (
        ("Courses", 52_000, "monthly", None, "equal", False),
        ("Marché et fromager", 9_000, "monthly", None, "equal", False),
        ("Déjeuners au travail", 7_500, "monthly", _ALEX, "equal", False),
    ),
    "Transport": (
        ("Parking", 9_500, "monthly", None, "equal", False),
        ("Carte de transport", 8_880, "monthly", _SAM, "equal", False),
        ("Carburant", 8_000, "monthly", None, "equal", False),
    ),
    "Abonnements & télécom": (
        ("Internet", 3_499, "monthly", None, "equal", False),
        ("Mobile Alex", 1_599, "monthly", _ALEX, "equal", False),
        ("Mobile Sam", 1_299, "monthly", _SAM, "equal", False),
        ("Vidéo en ligne", 1_399, "monthly", None, "equal", False),
    ),
    "Assurances": (
        ("Assurance habitation", 24_600, "annual", None, "equal", False),
        ("Assurance auto", 58_800, "annual", None, "equal", False),
    ),
    "Santé": (("Mutuelle Sam", 3_850, "monthly", _SAM, "equal", False),),
    "Loisirs & sorties": (
        ("Restaurants", 16_000, "monthly", None, "equal", False),
        ("Salle de sport", 3_990, "monthly", _ALEX, "equal", False),
        ("Cours de poterie", 12_000, "quarterly", _SAM, "equal", False),
    ),
    "Vacances": (("Vacances d'été", 216_000, "annual", None, "income", True),),
    "Cadeaux": (("Cadeaux et fêtes", 60_000, "annual", None, "equal", True),),
    "Soins personnels": (("Coiffeur", 4_500, "monthly", _SAM, "equal", False),),
    "Frais bancaires": (("Cotisation de carte", 4_400, "annual", _ALEX, "equal", False),),
    "Épargne": (
        ("Livret commun", 30_000, "monthly", None, "equal", False),
        ("Épargne Alex", 25_000, "monthly", _ALEX, "equal", False),
        ("Épargne Sam", 15_000, "monthly", _SAM, "equal", False),
    ),
}


@dataclass(frozen=True)
class _Holding:
    name: str
    type: InvestmentType
    owner: int | None
    monthly_cents: int
    values: tuple[int, ...]  # at the end of each of the last months
    zones: dict[Zone, int]
    asset_classes: dict[AssetClass, int]


# Fictitious allocations.
_INVESTMENTS: tuple[_Holding, ...] = (
    _Holding(
        "PEA Alex",
        "pea",
        _ALEX,
        15_000,
        (820_000, 851_000, 839_000, 874_000, 902_000, 931_000),
        {"france": 3_500, "europe_ex_france": 4_000, "usa": 2_500},
        {"equity": 9_800, "cash": 200},
    ),
    _Holding(
        "Livret commun",
        "livret",
        None,
        30_000,
        (600_000, 630_000, 660_000, 640_000, 670_000, 700_000),
        {"france": 10_000},
        {"cash": 10_000},
    ),
    _Holding(
        "Assurance-vie Sam",
        "assurance_vie",
        _SAM,
        10_000,
        (1_210_000, 1_224_000, 1_231_000, 1_252_000, 1_265_000, 1_281_000),
        {"france": 4_000, "europe_ex_france": 1_500, "usa": 2_000, "emerging": 500},
        {"euro_fund": 6_000, "equity": 3_000, "bonds": 1_000},
    ),
    _Holding(
        "SCPI commune",
        "scpi",
        None,
        5_000,
        (500_000, 500_000, 505_000, 505_000, 510_000, 510_000),
        {"france": 7_000, "europe_ex_france": 3_000},
        {"real_estate": 10_000},
    ),
    _Holding(
        "Portefeuille crypto",
        "crypto",
        _ALEX,
        0,
        (90_000, 76_000, 104_000, 98_000),
        {},
        {"other": 10_000},
    ),
    _Holding(
        "Appartement",
        "real_estate",
        None,
        0,
        (24_000_000, 24_000_000, 24_200_000, 24_200_000, 24_500_000, 24_500_000),
        {"france": 10_000},
        {"real_estate": 10_000},
    ),
    _Holding(
        "CTO Sam",
        "cto",
        _SAM,
        5_000,
        (250_000, 262_000, 258_000, 271_000, 280_000, 284_000),
        {"usa": 7_000, "europe_ex_france": 3_000},
        {"equity": 10_000},
    ),
)


def _security(name: str, isin: str, quantity: str, cost: str, price: str) -> holdings.LineData:
    return holdings.LineData(
        "security", name, isin=isin, quantity=quantity, unit_cost=cost, last_price=price
    )


def _cash(cents: int) -> holdings.LineData:
    return holdings.LineData("cash", "Liquidités", cash_cents=cents)


# Fictitious securities: ZZ is not a country.
_DEMO_LINES: dict[str, tuple[holdings.LineData, ...]] = {
    "PEA Alex": (
        _security("Fonds indiciel Monde (fictif)", "ZZ0000000016", "180", "24.10", "28.35"),
        _security("Fonds indiciel Europe (fictif)", "ZZ0000000024", "95", "38.50", "41.20"),
        _cash(31_700),
    ),
    "CTO Sam": (
        _security("Société Exemple (fictive)", "ZZ0000000032", "12.5", "96.00", "88.40"),
        _security("Fonds indiciel Tech (fictif)", "ZZ0000000040", "40", "37.25", "44.10"),
        _cash(4_250),
    ),
}

# Remaining capital of the fictitious mortgage at the end of each of the last months.
_DEMO_LOAN = (15_420_000, 15_336_000, 15_252_000, 15_168_000, 15_084_000, 15_000_000)


def _month_day(today: date, months_back: int) -> date:
    year, month = divmod(today.year * 12 + today.month - 1 - months_back, 12)
    return date(year, month + 1, min(today.day, 28))


def seed(ctx: AppContext) -> None:
    """Fill an empty demo database; each part is left alone once it has data."""
    if not ctx.settings.demo:  # never write fictitious data into the real database
        raise RuntimeError("demo seeding outside demo mode")
    if members.setup_required(ctx.db):
        members.create_household(ctx.db, DEMO_MEMBERS, ctx.clock, allow_public_passwords=True)
    _seed_budget(ctx)
    _seed_investments(ctx)
    _seed_loans(ctx)


def _seed_loans(ctx: AppContext) -> None:
    today = investments.today(ctx)
    with ctx.db.begin() as db:
        if db.scalar(select(func.count()).select_from(Loan)):
            return
        data = loans.LoanData(
            name="Crédit appartement",
            remaining_cents=_DEMO_LOAN[0],
            monthly_payment_cents=112_000,
        )
        row = loans.add_loan(db, data, _month_day(today, len(_DEMO_LOAN) - 1))
        for index, value in enumerate(_DEMO_LOAN[1:], start=1):
            loans.record(db, row.id, _month_day(today, len(_DEMO_LOAN) - 1 - index), value)
        row.remaining_cents = _DEMO_LOAN[-1]


def _seed_investments(ctx: AppContext) -> None:
    today = investments.today(ctx)
    with ctx.db.begin() as db:
        if db.scalar(select(func.count()).select_from(Investment)):
            return
        ids = list(db.scalars(select(Member.id).order_by(Member.id)))
        for item in _INVESTMENTS:
            values = item.values
            data = investments.InvestmentData(
                name=item.name,
                type=item.type,
                value_cents=values[0],
                owner_id=None if item.owner is None else ids[item.owner],
                monthly_contribution_cents=item.monthly_cents,
                zones=item.zones,
                asset_classes=item.asset_classes,
            )
            row = investments.add_investment(db, data, _month_day(today, len(values) - 1))
            for index, value in enumerate(values[1:], start=1):
                day = _month_day(today, len(values) - 1 - index)
                investments.record(db, row.id, day, value)
            row.value_cents = values[-1]
            for line in _DEMO_LINES.get(item.name, ()):
                holdings.add_line(db, row, line, today)


def _seed_budget(ctx: AppContext) -> None:
    with ctx.db.begin() as db:
        if db.scalar(select(func.count()).select_from(BudgetLine)):
            return
        ids = list(db.scalars(select(Member.id).order_by(Member.id)))
        boxes = {name: box_id for box_id, name in db.execute(select(Box.id, Box.name))}
        for box_name, rows in _LINES.items():
            if box_name not in boxes:
                continue  # renamed or removed by the person trying the demo
            for label, cents, frequency, owner, mode, provision in rows:
                budget.add_line(
                    db,
                    budget.LineData(
                        box_id=boxes[box_name],
                        name=label,
                        amount_cents=cents,
                        frequency=frequency,
                        owner_id=None if owner is None else ids[owner],
                        split_mode=mode,
                        is_provision=provision,
                    ),
                )
                db.flush()
