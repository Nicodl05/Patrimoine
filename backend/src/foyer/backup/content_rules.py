"""Check the values of a restored database: its schema says little about them.

SQLite stores any type in any column, so a forged backup could bring floats, unknown
categories or absurd amounts.
"""

import json
import sqlite3
from collections.abc import Callable
from datetime import date, datetime
from typing import get_args

from sqlalchemy import JSON, Boolean, Date, DateTime, Integer
from sqlalchemy.types import TypeDecorator, TypeEngine

from foyer.backup.errors import BackupError
from foyer.db.models import Base
from foyer.domain import amortization, budget, holdings, investments, loans
from foyer.importers.budget_csv import MAX_CENTS

# An investment made of lines adds up to 500 of them.
_MAX_TOTAL_CENTS = 500 * MAX_CENTS
_CENTS = {
    ("budget_lines", "amount_cents"): MAX_CENTS,
    ("budget_lines", "fixed_first_cents"): MAX_CENTS,
    ("budget_lines", "fixed_second_cents"): MAX_CENTS,
    ("budget_lines", "percent_first_bp"): budget.FULL_BP,
    ("investments", "value_cents"): _MAX_TOTAL_CENTS,
    ("investments", "monthly_contribution_cents"): MAX_CENTS,
    ("investments", "purchase_price_cents"): MAX_CENTS,
    ("investments", "ownership_first_bp"): investments.FULL_BP,
    ("investment_snapshots", "value_cents"): _MAX_TOTAL_CENTS,
    ("investment_lines", "cash_cents"): MAX_CENTS,
    ("loans", "remaining_cents"): MAX_CENTS,
    ("loans", "monthly_payment_cents"): MAX_CENTS,
    ("loans", "ownership_first_bp"): investments.FULL_BP,
    ("loan_snapshots", "remaining_cents"): MAX_CENTS,
    ("investments", "notary_fees_cents"): MAX_CENTS,
    ("investments", "home_insurance_cents"): MAX_CENTS,
    ("loans", "principal_cents"): MAX_CENTS,
    ("loans", "rate_bp"): loans.MAX_RATE_BP,
    ("loans", "duration_months"): amortization.MAX_MONTHS,
    ("loans", "borrower_insurance_cents"): MAX_CENTS,
}
# Dates the computations start from: an absurd one would overflow them.
_DATES = {
    ("investments", "purchase_date"),
    ("loans", "start_date"),
    ("loans", "auto_since"),
}
_ENUMS: dict[tuple[str, str], tuple[str, ...]] = {
    ("boxes", "special_kind"): get_args(budget.BoxKind),
    ("budget_lines", "frequency"): get_args(budget.Frequency),
    ("budget_lines", "split_mode"): get_args(budget.SplitMode),
    ("investments", "type"): investments.TYPES,
    ("investment_lines", "kind"): get_args(holdings.LineKind),
    ("investment_lines", "price_source"): get_args(holdings.PriceSource),
    ("investments", "home_insurance_frequency"): get_args(budget.Frequency),
    ("loans", "balance_mode"): get_args(loans.BalanceMode),
}
_DECIMALS = {
    ("investment_lines", "quantity"): holdings.QUANTITY_PLACES,
    ("investment_lines", "unit_cost"): holdings.PRICE_PLACES,
    ("investment_lines", "last_price"): holdings.PRICE_PLACES,
    ("investments", "surface_m2"): investments.SURFACE_PLACES,
}
_ALLOCATIONS: dict[tuple[str, str], tuple[str, ...]] = {
    ("investments", "zones"): investments.ZONES,
    ("investments", "asset_classes"): investments.ASSET_CLASSES,
}


def _is_allocation(value: str, keys: tuple[str, ...]) -> bool:
    shares = json.loads(value)
    return (
        isinstance(shares, dict)
        and all(k in keys and type(v) is int and v >= 0 for k, v in shares.items())
        and sum(shares.values()) <= investments.FULL_BP
    )


def _rule(table: str, column: str, kind: TypeEngine[object]) -> Callable[[object], bool]:
    """What a non-null value of this column must satisfy."""
    key = (table, column)
    if isinstance(kind, TypeDecorator):
        kind = kind.impl_instance
    if isinstance(kind, Boolean):
        return lambda value: type(value) is int and value in (0, 1)
    if isinstance(kind, Integer):
        maximum = _CENTS.get(key)
        if maximum is None:
            return lambda value: type(value) is int
        return lambda value: type(value) is int and 0 <= value <= maximum

    def text(value: object) -> bool:
        if not isinstance(value, str):
            return False
        if key in _ENUMS:
            return value in _ENUMS[key]
        if key in _DECIMALS:
            return holdings.stored_decimal(value, _DECIMALS[key]) is not None
        if key in _ALLOCATIONS:
            return _is_allocation(value, _ALLOCATIONS[key])
        if isinstance(kind, DateTime):
            datetime.fromisoformat(value)
        elif isinstance(kind, Date):
            day = date.fromisoformat(value)
            return key not in _DATES or loans.FIRST_DAY <= day <= loans.LAST_DAY
        elif isinstance(kind, JSON):
            json.loads(value)
        return True

    return text


def check(connection: sqlite3.Connection) -> None:
    """Verify every value of a database already at the current schema.

    Raises:
        BackupError: a value has the wrong type or is out of range.
    """
    for table in Base.metadata.sorted_tables:
        columns = list(table.columns)
        rules = [_rule(table.name, column.name, column.type) for column in columns]
        names = ", ".join(f'"{column.name}"' for column in columns)
        query = f'SELECT {names} FROM "{table.name}"'  # noqa: S608  # names from the models
        for row in connection.execute(query):
            for column, rule, value in zip(columns, rules, row, strict=True):
                try:
                    valid = value is None or rule(value)
                except (ValueError, RecursionError):
                    valid = False
                if not valid:
                    # Names only: values are user data.
                    raise BackupError(f"unacceptable value in {table.name}.{column.name}")
    missing = connection.execute(
        "SELECT 1 FROM budget_lines WHERE split_mode = 'percent' AND percent_first_bp IS NULL"
    ).fetchone()
    if missing:
        raise BackupError("unacceptable value in budget_lines.percent_first_bp")
    incomplete = connection.execute(
        "SELECT 1 FROM loans WHERE duration_months = 0 OR (balance_mode = 'auto' AND"
        " (principal_cents IS NULL OR rate_bp IS NULL OR start_date IS NULL"
        " OR duration_months IS NULL OR auto_since IS NULL))"
    ).fetchone()
    if incomplete:
        raise BackupError("unacceptable value in loans.balance_mode")
    common = connection.execute("SELECT type FROM investments WHERE owner_id IS NULL").fetchall()
    if any(kind in investments.PERSONAL_TYPES for (kind,) in common):
        raise BackupError("unacceptable value in investments.owner_id")
    for name in ("investments", "loans"):
        personal = connection.execute(
            f"SELECT 1 FROM {name}"  # noqa: S608  # constants
            " WHERE owner_id IS NOT NULL AND ownership_first_bp IS NOT NULL"
        ).fetchone()
        if personal:
            raise BackupError(f"unacceptable value in {name}.ownership_first_bp")
