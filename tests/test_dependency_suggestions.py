"""Exercise opt-in dependency discovery through the local CLI."""

import json

from context_corpus import corpus as corpus  # noqa: PLC0414
from local_read import local_read
from write_local_note import write_local_note


class TestDependencySuggestions:
    def test_wrapped_citations(self, corpus, capsys):
        db, _, _, index = corpus
        note = write_local_note(db, "docs/key.md", "destination")
        statements = [
            "El proceso\nnecesita una [[key]].",
            "It\nneeds a [workspace](key.md).",
            "Measured latency did not\nchange ([evidence](key.md))",
            "La mediana fue de 3 ms\n([tabla](key.md))",
            "Storage fell (12 MB vs 8 MB,\n  [table](key.md))",
        ]
        body = "Earlier. " + ".\n".join(s.rstrip(".") for s in statements)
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
        spans = menu["suggestions"][0]["spans"]
        assert [s["reason"] for s in spans] == [
            "requires",
            "requires",
            "evidence_citation",
            "measurement_source",
            "measurement_source",
        ]
        assert [body[s["start"] : s["end"]] for s in spans] == statements

    def test_unrelated_citations(self, corpus, capsys):
        db, _, _, index = corpus
        note = write_local_note(db, "docs/key.md", "destination")
        cases = [
            "It does not\nneed a [workspace](key.md).",
            "El proceso no\nnecesita una [[key]].",
            "It\n\nneeds a [[key]].",
            "See also ([evidence](key.md)).",
            "The median fell ([table](key.md))?",
            "The mean fell. More details ([table](key.md)).",
            "Measured in seconds.\n\n([table](key.md))",
            "Example: a median of 3 ms ([table](key.md))",
            "The median fell ([table](key.md)",
        ]
        write_local_note(db, "docs/ref.md", "\n\n".join(cases))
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
        assert menu["suggestions"] == []

    def test_attributed_findings(self, corpus, capsys):
        db, _, _, index = corpus
        note = write_local_note(db, "docs/key.md", "destination")
        statements = [
            "El [[key|estudio]] midió 2.5 segundos.",
            "The [audit](key.md) found two gaps.",
        ]
        body = "Introducción. " + " ".join(statements) + " Other results.\n"
        body += "The [[key]] did not confirm the claim.\nThe [[key]] found new evidence?"
        source = write_local_note(db, "docs/results.md", body)
        read = local_read(
            index,
            capsys,
            "backlinks",
            note.record_id,
            note.source_sha256,
            "--directory",
            "docs",
            "--suggest",
            "--source",
            source.record_id,
            source.source_sha256,
        )
        spans = read["suggestions"][0]["spans"]
        assert [span["reason"] for span in spans] == ["reported_finding"] * 2
        assert [body[s["start"] : s["end"]] for s in spans] == statements

    def test_exact_redacted_offsets(self, corpus, capsys):
        db, _, _, index = corpus
        note = write_local_note(db, "docs/key.md", "destination")
        statements = [
            "El envío depende de [[key|la regla]].",
            "Release requires [approval](key.md#id).",
        ]
        body = (
            "password=synthetic-fixture-only\nSee [[key]].\n```\nBuild depends on [[key]]\n```\n"
            + "\n".join(statements)
        )
        source = write_local_note(db, "docs/one.md", body)
        args = ("backlinks", note.record_id, note.source_sha256, "--directory", "docs")
        original = local_read(index, capsys, *args)
        menu = local_read(index, capsys, *args, "--suggest")
        suggestions = menu.pop("suggestions")
        assert menu == original
        assert "Release" not in json.dumps(suggestions)
        assert len(suggestions) == 1
        item = suggestions[0]
        assert item["record_id"] == source.record_id and item["revision"] == source.source_sha256
        assert item["reviewed"] is False
        assert item["destination"] == {"record_id": note.record_id, "revision": note.source_sha256}
        assert [span["reason"] for span in item["spans"]] == ["depends_on", "requires"]
        selection = (*args, "--suggest", "--source", source.record_id, source.source_sha256)
        read = local_read(index, capsys, *selection)
        assert read["suggestions"] == suggestions
        text = read["evidence"][0]["text"]
        assert "synthetic-fixture-only" not in text
        assert [text[s["start"] : s["end"]] for s in item["spans"]] == statements
        write_local_note(db, "docs/one.md", "Changed [[key]]")
        assert local_read(index, capsys, *selection, code=1)["error"]

    def test_bilingual_list_items(self, corpus, capsys):
        db, _, _, index = corpus
        note = write_local_note(db, "docs/key.md", "destination")
        statements = [
            "El control se basa en [[key]]",
            "This rule is based on [the policy](key.md)",
            "Los pagos requieren [[key]]",
            "These checks rely on [[key]]",
        ]
        write_local_note(db, "docs/ref.md", "\n".join(f"- {line}" for line in statements))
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
        assert [span["reason"] for span in menu["suggestions"][0]["spans"]] == [
            "based_on",
            "based_on",
            "requires",
            "depends_on",
        ]

    def test_abstain(self, corpus, capsys):
        db, _, _, index = corpus
        note = write_local_note(db, "key.md", "destination")
        write_local_note(db, "docs/sub/key.md", "shadow")
        write_local_note(
            db, "docs/sub/a.md", "See [original](../../key.md)\nBuild requires [[key]]"
        )
        write_local_note(db, "docs/other.md", "other")
        for i, line in enumerate(
            (
                "See [[key]]",
                "The process no longer depends on [[key]].",
                "El envío no depende de [[key]].",
                "Does shipping depend on [[key]]?",
                "¿El envío requiere [[key]]?",
                "Shipping requires [[other]] or [[key]].",
                "`Build depends on [[key]]`",
                "Shipping may require [[key]]",
                "See [[key]]\n" + "[[other]] " * 49 + "\nRelease requires [[key]]",
            )
        ):
            write_local_note(db, f"docs/{i}.md", line)
        args = ("backlinks", note.record_id, note.source_sha256, "--directory", "docs")
        result = local_read(index, capsys, *args, "--suggest")
        assert len(result["backlinks"]) == 10
        assert result["suggestions"] == []
        assert result["warnings"] == ["link_limit_reached"]
