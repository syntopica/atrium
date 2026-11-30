"""Fixture-based shared context contract checks."""

from context_corpus import corpus as corpus  # noqa: PLC0414 -- explicit pytest fixture export

from atrium.context.retrieve_context import retrieve_context
from atrium.record import Record
from atrium.store.open_store import open_store
from atrium.store.write_conversation import write_conversation


def test_no_vectors_degrades_each_requested_semantic_pass(corpus):
    result = retrieve_context(
        corpus[0], "Server-a", project=corpus[1], lane="dense", state=corpus[2]
    )
    assert result["route"] == {
        "requested_lane": "dense",
        "history_lane": "words",
        "curated_lane": "words",
    }
    assert "curated_vectors_missing_lexical_fallback" in result["warnings"]
    assert any(item["via"] == "history" for item in result["evidence"])


def test_history_with_nothing_to_embed_is_not_a_degraded_answer(corpus):
    # The fixture's history is raw turns only: no synthesized session, so no
    # record a vector could exist for. Its notes do earn vectors and have
    # none, so the answer as a whole stays degraded on the curated pass.
    connection, project, state, _ = corpus
    result = retrieve_context(connection, "Server-a", project=project, state=state)
    assert result["route"]["history_lane"] == "words"
    assert "history_semantic_layer_empty" in result["warnings"]
    assert "history_vectors_missing_lexical_fallback" not in result["warnings"]


def test_a_synthesized_session_without_a_vector_still_degrades(corpus):
    connection, project, state, _ = corpus
    with connection:
        write_conversation(
            connection,
            "synthesis/episode",
            [
                Record(
                    "episode",
                    "episode",
                    "synthesis/episode",
                    "b" * 64,
                    "synthesis",
                    "synthesis",
                    "Server-a mail routing was moved to the documented account.",
                    "2026-09-02T00:00:00Z",
                    str(project),
                    None,
                    0,
                )
            ],
        )
    result = retrieve_context(connection, "Server-a", project=project, state=state)
    assert "history_vectors_missing_lexical_fallback" in result["warnings"]
    assert "history_semantic_layer_empty" not in result["warnings"]
    assert result["degraded"] is True


def test_another_index_does_not_inherit_selected_instances_freshness(corpus, tmp_path):
    from atrium.context.context_from_index import context_from_index

    _, _, state, _ = corpus
    other = tmp_path / "other.sqlite3"
    open_store(other).close()
    result = context_from_index(other, "Server-a", state=state, lane="words")
    assert result["freshness"]["status"] == "unknown"
    assert "index_state_mismatch" in result["warnings"]


def test_an_index_linked_from_the_state_directory_keeps_its_freshness(corpus, tmp_path):
    from atrium.context.context_from_index import context_from_index

    connection, _, state, _ = corpus
    connection.close()
    elsewhere = tmp_path / "cache"
    elsewhere.mkdir()
    (state / "index.sqlite3").rename(elsewhere / "index.sqlite3")
    (state / "index.sqlite3").symlink_to(elsewhere / "index.sqlite3")
    result = context_from_index(state / "index.sqlite3", "Server-a", state=state, lane="words")
    assert result["index_status"] != "unavailable"
    assert "index_state_mismatch" not in result["warnings"]
    assert result["freshness"]["status"] != "unknown"
