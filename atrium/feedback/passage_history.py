"""Validate the operator's append-only passage decisions."""

import json
import re
from datetime import date
from pathlib import Path
from typing import Any

from atrium.feedback.review_event import review_event
from atrium.feedback.unique_fields import unique_fields
from atrium.feedback.valid_revision import valid_revision


def passage_history(
    directory: Path, decisions: Path, as_of: date
) -> dict[str, list[dict[str, Any]]]:
    """Resolve each passage independently while validating even future withdrawals."""
    history: dict[tuple[str, int, int], dict[str, Any]] = {}
    result: dict[str, list[dict[str, Any]]] = {}
    with decisions.open(encoding="utf-8") as lines:
        for line in lines:
            item = json.loads(line, object_pairs_hook=unique_fields)
            if not isinstance(item, dict) or set(item) != {
                "request_id",
                "record_id",
                "source_sha256",
                "start",
                "end",
                "replacement_record_id",
                "replacement_source_sha256",
                "verified_by",
                "effective_date",
                "action",
            }:
                raise ValueError
            start, end = item["start"], item["end"]
            effective = date.fromisoformat(item["effective_date"])
            if (
                not re.fullmatch("[0-9a-f]{32}", item["request_id"])
                or not re.fullmatch("[0-9a-f]{64}", item["record_id"])
                or not re.fullmatch("[0-9a-f]{64}", item["replacement_record_id"])
                or not valid_revision(item["replacement_source_sha256"])
                or (item["record_id"], item["source_sha256"])
                == (item["replacement_record_id"], item["replacement_source_sha256"])
                or item["verified_by"] != "operator"
                or type(start) is not int
                or type(end) is not int
                or not 0 <= start < end
                or item["effective_date"] != effective.isoformat()
            ):
                raise ValueError
            name = f"{item['request_id']}-{item['record_id']}.json"
            event = review_event(directory / name)
            if event["rating"] != "outdated" or event["source_sha256"] != item["source_sha256"]:
                raise ValueError
            key = name, start, end
            previous = history.get(key)
            if previous and previous["effective_date"] >= item["effective_date"]:
                raise ValueError
            if previous and previous["action"] == "replace":
                if item != {
                    **previous,
                    "action": "withdraw",
                    "effective_date": item["effective_date"],
                }:
                    raise ValueError
                if effective <= as_of:
                    result[name].remove(previous)
            elif item["action"] != "replace":
                raise ValueError
            elif effective <= as_of:
                result.setdefault(name, []).append(item)
            history[key] = item
    return result
