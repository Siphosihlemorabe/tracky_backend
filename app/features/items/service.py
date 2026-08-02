"""Item business logic.

The invariants live here, with database constraints as a backstop:
  - at most MAX_ACTIVE_ITEMS active items; a fourth is rejected
  - an item may not become `active` without a non-empty learning_goal
  - an active item must have a non-empty next_action
  - status transitions: idea -> active -> shipped, active <-> parked,
    * -> archived; nothing leaves `shipped` except to `archived`

Values come from app.core.rules, never as literals.
"""
