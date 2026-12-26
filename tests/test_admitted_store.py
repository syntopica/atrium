"""No reader serves an index that still holds an erased conversation."""

import shutil

import pytest
from authority_corpus import conversation, ingest, synthesis, write_archive

from atrium.cli import main
from atrium.context.context_from_index import context_from_index
from atrium.erase.remember_erased import remember_erased
from atrium.store.erasure_unfinished_error import ErasureUnfinishedError
from atrium.store.open_admitted_store import open_admitted_store
from atrium.sync.open_served_index import open_served_index
from atrium.sync.sync_error import SyncError
from atrium.synthesize.default_registry import default_registry
from atrium.synthesize.write_record import write_record


@pytest.fixture
def paths(tmp_path, monkeypatch):
    state = tmp_path / "state"
    state.mkdir()
    monkeypatch.setenv("ATRIUM_STATE", str(state))
    archive = tmp_path / "archive.jsonl"
    write_archive(archive, [conversation("c"), conversation("d")])
    index = state / "index.sqlite3"
    assert ingest(index, archive) == 0
    for one in ("c", "d"):
        record = synthesis(one)
        write_record(default_registry(), record["job_key"], record)
    assert main(["--index", str(index), "ingest-synthesis"]) == 0
    return state, index, archive


def test_every_reader_stays_closed_until_the_rows_are_gone(paths):
    state, index, archive = paths
    open_admitted_store(index).close()
    older = state / "older.sqlite3"
    shutil.copyfile(index, older)
    # What an erasure leaves when it dies after recording its intent.
    remember_erased(state, ["c"])
    with pytest.raises(ErasureUnfinishedError):
        open_admitted_store(index)
    with pytest.raises(ErasureUnfinishedError):
        main(["--index", str(index), "search", "durable"])
    with pytest.raises(SyncError, match="erase --apply"):
        open_served_index(index)
    answer = context_from_index(index, "durable decision", lane="words")
    assert answer["warnings"] == ["erasure_unfinished"]
    assert answer["index_status"] == "unavailable"
    assert "durable" not in str({**answer, "query": ""})

    # The raw rows alone are not enough: the synthesis repeats their text.
    assert ingest(index, archive) == 0
    with pytest.raises(ErasureUnfinishedError):
        open_admitted_store(index)
    assert main(["--index", str(index), "ingest-synthesis"]) == 0
    open_admitted_store(index).close()
    assert context_from_index(index, "durable decision", lane="words")["index_status"] == "ready"

    # An index put back from before the erasure is closed again.
    with pytest.raises(ErasureUnfinishedError):
        open_admitted_store(older)
