"""Whether a source file can be applied once stored."""

import json

from atrium.forget.valid_decision_event import valid_decision_event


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
        allowed = ("accept", "withdraw") if name == "review" else ("forget", "restore")
        return all(valid_decision_event(event, allowed) for event in events)
    except (ValueError, KeyError, TypeError, RecursionError):
        return False
