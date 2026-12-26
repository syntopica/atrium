"""Hash what one episode says, apart from which events say it."""

import hashlib
import json
from typing import Any


def episode_content_hash(event_indexes: list[int], events: list[dict[str, Any]]) -> str:
    """Hash role, kind and text of the member events.

    Raw fields, not the rendered transcript: a change to the renderer's caps
    must not make every recorded episode look edited.
    """
    said = [[events[i].get(k) for k in ("role", "kind", "text")] for i in event_indexes]
    return hashlib.sha256(json.dumps(said).encode()).hexdigest()
