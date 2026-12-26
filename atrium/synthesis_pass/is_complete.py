"""Whether a conversation's current content was already fully synthesized."""

from pathlib import Path
from typing import Any

from atrium.synthesize.complete_marker import complete_marker
from atrium.synthesize.conversation_revision import conversation_revision


def is_complete(registry: Path, conversation: dict[str, Any]) -> bool:
    """True when a pass finished this content without leaving an episode pending."""
    marker = complete_marker(registry, conversation)
    if marker is None or not marker.exists():
        return False
    # A marker written before the revision was kept is empty and still counts.
    return marker.read_text() in ("", conversation_revision(conversation))
