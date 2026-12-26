"""Stream a full Scribe export and reject incomplete or damaged snapshots."""

import hashlib
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any


def materialized_conversations(
    path: Path, generation: str, expected: int
) -> Iterator[dict[str, Any]]:
    """Check the manifest and payload through one handle before a plan can be applied."""
    with path.open("rb") as stream:
        manifest = json.loads(stream.readline())
        if (
            manifest.get("kind") != "rocket-agents-conversation-export"
            or manifest.get("generationId") != generation
            or manifest.get("complete", True) is not True
            or type(manifest.get("records")) is not int
            or manifest["records"] != expected
        ):
            raise ValueError("expected a full export of the indexed generation")
        digest = hashlib.sha256()
        count = 0
        for line in stream:
            digest.update(line)
            count += 1
            yield json.loads(line)
        if count != expected or manifest.get("contentSha256") != digest.hexdigest():
            raise ValueError("incomplete or damaged materialized export")
