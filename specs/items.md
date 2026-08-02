# Spec: items

Slice 1. The item lifecycle, the Today view, and the invariants that keep the
list honest. No GitHub, no technologies.

## What it does

An **item** is a project. It carries one next action and one learning goal, and
moves through a single lifecycle. The Today view answers "what should I work on
today" by showing active items, oldest next action first, flagging the ones that
have gone stale.

## Data

Table `item` — columns as in CLAUDE.md.

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | `int` PK | no | identity |
| `user_id` | `int` | no | indexed; hardcoded to 1 for now |
| `name` | `varchar(200)` | no | trimmed, non-empty |
| `status` | `varchar(16)` | no | `idea` \| `active` \| `parked` \| `shipped` \| `archived` |
| `next_action` | `text` | yes | trimmed, non-empty when set |
| `next_action_set_at` | `timestamptz` | yes | set whenever `next_action` changes |
| `learning_goal` | `text` | yes | trimmed, non-empty when set |
| `repo_full_name` | `varchar(255)` | yes | unused until slice 2; column exists now |
| `created_at` | `timestamptz` | no | server default `now()` |
| `shipped_at` | `timestamptz` | yes | set on the transition into `shipped` |

Indexes:

- `ix_item_user_id` on `(user_id)`
- `ix_item_user_status_next_action` on `(user_id, status, next_action_set_at)` —
  serves the Today query, which filters on user and status and orders on
  `next_action_set_at`.

Database backstops (constraints, not the enforcement point — service.py is):

- `ck_item_status` — status is one of the five values.
- `ck_item_active_requires_goal_and_action` — when `status = 'active'`,
  `learning_goal`, `next_action` and `next_action_set_at` are all present and the
  two text fields are non-empty after trimming.
- `ck_item_shipped_requires_shipped_at` — when `status = 'shipped'`,
  `shipped_at` is present.
- `ck_item_name_not_blank` — `name` is non-empty after trimming.

The "at most 3 active" rule has **no** database backstop. It is a cross-row count;
expressing it in DDL means a trigger, and a trigger is a worse thing to own than a
tested service function. Enforced in `service.py`, tested directly.

## Invariants

From the domain rules table. Every one has a test.

1. **At most `MAX_ACTIVE_ITEMS` (3) active items per user.** A fourth is rejected
   with `TooManyActiveItems("Park something first.")`. Not a warning, not a soft cap.
2. **An item may not become `active` without a non-empty `learning_goal`.**
   Rejected with `MissingLearningGoal`.
3. **An active item must have a non-empty `next_action`.** Rejected with
   `MissingNextAction` — both when activating without one, and when clearing the
   next action of an already-active item.
4. **Stale is `STALE_AFTER_DAYS` (7) days since `next_action_set_at`.** Computed,
   never stored. Exactly 7 days is stale; 6 days 23 hours is not.
5. **Today ordering: oldest `next_action_set_at` first.**
6. Review day is Sunday — see `specs/review.md`.

## Status transitions

```
idea    -> active, archived
active  -> shipped, parked, archived
parked  -> active, archived
shipped -> archived
archived-> (terminal)
```

Anything else raises `InvalidTransition`. Notably `idea -> shipped` is rejected
(ship something you never worked on and the data is a lie), `parked -> shipped` is
rejected (unpark first), and nothing leaves `shipped` except `archived`.

Side effects on transition:

- into `active`: invariants 1–3 are checked first.
- into `shipped`: `shipped_at = now()`. `next_action` is cleared — a shipped item
  has no next action — and `next_action_set_at` is cleared with it.
- into `parked` or `archived`: `next_action` is left as it is, so unparking
  restores context. A parked item is not stale, because it is not on Today.

## Service surface

`app/features/items/service.py`. Every function takes `(session, user_id, ...)`
and commits its own unit of work.

| Function | Behaviour |
|---|---|
| `create_item(name, learning_goal=None, next_action=None, repo_full_name=None)` | Always created as `idea`. Activating is a separate call. |
| `get_item(item_id)` | `ItemNotFound` if missing or owned by another user. |
| `list_items(statuses=None)` | Ordered by status then `created_at` desc. |
| `set_next_action(item_id, next_action)` | Sets text and stamps `next_action_set_at = now()`. Empty clears it, rejected when the item is `active`. |
| `set_learning_goal(item_id, learning_goal)` | Empty clears it, rejected when the item is `active`. |
| `change_status(item_id, new_status)` | Transition map plus invariants 1–3. |
| `today()` | Active items, oldest `next_action_set_at` first, each with `is_stale`. |

Errors all derive from `ItemError`. Routes map `ItemNotFound` to 404 and every
other `ItemError` to 400 with the message rendered in place.

## Edge cases

- **Whitespace-only input** counts as empty everywhere. Values are trimmed before
  validation and before storage.
- **Re-setting the same next action** still restamps `next_action_set_at`. Saying
  "still this" is a deliberate act and should reset the staleness clock.
- **Transition to the status it already has** is rejected as `InvalidTransition`
  rather than silently passing — it usually means a double submit.
- **The active cap counts only the current user's items** and excludes the item
  being transitioned, so re-activating a parked item when 2 others are active is
  fine, and activating a 4th is not.
- **`today()` on an item whose `next_action_set_at` is null** cannot happen: the
  invariants and the check constraint together guarantee active implies stamped.
  Ordering places nulls last regardless, rather than crashing.
- **Timestamps are timezone-aware UTC.** Staleness compares against
  `datetime.now(UTC)`.

## Out of scope here

Technologies and levels (slice 5), commit history and shape signals (slices 2–4),
auth. The `repo_full_name` column exists because it is in the documented schema;
nothing reads it yet.
