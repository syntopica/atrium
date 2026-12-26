"""Resolve a segment inventory without falling back to the frozen archive."""

import json
from pathlib import Path
from typing import Any

from atrium.doctor.finding import Finding
from atrium.state.segment_mode_enabled import segment_mode_enabled


def resolve_segment_inventory(
    archive: Path, state: Path, explicit: Path | None
) -> dict[str, Any] | Finding | None:
    """Return no result for v1, a validated inventory or an actionable warning."""
    if explicit is None and not segment_mode_enabled(archive, state):
        return None
    path = explicit if explicit is not None else state / "segment-inventory.json"
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(value, dict):
            generation = value.get("generationId")
            pending = value.get("pendingDeliveries")
            if isinstance(generation, str) and generation and type(pending) is int and pending >= 0:
                return value
        problem = "unreadable"
    except FileNotFoundError:
        problem = "missing"
    except (OSError, ValueError, RecursionError):
        problem = "unreadable"
    return Finding(
        check="archive-generation",
        severity="warn",
        summary=f"segment inventory {problem} at {path}; run the archive refresh",
        detail={},
        code=f"archive_inventory_{problem}",
    )
