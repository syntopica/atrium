"""A verdict can be taken back; an erasure cannot."""

import pytest
from server_memory import exported, found, send

from atrium.server.hosted_order_file import hosted_order_file
from atrium.server.import_source_file import import_source_file
from atrium.server.remove_unwanted import remove_unwanted


@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path / "state"))
    (tmp_path / "data").mkdir(mode=0o700)
    return tmp_path / "data"


def _records(data):
    return sorted(path.stem for path in (data / "synthesis" / "records").glob("*.json"))


def _excluded(data, content):
    assert import_source_file(data, "excluded", content)
    remove_unwanted(data)


def test_a_reversible_exclusion_hides_and_returns_without_a_resend(data):
    robot, gone = exported("robot"), exported("gone")
    send(data, [robot, gone])

    _excluded(data, b"gone\nrobot\n#erasures-listed\n#erased gone\n")

    assert _records(data) == [robot.job_key]
    assert found(data / "index.sqlite3", "robot") == []
    assert send(data, [robot]) == {robot.job_key: "excluded"}

    _excluded(data, b"#erasures-listed\n")

    assert len(found(data / "index.sqlite3", "robot")) == 1
    assert found(data / "index.sqlite3", "gone") == []
    assert not hosted_order_file(data).exists()


def test_an_old_client_list_still_deletes(data):
    send(data, [exported("robot")])

    _excluded(data, b"robot\n")

    assert _records(data) == []


def test_the_same_episode_id_in_two_conversations_is_served_twice(data):
    send(data, [exported("one", "ep-1"), exported("two", "ep-1")])

    assert len(found(data / "index.sqlite3", "one")) == 1
    assert len(found(data / "index.sqlite3", "two")) == 1
