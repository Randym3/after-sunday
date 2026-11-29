import json
import uuid
from datetime import datetime

import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

# Must match the embedding model's vector size (text-embedding-3-small).
EMBEDDING_DIMENSIONS = 1536


class _EmbeddingJson(sa.TypeDecorator):
    """SQLite storage for the embedding column: a JSON-encoded string.

    Unit tests run on in-memory SQLite, where pgvector's Vector type has no
    native representation. This variant serializes the float list to JSON
    text and back. All real vector math happens in Postgres only.
    """

    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        return json.dumps(value)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return json.loads(value)


class SermonChunk(Base):
    """One paragraph-group chunk of a sermon transcript, with its embedding.

    Composite primary key (sermon_id, chunk_index); deleting a sermon
    cascades to its chunks.
    """

    __tablename__ = "sermon_chunks"

    sermon_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("sermons.id", ondelete="CASCADE"), nullable=False
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    char_start: Mapped[int] = mapped_column(Integer, nullable=False)
    char_end: Mapped[int] = mapped_column(Integer, nullable=False)
    embedding_model: Mapped[str] = mapped_column(String(200), nullable=False)
    embedding: Mapped[list[float]] = mapped_column(
        Vector(EMBEDDING_DIMENSIONS).with_variant(_EmbeddingJson(), "sqlite"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        sa.PrimaryKeyConstraint("sermon_id", "chunk_index"),
        Index("ix_sermon_chunks_sermon_id", "sermon_id"),
    )
