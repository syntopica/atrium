"""Restrict timing traces to known retrieval steps and bounded counters."""

from typing import Any


def compact_steps(response: dict[str, Any]) -> list[dict[str, Any]]:
    """Exclude workspace, content and any future metadata fields by default."""
    raw = response.get("steps")
    if not isinstance(raw, list):
        return []
    return [
        {
            "pass": step["pass"],
            **{
                key: step[key]
                for key in ("ms", "candidates", "scored", "reused")
                if type(step.get(key)) is int and 0 <= step[key] < 2**31
            },
            **({"applied": step["applied"]} if type(step.get("applied")) is bool else {}),
            **(
                {"stop_reason": step["stop_reason"]}
                if step.get("stop_reason")
                in ("empty", "complete", "deadline", "model_error", "invalid_score")
                else {}
            ),
        }
        for step in raw[:6]
        if isinstance(step, dict) and step.get("pass") in ("history", "curated", "links", "rerank")
    ]
