"""Neither more lines nor a different decision can replace the source history."""

import json

import pytest

from atrium.server.import_source_file import import_source_file
from atrium.server.invalid_request_error import InvalidRequestError


@pytest.mark.parametrize(
    ("name", "action", "reverse"),
    [("review", "withdraw", "accept"), ("forget", "forget", "restore")],
)
def test_decisions_are_an_append_only_sequence(tmp_path, monkeypatch, name, action, reverse):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path / "state"))
    event = {"event": action, "record_id": "a"}
    first = (json.dumps(event) + "\n").encode()
    other = (json.dumps({**event, "event": reverse}) + "\n").encode()
    assert import_source_file(tmp_path, name, first)
    assert not import_source_file(tmp_path, name, b"\n\n")
    assert not import_source_file(tmp_path, name, other + first)
    reordered = (json.dumps(event, sort_keys=True, separators=(",", ":")) + "\n").encode()
    assert import_source_file(tmp_path, name, b"\n" + reordered + other)
    assert not import_source_file(tmp_path, name, first + b"\n")


@pytest.mark.parametrize(
    "event",
    [
        {},
        {"event": "accept"},
        {"record_id": 1, "event": "accept"},
        {"record_id": "id", "event": "forget"},
    ],
)
def test_malformed_review_events_are_refused(tmp_path, monkeypatch, event):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path / "state"))
    with pytest.raises(InvalidRequestError):
        import_source_file(tmp_path, "review", (json.dumps(event) + "\n").encode())
