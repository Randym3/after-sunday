import re
import uuid
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.aliases import to_camel

Audience = Literal["church_group", "email_list"]
SendStatus = Literal[
    "scheduled", "sending", "sent", "partly_failed", "failed", "canceled"
]

_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def is_valid_email(value: str) -> bool:
    return len(value) <= 320 and bool(_EMAIL_PATTERN.fullmatch(value))


def parse_email_list(value: str | list[str] | None) -> list[str]:
    if value is None:
        return []

    parts = value if isinstance(value, list) else [value]
    addresses: list[str] = []
    for part in parts:
        addresses.extend(token for token in re.split(r"[\s,]+", part.strip()) if token)

    normalized: list[str] = []
    seen: set[str] = set()
    for address in addresses:
        address = address.lower()
        if not is_valid_email(address):
            raise ValueError(f"Invalid email address: {address}")
        if address not in seen:
            seen.add(address)
            normalized.append(address)
    return normalized


def normalize_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def validate_future_send_at(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    value = normalize_utc(value)
    if value <= datetime.now(timezone.utc):
        raise ValueError("The send time must be in the future.")
    return value


class SendCreate(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel, populate_by_name=True, extra="forbid"
    )

    sermon_id: uuid.UUID
    audience: Audience
    emails: str | list[str] | None = None
    send_at: datetime | None = None

    @field_validator("send_at", mode="after")
    @classmethod
    def send_at_must_be_future(cls, value: datetime | None) -> datetime | None:
        return validate_future_send_at(value)

    @field_validator("emails", mode="before")
    @classmethod
    def emails_must_be_parseable(cls, value: str | list[str] | None):
        if value is None:
            return value
        parse_email_list(value)
        return value

    @model_validator(mode="after")
    def validate_audience_emails(self):
        if self.audience == "email_list" and not parse_email_list(self.emails):
            raise ValueError("Enter at least one valid email address.")
        return self


class SendRead(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    id: uuid.UUID
    created_by_user_id: uuid.UUID
    sermon_id: uuid.UUID
    sermon_title: str
    audience: Audience
    recipients: list[str]
    recipient_count: int
    subject: str
    body: str
    send_at: datetime
    status: SendStatus
    sent_at: datetime | None
    error: str | None
    failed_recipients: list[str]
    created_at: datetime
    updated_at: datetime
