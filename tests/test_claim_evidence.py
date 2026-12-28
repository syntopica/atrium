"""Reproduce the evidence behind one reviewed candidate without revealing its text."""

import json

import pytest

from atrium.cli import main
from atrium.curate.screen_registry import screen_registry
from atrium.curate.write_ledger import write_ledger
from atrium.ingest.record_identity import record_identity
from atrium.ingest.to_synthesis_records import to_synthesis_records
from atrium.record import Record
from atrium.sql.load_sql import load_sql
from atrium.store.open_store import open_store
from atrium.store.write_conversation import write_conversation
from atrium.synthesize.write_record import write_record


class TestClaimEvidence:
    @pytest.fixture
    def saved(self, tmp_path, monkeypatch):
        monkeypatch.setenv("ATRIUM_STATE", str(tmp_path))
        fact = "Search index backups must include the complete change ledger."
        record = {
            "job_key": "a" * 64,
            "conversation_id": "fixture",
            "episode_id": "ep",
            "revision_sha256": "b" * 64,
            "event_ids": ["e1"],
            "authored_at": "2026-03-01T10:00:00Z",
            "output": {"title": "Storage", "summary": "Decisions", "facts": [fact]},
        }
        write_record(tmp_path / "synthesis", record["job_key"], record)
        index = open_store(tmp_path / "index.sqlite3")
        with index:
            episode = next(to_synthesis_records(record, None))
            write_conversation(index, episode.conversation_id, [episode])
            index.execute(
                load_sql("store/insert_supersession"),
                (episode.record_id, "c" * 64, "2026-03-02T00:00:00Z"),
            )
        report = screen_registry(tmp_path / "synthesis")
        folder = tmp_path / "curation"
        folder.mkdir()
        write_ledger(folder, report)
        yield index, report.candidates[0].candidate_id, fact
        index.close()

    @pytest.mark.parametrize(
        ("role", "revision", "expected"),
        [
            ("assistant", "b", "verbatim"),
            ("user", "d", "revision_changed"),
            ("source", "b", "source_missing"),
            ("user", "b", "verbatim"),
        ],
    )
    def test_exact_episode_only(self, saved, role, revision, expected, capsys):
        index, identity, fact = saved
        with index:
            write_conversation(
                index,
                "fixture",
                [
                    Record(
                        record_identity("fixture", "e1"),
                        "e1",
                        "fixture",
                        revision * 64,
                        "fixture",
                        role,
                        "Agreed. " + fact,
                        None,
                        None,
                        None,
                        0,
                    )
                ],
            )
        assert main(["curate-evidence", identity, "--as-of", "2026-03-02T01:00:00+01:00"]) == 0
        out = capsys.readouterr().out
        assert fact not in out
        result = json.loads(out)["sources"][0]
        assert result["support"] == expected
        assert result["timeline"] == "superseded"
        assert result["superseded_by"] == "c" * 64
        if expected == "verbatim":
            assert result["span"] == [8, 8 + len(fact)]
            assert result["record_id"] == record_identity("fixture", "e1")

    def test_as_of_and_absent_synthesis(self, saved, capsys):
        index, identity, _ = saved
        for when, status in [
            ("2026-03-01T09:59:59Z", "not_yet_observed"),
            ("2026-03-01T23:59:59Z", "before_latest_correction"),
        ]:
            assert main(["curate-evidence", identity, "--as-of", when]) == 0
            row = json.loads(capsys.readouterr().out)["sources"][0]
            assert row["timeline"] == status
            assert row["support"] == "source_missing"
        with index:
            write_conversation(index, "synthesis/fixture", [])
        assert main(["curate-evidence", identity]) == 0
        assert json.loads(capsys.readouterr().out)["sources"][0]["support"] == "synthesis_missing"

    def test_refuse_a_different_registry_record_and_invalid_time(self, saved, tmp_path, capsys):
        _, identity, _ = saved
        assert main(["curate-evidence", identity, "--as-of", "2026-03-01"]) == 2
        path = tmp_path / "synthesis" / "records" / ("a" * 64 + ".json")
        record = json.loads(path.read_text())
        record["output"]["facts"] = ["Different content from a new pass."]
        path.write_text(json.dumps(record))
        assert main(["curate-evidence", identity]) == 0
        assert json.loads(capsys.readouterr().out)["sources"] == [{"support": "synthesis_changed"}]

    def test_no_cross_episode_match(self, saved, capsys, tmp_path):
        index, identity, fact = saved
        with index:
            write_conversation(
                index,
                "fixture",
                [
                    Record(
                        record_identity("fixture", key),
                        key,
                        "fixture",
                        "b" * 64,
                        "fixture",
                        "user",
                        text,
                        None,
                        None,
                        None,
                        i,
                    )
                    for i, (key, text) in enumerate([("e1", "Some other decision."), ("e2", fact)])
                ],
            )
        assert main(["curate-evidence", identity]) == 0
        assert json.loads(capsys.readouterr().out)["sources"][0]["support"] == "not_verbatim"
        path = tmp_path / "synthesis" / "records" / ("a" * 64 + ".json")
        record = json.loads(path.read_text())
        record["event_ids"] = ["e2"]
        path.write_text(json.dumps(record))
        assert main(["curate-evidence", identity]) == 0
        assert json.loads(capsys.readouterr().out)["sources"] == [{"support": "synthesis_changed"}]

    def test_longer_display_phrase_changes_the_cited_fact(self, saved, tmp_path, capsys):
        index, identity, fact = saved
        path = tmp_path / "synthesis" / "records" / ("a" * 64 + ".json")
        record = json.loads(path.read_text())
        record["output"]["facts"].append(fact.replace("index", "**index**"))
        path.write_text(json.dumps(record))
        episode = next(to_synthesis_records(record, None))
        with index:
            write_conversation(index, episode.conversation_id, [episode])
        report = screen_registry(tmp_path / "synthesis")
        assert len(report.candidates) == 1
        assert report.candidates[0].text == record["output"]["facts"][1]
        write_ledger(tmp_path / "curation", report)
        assert main(["curate-evidence", identity]) == 0
        assert json.loads(capsys.readouterr().out)["sources"][0]["fact_index"] == 1
