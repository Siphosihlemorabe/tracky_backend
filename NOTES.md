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

**Async SQLAlchemy end-to-end** (`AsyncSession`, async routes), chosen at scaffold
time because the GitHub client is async httpx and the sync job runs in-process.
Not currently recorded in CLAUDE.md's stack decisions.

**The driver is `asyncpg`, not `psycopg`.** psycopg's async mode raises
`InterfaceError: Psycopg cannot use the 'ProactorEventLoop'`, and Proactor is the
default event loop on Windows. The alternatives were forcing `SelectorEventLoop`
process-wide — fragile, because uvicorn builds its loop before any of our code
runs — or dropping to sync SQLAlchemy. Swapping the driver was a URL scheme and a
dependency. Given up: psycopg 3's sync/async symmetry, and its slightly better
support for raw SQL parameter styles, which matters when the gap query lands in
slice 4.

**The Postgres container publishes on host port 5434, not 5432.** This machine runs
native `postgresql-x64-16` and `postgresql-x64-17` services holding 5432 *and* 5433.
Windows lets the container bind an already-held port without complaint, and
connections silently went to the native install, which failed authentication as
`tracky`. Moving the container was less invasive than stopping two services other
projects may depend on. If you ever see `InvalidPasswordError` for user `tracky`,
check what is actually listening on the port before touching credentials.

**Posts answer HTMX with `HX-Refresh` and everyone else with a 303 redirect.**
Returning a swapped-in fragment was the other option, but a status change removes
a card from Today entirely, so half the responses would have had to refresh the
page anyway. The forms work with JavaScript disabled either way.

**Rejections are retargeted at a `#flash` banner for HTMX callers.** htmx does not
swap a 4xx into the element that produced it — its default `responseHandling` is
`{code:"[45]..", swap:false}` — so every domain rejection was silently dropped in
the browser while the JavaScript-disabled path rendered `error.html` correctly.
Clicking `active` on a fourth item did nothing visible at all. The route tests did
not catch it because they post without an `HX-Request` header, taking the other
branch. Now `_render_error` answers an HTMX caller with a fragment plus
`HX-Retarget: #flash` and `HX-Reswap: innerHTML`, keeping the honest 400/404.
Given up: htmx's default of ignoring error bodies, which has to be overridden.
The alternative was returning 200 so htmx would swap by default — rejected,
because lying about the status to satisfy a client default is a worse trade than
one line of configuration.

**That configuration is a `<meta name="htmx-config">` tag, not an inline script.**
`htmx.min.js` is loaded with `defer`, so an inline script in `<head>` would run
*before* htmx exists and the assignment would be lost. htmx reads the meta tag
during its own initialisation, which removes the ordering question entirely.

**The banner clears itself.** A successful write already answers `204` +
`HX-Refresh: true`, so the page reloads and `#flash` comes back empty. No
dismissal button, no timeout, no state to own.

**`/items` takes an optional `?status=`**, typed as `ItemStatus` so FastAPI
rejects an unknown value with a 422 rather than rendering a silently empty table.
`list_items(statuses=...)` already supported the filter and the template was
already being handed the status list; only the wiring was missing.

**`scripts/seed.py` seeds the parked and shipped items first.** They pass through
`active` on the way to their final status, and three active items fill the cap — so
seeding them last fails with "Park something first." That is the rule working.

**The seed script is non-destructive**: it does nothing if the user already has
items, rather than truncating. Reset by hand when you want a clean slate.
