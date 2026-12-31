"""Read one immutable event without trusting its contents."""

import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from atrium.feedback.unique_fields import unique_fields
from atrium.feedback.valid_revision import valid_revision


def review_event(path: Path) -> dict[str, Any]:
    """Accept only the fields emitted by the local and hosted writers."""
    if path.is_symlink() or not path.is_file():
        raise ValueError
    event = json.loads(path.read_bytes(), object_pairs_hook=unique_fields)
    if not isinstance(event, dict):
        raise ValueError
    fields = {
        "schema_version",
        "ts",
        "request_id",
        "provenance",
        "rating",
        "record_id",
        "source_sha256",
        "rank",
    }
    hosted = event.get("served_by") == "hosted"
    fields.update({"served_by"} if hosted else set())
    observed = not hosted and event["rating"] == "cited"
    timestamp = datetime.fromisoformat(event["ts"])
    record = event["record_id"]
    request = event["request_id"]
    if (
        type(event["schema_version"]) is not int
        or event["schema_version"] != 1
        or event["provenance"] != ("observation" if observed else "agent")
        or not re.fullmatch("[0-9a-f]{32}", request)
        or timestamp.tzinfo != UTC
        or path.name != f"{request}-{record or 'missing'}.json"
    ):
        raise ValueError
    event["ts"] = timestamp.isoformat()
    rating = event["rating"]
    if rating == "missing":
        if any(event[key] is not None for key in ("record_id", "source_sha256", "rank")):
            raise ValueError
        if hosted and "found_record_id" in event:
            fields.update(("found_record_id", "found_source_sha256", "found_verified"))
            if (
                not re.fullmatch("[0-9a-f]{64}", event["found_record_id"])
                or not valid_revision(event["found_source_sha256"])
                or event["found_verified"] is not False
            ):
                raise ValueError
    elif (
        not re.fullmatch("[0-9a-f]{64}", record)
        or not valid_revision(event["source_sha256"])
        or type(event["rank"]) is not int
        or event["rank"] < 1
    ):
        raise ValueError
    elif hosted and rating == "preferred":
        fields.update(("over_record_id", "over_source_sha256", "over_rank"))
        if (
            not re.fullmatch("[0-9a-f]{64}", event["over_record_id"])
            or event["over_record_id"] == record
            or not valid_revision(event["over_source_sha256"])
            or type(event["over_rank"]) is not int
            or event["over_rank"] < 1
            or event["over_rank"] == event["rank"]
        ):
            raise ValueError
    elif not observed and rating not in ("helpful", "irrelevant", "outdated"):
        raise ValueError
    if fields != set(event):
        raise ValueError
    return event
