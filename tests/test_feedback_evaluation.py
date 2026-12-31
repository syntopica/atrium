import json
import math

import pytest

from benchmarks.feedback.evaluate import evaluate
from benchmarks.feedback.shadow import shadow


class TestFeedbackEvaluation:
    def case(self, name, split="test", **changes):
        day = "01" if split == "train" else "03"
        return {
            "split": split,
            "project": name,
            "session": name,
            "question": name,
            "language": "es",
            "intent": "current",
            "verified": True,
            "independent": True,
            "asked": f"2026-01-{day}T00:00:00Z",
            "reviewed": f"2026-01-{day}T01:00:00Z",
            "order": [name + "1", name + "2"],
            "kinds": {name + "1": "conversation", name + "2": "note"},
            "lineages": {name + "1": name + "a", name + "2": name + "b"},
            "required": [name + "2"],
            "stale": [name + "1"],
            "baseline_ms": 10,
            "shadow_ms": 11,
        } | changes

    def report(self, tmp_path, *cases):
        path = tmp_path / "cases.jsonl"
        path.write_text("".join(json.dumps(row) + "\n" for row in cases))
        return evaluate(path)

    def test_paired(self, tmp_path):
        report = self.report(
            tmp_path,
            self.case("a", "train"),
            self.case("b"),
            self.case("c", order=[], kinds={}, lineages={}, required=[], stale=[]),
            {"verified": False},
            {"verified": True, "independent": False},
            {},
        )
        assert report["ignored"] == 3
        pair = report["overall"]
        assert pair["baseline"]["mrr"] == 0.5
        assert pair["baseline"]["ndcg"] == pytest.approx(1 / math.log2(3))
        assert pair["shadow"]["recall"] == 1
        assert pair["delta"]["stale_first"] == -0.5
        assert pair["shadow"]["abstention"] == 1
        assert pair["delta"]["p95_ms"] == 1
        assert pair["recall_ci95"] is None
        assert report["language"]["es"] == report["intent"]["current"] == pair
        assert report["project"]["c"]["shadow"]["recall"] is None
        assert not report["promotion_allowed"]

    @pytest.mark.parametrize(
        "changes",
        [
            {"project": "a"},
            {"question": "a"},
            {"session": "a"},
            {"lineages": {"b1": "a1", "b2": "ab"}},
            {"asked": "2026-01-01T01:00:00Z"},
            {"reviewed": "2025-01-01T01:00:00Z"},
            {"order": ["b1", "b1"]},
            {"required": ["b2", "b2"]},
            {"required": ["unknown"]},
            {"baseline_ms": float("nan")},
            {"shadow_ms": -1},
            {"session": " "},
        ],
    )
    def test_invalid(self, tmp_path, changes):
        with pytest.raises(ValueError):
            self.report(tmp_path, self.case("a", "train"), self.case("b", **changes))

    def test_correlated_test_rows(self, tmp_path):
        with pytest.raises(ValueError):
            self.report(
                tmp_path, self.case("a", "train"), self.case("b"), self.case("c", session="b")
            )

    def test_no_training(self, tmp_path):
        with pytest.raises(ValueError):
            self.report(tmp_path, self.case("b"))

    def test_bounded(self):
        order = list("abcdef")
        kinds = dict.fromkeys(order, "conversation") | {"c": "note", "e": "note"}
        assert shadow(order, kinds, "note") == list("acbdef")
        assert order == list("abcdef")

    def test_cutoff_and_independent_labels(self, tmp_path):
        order = [str(i) for i in range(11)]
        report = self.report(
            tmp_path,
            self.case("a", "train"),
            self.case(
                "b",
                order=order,
                kinds=dict.fromkeys(order, "conversation") | {"1": "note", "10": "note"},
                lineages={i: "l" + i for i in [*order, "outside"]},
                required=["10", "outside"],
                stale=[],
            ),
            self.case("c", required=["c1"], stale=["c2"]),
        )
        pair = report["overall"]
        assert pair["baseline"]["recall"] == 0.5
        assert pair["shadow"]["recall"] == 0.5
        assert pair["shadow"]["mrr"] == 0.25
        assert pair["recall_ci95"][0] <= 0 <= pair["recall_ci95"][1]

    def test_promote_at_boundary(self, tmp_path):
        order = [str(i) for i in range(11)]
        report = self.report(
            tmp_path,
            self.case("a", "train"),
            self.case(
                "b",
                order=order,
                kinds=dict.fromkeys(order, "conversation") | {"10": "note"},
                lineages={i: "l" + i for i in [*order, "outside"]},
                required=["10", "outside"],
                stale=[],
            ),
        )
        assert report["overall"]["delta"]["recall"] == 0.5
        assert report["overall"]["shadow"]["mrr"] == 0.1

    def test_duplicate_fields(self, tmp_path):
        path = tmp_path / "cases.jsonl"
        path.write_text('{"verified":true,"verified":false}\n')
        with pytest.raises(ValueError, match="line 1"):
            evaluate(path)

    def test_passage_leak_with_renamed_lineage(self, tmp_path):
        with pytest.raises(ValueError):
            self.report(
                tmp_path,
                self.case("a", "train"),
                self.case("b", required=["a1"], lineages={"b1": "ba", "b2": "bb", "a1": "bc"}),
            )

    def test_regression(self):
        from benchmarks.feedback.regression import regression

        result = regression()
        assert result["pooled_complete"] == 23
        assert result["pooled_misses"] == {}
        assert [result[arm]["complete"] for arm in ("words", "dense", "fused")] == [16, 22, 12]
        assert result["answerable"] == 23
