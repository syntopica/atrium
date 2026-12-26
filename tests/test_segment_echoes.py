"""Echo forgetting must never trust the frozen archive in segment mode."""

import hashlib
import json
from unittest.mock import Mock

import pytest

from atrium.cli import main
from atrium.state.archive_path import archive_path
from atrium.store.open_store import open_store
from atrium.store.write_archive_generation import write_archive_generation


@pytest.mark.parametrize(
    "case",
    [
        "full",
        "missing",
        "stale",
        "partial",
        "pending",
        "corrupt",
        "truncated",
        "moved",
        "race",
        "incomplete",
        "no-inventory",
        "legacy",
        "unindexed",
    ],
)
def test_segment_echoes_require_a_complete_current_export(tmp_path, monkeypatch, capsys, case):
    state = tmp_path / "state"
    monkeypatch.setenv("ATRIUM_STATE", str(state))
    registry = state / "synthesis" / "records"
    registry.mkdir(parents=True)
    (registry / "episode.json").write_text(
        json.dumps({"episode_id": "episode", "conversation_id": "c", "event_ids": ["e"]})
    )
    index = state / "index.sqlite3"
    connection = open_store(index)
    with connection:
        write_archive_generation(connection, None if case == "unindexed" else "current")
    connection.close()
    segments = archive_path().parent / "segments"
    segments.mkdir(parents=True)
    (segments / "current-generation.json").write_text(
        json.dumps({"generationId": "next" if case == "moved" else "current"})
    )
    (state / "segment-inventory.json").write_text(
        json.dumps(
            {
                "generationId": "current",
                "conversations": 2 if case == "partial" else 1,
                "pendingDeliveries": int(case == "pending"),
            }
        )
    )
    body = (
        json.dumps(
            {"id": "c", "events": [{"id": "e", "text": "Structured output provided successfully"}]}
        )
        + "\n"
    )
    manifest = {
        "kind": "rocket-agents-conversation-export",
        "records": 1,
        "generationId": "old" if case == "stale" else "current",
        "contentSha256": hashlib.sha256(body.encode()).hexdigest(),
    }
    if case == "race":
        monkeypatch.setattr(
            "atrium.forget.segment_echo_plan.segment_snapshot",
            Mock(side_effect=[("current", 1), ("next", 1)]),
        )
    if case == "no-inventory":
        (state / "segment-inventory.json").unlink()
    if case == "incomplete":
        manifest["complete"] = False
    if case == "legacy":
        del manifest["generationId"]
    if case == "corrupt":
        body = body.replace("successfully", "differently")
    export = tmp_path / "full.jsonl"
    export.write_text(json.dumps(manifest) + "\n" + ("" if case == "truncated" else body))
    args = ["--index", str(index), "forget", "--echoes"]
    if case != "missing":
        args += ["--materialized", str(export)]
    ledger = state / "forget" / "ledger.jsonl"
    if case == "full":
        assert main(args) == 0
        assert not ledger.exists()
        assert main([*args, "--apply"]) == 0
        assert json.loads(ledger.read_text())["rule"] == "harness-echo"
    else:
        assert main([*args, "--apply"]) != 0
        assert not ledger.exists()
        assert "refused" in capsys.readouterr().out
