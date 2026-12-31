"""One agent decision survives the ordinary import, with no background model."""

import io
import json

from atrium.cli import main
from atrium.session.session_conversation_id import session_conversation_id
from atrium.session.session_covered_conversations import session_covered_conversations


def test_record_codex(tmp_path, monkeypatch, capsys):
    state = tmp_path / "state"
    monkeypatch.setenv("ATRIUM_STATE", str(state))
    monkeypatch.delenv("CODEX_THREAD_ID", raising=False)
    (tmp_path / ".git").mkdir()
    command = ["record-codex", "--project", str(tmp_path)]
    monkeypatch.setattr("sys.stdin", io.StringIO("{}"))
    assert main(command) == 2
    thread = "00000000-0000-4000-8000-000000000001"
    monkeypatch.setenv("CODEX_THREAD_ID", thread)
    monkeypatch.setattr("sys.stdin", io.StringIO('{"title":"missing summary"}'))
    assert main(command) == 2
    capsys.readouterr()
    sentinel = "syntheticSentinel123"
    payload = {
        "title": "Quartzcache",
        "summary": f"Use local storage. password={sentinel}",
    }
    for expected in ("new", "already"):
        monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(payload)))
        assert main(command) == 0
        receipt = capsys.readouterr().out
        assert sentinel not in receipt
        assert json.loads(receipt)["recorded"] == expected
    registry = state / "synthesis"
    (path,) = (registry / "records").glob("*.json")
    record = json.loads(path.read_text())
    assert record["source"] == "codex"
    assert record["model_requested"] == "session-codex"
    assert session_covered_conversations([record]) == {session_conversation_id("codex", thread)}
    assert sentinel not in path.read_text()
    (registry / "active-recipe.json").write_text('{"model_priority":[]}')
    assert main(["ingest-synthesis"]) == 0
    capsys.readouterr()
    assert main(["search", "Quartzcache", "--words", "--project", str(tmp_path)]) == 0
    assert "Quartzcache" in capsys.readouterr().out
    (state / "erased-conversations.txt").write_text(record["conversation_id"])
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps({**payload, "title": "Changed"})))
    assert main(command) == 2
    assert list((registry / "records").glob("*.json")) == [path]
