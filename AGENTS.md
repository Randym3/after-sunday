# After Sunday

After Sunday helps a church keep a Sunday sermon going through the week. Staff add a sermon, After Sunday gets the transcript, drafts a follow-up, staff edit and approve it, and the church sends it. Staff can also ask questions across every past sermon (Ask the Archive).

## Product rules

1. AI writes drafts. Church staff approve them. Nothing AI-written is ever sent without a person approving it.
2. Editing an approved draft clears its approval.
3. A sermon starts from a YouTube link or a pasted transcript. Recording uploads exist in the API but are switched off (`RECORDING_UPLOADS_ENABLED` in `api/app/routers/sermons.py`).
4. `/app/*` is for church staff. Members don't need accounts.

## Stack

- `web/`: Next.js App Router, React, TypeScript, Tailwind v4, Supabase Auth.
- `api/`: FastAPI, SQLAlchemy, Postgres with pgvector, Alembic, Resend for email, an OpenAI-compatible LLM. Tests run on in-memory SQLite.

## Code rules

- Read the code before adding an abstraction. Prefer deleting to adding.
- Keep `page.tsx` files thin. Put behavior in focused components and hooks.
- Strict TypeScript, no `any`.
- Every modal uses `web/src/components/ui/Modal.tsx` so dialogs fade in and out.
- Never put Supabase service keys or other secrets in browser code.
- Handle loading, empty, error and success states for anything real.
- Use toasts for feedback, not `alert()`.

## Checks

```bash
cd web && npm run lint && npx tsc --noEmit && npm run build
cd api && python -m pytest -q
```

Don't claim a check passed unless you ran it.

## Commit messages

One short, plain summary line in lowercase, like `fix drag-drop file validation`. No emojis and no AI signatures or generated-by footers.
