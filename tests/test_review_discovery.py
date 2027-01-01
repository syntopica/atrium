"""Procedure and topic discovery through the local CLI."""

import io
import json
import sys

from context_corpus import corpus as corpus  # noqa: PLC0414
from local_read import local_read
from review_row import review_row
from write_local_note import write_local_note


class TestReviewDiscovery:
    def test_find_mistakes(self, corpus, capsys, monkeypatch):
        db, project, _, index = corpus
        row = review_row(project)
        span = row.pop("choice")
        row.update(
            success=span, failure=dict(span, start=9, end=21), check=dict(span, start=22, end=26)
        )

        def store(name, entries, role="note"):
            data = {"kind": "procedure", "topic": "delivery", "entries": entries}
            return write_local_note(db, name, json.dumps(data), role)

        def search(phrase, directory="reviews", code=0):
            monkeypatch.setattr(sys, "stdin", io.StringIO(phrase))
            return local_read(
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

    def test_all_lines_in_one_failure(self, corpus, capsys, monkeypatch):
        db, project, _, index = corpus
        row = review_row(project)
        span = row.pop("choice")
        for name, start, end in (("both", 9, 21), ("first", 9, 13), ("second", 14, 21)):
            entry = dict(row, success=span, failure=dict(span, start=start, end=end), check=span)
            data = {"kind": "procedure", "topic": name, "entries": [entry]}
            write_local_note(db, f"reviews/{name}.md", json.dumps(data))

        def search(text, *flags, code=0):
            monkeypatch.setattr(sys, "stdin", io.StringIO(text))
            return local_read(
                index,
                capsys,
                "mistakes",
                "--project",
                str(project),
                "--directory",
                "reviews",
                *flags,
                code=code,
            )

        query = "ROUTING\n mail \n"
        assert len(search(query)["matches"]) == 2
        found = search(query, "--all-lines")
        assert [hit["topic"] for hit in found["matches"]] == ["both"]
        assert search("mail\nServer-a", "--all-lines")["matches"] == []
        for invalid in ("", "mail\n \n", "mail\n" + "x" * 496, "mail\n" * 110):
            assert search(invalid, "--all-lines", code=1) == {"error": "local_evidence_unavailable"}

    def test_partial_mistake_search(self, corpus, capsys, monkeypatch):
        db, project, _, index = corpus

        def search():
            monkeypatch.setattr(sys, "stdin", io.StringIO("mail"))
            return local_read(
                index, capsys, "mistakes", "--project", str(project), "--directory", "cases"
            )

        preference = json.dumps({"kind": "preference", "topic": "routing", "entries": []})
        for i in range(256):
            write_local_note(db, f"cases/{i:03}.md", preference)
        assert search()["warnings"] == []
        write_local_note(db, "cases/256.md", preference)
        assert search()["warnings"] == ["incomplete_review_search"]

    def test_fragmented_mistake_search(self, corpus, capsys, monkeypatch):
        db, project, _, index = corpus
        row = review_row(project)
        span = row.pop("choice")
        row.update(
            success=span, failure=dict(span, start=9, end=21), check=dict(span, start=22, end=26)
        )
        procedure = json.dumps({"kind": "procedure", "topic": "routing", "entries": [row]})
        write_local_note(db, "cases/mail.md", procedure + "\n\n" + "x" * 2000)
        monkeypatch.setattr(sys, "stdin", io.StringIO("mail"))
        result = local_read(
            index, capsys, "mistakes", "--project", str(project), "--directory", "cases"
        )
        assert result["warnings"] == ["incomplete_review_search"]
        assert result["matches"] == []

    def test_topic_catalog_and_revision_pin(self, corpus, capsys):
        db, project, _, index = corpus
        row = review_row(project)

        def store(name, entry):
            return write_local_note(
                db,
                f"reviews/{name}.md",
                json.dumps({"kind": "preference", "topic": "format", "entries": [entry]}),
            )

        first = store("a", row)
        store("b", row)
        store("c", dict(row, project="other"))
        store("d", dict(row, reviewed=False))
        store("e", dict(row, expires="2021-01-01T00:00:00Z"))
        args = ("--project", str(project))
        result = local_read(index, capsys, "topics", "--directory", "reviews", *args)
        assert result["warnings"] == []
        (group,) = result["topics"]
        assert group["kind"] == "preference" and group["topic"] == "format"
        assert [x["note"] for x in group["reviews"]] == ["reviews/a.md", "reviews/b.md"]
        assert "Server-a" not in json.dumps(result)
        read = (
            "reviewed",
            "preference",
            "format",
            "--note",
            "reviews/a.md",
            *args,
            "--revision",
            first.source_sha256,
        )
        assert local_read(index, capsys, *read)["review"]["review_id"] == first.record_id
        store("a", dict(row, choice=dict(row["choice"], start=9, end=13)))
        assert local_read(index, capsys, *read, code=1) == {"error": "local_evidence_unavailable"}

    def test_review_page_boundary(self, corpus, capsys, monkeypatch):
        db, project, _, index = corpus
        row = review_row(project)
        span = row.pop("choice")
        row.update(
            success=span, failure=dict(span, start=9, end=21), check=dict(span, start=22, end=26)
        )
        proc = json.dumps({"kind": "procedure", "topic": "mail", "entries": [row]})
        for i in range(255):
            write_local_note(
                db,
                f"cases/{i:03}.md",
                json.dumps({"kind": "procedure", "topic": "empty", "entries": []}),
            )
        write_local_note(db, "cases/255.md", proc + "\n\n" + "x" * 2000)
        write_local_note(db, "cases/256.md", proc)
        args = ("--project", str(project), "--directory", "cases")
        result = local_read(index, capsys, "topics", *args)
        assert result["topics"] == [] and result["next_page"] == 2
        second = local_read(index, capsys, "topics", *args, "--page", "2")
        (group,) = second["topics"]
        assert group["kind"] == "procedure" and group["topic"] == "mail"
        assert [item["note"] for item in group["reviews"]] == ["cases/256.md"]
        assert second["warnings"] and "next_page" not in second
        monkeypatch.setattr(sys, "stdin", io.StringIO("mail"))
        result = local_read(index, capsys, "mistakes", *args, "--page", "2")
        assert [item["note"] for item in result["matches"]] == ["cases/256.md"]
