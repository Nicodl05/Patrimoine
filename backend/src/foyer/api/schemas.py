"""Request and response models."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class _Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LoginRequest(_Request):
    name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=1024, repr=False)
    device_label: str | None = Field(default=None, max_length=100)


# Lengths below only bound the input; the rules and their messages are in the service.
class NewMemberRequest(_Request):
    name: str = Field(max_length=100)
    color: str = Field(max_length=16)
    password: str = Field(max_length=1024, repr=False)


class SetupRequest(_Request):
    members: list[NewMemberRequest] = Field(min_length=2, max_length=2)


class MemberUpdate(_Request):
    name: str | None = Field(default=None, max_length=100)
    color: str | None = Field(default=None, max_length=16)


class PasswordChange(_Request):
    current_password: str = Field(min_length=1, max_length=1024, repr=False)
    new_password: str = Field(max_length=1024, repr=False)


class BackupExportRequest(_Request):
    password: str = Field(min_length=1, max_length=1024, repr=False)
    passphrase: str = Field(max_length=1024, repr=False)


class BackupRestoreRequest(_Request):
    password: str = Field(min_length=1, max_length=1024, repr=False)
    passphrase: str = Field(min_length=1, max_length=1024, repr=False)
    # Bounded by the size limit of the route, which answers 413.
    content_base64: str = Field(min_length=1, repr=False)


class BackupStatus(BaseModel):
    enabled: bool
    reason: Literal["no_passphrase", "passphrase_too_short", "demo", "folder_not_writable"] | None
    last_success_at: datetime | None
    last_error: str | None
    retention_days: int


class Health(BaseModel):
    status: Literal["ok"] = "ok"


class SetupStatus(BaseModel):
    required: bool
    demo: bool


class MemberOut(BaseModel):
    id: int
    name: str
    color: str


class Me(BaseModel):
    member: MemberOut
    csrf_token: str


class SessionOut(BaseModel):
    id: int
    device_label: str
    created_at: datetime
    last_seen_at: datetime
    expires_at: datetime
    current: bool
