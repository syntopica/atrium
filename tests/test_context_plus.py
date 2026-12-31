"""One local retrieval with an optional, separately budgeted conversation."""

import hashlib
import json

import pytest
from context_corpus import corpus as corpus  # noqa: PLC0414

from atrium.cli import main
from atrium.context.context_policy import ContextPolicy
from atrium.context.retrieve_context import retrieve_context
from atrium.ingest.to_note_records import to_note_records
from atrium.store.write_conversation import write_conversation


class TestContextPlus:
    @pytest.fixture
    def hub(self, corpus):
        db, _, _, _ = corpus
        with db:
            for i in range(8):
                path = f"page{i}.md"
                text = (
                    f"Destination number {i}"
                    if i
                    else "hub mail routing " + " ".join(f"[[page{j}]]" for j in range(1, 8))
                )
                write_conversation(
                    db,
                    path,
                    to_note_records(
                        {
                            "path": path,
                            "text": text,
                            "sha256": hashlib.sha256(text.encode()).hexdigest(),
                        }
                    ),
                )
        return corpus

    def score(self, query, texts, deadline):
        return [9.0 if "hub" in text else 8.0 for text in texts]

    def test_one_extra_read_without_link_loss(self, hub, capsys, monkeypatch):
        db, project, state, index = hub
        monkeypatch.setattr("atrium.commands.run_context_plus.CrossEncoder", lambda: self)
        query = "mail routing"
        original = retrieve_context(
            db, query, project=project, state=state, lane="words", reranker=self
        )
        assert "history_supplement" not in original
        assert (
            main(
                [
                    "--index",
                    str(index),
                    "context-plus",
                    query,
                    "--project",
                    str(project),
                    "--lane",
                    "words",
                    "--history-chars",
                    "18",
                ]
            )
            == 0
        )
        result = json.loads(capsys.readouterr().out)
        assert result["context"]["evidence"] == original["evidence"]
        assert [x["via"] for x in original["evidence"]] == ["curated"] + ["link"] * 7
        extra = result["history_supplement"]
        (hit,) = extra["evidence"]
        assert hit["via"] == "history" and hit["lane"] == "reranked"
        assert hit["record_id"] in {"history", "duplicate"}
        assert extra["text_chars"] == len(hit["text"]) == 18
        assert hit["excerpt_basis"] == "redacted_text"

    def test_no_unscored_or_excluded_hit(self, hub, monkeypatch):
        db, project, state, _ = hub

        def read(reranker):
            return retrieve_context(
                db,
                "mail routing",
                project=project,
                state=state,
                lane="words",
                reranker=reranker,
                policy=ContextPolicy(history_chars=80),
            )["history_supplement"]["evidence"]

        assert read(None) == []
        assert len(read(self)) == 1
        monkeypatch.setattr(
            "atrium.context.current_first.read_supersessions",
            lambda *_: {"history": object(), "duplicate": object()},
        )
        assert read(self) == []

    def test_no_repeat_when_history_present(self, corpus):
        db, project, state, _ = corpus
        result = retrieve_context(
            db,
            "mail routing",
            project=project,
            state=state,
            lane="words",
            reranker=self,
            policy=ContextPolicy(history_chars=80),
        )
        assert any(hit["via"] == "history" for hit in result["evidence"])
        assert result["history_supplement"]["evidence"] == []

    @pytest.mark.parametrize("budget", [True, 0, -1, 2001, 1.5])
    def test_invalid_budget(self, budget):
        with pytest.raises(ValueError):
            ContextPolicy(history_chars=budget)
        with pytest.raises(ValueError):
            ContextPolicy(history_chars=80, reserve_history=True)

    def test_supplement_redacts_before_clipping(self):
        from dataclasses import replace

        from atrium.context.history_supplement import history_supplement
        from atrium.retrieve.hit import Hit

        sentinel = "gh" + "p_" + "abcDEF123" * 4
        hit = Hit(
            "a",
            f"routing {sentinel} summary",
            8.0,
            "reranked",
            "b",
            "a" * 64,
            None,
            "fixture",
            "user",
        )
        result = history_supplement(None, hit, "routing", 22)
        assert sentinel[:16] not in json.dumps(result)
        assert result["evidence"][0]["text"].startswith("routing")
        assert (
            history_supplement(None, replace(hit, role="source"), "routing", 22)["evidence"] == []
        )

    def test_absent_index(self, corpus, capsys):
        _, project, state, _ = corpus
        assert (
            main(
                [
                    "--index",
                    str(state / "absent"),
                    "context-plus",
                    "routing",
                    "--project",
                    str(project),
                    "--history-chars",
                    "80",
                ]
            )
            == 1
        )
        result = json.loads(capsys.readouterr().out)
        assert result["history_supplement"] is None
        assert result["context"]["index_status"] == "unavailable"
