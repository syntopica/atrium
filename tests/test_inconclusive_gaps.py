"""A short retrieval pass cannot establish that knowledge is missing."""

import pytest

from atrium.gaps.gap_report import gap_report
from atrium.gaps.is_gap import is_gap


class TestInconclusiveGaps:
    @pytest.mark.parametrize(
        "warning",
        [
            "lexical_budget_exhausted",
            "rerank_partial_fused_tail",
            "rerank_unavailable_fused_order",
            "dense_hits_stale_dropped",
            "semantic_unavailable_lexical_fallback",
            "hosted_query_truncated",
        ],
    )
    def test_partial_and_complete_attempts_remain_separate(self, warning):
        miss = {"index_status": "ready", "query": "example", "evidence": []}
        incomplete = {**miss, "warnings": [warning]}
        weak = {**incomplete, "evidence": [{"record_id": "a", "lane": "reranked", "score": -0.5}]}
        assert not is_gap(incomplete)
        assert not is_gap(weak)
        report = gap_report([incomplete, weak, miss], 5)
        assert report["answers"] == 3 and report["incomplete_retrievals"] == 2
        assert report["gaps"][0]["asked"] == 1
        assert report["served"] == [{"record_id": "a", "times": 1}]

    def test_limit_is_a_normal_result_even_for_full_link_expansion(self):
        weak = {
            "index_status": "ready",
            "warnings": ["retrieval_candidate_limit_reached"],
            "evidence": [{"lane": "reranked", "score": -0.5}],
        }
        assert is_gap(weak)
        assert gap_report([weak], 1)["incomplete_retrievals"] == 0

    def test_legacy_empty_pool_had_a_spurious_model_warning(self):
        old = {
            "index_status": "ready",
            "evidence": [],
            "steps": [{"pass": "rerank", "candidates": 0}],
            "warnings": ["no_matches", "rerank_unavailable_fused_order"],
        }
        assert is_gap(old)
        assert not is_gap({**old, "steps": []})
        assert not is_gap({**old, "warnings": [*old["warnings"], "lexical_budget_exhausted"]})
