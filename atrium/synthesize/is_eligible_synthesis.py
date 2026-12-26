"""Whether one registry record may compete to be served."""

from collections.abc import Container, Mapping
from typing import Any

from atrium.ingest.join_output_parts import join_output_parts
from atrium.ingest.record_identity import record_identity
from atrium.review.reviewed_role import reviewed_role


def is_eligible_synthesis(
    record: dict[str, Any],
    automation: Container[str],
    forgotten: Container[str],
    reviews: Mapping[str, str],
    excluded: set[tuple[str, str]],
) -> bool:
    """Refuse what would yield no row: automation, forgotten, withdrawn or empty.

    ``excluded`` collects the episodes refused as automation, for the report.
    """
    conversation_id, episode_id = record["conversation_id"], record["episode_id"]
    if conversation_id in automation:
        excluded.add((conversation_id, episode_id))
        return False
    if record_identity(f"synthesis/{conversation_id}", episode_id) in forgotten:
        return False
    return reviewed_role(record, reviews) is not None and bool(
        join_output_parts(record.get("output") or {})
    )
