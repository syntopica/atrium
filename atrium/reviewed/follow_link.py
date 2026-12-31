"""List direct targets or read exactly one pinned destination."""

import sqlite3
from itertools import islice
from typing import Any

from atrium.context.render_evidence import render_evidence
from atrium.context.root_links import root_links
from atrium.reviewed.pinned_record import pinned_record


def follow_link(
    db: sqlite3.Connection, parent: str, revision: str, target: list[str] | None, *, page: int = 1
) -> dict[str, Any]:
    """Rebuild the menu on every read so a stale edge cannot grant access."""
    root, _ = pinned_record(db, parent, revision)
    last_page = 10
    if root.role != "note" or type(page) is not int or not 1 <= page <= last_page:
        raise ValueError
    warnings: set[str] = set()
    maximum = 50
    offset = (page - 1) * maximum
    end = offset + maximum
    links = root_links(db, root, end + 1, {parent}, warnings)
    menu = []
    for index, (hit, _) in enumerate(islice(links, offset, end + 1)):
        if index == maximum:
            warnings.add("menu_truncated")
            break
        if target == [hit.record_id, hit.source_sha256]:
            return {
                "evidence": [render_evidence(hit, "", 2000, "link", parent)],
                "parent_revision": revision,
            }
        menu.append(
            {"record_id": hit.record_id, "revision": hit.source_sha256, "path": hit.conversation_id}
        )
    if target is not None:
        raise ValueError
    result: dict[str, Any] = {"links": menu, "warnings": sorted(warnings)}
    if "menu_truncated" in warnings and page < last_page:
        result["next_page"] = page + 1
    return result
