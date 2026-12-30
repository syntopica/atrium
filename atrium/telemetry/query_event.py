"""The query-log line one context answer leaves."""

import re
from datetime import datetime
from typing import Any

from atrium.session.redact_sensitive_text import redact_sensitive_text
from atrium.telemetry.compact_steps import compact_steps


def query_event(response: dict[str, Any], entrypoint: str, now: datetime) -> dict[str, Any]:
    """Keep what gap detection and usage counts need, and no evidence text.

    The question is kept, through the archive's redaction: a gap is a question,
    but a question can carry a token, and this log is written and synced apart
    from the archive that would have redacted it. Keep the revision digest
    with each result so feedback can identify the evidence originally served.
    """
    evidence = response.get("evidence") or []
    query = response.get("query")
    return {
        "ts": now.isoformat(),
        "request_id": response.get("request_id"),
        "elapsed_ms": response.get("elapsed_ms"),
        "steps": compact_steps(response),
        "entrypoint": entrypoint,
        "query": redact_sensitive_text(query) if isinstance(query, str) else query,
        "workspace": (response.get("scope") or {}).get("workspace"),
        "lane": (response.get("route") or {}).get("requested_lane"),
        "index_status": response.get("index_status"),
        "served_by": response.get("served_by"),
        "evidence": [
            {
                "record_id": item.get("record_id"),
                **(
                    {"source_sha256": revision}
                    if isinstance(revision := item.get("source_sha256"), str)
                    and re.fullmatch("[0-9a-f]{64}", revision)
                    else {}
                ),
                "score": item.get("score"),
                "lane": item.get("lane"),
                "via": item.get("via"),
            }
            for item in evidence
        ],
        "warnings": list(response.get("warnings") or []),
    }
