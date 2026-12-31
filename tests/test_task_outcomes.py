"""Separate use, citation and success under controlled exposure."""

import json
from pathlib import Path

import pytest

from benchmarks.outcomes.evaluate import evaluate


class TestTaskOutcomes:
    @staticmethod
    def _lines():
        return (
            (Path(__file__).parents[1] / "benchmarks/outcomes/synthetic.jsonl")
            .read_text()
            .splitlines()
        )

    def test_independent_signals(self):
        report = evaluate(self._lines())
        assert report["overall"]["wins"] == report["overall"]["losses"] == 1
        assert report["overall"]["ties"] == 2
        assert report["use"]["unknown"]["pairs"] == 1
        assert report["use"]["unused"]["results"]["memory"] == {"pass": 1}
        assert report["relevance"]["helpful"]["losses"] == 1
        assert report["cited"]["true"]["pairs"] == 2
        assert report["language"]["es"]["stale_actions"]["memory"] == 1
        assert report["promotion_allowed"] is False
        assert "p0" not in json.dumps(report)

    def test_contamination(self):
        lines = self._lines()
        first = json.loads(lines[0])
        for bad in [
            [],
            [lines[0], lines[0]],
            [lines[0], json.dumps({**first, "task": "new"})],
            [json.dumps({**first, "verified": False})],
            [json.dumps({**first, "use": "cited"})],
            [json.dumps({**first, "control": first["memory"]})],
            [json.dumps({**first, "text": "not allowed"})],
            [lines[0].replace('{"task"', '{"task":"extra","task"')],
        ]:
            with pytest.raises(ValueError):
                evaluate(bad)
