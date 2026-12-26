"""Whether a source file can be applied once stored."""

import json


def valid_source_file(name: str, content: bytes) -> bool:
    """Refuse what would make a later import or rebuild fail on every record."""
    try:
        text = content.decode("utf-8")
        if name == "excluded":
            return True
        if name == "recipes":
            priority = json.loads(text)["model_priority"]
            return isinstance(priority, list) and all(isinstance(model, str) for model in priority)
        if name not in ("forget", "review") or (text and not text.endswith("\n")):
            return False
        events = [json.loads(line) for line in text.split("\n") if line]
        if not all(isinstance(event, dict) for event in events):
            return False
        allowed = ("accept", "withdraw") if name == "review" else ("forget", "restore")
        return all(
            isinstance(event.get("record_id"), str)
            and event.get("event") in allowed
            and bool(event["record_id"])
            for event in events
        )
    except (ValueError, KeyError, TypeError, RecursionError):
        return False
