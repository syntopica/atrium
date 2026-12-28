"""Partial scores retain their meaning irrespective of duplicate position."""

from unittest.mock import Mock

import pytest
from context_corpus import corpus as corpus  # noqa: PLC0414

from atrium.context.context_policy import ContextPolicy
from atrium.context.ordered_candidates import ordered_candidates
from atrium.context.rerank_populations import rerank_populations
from atrium.context.retrieve_context import retrieve_context
from atrium.rerank.cross_encoder import CrossEncoder
from atrium.retrieve.hit import Hit


class TestRerankOutcomes:
    @staticmethod
    def _hit(key, text):
        return Hit(key, text, 1.0, "fused", key, "a" * 64, None, "p", "assistant")

    @pytest.mark.parametrize(
        "failure,reason",
        [
            (TimeoutError, "deadline"),
            (RuntimeError, "model_error"),
            ([], "invalid_score"),
            ([None], "invalid_score"),
            ([True], "invalid_score"),
            (None, "invalid_score"),
            ([float("nan")], "invalid_score"),
        ],
    )
    def test_rejected_text_does_not_return_after_interruption(self, failure, reason):
        model = Mock()
        model.score.side_effect = [[-2.0], failure]
        history = [self._hit("h0", "duplicate"), self._hit("h1", "duplicate")]
        notes = [self._hit("n", "unscored")]
        h, n, step = rerank_populations(model, "q", (history, notes), 2)
        assert [hit.record_id for hit, _, _ in ordered_candidates(h, n, [], step)] == ["n"]
        assert model.score.call_count == 2
        assert step["stop_reason"] == reason
        assert step["scored"] == 2 and step["reused"] == 1 and not step["applied"]

    def test_empty_pool_is_a_miss_without_a_model_failure(self, corpus):
        model = Mock()
        result = retrieve_context(
            corpus[0], "nomatch67912", state=corpus[2], lane="words", reranker=model
        )
        assert "no_matches" in result["warnings"]
        assert "rerank_unavailable_fused_order" not in result["warnings"]
        assert result["steps"][-1]["stop_reason"] == "empty"
        model.score.assert_not_called()

    def test_lexical_timeout_is_inconclusive(self, corpus, monkeypatch):
        def exhausted(*args, **kwargs):
            kwargs["exhausted"].add("lexical_budget_exhausted")
            return []

        monkeypatch.setattr("atrium.context.retrieve_context.context_hits", exhausted)
        result = retrieve_context(corpus[0], "mail", state=corpus[2], lane="words", reranker=Mock())
        assert "lexical_budget_exhausted" in result["warnings"]
        assert "no_matches" not in result["warnings"]
        assert result["degraded"]

    def test_full_rerank_at_limit_can_still_abstain(self, corpus, monkeypatch):
        def full(*args, **kwargs):
            return [] if kwargs["curated"] else [self._hit(str(i), str(i)) for i in range(4)]

        monkeypatch.setattr("atrium.context.retrieve_context.context_hits", full)
        model = Mock()
        model.score.return_value = [-0.2]
        result = retrieve_context(
            corpus[0],
            "mail",
            lane="words",
            state=corpus[2],
            limit=1,
            reranker=model,
            policy=ContextPolicy(minimum_peak=0),
        )
        assert result["abstained"] == "weak_evidence" and not result["evidence"]
        assert "retrieval_candidate_limit_reached" in result["warnings"]

    def test_no_inference_if_tokenization_used_the_budget(self, monkeypatch):
        model = CrossEncoder()
        session = Mock()
        model._session = session
        model._query_tokenizer = Mock()
        model._query_tokenizer.encode.return_value.offsets = []
        model._tokenizer = Mock()
        model._tokenizer.encode_batch.return_value = []
        monkeypatch.setattr(
            "atrium.rerank.cross_encoder.time.monotonic", Mock(side_effect=[1, 1, 2])
        )
        with pytest.raises(TimeoutError):
            model.score("q", ["x"], 2)
        session.run.assert_not_called()
