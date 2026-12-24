"""Import of the household budget from CSV (spec 6): preview, then all-or-nothing write."""

from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from foyer.db.models import Box, BudgetLine, Member
from foyer.domain import budget as rules
from foyer.importers import budget_csv
from foyer.services import budget
from foyer.services.context import AppContext
from foyer.services.errors import ConflictError, InvalidInputError

# Names under which a renamed special box is still recognised in `categorie`.
_SPECIAL_NAMES: dict[str, rules.BoxKind] = {
    "revenus": "income",
    "impots": "tax",
    "logement": "housing",
    "epargne": "saving",
}


@dataclass(frozen=True)
class PreviewRow:
    line_number: int
    label: str
    type: budget_csv.LineType | None
    box_id: int | None  # None when the box is missing
    box_name: str
    amount_cents: int | None
    frequency: rules.Frequency
    monthly_cents: int | None
    owner_id: int | None
    split_mode: rules.SplitMode
    fixed_shares: list[budget.Share] | None
    is_provision: bool
    note: str
    replaces_line_id: int | None  # zero line filled by this row
    errors: list[str]
    duplicates_line_id: int | None  # filled line with the same box, label and owner


@dataclass(frozen=True)
class Preview:
    valid: bool
    errors: list[str]
    rows: list[PreviewRow]
    missing_boxes: list[str]
    replaced_count: int
    duplicate_count: int


@dataclass(frozen=True)
class Imported:
    imported_count: int
    replaced_count: int
    created_boxes: list[str]
    budget: budget.Snapshot


def _target(row: budget_csv.Row, boxes: Sequence[Box]) -> tuple[Box | None, str]:
    """Box of a row, or the name of the box to create; records errors on the row."""
    if row.type is None:
        return None, row.category
    kind = budget_csv.KIND_OF_TYPE[row.type]
    if kind is None:
        key = budget_csv.fold(row.category)
        box = next((b for b in boxes if budget_csv.fold(b.name) == key), None)
        if box is None and key in _SPECIAL_NAMES:
            kind = _SPECIAL_NAMES[key]
        else:
            if box is not None and box.special_kind not in rules.SPENDING_KINDS:
                row.errors.append(f"Une dépense ne peut pas aller dans la box « {box.name} »")
            elif box is None and not row.category:
                row.errors.append("La colonne « categorie » est obligatoire pour une dépense")
            elif box is None and len(row.category) > budget.BOX_NAME_MAX:
                row.errors.append(
                    f"La catégorie doit contenir de 1 à {budget.BOX_NAME_MAX} caractères"
                )
            return box, box.name if box else row.category
        if kind not in rules.SPENDING_KINDS:
            row.errors.append(f"Une dépense ne peut pas aller dans la box « {row.category} »")
    box = next(b for b in boxes if b.special_kind == kind)  # special boxes cannot be deleted
    return box, box.name


def _data(row: budget_csv.Row, box_id: int, amount_cents: int, note: str) -> budget.LineData:
    return budget.LineData(
        box_id=box_id,
        name=row.label,
        amount_cents=amount_cents,
        frequency=row.frequency,
        owner_id=row.owner_id,
        split_mode=row.split_mode,
        fixed_shares=row.fixed_shares,
        is_provision=row.is_provision,
        note=note,
    )


def _member_names(db: Session) -> dict[int, str]:
    return {m.id: m.name for m in db.scalars(select(Member).order_by(Member.id))}


def _read(ctx: AppContext, content: str) -> tuple[dict[int, str], budget_csv.ParsedFile]:
    """Parse outside any transaction: each one takes the write lock."""
    with ctx.db.begin() as db:
        members = _member_names(db)
    return members, budget_csv.parse(content, members)


