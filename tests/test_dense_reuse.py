"""A resident matrix shares work between populations only within one answer."""

from dataclasses import replace

import numpy as np
import pytest
from test_dense_matrix import _PROJECT
from test_dense_matrix import store as store  # noqa: PLC0414 -- pytest fixture

from atrium.context.build_dense_matrix import build_dense_matrix
from atrium.context.retrieve_context import retrieve_context


@pytest.mark.parametrize(
    ("second", "products", "winner"), [(1.0, 1, "syn-13"), (-1.0, 2, "syn-17")]
)
def test_scoped_query_reuses_only_identical_vectors(store, tmp_path, second, products, winner):
    class Observed(np.ndarray):
        __hash__ = None

        def __matmul__(self, vector):
            multiplied.append(vector.tobytes())
            return super().__matmul__(vector)

        def __eq__(self, other):
            scoped.append(other)
            return super().__eq__(other)

    class Embedder:
        def embed(self, texts):
            # A provider may overwrite the same array on its second call.
            vector.fill(next(values))
            return vector

    matrix = build_dense_matrix(store)
    observed = replace(
        matrix, vectors=matrix.vectors.view(Observed), workspaces=matrix.workspaces.view(Observed)
    )
    vector = np.empty((1, 8), dtype=np.float32)
    multiplied = []
    scoped = []
    for request in (1, 2):
        values = iter([1.0, second])
        answer = retrieve_context(
            store,
            "example",
            workspace=_PROJECT,
            lane="dense",
            state=tmp_path,
            dense_matrix=observed,
            embedder=Embedder(),
        )
        history, note = answer["evidence"][:2]
        assert history["via"] == "history" and history["record_id"] == winner
        assert note["via"] == "curated" and note["record_id"] == "note-1"
        assert len(multiplied) == request * products
        assert scoped == [_PROJECT] * request
