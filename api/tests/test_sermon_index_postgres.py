"""Env-guarded integration test for hybrid retrieval on real Postgres.

Runs only when RUN_PG_TESTS=1 is exported and the Docker DB is up:
    RUN_PG_TESTS=1 .venv/bin/python -m pytest tests/test_sermon_index_postgres.py -v
Skipped everywhere else — the unit suite must stay offline and green.
"""
import os
import uuid

import pytest
import sqlalchemy as sa
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models.sermon import Sermon
from app.models.sermon_chunk import SermonChunk
from app.services import sermon_index

requires_pg = pytest.mark.skipif(
    os.environ.get("RUN_PG_TESTS") != "1",
    reason="set RUN_PG_TESTS=1 with the Docker Postgres running",
)


@pytest.fixture()
def pg_session():
    from app.config import get_settings

    engine = create_engine(get_settings().database_url)
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    session = TestingSession()
    sermon = Sermon(
        created_by_user_id=uuid.uuid4(),
        title="Postgres integration sermon",
        preacher="Integration Preacher",
        scripture_reference="Mark 4:35-41",
        source_type="transcript",
        transcript_status="ready",
        transcript="placeholder",
    )
    session.add(sermon)
    session.commit()
    yield session, sermon
    session.rollback()
    session.delete(sermon)
    session.commit()
    engine.dispose()


def _insert_chunk(pg_session, sermon, index, content):
    session, _ = pg_session
    # pgvector's registered literal format for a 1536-dim vector.
    vector = "[" + ",".join("0.01" for _ in range(1536)) + "]"
    session.execute(
        sa.text(
            "INSERT INTO sermon_chunks (sermon_id, chunk_index, content, "
            "char_start, char_end, embedding_model, embedding) VALUES "
            "(:sid, :idx, :content, 0, :char_end, 'mock-embeddings', "
            "CAST(:embedding AS vector))"
        ),
        {
            "sid": str(sermon.id),
            "idx": index,
            "content": content,
            "char_end": len(content),
            "embedding": vector,
        },
    )
    session.commit()


@requires_pg
def test_keyword_leg_uses_postgres_full_text(pg_session):
    session, sermon = pg_session
    _insert_chunk(
        pg_session, sermon, 0,
        "Peace be still. The disciples were afraid in the storm on the sea.",
    )
    _insert_chunk(
        pg_session, sermon, 1,
        "Totally unrelated content about tax collectors and coins.",
    )
    rows = sermon_index._keyword_leg(session, "storm disciples afraid", 25)
    assert (sermon.id, 0) in [(r[0], r[1]) for r in rows]
    assert (sermon.id, 1) not in [(r[0], r[1]) for r in rows]


@requires_pg
def test_vector_leg_runs_pgvector_query(pg_session):
    session, sermon = pg_session
    _insert_chunk(pg_session, sermon, 0, "a chunk of the transcript")
    rows = sermon_index._vector_leg(session, [0.01] * 1536, 25)
    assert (sermon.id, 0) in [(r[0], r[1]) for r in rows]


@requires_pg
def test_rrf_merge_dedupes_and_ranks():
    key_a = (uuid.uuid4(), 0)
    key_b = (uuid.uuid4(), 1)
    merged = sermon_index._rrf_merge(
        [[key_a, key_b], [key_b, key_a]], limit=8
    )
    # Both keys appear in both legs; a appears first in leg 1, b first in
    # leg 2, so their fused scores are equal — both must be present, once.
    keys = [(k[0], k[1]) for k in merged]
    assert keys[0] in {key_a, key_b} and keys[1] in {key_a, key_b}
    assert len(keys) == 2
    assert merged[0][2] >= merged[1][2]
