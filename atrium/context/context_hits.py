"""Apply existing adaptive fusion separately to each context population."""

import sqlite3
import time
from typing import TYPE_CHECKING

from atrium.context.curated_lexical_weight import CURATED_LEXICAL_WEIGHT
from atrium.context.dense_hits import dense_hits
from atrium.context.dense_matrix_hits import dense_matrix_hits
from atrium.context.dense_request import DenseRequest
from atrium.context.history_lexical_weight import HISTORY_LEXICAL_WEIGHT
from atrium.context.lexical_hits import lexical_hits
from atrium.context.vector_presence import vector_presence
from atrium.retrieve.fuse_ranked import fuse_ranked
from atrium.retrieve.hit import Hit
from atrium.retrieve.search_hybrid import _FUSION_DEPTH

if TYPE_CHECKING:
    from atrium.context.context_embedder import ContextEmbedder
    from atrium.context.dense_matrix import DenseMatrix


def context_hits(  # noqa: PLR0913 -- shared scope and lane contract
    connection: sqlite3.Connection,
    query: str,
    limit: int,
    lane: str,
    embedder: "ContextEmbedder | None",
    *,
    curated: bool,
    workspace: str | None = None,
    exhausted: set[str] | None = None,
    deadline: float | None = None,
    dense_matrix: "DenseMatrix | DenseRequest | None" = None,
) -> list[Hit]:
    """Fuse 50/50 for history and 30/70 for notes, at 60-candidate depth per population.

    With ``dense_matrix`` the dense pass ranks a resident copy of the vectors and
    reads only the winners from the index; without it, the index is scanned.
    """
    if lane in ("words", "substring"):
        return lexical_hits(
            connection,
            query,
            limit,
            lane,
            curated=curated,
            workspace=workspace,
            exhausted=exhausted,
            deadline=deadline,
        )
    depth = limit if lane == "dense" else max(_FUSION_DEPTH, limit)
    lexical = (
        lexical_hits(
            connection,
            query,
            depth,
            "words",
            curated=curated,
            workspace=workspace,
            exhausted=exhausted,
            deadline=deadline,
        )
        if lane == "auto"
        else []
    )
    if dense_matrix is not None and not isinstance(dense_matrix, DenseRequest):
        dense_matrix = DenseRequest(dense_matrix)
    present = (
        bool(dense_matrix.rows(curated=curated, workspace=workspace).size)
        if dense_matrix is not None
        else vector_presence(connection, curated=curated, workspace=workspace)
    )
    if not present or (deadline is not None and time.monotonic() >= deadline):
        return lexical[:limit]
    if embedder is None:
        raise RuntimeError("semantic retrieval requires an embedder")
    vector = embedder.embed([query])[0]
    if deadline is not None and time.monotonic() >= deadline:
        return []
    dense = (
        dense_matrix_hits(
            connection,
            dense_matrix,
            vector,
            depth,
            curated=curated,
            workspace=workspace,
            warnings=exhausted,
            deadline=deadline,
        )
        if dense_matrix is not None
        else dense_hits(connection, vector, depth, curated=curated, workspace=workspace)
    )
    if not dense:
        return lexical[:limit]
    if not lexical:
        return dense[:limit]
    weight = CURATED_LEXICAL_WEIGHT if curated else HISTORY_LEXICAL_WEIGHT
    return fuse_ranked(lexical, dense, limit, weight)
