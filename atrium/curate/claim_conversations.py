"""Recover the same first source conversation used during extraction."""

import json
from pathlib import Path


def claim_conversations(ledger: Path, wanted: set[str]) -> dict[str, str]:
    """Stream candidates, keeping provenance only for already extracted claims."""
    found: dict[str, str] = {}
    with ledger.open(encoding="utf-8") as handle:
        for line in handle:
            record = json.loads(line)
            identity = record["candidate_id"]
            if identity in wanted and record.get("sources"):
                found[identity] = record["sources"][0]["conversation_id"]
    return found
