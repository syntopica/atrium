"""The page folders of the earlier connection."""

import json
from pathlib import Path

from atrium.sync.connection_file import connection_file


def stored_pages(state: Path) -> dict[str, Path]:
    """Return folder by provider, or nothing when there is no readable connection."""
    try:
        document = json.loads(connection_file(state).read_text(encoding="utf-8"))
        return {provider: Path(root) for provider, root in document["pages"].items()}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}
