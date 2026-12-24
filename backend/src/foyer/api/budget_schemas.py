"""Budget request and response models.

Money is always an integer number of cents (`*_cents`), never a float nor a string.
Shares of a whole are integers in basis points (`share_bp`, 10000 = 100 %).
"""

from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from foyer.domain.budget import BoxKind, Frequency, RemainderLevel, SplitMode, Status
from foyer.importers.budget_csv import LineType

MAX_CENTS = 100_000_000_000

Cents = Annotated[int, Field(strict=True, ge=0, le=MAX_CENTS)]
Id = Annotated[int, Field(strict=True, ge=1, le=2**53)]
Key = Annotated[str, Field(pattern=r"^[a-z0-9-]{1,32}$")]


class _Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _Patch(_Request):
    """Partial update: omitted fields are kept, and only listed fields accept null."""

    _nullable: frozenset[str] = frozenset()

    @model_validator(mode="after")
    def _no_null(self) -> Self:
        for name in self.model_fields_set - self._nullable:
            if getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self


class BoxCreate(_Request):
    name: str = Field(max_length=200)
    icon: Key = "other"
    color: Key = "gray"


class BoxUpdate(_Patch):
    name: str | None = Field(default=None, max_length=200)
    icon: Key | None = None
    color: Key | None = None


class BoxOrder(_Request):
    box_ids: list[Id] = Field(max_length=500)


class LineOrder(_Request):
    line_ids: list[Id] = Field(max_length=500)


class FixedShare(_Request):
    member_id: Id
    amount_cents: Cents


FixedShares = Annotated[list[FixedShare], Field(min_length=2, max_length=2)]


class PercentShare(_Request):
    member_id: Id
    share_bp: Annotated[int, Field(strict=True, ge=0, le=10_000)]


PercentShares = Annotated[list[PercentShare], Field(min_length=2, max_length=2)]


class LineCreate(_Request):
    box_id: Id
    name: str = Field(max_length=200)
    # May be omitted for a fixed split: the fixed shares then give the amount.
    amount_cents: Cents | None = None
    frequency: Frequency = "monthly"
    owner_id: Id | None = None
    split_mode: SplitMode = "equal"
    fixed_shares: FixedShares | None = None
    percent_shares: PercentShares | None = None
    counts_in_split: bool = True
    is_provision: bool = False
    note: str = Field(default="", max_length=2000)


class LineUpdate(_Patch):
    _nullable = frozenset({"owner_id", "fixed_shares", "percent_shares"})

    box_id: Id | None = None
    name: str | None = Field(default=None, max_length=200)
    amount_cents: Cents | None = None
    frequency: Frequency | None = None
    owner_id: Id | None = None
    split_mode: SplitMode | None = None
    fixed_shares: FixedShares | None = None
    percent_shares: PercentShares | None = None
    counts_in_split: bool | None = None
    is_provision: bool | None = None
    note: str | None = Field(default=None, max_length=2000)


# Batches: a negative id names something created earlier in the same request.
Ref = Annotated[int, Field(strict=True, ge=-(2**53), le=2**53)]
TempId = Annotated[int, Field(strict=True, ge=-9_999_999, le=-1)]
MAX_OPERATIONS = 500


class BatchLineCreate(LineCreate):
    box_id: Ref


class BatchLineUpdate(LineUpdate):
    box_id: Ref | None = None


class BoxCreateOp(_Request):
    op: Literal["box.create"]
    temp_id: TempId
    data: BoxCreate


class BoxUpdateOp(_Request):
    op: Literal["box.update"]
    id: Ref
    data: BoxUpdate


class BoxDeleteOp(_Request):
    op: Literal["box.delete"]
    id: Ref
    lines: Literal["move", "delete"] | None = None
    target_box_id: Ref | None = None


class BoxDuplicateOp(_Request):
    op: Literal["box.duplicate"]
    id: Ref
    temp_id: TempId


class BoxReorderOp(_Request):
    op: Literal["box.reorder"]
    box_ids: list[Ref] = Field(max_length=500)


