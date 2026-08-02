"""The two technology-level rules from the CLAUDE.md domain rules table.

Both need `tech` and `item_tech`, which are slice 5. The tests are here, named and
skipped, so the rules are visible rather than forgotten. Delete the skips when
slice 5 starts — do not delete the tests.
"""

import pytest

SLICE_5 = "slice 5: technologies, levels and ship-notes"


@pytest.mark.skip(reason=SLICE_5)
def test_level_three_or_above_requires_a_linked_item() -> None:
    """Setting level >= LEVEL_REQUIRING_LINKED_ITEM on a technology with no linked
    item is rejected."""


@pytest.mark.skip(reason=SLICE_5)
def test_level_four_requires_a_non_empty_note() -> None:
    """Setting level == LEVEL_REQUIRING_NOTE with a blank note is rejected."""
