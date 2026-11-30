"""Send a context pass with no vectors to the word lane, and say why."""

import sqlite3
from typing import Any

from atrium.context.semantic_presence import semantic_presence


def route_pass_to_words(
    response: dict[str, Any],
    connection: sqlite3.Connection,
    name: str,
    curated: bool,
    workspace: str | None,
) -> None:
    """Tell embedding that is behind from a pass with nothing that earns a vector.

    Only the first is a retrieval that fell short. The second is a project
    whose sessions were never synthesized, and it is listed as routine.
    """
    response["route"][f"{name}_lane"] = "words"
    response["warnings"].append(
        f"{name}_vectors_missing_lexical_fallback"
        if semantic_presence(connection, curated=curated, workspace=workspace)
        else f"{name}_semantic_layer_empty"
    )
