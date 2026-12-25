"""What a sync may remove from the server, and what it may tell it about a page."""

import hashlib
import json
from dataclasses import replace

import pytest
from server_memory import exported, found
from sync_memory import Computer, Server

SECRET = "ghp_" + "A1b2C3d4E5" * 3


@pytest.fixture(autouse=True)
def _environment(monkeypatch):
    monkeypatch.delenv("ATRIUM_SERVER_KEY", raising=False)
    monkeypatch.delenv("SYNTOPICA_DATA", raising=False)


@pytest.fixture
def server(tmp_path):
    running = Server(tmp_path / "data")
    yield running
    running.stop()


@pytest.fixture
def computer(tmp_path, monkeypatch, server):
    one = Computer(tmp_path / "one", monkeypatch)
    one.connect(server)
    return one


def test_an_edited_page_survives_a_lost_state(computer, server):
    computer.pages(kettle="The kettle is blue.")
    computer.sync()
    (computer.notes / "kettle.md").write_text("The kettle is red.")
    (computer.state / "sync" / "state.json").unlink()

    report = computer.sync()

    assert (report.pages_sent, report.pages_removed) == (0, 0)
    assert len(found(server.data / "index.sqlite3", "blue")) == 1


@pytest.mark.parametrize("how", ["unmounted", "unreadable"])
def test_a_page_folder_that_cannot_be_read_removes_nothing(computer, server, how):
    computer.pages(kettle="The kettle is blue.", spoon="The spoon is red.")
    computer.sync()
    (computer.state / "sync" / "state.json").unlink()
    if how == "unmounted":
        computer.notes.rename(computer.root / "away")
    else:
        computer.notes.chmod(0)
    try:
        report = computer.sync()
    finally:
        if how == "unreadable":
            computer.notes.chmod(0o700)

    assert report.pages_removed == 0
    assert len(list((server.data / "pages").rglob("*.md"))) == 2


def test_no_hash_of_the_unredacted_text_leaves(computer, server, tmp_path):
    record = exported("conv", summary=f"token {SECRET}")
    of_output = hashlib.sha256(json.dumps(record.record["output"]).encode()).hexdigest()
    page = f"The kettle code is {SECRET}."
    of_page = hashlib.sha256(page.encode()).hexdigest()
    computer.records(replace(record, record={**record.record, "output_sha256": of_output}))
    computer.pages(kettle=page)

    assert computer.sync().sent == 1
    computer.export(tmp_path / "export")

    kept = [*server.data.rglob("*"), *(tmp_path / "export").rglob("*")]
    everything = b"".join(path.read_bytes() for path in kept if path.is_file())
    everything += computer.saved()
    assert of_output.encode() not in everything
    assert b"output_sha256" not in everything
    assert of_page.encode() not in everything
    # Both sides digest the same record, so a comparison wants nothing.
    assert computer.sync(full=True).sent == 0
