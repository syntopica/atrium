"""A notes root that is not there is refused, never read as an emptied tree."""

from atrium.cli import main
from atrium.sql.load_sql import load_sql
from atrium.store.open_store import open_store


def test_a_missing_notes_root_keeps_the_provider_notes(tmp_path, capsys):
    notes, index = tmp_path / "notes", tmp_path / "i.sqlite3"
    notes.mkdir()
    (notes / "one.md").write_text("# One\n\na durable note body")
    assert main(["--index", str(index), "ingest-notes", str(notes)]) == 0
    notes.rename(tmp_path / "unmounted")

    assert main(["--index", str(index), "ingest-notes", str(notes)]) == 2

    assert "not a directory" in capsys.readouterr().err
    connection = open_store(index, read_only=True)
    try:
        assert [row[2] for row in connection.execute(load_sql("sync/served_notes"))] == ["one.md"]
    finally:
        connection.close()
