"""Keep only validated identifiers and retrieval coverage in memory."""

import re
from typing import Any

from atrium.context.incomplete_retrieval import incomplete_retrieval
from atrium.feedback.valid_revision import valid_revision


def receipt_payload(answer: dict[str, Any]) -> dict[str, Any] | None:
    """An invalid answer remains readable but cannot be rated."""
    if (
        answer["index_status"] not in ("ready", "empty")
        or "context_service_timeout" in answer["warnings"]
    ):
        return None
    evidence = []
    seen = set()
    for item in answer["evidence"]:
        row = {field: item.get(field) for field in ("record_id", "source_sha256")}
        record_id, revision = row["record_id"], row["source_sha256"]
        if (
            not isinstance(record_id, str)
            or not re.fullmatch("[0-9a-f]{64}", record_id)
            or record_id in seen
        ):
            return None
        if not valid_revision(revision):
            return None
        seen.add(row["record_id"])
        evidence.append(row)
    return {
        "served_by": "hosted",
        "index_status": answer["index_status"],
        "warnings": [],
        "incomplete": incomplete_retrieval(answer),
        "evidence": evidence,
    }
