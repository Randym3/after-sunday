# After Sunday — Agentic Development Workflow

## Main Rule

Do not ask an agent to “finish the app.”

Give it one bounded milestone at a time.

## Recommended Loop

### 1. Orient

Read:

```txt
AGENTS.md
docs/agent/00_START_HERE.md
docs/agent/02_CURRENT_STATE.md
docs/agent/07_NEXT_TASK.md
```

Then inspect relevant code.

### 2. Plan

The agent should state:

- what it found
- files expected to change
- assumptions
- whether any dependency is necessary

### 3. Implement

One coherent task only.

### 4. Verify

Run relevant commands, usually:

```bash
cd web
npm run lint
npm run build
```

Backend later should run its real test command.

### 5. Report

Require:

- files changed
- behavior changed
- checks run
- unresolved issues
- what remains mocked
- recommended next task

## Good First Agent Prompt

```txt
Read AGENTS.md and all files under docs/agent/, especially 07_NEXT_TASK.md.

Inspect the existing implementation before changing anything.

Implement only the task in 07_NEXT_TASK.md. Preserve the existing visual design, multi-source sermon flow, and human-approval rule.

Before editing, give me a short plan and list the files you expect to touch.

After implementation:
1. run relevant lint/build/tests,
2. fix issues caused by your changes,
3. summarize the changes,
4. clearly state what remains mocked,
5. suggest the next smallest milestone.

Do not add billing, recipient management, YouTube OAuth, real transcription, or unrelated infrastructure unless explicitly required.
```

## When to Let the Agent Continue

Usually safe:

- bounded refactor
- tests for what it just built
- fixing lint/type errors from its own change
- updating closely related docs

Review before:

- database schema changes
- auth/authorization changes
- external providers
- large dependencies
- deletion/data migration
- billing
- production deployment
- secrets/environment changes
- major architecture changes

## Commit Strategy

Prefer meaningful commits:

```txt
feat(sermons): persist manual transcript sermons
feat(media): add direct sermon upload flow
feat(transcription): process uploaded sermons asynchronously
feat(follow-up): generate and approve sermon follow-ups
```

Avoid:

```txt
updates
fix stuff
agent changes
```

## Agent Tooling (`.claude/`)

Added 2026-11-28 and set up for Claude Code. It all loads when a session starts in this repo.

### Ponytail plugin

Ponytail pushes the agent toward the smallest change that works: reuse, the standard library, or deleting code before adding any. It is enabled in `.claude/settings.json` and pinned to one commit of `DietrichGebert/ponytail`.

- The default mode is `full`. Use `/ponytail lite` to soften it and `/ponytail off` to turn it off.
- Avoid `ultra` here. It pushes back on required features, such as the approval step.
- Its review commands are `/ponytail-review` (what to delete in the current diff) and `/ponytail-audit` (scans the whole repo).
- `AGENTS.md` still wins. Ponytail does not override loading, empty and error states, accessibility, or validation.

### Jev rule-check hook

`.claude/hooks/jev-rule-gate.mjs` is a `PreToolUse` hook. It runs on every Edit, Write and MultiEdit and checks the change against the `gate` rules in `.claude/jev/rules.json`.

- **`pattern` rules** are local regex checks with no network call. They cover secret keys in `web/src` and raw `fixed inset-0` overlays. They block only when a change adds a new match, so code that already matches doesn't trigger them.
- **`jev` rules** each ask Jev one yes/no question: does this change break the rule? They cover sending unapproved drafts and editing approved content without sending it back to review. The edit is blocked when Jev is at least 0.8 sure. Jev is only called when the change mentions sending, campaigns, approval or drafts.
- **It fails open.** With no key, on a timeout or on an API error, the edit goes ahead and a note is shown. Set `JEV_GATE=off` to disable the hook entirely.
- **Logging.** Every decision goes to `.claude/jev/jev.log` (gitignored), with file, rule, probability and latency, but no code.
- **What is never sent:** `backups/`, `.env*`, `docs/`, Markdown files, migrations and `.claude/` are excluded.

### `jev-rule-coverage` skill

`.claude/skills/jev-rule-coverage/` maps the `coverage` rules in `rules.json` to tests in `api/tests`. Run it with `node .claude/skills/jev-rule-coverage/coverage.mjs`, or add `--dry-run` to skip Jev. Its output is a shortlist, so open the tests before trusting a "covered" result.

### Jev key

Jev is called directly on TypeSafe's API: `POST https://api.typesafe.ai/v1/systemone`, model `jev-1.14.0` (docs.typesafe.ai/api). Create the key in the TypeSafe console. The key is read from `JEV_API_KEY`, then `TYPESAFE_API_KEY`, then `~/.config/jev/api_key`. Use the file when Claude runs from the desktop app, which may not load your shell profile.

Override with `JEV_ENDPOINT` and `JEV_MODEL`, for example to call Jev through a gateway such as OpenRouter (`https://openrouter.ai/api/alpha/decisions`, model `typesafe/jev-1.14`). That gateway needs its own key.

Requests stay small on purpose. TypeSafe caps each question at 32k tokens unless long-context mode is turned on, and that mode is slower and less accurate.

### Keeping rules current

When a non-negotiable rule changes in `AGENTS.md` or `01_PRODUCT_SPEC.md`, update `.claude/jev/rules.json` too.

## Skills

Beyond the tooling above, the most useful capabilities are simply competence in:

- Next.js App Router
- React
- TypeScript
- Tailwind
- Supabase Auth
- FastAPI
- PostgreSQL
- REST/API design
- signed object-storage uploads
- async webhook/job workflows
- testing

Reusable skills/rules may become useful later for:

- frontend review
- API contract review
- security review
- migration review

Clear repo instructions and narrow tasks matter more right now.
