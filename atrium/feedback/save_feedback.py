"""Publish a validated observation exactly once per request and target."""

import json
import os
from datetime import UTC, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

from atrium.feedback.feedback_conflict_error import FeedbackConflictError
from atrium.forget.fsync_directory import fsync_directory


def save_feedback(directory: Path, event: dict[str, Any]) -> str:
    """Link a complete private file without replacing a concurrent winner."""
    target = directory / f"{event['request_id']}-{event['record_id'] or 'missing'}.json"
    with NamedTemporaryFile(mode="w", dir=directory, encoding="utf-8") as pending:
        json.dump(event, pending, sort_keys=True)
        pending.flush()
        os.fsync(pending.fileno())
        try:
            target.hardlink_to(pending.name)
        except FileExistsError:
            if target.is_symlink() or not target.is_file():
                raise OSError("Invalid feedback file") from None
            previous = json.loads(target.read_bytes())
            if not isinstance(previous, dict) or not isinstance(previous.get("ts"), str):
                raise ValueError("Invalid feedback file") from None
            if datetime.fromisoformat(previous["ts"]).tzinfo != UTC:
                raise ValueError("Invalid feedback file") from None
            if previous != {**event, "ts": previous["ts"]}:
                raise FeedbackConflictError from None
            return "duplicate"
    fsync_directory(directory)
    return "recorded"
