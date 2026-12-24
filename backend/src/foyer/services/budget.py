"""Budget boxes and lines: validated writes and the computed snapshot of the screen.

Deletions are soft, for undo; old ones are purged at startup.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, fields, replace
from datetime import datetime, timedelta
from typing import Literal, cast

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from foyer.db.models import Box, BudgetLine, Loan, Member
from foyer.domain import budget as rules
from foyer.importers.budget_csv import MAX_CENTS, ODD_SPACES
from foyer.services.context import AppContext
from foyer.services.errors import ConflictError, InvalidInputError, NotFoundError

UNDO_RETENTION = timedelta(hours=24)
BOX_NAME_MAX = 50
LINE_NAME_MAX = 80
NOTE_MAX = 500
LARGEST_LINES = 8
_COPY_SUFFIX = " (copie)"


@dataclass(frozen=True)
class LineData:
    """The editable fields of a line."""

    box_id: int
    name: str
    amount_cents: int | None  # None: derived from the fixed shares
    frequency: rules.Frequency = "monthly"
    owner_id: int | None = None
    split_mode: rules.SplitMode = "equal"
    fixed_shares: dict[int, int] | None = None  # member id to cents
    counts_in_split: bool = True
    is_provision: bool = False
    note: str = ""
    percent_shares: dict[int, int] | None = None  # member id to basis points


@dataclass(frozen=True)
class PercentShare:
    member_id: int
    share_bp: int


@dataclass(frozen=True)
class Share:
    member_id: int
    amount_cents: int


@dataclass(frozen=True)
class MemberView:
    id: int
    name: str
    color: str


@dataclass(frozen=True)
class LineView:
    id: int
    box_id: int
    name: str
    amount_cents: int
    frequency: rules.Frequency
    monthly_cents: int
    owner_id: int | None
    split_mode: rules.SplitMode
    fixed_shares: list[Share] | None
    percent_shares: list[PercentShare] | None
    shares: list[Share]
    counts_in_split: bool
    is_provision: bool
    note: str
    position: int


@dataclass(frozen=True)
class BoxView:
    id: int
    name: str
    icon: str
    color: str
    position: int
    special_kind: rules.BoxKind | None
    monthly_cents: int
    share_bp: int | None  # None for income, tax and savings boxes
    member_totals: list[Share]  # monthly, adds up to monthly_cents
    lines: list[LineView]


@dataclass(frozen=True)
class MemberTotals(rules.Totals):
    member_id: int


@dataclass(frozen=True)
class PieView:
    scope: Literal["household", "common", "member"]
    member_id: int | None
    total_cents: int
    slices: list[rules.Slice]


@dataclass(frozen=True)
class LargestLine:
    line_id: int
    box_id: int
    name: str
    owner_id: int | None
    monthly_cents: int


@dataclass(frozen=True)
class Snapshot:
    members: list[MemberView]
    boxes: list[BoxView]
    member_totals: list[MemberTotals]
    household: rules.Totals
    pies: list[PieView]
    largest_lines: list[LargestLine]


# Reading


def _live_boxes(db: Session) -> list[Box]:
    query = select(Box).where(Box.deleted_at.is_(None)).order_by(Box.position, Box.id)
    return list(db.scalars(query))


def _live_lines(db: Session, box_id: int | None = None) -> list[BudgetLine]:
    query = select(BudgetLine).where(BudgetLine.deleted_at.is_(None))
    if box_id is not None:
        query = query.where(BudgetLine.box_id == box_id)
    return list(db.scalars(query.order_by(BudgetLine.position, BudgetLine.id)))


def _member_ids(db: Session) -> list[int]:
    return list(db.scalars(select(Member.id).order_by(Member.id)))


def _rule_line(row: BudgetLine, kind: str | None, members: Sequence[int]) -> rules.Line:
    fixed = None
    if row.fixed_first_cents is not None and row.fixed_second_cents is not None:
        fixed = (row.fixed_first_cents, row.fixed_second_cents)
    return rules.Line(
        id=row.id,
        box_id=row.box_id,
        kind=cast("rules.BoxKind | None", kind),
        name=row.name,
        amount_cents=row.amount_cents,
        frequency=cast("rules.Frequency", row.frequency),
        owner=None if row.owner_id is None else members.index(row.owner_id),
        split_mode=cast("rules.SplitMode", row.split_mode),
        fixed=fixed,
        counts_in_split=row.counts_in_split,
        percent=None
        if row.percent_first_bp is None
        else (row.percent_first_bp, rules.FULL_BP - row.percent_first_bp),
    )


def _shares(members: Sequence[int], pair: rules.Pair) -> list[Share]:
    return [Share(member, cents) for member, cents in zip(members, pair, strict=True)]


def _line_view(
    row: BudgetLine, line: rules.Line, members: Sequence[int], incomes: rules.Pair
) -> LineView:
    return LineView(
        id=row.id,
        box_id=row.box_id,
        name=row.name,
        amount_cents=row.amount_cents,
        frequency=line.frequency,
        monthly_cents=rules.monthly_cents(line.amount_cents, line.frequency),
        owner_id=row.owner_id,
        split_mode=line.split_mode,
        fixed_shares=None if line.fixed is None else _shares(members, line.fixed),
        percent_shares=None
        if line.percent is None
        else [PercentShare(m, bp) for m, bp in zip(members, line.percent, strict=True)],
        shares=_shares(members, rules.line_shares(line, incomes)),
        counts_in_split=row.counts_in_split,
        is_provision=row.is_provision,
        note=row.note,
        position=row.position,
    )


def _pies(boxes: Sequence[BoxView], members: Sequence[int]) -> list[PieView]:
    # Every box money leaves from, taxes and savings included.
    outgoing = [box for box in boxes if box.special_kind != "income"]
    infos = [rules.BoxInfo(box.id, box.name, box.icon, box.color) for box in outgoing]
    scopes: list[tuple[Literal["household", "common", "member"], int | None, dict[int, int]]] = [
        ("household", None, {box.id: box.monthly_cents for box in outgoing}),
        (
            "common",
            None,
            {
                box.id: sum(line.monthly_cents for line in box.lines if line.owner_id is None)
                for box in outgoing
            },
        ),
    ]
    for index, member in enumerate(members):
        amounts = {box.id: box.member_totals[index].amount_cents for box in outgoing}
        scopes.append(("member", member, amounts))
    return [PieView(scope, member, *rules.pie(infos, amounts)) for scope, member, amounts in scopes]


def _only(index: int | None, pair: rules.Pair) -> rules.Pair:
    """In the view of one member, the other one bears nothing."""
    if index is None:
        return pair
    return (pair[0], 0) if index == 0 else (0, pair[1])


@dataclass(frozen=True)
class SpendingLine:
    rule: rules.Line
    box_name: str


def spending_lines(db: Session) -> tuple[rules.Pair, list[SpendingLine]]:
    """The household split basis, and the live spending lines in screen order."""
    ids = _member_ids(db)
    boxes = {box.id: box for box in _live_boxes(db)}
    lines = [
        _rule_line(row, boxes[row.box_id].special_kind, ids)
        for row in _live_lines(db)
        if row.box_id in boxes
    ]
    order = {box_id: rank for rank, box_id in enumerate(boxes)}
    spending = [
        SpendingLine(line, boxes[line.box_id].name)
        for line in sorted(lines, key=lambda line: order[line.box_id])
        if line.kind in rules.SPENDING_KINDS
    ]
    return rules.split_basis(lines), spending


def read_snapshot(db: Session, member_id: int | None = None) -> Snapshot:
    """The household budget, or the part of one member.

    In the latter case lines keep what was typed (amount, shares of both), while
    `monthly_cents` and every total only count what this member bears.
    """
    members = list(db.scalars(select(Member).order_by(Member.id)))
    ids = [member.id for member in members]
    if member_id is not None and member_id not in ids:
        raise NotFoundError
    index = None if member_id is None else ids.index(member_id)
    boxes = _live_boxes(db)
    kinds = {box.id: box.special_kind for box in boxes}
    rows = [row for row in _live_lines(db) if row.box_id in kinds]
    lines = [_rule_line(row, kinds[row.box_id], ids) for row in rows]
    incomes = rules.split_basis(lines)
    if index is not None:  # the split basis stays that of the household
        keep = [line.owner in (None, index) for line in lines]
        rows = [row for row, kept in zip(rows, keep, strict=True) if kept]
        lines = [line for line, kept in zip(lines, keep, strict=True) if kept]
    views = [_line_view(row, line, ids, incomes) for row, line in zip(rows, lines, strict=True)]
    if index is None:
        per_member, household = rules.totals(lines)
    else:
        views = [replace(v, monthly_cents=v.shares[index].amount_cents) for v in views]
        # Totals of all the lines given, on the household basis.
        household = rules.member_totals(lines, incomes, index)
        nothing = rules.member_totals((), incomes, index)
        per_member = (household, nothing) if index == 0 else (nothing, household)

    by_box: dict[int, list[LineView]] = {box.id: [] for box in boxes}
    for view in views:
        by_box[view.box_id].append(view)
    box_views = []
    for box in boxes:
        kind = cast("rules.BoxKind | None", box.special_kind)
        total = sum(view.monthly_cents for view in by_box[box.id])
        box_views.append(
            BoxView(
                id=box.id,
                name=box.name,
                icon=box.icon,
                color=box.color,
                position=box.position,
                special_kind=kind,
                monthly_cents=total,
                share_bp=rules.share_bp(total, household.spending_cents)
                if kind in rules.SPENDING_KINDS
                else None,
                member_totals=_shares(
                    ids,
                    _only(
                        index,
                        rules.sum_shares(
                            (line for line in lines if line.box_id == box.id), incomes
                        ),
                    ),
                ),
                lines=by_box[box.id],
            )
        )

    spending = [
        view
        for view in views
        if kinds[view.box_id] in rules.SPENDING_KINDS and view.monthly_cents > 0
    ]
    largest = sorted(spending, key=lambda view: (-view.monthly_cents, view.id))[:LARGEST_LINES]
    return Snapshot(
        members=[MemberView(m.id, m.name, m.color) for m in members],
        boxes=box_views,
        member_totals=[
            MemberTotals(
                member_id=member,
                **{f.name: getattr(value, f.name) for f in fields(rules.Totals)},
            )
            for member, value in zip(ids, per_member, strict=True)
        ],
        household=household,
        pies=_pies(box_views, ids),
        largest_lines=[
            LargestLine(v.id, v.box_id, v.name, v.owner_id, v.monthly_cents) for v in largest
        ],
    )


def snapshot(ctx: AppContext, member_id: int | None = None) -> Snapshot:
    with ctx.db.begin() as db:
        return read_snapshot(db, member_id)


# Boxes


def check_text(value: str, maximum: int, label: str, location: str) -> str:
    text = value.translate(ODD_SPACES).strip()
    if not text or len(text) > maximum:
        raise InvalidInputError(f"{label} doit contenir de 1 à {maximum} caractères", location)
    if not text.isprintable():
        raise InvalidInputError(f"{label} contient des caractères interdits", location)
    return text


def _box(db: Session, box_id: int) -> Box:
    box = db.get(Box, box_id)
    if box is None or box.deleted_at is not None:
        raise NotFoundError
    return box


def _check_same_nature(source: Box, target: Box) -> None:
    kinds = (cast("rules.BoxKind | None", box.special_kind) for box in (source, target))
    if len({rules.nature(kind) for kind in kinds}) > 1:
        raise ConflictError(
            "Déplacement impossible entre revenus, impôts, épargne et dépenses : "
            "choisissez une box de même nature"
        )


def check_undoable(deleted_at: datetime, now: datetime) -> None:
    if deleted_at <= now - UNDO_RETENTION:
        raise ConflictError("Le délai pour annuler cette suppression est dépassé")


def _renumber(boxes: Sequence[Box]) -> None:
    for position, box in enumerate(boxes):
        box.position = position


def add_box(db: Session, name: str, icon: str, color: str, *, new_id: int | None = None) -> Box:
    """Add an ordinary box with an already validated name."""
    boxes = _live_boxes(db)
    box = Box(id=new_id, name=name, icon=icon, color=color, position=len(boxes))
    db.add(box)
    at = len(boxes) - 1 if boxes and boxes[-1].special_kind == "saving" else len(boxes)
    boxes.insert(at, box)
    _renumber(boxes)
    db.flush()
    return box


def new_box(db: Session, name: str, icon: str, color: str, *, new_id: int | None = None) -> Box:
    """Append an ordinary box, before the savings box if that one is last."""
    text = check_text(name, BOX_NAME_MAX, "Le nom de la box", "name")
    return add_box(db, text, icon, color, new_id=new_id)


def edit_box(
    db: Session, box_id: int, *, name: str | None, icon: str | None, color: str | None
) -> Box:
    text = None if name is None else check_text(name, BOX_NAME_MAX, "Le nom de la box", "name")
    box = _box(db, box_id)
    box.name = text or box.name
    box.icon = icon or box.icon
    box.color = color or box.color
    db.flush()
    return box


def copy_box(
    db: Session,
    box_id: int,
    *,
    new_id: int | None = None,
    line_id: Callable[[int, int], int] | None = None,
) -> tuple[Box, list[tuple[int, BudgetLine]]]:
    """Copy an ordinary box and its lines, right after the source.

    `line_id` chooses the id of each copy from the source line id and its rank.
    Returns the new box and (source line id, copy) pairs.
    """
    source = _box(db, box_id)
    if source.special_kind is not None:
        raise ConflictError("Cette box particulière ne peut pas être dupliquée")
    copy = Box(
        id=new_id,
        name=source.name[: BOX_NAME_MAX - len(_COPY_SUFFIX)] + _COPY_SUFFIX,
        icon=source.icon,
        color=source.color,
        position=source.position,
    )
    boxes = _live_boxes(db)
    boxes.insert(boxes.index(source) + 1, copy)
    db.add(copy)
    _renumber(boxes)
    db.flush()
    columns = [
        column.key
        for column in BudgetLine.__table__.columns
        if column.key not in ("id", "box_id", "undo_box_id")
    ]
    copies = []
    for rank, row in enumerate(_live_lines(db, source.id)):
        line = BudgetLine(box_id=copy.id, **{key: getattr(row, key) for key in columns})
        if line_id is not None:
            line.id = line_id(row.id, rank)
        db.add(line)
        copies.append((row.id, line))
    db.flush()
    return copy, copies


def order_boxes(db: Session, box_ids: Sequence[int]) -> None:
    boxes = {box.id: box for box in _live_boxes(db)}
    if sorted(box_ids) != sorted(boxes):
        raise InvalidInputError("L'ordre doit contenir chaque box une seule fois", "box_ids")
    _renumber([boxes[box_id] for box_id in box_ids])
    db.flush()


def order_lines(db: Session, box_id: int, line_ids: Sequence[int]) -> None:
    """Put the lines of a box in the given order; all of them must be listed."""
    _box(db, box_id)
    rows = {row.id: row for row in _live_lines(db, box_id)}
    if sorted(line_ids) != sorted(rows):
        raise InvalidInputError(
            "L'ordre doit contenir chaque ligne de la box une seule fois", "line_ids"
        )
    for position, line_id in enumerate(line_ids):
        rows[line_id].position = position
    db.flush()


def remove_box(
    db: Session,
    now: datetime,
    box_id: int,
    *,
    lines: Literal["move", "delete"] | None,
    target_box_id: int | None,
) -> Box:
    """Delete an ordinary box, moving its lines away or deleting them with it."""
    box = _box(db, box_id)
    if box.special_kind is not None:
        raise ConflictError("Cette box particulière ne peut pas être supprimée")
    rows = _live_lines(db, box.id)
    if rows and lines is None:
        raise ConflictError("Cette box contient des lignes : déplacez-les ou supprimez-les")
    # A new deletion replaces any older undo information for this id.
    db.execute(update(BudgetLine).where(BudgetLine.undo_box_id == box.id).values(undo_box_id=None))
    if rows and lines == "move":
        if target_box_id is None or target_box_id == box.id:
            raise InvalidInputError("Choisissez une autre box", "target_box_id")
        target = _box(db, target_box_id)
        _check_same_nature(box, target)
        position = _next_position(db, target.id)
        for offset, row in enumerate(rows):
            row.box_id, row.position, row.undo_box_id = target.id, position + offset, box.id
    else:
        for row in rows:
            row.deleted_at, row.undo_box_id = now, box.id
    box.deleted_at = now
    db.flush()
    return box


def create_box(ctx: AppContext, name: str, icon: str, color: str) -> tuple[int, Snapshot]:
    with ctx.db.begin() as db:
        box = new_box(db, name, icon, color)
        return box.id, read_snapshot(db)


def update_box(
    ctx: AppContext, box_id: int, *, name: str | None, icon: str | None, color: str | None
) -> tuple[int, Snapshot]:
    with ctx.db.begin() as db:
        box = edit_box(db, box_id, name=name, icon=icon, color=color)
        return box.id, read_snapshot(db)


def duplicate_box(ctx: AppContext, box_id: int) -> tuple[int, Snapshot]:
    with ctx.db.begin() as db:
        copy, _ = copy_box(db, box_id)
        return copy.id, read_snapshot(db)


def reorder_boxes(ctx: AppContext, box_ids: Sequence[int]) -> tuple[int | None, Snapshot]:
    with ctx.db.begin() as db:
        order_boxes(db, box_ids)
        return None, read_snapshot(db)


def reorder_lines(
    ctx: AppContext, box_id: int, line_ids: Sequence[int]
) -> tuple[int | None, Snapshot]:
    with ctx.db.begin() as db:
        order_lines(db, box_id, line_ids)
        return None, read_snapshot(db)


def delete_box(
    ctx: AppContext,
    box_id: int,
    *,
    lines: Literal["move", "delete"] | None,
    target_box_id: int | None,
) -> tuple[int, Snapshot]:
    with ctx.db.begin() as db:
        box = remove_box(db, ctx.clock(), box_id, lines=lines, target_box_id=target_box_id)
        return box.id, read_snapshot(db)


def restore_box(ctx: AppContext, box_id: int) -> tuple[int, Snapshot]:
    """Undo a box deletion, bringing back the lines it moved or deleted."""
    with ctx.db.begin() as db:
        box = db.get(Box, box_id)
        if box is None:
            raise NotFoundError
        if box.deleted_at is not None:
            check_undoable(box.deleted_at, ctx.clock())
            box.deleted_at = None
            db.execute(
                update(BudgetLine)
                .where(BudgetLine.undo_box_id == box.id)
                .values(box_id=box.id, deleted_at=None, undo_box_id=None)
            )
            db.flush()
        return box.id, read_snapshot(db)


# Lines


def _next_position(db: Session, box_id: int) -> int:
    highest = db.scalar(select(func.max(BudgetLine.position)).where(BudgetLine.box_id == box_id))
    return 0 if highest is None else highest + 1


def _line(db: Session, line_id: int) -> BudgetLine:
    row = db.get(BudgetLine, line_id)
    if row is None or row.deleted_at is not None:
        raise NotFoundError
    return row


def _fixed_split(data: LineData, members: Sequence[int]) -> tuple[rules.Pair | None, int]:
    """The fixed shares in member order, and the line amount they must add up to."""
    shares = data.fixed_shares
    if shares is not None and set(shares) != set(members):
        raise InvalidInputError("Indiquez un montant pour chaque membre", "fixed_shares")
    fixed = None if shares is None else (shares[members[0]], shares[members[1]])
    amount = data.amount_cents
    if amount is None and fixed is not None:
        # Fixed shares are monthly; the line amount is per period of its frequency.
        amount = sum(fixed) * rules.MONTHS[data.frequency]
        if amount > MAX_CENTS:
            raise InvalidInputError("Ce montant est trop élevé", "fixed_shares")
    try:
        rules.split(rules.monthly_cents(amount or 0, data.frequency), "fixed", fixed=fixed)
    except rules.SplitError as exc:
        raise InvalidInputError(str(exc), "fixed_shares") from None
    # `split` rejected missing shares, so the amount is known here.
    return fixed, cast("int", amount)


def normalise_line(data: LineData, members: Sequence[int]) -> LineData:
    """Validate the resulting state of a line and drop what does not apply to it."""
    name = check_text(data.name, LINE_NAME_MAX, "Le libellé", "name")
    note = data.note.strip()
    if len(note) > NOTE_MAX:
        raise InvalidInputError(f"La note est limitée à {NOTE_MAX} caractères", "note")
    if data.owner_id is not None:
        if data.owner_id not in members:
            raise InvalidInputError("Ce membre n'existe pas", "owner_id")
        # A personal line has no split: it starts again at 50/50 if it becomes common.
        if data.amount_cents is None:
            raise InvalidInputError("Indiquez le montant", "amount_cents")
        return replace(
            data,
            name=name,
            note=note,
            split_mode="equal",
            fixed_shares=None,
            percent_shares=None,
        )
    fixed, amount = None, data.amount_cents
    if data.split_mode == "fixed":
        fixed, amount = _fixed_split(data, members)
    percent = None
    if data.split_mode == "percent":
        given = data.percent_shares
        if given is not None and set(given) != set(members):
            raise InvalidInputError("Indiquez un pourcentage pour chaque membre", "percent_shares")
        percent = None if given is None else (given[members[0]], given[members[1]])
        try:
            rules.split(0, "percent", percent=percent)
        except rules.SplitError as exc:
            raise InvalidInputError(str(exc), "percent_shares") from None
    if amount is None:
        raise InvalidInputError("Indiquez le montant", "amount_cents")
    return replace(
        data,
        name=name,
        amount_cents=amount,
        note=note,
        fixed_shares=data.fixed_shares if fixed else None,
        percent_shares=data.percent_shares if percent else None,
    )


def _apply(row: BudgetLine, data: LineData, members: Sequence[int]) -> None:
    shares = data.fixed_shares
    row.box_id = data.box_id
    row.name = data.name
    row.amount_cents = cast("int", data.amount_cents)  # set by normalise_line
    row.frequency = data.frequency
    row.owner_id = data.owner_id
    row.split_mode = data.split_mode
    row.fixed_first_cents = None if shares is None else shares[members[0]]
    row.fixed_second_cents = None if shares is None else shares[members[1]]
    percent = data.percent_shares
    row.percent_first_bp = None if percent is None else percent[members[0]]
    row.counts_in_split = data.counts_in_split
    row.is_provision = data.is_provision
    row.note = data.note


def _data(row: BudgetLine, members: Sequence[int]) -> LineData:
    fixed = None
    if row.fixed_first_cents is not None and row.fixed_second_cents is not None:
        fixed = {members[0]: row.fixed_first_cents, members[1]: row.fixed_second_cents}
    percent = None
    if row.percent_first_bp is not None:
        first = row.percent_first_bp
        percent = {members[0]: first, members[1]: rules.FULL_BP - first}
    return LineData(
        percent_shares=percent,
        box_id=row.box_id,
        name=row.name,
        amount_cents=row.amount_cents,
        frequency=cast("rules.Frequency", row.frequency),
        owner_id=row.owner_id,
        split_mode=cast("rules.SplitMode", row.split_mode),
        fixed_shares=fixed,
        counts_in_split=row.counts_in_split,
        is_provision=row.is_provision,
        note=row.note,
    )


def add_line(db: Session, data: LineData, *, new_id: int | None = None) -> BudgetLine:
    members = _member_ids(db)
    _box(db, data.box_id)
    row = BudgetLine(id=new_id, position=_next_position(db, data.box_id))
    _apply(row, normalise_line(data, members), members)
    db.add(row)
    return row


def fill_line(db: Session, line_id: int, data: LineData) -> None:
    """Overwrite a line of the same box; an empty note or the split flag keep their value."""
    members = _member_ids(db)
    row = _line(db, line_id)
    data = replace(data, counts_in_split=row.counts_in_split, note=data.note or row.note)
    _apply(row, normalise_line(data, members), members)
    row.undo_box_id = None


def create_line(ctx: AppContext, data: LineData) -> tuple[int, Snapshot]:
    with ctx.db.begin() as db:
        row = add_line(db, data)
        db.flush()
        return row.id, read_snapshot(db)


def change_line(db: Session, line_id: int, changes: dict[str, object]) -> BudgetLine:
    """Apply a partial change; `changes` maps LineData field names to new values."""
    members = _member_ids(db)
    row = _line(db, line_id)
    current = _data(row, members)
    data = replace(current, **changes)  # type: ignore[arg-type]
    if (
        "amount_cents" not in changes
        and changes.get("fixed_shares") is not None
        and data.fixed_shares is not None
        and data.split_mode == "fixed"
        and data.owner_id is None
        # An amount that already matches is kept: deriving it again could move it by a cent.
        and rules.monthly_cents(cast("int", current.amount_cents), data.frequency)
        != sum(data.fixed_shares.values())
    ):
        data = replace(data, amount_cents=None)
    if data.box_id != current.box_id:
        _check_same_nature(_box(db, current.box_id), _box(db, data.box_id))
        row.position = _next_position(db, data.box_id)
    _apply(row, normalise_line(data, members), members)
    row.undo_box_id = None
    db.flush()
    return row


def remove_line(db: Session, now: datetime, line_id: int) -> BudgetLine:
    row = _line(db, line_id)
    row.deleted_at, row.undo_box_id = now, None
    db.flush()
    return row


def update_line(ctx: AppContext, line_id: int, changes: dict[str, object]) -> tuple[int, Snapshot]:
    with ctx.db.begin() as db:
        row = change_line(db, line_id, changes)
        return row.id, read_snapshot(db)


def delete_line(ctx: AppContext, line_id: int) -> tuple[int, Snapshot]:
    with ctx.db.begin() as db:
        row = remove_line(db, ctx.clock(), line_id)
        return row.id, read_snapshot(db)


def restore_line(ctx: AppContext, line_id: int) -> tuple[int, Snapshot]:
    with ctx.db.begin() as db:
        row = db.get(BudgetLine, line_id)
        if row is None:
            raise NotFoundError
        box = db.get_one(Box, row.box_id)
        if box.deleted_at is not None:
            raise ConflictError("Restaurez d'abord la box de cette ligne")
        if row.deleted_at is not None:  # repeating the call must not cancel a box undo
            check_undoable(row.deleted_at, ctx.clock())
            row.deleted_at, row.undo_box_id = None, None
            db.flush()
        return row.id, read_snapshot(db)


def startup_purge(ctx: AppContext) -> None:
    """Drop what was deleted too long ago to be undone."""
    limit = ctx.clock() - UNDO_RETENTION
    with ctx.db.begin() as db:
        gone = list(db.scalars(select(Box.id).where(Box.deleted_at <= limit)))
        db.execute(delete(BudgetLine).where(BudgetLine.deleted_at <= limit))
        db.execute(
            update(BudgetLine).where(BudgetLine.undo_box_id.in_(gone)).values(undo_box_id=None)
        )
        # Lines still in a purged box are deleted ones: the foreign key cascades.
        db.execute(delete(Box).where(Box.id.in_(gone)))
        # Ids of removed lines may be given again: no loan must keep pointing to them.
        db.execute(
            update(Loan)
            .where(Loan.repayment_line_id.not_in(select(BudgetLine.id)))
            .values(repayment_line_id=None)
        )