def _analyse(db: Session, members: dict[int, str], parsed: budget_csv.ParsedFile) -> Preview:
    if _member_names(db) != members:
        raise ConflictError("Les membres ont changé : relancez l'aperçu")
    ids = list(members)
    boxes = list(
        db.scalars(select(Box).where(Box.deleted_at.is_(None)).order_by(Box.position, Box.id))
    )
    placeholders: dict[tuple[int, str, int | None], list[int]] = {}
    filled: dict[tuple[int, str, int | None], int] = {}
    live_lines = (
        select(BudgetLine)
        .where(BudgetLine.deleted_at.is_(None))
        .order_by(BudgetLine.position, BudgetLine.id)
    )
    for line in db.scalars(live_lines):
        key = (line.box_id, budget_csv.fold(line.name), line.owner_id)
        if line.amount_cents == 0:
            placeholders.setdefault(key, []).append(line.id)
        else:
            filled.setdefault(key, line.id)

    errors = list(parsed.errors)
    error_count = 0
    missing: dict[str, str] = {}
    rows = []
    for row in parsed.rows:
        box, box_name = _target(row, boxes)
        if not row.errors and row.amount_cents is not None:
            try:
                budget.normalise_line(_data(row, 0, row.amount_cents, row.note), ids)
            except InvalidInputError as exc:
                row.errors.append(str(exc))
        replaces = duplicates = None
        if not row.errors:
            if box is None:
                box_name = missing.setdefault(budget_csv.fold(row.category), row.category)
            else:
                key = (box.id, budget_csv.fold(row.label), row.owner_id)
                duplicates = filled.get(key)
                if candidates := placeholders.get(key):
                    replaces = candidates.pop(0)
        del row.errors[budget_csv.MAX_ERRORS - error_count :]
        error_count += len(row.errors)
        amount = row.amount_cents
        rows.append(
            PreviewRow(
                line_number=row.line_number,
                label=row.label,
                type=row.type,
                box_id=None if box is None else box.id,
                box_name=box_name,
                amount_cents=amount,
                frequency=row.frequency,
                monthly_cents=None
                if amount is None
                else rules.monthly_cents(amount, row.frequency),
                owner_id=row.owner_id,
                split_mode=row.split_mode,
                fixed_shares=None
                if row.fixed_shares is None
                else [budget.Share(m, row.fixed_shares[m]) for m in ids],
                is_provision=row.is_provision,
                note=row.note,
                replaces_line_id=replaces,
                errors=row.errors,
                duplicates_line_id=duplicates,
            )
        )
        if error_count >= budget_csv.MAX_ERRORS:
            errors.append(
                f"Plus de {budget_csv.MAX_ERRORS - 1} erreurs : analyse interrompue, "
                "corrigez-les puis relancez l'aperçu"
            )
            break
    return Preview(
        valid=not errors and bool(rows) and not any(r.errors for r in rows),
        errors=errors,
        rows=rows,
        missing_boxes=list(missing.values()),
        replaced_count=sum(r.replaces_line_id is not None for r in rows),
        duplicate_count=sum(r.duplicates_line_id is not None for r in rows),
    )


def preview(ctx: AppContext, content: str) -> Preview:
    """What an import would do; writes nothing."""
    members, parsed = _read(ctx, content)
    with ctx.db.begin() as db:
        return _analyse(db, members, parsed)


def confirm(ctx: AppContext, content: str, *, create_missing_boxes: bool) -> Imported:
    """Write every row in one transaction, or nothing if any of them is invalid."""
    members, parsed = _read(ctx, content)
    with ctx.db.begin() as db:
        plan = _analyse(db, members, parsed)
        if not plan.valid:
            bad = next((r for r in plan.rows if r.errors), None)
            message = (
                plan.errors[0]
                if plan.errors or bad is None
                else f"Ligne {bad.line_number} : {bad.errors[0]}"
            )
            raise InvalidInputError(message, "content")
        if plan.missing_boxes and not create_missing_boxes:
            names = ", ".join(plan.missing_boxes)
            raise InvalidInputError(
                f"Box absentes, à créer avant l'import : {names}", "create_missing_boxes"
            )
        created = {
            budget_csv.fold(name): budget.add_box(db, name, "other", "gray").id
            for name in plan.missing_boxes
        }
        for row in plan.rows:
            assert row.amount_cents is not None  # noqa: S101  # guaranteed by plan.valid
            box_id = row.box_id or created[budget_csv.fold(row.box_name)]
            data = budget.LineData(
                box_id=box_id,
                name=row.label,
                amount_cents=row.amount_cents,
                frequency=row.frequency,
                owner_id=row.owner_id,
                split_mode=row.split_mode,
                fixed_shares=None
                if row.fixed_shares is None
                else {share.member_id: share.amount_cents for share in row.fixed_shares},
                is_provision=row.is_provision,
                note=row.note,
            )
            if row.replaces_line_id is None:
                budget.add_line(db, data)
            else:
                budget.fill_line(db, row.replaces_line_id, data)
            db.flush()
        return Imported(
            imported_count=len(plan.rows),
            replaced_count=plan.replaced_count,
            created_boxes=plan.missing_boxes,
            budget=budget.read_snapshot(db),
        )
