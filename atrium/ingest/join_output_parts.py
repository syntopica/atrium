"""The one text an episode's synthesis output is indexed as, before redaction."""

from typing import Any


def join_output_parts(output: dict[str, Any]) -> str:
    """Join title, summary, facts and open ends, one non-empty part per line."""
    parts = [output.get("title") or "", output.get("summary") or ""]
    parts += output.get("facts") or []
    parts += output.get("open_ends") or []
    return "\n".join(part for part in parts if part).strip()
