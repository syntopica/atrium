"""Take an independent, offline copy of the synthetic recovery inputs only."""

from pathlib import Path
from shutil import copy2
from tempfile import TemporaryDirectory

import pytest
from authority_corpus import dump
from recovery_inventory import recovery_inventory
from seed_recovery_hosted import seed_recovery_hosted
from seed_recovery_source import seed_recovery_source
from sync_memory import Computer, Server

from atrium.server.apply_reviews import apply_reviews
from atrium.server.sync_progress import sync_progress


@pytest.fixture(name="recovery_backup")
def recovery_backup_fixture(tmp_path, monkeypatch):
    restored = tmp_path / "restored"
    (restored / "server").mkdir(mode=0o700, parents=True)
    with TemporaryDirectory(dir=tmp_path) as directory:
        original = Path(directory)
        computer = Computer(original, monkeypatch)
        seed_recovery_source(computer)
        server = Server(original / "server", server_id="2" * 32)
        try:
            seed_recovery_hosted(computer, server)
        finally:
            server.stop()
        assert not server.thread.is_alive()
        apply_reviews(server.data)
        inputs = recovery_inventory(original)
        source = dump(computer.index)
        hosted = dump(server.data / "index.sqlite3")
        receipts = sync_progress(server.data)
        for path in inputs:
            (restored / path).parent.mkdir(parents=True, exist_ok=True)
            copy2(original / path, restored / path)
    assert not original.exists()
    monkeypatch.setenv("ATRIUM_STATE", str(restored / "state"))
    return restored, inputs, source, hosted, receipts
