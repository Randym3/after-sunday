"""Fire-and-forget archive indexing hooks.

Shared by the transcription worker, the transcript-save endpoints, and
sermon creation. Indexing must never break the caller: a failure here only
means the backfill sweep retries later (the dirty stamp is cleared before
the attempt, so convergence is guaranteed).
"""

import asyncio

from sqlalchemy.orm import Session

from app.models.sermon import Sermon
from app.services.embeddings import build_embedding_provider


async def index_sermon(db: Session, sermon: Sermon):
    from app.services.sermon_index import index_sermon as _index

    await _index(db, sermon, provider=build_embedding_provider())


def index_sermon_inline(db: Session, sermon: Sermon) -> None:
    """Best-effort inline indexing from sync endpoints.

    Call AFTER the caller's own commit. Clears the dirty stamp first so a
    failed attempt leaves the sermon visibly stale for the sweep. Uses
    asyncio.run for the async embedding call — the endpoints that use this
    are sync ``def`` handlers running in a worker thread, so no event loop
    is already running.
    """
    sermon.transcript_embedded_at = None
    sermon.transcript_embedded_model = None
    db.commit()
    try:
        asyncio.run(index_sermon(db, sermon))
    except Exception as exc:
        print(f"[archive] Inline indexing failed for {sermon.id}: sweep will retry ({type(exc).__name__})")
