"""A service may reuse retirement decisions only for the same note generation."""

from contextlib import closing

from atrium.record import Record
from atrium.store.open_store import open_store
from atrium.store.write_conversation import write_conversation


def test_cache_follows_committed_note_changes_and_distinguishes_indexes(tmp_path):
    from atrium.context.retirement_cache import RetirementCache

    cache = RetirementCache()
    with (
        closing(open_store(tmp_path / "one")) as first,
        closing(open_store(tmp_path / "two")) as second,
    ):
        scans = []
        first.set_trace_callback(lambda sql: scans.append(sql) if "%retired:%" in sql else None)
        assert cache.read(first) == []
        assert cache.read(first) == []
        assert len(scans) == 1
        for term in ("one", "two"):
            text = f"retired:\n  terms: [{term}]\n  since: 2026-01-01\n"
            record = Record("note", "n", "page", "hash", "brain", "note", text, None, None, None, 0)
            with first:
                write_conversation(first, "page", [record])
            assert cache.read(first)[0].terms == (term,)
            assert cache.read(first)[0].terms == (term,)
        assert len(scans) == 3
        assert cache.read(second) == []
        assert cache.read(first)[0].terms == ("two",)
        with first:
            write_conversation(first, "page", [])
        assert cache.read(first) == []
