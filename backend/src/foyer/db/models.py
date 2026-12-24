"""SQLAlchemy models for household, authentication and budget tables."""

from datetime import UTC, date, datetime

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    MetaData,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.engine import Dialect
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import TypeDecorator


class UTCDateTime(TypeDecorator[datetime]):
    """Store aware datetimes as naive UTC and return them aware."""

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("naive datetime")
        return value.astimezone(UTC).replace(tzinfo=None)

    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        return None if value is None else value.replace(tzinfo=UTC)


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(column_0_label)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


def _member_fk() -> ForeignKey:
    return ForeignKey("members.id", ondelete="CASCADE")


class Member(Base):
    __tablename__ = "members"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime)
    updated_by: Mapped[int | None]
    version: Mapped[int] = mapped_column(default=1)
    name: Mapped[str] = mapped_column(String(50))
    name_key: Mapped[str] = mapped_column(String(100), unique=True)
    color: Mapped[str] = mapped_column(String(7))
    password_hash: Mapped[str] = mapped_column(String(200))
    is_active: Mapped[bool] = mapped_column(default=True)


class AuthSession(Base):
    __tablename__ = "sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    member_id: Mapped[int] = mapped_column(_member_fk(), index=True)
    device_label: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)
    last_seen_at: Mapped[datetime] = mapped_column(UTCDateTime)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)


class LoginAttempt(Base):
    __tablename__ = "login_attempts"

    key_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    kind: Mapped[str] = mapped_column(String(20), primary_key=True)
    failures: Mapped[int]
    first_at: Mapped[datetime] = mapped_column(UTCDateTime)
    locked_until: Mapped[datetime | None] = mapped_column(UTCDateTime)


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    member_id: Mapped[int | None]
    entity: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[int | None]
    action: Mapped[str] = mapped_column(String(40))
    before_json: Mapped[str | None] = mapped_column(Text)
    after_json: Mapped[str | None] = mapped_column(Text)
    at: Mapped[datetime] = mapped_column(UTCDateTime)


class Box(Base):
    __tablename__ = "boxes"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50))
    icon: Mapped[str] = mapped_column(String(32))
    color: Mapped[str] = mapped_column(String(32))
    position: Mapped[int]
    # None for an ordinary box; a special box cannot be deleted.
    special_kind: Mapped[str | None] = mapped_column(String(10), unique=True)
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


