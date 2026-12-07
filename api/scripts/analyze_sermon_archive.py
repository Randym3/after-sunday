"""Classify (sermon / discussion / other) and topic-tag ready transcripts.

Processes sermons with a ready transcript that have never been analyzed (or
whose transcript changed since). Safe to re-run: it does nothing once every
sermon is tagged.

Usage:
    python -m scripts.analyze_sermon_archive                         # tag untagged
    python -m scripts.analyze_sermon_archive --limit 10 --dry-run    # preview, save nothing
    python -m scripts.analyze_sermon_archive --dry-run --limit 10 --model gpt-4o-mini
    python -m scripts.analyze_sermon_archive --force                 # re-tag everything
    python -m scripts.analyze_sermon_archive --pause 60              # Groq free tier pacing

Uses ANALYSIS_* from api/.env, falling back to the chat LLM (LLM_*).
--force overwrites staff corrections; use it deliberately.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
import time

from sqlalchemy import select

from app.db import SessionLocal
from app.models.sermon import Sermon
from app.services.sermon_analysis import (
    analyze_sermon,
    build_analysis_provider,
    suggest_analysis,
)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="print suggestions, save nothing")
    parser.add_argument("--limit", type=int, default=None, help="process at most N sermons (newest first)")
    parser.add_argument("--force", action="store_true", help="re-tag sermons that are already tagged")
    parser.add_argument("--model", default=None, help="override the model name for this run")
    parser.add_argument("--pause", type=float, default=0.5, help="seconds between sermons")
    parser.add_argument("--retries", type=int, default=0, help="retries per failed sermon")
    parser.add_argument("--retry-wait", type=float, default=65.0, help="seconds before a retry")
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    provider = build_analysis_provider(args.model)
    db = SessionLocal()
    try:
        query = (
            select(Sermon)
            .where(Sermon.transcript_status == "ready", Sermon.transcript.is_not(None))
            .order_by(Sermon.created_at.desc())
        )
        if not args.force:
            query = query.where(Sermon.content_analyzed_at.is_(None))
        sermons = [s for s in db.scalars(query) if (s.transcript or "").strip()]
        todo = sermons[: args.limit] if args.limit else sermons
        print(f"{len(sermons)} sermon(s) to tag; processing {len(todo)} with {provider.model_name}"
              + (" (dry run)" if args.dry_run else ""))

        done = failed = 0
        for i, sermon in enumerate(todo, start=1):
            label = f"[{i}/{len(todo)}] {sermon.title[:70]}"
            for attempt in range(args.retries + 1):
                try:
                    if args.dry_run:
                        content_type, topics = asyncio.run(suggest_analysis(sermon, provider))
                    else:
                        asyncio.run(analyze_sermon(db, sermon, provider))
                        content_type, topics = sermon.content_type, sermon.topics or []
                    print(f"{label}\n    {content_type}: {', '.join(topics)}")
                    done += 1
                    break
                except Exception as exc:
                    db.rollback()
                    print(f"{label}\n    failed: {type(exc).__name__}: {str(exc)[:160]}")
                    if attempt < args.retries:
                        print(f"    waiting {args.retry_wait:.0f}s before retrying…")
                        time.sleep(args.retry_wait)
                    else:
                        failed += 1
            time.sleep(args.pause)

        print(f"\nDone: {done} tagged, {failed} failed.")
        return 0 if failed == 0 else 1
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
