"""Whether an export proves enough to remove what it does not carry."""

from collections.abc import Mapping
from typing import Any


def is_sweep_authoritative(manifest: Mapping[str, Any]) -> bool:
    """Require a declared count and no skipped artifact.

    Without a count a truncated file reads as a smaller archive, and scribe
    marks ``complete: false`` on an export it had to leave artifacts out of.
    Call only after ``manifest_refusal`` has accepted the count.
    """
    return "records" in manifest and manifest.get("complete", True) is True
