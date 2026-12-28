"""Reject contamination before running an offline relevance study."""

import pytest

from benchmarks.memory_compare.reserved_digest import reserved_digest


class TestReservedProjects:
    @pytest.fixture
    def rows(self) -> list[dict]:
        return [
            {
                "split": split,
                "project": name,
                "family": f"intent {name}",
                "question": f"Where is {name}?",
                "observed": f"2026-03-0{day}T00:00:00Z",
                "revisions": [name * 64],
            }
            for day, (split, name) in enumerate([("calibration", "a"), ("validation", "b")], 1)
        ]

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("project", " A "),
            ("family", "Intent  A"),
            ("question", "WHERE is \uff21?"),
            ("observed", "2026-03-01T01:00:00+01:00"),
            ("observed", "2026-03-02"),
            ("revisions", ["b" * 64, "a" * 64]),
            ("revisions", []),
            ("revisions", ["invalid"]),
            ("family", " "),
            ("split", "calibration"),
            ("split", "test"),
            ("answer", "prejudged"),
        ],
    )
    def test_quarantine(self, rows: list[dict], field: str, value: object) -> None:
        rows[1][field] = value
        with pytest.raises(ValueError):
            reserved_digest(rows, ["Earlier question"])

    def test_prior_inventory(self, rows: list[dict]) -> None:
        with pytest.raises(ValueError):
            reserved_digest(rows, [" where IS b? "])

    def test_shared_source_inside_one_split(self, rows: list[dict]) -> None:
        first = reserved_digest(rows, ["Unused"])
        rows.append(rows[1] | {"question": "When did B change?"})
        frozen = reserved_digest(rows, ["Unused"])
        assert len(frozen) == 64
        assert first != frozen
        assert reserved_digest(rows, ["Other"]) != frozen
        assert reserved_digest(rows, ["Unused"]) == frozen

    @pytest.mark.parametrize("prior", ["Where?", {"question": "Where is b?"}, []])
    def test_require_prior_list(self, rows: list[dict], prior: object) -> None:
        with pytest.raises(ValueError):
            reserved_digest(rows, prior)  # type: ignore[arg-type]
