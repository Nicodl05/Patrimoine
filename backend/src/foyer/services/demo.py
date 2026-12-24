"""Demo mode (FOYER_DEMO=1): a fictitious couple in its own database file."""

from dataclasses import dataclass
from datetime import date

from sqlalchemy import func, select

from foyer.auth.passwords import PUBLIC_DEMO_PASSWORDS
from foyer.db.models import Box, BudgetLine, Investment, Loan, Member
from foyer.domain import budget as rules
from foyer.domain.investments import AssetClass, InvestmentType, Zone
from foyer.domain.member_view import Share
from foyer.services import budget, holdings, investments, loans, members
from foyer.services.context import AppContext

# Public, fictitious credentials, only ever valid on the demo database.
DEMO_MEMBERS = (
    members.NewMember("Nico", "#2563eb", PUBLIC_DEMO_PASSWORDS[0]),
    members.NewMember("Maëlys", "#db2777", PUBLIC_DEMO_PASSWORDS[1]),
)

_NICO, _MAELYS = 0, 1

# First and second member, in basis points, of the lines split by percentage.
_PERCENT = (6_000, 4_000)

# box name: (label, cents, frequency, owner index or None, split mode, is provision)
_Row = tuple[str, int, rules.Frequency, int | None, rules.SplitMode, bool]
_LINES: dict[str, tuple[_Row, ...]] = {
    "Revenus": (
        ("Salaire Nico", 285_000, "monthly", _NICO, "equal", False),
        ("Salaire Maëlys", 231_000, "monthly", _MAELYS, "equal", False),
    ),
    "Impôts": (
        ("Impôt sur le revenu Nico", 21_800, "monthly", _NICO, "equal", False),
        ("Impôt sur le revenu Maëlys", 13_900, "monthly", _MAELYS, "equal", False),
    ),
    "Logement": (
        ("Prêt immobilier", 112_000, "monthly", None, "percent", False),
        ("Charges de copropriété", 42_000, "quarterly", None, "income", False),
        ("Taxe foncière", 96_000, "annual", None, "income", False),
        ("Électricité", 8_400, "monthly", None, "equal", False),
    ),
    "Alimentation": (
        ("Courses", 52_000, "monthly", None, "equal", False),
        ("Marché et fromager", 9_000, "monthly", None, "equal", False),
        ("Déjeuners au travail", 7_500, "monthly", _NICO, "equal", False),
    ),
    "Transport": (
        ("Parking", 9_500, "monthly", None, "equal", False),
        ("Carte de transport", 8_880, "monthly", _MAELYS, "equal", False),
        ("Carburant", 8_000, "monthly", None, "equal", False),
    ),
    "Abonnements & télécom": (
        ("Internet", 3_499, "monthly", None, "equal", False),
        ("Mobile Nico", 1_599, "monthly", _NICO, "equal", False),
        ("Mobile Maëlys", 1_299, "monthly", _MAELYS, "equal", False),
        ("Vidéo en ligne", 1_399, "monthly", None, "equal", False),
    ),
    "Assurances": (
        ("Assurance habitation", 24_600, "annual", None, "equal", False),
        ("Assurance auto", 58_800, "annual", None, "equal", False),
    ),
    "Santé": (("Mutuelle Maëlys", 3_850, "monthly", _MAELYS, "equal", False),),
    "Loisirs & sorties": (
        ("Restaurants", 16_000, "monthly", None, "equal", False),
        ("Salle de sport", 3_990, "monthly", _NICO, "equal", False),
        ("Cours de poterie", 12_000, "quarterly", _MAELYS, "equal", False),
    ),
    "Vacances": (("Vacances d'été", 216_000, "annual", None, "income", True),),
    "Cadeaux": (("Cadeaux et fêtes", 60_000, "annual", None, "equal", True),),
    "Soins personnels": (("Coiffeur", 4_500, "monthly", _MAELYS, "equal", False),),
    "Frais bancaires": (("Cotisation de carte", 4_400, "annual", _NICO, "equal", False),),
    "Épargne": (
        ("Livret commun", 30_000, "monthly", None, "equal", False),
        ("Épargne Nico", 25_000, "monthly", _NICO, "equal", False),
        ("Épargne Maëlys", 15_000, "monthly", _MAELYS, "equal", False),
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
    purchase_price_cents: int | None = None
    ownership: tuple[int, int] | None = None  # basis points; None is 50/50


# Fictitious figures and allocations, those of the mockup (docs/maquette).
_INVESTMENTS: tuple[_Holding, ...] = (
    _Holding(
        "PEA Nico",
        "pea",
        _NICO,
        15_000,
        (3_850_000, 3_920_000, 3_990_000, 4_080_000, 4_162_000, 4_260_000),
        {"france": 3_500, "europe_ex_france": 4_000, "usa": 2_500},
        {"equity": 9_000, "cash": 1_000},
    ),
    _Holding(
        "Livret commun",
        "livret",
        None,
        30_000,
        (1_680_000, 1_710_000, 1_740_000, 1_770_000, 1_800_000, 1_840_000),
        {"france": 10_000},
        {"cash": 10_000},
    ),
    _Holding(
        "SCPI commune",
        "scpi",
        None,
        5_000,
        (1_990_000, 1_992_000, 1_994_000, 1_996_000, 1_998_000, 2_000_000),
        {"france": 7_000, "europe_ex_france": 3_000},
        {"real_estate": 10_000},
    ),
    _Holding(
        "Portefeuille crypto",
        "crypto",
        _NICO,
        0,
        (900_000, 760_000, 1_040_000, 1_004_000, 980_000),
        {},
        {"other": 10_000},
    ),
    _Holding(
        "Appartement",
        "real_estate",
        None,
        0,
        (26_000_000, 26_000_000, 26_200_000, 26_200_000, 26_500_000, 26_500_000),
        {"france": 10_000},
        {"real_estate": 10_000},
        purchase_price_cents=24_000_000,
        ownership=(3_700, 6_300),
    ),
    _Holding(
        "CTO Maëlys",
        "cto",
        _MAELYS,
        5_000,
        (1_250_000, 1_312_000, 1_298_000, 1_351_000, 1_389_000, 1_420_000),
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
    "PEA Nico": (
        _security("ETF MSCI World", "ZZ0000000016", "1000", "24.10", "27.40"),
        _security("ETF Europe 600", "ZZ0000000024", "250", "41.50", "45.20"),
        _cash(390_000),
    ),
    "CTO Maëlys": (
        _security("Société Exemple (fictive)", "ZZ0000000032", "100", "96.00", "88.40"),
        _security("Fonds indiciel Tech (fictif)", "ZZ0000000040", "120", "37.25", "44.10"),
        _cash(6_800),
    ),
}

# The fictitious mortgage: 212,000 euros remain whenever the demo is seeded.
_LOAN_PRINCIPAL_CENTS = 23_449_067
_LOAN_PAID_MONTHS = 36
_HISTORY_MONTHS = 5  # as the investments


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


def _shares(ids: list[int], basis_points: tuple[int, int]) -> list[Share]:
    return [Share(member_id=m, share_bp=bp) for m, bp in zip(ids, basis_points, strict=True)]


def _seed_loans(ctx: AppContext) -> None:
    today = investments.today(ctx)
    with ctx.db.begin() as db:
        if db.scalar(select(func.count()).select_from(Loan)):
            return
        data = loans.LoanData(
            name="Crédit appartement",
            lender="Banque Exemple",
            principal_cents=_LOAN_PRINCIPAL_CENTS,
            rate_bp=195,
            start_date=_month_day(today, _LOAN_PAID_MONTHS - 1),
            duration_months=300,
            borrower_insurer="Assurance Exemple",
            borrower_insurance_cents=3_800,
            balance_mode="auto",
        )
        loans.add_loan(db, data, _month_day(today, _HISTORY_MONTHS))


def _demo_property(today: date) -> investments.PropertyData:
    return investments.PropertyData(
        purchase_date=_month_day(today, _LOAN_PAID_MONTHS),
        notary_fees_cents=1_850_000,
        surface_m2="62.5",
        home_insurer="Assurance Exemple",
        home_insurance_cents=24_600,
        home_insurance_frequency="annual",
    )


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
                purchase_price_cents=item.purchase_price_cents,
                ownership=None if item.ownership is None else _shares(ids, item.ownership),
                property=_demo_property(today) if item.type == "real_estate" else None,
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
                        percent_shares=dict(zip(ids, _PERCENT, strict=True))
                        if mode == "percent"
                        else None,
                        is_provision=provision,
                    ),
                )
                db.flush()
