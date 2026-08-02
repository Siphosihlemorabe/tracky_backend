# NOTES

Decisions taken where the spec or CLAUDE.md left room. Simpler option chosen each
time. Reverse any of these freely — they are recorded, not defended.

## Slice 1

**`specs/items.md` and `specs/review.md` did not exist.** Written before any code,
per the working agreement, from the domain rules table and schema in CLAUDE.md.

**Technology level rules are deferred to slice 5.** The domain rules table includes
"Level 3+ requires a linked item" and "Level 4 requires a non-empty note". Both
need `tech` and `item_tech`, which are slice 5. The tests exist in
`tests/features/test_tech_rules.py` as explicit skips naming the slice, so they are
visible rather than forgotten.

**`status` is `varchar(16)` with a CHECK constraint, not a native Postgres enum.**
Adding a value to a native enum inside a migration is awkward; a CHECK is a one-line
alter. Given up: the type system does not know the domain, so `ItemStatus` is a
Python `StrEnum` and the mapping is by hand.

**`create_item` always creates an item as `idea`.** Creating directly as `active`
would need every activation invariant duplicated at the create path. Activating is
one extra call.

**Transitioning to the status an item already has is rejected** as
`InvalidTransition` rather than passing silently. A no-op transition is almost
always a double submit.

**Shipping clears `next_action` and `next_action_set_at`.** A shipped item has no
next action, and leaving one behind would make it look stale forever.

**Parking leaves `next_action` alone.** Unparking should restore context.

**The review page is reachable on any day**, with a banner when it is not Sunday.
Blocking it by weekday would refuse exactly when someone is catching up late.

**"Shipped this week" is 7 days back from now**, not "since the last Sunday".
Identical on the intended usage, and one fewer calendar edge to own.

**Staleness is computed, never stored.** No column, no background job to keep it
fresh; a comparison against `datetime.now(UTC)` at read time.

**Timestamps are timezone-aware UTC** (`TIMESTAMPTZ`, `datetime.now(UTC)`).

**Tests run against a real Postgres database** (`tracky_test` on the same
container), migrated with `alembic upgrade head` once per session, and truncated
between tests. Given up: tests need Docker up. Bought: the CHECK constraints and
the ordering behaviour are actually exercised, and the migration is tested every
run rather than only when someone remembers.

**Async SQLAlchemy end-to-end** (`postgresql+psycopg`, `AsyncSession`, async
routes), chosen at scaffold time because the GitHub client is async httpx and the
sync job runs in-process. Not currently recorded in CLAUDE.md's stack decisions.

**Posts return an HTML fragment to HTMX and a 303 redirect otherwise.** The forms
work with JavaScript disabled and swap in place with it enabled.
