"""No later correction or derived evidence may leak into an earlier answer."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone

import pytest

from benchmarks.inspector.passage import Passage
from benchmarks.temporal.admit_candidates import admit_candidates
from benchmarks.temporal.correction import Correction
from benchmarks.temporal.evidence import Evidence
from benchmarks.temporal.preview import preview
from benchmarks.temporal.snapshot import snapshot


class TestTemporalReplay:
    may = datetime(2026, 5, 1, tzinfo=UTC)
    june = datetime(2026, 6, 1, tzinfo=UTC)
    july = datetime(2026, 7, 1, tzinfo=UTC)
    original = Passage("policy", "a" * 64, 0, 10)
    replacement = Passage("policy", "b" * 64, 0, 10)

    @staticmethod
    def _key(name):
        return Passage(name, "c" * 64, 0, 9)

    def test_retroactive_correction_and_withdrawal(self):
        correction = Correction(self.original, self.may, self.june, self.july)
        link = self._key("link")
        summary = self._key("synthesis")
        rows = (
            Evidence(self.original, self.may, self.may),
            Evidence(self.replacement, self.june, self.may, withdrawn=self.july),
            Evidence(link, self.june, self.may, alternatives=(frozenset({self.replacement}),)),
            Evidence(summary, self.june, self.may, alternatives=(frozenset({link}),)),
        )
        order = [summary, link, self.replacement, self.original]
        for known, expected in [
            (self.may, [self.original]),
            (self.june, order[:3]),
            (self.july, [self.original]),
        ]:
            states = snapshot(rows, (correction,), effective_at=self.may, known_at=known)
            assert admit_candidates(order, states, 4) == expected
            assert admit_candidates(order, states, 1) == expected[:1]
            if known == self.may:
                assert set(states) == {self.original}
        offset = self.june.astimezone(timezone(timedelta(hours=2)))
        assert (
            snapshot(rows, (correction,), effective_at=self.may, known_at=offset)[self.original]
            == "unsupported"
        )

    def test_unknown_dates_and_exact_revisions(self):
        linked = self._key("linked")
        stale = self._key("older summary")
        unknown = self._key("unknown")
        rows = (
            Evidence(self.original, self.may, self.may, expires=self.june),
            Evidence(self.replacement, None, self.may),
            Evidence(linked, self.may, self.may, alternatives=(frozenset({self.replacement}),)),
            Evidence(
                stale,
                self.may,
                self.may,
                alternatives=(frozenset({replace(self.original, end=11)}),),
            ),
            Evidence(unknown, self.may, None),
        )
        states = snapshot(rows, (), effective_at=self.june, known_at=self.july)
        assert states == {
            self.original: "unsupported",
            linked: "unknown",
            stale: "unknown",
            unknown: "unknown",
        }
        assert not admit_candidates(
            [self.original, self.replacement, linked, stale, unknown], states, 5
        )

    def test_dependencies_and_independent_support(self):
        summary, procedure, other, sibling, dual, cycle, loop, missing, future = map(
            self._key, "abcdefghi"
        )

        def derived(key, *sources):
            return Evidence(key, self.may, self.may, alternatives=tuple(map(frozenset, sources)))

        rows = (
            Evidence(self.original, self.may, self.may),
            Evidence(other, self.may, self.may),
            derived(summary, {self.original}),
            derived(procedure, {summary, other}),
            derived(sibling, {other}),
            derived(dual, {self.original}, {other}),
            derived(cycle, {self.original}, {loop}),
            derived(loop, {cycle}),
            derived(missing, {self.original}, {self.replacement}),
            replace(derived(future, {self.original}), observed=self.july),
        )
        mark = Correction(self.original, self.may, self.june, self.july)
        before = snapshot(rows, (), effective_at=self.may, known_at=self.june)
        assert preview(rows, mark, effective_at=self.may, known_at=self.june) == {
            summary: ("supported", "unsupported"),
            procedure: ("supported", "unsupported"),
            dual: ("supported", "supported"),
            cycle: ("supported", "unknown"),
            loop: ("supported", "unknown"),
            missing: ("supported", "unknown"),
        }
        already = preview(
            rows,
            mark,
            existing=(Correction(summary, self.may, self.may),),
            effective_at=self.may,
            known_at=self.june,
        )
        assert already[procedure] == ("unsupported", "unsupported")
        assert preview(rows, mark, effective_at=self.may, known_at=self.july) == {}
        assert preview(rows, mark, effective_at=self.may, known_at=self.may) == {}
        assert snapshot(rows, (), effective_at=self.may, known_at=self.june) == before

    def test_decision_has_its_own_effective_boundary(self):
        rows = (Evidence(self.original, self.may, self.may),)
        mark = Correction(self.original, self.june, self.may)
        assert (
            snapshot(rows, (mark,), effective_at=self.may, known_at=self.july)[self.original]
            == "supported"
        )
        assert (
            snapshot(rows, (mark,), effective_at=self.june, known_at=self.july)[self.original]
            == "unsupported"
        )

    def test_ambiguous_clocks_and_inputs(self):
        with pytest.raises(ValueError):
            Correction(self.original, self.may, self.june, self.june)
        with pytest.raises(ValueError):
            Evidence(self.original, self.june, self.may, expires=self.may)
        with pytest.raises(ValueError):
            Evidence(self.original, self.may, None, alternatives=(frozenset(),))
        with pytest.raises(ValueError):
            snapshot((), (), effective_at=self.may, known_at=self.may.replace(tzinfo=None))
        row = Evidence(self.original, self.may, self.may)
        with pytest.raises(ValueError):
            snapshot((row, row), (), effective_at=self.may, known_at=self.june)
