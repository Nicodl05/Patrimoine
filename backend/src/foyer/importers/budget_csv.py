"""Read the budget CSV of spec 6. Pure parsing: no database, no I/O.

Error messages are shown to the user, hence in French.
"""

import csv
import io
import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Literal

from foyer.domain.budget import BoxKind, Frequency, SplitMode

MAX_CHARS = 100_000
MAX_ROWS = 500
MAX_CENTS = 100_000_000_000
MAX_COLUMNS = 64
MAX_ERRORS = 50
# Non-breaking spaces typed by spreadsheets, read as ordinary spaces.
ODD_SPACES = str.maketrans("\u00a0\u202f", "  ")

LineType = Literal["INCOME", "TAX", "EXPENSE", "LOAN", "SAVING"]

# Special box receiving each type; EXPENSE rows go to the box named by `categorie`.
KIND_OF_TYPE: dict[LineType, BoxKind | None] = {
    "INCOME": "income",
    "TAX": "tax",
    "EXPENSE": None,
    "LOAN": "housing",
    "SAVING": "saving",
}

_REQUIRED = ("libelle", "categorie", "type", "montant")
_OPTIONAL = ("section", "portee", "personne", "frequence", "repartition", "provision", "notes")
_PART_PREFIX = "part_"
_TYPES: dict[str, LineType] = {value.lower(): value for value in KIND_OF_TYPE}
_SCOPES = {"common": False, "individual": True}
_FREQUENCIES: dict[str, Frequency] = {
    "monthly": "monthly",
    "quarterly": "quarterly",
    "annual": "annual",
}
_SPLITS: dict[str, SplitMode] = {"equal": "equal", "income": "income", "fixed": "fixed"}
_PROVISION = {"oui": True, "non": False}
_AMOUNT = re.compile(
    r"(?P<euros>[0-9]{1,3}(?:[ \u00a0\u202f][0-9]{3})+|[0-9]+)"
    r"(?:[,.](?P<cents>[0-9]{1,2}))?(?:\s*€)?"
)


def fold(text: str) -> str:
    """Comparison key ignoring case, accents and repeated spaces."""
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return " ".join("".join(c for c in decomposed if not unicodedata.combining(c)).split())


@dataclass
class Row:
    """One CSV record; a field is None when it could not be read."""

    line_number: int
    label: str = ""
    category: str = ""
    type: LineType | None = None
    amount_cents: int | None = None
    frequency: Frequency = "monthly"
    owner_id: int | None = None
    split_mode: SplitMode = "equal"
    fixed_shares: dict[int, int] | None = None
    is_provision: bool = False
    note: str = ""
    errors: list[str] = field(default_factory=list)


@dataclass
class ParsedFile:
    rows: list[Row] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def parse_amount(text: str) -> int | None:
    """Cents of a non-negative amount such as `1 234,56`; None if it is not one."""
    match = _AMOUNT.fullmatch(text.strip()) if len(text) <= 30 else None
    if match is None:
        return None
    euros = int("".join(match["euros"].split()))
    cents = euros * 100 + int((match["cents"] or "").ljust(2, "0"))
    return cents if cents <= MAX_CENTS else None


def _find_member(text: str, members: Mapping[int, str]) -> int | None:
    found = [member for member, name in members.items() if fold(name) == fold(text)]
    if len(found) > 1:  # names differing only by accents
        found = [m for m in found if members[m].casefold() == text.strip().casefold()]
    return found[0] if len(found) == 1 else None


def _columns(
    header: list[str], members: Mapping[int, str]
) -> tuple[list[str], dict[str, int], list[str]]:
    """Canonical key of each column, `part_` column of each member, and header errors."""
    keys: list[str] = []
    parts: dict[str, int] = {}
    errors: list[str] = []
    if len(header) > MAX_COLUMNS:
        return keys, parts, [f"Le fichier dépasse {MAX_COLUMNS} colonnes"]
    seen: set[str] = set()
    for raw in header:
        key = fold(raw)
        if key.startswith(_PART_PREFIX):
            member = _find_member(raw.strip()[len(_PART_PREFIX) :], members)
            if member is None:
                errors.append(f"Colonne « {raw.strip()} » : aucun membre ne porte ce prénom")
            else:
                key = f"{_PART_PREFIX}{member}"
                parts[key] = member
        elif key and key not in _REQUIRED + _OPTIONAL:
            errors.append(f"Colonne inconnue : « {raw.strip()} »")
        if key in seen:
            errors.append(f"Colonne en double : « {raw.strip()} »")
        keys.append(key)
        if key:
            seen.add(key)
    errors.extend(f"Colonne manquante : « {name} »" for name in _REQUIRED if name not in keys)
    return keys, parts, errors


