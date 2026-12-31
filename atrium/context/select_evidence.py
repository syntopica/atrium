"""Deduplicate and budget evidence shared by all retrieval passes."""

import sqlite3
import unicodedata
from typing import Any

from atrium.context.annotate_hosts import annotate_hosts
from atrium.context.context_policy import ContextPolicy
from atrium.context.history_supplement import history_supplement
from atrium.context.render_evidence import render_evidence
from atrium.context.reserve_scored_history import reserve_scored_history
from atrium.retrieve.hit import Hit


def select_evidence(  # noqa: PLR0913 -- citation offsets are independent of selection budgets
    candidates: list[tuple[Hit, str, str | None]],
    response: dict[str, Any],
    connection: sqlite3.Connection | None = None,
    *,
    policy: ContextPolicy | None = None,
    passages: dict[str, tuple[int, int]] | None = None,
    reservation_exclusions: set[str] | None = None,
) -> None:
    """Allocate a fair text share while respecting the total evidence count."""
    policy = policy or ContextPolicy()
    unique = []
    seen: set[str] = set()
    included_ids: set[str] = set()
    for hit, via, parent in candidates:
        if parent is not None and parent not in included_ids:
            if "linked_parent_deduplicated" not in response["warnings"]:
                response["warnings"].append("linked_parent_deduplicated")
            continue
        identity = " ".join(unicodedata.normalize("NFKC", hit.text).casefold().split())
        if identity in seen:
            response["deduplicated"] += 1
            continue
        seen.add(identity)
        included_ids.add(hit.record_id)
        unique.append((hit, via, parent))
    limit = min(response["limit"], response["max_chars"])
    if reservation_exclusions is not None:
        reserved = reserve_scored_history(unique, limit, reservation_exclusions)
        if policy.history_chars is not None:
            displaced = reserved[limit - 1][0] if reserved[:limit] != unique[:limit] else None
            response["history_supplement"] = history_supplement(
                connection, displaced, response["query"], policy.history_chars
            )
        else:
            unique = reserved
    link_chars = policy.link_chars
    selected = unique[:limit]
    remaining = response["max_chars"]
    for position, (hit, via, parent) in enumerate(selected):
        budget = remaining // (len(selected) - position)
        if via == "link" and link_chars is not None:
            budget = min(budget, link_chars)
        span = passages.get(hit.record_id) if passages else None
        item = render_evidence(hit, response["query"], budget, via, parent, span=span)
        response["evidence"].append(item)
        remaining -= len(item["text"])
    response["text_chars"] = response["max_chars"] - remaining
    if connection is not None:
        annotate_hosts(connection, response["evidence"])
    response["truncated"] = len(selected) < len(unique) or any(
        item["truncated"] for item in response["evidence"]
    )
