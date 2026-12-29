"""Warn about cached model files that `server start` could not open."""

from huggingface_hub import try_to_load_from_cache

from atrium.embed.embedder_files import EMBEDDER_FILES
from atrium.embed.model_repo import MODEL_REPO
from atrium.rerank.reranker_files import RERANKER_FILES
from atrium.rerank.reranker_repo import RERANKER_REPO
from atrium.server.model_file_failure import model_file_failure


def model_file_warnings() -> list[str]:
    """One warning per cached file start would fail on; missing files are not repeated.

    Only the embedder stops the start and only it replaces symbolic links: the
    server runs without a reranker that does not load.
    """
    warnings = []
    for repo, names, embedder in (
        (MODEL_REPO, EMBEDDER_FILES, True),
        (RERANKER_REPO, RERANKER_FILES, False),
    ):
        for name in names:
            path = try_to_load_from_cache(repo, name)
            if not isinstance(path, str):
                continue
            failure = model_file_failure(path, materialized=embedder and name.startswith("onnx/"))
            if failure is None:
                continue
            outcome = (
                "would fail to load the embedding model"
                if embedder
                else "would run without the reranker"
            )
            warnings.append(
                f"server start {outcome}: {repo} {name}: {failure}. "
                "Make the model cache usable by the service user."
            )
    return warnings
