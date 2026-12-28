"""Protect history from link fan-out without demoting every sibling."""

from context_corpus import corpus as corpus  # noqa: PLC0414

from atrium.context.reserve_scored_history import reserve_scored_history
from atrium.retrieve.hit import Hit


class TestHistoryReservation:
    @staticmethod
    def _row(key, via, lane="reranked"):
        hit = Hit(key, key, 1.0, lane, key, "a" * 64, None, "p", "assistant")
        return hit, via, "hub" if via == "link" else None

    def test_only_the_last_excess_sibling_changes_slots(self):
        hub = self._row("hub", "curated")
        links = [self._row(str(i), "link", "linked") for i in range(10)]
        answer = self._row("answer", "history")
        rows = [hub, *links, answer]
        result = reserve_scored_history(rows, 8, set())
        assert result == [hub, *links[:6], answer, *links[6:]]
        assert rows == [hub, *links, answer]
        assert reserve_scored_history(result, 8, set()) == result

    def test_preserve_first_link_and_direct_roots(self):
        hub = self._row("hub", "curated")
        link = self._row("child", "link", "linked")
        second = self._row("another", "curated")
        answer = self._row("answer", "history")
        rows = [hub, link, second, answer]
        assert reserve_scored_history(rows, 3, set()) == rows
        assert reserve_scored_history(rows, 2, set()) == rows

    def test_unscored_tail_cannot_claim_a_slot(self):
        rows = [
            self._row("hub", "curated"),
            self._row("1", "link", "linked"),
            self._row("2", "link", "linked"),
            self._row("answer", "history", "fused"),
        ]
        assert reserve_scored_history(rows, 3, set()) == rows

    def test_last_slot_is_computed_after_deduplication(self, corpus, monkeypatch):
        from atrium.context.context_policy import ContextPolicy
        from atrium.context.select_current_evidence import select_current_evidence

        connection, *_ = corpus
        notes = [self._row(key, "curated") for key in ["a", "a", "b", "c", "d", "e", "hub"]]
        links = [self._row(str(i), "link", "linked") for i in range(7)]
        answer = self._row("answer", "history")
        rows = [*notes, *links, answer]

        def selected():
            response = {
                "limit": 8,
                "max_chars": 800,
                "query": "q",
                "warnings": [],
                "deduplicated": 0,
                "evidence": [],
            }
            select_current_evidence(
                connection, response, rows, None, None, policy=ContextPolicy(reserve_history=True)
            )
            return [item["record_id"] for item in response["evidence"]]

        assert selected() == ["a", "b", "c", "d", "e", "hub", "0", "answer"]
        monkeypatch.setattr(
            "atrium.context.current_first.read_supersessions", lambda *_: {"answer": object()}
        )
        assert selected()[-1] == "1"
