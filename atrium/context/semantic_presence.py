"""Check whether a context pass holds any record that earns a vector."""

import json
import sqlite3

from atrium.context.context_scope import context_scope
from atrium.embed.semantic_roles import SEMANTIC_ROLES
from atrium.sql.load_sql import load_sql


def semantic_presence(
    connection: sqlite3.Connection, *, curated: bool, workspace: str | None = None
) -> bool:
    """Tell a pass with nothing to embed from one whose vectors are missing.

    A project with no synthesized session yet has no history vectors because it
    has no history record that earns one, which is a fact about the project and
    not a retrieval that fell short.
    """
    scope, parameters = context_scope(curated, workspace)
    return (
        connection.execute(
            load_sql("context/semantic_presence").format(scope=scope),
            (json.dumps(SEMANTIC_ROLES), *parameters),
        ).fetchone()
        is not None
    )
