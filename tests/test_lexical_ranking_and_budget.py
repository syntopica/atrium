"""What the word lane ranks first, and how it behaves when its budget runs out."""

from types import SimpleNamespace

import pytest
from lexical_record import lexical_record as _record
from lexical_store import lexical_store as _store
from load_test_sql import load_test_sql

from atrium.retrieve.search_words import search_words


def test_a_scope_narrows_before_the_limit_not_after(tmp_path):
    """Filtering returned hits would ask for the global top N and discard it.

    The scoped project's records rank *below* sixty others here, so a lane that
    took its limit first and filtered afterwards would answer nothing.
    """
    from atrium.record import Record
    from atrium.retrieve.search_words import search_words
    from atrium.store.open_store import open_store
    from atrium.store.write_conversation import write_conversation

    def record(index, workspace, text):
        return Record(
            record_id=f"r{index}",
            event_id=f"e{index}",
            conversation_id=f"c{index}",
            source_sha256=f"s{index}",
            provider="claude-code",
            role="user",
            text=text,
            authored_at="2026-08-01T00:00:00Z",
            workspace=workspace,
            title=None,
            event_index=0,
        )

    connection = open_store(tmp_path / "index.sqlite3")
    with connection:
        for index in range(60):
            write_conversation(
                connection, f"c{index}", [record(index, "[HOME]/p/other", "sentinel sentinel")]
            )
        write_conversation(
            connection, "c60", [record(60, "[HOME]/p/mine", "sentinel mentioned once")]
        )

    assert len(search_words(connection, "sentinel", 5)) == 5
    scoped = search_words(connection, "sentinel", 5, "[HOME]/p/mine")
    connection.close()
    assert [hit.record_id for hit in scoped] == ["r60"]


def test_the_narrow_pass_ranks_a_record_holding_every_term_first(tmp_path):
    """AND before OR: the intersection is both cheaper and the better answer.

    The measurement that put it there is in `conjunctive_expression`; this fixes
    the semantics, which is that a record matching every term outranks a record
    matching one, whatever bm25 makes of a two-record corpus.
    """
    connection = _store(
        tmp_path,
        [
            _record("one", "the stop hook fires on a status turn"),
            _record("two", "status " * 200),
        ],
    )
    hits = search_words(connection, "stop hook status", limit=2)
    assert [hit.record_id for hit in hits] == ["one", "two"]


def test_the_broad_pass_still_answers_when_no_record_holds_every_term(tmp_path):
    connection = _store(
        tmp_path,
        [_record("one", "a stop hook"), _record("two", "a status turn")],
    )
    hits = search_words(connection, "hook turn", limit=5)
    assert sorted(hit.record_id for hit in hits) == ["one", "two"]


def test_an_exhausted_budget_keeps_what_it_read_and_says_so(tmp_path, monkeypatch):
    """The budget used to interrupt a statement that sorts before it returns a
    single row, so an expired deadline meant an empty answer indistinguishable
    from "nothing indexed". A streaming read keeps its hits and reports the
    budget on top of them."""
    from atrium.retrieve.ranked_hits import ranked_hits

    connection = _store(tmp_path, [_record(f"r-{number}", "a stop hook") for number in range(400)])
    statement = load_test_sql("lexical_lanes/rank_words")
    exhausted: set[str] = set()
    clock = {"now": 0.0}
    monkeypatch.setattr(
        "atrium.retrieve.ranked_hits.time",
        SimpleNamespace(thread_time=lambda: clock["now"], monotonic=lambda: clock["now"]),
    )

    def accept(hit):
        # Spend the deadline inside the read rather than inside SQLite, which is
        # what a verifier or a large row does on the live index.
        clock["now"] += 0.002
        return True

    hits = ranked_hits(connection, statement, ('"hook"',), 400, 10, accept, exhausted)
    assert exhausted == {"lexical_budget_exhausted"}
    assert hits, "an interrupted read must keep the hits it already took"
    assert len(hits) < 400
    assert connection.execute(load_test_sql("count_records")).fetchone() == (400,)


@pytest.mark.parametrize(
    ("cpu_step", "wall_step", "should_exhaust"),
    [(0.0, 0.001, False), (0.002, 0.0, True), (0.0, 0.004, True)],
    ids=["waiting-within-wall-cap", "cpu-budget", "wall-cap"],
)
def test_waiting_for_the_cpu_does_not_spend_the_budget(
    tmp_path, monkeypatch, cpu_step, wall_step, should_exhaust
):
    """Waiting consumes only the wall cap, independently of host scheduling."""
    from atrium.retrieve.ranked_hits import ranked_hits

    connection = _store(tmp_path, [_record(f"r-{number}", "a stop hook") for number in range(20)])
    statement = load_test_sql("lexical_lanes/rank_words")
    exhausted: set[str] = set()
    clock = {"cpu": 0.0, "wall": 0.0}
    monkeypatch.setattr(
        "atrium.retrieve.ranked_hits.time",
        SimpleNamespace(thread_time=lambda: clock["cpu"], monotonic=lambda: clock["wall"]),
    )

    def accept(hit):
        clock["cpu"] += cpu_step
        clock["wall"] += wall_step
        return True

    hits = ranked_hits(connection, statement, ('"hook"',), 20, 10, accept, exhausted)
    assert exhausted == ({"lexical_budget_exhausted"} if should_exhaust else set())
    assert 0 < len(hits) < 20 if should_exhaust else len(hits) == 20


def test_a_broken_index_is_not_reported_as_a_spent_budget(tmp_path):
    """Every OperationalError used to be swallowed as "ran out of time"."""
    import sqlite3

    import pytest

    from atrium.retrieve.ranked_hits import ranked_hits

    connection = _store(tmp_path, [_record("one", "a stop hook")])
    exhausted: set[str] = set()
    with pytest.raises(sqlite3.OperationalError):
        ranked_hits(
            connection,
            load_test_sql("lexical_lanes/select_missing_table"),
            (),
            5,
            2000,
            lambda _: True,
            exhausted,
        )
    assert exhausted == set()


def test_an_all_punctuated_query_also_asks_the_narrow_question_first(tmp_path):
    """The verifier branch kept the unbounded OR path when the plain one stopped."""
    connection = _store(
        tmp_path,
        [
            _record("both", "shipping 3.7.0 beside claude-opus-5 in one line"),
            _record("one", "claude-opus-5 " * 50),
        ],
    )
    hits = search_words(connection, "3.7.0 claude-opus-5", limit=2)
    assert [hit.record_id for hit in hits] == ["both", "one"]
