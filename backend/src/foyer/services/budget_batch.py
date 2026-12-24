"""Several budget writes in one transaction: applied, or only simulated.

A negative id names something created earlier in the same batch. A simulation really
inserts with these negative ids, then rolls everything back; an apply lets the database
choose the ids. Lines copied by a duplication get a negative id derived from the box
temporary id and the source line, so later operations can target them.
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Literal

from sqlalchemy.orm import Session

from foyer.services import budget
from foyer.services.context import AppContext
from foyer.services.errors import ConflictError, InvalidInputError, NotFoundError

# Above any temporary id of a request, so that derived ids never collide with them.
_COPY_BASE = 10_000_000
_RANK_OFFSET = 5_000_000


@dataclass(frozen=True)
class CreateBox:
    temp_id: int
    name: str
    icon: str
    color: str


@dataclass(frozen=True)
class UpdateBox:
    box_id: int
    name: str | None
    icon: str | None
    color: str | None


@dataclass(frozen=True)
class DeleteBox:
    box_id: int
    lines: Literal["move", "delete"] | None
    target_box_id: int | None


@dataclass(frozen=True)
class DuplicateBox:
    box_id: int
    temp_id: int


@dataclass(frozen=True)
class ReorderBoxes:
    box_ids: tuple[int, ...]


@dataclass(frozen=True)
class ReorderLines:
    box_id: int
    line_ids: tuple[int, ...]


@dataclass(frozen=True)
class CreateLine:
    temp_id: int
    data: budget.LineData


@dataclass(frozen=True)
class UpdateLine:
    line_id: int
    changes: dict[str, object]


@dataclass(frozen=True)
class DeleteLine:
    line_id: int


Operation = (
    CreateBox
    | UpdateBox
    | DeleteBox
    | DuplicateBox
    | ReorderBoxes
    | ReorderLines
    | CreateLine
    | UpdateLine
    | DeleteLine
)


class OperationError(Exception):
    """One operation of a batch failed; the message is shown to the user."""

    def __init__(self, index: int, status: int, message: str, field: str | None = None) -> None:
        super().__init__(message)
        self.index = index
        self.status = status
        self.field = field


def _resolve(ids: dict[int, int], ref: int) -> int:
    if ref > 0:
        return ref
    if ref not in ids:
        raise NotFoundError
    return ids[ref]


class _Batch:
    def __init__(self, db: Session, now: datetime, *, keep_temp_ids: bool) -> None:
        self.db = db
        self.now = now
        self.keep = keep_temp_ids
        self.boxes: dict[int, int] = {}  # temporary id to id in this transaction
        self.lines: dict[int, int] = {}

    def _new_id(self, ids: dict[int, int], temp_id: int) -> int | None:
        if temp_id in ids:
            raise InvalidInputError("Identifiant temporaire déjà utilisé", "temp_id")
        return temp_id if self.keep else None

    def run(self, operation: Operation) -> None:
        db, boxes, lines = self.db, self.boxes, self.lines
        match operation:
            case CreateBox(temp_id, name, icon, color):
                new_id = self._new_id(boxes, temp_id)
                boxes[temp_id] = budget.new_box(db, name, icon, color, new_id=new_id).id
            case UpdateBox(box_id, name, icon, color):
                budget.edit_box(db, _resolve(boxes, box_id), name=name, icon=icon, color=color)
            case DeleteBox(box_id, mode, target):
                budget.remove_box(
                    db,
                    self.now,
                    _resolve(boxes, box_id),
                    lines=mode,
                    target_box_id=None if target is None else _resolve(boxes, target),
                )
            case DuplicateBox(box_id, temp_id):
                self._duplicate(_resolve(boxes, box_id), temp_id)
            case ReorderBoxes(box_ids):
                budget.order_boxes(db, [_resolve(boxes, box_id) for box_id in box_ids])
            case ReorderLines(box_id, line_ids):
                budget.order_lines(
                    db, _resolve(boxes, box_id), [_resolve(lines, ref) for ref in line_ids]
                )
            case CreateLine(temp_id, data):
                new_id = self._new_id(lines, temp_id)
                data = replace(data, box_id=_resolve(boxes, data.box_id))
                row = budget.add_line(db, data, new_id=new_id)
                db.flush()
                lines[temp_id] = row.id
            case UpdateLine(line_id, changes):
                box_ref = changes.get("box_id")
                if isinstance(box_ref, int):
                    changes = changes | {"box_id": _resolve(boxes, box_ref)}
                budget.change_line(db, _resolve(lines, line_id), changes)
            case DeleteLine(line_id):
                budget.remove_line(db, self.now, _resolve(lines, line_id))

    def _duplicate(self, source_id: int, temp_id: int) -> None:
        new_id = self._new_id(self.boxes, temp_id)
        # Source line id (in this transaction) to its client-side id.
        known = {actual: temp for temp, actual in self.lines.items()}

        def copy_ref(source_line: int, rank: int) -> int:
            source = known.get(source_line, source_line)
            tail = source if 0 < source < _RANK_OFFSET else _RANK_OFFSET + rank
            return -(-temp_id * _COPY_BASE + tail)

        box, copies = budget.copy_box(
            self.db, source_id, new_id=new_id, line_id=copy_ref if self.keep else None
        )
        self.boxes[temp_id] = box.id
        for rank, (source_line, row) in enumerate(copies):
            self.lines[copy_ref(source_line, rank)] = row.id


def _run(batch: _Batch, operations: Sequence[Operation]) -> None:
    for index, operation in enumerate(operations):
        try:
            batch.run(operation)
        except NotFoundError:
            raise OperationError(
                index, 409, "Cet élément n'existe plus : il a été supprimé entre-temps"
            ) from None
        except ConflictError as exc:
            raise OperationError(index, 409, str(exc)) from None
        except InvalidInputError as exc:
            field = (
                exc.field
                if exc.field in ("temp_id", "box_ids", "line_ids", "target_box_id")
                else None
            )
            raise OperationError(index, 422, str(exc), field or f"data.{exc.field}") from None


def simulate(
    ctx: AppContext, operations: Sequence[Operation], member_id: int | None = None
) -> budget.Snapshot:
    """The budget as it would be. Nothing is ever committed."""
    with ctx.db() as db:
        try:
            _run(_Batch(db, ctx.clock(), keep_temp_ids=True), operations)
            return budget.read_snapshot(db, member_id)
        finally:
            db.rollback()


def apply(ctx: AppContext, operations: Sequence[Operation]) -> budget.Snapshot:
    """Apply every operation, or none."""
    with ctx.db.begin() as db:
        _run(_Batch(db, ctx.clock(), keep_temp_ids=False), operations)
        return budget.read_snapshot(db)
