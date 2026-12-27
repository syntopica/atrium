"""Project names and the ``hosted.jsonl`` order, without a running server."""

import json

import pytest
from server_memory import PROJECT, access_key, exported, send

from atrium.remember.build_remembered_record import build_remembered_record
from atrium.server.hosted_since import hosted_since
from atrium.server.resolve_project import resolve_project
from atrium.server.save_hosted_memory import save_hosted_memory
from atrium.store.open_store import open_store
from atrium.sync.exported_record import ExportedRecord


def test_a_stored_project_name_wins_over_a_last_part(tmp_path):
    connection = open_store(tmp_path / "index.sqlite3")
    try:
        send(tmp_path, [exported("a", project="shop"), exported("b", project="/srv/shop")])
        send(tmp_path, [exported("c", project="/srv/only")])
        assert resolve_project(connection, "shop") == "shop"
        assert resolve_project(connection, "only") == "/srv/only"
        with pytest.raises(ValueError, match="no project"):
            resolve_project(connection, "srv")
    finally:
        connection.close()


@pytest.mark.parametrize(
    ("given", "stored"),
    [
        ("/Users/ana/p/shop", "[HOME]/p/shop"),
        ("/home/ana/p/shop/", "[HOME]/p/shop"),
        ("~/p/shop", "[HOME]/p/shop"),
        ("/home/ana/kept", "/home/ana/kept"),
    ],
)
def test_a_full_path_names_the_project_of_that_folder(tmp_path, given, stored):
    connection = open_store(tmp_path / "index.sqlite3")
    try:
        send(tmp_path, [exported("a", project="/home/ana/kept")])
        assert resolve_project(connection, given) == stored
        with pytest.raises(ValueError, match="no project"):
            resolve_project(connection, "/Users/ana")
    finally:
        connection.close()


def test_the_source_cannot_bring_a_hosted_record_that_does_not_match_its_id(tmp_path):
    record = build_remembered_record(
        {"title": "T", "summary": "S", "facts": [], "open_ends": []},
        PROJECT,
        [],
        "2026-10-01T00:00:00.000Z",
        {"key": "k", "name": "hosted"},
    )
    del record["output_sha256"]
    changed = {**record, "output": {**record["output"], "summary": "changed"}}

    results = send(tmp_path, [ExportedRecord(changed["job_key"], changed, PROJECT)], access_key())

    assert list(results.values()) == ["invalid"]
    assert not (tmp_path / "hosted.jsonl").exists()


def test_the_answer_holds_two_hundred_records_and_skips_a_removed_one(tmp_path):
    send(tmp_path, [exported("seed")])
    connection = open_store(tmp_path / "index.sqlite3")
    try:
        for number in range(202):
            save_hosted_memory(
                tmp_path,
                connection,
                {"title": "T", "summary": f"memory {number}"},
                "demo",
                access_key(),
            )
    finally:
        connection.close()
    lines = (tmp_path / "hosted.jsonl").read_text().splitlines()
    removed = json.loads(lines[0])["job_key"]
    (tmp_path / "synthesis" / "records" / f"{removed}.json").unlink()

    last, records = hosted_since(tmp_path, 0)

    assert (last, len(records)) == (201, 200)
    assert records[0]["sequence"] == 2
    assert hosted_since(tmp_path, 201)[0] == 202
    assert hosted_since(tmp_path, 202) == (202, [])
    assert hosted_since(tmp_path, 900) == (202, [])


def test_one_answer_stays_under_the_size_a_computer_reads(tmp_path, monkeypatch):
    send(tmp_path, [exported("seed")])
    connection = open_store(tmp_path / "index.sqlite3")
    try:
        for number in range(12):
            save_hosted_memory(
                tmp_path,
                connection,
                {"title": "T", "summary": f"{number} " + "word " * 180_000},
                "demo",
                access_key(),
            )
    finally:
        connection.close()

    last, records = hosted_since(tmp_path, 0)

    assert last == len(records) < 12
    assert len(json.dumps(records)) < 16 * 1024 * 1024
    assert hosted_since(tmp_path, last)[1]