class LineReorderOp(_Request):
    op: Literal["line.reorder"]
    box_id: Ref
    line_ids: list[Ref] = Field(max_length=500)


class LineCreateOp(_Request):
    op: Literal["line.create"]
    temp_id: TempId
    data: BatchLineCreate


class LineUpdateOp(_Request):
    op: Literal["line.update"]
    id: Ref
    data: BatchLineUpdate


class LineDeleteOp(_Request):
    op: Literal["line.delete"]
    id: Ref


Operation = Annotated[
    BoxCreateOp
    | BoxUpdateOp
    | BoxDeleteOp
    | BoxDuplicateOp
    | BoxReorderOp
    | LineReorderOp
    | LineCreateOp
    | LineUpdateOp
    | LineDeleteOp,
    Field(discriminator="op"),
]


class ApplyRequest(_Request):
    operations: list[Operation] = Field(max_length=MAX_OPERATIONS)


class SimulateRequest(ApplyRequest):
    member: Id | None = None


class _Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class BudgetMemberOut(_Out):
    id: int
    name: str
    color: str


class ShareOut(_Out):
    member_id: int
    amount_cents: int


class PercentShareOut(_Out):
    member_id: int
    share_bp: int


class LineOut(_Out):
    id: int
    box_id: int
    name: str
    amount_cents: int
    frequency: Frequency
    monthly_cents: int
    owner_id: int | None
    split_mode: SplitMode
    fixed_shares: list[ShareOut] | None
    percent_shares: list[PercentShareOut] | None
    shares: list[ShareOut]
    counts_in_split: bool
    is_provision: bool
    note: str
    position: int


class BoxOut(_Out):
    id: int
    name: str
    icon: str
    color: str
    position: int
    special_kind: BoxKind | None
    monthly_cents: int
    share_bp: int | None
    member_totals: list[ShareOut]
    lines: list[LineOut]


class TotalsOut(_Out):
    income_cents: int
    taxes_cents: int
    personal_spending_cents: int
    common_spending_cents: int
    spending_cents: int
    savings_cents: int
    remainder_cents: int
    status: Status
    remainder_level: RemainderLevel


class MemberTotalsOut(TotalsOut):
    member_id: int


class SliceOut(_Out):
    box_id: int | None
    box_ids: list[int]
    name: str
    icon: str | None
    color: str | None
    amount_cents: int
    share_bp: int


class PieOut(_Out):
    scope: Literal["household", "common", "member"]
    member_id: int | None
    total_cents: int
    slices: list[SliceOut]


class LargestLineOut(_Out):
    line_id: int
    box_id: int
    name: str
    owner_id: int | None
    monthly_cents: int


class BudgetOut(_Out):
    """Everything the Budget screen displays."""

    members: list[BudgetMemberOut]
    boxes: list[BoxOut]
    member_totals: list[MemberTotalsOut]
    household: TotalsOut
    pies: list[PieOut]
    largest_lines: list[LargestLineOut]


class ImportPreviewRequest(_Request):
    """Text of the CSV file; the service states the real size limit in French."""

    content: str = Field(max_length=250_000)


class ImportConfirmRequest(ImportPreviewRequest):
    create_missing_boxes: bool = False


class ImportRowOut(_Out):
    line_number: int
    label: str
    type: LineType | None
    box_id: int | None
    box_name: str
    amount_cents: int | None
    frequency: Frequency
    monthly_cents: int | None
    owner_id: int | None
    split_mode: SplitMode
    fixed_shares: list[ShareOut] | None
    is_provision: bool
    note: str
    replaces_line_id: int | None
    errors: list[str]
    duplicates_line_id: int | None


class ImportPreview(_Out):
    valid: bool
    errors: list[str]
    rows: list[ImportRowOut]
    missing_boxes: list[str]
    replaced_count: int
    duplicate_count: int


class ImportResult(_Out):
    imported_count: int
    replaced_count: int
    created_boxes: list[str]
    budget: BudgetOut


class BudgetChange(BaseModel):
    """Answer to every write: the affected box or line, and the recomputed budget."""

    id: int | None
    budget: BudgetOut
