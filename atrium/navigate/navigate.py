"""Rank indexed curated pages in two explicit model calls."""

import os
from pathlib import Path
from typing import Any

from atrium.context.require_workspace import require_workspace
from atrium.context.sanitize_context_response import sanitize_context_response
from atrium.navigate.page_tree import page_tree
from atrium.navigate.rank_pages import rank_pages
from atrium.navigate.select_sections import select_sections
from atrium.session.redact_sensitive_text import redact_sensitive_text
from atrium.synthesize.agy_lane_call import AGY_MODEL_ID


def navigate(
    index: Path, query: str, project: str | Path | None, *, provider: str, thorough: bool
) -> dict[str, Any]:
    """Use a project name as a routing hint. Curated pages are shared across projects."""
    if provider != "agy" or not query.strip():
        raise ValueError("navigation requires a non-empty question and provider agy")
    model = os.environ.get("ATRIUM_NAVIGATE_THOROUGH_MODEL") if thorough else AGY_MODEL_ID
    if not model:
        raise ValueError("set ATRIUM_NAVIGATE_THOROUGH_MODEL to an available agy model")
    workspace = require_workspace(project)
    if workspace:
        query = f"Project {Path(workspace).name}: {query}"
    query = redact_sensitive_text(query)
    pages = page_tree(index)
    tree = [
        {"path": path, "title": page["title"], "summary": page["summary"]}
        for path, page in pages.items()
    ]
    paths = rank_pages(query, tree, model, outline=False) if tree else []
    chosen = {path: pages[path] for path in paths if isinstance(path, str) and path in pages}
    chosen = dict(list(chosen.items())[:6])
    outlines = [
        {
            "path": path,
            "title": page["title"],
            "summary": page["summary"],
            "headings": [item["heading"] for item in page["sections"]],
        }
        for path, page in chosen.items()
    ]
    matches = rank_pages(query, outlines, model, outline=True) if chosen else []
    return sanitize_context_response({"evidence": select_sections(chosen, matches)})
