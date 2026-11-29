"""Tests for the SermonChunk model and its registration in test metadata."""
import uuid

import pytest
import sqlalchemy as sa

from app.models.sermon_chunk import SermonChunk


def test_sermon_chunk_registered_in_metadata(db_session):
    """Model registration must make the table creatable on SQLite (tests)."""
    assert SermonChunk.__tablename__ == "sermon_chunks"
    engine = db_session.get_bind()
    inspector = sa.inspect(engine)
    assert inspector.has_table("sermon_chunks")


def test_sermon_chunk_crud_on_sqlite(db_session):
    """CRUD works on SQLite; the embedding column is stored as text there."""
    sermon_id = uuid.uuid4()
    vector = [0.1] * 1536

    chunk = SermonChunk(
        sermon_id=sermon_id,
        chunk_index=0,
        content="Hello world",
        char_start=0,
        char_end=11,
        embedding_model="mock",
        embedding=vector,
    )
    db_session.add(chunk)
    db_session.commit()

    loaded = db_session.get(SermonChunk, (sermon_id, 0))
    assert loaded is not None
    assert loaded.content == "Hello world"
    assert loaded.embedding_model == "mock"
    # Round-trip through the SQLite variant (JSON-encoded string).
    assert list(loaded.embedding) == vector


def test_sermon_chunk_composite_pk_rejects_duplicate(db_session):
    sermon_id = uuid.uuid4()
    db_session.add(
        SermonChunk(
            sermon_id=sermon_id,
            chunk_index=0,
            content="first",
            char_start=0,
            char_end=5,
            embedding_model="mock",
            embedding=[0.0] * 1536,
        )
    )
    db_session.commit()
    db_session.add(
        SermonChunk(
            sermon_id=sermon_id,
            chunk_index=0,
            content="duplicate pk",
            char_start=0,
            char_end=12,
            embedding_model="mock",
            embedding=[0.0] * 1536,
        )
    )
    with pytest.raises(sa.exc.IntegrityError):
        db_session.commit()
    db_session.rollback()
