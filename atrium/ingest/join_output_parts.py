"""The one text an episode's synthesis output is indexed as, before redaction."""

from typing import Any

from atrium.ingest.output_part_names import OUTPUT_PART_NAMES
from atrium.synthesize.output_items import output_items


def join_output_parts(output: dict[str, Any]) -> str:
    """Join title, summary, facts and open ends, one non-empty part per line.

    Facts or open ends given as one string are one item, not its letters.
    """
    title, summary, facts, open_ends = (output.get(name) for name in OUTPUT_PART_NAMES)
    facts, open_ends = (output_items(p) for p in (facts, open_ends))
    parts = [title or "", summary or "", *facts, *open_ends]
    return "\n".join(part for part in parts if part).strip()
