"""The role of one registry record under the decisions of the review ledger."""

from collections.abc import Mapping
from typing import Any

from atrium.ingest.record_identity import record_identity
from atrium.review.hosted_role import hosted_role


def reviewed_role(record: dict[str, Any], reviews: Mapping[str, str]) -> str | None:
    """Look the record's decision up by record id and return ``hosted_role``."""
    if "writer" not in record:
        return hosted_role(record, None)
    conversation_id = f"synthesis/{record['conversation_id']}"
    record_id = record_identity(conversation_id, record["episode_id"])
    return hosted_role(record, reviews.get(record_id))
