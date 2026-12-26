"""Restrict timing traces to known retrieval steps and bounded counters."""

from typing import Any


def compact_steps(response: dict[str, Any]) -> list[dict[str, Any]]:
    """Exclude workspace, content and any future metadata fields by default."""
    return [
        {
            "pass": step["pass"],
            **{
                key: step[key]
                for key in ("ms", "candidates", "scored")
                if type(step.get(key)) is int and 0 <= step[key] < 2**31
            },
        }
        for step in (response.get("steps") or [])[:6]
        if isinstance(step, dict) and step.get("pass") in ("history", "curated", "links", "rerank")
    ]
