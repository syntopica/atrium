"""Validate the closed hosted judgment vocabulary against a receipt."""

import re
from typing import Any

from atrium.feedback.judgment import judgment
from atrium.feedback.valid_revision import valid_revision


def hosted_judgment(request: dict[str, Any], item: dict[str, str]) -> dict[str, Any]:
    """Only independent discoveries may refer to a target outside the receipt."""
    rating = item.get("rating", "")
    fields = set(item)
    if rating == "missing":
        event = judgment(request, rating, None, hosted=True)
        if fields != {"rating"}:
            if (
                fields != {"rating", "found_record_id", "found_source_sha256"}
                or not re.fullmatch("[0-9a-f]{64}", item["found_record_id"])
                or not valid_revision(item["found_source_sha256"])
                or any(row["record_id"] == item["found_record_id"] for row in request["evidence"])
            ):
                raise ValueError("Invalid independent discovery")
            event.update(item, found_verified=False)
    elif rating == "preferred":
        if (
            fields != {"rating", "record_id", "over_record_id"}
            or item["record_id"] == item["over_record_id"]
        ):
            raise ValueError("Expected distinct targets")
        event = judgment(request, "helpful", item["record_id"], hosted=True)
        other = judgment(request, "irrelevant", item["over_record_id"], hosted=True)
        event.update(
            rating=rating,
            over_record_id=other["record_id"],
            over_source_sha256=other["source_sha256"],
            over_rank=other["rank"],
        )
    else:
        if fields != {"rating", "record_id"}:
            raise ValueError("Invalid judgment fields")
        event = judgment(request, rating, item["record_id"], hosted=True)
    return {**event, "served_by": "hosted"}
