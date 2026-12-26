"""An erasure reaches the disk before the journal that owes it is removed."""

import os
from pathlib import Path

from atrium.erase.erasure_journal_file import erasure_journal_file
from atrium.erase.finish_erasure import finish_erasure


def test_rewrites_and_removals_are_synced_before_the_journal_goes(tmp_path, monkeypatch):
    registry = tmp_path / "synthesis"
    curation = tmp_path / "curation"
    for directory in (registry / "records", registry / "partials", curation / "proposals" / "run"):
        directory.mkdir(parents=True)
    (registry / "records" / "job.json").write_text('{"conversation_id": "gone"}')
    (registry / "partials" / "part").write_text("text")
    (curation / "proposals" / "run" / "review.md").write_text("gone")
    (curation / "pairs.jsonl").write_text('"gone"\n"kept"\n')
    (curation / "candidate-ids.jsonl").write_text('"gone"\n"kept"\n')
    (curation / "candidates.f32").write_bytes(bytes(1536 * 2))

    events = []
    fsync, unlink = os.fsync, Path.unlink

    def synced(descriptor):
        events.append(os.fstat(descriptor).st_ino)
        fsync(descriptor)

    def unlinked(path, missing_ok=False):
        events.append(path)
        unlink(path, missing_ok=missing_ok)

    monkeypatch.setattr(os, "fsync", synced)
    monkeypatch.setattr(Path, "unlink", unlinked)
    finish_erasure(tmp_path / "index.sqlite3", tmp_path, registry, "g", {"gone"})

    journal = erasure_journal_file(tmp_path, "g")
    removal = events.index(journal)
    owed = [
        registry / "records",
        registry / "partials",
        curation,
        curation / "proposals",
        curation / "pairs.jsonl",
        curation / "candidate-ids.jsonl",
        curation / "candidates.f32",
    ]
    assert not [path for path in owed if path.stat().st_ino not in events[:removal]]
    assert tmp_path.stat().st_ino in events[removal:]
