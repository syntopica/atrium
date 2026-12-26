"""One context request reads one snapshot of the index, and always releases it."""

import time
from contextlib import closing

import numpy as np
from context_corpus import corpus as corpus  # noqa: PLC0414 -- explicit pytest fixture export
from load_test_sql import load_test_sql

from atrium.context.retrieve_context import retrieve_context
from atrium.store.open_store import open_store
from atrium.store.write_conversation import write_conversation


def test_a_write_between_two_passes_is_not_seen(corpus):
    writer, project, state, index = corpus
    with writer:
        rows = writer.execute(load_test_sql("context/select_server_a_access_record_ids")).fetchall()
        writer.executemany(
            load_test_sql("insert_vector"),
            [(row[0], np.array([1.0, 0.0], np.float32).tobytes()) for row in rows],
        )

    class _Writes:
        def embed(self, texts):
            with writer:
                write_conversation(writer, "history", [])
                write_conversation(writer, "duplicate", [])
            return np.array([[1.0, 0.0]], np.float32)

    with closing(open_store(index, read_only=True)) as reader:
        result = retrieve_context(
            reader, "documented account", project=project, state=state, embedder=_Writes()
        )
        assert any("documented account" in item["text"] for item in result["evidence"])
        assert not reader.in_transaction


def test_the_snapshot_is_released_on_deadline_and_left_to_its_owner(corpus):
    _, project, state, index = corpus
    with closing(open_store(index, read_only=True)) as reader:
        retrieve_context(
            reader,
            "mail",
            project=project,
            state=state,
            lane="words",
            deadline=time.monotonic() - 1,
        )
        assert not reader.in_transaction
        reader.execute(load_test_sql("begin"))
        retrieve_context(reader, "mail", project=project, state=state, lane="words")
        assert reader.in_transaction
