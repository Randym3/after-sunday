"""Dispatch and scheduling services for approved sermon follow-up sends."""

from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models.follow_up_send import FollowUpSend
from app.models.sermon import Sermon
from app.services.branding import get_logo_data_uri, get_organization_name
from app.services.email import resolve_email_config, send_follow_up_email

SNAPSHOT_CHANGED_ERROR = "Draft changed after scheduling; review and send again"


def _claim_send(db: Session, send_id: uuid.UUID) -> FollowUpSend | None:
    result = db.execute(
        update(FollowUpSend)
        .where(FollowUpSend.id == send_id, FollowUpSend.status == "scheduled")
        .values(status="sending")
    )
    if result.rowcount != 1:
        db.rollback()
        return None
    db.commit()
    return db.get(FollowUpSend, send_id)


def _fail_send(
    db: Session,
    send: FollowUpSend,
    error: str,
    failed_recipients: list[str] | None = None,
) -> FollowUpSend:
    send.status = "failed"
    send.error = error
    send.failed_recipients = failed_recipients or []
    send.sent_at = None
    db.commit()
    db.refresh(send)
    return send


def dispatch_send(db: Session, send_id: uuid.UUID) -> FollowUpSend | None:
    """Claim and deliver one send. A claimed send is never sent twice."""
    send = _claim_send(db, send_id)
    if send is None:
        return None

    sermon = db.get(Sermon, send.sermon_id)
    if (
        sermon is None
        or sermon.ai_draft_status != "approved"
        or sermon.follow_up_subject != send.subject
        or sermon.follow_up_body != send.body
    ):
        return _fail_send(db, send, SNAPSHOT_CHANGED_ERROR)

    api_key, from_email, _source = resolve_email_config(db)
    organization_name = get_organization_name(db)
    logo_data_uri = get_logo_data_uri(db)
    failed_recipients: list[str] = []
    errors: list[str] = []

    for recipient in send.recipients:
        try:
            send_follow_up_email(
                to=recipient,
                subject=send.subject,
                body=send.body,
                api_key=api_key or "",
                from_email=from_email or "",
                organization_name=organization_name,
                logo_data_uri=logo_data_uri,
            )
        except Exception as exc:
            failed_recipients.append(recipient)
            errors.append(f"{recipient}: {exc}")

    sent_count = len(send.recipients) - len(failed_recipients)
    if sent_count == len(send.recipients):
        send.status = "sent"
    elif sent_count > 0:
        send.status = "partly_failed"
    else:
        send.status = "failed"
    send.failed_recipients = failed_recipients
    send.error = "; ".join(errors) if errors else None
    send.sent_at = datetime.now(timezone.utc) if sent_count > 0 else None
    db.commit()
    db.refresh(send)
    return send


def dispatch_due_sends(db: Session) -> int:
    due_ids = db.scalars(
        select(FollowUpSend.id)
        .where(
            FollowUpSend.status == "scheduled",
            FollowUpSend.send_at <= datetime.now(timezone.utc),
        )
        .order_by(FollowUpSend.send_at.asc())
    ).all()
    dispatched = 0
    for send_id in due_ids:
        if dispatch_send(db, send_id) is not None:
            dispatched += 1
    return dispatched


def _dispatch_due_in_new_session() -> int:
    with SessionLocal() as db:
        return dispatch_due_sends(db)


async def run_sends_scheduler(poll_interval: float = 30.0) -> None:
    """Dispatch due sends until the application shuts down."""
    while True:
        try:
            # Email delivery is blocking I/O: keep it off the event loop so API requests stay responsive.
            await asyncio.to_thread(_dispatch_due_in_new_session)
        except Exception as exc:
            # A temporary database/provider configuration issue must not kill
            # the scheduler; the next interval retries due rows.
            print(f"[sends] scheduler error: {exc}")
        await asyncio.sleep(poll_interval)