class BudgetLine(Base):
    __tablename__ = "budget_lines"

    id: Mapped[int] = mapped_column(primary_key=True)
    box_id: Mapped[int] = mapped_column(ForeignKey("boxes.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    amount_cents: Mapped[int]
    frequency: Mapped[str] = mapped_column(String(10))
    # None means common.
    owner_id: Mapped[int | None] = mapped_column(_member_fk())
    split_mode: Mapped[str] = mapped_column(String(10))
    fixed_first_cents: Mapped[int | None]
    fixed_second_cents: Mapped[int | None]
    counts_in_split: Mapped[bool]
    is_provision: Mapped[bool]
    note: Mapped[str] = mapped_column(Text)
    position: Mapped[int]
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    # Box whose deletion moved or deleted this line, so that undo can bring it back.
    undo_box_id: Mapped[int | None]
    # Share of the first member in basis points; the second one has the rest.
    percent_first_bp: Mapped[int | None]


class Investment(Base):
    __tablename__ = "investments"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    type: Mapped[str] = mapped_column(String(20))
    # None means common.
    owner_id: Mapped[int | None] = mapped_column(_member_fk())
    # Always the value of the latest snapshot.
    value_cents: Mapped[int]
    monthly_contribution_cents: Mapped[int]
    note: Mapped[str] = mapped_column(Text)
    # Basis points per zone and per asset class; what is missing is unassigned.
    zones: Mapped[dict[str, int]] = mapped_column(JSON, default=dict, server_default="{}")
    asset_classes: Mapped[dict[str, int]] = mapped_column(JSON, default=dict, server_default="{}")
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    # What a property was bought for; optional.
    purchase_price_cents: Mapped[int | None]
    # Share of the first member in a common one, in basis points; None is the default.
    ownership_first_bp: Mapped[int | None]
    # Details of a property; all optional.
    purchase_date: Mapped[date | None] = mapped_column(Date)
    notary_fees_cents: Mapped[int | None]
    surface_m2: Mapped[str | None] = mapped_column(Text)
    home_insurer: Mapped[str | None] = mapped_column(String(80))
    home_insurance_cents: Mapped[int | None]
    home_insurance_frequency: Mapped[str | None] = mapped_column(String(10))


class InvestmentSnapshot(Base):
    __tablename__ = "investment_snapshots"
    __table_args__ = (UniqueConstraint("investment_id", "on_date"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    investment_id: Mapped[int] = mapped_column(ForeignKey("investments.id", ondelete="CASCADE"))
    on_date: Mapped[date] = mapped_column(Date)
    value_cents: Mapped[int]


def _decimal_text_check(column: str) -> CheckConstraint:
    """NULL, or digits with at most one dot (see ADR 0006)."""
    return CheckConstraint(
        f"{column} IS NULL OR (typeof({column}) = 'text' AND length({column}) <= 18"
        f" AND {column} GLOB '[0-9]*' AND {column} NOT GLOB '*[^0-9.]*'"
        f" AND {column} NOT GLOB '*.*.*')",
        name=f"ck_investment_lines_{column}",
    )


class InvestmentLine(Base):
    """A security or some cash held in an investment."""

    __tablename__ = "investment_lines"
    __table_args__ = tuple(map(_decimal_text_check, ("quantity", "unit_cost", "last_price")))

    id: Mapped[int] = mapped_column(primary_key=True)
    investment_id: Mapped[int] = mapped_column(
        ForeignKey("investments.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(String(10))
    name: Mapped[str] = mapped_column(String(120))
    isin: Mapped[str | None] = mapped_column(String(12))
    # Exact decimals kept as text; None on a cash line.
    quantity: Mapped[str | None] = mapped_column(Text)
    unit_cost: Mapped[str | None] = mapped_column(Text)
    last_price: Mapped[str | None] = mapped_column(Text)
    cash_cents: Mapped[int | None]
    price_date: Mapped[date | None] = mapped_column(Date)
    price_source: Mapped[str | None] = mapped_column(String(10))
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


class Loan(Base):
    __tablename__ = "loans"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    # None means common.
    owner_id: Mapped[int | None] = mapped_column(_member_fk())
    # Always the value of the latest snapshot.
    remaining_cents: Mapped[int]
    monthly_payment_cents: Mapped[int | None]
    note: Mapped[str] = mapped_column(Text)
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    # As on investments.
    ownership_first_bp: Mapped[int | None]
    lender: Mapped[str | None] = mapped_column(String(80))
    principal_cents: Mapped[int | None]
    rate_bp: Mapped[int | None]
    # First instalment.
    start_date: Mapped[date | None] = mapped_column(Date)
    duration_months: Mapped[int | None]
    borrower_insurer: Mapped[str | None] = mapped_column(String(80))
    borrower_insurance_cents: Mapped[int | None]
    # "auto": the remaining capital is computed, and remaining_cents is not read.
    balance_mode: Mapped[str] = mapped_column(String(10), default="manual", server_default="manual")
    # Day the loan became automatic: the snapshots before it are its past history.
    auto_since: Mapped[date | None] = mapped_column(Date)
    # Budget line that repays it, as chosen; None lets it be found automatically.
    repayment_line_id: Mapped[int | None]


class LoanSnapshot(Base):
    __tablename__ = "loan_snapshots"
    __table_args__ = (UniqueConstraint("loan_id", "on_date"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    loan_id: Mapped[int] = mapped_column(ForeignKey("loans.id", ondelete="CASCADE"))
    on_date: Mapped[date] = mapped_column(Date)
    remaining_cents: Mapped[int]
