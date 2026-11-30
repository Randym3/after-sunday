"""Embed ready sermon transcripts into the archive index ("Ask the archive").

Sweeps every sermon with a non-empty ready transcript, re-embedding only
the ones whose chunks are stale (never embedded, transcript changed since
the last run, or the embedding model changed). Safe to re-run at any time:
it converges to a fully embedded archive and does nothing once there.

Usage:
    python -m scripts.embed_sermon_archive              # embed stale sermons
    python -m scripts.embed_sermon_archive --dry-run    # list, write nothing
    python -m scripts.embed_sermon_archive --limit 20   # first 20 only
    python -m scripts.embed_sermon_archive --force      # re-embed everything
    python -m scripts.embed_sermon_archive --sermon-id <uuid>
    python -m scripts.embed_sermon_archive --pause 20   # free-tier pacing

Set EMBEDDING_API_KEY in api/.env for real embeddings
(text-embedding-3-small, ~$0.02 per 1M tokens). Without a key the mock
provider runs (dev only) — the sweep works, but the vectors are not
semantically meaningful.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
import time
import uuid

from sqlalchemy import select

from app.db import SessionLocal
from app.models.sermon import Sermon
from app.services.sermon_index import index_sermon, is_index_stale


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Embed ready sermon transcripts into the archive index."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="list what would be embedded without writing anything",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="process at most N sermons (newest first)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="re-embed even when the index is fresh (e.g. after debugging)",
    )
    parser.add_argument(
        "--sermon-id",
        type=uuid.UUID,
        default=None,
        help="embed a single sermon",
    )
    parser.add_argument(
        "--pause",
        type=float,
        default=0.25,
        help="seconds to wait between sermons (raise it for free-tier rate limits, e.g. 20)",
    )
    parser.add_argument("--retries", type=int, default=0, help="retries per failed sermon")
    parser.add_argument("--retry-wait", type=float, default=65.0, help="seconds to wait before a retry")
    return parser.parse_args()


def main() -> int:
    args = _parse_args()

    db = SessionLocal()
    try:
        if args.sermon_id is not None:
            sermon = db.get(Sermon, args.sermon_id)
            if sermon is None:
                print(f"No sermon with id {args.sermon_id}")
                return 1
            sermons = [sermon]
        else:
            sermons = list(
                db.scalars(
                    select(Sermon)
                    .where(Sermon.transcript_status == "ready")
                    .where(Sermon.transcript.is_not(None))
                    .order_by(Sermon.created_at.desc())
                )
            )

        stale = [
            s
            for s in sermons
            if (s.transcript or "").strip()
            and (args.force or is_index_stale(s, _current_model_name()))
        ]
        print(
            f"{len(sermons)} ready sermon(s); "
            f"{len(stale)} stale (model: {_current_model_name()})"
        )
        if args.dry_run:
            for sermon in stale[: args.limit or len(stale)]:
                date = sermon.preached_at or sermon.created_at.date()
                print(f"  would embed: {date} — {sermon.title}")
            print("dry run — nothing written")
            return 0
        if not stale:
            print("Nothing to do — archive index is fresh.")
            return 0

        to_process = stale[: args.limit] if args.limit else stale
        indexed = failed = 0
        for i, sermon in enumerate(to_process, start=1):
            date = sermon.preached_at or sermon.created_at.date()
            try:
                status = asyncio.run(index_sermon(db, sermon, force=args.force))
                for _ in range(args.retries):
                    if status != "failed":
                        break
                    # Usually a per-minute rate limit: wait it out, then retry.
                    print(f"    waiting {args.retry_wait:.0f}s before retrying…")
                    time.sleep(args.retry_wait)
                    status = asyncio.run(index_sermon(db, sermon, force=args.force))
            except Exception as exc:
                print(f"[{i}/{len(to_process)}] failed: {date} — {sermon.title}: {exc}")
                failed += 1
                continue
            if status == "indexed":
                indexed += 1
                print(f"[{i}/{len(to_process)}] indexed: {date} — {sermon.title}")
            else:
                print(f"[{i}/{len(to_process)}] {status}: {date} — {sermon.title}")
            time.sleep(args.pause)  # stay under provider rate limits

        print(
            f"\nDone: {indexed} indexed, {failed} failed, "
            f"{len(to_process) - indexed - failed} skipped."
        )
        return 0 if failed == 0 else 1
    finally:
        db.close()


def _current_model_name() -> str:
    from app.services.embeddings import build_embedding_provider

    return build_embedding_provider().model_name


if __name__ == "__main__":
    sys.exit(main())
