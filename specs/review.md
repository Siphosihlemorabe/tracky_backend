# Spec: review

Slice 1. The weekly review — a single page that asks whether the week actually
moved.

## What it does

Once a week, on **Sunday**, the review page is the thing to open. It shows what
shipped, what has gone stale, and what is sitting parked. It stores nothing: it is
a read-only projection over `item`.

The page is reachable on any day. On a non-review day it renders the same content
with a banner saying the review day is Sunday. Gating access by weekday would mean
the one time you want to catch up on a Monday, the tool says no.

## Data

Reads `item` through the items service. No tables of its own, no writes.

Cross-feature access goes through `app.features.items.service`, never by importing
`items.models` — per CLAUDE.md.

## Surface

`review_summary(session, user_id, now=None) -> ReviewSummary`

`now` is injectable so the Sunday rule and the shipped-this-week window are
testable without freezing the clock globally.

`ReviewSummary` carries:

| Field | Meaning |
|---|---|
| `is_review_day` | `now.weekday() == REVIEW_WEEKDAY` (Sunday, 6) |
| `active` | Active items, oldest next action first — same ordering as Today |
| `stale` | The subset of `active` past `STALE_AFTER_DAYS` |
| `shipped_this_week` | Items with `shipped_at` within the last 7 days, newest first |
| `parked` | Parked items, newest first |
| `ideas` | Idea items, newest first |
| `active_slots_free` | `MAX_ACTIVE_ITEMS - len(active)` |

## Invariants

- **Review day is Sunday.** `REVIEW_WEEKDAY = 6`, matching `datetime.weekday()`.
  Tested against a known Sunday and a known non-Sunday.
- Staleness uses the same `STALE_AFTER_DAYS` threshold as Today — one definition,
  imported from `app.core.rules`, never recomputed.

## Edge cases

- **A week is 7 days back from `now`**, not "since the last Sunday". Simpler, and
  on the intended usage (opening it on Sunday) the two are the same window.
- **Archived items never appear**, including ones archived after shipping this
  week. Archiving is the act of saying "stop showing me this".
- **An empty review** renders the page with empty sections, not an error.

## Out of scope here

Ship notes and technology levels (slice 5), commit-derived signals (slice 4),
anything that writes.
