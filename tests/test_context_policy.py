"""Opt-in policy experiments on an isolated corpus."""

import hashlib

import pytest
from context_corpus import corpus as corpus  # noqa: PLC0414

from atrium.context.context_policy import ContextPolicy
from atrium.context.retrieve_context import retrieve_context
from atrium.ingest.to_note_records import to_note_records
from atrium.store.write_conversation import write_conversation


class TestContextPolicy:
    @staticmethod
    def _note(connection, name, text):
        path = f"projects/server-a/{name}.md"
        records = to_note_records(
            {"path": path, "text": text, "sha256": hashlib.sha256(text.encode()).hexdigest()}
        )
        write_conversation(connection, path, records)

    def score(self, query, texts, deadline):
        return [9.0 if "hub" in text else 8.0 for text in texts]

    def test_two_roots_and_a_scored_answer(self, corpus):
        connection, project, state, _ = corpus
        with connection:
            self._note(
                connection, "hub", "hub mail routing " + " ".join(f"[[ref{i}]]" for i in range(40))
            )
            for i in range(40):
                self._note(connection, f"ref{i}", f"Supplementary details number {i}.")

        def read(policy=None):
            return retrieve_context(
                connection,
                "mail routing",
                project=project,
                state=state,
                lane="words",
                reranker=self,
                policy=policy,
            )["evidence"]

        assert [row["via"] for row in read()] == ["curated"] + ["link"] * 7
        assert [row["record_id"] for row in read()] == [
            row["record_id"] for row in read(ContextPolicy())
        ]
        protected = read(ContextPolicy(reserve_history=True))
        assert [row["via"] for row in protected] == ["curated"] + ["link"] * 6 + ["history"]
        assert protected[:7] == read()[:7]
        trial = read(ContextPolicy(diverse_links=True, link_chars=10))
        assert [row["via"] for row in trial][:3] == ["curated", "link", "history"]
        assert any((row["note_path"] or "").endswith("runbook.md") for row in trial)
        assert all(len(row["text"]) <= 10 for row in trial if row["via"] == "link")
        assert len(trial) == 8

    @pytest.mark.parametrize("position", range(1, 8))
    def test_link_only_answer_by_sibling_position(self, corpus, position):
        """Only the linked card for this zone states its destination."""
        connection, project, state, _ = corpus
        zones = range(1, 8)
        with connection:
            self._note(
                connection, "hub", "hub mail routing " + " ".join(f"[[zone{i}]]" for i in zones)
            )
            for i in zones:
                self._note(connection, f"zone{i}", f"Destination: depot {100 - i}.")

        def found(policy):
            evidence = retrieve_context(
                connection,
                f"mail routing zone{position}",
                project=project,
                state=state,
                lane="words",
                reranker=self,
                policy=policy,
            )["evidence"]
            return any(
                row["via"] == "link" and f"depot {100 - position}." in row["text"]
                for row in evidence
            )

        assert found(ContextPolicy())
        assert found(ContextPolicy(reserve_history=True)) == (position <= 6)
        assert found(ContextPolicy(diverse_links=True)) == (position <= 4)

    @pytest.mark.parametrize("partial", [False, True])
    def test_abstain_only_on_complete_weak_scores(self, corpus, partial):
        connection, project, state, _ = corpus

        class Weak:
            calls = 0

            def score(self, query, texts, deadline):
                self.calls += 1
                if partial and self.calls > 1:
                    raise TimeoutError
                return [-0.2] * len(texts)

        response = retrieve_context(
            connection,
            "mail routing",
            project=project,
            state=state,
            lane="words",
            reranker=Weak(),
            policy=ContextPolicy(minimum_peak=0),
        )
        assert bool(response["evidence"]) is partial
        assert ("rerank_partial_fused_tail" in response["warnings"]) is partial
        assert (response.get("abstained") == "weak_evidence") is not partial
        assert ("no_matches" in response["warnings"]) is False
