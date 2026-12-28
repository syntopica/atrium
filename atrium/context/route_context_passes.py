"""Select the available lanes for each population before scoring."""

import sqlite3
from typing import TYPE_CHECKING, Any

from atrium.context.dense_request import DenseRequest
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
) -> DenseRequest | None:
    """Route each population independently and retain the rows found for ranking."""
    request = DenseRequest(dense_matrix) if dense_matrix is not None else None
    if lane in ("auto", "dense"):
        for name, curated in (("history", False), ("curated", True)):
            present = (
                request.rows(curated=curated, workspace=workspace).size
                if request is not None
                else vector_presence(connection, curated=curated, workspace=workspace)
            )
            if not present:
                route_pass_to_words(response, connection, name, curated, workspace)
    return request
