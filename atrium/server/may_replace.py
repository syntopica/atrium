"""Who may replace a stored record."""

from typing import Any

from atrium.server.access_key import AccessKey


def may_replace(stored: dict[str, Any], key: AccessKey) -> bool:
    """Let the source replace anything and another key what it sent itself.

    A record a hosted session wrote carries ``writer`` and no sync replaces it.
    """
    return "writer" not in stored and (key.source or stored.get("received_from") == key.key_id)
