import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    computed_field,
    field_validator,
    model_validator,
)

from app.config import get_settings
from app.schemas.aliases import to_camel
from app.services.sermon_index import is_index_stale
from app.services.sermon_topics import TOPICS

SermonSourceType = Literal["upload", "youtube", "transcript"]
TranscriptionStatus = Literal[
    "not_started", "awaiting_upload", "queued", "processing", "ready", "failed"
]
AiDraftStatus = Literal["not_started", "generating", "draft_ready", "approved"]
EmailStatus = Literal["not_started", "draft", "ready", "sent"]
ContentType = Literal["sermon", "discussion", "other"]


class SermonCreate(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    title: str = Field(min_length=1, max_length=300)
    preacher: str | None = Field(default=None, max_length=200)
    scripture_reference: str | None = Field(default=None, max_length=200)
    preached_at: date | None = None
    source_type: SermonSourceType
    youtube_url: str | None = None
    transcript: str | None = None

    @field_validator("preached_at", mode="before")
    @classmethod
    def empty_date_to_none(cls, value):
        # The create form sends "" for an empty date field.
        return value if value not in ("", None) else None


class SermonUpdate(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    title: str | None = Field(default=None, min_length=1, max_length=300)
    preacher: str | None = Field(default=None, max_length=200)
    scripture_reference: str | None = Field(default=None, max_length=200)
    preached_at: date | None = None
    source_type: SermonSourceType | None = None
    source_url: str | None = None
    media_file_name: str | None = None
    media_storage_key: str | None = None
    media_size_bytes: int | None = None
    media_content_type: str | None = None
    transcript: str | None = None
    transcript_status: TranscriptionStatus | None = None
    follow_up_subject: str | None = Field(default=None, max_length=300)
    follow_up_body: str | None = None
    ai_draft_status: AiDraftStatus | None = None
    email_status: EmailStatus | None = None
    content_type: ContentType | None = None
    topics: list[str] | None = Field(default=None, max_length=8)

    @field_validator("preached_at", mode="before")
    @classmethod
    def empty_date_to_none(cls, value):
        # The edit form sends "" for an empty date field.
        return value if value not in ("", None) else None

    @field_validator("topics")
    @classmethod
    def known_topics_only(cls, value):
        if value is None:
            return value
        unknown = [t for t in value if t not in TOPICS]
        if unknown:
            raise ValueError(f"Unknown topic(s): {', '.join(unknown)}")
        return list(dict.fromkeys(value))


class BulkDeleteRequest(BaseModel):
    ids: list[uuid.UUID]


class TestEmailRequest(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    email: str | None = Field(default=None, max_length=320)
    member_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def validate_recipient(self):
        if bool(self.email) == bool(self.member_id):
            raise ValueError("Choose a member or enter an email address.")
        if self.email:
            value = self.email.strip()
            if "@" not in value or value.startswith("@") or value.endswith("@"):
                raise ValueError("Enter a valid email address.")
            self.email = value.lower()
        return self


class TranscriptUpdate(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    transcript: str


class SermonRead(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,
        populate_by_name=True,
    )

    id: uuid.UUID
    title: str
    preacher: str | None
    scripture_reference: str | None
    preached_at: date | None
    source_type: str
    source_url: str | None
    media_file_name: str | None
    media_storage_key: str | None
    media_size_bytes: int | None
    media_content_type: str | None
    youtube_video_id: str | None
    youtube_thumbnail_url: str | None
    youtube_fetched_at: datetime | None
    transcript: str | None
    transcript_status: str
    transcript_error: str | None
    transcript_embedded_at: datetime | None
    transcript_embedded_model: str | None
    content_type: str | None
    topics: list[str] | None
    content_analyzed_at: datetime | None
    follow_up_subject: str | None
    follow_up_body: str | None
    ai_draft_status: str
    ai_provider: str | None
    ai_model: str | None
    email_status: str
    created_at: datetime
    updated_at: datetime
    # Only filled by GET /sermons/{id}; counting chunks per row would slow the list.
    archive_passages: int | None = None

    @computed_field
    @property
    def archive_indexed(self) -> bool:
        """Searchable in Ask the archive with the current embedding model."""
        return not is_index_stale(self, get_settings().embedding_model)
