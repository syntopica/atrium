"""The hosted memories that wait for the owner's decision."""

from collections.abc import Mapping
from typing import Any

from atrium.review.review_ledger_file import review_ledger_file
from atrium.review.review_states import review_states


def pending_memories(hosted: Mapping[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Return the memories of ``hosted`` that have no decision, in the same order."""
    reviews = review_states(review_ledger_file())
    return {record_id: record for record_id, record in hosted.items() if record_id not in reviews}
