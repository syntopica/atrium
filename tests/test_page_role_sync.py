"""The role of unchanged text participates in the page inventory."""

from server_memory import found
from sync_memory import Computer, Server

from atrium.commands.run_ingest_notes import run_ingest_notes


def test_unchanged_text_loses_its_trusted_role_and_duplicate_is_repaired(tmp_path, monkeypatch):
    computer = Computer(tmp_path / "computer", monkeypatch)
    server = Server(tmp_path / "server")
    try:
        computer.connect(server)
        computer.pages(kettle="The kettle is blue.")
        assert computer.sync().pages_sent == 1
        assert computer.sync().pages_sent == 0
        run_ingest_notes(computer.index, computer.notes, "brain", (), role="source")
        assert computer.sync().pages_sent == 1
        old = server.data / "pages/brain/note/kettle.md"
        current = server.data / "pages/brain/source/kettle.md"
        assert not old.exists()
        assert current.is_file()
        assert [hit[0] for hit in found(server.data / "index.sqlite3", "kettle")] == ["source"]
        old.parent.mkdir(parents=True, exist_ok=True)
        old.write_bytes(current.read_bytes())
        assert computer.sync().pages_sent == 1
        assert not old.exists()
        assert computer.sync().pages_sent == 0
    finally:
        server.stop()
