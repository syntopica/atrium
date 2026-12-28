"""A failed server and an incompatible local index must yield an honest route."""

from contextlib import closing

import pytest
from load_test_sql import load_test_sql

from atrium.commands.run_search import run_search
from atrium.store.open_store import open_store
from atrium.sync.sync_error import SyncError


@pytest.mark.parametrize("stamp", [None, "delete_build_metadata", "age_pipeline_stamp"])
def test_hosted_outage_with_unusable_local_build(tmp_path, monkeypatch, capsys, stamp):
    index = tmp_path / "index.sqlite3"
    if stamp is None:
        index.touch()  # Legacy SQLite file without a build table.
    else:
        with closing(open_store(index)) as connection, connection:
            connection.execute(load_test_sql(f"build_stamp/{stamp}"))

    def offline(*args):
        raise SyncError("server unavailable")

    monkeypatch.setattr("atrium.commands.run_search.hosted_search_hits", offline)
    assert run_search(index, "private question", 4, "auto") == 1
    result = capsys.readouterr()
    assert not result.out
    assert "configured_reader=hosted" in result.err
    assert "fallback_reason=hosted_unavailable" in result.err
    assert "served_by=unavailable" in result.err
    assert "local_index_present=True" in result.err
    assert "local index unavailable" in result.err
    for private in ("pipeline", "older", "build_metadata", str(index), "private question"):
        assert private not in result.err


def test_unrelated_runtime_errors_still_propagate(tmp_path, monkeypatch):
    def unexpected(index):
        raise RuntimeError("unrelated failure")

    monkeypatch.setattr("atrium.commands.run_search.open_admitted_store", unexpected)
    with pytest.raises(RuntimeError, match="unrelated failure"):
        run_search(tmp_path / "index.sqlite3", "question", 4, "words")
