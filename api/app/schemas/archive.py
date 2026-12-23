from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.aliases import to_camel


class ArchiveHistoryTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)

    @field_validator("content")
    @classmethod
    def reject_blank_content(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("History content must not be blank.")
        return value


class ArchiveAskRequest(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    question: str = Field(min_length=1, max_length=1000)
    history: list[ArchiveHistoryTurn] = Field(default_factory=list, max_length=10)

    @field_validator("question")
    @classmethod
    def reject_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Question must not be blank.")
        return value


class ArchiveStatusRead(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    indexed: int
    total: int
