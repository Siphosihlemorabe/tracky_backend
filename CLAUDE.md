# CLAUDE.md

Steering document for this repository. Read this before writing any code.

---

## What this is

A personal system that answers two questions: **what should I work on today**, and
**is what I'm learning actually accumulating**. It tracks projects through a single
lifecycle, syncs GitHub commit history, and derives signals about depth of work from
that history.

Single user for now. Everything is built so a second user is a `user_id` filter, not
a rewrite.

**Not in scope yet:** capability maps, skill detectors, generated interview questions,
employer matching, public profiles, auth. Do not build toward these. Do not add
abstractions "for when we have them."

---

## Current status

| Slice | Scope | Status |
|---|---|---|
| 1 | Items, Today view, weekly review. No GitHub. | in progress |
| 2 | Backfill: raw commit landing, one repo, manual trigger | not started |
| 3 | Incremental sync: watermark, ETags, scheduled job | not started |
| 4 | Derived commit facts, shape signals on the item page | not started |
| 5 | Technologies, levels, ship-notes | not started |

Work on the current slice only. If a task seems to require a later slice, stop and say so.

---

## Stack

- **Python 3.12**, **FastAPI**
- **PostgreSQL 16** (Docker Compose, local)
- **SQLAlchemy 2.0** (typed, `Mapped[]` style) + **Alembic**
- **Pydantic v2** for schemas
- **Jinja2** templates + **HTMX** for interactions. No React, no build step.
- **httpx** (async) for GitHub
- **APScheduler** in-process for the sync job
- **pytest** for tests

### Stack decisions already made — do not revisit

- **Postgres, not SQLite.** Needs JSONB with GIN indexing for raw payloads, real
  `EXPLAIN ANALYZE`, window functions, partial indexes.
- **Server-rendered, not SPA.** Single user, no client-owned state. React would be a
  build step bought for nothing.
- **No auth in the MVP.** `user_id` is hardcoded to 1. Phone access is via Tailscale,
  not a login screen. When auth arrives it will be GitHub OAuth + server-side sessions.
- **No Supabase.** Would split user identity across two systems for a benefit we don't use.

---

## Architecture

Package by feature. Each feature is self-contained:

```
app/
  features/
    items/
      models.py      SQLAlchemy models
      schemas.py     Pydantic in/out
      service.py     business logic, invariants live here
      routes.py      FastAPI router, thin
      templates/     Jinja2 for this feature
    sync/
    review/
  core/
    db.py            session, engine
    config.py        settings from env
    deps.py          shared FastAPI dependencies
  templates/         base layout, shared partials
tests/
  features/
  fixtures/          recorded GitHub payloads
alembic/
```

Rules:

- **Routes are thin.** They parse input, call one service function, render. No business
  logic, no queries in routes.
- **Invariants live in `service.py`**, with a database constraint as a backstop where
  one exists. Never rely on the UI to enforce a rule.
- **Cross-feature imports go through services**, never by reaching into another
  feature's models directly.
- **Interesting queries are written as raw SQL** with `text()` and a comment explaining
  the plan — specifically the gap query and the commit-shape aggregation. Everything
  else uses the ORM.

---

## Domain rules

These are invariants, not preferences. Enforce them in `service.py` and test them.

| Rule | Value |
|---|---|
| Maximum active items | **3**. A fourth is **rejected**, not warned. Error: "Park something first." |
| An item may not become `active` without | a non-empty `learning_goal` |
| An active item must have | a non-empty `next_action` |
| Stale threshold | **7 days** since `next_action_set_at` |
| Today ordering | oldest `next_action_set_at` first |
| Review day | **Sunday** |
| Level 3+ on a technology requires | a linked item |
| Level 4 on a technology requires | a non-empty `note` |

Status transitions: `idea -> active -> shipped`, plus `active <-> parked` and
`* -> archived`. No transition out of `shipped` except to `archived`.

---

## Schema

```
item
  id, user_id, name, status, next_action, next_action_set_at,
  learning_goal, repo_full_name, created_at, shipped_at
  -- status: idea | active | parked | shipped | archived

tech
  id, name, slug

item_tech
  item_id, tech_id, level (0-5), note, updated_at

sync_state
  repo_full_name, last_synced_at, etag, backfill_done

raw_commit
  sha PK, repo_full_name, payload_json (JSONB), fetched_at

commit_fact
  sha PK, user_id, repo_full_name, item_id, authored_at,
  files_changed, additions, deletions, is_fix, touches_test
```

### Raw and derived are separate — this is load-bearing

`raw_commit` is **written once and never edited**. `commit_fact` is **fully
re-derivable** from it. When derivation logic changes, we re-run the transform over
stored payloads rather than re-fetching against a rate limit.

Never write a GitHub response directly into `commit_fact`.

---

## Sync design (slices 2–3)

- **Backfill** on first run per repo: 12 months of history, landed into `raw_commit`,
  upserted on `sha` (`ON CONFLICT DO NOTHING`). Re-running must be harmless.
- **Incremental** afterwards: send `If-None-Match` with the stored ETag and request
  commits `since` `last_synced_at`. A `304` costs nothing against the rate limit.
- **Both paths run the same transform** into `commit_fact`. One transform, two entry points.
- Sync interval: **every 6 hours**.
- Retries with exponential backoff. On failure, serve stale data — never an error page.

### `is_fix`

```python
is_fix = (
    re.search(r"\b(fix|bug|debug|broken|revert)\b", message, re.I) is not None
    or touches_files_changed_within(commit, days=14)
)
```

The second condition catches debugging by people who write uninformative commit
messages. **Ship this rule as written. Do not tune it** until there is real data across
several repositories.

---

## Testing

- **Tests never touch the network.** The GitHub client sits behind an interface,
  injected via `Depends`, with a fake implementation for tests.
- Build that seam in **slice 2**, not later. Retrofitting it is painful.
- Fixtures are recorded GitHub payloads in `tests/fixtures/`.
- Every domain rule in the table above has a test asserting it is enforced.
- Test the service layer directly. Route tests only cover wiring.

---

## Working agreement

- **One feature per session.** Give the session only that feature's context.
- **Spec before code.** For anything non-trivial, write `specs/<feature>.md` first —
  what it does, the data it touches, the invariants, the edge cases. Then implement.
- **Explicit values, not vibes.** Any threshold, limit or interval goes in the domain
  rules table above, not scattered as literals in the code.
- **Show tuning values and tradeoffs** when proposing an approach. State what is being
  given up, not only what is gained.
- **Say the recommendation out loud.** Any recommendation, concern or decision this
  document does not already cover gets raised *before* building — or the moment it
  surfaces mid-build — not silently applied and not saved for a summary at the end.
  Then keep going under a stated assumption; do not stall waiting for an answer unless
  guessing wrong would waste the work.
- **Incremental over one big pass.** Small, reviewable changes with checkpoints.
- Migrations are written by hand for the first few. Do not reach for
  `alembic revision --autogenerate` yet.
- If a request conflicts with something in this document, **say so before proceeding**.

---

## Out of scope — do not build

Auth, multi-tenancy beyond the `user_id` column, capability maps, skill detectors,
LLM calls of any kind, generated questions, employer views, public profiles, a vision
board, a timetable, React, Celery, Docker deployment configs, CI pipelines.

Every one of these is either downstream of data that does not exist yet, or serves
someone who is not the only user.