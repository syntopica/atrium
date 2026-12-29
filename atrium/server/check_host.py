"""Report readiness without changing the server or its settings."""

from pathlib import Path
from typing import Any

from huggingface_hub import try_to_load_from_cache

from atrium.embed.model_is_cached import model_is_cached
from atrium.rerank.reranker_files import RERANKER_FILES
from atrium.rerank.reranker_repo import RERANKER_REPO
from atrium.server.measure_reranking import measure_reranking
from atrium.server.memory_limit import memory_limit
from atrium.server.model_file_warnings import model_file_warnings
from atrium.server.server_settings import ServerSettings
from atrium.server.supports_trigram import supports_trigram
from atrium.server.sync_progress import sync_progress


def check_host(data: Path) -> dict[str, Any]:
    """Report problems, estimated rerank capacity and hosted memory receipts."""
    warnings = []
    trigram = supports_trigram()
    if not trigram:
        warnings.append("Install SQLite with FTS5 and trigram support.")
    if not (data / "server.json").is_file():
        warnings.append("Initialize an empty folder with server init.")
    if data.exists() and data.stat().st_mode & 0o077:
        warnings.append("Run chmod 700 on the server folder.")
    memory = memory_limit()
    saved = data / "dense-matrix.npz"
    minimum = 2 * 1024**3 + (saved.stat().st_size if saved.exists() else 0)
    if memory is not None and memory < minimum:
        warnings.append("Low memory for models and matrix. Consider --words-only.")
    cached = model_is_cached() and all(
        isinstance(try_to_load_from_cache(RERANKER_REPO, name), str) for name in RERANKER_FILES
    )
    if not cached:
        warnings.append("Missing model files. Cache them or use --words-only.")
    words_only = False
    if (data / "server.json").is_file():
        try:
            words_only = ServerSettings.read(data).words_only
        except (OSError, TypeError, ValueError) as error:
            warnings.append(f"server.json cannot be used ({type(error).__name__}).")
    if not words_only:
        warnings.extend(model_file_warnings())
    candidates = None
    if not warnings and not words_only:
        try:
            candidates = measure_reranking()
        except Exception:
            warnings.append("Reranking probe failed. Check models or use --words-only.")
    return {
        **sync_progress(data),
        "trigram": trigram,
        "memory_bytes": memory,
        "candidates": candidates,
        "warnings": warnings,
    }
