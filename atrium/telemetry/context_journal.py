"""Correlate service work with a caller that may already have left."""

import re
import secrets
import time
from pathlib import Path
from typing import Any

from atrium.serve.request_deadline import request_deadline
from atrium.telemetry.append_journal_line import append_journal_line
from atrium.telemetry.compact_steps import compact_steps


class ContextJournal:
    """Write only below a server-owned state directory."""

    def __init__(self, request: dict[str, Any], state: Path, index: Path) -> None:
        self.state = state
        self.started = time.monotonic()
        self.deadline = request_deadline(request)
        rid = request.get("request_id")
        self.rid = (
            rid
            if isinstance(rid, str) and re.fullmatch("[0-9a-f]{32}", rid)
            else secrets.token_hex(16)
        )
        self.active = False
        try:
            self.active = (
                bool(request.get("state"))
                and Path(request["state"]).resolve() == state
                and Path(request["index"]).resolve() == index.resolve()
            )
        except (OSError, ValueError, TypeError, KeyError, RuntimeError):
            return
        if self.active:
            append_journal_line(self.state, {"kind": "start", "rid": self.rid})

    def end(self, reply: dict[str, Any], outcome: str) -> None:
        """Save completed steps even on a broken pipe."""
        if self.active:
            now = time.monotonic()
            append_journal_line(
                self.state,
                {
                    "kind": "end",
                    "rid": self.rid,
                    "outcome": outcome,
                    "total_ms": round((now - self.started) * 1000),
                    "over_deadline_ms": round(max(0, now - self.deadline) * 1000)
                    if self.deadline is not None
                    else 0,
                    "steps": compact_steps(reply),
                },
            )
