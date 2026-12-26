"""Ask the resident service first without adding benchmark questions to the query log."""

from atrium.adapters.resident_embedder import resident_embedder
from atrium.adapters.resident_reranker import resident_reranker
from atrium.adapters.served_index import INDEX
from atrium.context.context_from_index import context_from_index
from atrium.context.lazy_embedder import LazyEmbedder
from atrium.serve.context_socket_path import context_socket_path
from atrium.serve.request_context_service import request_context_service
from atrium.state.state_directory import state_directory


def local_context(question: str) -> tuple[str, dict]:
    """Use the session's local retrieval paths without the telemetry adapter."""
    state = state_directory()
    options = {"query": question, "limit": 8, "max_chars": 16000, "lane": "auto", "project": None}
    request = {**options, "index": str(INDEX), "state": str(state), "timeout_s": 20}
    reply = request_context_service(context_socket_path(state), request, 20)
    if reply is not None and "error" not in reply:
        return "service", reply
    return "in_process", context_from_index(
        INDEX,
        **options,
        state=state,
        embedder=LazyEmbedder(resident_embedder),
        reranker=resident_reranker(),
    )
