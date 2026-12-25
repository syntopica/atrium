"""A hosted record taken from another machine, built again from its own content."""

from datetime import datetime
from typing import Any

from atrium.remember.build_remembered_record import build_remembered_record

_PARTS = {"title", "summary", "facts", "open_ends"}
_REBUILT = ("output", "job_key", "conversation_id", "episode_id", "source")


def verified_hosted_record(record: Any) -> dict[str, Any]:
    """Return the record rebuilt from its statement, workspace, date and writer.

    Only what the rebuild gives is kept, so a sender can add an unreviewed
    memory and can neither replace a record nor bring other fields.

    Raises:
        ValueError: it is not a hosted record, or its ids do not match its content.
    """
    refused = ValueError("not a hosted record that matches its content")
    if not isinstance(record, dict):
        raise refused
    writer, output = record.get("writer"), record.get("output")
    workspace, authored_at = record.get("workspace"), record.get("authored_at")
    if not (
        isinstance(writer, dict)
        and set(writer) == {"key", "name"}
        and all(
            isinstance(v, str) and v.isprintable() and 0 < len(v) <= 128  # noqa: PLR2004 -- short
            for v in writer.values()
        )
        and isinstance(output, dict)
        and set(output) == _PARTS
        and isinstance(output["title"], str)
        and output["title"].strip()
        and isinstance(output["summary"], str)
        and all(
            isinstance(output[name], list) and all(isinstance(i, str) for i in output[name])
            for name in ("facts", "open_ends")
        )
        and isinstance(workspace, str)
        and isinstance(authored_at, str)
        # The date is not hashed, and fromisoformat takes any character as its separator.
        and authored_at.isprintable()
    ):
        raise refused
    datetime.fromisoformat(authored_at)
    rebuilt = build_remembered_record(output, workspace, [], authored_at, writer)
    del rebuilt["output_sha256"]
    if record.get("supersedes") != [] or any(record.get(n) != rebuilt[n] for n in _REBUILT):
        raise refused
    return rebuilt
