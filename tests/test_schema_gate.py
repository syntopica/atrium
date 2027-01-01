"""The isolated plan check must propagate failures and retire its own schema."""

from pathlib import Path
from subprocess import CompletedProcess

from atrium.store.open_store import open_store
from benchmarks.schema_gate import schema_gate


def test_schema_gate(monkeypatch):
    projects = []

    def reject(command, *, cwd, check):
        projects.append(cwd)
        assert cwd != Path.cwd()
        assert command[-1] == "gate" and not check
        assert (cwd / "codeality-db.json").is_file()
        assert (cwd / ".codeality-db-baseline.json").is_file()
        assert any((cwd / "atrium/sql").rglob("*.sql"))
        database = cwd / ".atrium-index.sqlite3"
        assert not database.is_symlink()
        open_store(database, read_only=True).close()
        return CompletedProcess(command, 1)

    monkeypatch.setattr("benchmarks.schema_gate.subprocess.run", reject)
    assert schema_gate() == 1
    assert len(projects) == 1 and not projects[0].exists()
