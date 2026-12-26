"""An edit that keeps event ids is new work; old records and markers stay readable."""

import json

from atrium.synthesis_pass.is_complete import is_complete
from atrium.synthesis_pass.read_registry_state import read_registry_state
from atrium.synthesize.complete_marker import complete_marker
from atrium.synthesize.synthesize_conversation import synthesize_conversation


def _conversation(text: str, revision: str) -> dict:
    return {
        "id": "conv-a",
        "updatedAt": "2026-11-01",
        "provenance": {"contentSha256": revision},
        "events": [{"id": "e1", "kind": "message", "role": "user", "text": text}],
    }


def _producer(system_text, user_text, tool):
    return {"input": {"title": "t", "summary": user_text}, "model": "m", "usage": {}}


def _pass(registry, conversation, model="m") -> int:
    done = read_registry_state(include_session_covered=True).done_episodes
    return synthesize_conversation(conversation, _producer, model, registry, done)["synthesized"]


def _registry(monkeypatch, tmp_path):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path))
    return tmp_path / "synthesis"


FIRST = "Deploy the billing service to the staging cluster on Tuesday"
EDITED = "Deploy the billing service to the staging cluster on Friday"


def test_an_edited_episode_is_synthesized_again(monkeypatch, tmp_path):
    registry = _registry(monkeypatch, tmp_path)
    assert _pass(registry, _conversation(FIRST, "r1")) == 1
    assert _pass(registry, _conversation(EDITED, "r2")) == 1
    assert _pass(registry, _conversation(EDITED, "r2")) == 0


def test_a_new_revision_or_model_does_not_repay_unchanged_content(monkeypatch, tmp_path):
    registry = _registry(monkeypatch, tmp_path)
    assert _pass(registry, _conversation(FIRST, "r1")) == 1
    assert _pass(registry, _conversation(FIRST, "r2"), model="other") == 0


def test_a_record_without_a_content_hash_is_not_repaid(monkeypatch, tmp_path):
    registry = _registry(monkeypatch, tmp_path)
    assert _pass(registry, _conversation(FIRST, "r1")) == 1
    [path] = (registry / "records").glob("*.json")
    record = json.loads(path.read_text())
    del record["episode_sha256"]
    path.write_text(json.dumps(record))
    assert _pass(registry, _conversation(EDITED, "r2")) == 0


def test_a_marker_is_bound_to_the_revision_and_an_old_empty_one_still_counts(tmp_path):
    conversation = _conversation(FIRST, "r1")
    marker = complete_marker(tmp_path, conversation)
    marker.parent.mkdir(parents=True)
    marker.touch()
    assert is_complete(tmp_path, conversation)
    marker.write_text("r1")
    assert is_complete(tmp_path, conversation)
    assert not is_complete(tmp_path, _conversation(EDITED, "r2"))


def test_a_pass_walks_an_edit_that_did_not_move_updated_at(monkeypatch, tmp_path):
    from atrium.cli import main
    from atrium.synthesize import synthesize_conversation as module

    _registry(monkeypatch, tmp_path)
    seen = []

    def fake(conversation, *args, **kwargs):
        seen.append(conversation["provenance"]["contentSha256"])
        return {"synthesized": 0, "skipped": 1}

    monkeypatch.setattr(module, "synthesize_conversation", fake)
    archive = tmp_path / "archive.jsonl"
    for revision in ("r1", "r1", "r2"):
        archive.write_text(json.dumps(_conversation(FIRST, revision)) + "\n")
        assert main(["synthesize", str(archive), "--producer", "local", "--workers", "1"]) == 0
    assert seen == ["r1", "r2"]
