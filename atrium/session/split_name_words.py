"""The words of an identifier, split on ``_``, ``-`` and case changes."""

import re


def split_name_words(name: str) -> list[str]:
    """``dbAPIKey_v2`` is ``db``, ``API``, ``Key``, ``v2``."""
    # "WebSocket" is one public-key qualifier, not the words "web" and "socket".
    spaced = re.sub(
        r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])",
        " ",
        name.replace("WebSocket", "Websocket"),
    )
    return re.sub(r"[_-]", " ", spaced).split()
