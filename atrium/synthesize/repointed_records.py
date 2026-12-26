"""The records whose ``supersedes`` names an identity that is moving."""

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any


def repointed_records(
    registry: Path, renamed: Mapping[str, str]
) -> list[tuple[Path, dict[str, Any]]]:
    """Return each such record's path and its content naming the new identities."""
    found: list[tuple[Path, dict[str, Any]]] = []
    for path in sorted((registry / "records").glob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        targets = record.get("supersedes") or []
        if any(target in renamed for target in targets):
            moved = sorted({renamed.get(target, target) for target in targets})
            found.append((path, {**record, "supersedes": moved}))
    return found
