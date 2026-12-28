"""What of a context answer leaves the server."""

from typing import Any

from atrium.context.routine_warnings import ROUTINE_WARNINGS
from atrium.hosted.hosted_freshness import hosted_freshness
from atrium.telemetry.compact_steps import compact_steps


def hosted_context_response(response: dict[str, Any]) -> dict[str, Any]:
    """Keep the listed fields only, so no path of the server can pass unseen."""
    evidence = (
        "record_id",
        "text",
        "score",
        "lane",
        "conversation_id",
        "source_sha256",
        "authored_at",
        "provider",
        "role",
        "trust",
        "note_path",
        "date_status",
        "revision_kind",
        "truncated",
        "excerpt_basis",
        "excerpt_start",
        "excerpt_end",
        "via",
        "parent_record_id",
        "hosts",
        "superseded_by",
        "superseded_at",
        "retired",
    )
    # ``restore`` is a command for the computer that holds the ledger.
    retired = ("terms", "since", "replaced_by", "note", "forgotten")
    # A server has no refresh and no instance configuration to report on.
    warnings = [
        warning
        for warning in response["warnings"]
        if not warning.startswith(("refresh_", "configuration_"))
    ]
    return {
        "served_by": "hosted",
        "steps": compact_steps(response),
        "freshness": hosted_freshness(),
        "evidence": [{k: item[k] for k in evidence if k in item} for item in response["evidence"]],
        "retired": [{k: item[k] for k in retired if k in item} for item in response["retired"]],
        "warnings": warnings,
        "index_status": response["index_status"],
        "degraded": any(warning not in ROUTINE_WARNINGS for warning in warnings),
        "requires_live_verification": response["requires_live_verification"],
        "truncated": response["truncated"],
    }
