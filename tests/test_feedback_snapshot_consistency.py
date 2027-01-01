"""A concurrent rebuild must not split a single report across revisions."""

from contextlib import closing
from dataclasses import replace

from atrium.feedback.check_stale_revisions import check_stale_revisions
from atrium.feedback.local_revision import local_revision
from atrium.record import Record
from atrium.store.open_store import open_store
from atrium.store.write_conversation import write_conversation


def test_feedback_snapshot_consistency(tmp_path, monkeypatch):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path))
    record = Record("a" * 64, "a", "a", "b" * 64, "fixture", "user", "PRIVATE", None, None, None, 0)
    replacement = {"replacement_record_id": record.record_id, "replacement_source_sha256": "c" * 64}
    group = {
        "record_id": record.record_id,
        "source_sha256": record.source_sha256,
        "flags": [{"corrections": [replacement]}],
    }
    with closing(open_store(tmp_path / "index.sqlite3")) as writer:
        with writer:
            write_conversation(writer, "a", [record])

        def rotate(reader, key, revision):
            result = local_revision(reader, key, revision)
            if revision == record.source_sha256:
                with writer:
                    write_conversation(writer, "a", [replace(record, source_sha256="c" * 64)])
            return result

        monkeypatch.setattr("atrium.feedback.check_stale_revisions.local_revision", rotate)
        check_stale_revisions([group])
        assert group["local_revision"]["status"] == "exact"
        assert replacement["local_replacement"]["status"] == "different"
        check_stale_revisions([group])
        assert group["local_revision"]["status"] == "different"
        assert replacement["local_replacement"]["status"] == "exact"