def _choice[T](
    row: Row, values: Mapping[str, str], column: str, choices: Mapping[str, T], default: T
) -> T:
    text = values.get(column, "")
    if not text:
        return default
    value = choices.get(fold(text))
    if value is None:
        allowed = ", ".join(key.upper() if column != "provision" else key for key in choices)
        row.errors.append(f"Colonne « {column} » : valeurs acceptées : {allowed}")
        return default
    return value


def _read_row(
    number: int, values: Mapping[str, str], parts: Mapping[str, int], members: Mapping[int, str]
) -> Row:
    row = Row(
        line_number=number,
        label=values.get("libelle", ""),
        category=values.get("categorie", ""),
        note=values.get("notes", ""),
    )
    row.type = _TYPES.get(fold(values.get("type", "")))
    if row.type is None:
        row.errors.append(f"Colonne « type » : valeurs acceptées : {', '.join(KIND_OF_TYPE)}")
    for column, text in (("libelle", row.label), ("categorie", row.category)):
        if not text.isprintable():
            row.errors.append(
                f"Colonne « {column} » : caractères interdits "
                "(tabulation, saut de ligne ou caractère invisible)"
            )
    if row.type in ("INCOME", "TAX") and not values.get("portee"):
        row.errors.append("La colonne « portee » est obligatoire pour un revenu ou un impôt")
    amount = values.get("montant", "")
    row.amount_cents = parse_amount(amount)
    if row.amount_cents is None:
        row.errors.append(
            "Indiquez un montant (0 accepté)"
            if not amount
            else "Montant illisible : attendu par exemple 1 234,56"
        )
    row.frequency = _choice(row, values, "frequence", _FREQUENCIES, "monthly")
    row.is_provision = _choice(row, values, "provision", _PROVISION, False)
    if _choice(row, values, "portee", _SCOPES, False):
        person = values.get("personne", "")
        row.owner_id = _find_member(person, members)
        if row.owner_id is None:
            row.errors.append(
                "La colonne « personne » est obligatoire pour une ligne personnelle"
                if not person
                else "Colonne « personne » : aucun membre ne porte ce prénom"
            )
        return row  # a personal line has no split
    row.split_mode = _choice(row, values, "repartition", _SPLITS, "equal")
    if row.split_mode == "fixed":
        shares = {member: parse_amount(values.get(column, "")) for column, member in parts.items()}
        known = {member: cents for member, cents in shares.items() if cents is not None}
        if len(known) != len(members):
            row.errors.append("Répartition FIXED : indiquez un montant « part_ » par membre")
        else:
            row.fixed_shares = known
    return row


def parse(content: str, members: Mapping[int, str]) -> ParsedFile:
    """Parse the text of a CSV file; `members` maps ids to first names."""
    result = ParsedFile()
    if len(content) > MAX_CHARS:
        result.errors.append("Le fichier est trop volumineux (100 000 caractères au plus)")
        return result
    content = content.removeprefix("\ufeff").translate(ODD_SPACES)
    # U+FFFD is what a decoder leaves in place of bytes that are not UTF-8.
    if "\ufffd" in content or "\0" in content:
        result.errors.append("Le fichier doit être un texte encodé en UTF-8")
        return result
    reader = csv.reader(io.StringIO(content, newline=""), delimiter=";", strict=True)
    try:
        header = next(reader, None)
        if header is None:
            result.errors.append("Le fichier est vide")
            return result
        keys, parts, errors = _columns(header, members)
        result.errors = errors[:MAX_ERRORS]
        if result.errors:
            return result
        end = reader.line_num
        for record in reader:
            number, end = end + 1, reader.line_num
            cells = [cell.strip() for cell in record]
            if not any(cells):
                continue
            if len(result.rows) == MAX_ROWS:
                result.errors.append(f"Le fichier dépasse {MAX_ROWS} lignes")
                break
            values = {key: cell for key, cell in zip(keys, cells, strict=False) if key}
            row = _read_row(number, values, parts, members)
            if any(cells[len(keys) :]):
                row.errors.append("Cette ligne a plus de colonnes que l'en-tête")
            result.rows.append(row)
    except csv.Error:
        result.errors.append(f"CSV illisible près de la ligne {reader.line_num}")
    if not result.rows and not result.errors:
        result.errors.append("Le fichier ne contient aucune ligne")
    return result
