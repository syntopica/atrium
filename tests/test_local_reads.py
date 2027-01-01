"""Integration checks with a real local index and CLI."""

import json
from datetime import UTC, datetime

import pytest
from context_corpus import corpus as corpus  # noqa: PLC0414
from local_read import local_read
from review_row import review_row
from write_local_note import write_local_note

from atrium.context.retrieve_context import retrieve_context
from atrium.reviewed.select_review import select_review


class TestLocalReads:
    def test_scope_and_time(self):
        now = datetime(2026, 1, 1, tzinfo=UTC)
        local = review_row("here")
        default = review_row("*")

        def select(*rows):
            return select_review([default, *rows], "here", "preference", now)

        assert select(local) == local
        assert select(review_row("elsewhere")) == default
        assert select(local, local) is None
        assert select(dict(local, effective=None)) is None
        assert select(dict(local, reviewed=False)) is None
        for field in ("expires", "withdrawn"):
            assert select(dict(local, **{field: now.isoformat()})) == default
        for field in ("effective", "observed"):
            assert select(dict(local, **{field: "2027-01-01T00:00:00Z"})) == default
        with pytest.raises(ValueError):
            select(dict(local, effective="2020-01-01"))

    def test_reviewed(self, corpus, capsys):
        db, project, _state, index = corpus
        row = review_row(project)
        note = "reviews/routing.md"

        def read(entries, kind="preference", role="note", code=0):
            write_local_note(
                db, note, json.dumps({"kind": kind, "topic": "routing", "entries": entries}), role
            )
            return local_read(
                index,
                capsys,
                "reviewed",
                kind,
                "routing",
                "--note",
                note,
                "--project",
                str(project),
                code=code,
            )

        assert read([row])["review"]["evidence"]["choice"]["text"] == "Server-a"
        assert read([row, row])["review"] is None
        assert read([dict(row, project="elsewhere")])["review"] is None
        assert read([row], role="source", code=1).get("error")
        for change in (
            {"record_id": "other"},
            {"record_id": "injection"},
            {"record_id": "duplicate"},
            {"end": True},
            {"start": -1},
            {"end": 200},
            {"revision": "b" * 64},
        ):
            assert read([dict(row, choice={**row["choice"], **change})], code=1) == {
                "error": "local_evidence_unavailable"
            }
        span = row.pop("choice")
        trial = dict(
            row,
            success=span,
            failure=dict(span, record_id="duplicate", start=9, end=13),
            check=dict(span, start=14, end=21),
        )
        assert read([trial], "procedure")["review"]["evidence"]["failure"]["text"] == "mail"
        stopped = dict(trial, stop=dict(span, start=22, end=26))
        assert read([stopped], "procedure")["review"]["evidence"]["stop"]["text"] == "uses"
        assert read([dict(trial, stop=span)], "procedure", code=1).get("error")
        assert read([dict(trial, stop=dict(span, record_id="other"))], "procedure", code=1).get(
            "error"
        )
        assert read([dict(trial, failure=span)], "procedure")["review"] is None
        assert read([dict(trial, project="*")], "procedure")["review"] is None
        assert read(
            [dict(trial, check=dict(span, record_id="injection"))], "procedure", code=1
        ).get("error")

    def test_direct_only(self, corpus, capsys):
        db, project, state, index = corpus
        write_local_note(db, "outside.md", "never follow", "source")
        root = write_local_note(
            db, "hub.md", "[[outside]] [[hub]] [[projects/server-a/access]] [[https://example.org]]"
        )
        args = ("follow", root.record_id, root.source_sha256)

        def normal():
            return retrieve_context(
                db, "routing", lane="words", state=state, workspace=str(project)
            )["evidence"]

        before = normal()
        menu = local_read(index, capsys, *args)
        (item,) = menu["links"]
        assert item["path"] == "projects/server-a/access.md"
        assert "text" not in item
        target = ("--target", item["record_id"], item["revision"])
        (hit,) = local_read(index, capsys, *args, *target)["evidence"]
        assert hit["parent_record_id"] == root.record_id
        assert "Mail routing" in hit["text"]
        assert normal() == before
        wrong = write_local_note(db, "unrelated.md", "unrelated")
        assert local_read(
            index, capsys, *args, "--target", wrong.record_id, wrong.source_sha256, code=1
        ).get("error")
        write_local_note(db, item["path"], "changed")
        assert local_read(index, capsys, *args, *target, code=1).get("error")
        write_local_note(db, "hub.md", "changed")
        assert local_read(index, capsys, *args, code=1).get("error")

    def test_seven_siblings(self, corpus, capsys):
        db, _, _, index = corpus
        root = write_local_note(db, "menu.md", " ".join(f"[[page{i}]]" for i in range(7)))
        for i in range(7):
            write_local_note(db, f"page{i}.md", f"destination {i}")
        args = ("follow", root.record_id, root.source_sha256)
        menu = local_read(index, capsys, *args)["links"]
        assert len(menu) == 7
        for i, link in enumerate(menu):
            result = local_read(
                index, capsys, *args, "--target", link["record_id"], link["revision"]
            )
            assert [item["text"] for item in result["evidence"]] == [f"destination {i}"]

    def test_global_and_unresolved_override(self, corpus, capsys):
        db, project, _, index = corpus
        choice = write_local_note(db, "policy.md", "Use the shared choice")
        fallback = review_row("*")
        fallback["choice"].update(record_id=choice.record_id, revision=choice.source_sha256)
        note = "reviews/global.md"
        local = review_row(project)

        def resolve(row, code=0):
            write_local_note(
                db,
                note,
                json.dumps({"kind": "preference", "topic": "policy", "entries": [fallback, row]}),
            )
            return local_read(
                index,
                capsys,
                "reviewed",
                "preference",
                "policy",
                "--project",
                str(project),
                "--note",
                note,
                code=code,
            )

        assert resolve(local)["review"]["scope"] == "project"
        assert resolve(dict(local, effective=None))["review"] is None
        assert resolve(dict(local, withdrawn="2021-01-01T00:00:00Z"))["review"]["scope"] == "global"
        local["choice"]["revision"] = "c" * 64
        assert resolve(local, code=1).get("error")

    def test_paged_menu(self, corpus, capsys):
        db, _, _, index = corpus
        root = write_local_note(db, "paged.md", "[[long]] [[short]]")
        write_local_note(db, "long.md", "\n".join(f"# Part {i}\n\nbody" for i in range(50)))
        child = write_local_note(db, "short.md", "last destination")
        args = ("follow", root.record_id, root.source_sha256)
        first = local_read(index, capsys, *args)
        assert len(first["links"]) == 50 and first["next_page"] == 2
        second = local_read(index, capsys, *args, "--page", "2")
        assert [x["path"] for x in second["links"]] == ["short.md"]
        assert "next_page" not in second
        target = ("--target", child.record_id, child.source_sha256)
        assert local_read(index, capsys, *args, *target, code=1).get("error")
        assert (
            local_read(index, capsys, *args, "--page", "2", *target)["evidence"][0]["text"]
            == "last destination"
        )
        write_local_note(db, "short.md", "modified")
        assert local_read(index, capsys, *args, "--page", "2", *target, code=1).get("error")
