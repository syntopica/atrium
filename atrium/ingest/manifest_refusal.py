"""Why an export's manifest does not describe what it delivered."""

from collections.abc import Mapping
from typing import Any


def manifest_refusal(manifest: Mapping[str, Any], conversations: int) -> str | None:
    """Return the refusal, or ``None``; full and partial deliveries share the rule.

    A declared count is an integer equal to what was read. An export that names
    a generation comes from scribe, which always declares one.
    """
    if "records" not in manifest and "generationId" not in manifest:
        return None
    declared = manifest.get("records")
    if type(declared) is not int or declared != conversations:
        return "export manifest record count mismatch"
    return None
