"""Verify reverse navigation through the CLI against an isolated index."""

import json

from context_corpus import corpus as corpus  # noqa: PLC0414
from local_read import local_read
from write_local_note import write_local_note

from atrium.ingest.to_note_records import to_note_records
from atrium.store.write_conversation import write_conversation


class TestBacklinks:
    def test_setup_directory_is_distinct_from_sibling_file(self, corpus, capsys):
        db, _, _, index = corpus
        directory = write_local_note(db, "docs/sdk/index.md", "installation")
        sibling = write_local_note(db, "docs/sdk.md", "overview")
        body = "Después de [instalar el SDK](sdk/?lang=es#steps), ejecuta el ejemplo."
        write_local_note(db, "docs/example.md", body)
        for note in (directory, sibling):
            menu = local_read(
                index,
                capsys,
                "backlinks",
                note.record_id,
                note.source_sha256,
                "--directory",
                "docs",
                "--suggest",
            )
            if note is sibling:
                assert menu["backlinks"] == []
            else:
                assert menu["suggestions"][0]["spans"] == [
                    {"start": 0, "end": body.index(","), "reason": "setup_instruction"}
                ]

    def test_query_preserves_citation_offsets(self, corpus, capsys):
        db, _, _, index = corpus
        note = write_local_note(db, "docs/key.md", "destination")
        body = "El proceso necesita [permiso](key.md?ref=course#steps)."
        write_local_note(db, "docs/ref.md", body)
        menu = local_read(
            index,
            capsys,
            "backlinks",
            note.record_id,
            note.source_sha256,
            "--directory",
            "docs",
            "--suggest",
        )
        assert menu["suggestions"][0]["spans"] == [
            {"start": 0, "end": len(body), "reason": "requires"}
        ]

    def test_limit_and_untrusted_destination(self, corpus, capsys):
        db, _, _, index = corpus
        note = write_local_note(db, "goal.md", "destination")
        write_local_note(db, "refs/ref.md", "[[other]] " * 50 + "[[goal]]")
        args = ("backlinks", note.record_id, note.source_sha256, "--directory", "refs")
        result = local_read(index, capsys, *args)
        assert not result["backlinks"]
        assert result["warnings"] == ["link_limit_reached"]
        write_local_note(db, "goal.md", "destination", "source")
        assert local_read(index, capsys, *args, code=1)["error"]

    def test_shadow_invalidates_unchanged_selection(self, corpus, capsys):
        db, _, _, index = corpus
        target = write_local_note(db, "guide.md", "root")
        source = write_local_note(db, "notes/ref.md", "[[guide]]")
        args = (
            "backlinks",
            target.record_id,
            target.source_sha256,
            "--directory",
            "notes",
            "--source",
            source.record_id,
            source.source_sha256,
        )
        assert local_read(index, capsys, *args)["evidence"][0]["text"] == "[[guide]]"
        write_local_note(db, "notes/guide.md", "local")
        assert local_read(index, capsys, *args, code=1) == {"error": "local_evidence_unavailable"}

    def test_select_and_recheck(self, corpus, capsys):
        db, _, _, index = corpus
        target = write_local_note(db, "docs/key.md", "destination [[key]]")
        source = write_local_note(db, "docs/one.md", "unique snippet [[key|alias]] [x](key.md#id)")
        write_local_note(db, "docs/two.md", "plain key.md\n```\n[[key]]\n```")
        write_local_note(db, "docs/third.md", "[[key]]", "source")
        write_local_note(db, "docs/sub/key.md", "shadow")
        write_local_note(db, "docs/sub/other.md", "[[key]]")
        write_local_note(db, "docs2/other.md", "[[docs/key]]")
        path = "docs/foreign.md"
        rows = list(
            to_note_records({"path": path, "text": "[[key]]", "sha256": "c" * 64}, provider="other")
        )
        with db:
            write_conversation(db, path, rows)
        args = ("backlinks", target.record_id, target.source_sha256, "--directory", "docs")
        menu = local_read(index, capsys, *args)
        assert menu["backlinks"] == [
            {"path": "docs/one.md", "record_id": source.record_id, "revision": source.source_sha256}
        ]
        assert "unique snippet" not in json.dumps(menu)
        select = (*args, "--source", source.record_id, source.source_sha256)
        assert "unique snippet" in local_read(index, capsys, *select)["evidence"][0]["text"]
        write_local_note(db, "docs/one.md", "changed [[key]]")
        assert local_read(index, capsys, *select, code=1) == {"error": "local_evidence_unavailable"}
        write_local_note(db, "docs/key.md", "changed")
        assert local_read(index, capsys, *args, code=1)["error"]

    def test_directory_pages(self, corpus, capsys):
        db, _, _, index = corpus
        target = write_local_note(db, "goal.md", "destination")
        for i in range(256):
            write_local_note(db, f"refs/{i:03}.md", "nothing")
        source = write_local_note(db, "refs/last.md", "[goal](../goal.md)")
        args = ("backlinks", target.record_id, target.source_sha256, "--directory", "refs")
        select = ("--source", source.record_id, source.source_sha256)
        first = local_read(index, capsys, *args)
        assert first["next_page"] == 2 and not first["backlinks"]
        assert local_read(index, capsys, *args, *select, code=1)["error"]
        second = local_read(index, capsys, *args, "--page", "2")
        assert second["backlinks"][0]["path"] == "refs/last.md"
        assert "next_page" not in second
        for flags in (("--page", "65"), ("--directory", "../refs")):
            assert local_read(index, capsys, *args, *flags, code=1)["error"]
