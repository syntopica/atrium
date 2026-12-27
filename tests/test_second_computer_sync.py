"""A computer that is not the source sends only what the server lacks."""

from server_memory import exported, found
from sync_computer_fixture import sync_computer_fixture  # noqa: F401
from sync_environment_fixture import sync_environment_fixture  # noqa: F401
from sync_memory import Computer
from sync_server_fixture import sync_server_fixture  # noqa: F401

from atrium.server.add_key import add_key


def test_a_second_computer_uploads_only_what_the_server_lacks(
    computer, server, tmp_path, monkeypatch
):
    computer.records(exported("shared"), exported("differs", summary="the source text"))
    computer.sync()
    two = Computer(tmp_path / "two", monkeypatch)
    two.connect(server, add_key(server.data, "two", frozenset({"sync"})))
    two.records(exported("shared"), exported("differs", summary="another text"))
    server.requests.clear()

    # What the server has, or this key may not replace, is settled without its text.
    assert two.sync().sent == 0
    assert server.posts("/sync/records") == 0
    server.requests.clear()
    assert two.sync().sent == 0
    assert server.posts("/sync/have") == 0

    two.records(exported("own", summary="a walnut desk"))

    assert two.sync().sent == 1
    index = server.data / "index.sqlite3"
    assert len(found(index, "walnut")) == 1
    assert found(index, "the source text") and not found(index, "another text")
