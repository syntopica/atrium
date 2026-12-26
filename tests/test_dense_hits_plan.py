"""The in-index dense reads must start from the vectors, not from every record."""

import json

from context_corpus import corpus as corpus  # noqa: PLC0414 -- explicit pytest fixture export
from load_test_sql import load_test_sql

from atrium.context.context_scope import context_scope
from atrium.retrieve.workspace_clause import workspace_clause
from atrium.sql.load_sql import load_sql

_ROLES = json.dumps(("note", "synthesis"))


def test_the_dense_scan_is_driven_from_vectors(corpus):
    # Driven from records it read all 1.86M rows to test their role: 213 s
    # unscoped on the live index (2026-10-11), against 0.6 s from vectors.
    connection, project, _, _ = corpus
    for curated, workspace in ((False, None), (False, str(project)), (True, None)):
        scope, parameters = context_scope(curated, workspace)
        statement = load_test_sql("context_indexes/explain_statement").format(
            statement=load_sql("context/dense_hits").format(scope=scope)
        )
        plan = [row[3] for row in connection.execute(statement, (_ROLES, *parameters)).fetchall()]
        assert plan[0].startswith("SCAN v"), plan


def test_the_search_scan_is_driven_from_vectors(corpus):
    connection, project, _, _ = corpus
    for workspace in (None, str(project)):
        scope, parameters = workspace_clause(workspace)
        statement = load_test_sql("context_indexes/explain_statement").format(
            statement=load_sql("retrieve/search_dense").format(scope=scope)
        )
        plan = [row[3] for row in connection.execute(statement, (_ROLES, *parameters)).fetchall()]
        assert plan[0].startswith("SCAN v"), plan


def test_the_hit_recheck_is_driven_by_primary_keys(corpus):
    connection, project, _, _ = corpus
    scope, parameters = context_scope(False, str(project))
    statement = load_test_sql("context_indexes/explain_statement").format(
        statement=load_sql("context/records_by_ids").format(placeholders="?,?", scope=scope)
    )
    values = ("a", "b", _ROLES, *parameters)
    plan = [row[3] for row in connection.execute(statement, values).fetchall()]
    assert plan[0].startswith("SEARCH v"), plan
    assert "record_id=?" in plan[1], plan
