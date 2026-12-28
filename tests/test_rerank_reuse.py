"""One inference per distinct query and text pair within a single request."""

import time
from unittest.mock import Mock

import pytest

from atrium.context.score_until_deadline import score_until_deadline
from atrium.rerank.cross_encoder import CrossEncoder
from atrium.retrieve.hit import Hit


class TestRerankReuse:
    @staticmethod
    def _hit(key, text):
        return Hit(key, text, 1.0, "fused", key, "a" * 64, None, "p", "assistant")

    def test_exact_repetition_preserves_ids_and_frees_a_pair_before_timeout(self):
        hits = [self._hit(str(i), t) for i, t in enumerate(["x", "x", "X", "tail"])]
        model = Mock()
        model.score.side_effect = [[0.0], [1.0], TimeoutError, [2.0]]
        assert score_until_deadline(model, "q", hits, 1e18) == {"0": 0.0, "1": 0.0, "2": 1.0}
        assert score_until_deadline(model, "q", hits[:1], 1e18) == {"0": 2.0}

    def test_expired_request_never_loads_weights(self, monkeypatch):
        model = CrossEncoder()
        load = Mock()
        monkeypatch.setattr(model, "_lazy_load", load)
        with pytest.raises(TimeoutError):
            model.score("question", ["candidate"], time.monotonic() - 1)
        load.assert_not_called()

    @pytest.mark.parametrize("invalid", [float("nan"), float("inf"), -float("inf")])
    def test_invalid_pair_leaves_the_tail_unscored(self, invalid):
        model = Mock()
        model.score.side_effect = [[0.1], [invalid]]
        hits = [self._hit("a", "A"), self._hit("b", "B")]
        assert score_until_deadline(model, "q", hits, 1e18) == {"a": 0.1}

    def test_deadline_reached_during_load_skips_inference(self, monkeypatch):
        model = CrossEncoder()
        monkeypatch.setattr(model, "_lazy_load", Mock())
        monkeypatch.setattr("atrium.rerank.cross_encoder.time.monotonic", Mock(side_effect=[1, 2]))
        with pytest.raises(TimeoutError):
            model.score("question", ["candidate"], 2)
