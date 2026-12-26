"""A receipt covers the computer that sent it and no other."""

from atrium.server.add_key import add_key
from atrium.server.init_server import init_server
from atrium.server.note_hosted import note_hosted
from atrium.server.read_keys import read_keys
from atrium.server.receipts import Receipts
from atrium.server.server_settings import ServerSettings
from atrium.server.sync_progress import sync_progress


def test_the_most_advanced_computer_does_not_hide_the_others(tmp_path):
    data = tmp_path / "server"
    settings = ServerSettings("a" * 32, "https://memory.example.org", 8765, None, words_only=True)
    init_server(data, settings)
    add_key(data, "laptop", frozenset({"sync"}), source=False)
    note_hosted(data, [str(i) * 32 for i in range(10)])
    positions = {key.name: (8 if key.source else 10) for key in read_keys(data).values()}
    for key in read_keys(data).values():
        Receipts(data).received(key.key_id, positions[key.name])

    report = sync_progress(data)

    assert report["unacknowledged"] == 2
    assert report["unacknowledged_by_source"] == 2
    assert sorted(report["computers"].values()) == [0, 2]
