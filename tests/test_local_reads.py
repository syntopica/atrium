"""Integration checks with a real local index and CLI."""

import hashlib
import io
import json
import sys
from datetime import UTC, datetime

import pytest
from context_corpus import corpus as corpus  # noqa: PLC0414

from atrium.cli import main
from atrium.context.retrieve_context import retrieve_context
from atrium.ingest.to_note_records import to_note_records
from atrium.reviewed.select_review import select_review
from atrium.store.write_conversation import write_conversation


class TestLocalReads:
    @staticmethod
    def _note(db, path, text, role="note"):
        rows = list(
            to_note_records(
                {"path": path, "text": text, "sha256": hashlib.sha256(text.encode()).hexdigest()},
                role=role,
            )
        )
        with db:
            write_conversation(db, path, rows)
        return rows[0]

    @staticmethod
    def _row(project):
        return {
            "project": str(project),
            "observed": "2020-01-01T00:00:00Z",
            "effective": "2020-01-01T00:00:00Z",
            "expires": None,
            "withdrawn": None,
            "reviewed": True,
            "choice": {"record_id": "history", "revision": "a" * 64, "start": 0, "end": 8},
        }

    @staticmethod
    def _run(index, capsys, *args, code=0):
        assert main(["--index", str(index), *args]) == code
        return json.loads(capsys.readouterr().out)

    def test_scope_and_time(self):
        now = datetime(2026, 1, 1, tzinfo=UTC)
        local = self._row("here")
        default = self._row("*")

        def select(*rows):
            return select_review([default, *rows], "here", "preference", now)

        assert select(local) == local
        assert select(self._row("elsewhere")) == default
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
        row = self._row(project)
        note = "reviews/routing.md"

        def read(entries, kind="preference", role="note", code=0):
            self._note(
                db, note, json.dumps({"kind": kind, "topic": "routing", "entries": entries}), role
            )
            return self._run(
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
        self._note(db, "outside.md", "never follow", "source")
        root = self._note(
            db, "hub.md", "[[outside]] [[hub]] [[projects/server-a/access]] [[https://example.org]]"
        )
        args = ("follow", root.record_id, root.source_sha256)

        def normal():
            return retrieve_context(
                db, "routing", lane="words", state=state, workspace=str(project)
            )["evidence"]

        before = normal()
        menu = self._run(index, capsys, *args)
        (item,) = menu["links"]
        assert item["path"] == "projects/server-a/access.md"
        assert "text" not in item
        target = ("--target", item["record_id"], item["revision"])
        (hit,) = self._run(index, capsys, *args, *target)["evidence"]
        assert hit["parent_record_id"] == root.record_id
        assert "Mail routing" in hit["text"]
        assert normal() == before
        wrong = self._note(db, "unrelated.md", "unrelated")
        assert self._run(
            index, capsys, *args, "--target", wrong.record_id, wrong.source_sha256, code=1
        ).get("error")
        self._note(db, item["path"], "changed")
        assert self._run(index, capsys, *args, *target, code=1).get("error")
        self._note(db, "hub.md", "changed")
        assert self._run(index, capsys, *args, code=1).get("error")

    def test_seven_siblings(self, corpus, capsys):
        db, _, _, index = corpus
        root = self._note(db, "menu.md", " ".join(f"[[page{i}]]" for i in range(7)))
        for i in range(7):
            self._note(db, f"page{i}.md", f"destination {i}")
        args = ("follow", root.record_id, root.source_sha256)
        menu = self._run(index, capsys, *args)["links"]
        assert len(menu) == 7
        for i, link in enumerate(menu):
            result = self._run(
                index, capsys, *args, "--target", link["record_id"], link["revision"]
            )
            assert [item["text"] for item in result["evidence"]] == [f"destination {i}"]

    def test_global_and_unresolved_override(self, corpus, capsys):
        db, project, _, index = corpus
        choice = self._note(db, "policy.md", "Use the shared choice")
        fallback = self._row("*")
        fallback["choice"].update(record_id=choice.record_id, revision=choice.source_sha256)
        note = "reviews/global.md"
        local = self._row(project)

        def resolve(row, code=0):
            self._note(
                db,
                note,
                json.dumps({"kind": "preference", "topic": "policy", "entries": [fallback, row]}),
            )
            return self._run(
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
        root = self._note(db, "paged.md", "[[long]] [[short]]")
        self._note(db, "long.md", "\n".join(f"# Part {i}\n\nbody" for i in range(50)))
        child = self._note(db, "short.md", "last destination")
        args = ("follow", root.record_id, root.source_sha256)
        first = self._run(index, capsys, *args)
        assert len(first["links"]) == 50 and first["next_page"] == 2
        second = self._run(index, capsys, *args, "--page", "2")
        assert [x["path"] for x in second["links"]] == ["short.md"]
        assert "next_page" not in second
        target = ("--target", child.record_id, child.source_sha256)
        assert self._run(index, capsys, *args, *target, code=1).get("error")
        assert (
            self._run(index, capsys, *args, "--page", "2", *target)["evidence"][0]["text"]
            == "last destination"
        )
        self._note(db, "short.md", "modified")
        assert self._run(index, capsys, *args, "--page", "2", *target, code=1).get("error")

    def test_find_mistakes(self, corpus, capsys, monkeypatch):
        db, project, _, index = corpus
        row = self._row(project)
        span = row.pop("choice")
        row.update(
            success=span, failure=dict(span, start=9, end=21), check=dict(span, start=22, end=26)
        )

        def store(name, entries, role="note"):
            data = {"kind": "procedure", "topic": "delivery", "entries": entries}
            return self._note(db, name, json.dumps(data), role)

        def search(phrase, directory="reviews", code=0):
            monkeypatch.setattr(sys, "stdin", io.StringIO(phrase))
            return self._run(
                index,
                capsys,
                "mistakes",
                "--project",
                str(project),
                "--directory",
                directory,
                code=code,
            )

        record = store("reviews/sub/mail.md", [row])
        store("reviews2/outside.md", [row])
        store("reviews/source.md", [row], "source")
        store("reviews/global.md", [dict(row, project="*")])
        store("reviews/other.md", [dict(row, project="elsewhere")])
        store("reviews/ambiguous.md", [row, row])
        store("reviews/expired.md", [dict(row, expires="2021-01-01T00:00:00Z")])
        store("reviews/draft.md", [dict(row, reviewed=False)])
        found = search(" MAIL   Routing\n")
        assert found["matches"] == [
            {
                "note": "reviews/sub/mail.md",
                "topic": "delivery",
                "review_id": record.record_id,
                "review_revision": record.source_sha256,
            }
        ]
        assert found["warnings"] == []
        store("reviews/second.md", [row])
        assert [hit["note"] for hit in search("mail")["matches"]] == [
            "reviews/second.md",
            "reviews/sub/mail.md",
        ]
        store("reviews/second.md", [dict(row, reviewed=False)])
        for term in ("Server-a", "uses", "delivery", "other"):
            assert search(term)["matches"] == []
        for change in ({"record_id": "other"}, {"record_id": "injection"}, {"revision": "b" * 64}):
            store("reviews/sub/mail.md", [dict(row, check={**row["check"], **change})])
            result = search("mail")
            assert result["matches"] == []
            assert result["warnings"] == ["incomplete_review_search"]
        for phrase, directory in ((" ", "reviews"), ("x" * 501, "reviews"), ("mail", "../reviews")):
            assert search(phrase, directory, 1) == {"error": "local_evidence_unavailable"}

    def test_partial_mistake_search(self, corpus, capsys, monkeypatch):
        db, project, _, index = corpus

        def search():
            monkeypatch.setattr(sys, "stdin", io.StringIO("mail"))
            return self._run(
                index, capsys, "mistakes", "--project", str(project), "--directory", "cases"
            )

        preference = json.dumps({"kind": "preference", "topic": "routing", "entries": []})
        for i in range(256):
            self._note(db, f"cases/{i:03}.md", preference)
        assert search()["warnings"] == []
        self._note(db, "cases/256.md", preference)
        assert search()["warnings"] == ["incomplete_review_search"]

    def test_fragmented_mistake_search(self, corpus, capsys, monkeypatch):
        db, project, _, index = corpus
        row = self._row(project)
        span = row.pop("choice")
        row.update(
            success=span, failure=dict(span, start=9, end=21), check=dict(span, start=22, end=26)
        )
        procedure = json.dumps({"kind": "procedure", "topic": "routing", "entries": [row]})
        self._note(db, "cases/mail.md", procedure + "\n\n" + "x" * 2000)
        monkeypatch.setattr(sys, "stdin", io.StringIO("mail"))
        result = self._run(
            index, capsys, "mistakes", "--project", str(project), "--directory", "cases"
        )
        assert result["warnings"] == ["incomplete_review_search"]
        assert result["matches"] == []
