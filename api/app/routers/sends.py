import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_current_user_uuid
from app.db import get_db
from app.models.follow_up_send import FollowUpSend
from app.models.sermon import Sermon
from app.schemas.send import SendCreate, SendRead, parse_email_list
from app.routers.settings import DEFAULT_CHURCH_GROUP_EMAIL
from app.services.settings_store import DB_CHURCH_GROUP_EMAIL, get_setting
from app.services.sends import dispatch_send

router = APIRouter(prefix="/sends", tags=["sends"])


def _to_read(send: FollowUpSend, sermon_title: str) -> SendRead:
    recipients = list(send.recipients or [])
    return SendRead(
        id=send.id,
        created_by_user_id=send.created_by_user_id,
        sermon_id=send.sermon_id,
        sermon_title=sermon_title,
        audience=send.audience,
        recipients=recipients,
        recipient_count=len(recipients),
        subject=send.subject,
        body=send.body,
        send_at=send.send_at,
        status=send.status,
        sent_at=send.sent_at,
        error=send.error,
        failed_recipients=list(send.failed_recipients or []),
        created_at=send.created_at,
        updated_at=send.updated_at,
    )


def _get_send_or_404(db: Session, send_id: uuid.UUID) -> FollowUpSend:
    send = db.get(FollowUpSend, send_id)
    if send is None:
        raise HTTPException(status_code=404, detail="Send not found")
    return send


def _get_sermon_or_404(db: Session, sermon_id: uuid.UUID) -> Sermon:
    sermon = db.get(Sermon, sermon_id)
    if sermon is None:
        raise HTTPException(status_code=404, detail="Sermon not found")
    return sermon


@router.post("", response_model=SendRead, status_code=201)
def create_send(
    payload: SendCreate,
    db: Session = Depends(get_db),
    user_id: uuid.UUID = Depends(get_current_user_uuid),
):
    sermon = _get_sermon_or_404(db, payload.sermon_id)
    if sermon.ai_draft_status != "approved":
        raise HTTPException(
            status_code=409,
            detail="Approve the follow-up draft before creating a send",
        )

    subject = sermon.follow_up_subject or ""
    body = sermon.follow_up_body or ""
    if not subject.strip() or not body.strip():
        raise HTTPException(
            status_code=409,
            detail="An approved follow-up draft must include a subject and body",
        )

    if payload.audience == "church_group":
        recipients = [
            get_setting(db, DB_CHURCH_GROUP_EMAIL) or DEFAULT_CHURCH_GROUP_EMAIL
        ]
    else:
        recipients = parse_email_list(payload.emails)

    send = FollowUpSend(
        created_by_user_id=user_id,
        sermon_id=sermon.id,
        audience=payload.audience,
        recipients=recipients,
        subject=subject,
        body=body,
        send_at=payload.send_at or datetime.now(timezone.utc),
        status="scheduled",
        failed_recipients=[],
    )
    db.add(send)
    db.commit()
    db.refresh(send)

    if payload.send_at is None:
        dispatch_send(db, send.id)
        db.refresh(send)

    return _to_read(send, sermon.title)


@router.get("", response_model=list[SendRead])
def list_sends(
    db: Session = Depends(get_db),
    _user: uuid.UUID = Depends(get_current_user_uuid),
):
    rows = db.execute(
        select(FollowUpSend, Sermon.title)
        .join(Sermon, Sermon.id == FollowUpSend.sermon_id)
        .order_by(FollowUpSend.created_at.desc())
    ).all()
    return [_to_read(send, title) for send, title in rows]


@router.get("/{send_id}", response_model=SendRead)
def get_send(
    send_id: uuid.UUID,
    db: Session = Depends(get_db),
    _user: uuid.UUID = Depends(get_current_user_uuid),
):
    send = _get_send_or_404(db, send_id)
    sermon = _get_sermon_or_404(db, send.sermon_id)
    return _to_read(send, sermon.title)


@router.post("/{send_id}/cancel", response_model=SendRead)
def cancel_send(
    send_id: uuid.UUID,
    db: Session = Depends(get_db),
    _user: uuid.UUID = Depends(get_current_user_uuid),
):
    send = _get_send_or_404(db, send_id)
    if send.status != "scheduled":
        raise HTTPException(status_code=409, detail="Only scheduled sends can be canceled")
    send.status = "canceled"
    db.commit()
    db.refresh(send)
    sermon = _get_sermon_or_404(db, send.sermon_id)
    return _to_read(send, sermon.title)
