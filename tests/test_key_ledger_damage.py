"""Access decisions survive an interrupted ledger write."""

import pytest

from atrium.cli import main
from atrium.server.add_key import add_key
from atrium.server.read_keys import read_keys
from atrium.server.revoke_key import revoke_key


def test_revocation_without_newline_survives_next_append(tmp_path):
    add_key(tmp_path, "first", frozenset({"read"}))
    revoke_key(tmp_path, "first")
    ledger = tmp_path / "keys.jsonl"
    ledger.write_bytes(ledger.read_bytes()[:-1])
    assert not read_keys(tmp_path)
    add_key(tmp_path, "second", frozenset({"read"}))
    assert [key.name for key in read_keys(tmp_path).values()] == ["second"]
    assert len(ledger.read_bytes().splitlines()) == 3


@pytest.mark.parametrize("tail", [b"{", b"\xff", b"{}", b'{"event":"revoke","name":"wrong"}'])
@pytest.mark.parametrize(
    "args", [["list"], ["add", "next", "--allow", "read"], ["revoke", "source"]]
)
def test_key_commands_refuse_damage_without_appending(tmp_path, capsys, tail, args):
    tmp_path = tmp_path / "data"
    assert (
        main(
            [
                "server",
                "init",
                "--url",
                "https://memory.example.com",
                "--port",
                "8765",
                "--data",
                str(tmp_path),
                "--words-only",
            ]
        )
        == 0
    )
    capsys.readouterr()
    ledger = tmp_path / "keys.jsonl"
    damaged = ledger.read_bytes() + tail
    ledger.write_bytes(damaged)
    assert main(["server", "key", *args, "--data", str(tmp_path)]) == 1
    output = capsys.readouterr()
    assert not output.out
    assert "keys.jsonl line 2" in output.err
    assert "repeat" in output.err
    assert ledger.read_bytes() == damaged
