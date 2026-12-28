"""Loss of a unique input must fail recovery even when SQLite still answers."""

import json

import pytest
from authority_corpus import dump
from hosted_memory import remembered, seeded, session_key
from rebuild_recovery_source import rebuild_recovery_source
from recovery_backup import recovery_backup_fixture  # noqa: F401
from server_memory import PROJECT, found
from sync_computer_fixture import sync_computer_fixture  # noqa: F401
from sync_environment_fixture import sync_environment_fixture  # noqa: F401
from sync_server_fixture import sync_server_fixture  # noqa: F401
from verify_recovery_inputs import verify_recovery_inputs

from atrium.commands.run_ingest_synthesis import run_ingest_synthesis
from atrium.review.review_ledger_file import review_ledger_file
from atrium.server.apply_reviews import apply_reviews
from atrium.server.hosted_since import hosted_since
from atrium.server.rebuild_index import rebuild_index
from atrium.server.sync_progress import sync_progress
from atrium.sync.connect import connect
from atrium.sync.run_sync_pass import run_sync_pass
from atrium.sync.server_request import server_request


class TestMemoryRecovery:
    def test_both_indexes_from_independent_inputs(self, recovery_backup):
        root, inputs, source, hosted, receipts = recovery_backup
        verify_recovery_inputs(root, inputs)
        assert not list(root.rglob("*.sqlite3*"))
        index = rebuild_recovery_source(root)
        assert rebuild_index(root / "server") == 0
        remote = root / "server/index.sqlite3"
        assert dump(index) == source
        assert dump(remote) == hosted
        assert source["generation"] == [("generation-one",)]
        assert source["supersessions"]
        assert found(index, "spare room") and not found(remote, "spare room")
        assert found(remote, "lantern") and not found(index, "lantern")
        for store in (index, remote):
            assert [row[2] for row in found(store, "storeroom")] == [PROJECT]
            assert found(store, "side door") and found(store, "now green")
            assert [row[0] for row in found(store, "kettle")] == ["synthesis"]
            assert [row[0] for row in found(store, "paint")] == ["unreviewed"]
            for word in ("ladder", "hidden", "alternate"):
                assert not found(store, word)
        assert sync_progress(root / "server") == receipts
        assert receipts["unacknowledged_by_source"] == 1
        cursor = json.loads((root / "state/sync/state.json").read_bytes())["hosted_after"]
        assert cursor == 3
        last, pending = hosted_since(root / "server", cursor)
        assert last == 4
        assert [item["record"]["output"]["summary"] for item in pending] == [
            "The lantern is on the wall."
        ]
        verify_recovery_inputs(root, inputs)
        total = sum(size for size, _digest in inputs.values())
        print(f"Verified {len(inputs)} synthetic recovery inputs ({total} bytes)")

    def test_only_the_delivered_memories_can_return_from_the_source(self, recovery_backup, server):
        root, inputs, *_ = recovery_backup
        verify_recovery_inputs(root, inputs)
        index = rebuild_recovery_source(root)
        state = root / "state"
        connect(state, server.url, server.key, {"brain": root / "notes"})
        assert not run_sync_pass(state, index, full=True).refused
        apply_reviews(server.data)
        remote = server.data / "index.sqlite3"
        for word in ("kettle", "paint", "side door"):
            assert found(remote, word) == found(index, word)
        for word in ("ladder", "spare room", "lantern"):
            assert not found(remote, word)

    def test_each_omitted_input_is_identified(self, recovery_backup):
        root, inputs, *_ = recovery_backup
        for path in inputs:
            omitted = (root / path).rename(root / "omitted")
            with pytest.raises(AssertionError) as error:
                verify_recovery_inputs(root, inputs)
            assert str(path) in str(error.value)
            omitted.rename(root / path)

    def test_a_healthy_index_cannot_prove_a_withdrawal_survived(self, recovery_backup):
        root, inputs, *_ = recovery_backup
        index = root / "state/index.sqlite3"
        assert run_ingest_synthesis(index) == 0
        assert not found(index, "ladder")
        expected = dump(index)
        ledger = review_ledger_file()
        events = ledger.read_bytes().splitlines(keepends=True)
        assert json.loads(events[-1])["event"] == "withdraw"
        ledger.write_bytes(b"".join(events[:-1]))
        assert dump(index) == expected
        with pytest.raises(AssertionError, match=r"state/review/ledger\.jsonl"):
            verify_recovery_inputs(root, inputs)
        assert run_ingest_synthesis(index) == 0
        assert [row[0] for row in found(index, "ladder")] == ["synthesis"]

    @pytest.mark.parametrize("delivered", [False, True], ids=["before-receipt", "lost-reply"])
    def test_interrupted_receipt_replays_once(self, computer, server, monkeypatch, delivered):
        seeded(computer, server)
        saved = remembered(server, session_key(server))

        def interrupted(connection, method, path):
            if path != "/sync/hosted?after=1":
                return server_request(connection, method, path)
            if delivered:
                server_request(connection, method, path)
            raise OSError("interrupted receipt")

        with monkeypatch.context() as patch:
            patch.setattr("atrium.sync.receive_hosted.server_request", interrupted)
            with pytest.raises(OSError, match="interrupted receipt"):
                computer.sync()
        assert json.loads(computer.saved())["hosted_after"] == 1
        assert sync_progress(server.data)["unacknowledged_by_source"] == int(not delivered)
        computer.index.unlink()
        assert run_ingest_synthesis(computer.index) == 0
        assert [row[4] for row in found(computer.index, "kettle")] == [saved["record_id"]]
        assert computer.sync().received == 0
        assert computer.sync(full=True).received == 0
        assert sync_progress(server.data)["unacknowledged_by_source"] == 0
        assert [row[4] for row in found(computer.index, "kettle")] == [saved["record_id"]]
