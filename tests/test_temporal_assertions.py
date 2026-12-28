"""Synthetic, reviewed single-valued assertions with no archive or index."""

from dataclasses import replace
from datetime import UTC, datetime
from typing import Any, ClassVar
from zoneinfo import ZoneInfo

import pytest

from atrium.context.supersession import Supersession
from atrium.curate.review_temporal_assertions import review_temporal_assertions
from atrium.curate.temporal_assertion import TemporalAssertion
from atrium.curate.temporal_finding import TemporalFinding
from atrium.curate.temporal_status import temporal_status


class TestTemporalAssertions:
    start = datetime(2026, 12, 1, tzinfo=UTC)
    boundary = datetime(2026, 12, 10, tzinfo=UTC)
    revisions: ClassVar[dict[str, str]] = {
        "a" * 64: "1" * 64,
        "b" * 64: "2" * 64,
        "c" * 64: "3" * 64,
    }

    @pytest.fixture
    def claim(self) -> TemporalAssertion:
        return TemporalAssertion(
            scope="project/blue",
            subject="build",
            property_name="runner",
            conditions="release",
            value="east",
            observed_at="2026-11-15T00:00:00Z",
            valid_from=self.start,
            expires_at=self.boundary,
            record_id="a" * 64,
            revision_sha256="1" * 64,
            span=(10, 52),
        )

    def review(self, *rows: TemporalAssertion, at: datetime | None = None) -> list[TemporalFinding]:
        return review_temporal_assertions(
            rows, as_of=at or self.start, source_revisions=self.revisions
        )

    def test_adjacent_windows_and_expiry_at_the_same_instant(
        self, claim: TemporalAssertion
    ) -> None:
        next_claim = replace(
            claim,
            value="west",
            record_id="b" * 64,
            revision_sha256="2" * 64,
            valid_from=self.boundary,
            expires_at=None,
        )
        assert [x.status for x in self.review(claim, next_claim)] == ["active", "future"]
        when = datetime.fromisoformat("2026-12-10T01:00:00+01:00")
        end = self.review(claim, next_claim, at=when)
        assert [x.status for x in end] == ["expired", "active"]
        assert end[0].assertions == {claim}

    def test_observation_is_separate_from_effective_time(self, claim: TemporalAssertion) -> None:
        later = replace(claim, observed_at="2026-12-02T00:00:00Z")
        assert self.review(later)[0].status == "not_yet_observed"
        assert self.review(replace(claim, observed_at="undated"))[0].status == "unknown"

    @pytest.mark.parametrize("target", ["", "z" * 64, "a" * 64])
    def test_reject_invalid_or_self_referencing_correction(
        self, claim: TemporalAssertion, target: str
    ) -> None:
        with pytest.raises(ValueError, match="correction"):
            replace(claim, supersession=Supersession(target, self.start.isoformat()))

    def test_same_instant_revert_requires_an_explicit_edge(self, claim: TemporalAssertion) -> None:
        change = replace(claim, observed_at=self.start.isoformat())
        revert = replace(
            change, value="west", record_id="b" * 64, revision_sha256="2" * 64, expires_at=None
        )
        assert [x.status for x in self.review(change, revert)] == ["conflict", "conflict"]
        corrected = replace(change, supersession=Supersession(revert.record_id, revert.observed_at))
        original, restored = self.review(corrected, revert)
        assert original.status == "superseded" and original.assertions == {corrected}
        assert restored.status == "active" and restored.assertions == {revert}
        assert self.review(revert, corrected) == [restored, original]

    def test_temporary_overlap_leaves_the_original_active_after_expiry(
        self, claim: TemporalAssertion
    ) -> None:
        original = replace(claim, expires_at=None)
        exception = replace(
            claim,
            value="west",
            record_id="b" * 64,
            revision_sha256="2" * 64,
            valid_from=datetime(2026, 12, 4, tzinfo=UTC),
        )
        assert [x.status for x in self.review(original, exception)] == ["active", "future"]
        during = self.review(original, exception, at=exception.valid_from)
        assert [x.status for x in during] == ["conflict", "conflict"]
        after = self.review(original, exception, at=self.boundary)
        assert [x.status for x in after] == ["active", "expired"]

    def test_latest_correction_does_not_reconstruct_prior_history(
        self, claim: TemporalAssertion
    ) -> None:
        mark = Supersession("9" * 64, self.boundary.isoformat())
        corrected = replace(claim, supersession=mark, expires_at=None)
        assert self.review(corrected)[0].status == "before_latest_correction"
        assert self.review(corrected, at=self.boundary)[0].status == "superseded"

    def test_no_latest_or_majority_winner_for_overlapping_values(
        self, claim: TemporalAssertion
    ) -> None:
        other = replace(
            claim, record_id="b" * 64, revision_sha256="2" * 64, observed_at="2026-11-17T00:00:00Z"
        )
        different = replace(
            claim, record_id="c" * 64, revision_sha256="3" * 64, value="west", expires_at=None
        )
        grouped, disputed = self.review(claim, other, different, claim)
        assert grouped.status == disputed.status == "conflict"
        assert grouped.assertions == {claim, other}
        assert grouped.corroborated and not disputed.corroborated
        assert self.review(different, other, claim) == [disputed, grouped]

    def test_multiple_spans_in_one_source_are_one_witness(self, claim: TemporalAssertion) -> None:
        other = replace(claim, span=(53, 95))
        (result,) = self.review(claim, other, claim)
        assert result.assertions == {claim, other}
        assert not result.corroborated

    @pytest.mark.parametrize("field", ["scope", "subject", "property_name", "conditions"])
    def test_distinct_keys_never_compete(self, claim: TemporalAssertion, field: str) -> None:
        changes: dict[str, Any] = {field: "different"}
        other = replace(claim, **changes, value="west")
        assert [x.status for x in self.review(claim, other)] == ["active", "active"]

    def test_same_value_different_windows_do_not_merge(self, claim: TemporalAssertion) -> None:
        assert len(self.review(claim, replace(claim, expires_at=None))) == 2

    def test_stale_and_missing_sources_never_vote(self, claim: TemporalAssertion) -> None:
        stale = replace(claim, revision_sha256="f" * 64, value="west")
        absent = replace(claim, record_id="d" * 64)
        result = self.review(claim, stale, absent)
        assert [x.status for x in result] == ["active", "revision_changed", "source_missing"]
        assert all(not x.corroborated for x in result)

    @pytest.mark.parametrize(
        "fields",
        [
            {"scope": " "},
            {"subject": ""},
            {"property_name": ""},
            {"value": ""},
            {"revision_sha256": "missing"},
            {"record_id": ""},
            {"span": (True, 2)},
            {"span": (0.01, 0.02)},
            {"span": [1, 2]},
            {"span": (2, 1)},
            {"span": (-1, 1)},
            {"valid_from": boundary},
            {"expires_at": start.replace(tzinfo=None)},
            {"valid_from": start.replace(tzinfo=None)},
        ],
    )
    def test_reject_incomplete_or_impossible_assertions(
        self, claim: TemporalAssertion, fields: dict[str, Any]
    ) -> None:
        with pytest.raises(ValueError):
            replace(claim, **fields)

    def test_require_an_aware_query_even_for_no_evidence(self) -> None:
        with pytest.raises(ValueError):
            self.review(at=self.start.replace(tzinfo=None))

    def test_repeated_hour_is_two_different_instants(self, claim: TemporalAssertion) -> None:
        first = datetime(2026, 10, 25, 2, 30, tzinfo=ZoneInfo("Europe/Madrid"))
        second = first.replace(fold=1)
        row = replace(claim, valid_from=second, observed_at="2026-10-24T11:00:00Z")
        assert temporal_status(row, first, self.revisions) == "future"
        assert temporal_status(row, second, self.revisions) == "active"
