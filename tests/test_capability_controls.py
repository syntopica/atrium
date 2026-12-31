"""Regression checks for the review-only memory experiments."""

from dataclasses import replace
from datetime import UTC, datetime

from benchmarks.capabilities.attempt import Attempt
from benchmarks.capabilities.causal_trial import causal_trial
from benchmarks.capabilities.event_trial import event_trial
from benchmarks.capabilities.mistake_trial import mistake_trial
from benchmarks.capabilities.preference import preference
from benchmarks.capabilities.preference_trial import preference_trial
from benchmarks.capabilities.procedure_trial import procedure_trial
from benchmarks.capabilities.proposal import proposal
from benchmarks.inspector.passage import Passage
from benchmarks.temporal.evidence import Evidence


class TestCapabilityControls:
    def test_require_matched_originals(self):
        positive = Attempt(
            Passage("a", "a" * 64, 0, 9), "blue", "import", "comma", "shape", True, True, "user"
        )
        negative = replace(
            positive, citation=Passage("b", "b" * 64, 0, 7), action="tab", passed=False
        )
        admitted = {positive.citation, negative.citation}
        assert proposal((negative, positive), admitted, "blue", "import") == (positive, negative)
        for change in (
            {"reviewed": False},
            {"origin": "source"},
            {"project": "green"},
            {"check": "other"},
            {"passed": True},
            {"action": "comma"},
            {"citation": replace(negative.citation, end=6)},
        ):
            assert (
                proposal((positive, replace(negative, **change)), admitted, "blue", "import")
                is None
            )
        assert proposal((positive, negative, negative), admitted, "blue", "import") is None

    def test_csv_transfer(self):
        report = procedure_trial()
        assert report["stopped"] == 2
        assert report["proposal_passed"] and not report["last_trial_passed"]
        assert len(set(report["citations"])) == 2

    def test_scope_and_expiry(self):
        assert preference_trial() == {"cases": 6, "last_episode_errors": 4, "scope_errors": 0}
        at = datetime(2026, 1, 1, tzinfo=UTC)
        a, b = [Passage(k, k * 64, 0, 1) for k in "ab"]
        rows = (Evidence(a, at, at), Evidence(b, at, at))
        assert preference(rows, {a: "blue", b: "blue"}, "blue", at) is None
        assert preference(rows, {a: "blue", b: "blue"}, "red", at) is None

    def test_mistake_weighting(self):
        report = mistake_trial()
        assert report["weighted"]["minority_losses"] == 1
        assert report["weighted"]["false_matches"] == 2
        assert report["scoped"]["false_matches"] == 0
        assert report["scoped"]["correct"] == 2

    def test_synthesis_lag(self):
        report = event_trial()
        assert report["close"]["current"] == 1
        assert report["buffer"]["current"] == 6
        assert report["buffer"]["lost_reasons"] == 0
        assert report["compact"]["lost_reasons"] == 18

    def test_rewrites_need_premise_checks(self):
        report = causal_trial()
        assert report["rewrite"]["complete"] == report["cited"]["complete"] == 2
        assert report["cited"]["false_premise_answers"] == 0
        assert report["rewrite"]["false_premise_answers"] == 2
