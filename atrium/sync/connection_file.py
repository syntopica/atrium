"""Where `atrium connect` keeps the connection."""

from pathlib import Path


def connection_file(state: Path) -> Path:
    """Return the file of the state folder ``state``; it can hold the key, so mode 0600."""
    return state / "connect.json"
