"""Select the available lanes for each population before scoring."""

import sqlite3
from typing import TYPE_CHECKING, Any

from atrium.context.dense_matrix_scope import dense_matrix_scope
from atrium.context.route_pass_to_words import route_pass_to_words
from atrium.context.vector_presence import vector_presence

if TYPE_CHECKING:
    from atrium.context.dense_matrix import DenseMatrix


def route_context_passes(
    connection: sqlite3.Connection,
    response: dict[str, Any],
    lane: str,
    workspace: str | None,
    dense_matrix: "DenseMatrix | None",
) -> None:
    """Fall back to words independently when a population lacks vectors."""
    if lane in ("auto", "dense"):
        for name, curated in (("history", False), ("curated", True)):
            present = (
                dense_matrix_scope(dense_matrix, curated=curated, workspace=workspace).any()
                if dense_matrix is not None
                else vector_presence(connection, curated=curated, workspace=workspace)
            )
            if not present:
                route_pass_to_words(response, connection, name, curated, workspace)
