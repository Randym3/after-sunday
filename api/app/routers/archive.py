import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth import get_current_user_uuid
from app.config import get_settings
from app.db import get_db
from app.models.sermon import Sermon
from app.schemas.archive import (
    ArchiveAskRequest,
    ArchiveAskResponse,
    ArchiveStatusRead,
)
from app.services.archive_qa import ask_archive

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


@router.post("/ask", response_model=ArchiveAskResponse)
async def ask(
    payload: ArchiveAskRequest,
    db: Session = Depends(get_db),
    _user: uuid.UUID = Depends(get_current_user_uuid),
):
    """Answer a staff question from the sermon archive (draft for review).

    503 when no LLM key is configured, 502 on provider/parsing failures.
    """
    if not get_settings().llm_api_key:
        raise HTTPException(
            status_code=503,
            detail="LLM_API_KEY is not configured — the archive Q&A is unavailable.",
        )

    try:
        result = await ask_archive(
            db,
            question=payload.question,
            history=[
                {"role": turn.role, "content": turn.content}
                for turn in payload.history
            ],
        )
    except Exception as exc:
        print(f"[archive] /archive/ask failed: {type(exc).__name__}: {str(exc)[:300]}")
        raise HTTPException(
            status_code=502, detail=f"Archive answer failed: {exc}"
        ) from exc

    return result
