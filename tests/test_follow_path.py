"""Revalidate every requested edge in one read snapshot."""

import json

from context_corpus import corpus as corpus  # noqa: PLC0414
from local_read import local_read
from write_local_note import write_local_note


class TestFollowPath:
    def test_paged_path(self, corpus, capsys):
        db, _, _, index = corpus
        root = write_local_note(db, "start.md", "[[long]] [[middle]]")
        write_local_note(db, "long.md", "\n".join(f"# Part {i}\n\nbody" for i in range(50)))
        middle = write_local_note(db, "middle.md", "hidden middle [[last]]")
        last = write_local_note(db, "last.md", "only destination")
        args = (
            "follow",
            root.record_id,
            root.source_sha256,
            "--via",
            middle.record_id,
            middle.source_sha256,
        )
        menu = local_read(index, capsys, *args, "2")
        assert [x["path"] for x in menu["links"]] == ["last.md"]
        target = ("--target", last.record_id, last.source_sha256)
        result = local_read(index, capsys, *args, "2", *target)
        assert [x["text"] for x in result["evidence"]] == ["only destination"]
        assert "hidden middle" not in json.dumps(result)
        assert result["via"] == [
            {"record_id": middle.record_id, "revision": middle.source_sha256, "page": 2}
        ]
        assert local_read(index, capsys, *args, "1", *target, code=1).get("error")
        write_local_note(db, "middle.md", "new revision [[last]]")
        assert local_read(index, capsys, *args, "2", *target, code=1) == {
            "error": "local_evidence_unavailable"
        }

    def test_path_rejects_cycles_and_foreign_edges(self, corpus, capsys):
        db, _, _, index = corpus
        root = write_local_note(db, "root.md", "[[middle]] [[outside]]")
        middle = write_local_note(db, "middle.md", "[[root]] [[child]]")
        child = write_local_note(db, "child.md", "[[middle]] [[leaf]]")
        outside = write_local_note(db, "outside.md", "[[child]]", "source")
        leaf = write_local_note(db, "leaf.md", "end")
        args = ("follow", root.record_id, root.source_sha256)

        def via(note):
            return ("--via", note.record_id, note.source_sha256, "1")

        route = (*via(middle), *via(child))
        result = local_read(
            index, capsys, *args, *route, "--target", leaf.record_id, leaf.source_sha256
        )
        assert result["evidence"][0]["text"] == "end"
        for invalid in (
            via(outside),
            via(child),
            (*route, *via(middle)),
            (*route, "--target", middle.record_id, middle.source_sha256),
        ):
            assert local_read(index, capsys, *args, *invalid, code=1) == {
                "error": "local_evidence_unavailable"
            }

    def test_depth_limit(self, corpus, capsys):
        db, _, _, index = corpus
        notes = [write_local_note(db, f"step{i}.md", f"[[step{i + 1}]]") for i in range(6)]
        args = ["follow", notes[0].record_id, notes[0].source_sha256]
        for note in notes[1:4]:
            args.extend(["--via", note.record_id, note.source_sha256, "1"])
        assert local_read(index, capsys, *args)["links"][0]["path"] == "step4.md"
        args.extend(["--via", notes[4].record_id, notes[4].source_sha256, "1"])
        assert local_read(index, capsys, *args, code=1) == {"error": "local_evidence_unavailable"}
