"""A new client against an older server, and a changed folder mapping."""

from sync_memory import Computer, Server

from atrium.sync import send_pages as module
from atrium.sync.connect import connect
from atrium.sync.connection import Connection
from atrium.sync.sync_report import SyncReport


def test_an_older_server_answers_without_held(monkeypatch, tmp_path):
    bodies = []

    def older(_connection, _method, _path, body):
        bodies.append(body)
        return {"wanted": [], "removed": []}

    monkeypatch.setattr(module, "server_request", older)
    report = SyncReport()
    connection = Connection("http://127.0.0.1:1", "key", {"brain": tmp_path})

    module.send_pages(connection, {}, {}, report, confirm_removal=False)

    assert (report.pages_held, bodies[0]["providers"]) == (0, ["brain"])


def test_dropping_a_folder_keeps_its_pages_and_says_so(tmp_path, monkeypatch):
    server = Server(tmp_path / "server")
    try:
        computer = Computer(tmp_path / "one", monkeypatch)
        docs = tmp_path / "docs"
        docs.mkdir()
        roots = {"brain": computer.notes, "docs": docs}
        connect(computer.state, server.url, server.key, roots)

        note = connect(computer.state, server.url, server.key, {"brain": computer.notes})

        assert note.startswith("no longer mapped: docs;")
    finally:
        server.stop()


def test_page_names_of_one_server_are_not_listed_to_another(tmp_path, monkeypatch):
    first = Server(tmp_path / "first")
    second = Server(tmp_path / "second", server_id="2" * 32)
    try:
        computer = Computer(tmp_path / "one", monkeypatch)
        computer.records()
        computer.pages(kettle="The kettle is blue.")
        computer.connect(first)
        computer.sync()
        docs = tmp_path / "docs"
        docs.mkdir()
        connect(computer.state, second.url, second.key, {"docs": docs})

        computer.sync()

        assert b"kettle" not in computer.saved()
    finally:
        first.stop()
        second.stop()
