"""Simulate changing queue pressure between native scoring calls."""

from unittest.mock import Mock

import pytest

from atrium.context.reorder_scored import reorder_scored
from atrium.context.score_until_deadline import score_until_deadline
from atrium.retrieve.hit import Hit
from benchmarks.memory_compare.queue_reranker import QueueReranker


class TestQueueReranker:
    def test_arrival_and_withdrawal_use_the_original_start(self, monkeypatch) -> None:
        monkeypatch.setattr("benchmarks.memory_compare.queue_reranker.monotonic", lambda: 10.0)
        model = Mock()
        model.score.return_value = [1.0]
        waiting = Mock(side_effect=[(), (15.0, 15.0), (15.0,), ()])
        wrapper = QueueReranker(model, 15.0, waiting)
        for text in "abcd":
            assert wrapper.score("query", [text], 13.0) == [1.0]
        assert [call.args[2] for call in model.score.call_args_list] == [13.0, 11.5, 12.25, 13.0]

    def test_native_overrun_keeps_completed_score(self, monkeypatch) -> None:
        clock = Mock(side_effect=[10.0, 10.0, 12.6])
        monkeypatch.setattr("benchmarks.memory_compare.queue_reranker.monotonic", clock)
        model = Mock()
        model.score.return_value = [0.7]
        wrapper = QueueReranker(model, 15.5, lambda: (15.5,))
        hits = [Hit(x, x, 1.0, "fused", "c", "a" * 64, None, "p", "assistant") for x in "ab"]
        step = {}
        scores = score_until_deadline(wrapper, "query", hits, float("inf"), step=step)
        assert scores == {"a": 0.7}
        assert step["stop_reason"] == "deadline"
        model.score.assert_called_once_with("query", ["a"], 12.5)

    def test_only_support_below_the_shared_prefix(self, monkeypatch) -> None:
        hits = [
            Hit(str(i), str(i), 1.0, "fused", "c", "a" * 64, None, "p", "assistant")
            for i in range(1, 33)
        ]
        for waiting, expected in [((), 30), ((15.0, 15.0), 15)]:
            # One pair every 100 ms. Only the twentieth passage answers the question.
            clock = Mock(side_effect=[10.0] + [10 + i / 10 for i in range(32)])
            monkeypatch.setattr("benchmarks.memory_compare.queue_reranker.monotonic", clock)
            model = Mock()
            model.score.side_effect = [[float(i == 20)] for i in range(1, 33)]
            wrapper = QueueReranker(model, 13.5, Mock(return_value=waiting))
            scores = score_until_deadline(wrapper, "query", hits, float("inf"))
            ranked = reorder_scored(hits, scores)
            assert len(scores) == expected
            assert ("20" in [hit.record_id for hit in ranked[:8]]) == (not waiting)
            assert ranked[expected:] == hits[expected:]

    def test_deadline_passes_during_snapshot(self, monkeypatch) -> None:
        now = [10.0]

        def snapshot():
            now[0] = 12.51
            return (15.5,)

        monkeypatch.setattr("benchmarks.memory_compare.queue_reranker.monotonic", lambda: now[0])
        model = Mock()
        wrapper = QueueReranker(model, 15.5, snapshot)
        with pytest.raises(TimeoutError):
            wrapper.score("query", ["a"], 13.0)
        model.score.assert_not_called()

    def test_late_waiter_stops_the_current_turn(self, monkeypatch) -> None:
        now = [10.0]
        monkeypatch.setattr("benchmarks.memory_compare.queue_reranker.monotonic", lambda: now[0])
        model = Mock()
        model.score.return_value = [0.5]
        wrapper = QueueReranker(model, 30.0, Mock(side_effect=[(), (21.5,)]))
        assert wrapper.score("query", ["a"], 18.0) == [0.5]
        now[0] = 16.0
        with pytest.raises(TimeoutError):
            wrapper.score("query", ["b"], 18.0)
        model.score.assert_called_once_with("query", ["a"], 18.0)

    def test_protected_depth_ignores_waiters_until_reached(self, monkeypatch) -> None:
        monkeypatch.setattr("benchmarks.memory_compare.queue_reranker.monotonic", lambda: 10.0)
        model = Mock()
        model.score.return_value = [1.0]
        wrapper = QueueReranker(model, 15.0, lambda: (15.0, 15.0), protected=2)
        for text in "abc":
            wrapper.score("query", [text], 13.0)
        assert [call.args[2] for call in model.score.call_args_list] == [13.0, 13.0, 11.5]

    def test_protected_depth_never_extends_the_original_deadline(self, monkeypatch) -> None:
        now = [10.0]
        monkeypatch.setattr("benchmarks.memory_compare.queue_reranker.monotonic", lambda: now[0])
        model = Mock()
        model.score.return_value = [1.0]
        wrapper = QueueReranker(model, 13.0, lambda: (15.0,), protected=20)
        wrapper.score("query", ["a"], 14.0)
        assert model.score.call_args.args[2] == 12.5
        now[0] = 12.5
        with pytest.raises(TimeoutError):
            wrapper.score("query", ["b"], 14.0)

    @pytest.mark.parametrize(("rank", "kept"), [(10, True), (20, True), (21, False)])
    def test_protecting_twenty_keeps_support_only_down_to_rank_twenty(
        self, monkeypatch, rank: int, kept: bool
    ) -> None:
        hits = [
            Hit(str(i), str(i), 1.0, "fused", "c", "a" * 64, None, "p", "assistant")
            for i in range(1, 33)
        ]
        clock = Mock(side_effect=[10.0] + [10 + i / 10 for i in range(32)])
        monkeypatch.setattr("benchmarks.memory_compare.queue_reranker.monotonic", clock)
        model = Mock()
        model.score.side_effect = [[float(i == rank)] for i in range(1, 33)]
        wrapper = QueueReranker(model, 13.5, lambda: (15.0, 15.0), protected=20)
        scores = score_until_deadline(wrapper, "query", hits, float("inf"))
        assert len(scores) == 20
        assert (str(rank) in [hit.record_id for hit in reorder_scored(hits, scores)[:8]]) == kept
