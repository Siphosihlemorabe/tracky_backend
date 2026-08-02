"""Domain constants.

Mirrors the domain rules table in CLAUDE.md. Thresholds, limits and intervals
live here — never as literals scattered through services or templates.
"""

# A fourth active item is rejected, not warned.
MAX_ACTIVE_ITEMS = 3
TOO_MANY_ACTIVE_MESSAGE = "Park something first."

# Days since `next_action_set_at` before an item reads as stale.
STALE_AFTER_DAYS = 7

# datetime.weekday(): Monday is 0, Sunday is 6.
REVIEW_WEEKDAY = 6

# How far back the weekly review looks for things that shipped.
REVIEW_WINDOW_DAYS = 7

# Sync (slices 2-3).
SYNC_INTERVAL_HOURS = 6
BACKFILL_MONTHS = 12
# `is_fix` also fires when a commit touches files changed within this window.
FIX_LOOKBACK_DAYS = 14

# Technology levels (slice 5).
MIN_TECH_LEVEL = 0
MAX_TECH_LEVEL = 5
LEVEL_REQUIRING_LINKED_ITEM = 3
LEVEL_REQUIRING_NOTE = 4
