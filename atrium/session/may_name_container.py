"""Tell where a client's name may be a container or an image instead of a command."""

import re


def may_name_container(before: str) -> bool:
    """Whether the text before the name gives it to ``--name`` or to a container ``run``."""
    return (
        re.search(
            r"(?:--name\\*[\"']?[ \t=,]+|\b(?:docker|podman|nerdctl)\b[^\n|;&]*\brun\b[^\n|;&]*)"
            r"\\*[\"']?\Z",
            before,
        )
        is not None
    )
