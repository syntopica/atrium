"""Resolve a local context request within the feedback window."""

import json
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any


def find_request(state: Path, request_id: str) -> dict[str, Any]:
    """Require a unique MCP request across both UTC daily logs."""
    if not isinstance(request_id, str) or not re.fullmatch("[0-9a-f]{32}", request_id):
        raise ValueError("Invalid request ID")
    today = datetime.now(UTC).date()
    found = None
    for day in (today, today - timedelta(days=1)):
        log = state / "synthesis" / "queries" / f"{day}.jsonl"
        try:
            with log.open("rb") as lines:
                for line in lines:
                    try:
                        event = json.loads(line)
                    except ValueError:
                        continue
                    if not isinstance(event, dict) or event.get("entrypoint") != "mcp.context":
                        continue
                    if event.get("request_id") != request_id:
                        continue
                    if found is not None:
                        raise ValueError("Ambiguous context request")
                    found = event
        except FileNotFoundError:
            continue
    if found is None:
        raise ValueError("Unknown or expired context request")
    return found
