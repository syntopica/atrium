"""Bind feedback to the evidence an agent actually received."""

import re
from datetime import UTC, datetime
from typing import Any

from atrium.context.incomplete_retrieval import incomplete_retrieval
from atrium.feedback.valid_revision import valid_revision


def judgment(
    request: dict[str, Any],
    rating: str,
    record_id: str | None,
    *,
    hosted: bool = False,
    observation: bool = False,
) -> dict[str, Any]:
    """Project a validated observation without copying query or evidence text."""
    warnings = request.get("warnings")
    evidence = request.get("evidence")
    if (
        request.get("served_by") not in (("hosted",) if hosted else ("service", "in_process"))
        or request.get("index_status") not in ("ready", "empty")
        or not isinstance(warnings, list)
        or "context_service_timeout" in warnings
        or not isinstance(evidence, list)
    ):
        raise ValueError("Invalid or unavailable context response")
    ranks = {}
    for rank, item in enumerate(evidence, 1):
        key = item.get("record_id") if isinstance(item, dict) else None
        if not isinstance(key, str) or not re.fullmatch("[0-9a-f]{64}", key) or key in ranks:
            raise ValueError("Invalid or ambiguous evidence")
        ranks[key] = rank
    if observation and (hosted or rating != "cited"):
        raise ValueError("Invalid citation")
    revision = None
    if rating == "missing":
        if (
            record_id is not None
            or incomplete_retrieval(request)
            or (hosted and request["incomplete"])
        ):
            raise ValueError("A miss requires a complete search and no record")
    else:
        if not observation and rating not in ("helpful", "irrelevant", "outdated"):
            raise ValueError("Invalid feedback rating")
        if not isinstance(record_id, str) or record_id not in ranks:
            raise ValueError("Expected a returned record ID")
        revision = evidence[ranks[record_id] - 1].get("source_sha256")
        if not valid_revision(revision):
            raise ValueError("Invalid or missing evidence revision")
    return {
        "schema_version": 1,
        "ts": datetime.now(UTC).isoformat(),
        "request_id": request["request_id"],
        "provenance": "observation" if observation else "agent",
        "rating": rating,
        "record_id": record_id,
        "source_sha256": revision,
        "rank": ranks[record_id] if record_id is not None else None,
    }
