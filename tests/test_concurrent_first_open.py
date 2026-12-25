"""Two processes may make the first open of an index at the same moment."""

import sqlite3
import threading
from pathlib import Path

import pytest

from atrium.store.open_store import open_store
from atrium.store.schema import SCHEMA


@pytest.mark.parametrize("state", ["absent", "schema without a stamp"])
def test_two_first_opens_of_a_new_index_both_succeed(state: str, tmp_path: Path) -> None:
    failures: list[str] = []

    def first_open(path: Path, barrier: threading.Barrier) -> None:
        barrier.wait()
        try:
            open_store(path).close()
        except Exception as error:
            failures.append(str(error))

    for trial in range(200):
        barrier = threading.Barrier(2)
        path = tmp_path / f"{trial}.db"
        if state != "absent":
            # The second open arrives between the schema and the stamp.
            connection = sqlite3.connect(path)
            connection.execute("PRAGMA journal_mode = WAL")
            connection.executescript(SCHEMA)
            connection.close()
        threads = [threading.Thread(target=first_open, args=(path, barrier)) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

    assert failures == []
