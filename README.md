# After Sunday

After Sunday helps a church keep a sermon going through the week. Staff add a sermon, get a follow-up email drafted from it, and can ask questions across every past sermon.

**AI writes drafts. People approve them. Nothing sends on its own.**

![After Sunday landing page](docs/landing.png)

## What it does

- **Add a sermon.** Paste a YouTube link to import the captions, or paste a transcript.
- **Ask the Archive.** Ask something like "When did we talk about forgiveness?" The sources show up first, then the answer streams in with numbered citations.
- **Draft a follow-up.** The model writes a subject and body. Staff edit, preview, and approve.
- **Send it.** Send now or schedule it for members and groups.

## How Ask the Archive works

```mermaid
flowchart LR
  Q[Question] --> K[Keyword search<br/>Postgres full-text]
  Q --> V[Meaning search<br/>pgvector]
  K --> M[Merge both rankings]
  V --> M
  M --> S[Show sources]
  S --> A[Stream the answer<br/>with citations]
```

## Design decisions

| Decision | Why |
|---|---|
| Two kinds of search, merged with reciprocal rank fusion | Keyword search finds exact names and verses. Vector search finds the same idea in different words. |
| Sources are sent before the answer | Staff can start reading the real sermon while the model is still writing. |
| No search results means no model call | The model never gets a chance to make up a sermon. |
| Follow-up questions reuse the last question in the search | It skips an extra model call, so search starts sooner. |
| Editing an approved draft clears its approval | A last-minute change always gets a second look. |
| Approval and text are checked again at send time | If the draft changed after it was scheduled, the send fails instead of going out wrong. |
| Each send is claimed once in the database | The same send is never delivered twice. |

## Stack

- **Web:** Next.js, React, TypeScript, Tailwind CSS, Supabase Auth
- **API:** Python, FastAPI, SQLAlchemy, Alembic
- **Data:** PostgreSQL with pgvector
- **AI:** any OpenAI-compatible model for chat and embeddings
- **Email:** Resend

## Run it

You need Docker, Python 3.12, Node 22, and a free Supabase project for sign-in. Without AI keys, the app uses built-in mock answers.

**1. API**

```bash
cd api
docker compose up -d
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # add your Supabase URL and publishable key
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

**2. Web** (in a second terminal, from the repo root)

```bash
cp .env.example web/.env.local   # add the same Supabase values
cd web
npm install
npm run dev
```

Open http://localhost:3000.

## Test

```bash
cd api && python -m pytest -q
```

There are over 200 backend tests. They cover the approval rules, search, sending, and imports, and they need no API keys.

## Where things are

| Folder | What is in it |
|---|---|
| `web/` | The site and the staff app |
| `api/app/routers` | API endpoints |
| `api/app/services` | Search, answers, drafts, email, imports |
| `api/tests` | Backend tests |
