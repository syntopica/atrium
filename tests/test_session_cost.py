"""Audit repeated evidence costs under explicit client retention assumptions."""

from benchmarks.capabilities.session_cost import session_cost


class TestSessionCost:
    def test_reference_never_refreshes_a_passage(self):
        turns = [("one", [("a", "v1", "long passage with six distinct tokens")], {"a"})] * 4
        report = session_cost(turns, 2, lambda text: len(text.split()))
        assert report["full"] == 2
        assert report["references"] == 2
        assert report["complete"] == 4
        assert report["complete_after_reset"] == 2
        assert report["complete_last_turn"] == 3
        assert report["tokens"] == 16
        assert report["cumulative_tokens"] == 40

    def test_project_revision_and_excerpt_isolation(self):
        turns = [
            ("one", [("a", "v1", "one two three four")], {"a"}),
            ("two", [("a", "v1", "one two three four")], {"a"}),
            ("one", [("a", "v2", "one two three four")], {"a"}),
            ("one", [("a", "v2", "changed excerpt from same revision")], {"a"}),
            ("two", [("a", "v1", "one two three four")], {"a"}),
        ]
        result = session_cost(turns, 3, lambda text: len(text.split()))
        assert result["references"] == 1
        assert result["sessions"] == 2
        assert result["complete_after_reset"] == 4
        assert result["tokens"] == 19
        assert result["cumulative_tokens"] == 35

    def test_short_passages_and_negatives(self):
        turns = [("p", [("a", "v", "one")], set()), ("p", [("a", "v", "one")], {"a", "b"})]
        result = session_cost(turns, 1, lambda text: len(text.split()))
        assert result["references"] == result["complete"] == 0
        assert result["negative_returned"] == 1
        assert result["tokens"] == 2

    def test_keep_leading_passages_visible_after_reset(self):
        passages = [("a", "v", "one two three four"), ("b", "v", "five six seven eight")]
        turns = [("p", passages, {"a"})] * 2
        report = session_cost(turns, 14, lambda text: len(text.split()), keep=1)
        assert report["references"] == 1
        assert report["complete_after_reset"] == 2
        assert report["tokens"] == 14

    def test_six_visible_results_do_not_guarantee_coverage(self):
        passages = [(str(i), "v1", "a long enough example") for i in range(1, 9)]
        turns = [("p", passages, {"1"}), ("p", passages, {"1", "8"})]
        report = session_cost(turns, 14, lambda text: len(text.split()), keep=6)
        assert report["complete"] == 2
        assert report["complete_after_reset"] == 1
        assert report["references"] == 2
