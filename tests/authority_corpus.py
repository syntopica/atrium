"""Synthetic archive, registry and index dumps for the source-authority tests."""

import json
from pathlib import Path
from typing import Any

from load_test_sql import load_test_sql

from atrium.cli import main
from atrium.forget.append_ledger import append_ledger
from atrium.forget.forget_ledger_file import forget_ledger_file
from atrium.store.open_store import open_store

LONG = "a durable decision, long enough to be kept as a record of its own"
DUMPS = ("records", "revisions", "supersessions", "words", "substrings", "generation")


def conversation(conversation_id: str, text: str = LONG, source: str = "pi") -> dict[str, Any]:
    """Return one archive conversation holding a single message."""
    return {
        "id": conversation_id,
        "source": source,
        "workspace": "/Users/u/p/proj",
        "startedAt": "2026-10-01T00:00:00Z",
        "provenance": {"contentSha256": f"sha-{conversation_id}-{len(text)}"},
        "events": [{"id": "e1", "kind": "message", "role": "assistant", "text": text}],
    }


def write_archive(path: Path, conversations: list[dict[str, Any]], **manifest: Any) -> None:
    """Write a full export; ``manifest`` overrides or adds manifest fields."""
    header = {"kind": "rocket-agents-conversation-export", "records": len(conversations)}
    header.update(manifest)
    header = {name: value for name, value in header.items() if value is not None}
    lines = [json.dumps(header), *(json.dumps(item) for item in conversations)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def synthesis(conversation_id: str, job: str = "job", **fields: Any) -> dict[str, Any]:
    """Return one registry record of the single episode of a conversation."""
    return {
        "job_key": f"{job}-{conversation_id}",
        "conversation_id": conversation_id,
        "episode_id": f"{conversation_id}-episode",
        "model_requested": "codex-cli-default",
        "authored_at": "2026-10-01T00:00:00Z",
        "output": {"title": job, "summary": f"{LONG} from {job}", "facts": [], "open_ends": []},
        **fields,
    }


def ingest(index: Path, archive: Path, *options: str) -> int:
    """Run the raw ingest through the CLI."""
    return main(["--index", str(index), "ingest", *options, str(archive)])


def ledger(event: str, record_id: str) -> None:
    """Append one ``forget`` or ``restore`` event to the forget ledger."""
    append_ledger(forget_ledger_file(), [{"event": event, "record_id": record_id}])


def dump(index: Path) -> dict[str, list[tuple[Any, ...]]]:
    """Return everything a reader can reach, in a stable order."""
    connection = open_store(index, read_only=True)
    try:
        return {
            name: connection.execute(load_test_sql(f"authority/dump_{name}")).fetchall()
            for name in DUMPS
        }
    finally:
        connection.close()
