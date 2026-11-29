---
name: jev-rule-coverage
description: Find which After Sunday product rules have no test, such as "campaigns need an approved draft", "editing an approved follow-up needs re-review", "pasted transcripts skip transcription" and "uploads disabled". Jev matches each rule in .claude/jev/rules.json to the tests in api/tests. Use when asked whether rules are tested, for test gaps, or before writing tests for approval, sending, transcript or upload behavior.
---

# Jev rule coverage

This skill checks which of the product rules listed under `coverage` in `.claude/jev/rules.json` have a test. Jev is a fast, cheap decision model. It ranks candidate tests, but it can be wrong, so treat its output as a shortlist and not as a verdict.

## Steps

1. Run the scan from the repo root:

   ```bash
   node .claude/skills/jev-rule-coverage/coverage.mjs
   ```

   - `--rule <id>` checks a single rule.
   - `--json` prints machine-readable output.
   - `--dry-run` skips Jev and shows keyword candidates only. Use it if the script says no key is set.

2. **Verify before reporting.**
   - For each `covered` row, open the named test (`file:line`) and confirm it calls the code and asserts the rule's behavior.
   - For each `unsure` row, open the top candidates.
   - If a `covered` row turns out to be wrong, downgrade it in your report and say why.

3. Report a short table to the user with these columns:
   - rule
   - verdict, after your own check
   - the test that covers it, or "none"
   - one line on the gap

   A `missing` verdict means no test was found. The behavior itself may also be unimplemented. Check the code and say which case it is. For example, `POST /campaigns` currently checks that a draft exists, not that it is approved.

4. Do not write tests unless the user asked for them. If they did, follow the style in `api/tests/` (the pytest fixtures in `conftest.py`, and the `client` fixture with dependency overrides seen in `test_sermon_update.py`). Then run `cd api && pytest <file>` and report the real result.

## Maintaining the rules

Rules live in `.claude/jev/rules.json` under `coverage`. Each rule has:

- `id`: a short slug
- `rule`: one plain sentence of behavior that a test could assert
- `keywords`: lowercase substrings used to pre-select candidate tests

Add a rule whenever `docs/agent/01_PRODUCT_SPEC.md` or `AGENTS.md` gains a non-negotiable behavior.

## Cost and privacy

There is one Jev call per rule, at about $0.04 per million input tokens. Only test names and the first ~600 characters of each candidate test body are sent, to TypeSafe's API (`api.typesafe.ai`). App data, `.env` files and `backups/` are never read. Results are logged to `.claude/jev/jev.log`, which is gitignored.
