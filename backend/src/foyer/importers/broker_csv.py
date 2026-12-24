"""Read the positions CSV exported by a broker. Pure parsing: no database, no I/O.

Error messages are shown to the user, hence in French.
"""

import csv
import io
import re
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from foyer.domain import holdings as rules
from foyer.importers.budget_csv import ODD_SPACES

MAX_CHARS = 100_000
MAX_ROWS = 500
MAX_COLUMNS = 32
MAX_ERRORS = 50
NAME_MAX = 120

_REQUIRED = ("name", "isin", "quantity", "buyingPrice", "lastPrice")
_NUMBER = re.compile(r"[0-9]+(?:,[0-9]+)?")
_TOLERANCE = Decimal("0.02")


@dataclass
class Row:
    """One CSV record; amounts are None when they could not be read."""

    line_number: int
    name: str = ""
    isin: str = ""
    quantity: Decimal | None = None
    unit_cost: Decimal | None = None
    last_price: Decimal | None = None
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


@dataclass
class ParsedFile:
    rows: list[Row] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def parse_number(text: str) -> Decimal | None:
    """A non-negative number with a decimal comma and any kind of space as separator."""
    compact = "".join(text.split()).removesuffix("€")
    if len(compact) > 30 or not _NUMBER.fullmatch(compact):
        return None
    return Decimal(compact.replace(",", "."))


def _places(value: Decimal) -> int:
    exponent = value.as_tuple().exponent
    return max(-exponent, 0) if isinstance(exponent, int) else 0


def _field(row: Row, column: str, text: str, places: int, *, round_off: bool) -> Decimal | None:
    value = parse_number(text)
    if value is None and text.startswith(("-", "\u2212")) and parse_number(text[1:]) is not None:
        row.errors.append(f"Colonne « {column} » : les valeurs négatives ne sont pas acceptées")
        return None
    if value is None or value >= Decimal(10) ** rules.MAX_DIGITS:
        row.errors.append(f"Colonne « {column} » : nombre illisible ou trop grand")
        return None
    if _places(value) > places:
        if not round_off:
            row.errors.append(f"Colonne « {column} » : {places} décimales au plus")
            return None
        value = value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
    return value


def _check_amount(row: Row, text: str) -> None:
    """Warn when the file's amount is not quantity x price (other currency or format)."""
    if row.quantity is None or row.last_price is None or not text:
        return
    amount = parse_number(text)
    # The price of the file is itself rounded to its last decimal.
    tolerance = max(
        _TOLERANCE, row.quantity * Decimal(5).scaleb(-max(_places(row.last_price), 2) - 1)
    )
    if amount is None or abs(amount - row.quantity * row.last_price) > tolerance:
        row.warnings.append(
            "Le montant du fichier diffère de quantité × cours : vérifiez la devise et le format"  # noqa: RUF001
        )


def _read_row(number: int, values: dict[str, str]) -> Row:
    name = values.get("name", "").translate(ODD_SPACES).strip()
    row = Row(number, name=name, isin=values.get("isin", "").upper())
    if not row.name or len(row.name) > NAME_MAX or not row.name.isprintable():
        row.errors.append(f"Colonne « name » : de 1 à {NAME_MAX} caractères lisibles")
    if not rules.isin_is_valid(row.isin):
        row.errors.append("Colonne « isin » : code ISIN invalide")
    row.quantity = _field(
        row, "quantity", values.get("quantity", ""), rules.QUANTITY_PLACES, round_off=False
    )
    row.unit_cost = _field(
        row, "buyingPrice", values.get("buyingPrice", ""), rules.PRICE_PLACES, round_off=True
    )
    row.last_price = _field(
        row, "lastPrice", values.get("lastPrice", ""), rules.PRICE_PLACES, round_off=True
    )
    if row.quantity == 0:
        row.errors.append("Colonne « quantity » : la quantité doit être positive")
    if row.last_price == 0:
        row.errors.append("Colonne « lastPrice » : le cours doit être positif")
    _check_amount(row, values.get("amount", ""))
    return row


def _header_errors(header: list[str]) -> list[str]:
    if not header:
        return ["Le fichier est vide"]
    if len(header) > MAX_COLUMNS:
        return [f"Le fichier dépasse {MAX_COLUMNS} colonnes"]
    missing = [f"Colonne manquante : « {c} »" for c in _REQUIRED if c not in header]
    doubled = [
        f"Colonne en double : « {c} »" for c in (*_REQUIRED, "amount") if header.count(c) > 1
    ]
    return missing + doubled


def parse(content: str) -> ParsedFile:
    """Parse the text of a positions file. Columns are found by their name."""
    result = ParsedFile()
    if len(content) > MAX_CHARS:
        result.errors.append("Le fichier est trop volumineux (100 000 caractères au plus)")
        return result
    content = content.removeprefix("\ufeff")
    # U+FFFD is what a decoder leaves in place of bytes that are not UTF-8.
    if "\ufffd" in content or "\0" in content:
        result.errors.append("Le fichier doit être un texte encodé en UTF-8")
        return result
    reader = csv.reader(io.StringIO(content, newline=""), delimiter=";", strict=True)
    try:
        header = [cell.strip() for cell in next(reader, [])]
        result.errors = _header_errors(header)
        if result.errors:
            return result
        seen: set[str] = set()
        error_count = 0
        end = reader.line_num
        for record in reader:
            number, end = end + 1, reader.line_num
            cells = [cell.strip() for cell in record]
            if not any(cells):
                continue
            if len(result.rows) == MAX_ROWS:
                result.errors.append(f"Le fichier dépasse {MAX_ROWS} lignes")
                break
            row = _read_row(number, dict(zip(header, cells, strict=False)))
            if any(cells[len(header) :]):
                row.errors.append("Cette ligne a plus de colonnes que l'en-tête")
            if row.isin in seen:
                row.errors.append("Code ISIN en double dans le fichier")
            seen.add(row.isin)
            result.rows.append(row)
            error_count += len(row.errors)
            if error_count >= MAX_ERRORS:
                result.errors.append("Trop d'erreurs : analyse interrompue")
                break
    except csv.Error:
        result.errors.append(f"CSV illisible près de la ligne {reader.line_num}")
    if not result.rows and not result.errors:
        result.errors.append("Le fichier ne contient aucune ligne")
    return result
