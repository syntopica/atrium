"""One digest for the policy a raw ingest applies on top of the archive."""

import dataclasses
import hashlib
import json
from collections.abc import Collection, Mapping

from atrium.ingest.workspace_alias import WorkspaceAlias


def policy_sha256(aliases: Mapping[str, WorkspaceAlias], forgotten: Collection[str]) -> str:
    """Hash the project aliases and the forgotten record ids, order-independently."""
    payload = [
        sorted((old, dataclasses.astuple(alias)) for old, alias in aliases.items()),
        sorted(forgotten),
    ]
    return hashlib.sha256(json.dumps(payload).encode()).hexdigest()
