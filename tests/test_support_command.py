"""Read-only historical support through the real CLI."""

import io
import json
import sys

import pytest
from context_corpus import corpus as corpus  # noqa: PLC0414
from write_local_note import write_local_note

from atrium.cli import main


class TestSupportCommand:
    september = "2026-09-01T00:00:00Z"
    october = "2026-10-01T00:00:00Z"
    november = "2026-11-01T00:00:00Z"

    def _entry(self, start, *groups, record="history"):
        return {
            "passage": {
                "record_id": record,
                "revision": "a" * 64,
                "start": start,
                "end": start + 1,
            },
            "observed": self.september,
            "effective": self.september,
            "expires": None,
            "withdrawn": None,
            "alternatives": groups,
            "reviewed": True,
        }

    def _case(self):
        return {
            "effective_at": self.september,
            "known_at": self.october,
            "entries": {
                "root": self._entry(0),
                "child": self._entry(1, ["root"]),
                "sibling": self._entry(2),
                "dual": self._entry(3, ["root"], ["sibling"]),
                "joint": self._entry(4, ["child", "sibling"]),
                "later": dict(self._entry(5, ["root"]), observed=self.november),
                "loop": self._entry(6, ["loop"]),
            },
            "corrections": [],
            "proposal": {
                "target": "root",
                "effective": self.september,
                "recorded": self.october,
                "withdrawn": self.november,
            },
        }

    @pytest.fixture
    def run(self, corpus, capsys, monkeypatch):
        _, project, _, index = corpus

        def invoke(case, code=0, *, explain=None, timeline=None, plan=False):
            monkeypatch.setattr(
                sys, "stdin", io.StringIO(case if isinstance(case, str) else json.dumps(case))
            )
            args = ["--index", str(index), "support", "--project", str(project)]
            if explain is not None:
                args.extend(["--explain", explain])
            if timeline is not None:
                args.extend(["--timeline", timeline])
            if plan:
                args.append("--review-plan")
            assert main(args) == code
            result = capsys.readouterr()
            assert not result.err
            assert "history" not in result.out and "Server-a" not in result.out
            return json.loads(result.out)

        return invoke

    def test_review_plan(self, run):
        case = self._case()
        case["entries"]["uncertain"] = self._entry(7, ["root"], ["later"])
        case["entries"]["stale"] = self._entry(8, ["root"], record="missing")
        original = run(case, explain="dual", timeline="known")
        result = run(case, plan=True, explain="dual", timeline="known")
        assert result.pop("review_plan") == {
            "lost_support": ["child", "joint"],
            "needs_evidence": ["uncertain"],
            "still_supported": ["dual"],
            "previously_unresolved": ["stale"],
            "linked_chunks_only": [],
            "warnings": [],
        }
        assert result == original
        assert "later" not in json.dumps(result)
        for date in (self.september, self.november):
            case["known_at"] = date
            assert run(case, plan=True)["review_plan"] is None
        case["known_at"] = self.october
        case["proposal"] = None
        assert run(case, plan=True)["review_plan"] is None

    def test_review_plan_links(self, run, corpus):
        db, _, _, _ = corpus
        case = self._case()
        for label, body in (
            ("root", "original policy"),
            ("child", "derived [[root]]"),
            ("mention", "private text [[root]]"),
            ("later", "future [[root]]"),
            ("plain", "no reference"),
            ("shadow", "other [[root]]"),
        ):
            path = "docs/sub/shadow.md" if label == "shadow" else f"docs/{label}.md"
            note = write_local_note(db, path, body)
            entry = case["entries"].setdefault(label, self._entry(0))
            entry["passage"].update(record_id=note.record_id, revision=note.source_sha256)
        write_local_note(db, "docs/sub/root.md", "local")
        result = run(case, plan=True)
        assert result["review_plan"]["linked_chunks_only"] == ["mention"]
        assert result["review_plan"]["lost_support"] == ["child", "joint"]
        assert "mention" not in result["impact"]
        for hidden in ("private text", "docs/", "later", note.record_id):
            assert hidden not in json.dumps(result)
        write_local_note(db, "docs/mention.md", "changed [[root]]")
        assert run(case, plan=True)["review_plan"]["linked_chunks_only"] == []
        write_local_note(db, "docs/root.md", "stale")
        assert run(case, plan=True)["review_plan"] is None

    def test_preview_and_reversal(self, run):
        case = self._case()
        report = run(case)
        assert report["impact"] == {
            "child": ["supported", "unsupported"],
            "joint": ["supported", "unsupported"],
            "dual": ["supported", "supported"],
        }
        assert report["states"]["loop"] == "unknown"
        assert "later" not in report["states"]
        case["corrections"] = [case["proposal"]]
        case["proposal"] = None
        assert run(case)["states"]["joint"] == "unsupported"
        for known in (self.september, self.november):
            case["known_at"] = known
            assert run(case)["states"]["joint"] == "supported"
        assert run(self._case()) == report

    @pytest.mark.parametrize("record", ["other", "injection", "absent"])
    def test_no_cross_scope_support(self, run, record):
        case = self._case()
        case["entries"]["root"] = self._entry(0, record=record)
        states = run(case)["states"]
        assert states["root"] == states["child"] == states["joint"] == "unknown"
        assert states["dual"] == "supported"

    def test_missing_revision_and_impossible_observation(self, run):
        case = self._case()
        root = case["entries"]["root"]
        root["observed"] = "2025-01-01T00:00:00Z"
        assert run(case)["states"]["root"] == "unknown"
        root["observed"] = self.september
        root["passage"]["revision"] = "b" * 64
        assert run(case)["states"]["root"] == "unknown"
        root["observed"] = None
        assert "root" not in run(case)["states"]

    def test_malformed_proofs(self, run):
        case = self._case()
        for row in (
            dict(self._entry(0), reviewed=False),
            self._entry(0, []),
            self._entry(0, ["absent"]),
            self._entry(1),
        ):
            case["entries"]["root"] = row
            assert run(case, 1) == {"error": "local_evidence_unavailable"}
        for raw in ('{"a":1,"a":2}', " " * 262145, dict(self._case(), known_at="2026-01-01")):
            assert run(raw, 1) == {"error": "local_evidence_unavailable"}

    def test_synthesis_needs_a_grounded_proof(self, run, corpus):
        from atrium.record import Record
        from atrium.store.write_conversation import write_conversation

        db, project, _, _ = corpus
        with db:
            write_conversation(
                db,
                "derived",
                [
                    Record(
                        "derived",
                        "derived",
                        "derived",
                        "a" * 64,
                        "fixture",
                        "synthesis",
                        "Summary",
                        self.september,
                        str(project),
                        None,
                        0,
                    )
                ],
            )
        case = self._case()
        case["entries"]["summary"] = self._entry(0, record="derived")
        assert run(case)["states"]["summary"] == "unknown"
        case["entries"]["summary"]["alternatives"] = [["root"]]
        assert run(case)["impact"]["summary"] == ["supported", "unsupported"]

    def test_source_switch_without_status_change(self, run):
        case = self._case()
        report = run(case, explain="dual")
        assert report.pop("proof") == {
            "before": {"dual": ["root"], "root": []},
            "after": {"dual": ["sibling"], "sibling": []},
        }
        assert report == run(case)
        assert run(case, explain="joint")["proof"] == {
            "before": {"joint": ["child", "sibling"], "child": ["root"], "root": [], "sibling": []},
            "after": None,
        }

    def test_proof_requires_grounding(self, run):
        case = self._case()
        case["proposal"] = None
        for label in ("loop", "later", "missing"):
            assert run(case, explain=label)["proof"] == {"before": None}
        case["entries"]["loop"]["alternatives"] = [["loop"], ["child"]]
        assert run(case, explain="loop")["proof"] == {
            "before": {"loop": ["child"], "child": ["root"], "root": []}
        }
        case["entries"]["root"] = self._entry(0, record="other")
        assert run(case, explain="loop")["proof"] == {"before": None}

    def test_shared_sources_and_withdrawn_proposal(self, run):
        case = self._case()
        case["known_at"] = self.november
        case["entries"]["joint"]["alternatives"] = [["child", "dual"]]
        expected = {"joint": ["child", "dual"], "child": ["root"], "dual": ["root"], "root": []}
        assert run(case, explain="joint")["proof"] == {"before": expected, "after": expected}

    def test_knowledge_timeline(self, run):
        case = self._case()
        case["corrections"] = [case["proposal"]]
        case["proposal"] = None
        case["known_at"] = self.november
        events = run(case, explain="dual", timeline="known")["timeline"]
        assert events == [
            {"at": "2026-09-01T00:00:00+00:00", "state": "supported", "sources": ["root"]},
            {"at": "2026-10-01T00:00:00+00:00", "state": "supported", "sources": ["sibling"]},
            {"at": "2026-11-01T00:00:00+00:00", "state": "supported", "sources": ["root"]},
        ]
        case["known_at"] = self.october
        assert run(case, explain="dual", timeline="known")["timeline"] == events[:2]
        case["corrections"] = []
        case["proposal"] = self._case()["proposal"]
        assert run(case, explain="dual", timeline="known")["timeline"] == events[:1]

    def test_effective_timeline(self, run):
        case = self._case()
        case["corrections"] = [dict(case["proposal"], effective="2026-09-15T02:00:00+02:00")]
        case["proposal"] = None
        case["effective_at"] = self.november
        case["entries"]["sibling"]["expires"] = self.october
        events = run(case, explain="dual", timeline="effective")["timeline"]
        assert events == [
            {"at": "2026-09-01T00:00:00+00:00", "state": "supported", "sources": ["root"]},
            {"at": "2026-09-15T00:00:00+00:00", "state": "supported", "sources": ["sibling"]},
            {"at": "2026-10-01T00:00:00+00:00", "state": "unsupported", "sources": []},
        ]
        case["known_at"] = self.september
        assert run(case, explain="dual", timeline="effective")["timeline"] == events[:1]

    @pytest.mark.parametrize("axis", ["known", "effective"])
    def test_timeline_bounds(self, run, axis):
        case = self._case()
        assert run(case, 1, timeline=axis) == {"error": "local_evidence_unavailable"}
        for label in ("missing", "later"):
            assert run(case, explain=label, timeline=axis)["timeline"] == []
        case["entries"]["root"] = self._entry(0, record="other")
        assert run(case, explain="joint", timeline=axis)["timeline"] == [
            {"at": "2026-09-01T00:00:00+00:00", "state": "unknown", "sources": []},
        ]

    def test_timeline_waits_for_observed_support(self, run):
        case = self._case()
        case["entries"]["root"]["observed"] = self.october
        case["entries"]["loop"]["alternatives"] = [["loop"], ["joint"]]
        assert run(case, explain="loop", timeline="known")["timeline"] == [
            {"at": "2026-09-01T00:00:00+00:00", "state": "unknown", "sources": []},
            {
                "at": "2026-10-01T00:00:00+00:00",
                "state": "supported",
                "sources": ["root", "sibling"],
            },
        ]

    def test_timeline_skips_unrelated_boundaries(self, run):
        from unittest.mock import patch

        from atrium.temporal.snapshot import snapshot

        case = self._case()
        case["entries"]["sibling"]["observed"] = self.october
        with patch("atrium.temporal.support_timeline.snapshot", wraps=snapshot) as replay:
            run(case, explain="child", timeline="known")
        assert replay.call_count == 1
