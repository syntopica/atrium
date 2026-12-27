"""A receipt covers the computer that sent it and no other."""

import json

from atrium.server.add_key import add_key
from atrium.server.init_server import init_server
from atrium.server.note_hosted import note_hosted
from atrium.server.read_keys import read_keys
from atrium.server.receipts import Receipts
from atrium.server.server_settings import ServerSettings
from atrium.server.sync_progress import sync_progress
from atrium.server.sync_warnings import sync_warnings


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


def test_an_answer_says_that_the_last_sync_is_old(tmp_path):
    data = tmp_path / "server"
    init_server(
        data, ServerSettings("a" * 32, "https://memory.example.org", 8765, None, words_only=True)
    )
    assert sync_warnings(data) == []
    key = next(iter(read_keys(data).values())).key_id
    Receipts(data).received(key, 0)
    assert sync_warnings(data) == []
    receipt = data / "receipts" / f"{key}.json"
    receipt.write_text(json.dumps({"last_sync": "2026-10-01T00:00:00+00:00", "received": 0}))
    assert sync_warnings(data) == ["hosted_sync_stale"]
    receipt.write_text("[]")
    assert sync_warnings(data) == ["hosted_sync_unknown"]
