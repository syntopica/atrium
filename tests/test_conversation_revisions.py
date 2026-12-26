"""Revisions let an unchanged conversation skip its read-back, and keep automation out.

The synthesis lane runs codex in a temporary directory, and every such run was
archived and indexed as if it were work: 43,085 of 54,026 conversations on
2026-10-11. The ingest now refuses them, the synthesis ingest drops what was
synthesized from them, and an index built before the rule is cleaned by the next
full ingest.
"""

from archived_conversation import archived_conversation as _conversation
from conversation_revision import conversation_revision as _revision
from count_conversation_records import count_conversation_records as _count
from count_vectors import count_vectors as _vectors
from load_test_sql import load_test_sql
from long_summary import LONG
from revision_paths import revision_paths as _state
from revision_synthesis import revision_synthesis as _synthesis
from write_conversation_archive import write_conversation_archive as _write_archive

from atrium.cli import main
from atrium.store.open_store import open_store
from atrium.store.revisions_backfilled import revisions_backfilled
from atrium.synthesize.write_record import write_record


def _embed_everything(index):
    connection = open_store(index)
    try:
        with connection:
            for conversation_id in ("keep", "synthesis/keep"):
                ids = connection.execute(
                    load_test_sql("revisions/select_record_ids"), (conversation_id,)
                ).fetchall()
                for (record_id,) in ids:
                    connection.execute(load_test_sql("insert_vector"), (record_id, b"\0" * 8))
    finally:
        connection.close()


def test_an_unchanged_conversation_is_skipped_and_keeps_its_vectors(tmp_path, monkeypatch):
    _state_dir, index, archive = _state(tmp_path, monkeypatch)
    _write_archive(archive, [_conversation("keep"), _conversation("edit")])
    assert main(["--index", str(index), "ingest", str(archive)]) == 0
    _embed_everything(index)
    before = _vectors(index)
    _write_archive(archive, [_conversation("keep"), _conversation("edit", LONG + " corrected")])
    assert main(["--index", str(index), "ingest", str(archive)]) == 0
    assert _vectors(index) == before
    assert _count(index, "edit") == 1
    assert _revision(index, "keep")[0] == "indexed"


def test_a_corrected_conversation_is_rewritten(tmp_path, monkeypatch, capsys):
    _state_dir, index, archive = _state(tmp_path, monkeypatch)
    _write_archive(archive, [_conversation("edit")])
    main(["--index", str(index), "ingest", str(archive)])
    _write_archive(archive, [_conversation("edit", LONG + " corrected")])
    capsys.readouterr()
    main(["--index", str(index), "ingest", str(archive)])
    assert "1 records written" in capsys.readouterr().out


def test_an_empty_conversation_is_recorded_as_empty(tmp_path, monkeypatch):
    _state_dir, index, archive = _state(tmp_path, monkeypatch)
    _write_archive(archive, [_conversation("blank", text="")])
    main(["--index", str(index), "ingest", str(archive)])
    assert _revision(index, "blank")[0] == "empty"


def test_a_full_sweep_drops_rows_and_revision_and_a_partial_one_keeps_both(tmp_path, monkeypatch):
    _state_dir, index, archive = _state(tmp_path, monkeypatch)
    _write_archive(archive, [_conversation("gone"), _conversation("stays")])
    main(["--index", str(index), "ingest", str(archive)])
    _write_archive(archive, [_conversation("stays")])
    main(["--index", str(index), "ingest", "--partial", str(archive)])
    assert _count(index, "gone") == 1
    assert _revision(index, "gone") is not None
    main(["--index", str(index), "ingest", str(archive)])
    assert _count(index, "gone") == 0
    assert _revision(index, "gone") is None


def test_only_a_full_ingest_marks_the_revisions_complete(tmp_path, monkeypatch):
    _state_dir, index, archive = _state(tmp_path, monkeypatch)
    _write_archive(archive, [_conversation("one")])
    main(["--index", str(index), "ingest", "--partial", str(archive)])
    connection = open_store(index)
    assert not revisions_backfilled(connection)
    connection.close()
    main(["--index", str(index), "ingest", str(archive)])
    connection = open_store(index)
    assert revisions_backfilled(connection)
    connection.close()


def test_an_id_rewritten_by_another_provider_is_not_skipped(tmp_path, monkeypatch):
    """Rows are keyed by conversation id alone; a stale revision must not vouch for them."""
    _state_dir, index, archive = _state(tmp_path, monkeypatch)
    _write_archive(archive, [_conversation("x", source="claude-code")])
    main(["--index", str(index), "ingest", str(archive)])
    _write_archive(
        archive,
        [
            _conversation("y", source="claude-code"),
            _conversation("x", text=LONG + " from pi", source="pi"),
            _conversation("x", source="claude-code"),
        ],
    )
    main(["--index", str(index), "ingest", "--partial", str(archive)])
    connection = open_store(index, read_only=True)
    try:
        (text,) = connection.execute(load_test_sql("revisions/select_text"), ("x",)).fetchone()
    finally:
        connection.close()
    assert text == LONG


def test_a_source_with_no_workspace_is_not_given_the_registrys(tmp_path, monkeypatch):
    state, index, archive = _state(tmp_path, monkeypatch)
    _write_archive(archive, [_conversation("bare", workspace=None)])
    main(["--index", str(index), "ingest", str(archive)])
    record = dict(_synthesis("bare"), workspace="/Users/u/p/elsewhere")
    write_record(state / "synthesis", record["job_key"], record)
    main(["ingest-synthesis"])
    connection = open_store(index, read_only=True)
    try:
        (workspace,) = connection.execute(
            load_test_sql("revisions/select_workspace"), ("synthesis/bare",)
        ).fetchone()
    finally:
        connection.close()
    assert workspace is None


def test_a_conversation_erased_upstream_loses_its_rows_and_vectors(tmp_path, monkeypatch):
    """A full ingest after a generation change is what propagates an erasure."""
    _state_dir, index, archive = _state(tmp_path, monkeypatch)
    _write_archive(archive, [_conversation("keep"), _conversation("erased")])
    main(["--index", str(index), "ingest", str(archive)])
    connection = open_store(index)
    with connection:
        for conversation_id in ("keep", "erased"):
            for (record_id,) in connection.execute(
                load_test_sql("revisions/select_record_ids"), (conversation_id,)
            ).fetchall():
                connection.execute(load_test_sql("insert_vector"), (record_id, b"\0" * 8))
    connection.close()
    assert _vectors(index) == 2
    _write_archive(archive, [_conversation("keep")])
    main(["--index", str(index), "ingest", str(archive)])
    assert _count(index, "erased") == 0
    assert _revision(index, "erased") is None
    assert _vectors(index) == 1


def test_absence_alone_does_not_retract_a_synthesis(tmp_path, monkeypatch):
    """By design: a session record exists before its conversation is archived, so a
    missing raw conversation does not mean an erased one. Only `atrium erase` with
    scribe's applied plan removes the synthesis (tests/test_scribe_erasure_effects.py)."""
    state, index, archive = _state(tmp_path, monkeypatch)
    _write_archive(archive, [_conversation("erased")])
    main(["--index", str(index), "ingest", str(archive)])
    record = _synthesis("erased")
    write_record(state / "synthesis", record["job_key"], record)
    _write_archive(archive, [_conversation("keep")])
    main(["--index", str(index), "ingest", str(archive)])
    main(["ingest-synthesis"])
    assert _count(index, "erased") == 0
    assert _count(index, "synthesis/erased") == 1
