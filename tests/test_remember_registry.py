"""An implicit fallback cannot silently orphan a remembered statement."""

import io
import json

from test_remember import STATEMENT, _Unit

from atrium.cli import main


def test_remember_requires_an_explicit_choice_of_the_legacy_directory(
    tmp_path, monkeypatch, capsys
):
    project = tmp_path / "project"
    (project / ".git").mkdir(parents=True)
    monkeypatch.chdir(project)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("ATRIUM_STATE", raising=False)
    monkeypatch.delenv("SYNTOPICA_DATA", raising=False)
    monkeypatch.setattr("atrium.embed.embedder.Embedder", _Unit)
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(STATEMENT)))
    state = tmp_path / ".atrium"
    registry = state / "synthesis"
    assert main(["remember", "--project", "."]) == 2
    result = capsys.readouterr()
    assert not result.out
    assert "ATRIUM_STATE" in result.err
    assert not registry.exists()

    monkeypatch.setenv("ATRIUM_STATE", str(state))
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(STATEMENT)))
    assert main(["remember", "--project", "."]) == 0
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["registry"] == str(registry.resolve())
    assert receipt["searchable_now"]
