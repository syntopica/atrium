"""Resolve one screened fact against the current admitted index and registry."""

import hashlib
import json
import re
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from atrium.context.read_supersessions import read_supersessions
from atrium.curate.candidate_identity import candidate_identity
from atrium.curate.claim_support import claim_support
from atrium.curate.claim_timeline import claim_timeline
from atrium.curate.normalized_claim import normalized_claim
from atrium.curate.record_facts import record_facts
from atrium.ingest.record_identity import record_identity
from atrium.sql.load_sql import load_sql
from atrium.synthesize.claim_fingerprint import claim_fingerprint
from atrium.synthesize.record_path import record_path


def claim_citation(  # noqa: PLR0911 -- distinguish each failed provenance check
    index: sqlite3.Connection,
    registry: Path,
    source: dict[str, str],
    identity: str,
    as_of: datetime,
) -> dict[str, Any]:
    """A missing or stale citation never silently binds to a new summary."""
    job = source["job_key"]
    if not re.fullmatch("[a-f0-9]{64}", job) or not source.get("fact_sha256"):
        return {"support": "rescreen_required"}
    conversation = source["conversation_id"]
    episode = source["episode_id"]
    rid = record_identity(f"synthesis/{conversation}", episode)
    row = index.execute(load_sql("curate/claim_episode"), (rid,)).fetchone()
    if row is None:
        return {"support": "synthesis_missing"}
    if row[0] != job:
        return {"support": "synthesis_changed"}
    path = record_path(registry, job)
    if not path.is_file() or path.is_symlink():
        return {"support": "registry_missing"}
    record = json.loads(path.read_text(encoding="utf-8"))
    revision = source.get("revision_sha256") or None
    if (
        hashlib.sha256(claim_fingerprint(record).encode()).hexdigest() != source.get("claim_sha256")
        or record.get("job_key") != job
        or record.get("conversation_id") != conversation
        or record.get("episode_id") != episode
        or (record.get("revision_sha256") or None) != revision
    ):
        return {"support": "synthesis_changed"}
    mark = read_supersessions(index, [rid]).get(rid)
    for position, raw in enumerate(record_facts(record)):
        fact = raw.strip()
        if (
            not fact
            or hashlib.sha256(fact.encode()).hexdigest() != source["fact_sha256"]
            or candidate_identity(normalized_claim(fact)) != identity
            or fact not in row[2]
        ):
            continue
        return {
            "synthesis_id": rid,
            "job_key": job,
            "revision_sha256": revision,
            "fact_index": position,
            "observed_at": row[1],
            "timeline": claim_timeline(row[1], mark, as_of),
            "superseded_by": mark.superseded_by if mark else None,
            "superseded_at": mark.at if mark else None,
            **claim_support(index, record, fact),
        }
    return {"support": "synthesis_changed"}
