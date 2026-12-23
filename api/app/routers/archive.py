import json
import uuid

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth import get_current_user_uuid
from app.config import get_settings
from app.db import get_db
from app.models.sermon import Sermon
from app.schemas.archive import ArchiveAskRequest, ArchiveStatusRead
from app.services.archive_qa import retrieve_hits, stream_answer

router = APIRouter(prefix="/archive", tags=["archive"])


@router.get("/status", response_model=ArchiveStatusRead)
def status(
    db: Session = Depends(get_db),
    _user: uuid.UUID = Depends(get_current_user_uuid),
):
    """How many sermons with a ready transcript are searchable right now."""
    # Same set the backfill script indexes.
    indexable = select(func.count(Sermon.id)).where(
        Sermon.transcript_status == "ready", Sermon.transcript.is_not(None)
    )
    indexed = indexable.where(
        Sermon.transcript_embedded_at.is_not(None),
        Sermon.transcript_embedded_model == get_settings().embedding_model,
    )
    return ArchiveStatusRead(indexed=db.scalar(indexed), total=db.scalar(indexable))


@router.post("/ask")
async def ask(
    payload: ArchiveAskRequest,
    db: Session = Depends(get_db),
    _user: uuid.UUID = Depends(get_current_user_uuid),
):
    """Stream an answer draft from the sermon archive as newline-delimited JSON.

    Events: sources, delta (many), then done or error. 503 when no LLM key is
    configured; 502 if retrieval itself fails before streaming starts.
    """
    if not get_settings().llm_api_key:
        raise HTTPException(
            status_code=503,
            detail="LLM_API_KEY is not configured, so Ask the Archive is unavailable.",
        )

    history = [{"role": turn.role, "content": turn.content} for turn in payload.history]
    try:
        hits = await retrieve_hits(db, question=payload.question, history=history)
    except Exception as exc:
        print(f"[archive] retrieval failed: {type(exc).__name__}: {str(exc)[:300]}")
        raise HTTPException(status_code=502, detail="Archive search failed.") from exc

    async def ndjson():
        async for event in stream_answer(
            question=payload.question, hits=hits, history=history
        ):
            yield json.dumps(event) + "\n"

    return StreamingResponse(
        ndjson(),
        media_type="application/x-ndjson",
        # Stop proxies (nginx and friends) from buffering the stream into one chunk.
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
