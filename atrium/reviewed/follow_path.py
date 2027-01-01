"""Recheck explicit intermediate selections before disclosing the final destination."""

import sqlite3
from typing import Any

from atrium.reviewed.follow_link import follow_link


def follow_path(
    db: sqlite3.Connection,
    root: tuple[str, str],
    via: list[list[str]],
    target: list[str] | None,
    page: int,
) -> dict[str, Any]:
    """Accept only a short, acyclic sequence of revision-pinned menu entries."""
    maximum = 3
    if len(via) > maximum:
        raise ValueError
    parent, revision = root
    seen = {parent}
    trail = []
    for key, pin, number in via:
        if key in seen:
            raise ValueError
        position = int(number)
        menu = follow_link(db, parent, revision, None, page=position)
        if not any(item["record_id"] == key and item["revision"] == pin for item in menu["links"]):
            raise ValueError
        trail.append({"record_id": key, "revision": pin, "page": position})
        seen.add(key)
        parent, revision = key, pin
    if target is not None and target[0] in seen:
        raise ValueError
    result = follow_link(db, parent, revision, target, page=page)
    if trail:
        result["via"] = trail
        if target is None:
            result["links"] = [item for item in result["links"] if item["record_id"] not in seen]
    return result
