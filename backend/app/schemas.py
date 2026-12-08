from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SessionCreate(BaseModel):
    title: str = "New research"

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        cleaned = value.strip()[:200]
        return cleaned or "New research"


class SessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    created_at: datetime
    updated_at: datetime


class RunIn(BaseModel):
    content: str = Field(min_length=1, max_length=8000)

    @field_validator("content")
    @classmethod
    def not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("content is empty")
        return cleaned


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    role: str
    content: str
    agent: str | None = None
    model: str | None = None
    trace: dict[str, Any] | None = None
    created_at: datetime


class DocumentIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1, max_length=50000)
    source: str = Field(default="upload", max_length=200)

    @field_validator("title", "content", "source")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("title", "content")
    @classmethod
    def required_text(cls, value: str) -> str:
        if not value:
            raise ValueError("must not be empty")
        return value


class DocumentOut(BaseModel):
    id: UUID
    title: str
    source: str
    preview: str
    chunk_count: int
    created_at: datetime


class SearchIn(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    k: int = Field(default=5, ge=1, le=10)

    @field_validator("query")
    @classmethod
    def strip_query(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("query is empty")
        return cleaned


class SearchHit(BaseModel):
    document_id: str
    title: str
    source: str
    chunk_index: int
    excerpt: str
    score: float


class SearchOut(BaseModel):
    hits: list[SearchHit]
