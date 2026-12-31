"""Exercise the local inspector on a disposable index."""

from context_corpus import corpus as corpus  # noqa: PLC0414

from atrium.context.retrieve_context import retrieve_context
from benchmarks.inspector.explain import explain
from benchmarks.inspector.passage import Passage


class TestPassageInspector:
    def test_scoped_replay(self, corpus, capsys):
        connection, project, state, _ = corpus

        def replay(key, *, query="routing", end=3, revision="a" * 64, **options):
            return explain(
                connection,
                query,
                Passage(key, revision, 0, end),
                state=state,
                workspace=str(project),
                **options,
            )

        assert replay("absent") == "missing_source"
        assert replay("other") == "excluded_by_scope"
        assert replay("injection") == "excluded_by_scope"
        assert replay("history", revision="b" * 64) == "unknown"
        assert replay("history", end=500) == "unknown"
        assert replay("history", query="unmatchedword") == "absent_candidate"
        response = retrieve_context(
            connection, "routing", lane="words", state=state, workspace=str(project)
        )
        first = response["evidence"][0]["record_id"]
        assert first in {"history", "duplicate"}
        assert replay(first) == "included"
        assert replay(first, end=40, max_chars=8) == "excerpt_clipped"
        assert replay(({"history", "duplicate"} - {first}).pop()) == "deduplicated"
        assert capsys.readouterr() == ("", "")

    def test_order_and_budget(self, corpus):
        connection, project, state, _ = corpus

        class Scorer:
            def score(self, query, texts, deadline):
                return [3.0 if "approved" in text else 1.0 for text in texts]

        class Reject:
            def score(self, query, texts, deadline):
                return [-5.0 for _ in texts]

        class Interrupted:
            def score(self, query, texts, deadline):
                raise TimeoutError

        options = {
            "workspace": str(project),
            "state": state,
            "limit": 2,
            "reranker": Scorer(),
            "lane": "words",
        }
        before = retrieve_context(connection, "routing", **options)
        assert [x["via"] for x in before["evidence"]] == ["curated", "link"]
        response = retrieve_context(connection, "routing", **{**options, "limit": 5})
        key = next(x["record_id"] for x in response["evidence"] if x["via"] == "history")
        target = Passage(key, "a" * 64, 0, 3)
        assert explain(connection, "routing", target, **options) == "link_displacement"
        assert explain(connection, "routing", target, **{**options, "limit": 1}) == "rank_cut"
        assert (
            explain(connection, "routing", target, **{**options, "reranker": Reject()})
            == "rerank_floor"
        )
        assert (
            explain(connection, "routing", target, **{**options, "reranker": Interrupted()})
            == "unfinished"
        )
        linked = before["evidence"][1]
        child = Passage(linked["record_id"], linked["source_sha256"], 0, 1)
        assert (
            explain(connection, "routing", child, **{**options, "reranker": Reject()})
            == "parent_filtered"
        )
        assert retrieve_context(connection, "routing", **options)["evidence"] == before["evidence"]
