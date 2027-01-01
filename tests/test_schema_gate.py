"""The isolated plan check must propagate failures and retire its own schema."""

from pathlib import Path
from subprocess import CompletedProcess

import pytest

from atrium.store.open_store import open_store
from benchmarks.schema_gate import schema_gate


@pytest.mark.parametrize(
    ("code", "notice", "expected"),
    [(2, "", 2), (0, "", 0), (0, "the query-plan check BDB406 was skipped", 1)],
)
def test_schema_gate(monkeypatch, code, notice, expected, capsys):
    projects = []

    def reject(command, *, cwd, check, capture_output, text):
        assert capture_output and text
        projects.append(cwd)
        assert cwd != Path.cwd()
        assert command[-1] == "gate" and not check
        assert (cwd / "codeality-db.json").is_file()
        assert (cwd / ".codeality-db-baseline.json").is_file()
        assert any((cwd / "atrium/sql").rglob("*.sql"))
        database = cwd / ".atrium-index.sqlite3"
        assert not database.is_symlink()
        assert (cwd / ".atrium-index.sqlite3-shm").exists()
        open_store(database, read_only=True).close()
        return CompletedProcess(command, code, "report", notice)

    monkeypatch.setattr("benchmarks.schema_gate.subprocess.run", reject)
    assert schema_gate() == expected
    assert capsys.readouterr() == ("report", notice)
    assert len(projects) == 1 and not projects[0].exists()
