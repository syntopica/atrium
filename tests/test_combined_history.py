"""Pair validation and destination preservation in historical estimates."""

from copy import deepcopy

import pytest

from benchmarks.capabilities.combined_history import combined_history


class TestCombinedHistory:
    @staticmethod
    def _row(n, old, new):
        row = {"n": n}
        for cap in (24, 999):
            row[f"today-{cap}"] = {
                "ids": list(range(8)),
                "via": ["curated"] + ["link"] * 7,
                "rank": old,
            }
            row[f"reserve-{cap}"] = {
                "ids": [*range(7), 9],
                "via": ["curated"] + ["link"] * 6 + ["history"],
                "rank": new,
            }
        return row

    def test_gain_and_preserved_link(self):
        rows = [self._row(0, 0, 8), self._row(1, 8, 0), self._row(2, 0, 0)]
        result = combined_history(rows)
        assert (
            result["full"]
            == result["partial"]
            == {"questions": 3, "baseline": 1, "extra_reads": 3, "gains": 1, "combined": 2}
        )

    def test_inconsistent_rows(self):
        row = self._row(0, 0, 8)
        bad = deepcopy(row)
        bad["reserve-999"]["ids"][1] = 20
        for rows in ([], [row, row], [bad], [self._row(1, 3, 7)], [self._row(1, 0, 9)]):
            with pytest.raises(ValueError):
                combined_history(rows)
