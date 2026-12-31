"""A content checkpoint for an agent without a transcript offset."""

import hashlib
import json
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from atrium.remember.remember_payload import remember_payload
from atrium.session.build_session_record import build_session_record


def build_codex_record(thread: str, workspace: str, payload: object) -> dict[str, Any]:
    """Bind the checkpoint to Scribe's thread identity and the project decision."""
    if not thread or str(UUID(thread)) != thread:
        raise ValueError("expected a canonical thread UUID")
    output = remember_payload(payload)
    boundary = json.dumps([workspace, output], sort_keys=True, ensure_ascii=False)
    return build_session_record(
        {"session_id": thread, "workspace": workspace},
        {
            "model": "codex",
            "boundary_uuid": hashlib.sha256(boundary.encode()).hexdigest(),
            "boundary_at": datetime.now(UTC)
            .isoformat(timespec="milliseconds")
            .replace("+00:00", "Z"),
        },
        output,
        source="codex",
    )
