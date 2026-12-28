"""Credit all required passages within the retrieval budget."""

import pytest

from benchmarks.memory_compare.evidence_rank import evidence_rank


class TestEvidenceRank:
    def test_completion_and_alternative_proofs(self):
        hits = ["partial", "other", "second", "single"]
        assert evidence_rank(hits, [{"partial", "second"}, {"single"}]) == 3
        assert evidence_rank(hits, [{"single"}, {"partial", "missing"}]) == 4
        assert evidence_rank(hits, [{"partial", "missing"}]) is None

    def test_ninth_result_and_duplicate_cannot_complete_a_proof(self):
        assert evidence_rank(["a"] * 8 + ["b"], [{"a", "b"}]) is None

    def test_negatives_have_no_rank(self):
        assert evidence_rank(["a"], []) is None
        with pytest.raises(ValueError):
            evidence_rank(["a"], [{"a"}, set()])
