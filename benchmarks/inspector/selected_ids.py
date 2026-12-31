"""Replay the default selector with a changed candidate list or budget."""

from typing import Any

from atrium.context.select_evidence import select_evidence
from atrium.retrieve.hit import Hit


def selected_ids(
    rows: list[tuple[Hit, str, str | None]], response: dict[str, Any], *, unlimited: bool = False
) -> set[str]:
    """Return only record identities after selection."""
    trial = {**response, "evidence": [], "warnings": [], "deduplicated": 0}
    if unlimited:
        trial.update(limit=len(rows), max_chars=max(len(rows), response["max_chars"]))
    select_evidence(rows, trial)
    return {item["record_id"] for item in trial["evidence"]}
