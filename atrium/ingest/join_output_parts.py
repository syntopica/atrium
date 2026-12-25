"""The one text an episode's synthesis output is indexed as, before redaction."""

from typing import Any

from atrium.ingest.output_part_names import OUTPUT_PART_NAMES


def join_output_parts(output: dict[str, Any]) -> str:
    """Join title, summary, facts and open ends, one non-empty part per line."""
    title, summary, facts, open_ends = (output.get(name) for name in OUTPUT_PART_NAMES)
    parts = [title or "", summary or "", *(facts or []), *(open_ends or [])]
    return "\n".join(part for part in parts if part).strip()
